"""Owner stock — S7 / M5 "Riwayat movement" → "⭳ Unduh CSV" (issue #37), and O6c Resep & Bahan →
tab Harga bahan (T-156): stock cost per item, set by the owner any time.

Not drawn on the wireframe; added on the product owner's request. Staff see the history panel
but not the button, and this endpoint refuses them with 403.

Contract: docs/architecture/screen-endpoint-map.md → S7 / M5.
"""

from __future__ import annotations

import csv
import io
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Header, Query, Request, Response
from pydantic import BaseModel, Field

from app import db
from app.api.errors import ApiError
from app.auth.deps import OwnerOnly
from app.core import idempotency, outlets, stock, stock_cost
from app.core.errors import ValidationFailedError
from app.core.localtime import to_local, zone_label

router = APIRouter(prefix="/api/v1/owner", tags=["owner: stock"])

CSV_COLUMNS = ("at", "zone", "type", "quantity", "unit", "stock_item", "order_no", "note", "actor")


def _text(value: str | None) -> str:
    """Free text cell; a leading = + - @ is escaped so Excel does not run it as a formula."""
    if not value:
        return ""
    return f"'{value}" if value[0] in "=+-@\t\r" else value


def _csv(rows: list[dict[str, Any]], tz: str) -> str:
    out = io.StringIO()
    out.write("﻿")  # UTF-8 BOM so Excel reads names like "Gula aren cair" correctly
    writer = csv.writer(out)
    writer.writerow(CSV_COLUMNS)
    label = zone_label(tz)
    for r in rows:
        writer.writerow(
            [
                to_local(r["at"], tz).strftime("%Y-%m-%d %H:%M:%S"),
                label,
                r["type"],
                r["quantity"],
                r["unit"],
                _text(r["stock_item"]),
                r["order_no"] or "",
                _text(r["note"]),
                _text(r["actor"]),
            ]
        )
    return out.getvalue()


@router.get(
    "/outlets/{outlet_id}/stock-movements/export",
    responses={200: {"content": {"text/csv": {"schema": {"type": "string"}}}}},
)
async def export_movements(
    outlet_id: UUID,
    request: Request,
    user: OwnerOnly,
    stock_item_id: UUID | None = None,
    type: stock.HistoryType | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    format: Literal["csv"] = "csv",
) -> Response:
    async with db.transaction(request.app.state.db_pool, user.actor()) as conn:
        outlet = await outlets.require_outlet(conn, outlet_id)
        tz = outlet["timezone"]
        since, until = stock.history_bounds(date_from, date_to, tz)
        rows, more = await stock.movement_history(
            conn,
            outlet_id,
            stock_item_id=stock_item_id,
            type=type,
            since=since,
            until=until,
            limit=stock.EXPORT_MAX_ROWS,
        )
    if more is not None:
        raise ValidationFailedError(
            "too many movements for one file; narrow the date range",
            {"field": "range", "max_rows": stock.EXPORT_MAX_ROWS},
        )
    name = f"stok-movement-{date_from or 'awal'}-{date_to or 'sekarang'}.{format}"
    return Response(
        content=_csv(rows, tz),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


# O6c · Resep & Bahan — tab Harga bahan (T-156, PRD v0.27 FR4.15-FR4.18) ------------------------

PriceUnit = Literal["g", "kg", "ml", "L", "pcs"]


class CostActor(BaseModel):
    name: str
    role: str


class CostSource(BaseModel):
    type: Literal["purchase_order", "restock", "production", "owner", "sale_reversal"]
    purchase_order_number: str | None
    at: datetime
    actor: CostActor | None


class StockCostRow(BaseModel):
    stock_item_id: UUID
    name: str
    kind: Literal["raw", "prep"]
    unit: Literal["g", "ml", "pcs"]
    display_unit: str | None
    on_hand: Decimal
    avg_unit_cost: Decimal | None = Field(
        description="Rupiah per base unit, at most 2 decimals; null = belum ada harga"
    )
    cost_per_display_unit: Decimal | None = Field(
        description="Rupiah per price_unit: whole for kg / L, up to 2 decimals for pcs"
    )
    price_unit: Literal["kg", "L", "pcs"]
    cost_source: CostSource | None


class StockCostsResponse(BaseModel):
    missing_with_stock_count: int
    missing_count: int
    items: list[StockCostRow]


class StockCostLine(BaseModel):
    stock_item_id: UUID
    price: Decimal = Field(description="Rupiah > 0 per unit, decimals optional (at most 2)")
    unit: PriceUnit


class StockCostsUpdate(BaseModel):
    lines: list[StockCostLine] = Field(min_length=1, max_length=200)


@router.get("/outlets/{outlet_id}/stock-costs")
async def get_stock_costs(
    outlet_id: UUID, request: Request, user: OwnerOnly, missing: bool = False
) -> StockCostsResponse:
    """O6c table: cost per item at the outlet, where it came from, and the items without one."""
    async with db.transaction(request.app.state.db_pool, user.actor()) as conn:
        await outlets.require_outlet(conn, outlet_id)
        view = await stock_cost.stock_costs(conn, outlet_id, missing=missing)
    return StockCostsResponse(**view)


@router.post("/outlets/{outlet_id}/stock-costs")
async def set_stock_costs(
    outlet_id: UUID,
    body: StockCostsUpdate,
    request: Request,
    user: OwnerOnly,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> StockCostsResponse:
    """O6c "Simpan harga": set costs any time; each replaces the item's average (FR4.17)."""
    key = idempotency.check_key(idempotency_key)
    fp = idempotency.fingerprint(str(outlet_id), body.model_dump(mode="json"))
    scope = f"stock_cost:{outlet_id}"
    ctx = user.actor()
    try:
        async with db.transaction(request.app.state.db_pool, ctx) as conn:
            await outlets.require_outlet(conn, outlet_id)
            cached = await idempotency.lookup(conn, ctx, scope, key, fp)
            if cached is None:
                await stock_cost.set_stock_costs(
                    conn, ctx, outlet_id, [line.model_dump() for line in body.lines]
                )
                await idempotency.store(conn, ctx, scope, key, fp, {"ok": True})
            view = await stock_cost.stock_costs(conn, outlet_id)
    except psycopg.errors.UniqueViolation as exc:
        if "idempotency_keys" in str(exc):
            raise ApiError(409, "conflict", "the same request is already being processed") from None
        raise
    return StockCostsResponse(**view)

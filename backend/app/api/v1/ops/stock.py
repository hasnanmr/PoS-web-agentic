"""Stock for owner and staff — wireframe S7 / M5 "Stok & Pergerakan" (T-020, T-022, T-069),
S7b / M5b "Catat produksi" bahan setengah jadi (T-150), S7 / M5c restock purchase price (T-156).

Stock cannot be edited directly; it changes only through append-only movements.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Header, Query, Request, status
from pydantic import BaseModel, Field

from app import db
from app.api.errors import ApiError
from app.auth.deps import TenantUser
from app.core import idempotency, outlets, prep_items, stock

router = APIRouter(prefix="/api/v1/ops", tags=["ops: stock"])

Unit = Literal["g", "ml", "pcs"]
PriceUnit = Literal["g", "kg", "ml", "L", "pcs"]


class AffectedProduct(BaseModel):
    name: str
    kind: Literal["product", "addon"]
    sold_out: bool


class StockRow(BaseModel):
    stock_item_id: UUID
    name: str
    unit: Unit
    display_unit: str | None
    on_hand: Decimal
    low_threshold: Decimal
    kind: Literal["raw", "prep"]
    status: Literal["ok", "low", "out"]
    affected_products: list[AffectedProduct]
    used_in_prep: list[str] = Field(
        description="Prep items whose batch recipe uses this raw item (MENU TERDAMPAK 'lewat')"
    )


class StockCounts(BaseModel):
    low: int
    out: int


class StockResponse(BaseModel):
    counts: StockCounts
    items: list[StockRow]


class MovementCreate(BaseModel):
    type: Literal["restock", "waste", "adjustment"]
    stock_item_id: UUID
    quantity: Decimal = Field(
        max_digits=14, decimal_places=3, description="Base unit; signed for adjustment"
    )
    note: str | None = Field(default=None, max_length=200)
    unit_price: Decimal | None = Field(
        default=None,
        description="Restock only, required there (FR4.16): purchase price per price_unit,"
        " rupiah > 0, at most 2 decimals",
    )
    price_unit: PriceUnit | None = Field(
        default=None, description="Unit of unit_price; must match the item's base unit"
    )


class PurchasePrice(BaseModel):
    price: Decimal
    unit: PriceUnit


class MovementRow(BaseModel):
    id: int
    at: datetime
    type: Literal[
        "sale", "sale_reversal", "restock", "waste", "adjustment", "production", "production_use"
    ]
    quantity: Decimal
    unit: Unit
    display_unit: str | None
    stock_item: str
    order_no: str | None
    note: str | None
    actor_type: str
    actor: str
    purchase_price: PurchasePrice | None = Field(
        default=None, description="Price typed on a manual restock ('@ Rp 150.000/kg')"
    )


class MovementPage(BaseModel):
    items: list[MovementRow]
    next_cursor: int | None


class PrepLine(BaseModel):
    stock_item_id: UUID
    name: str
    quantity: Decimal = Field(description="Base unit, for one batch")
    unit: Unit
    display_unit: str | None
    on_hand: Decimal


class OutletPrepItem(BaseModel):
    stock_item_id: UUID
    name: str
    unit: Unit
    display_unit: str | None
    batch_yield: Decimal
    lines: list[PrepLine]


class ProductionCreate(BaseModel):
    prep_item_id: UUID
    batches: Decimal = Field(gt=0, max_digits=10, decimal_places=3)
    note: str | None = Field(default=None, max_length=200)


class ProducedQty(BaseModel):
    stock_item_id: UUID
    quantity: Decimal


class ProductionCreated(BaseModel):
    production_batch_id: UUID
    produced: ProducedQty
    used: list[ProducedQty]


@router.get("/outlets/{outlet_id}/stock")
async def get_stock(
    outlet_id: UUID,
    request: Request,
    user: TenantUser,
    status_filter: Literal["all", "low", "out"] = Query("all", alias="status"),
    q: str | None = Query(default=None, max_length=60),
) -> StockResponse:
    async with db.transaction(request.app.state.db_pool, user.actor()) as conn:
        await outlets.require_outlet(conn, outlet_id)
        view = await stock.stock_view(conn, outlet_id, status=status_filter, q=q)
    return StockResponse(**view)


@router.post("/outlets/{outlet_id}/stock-movements", status_code=status.HTTP_201_CREATED)
async def create_movement(
    outlet_id: UUID, body: MovementCreate, request: Request, user: TenantUser
) -> StockResponse:
    ctx = user.actor()
    async with db.transaction(request.app.state.db_pool, ctx) as conn:
        await outlets.require_outlet(conn, outlet_id)
        await stock.record_movement(
            conn,
            ctx,
            outlet_id,
            type=body.type,
            stock_item_id=body.stock_item_id,
            quantity=body.quantity,
            note=(body.note or "").strip() or None,
            unit_price=body.unit_price,
            price_unit=body.price_unit,
        )
        view = await stock.stock_view(conn, outlet_id)
    return StockResponse(**view)


@router.get("/outlets/{outlet_id}/stock-movements")
async def list_movements(
    outlet_id: UUID,
    request: Request,
    user: TenantUser,
    stock_item_id: UUID | None = None,
    type: stock.HistoryType | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    cursor: int | None = None,
    limit: int = Query(default=30, ge=1, le=100),
) -> MovementPage:
    async with db.transaction(request.app.state.db_pool, user.actor()) as conn:
        outlet = await outlets.require_outlet(conn, outlet_id)
        since, until = stock.history_bounds(date_from, date_to, outlet["timezone"])
        items, next_cursor = await stock.movement_history(
            conn,
            outlet_id,
            stock_item_id=stock_item_id,
            type=type,
            since=since,
            until=until,
            cursor=cursor,
            limit=limit,
        )
    return MovementPage(items=[MovementRow(**i) for i in items], next_cursor=next_cursor)


@router.get("/outlets/{outlet_id}/prep-items")
async def list_outlet_prep_items(
    outlet_id: UUID, request: Request, user: TenantUser
) -> list[OutletPrepItem]:
    """S7b / M5b dropdown: prep items with a batch recipe and the outlet's raw stock."""
    async with db.transaction(request.app.state.db_pool, user.actor()) as conn:
        await outlets.require_outlet(conn, outlet_id)
        rows = await prep_items.outlet_prep_items(conn, outlet_id)
    return [OutletPrepItem(**r) for r in rows]


@router.post("/outlets/{outlet_id}/production-batches", status_code=status.HTTP_201_CREATED)
async def create_production(
    outlet_id: UUID,
    body: ProductionCreate,
    request: Request,
    user: TenantUser,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ProductionCreated:
    """S7b / M5b "Simpan produksi": raw items down, prep item up, in one transaction."""
    key = idempotency.check_key(idempotency_key)
    fp = idempotency.fingerprint(str(outlet_id), body.model_dump(mode="json"))
    scope = f"production:{outlet_id}"
    ctx = user.actor()
    try:
        async with db.transaction(request.app.state.db_pool, ctx) as conn:
            await outlets.require_outlet(conn, outlet_id)
            cached = await idempotency.lookup(conn, ctx, scope, key, fp)
            if cached is not None:
                return ProductionCreated(**cached)
            result = ProductionCreated(
                **await prep_items.record_production(
                    conn,
                    ctx,
                    outlet_id,
                    prep_item_id=body.prep_item_id,
                    batches=body.batches,
                    note=(body.note or "").strip() or None,
                )
            )
            await idempotency.store(conn, ctx, scope, key, fp, result.model_dump(mode="json"))
    except psycopg.errors.UniqueViolation as exc:
        if "idempotency_keys" in str(exc):
            raise ApiError(409, "conflict", "the same request is already being processed") from None
        raise
    return result

"""Stock cost (harga pokok) per stock item per outlet — T-156, PRD v0.27 FR4.15-FR4.18.

The cost is a moving average in rupiah per base unit (g, ml, pcs) with at most 2 decimals; the
database trigger ``app.stock_movement_cost`` keeps it on every movement and stores the cost each
movement used. ``None`` means "belum ada harga". Prices are typed per a chosen unit (kg/g, L/ml,
pcs) with optional decimals (at most 2) and converted here. Screens: O6c (owner), S7 / M5c
(restock price). Rules: docs/domain/domain-glossary-and-rules.md §2.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import dict_row

from app.core.actor import ActorContext
from app.core.audit import record_audit
from app.core.errors import NotFoundError, ValidationFailedError

CENT = Decimal("0.01")

UNIT_FACTOR: dict[str, dict[str, int]] = {
    "g": {"g": 1, "kg": 1000},
    "ml": {"ml": 1, "L": 1000},
    "pcs": {"pcs": 1},
}
"""Base units per unit, by base unit (also used for PO lines)."""

DISPLAY_PRICE_UNIT = {"g": "kg", "ml": "L", "pcs": "pcs"}
"""O6c shows every cost per kg / L / pcs (wireframe), whatever the item's display unit."""


def round_cost(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_price(value: object, *, field: str) -> Decimal:
    """A typed price: above Rp 0, decimals optional, at most 2."""
    try:
        price = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValidationFailedError(
            "enter the price", {"field": field, "reason": "price_required"}
        ) from None
    if not price.is_finite() or price <= 0:
        raise ValidationFailedError(
            "the price must be more than Rp 0", {"field": field, "reason": "price_required"}
        )
    # Size first: quantize() raises InvalidOperation past 28 digits (e.g. "1e30").
    if price >= Decimal("1000000000000"):
        raise ValidationFailedError(
            "the price is too large", {"field": field, "reason": "too_large"}
        )
    if price != price.quantize(CENT):
        raise ValidationFailedError(
            "at most 2 decimals", {"field": field, "reason": "too_many_decimals"}
        )
    return price


def unit_cost(price: Decimal, price_unit: str, base_unit: str, *, field: str) -> Decimal:
    """Price per ``price_unit`` → cost per base unit, rounded half up to 2 decimals."""
    factor = UNIT_FACTOR.get(base_unit, {}).get(price_unit)
    if factor is None:
        raise ValidationFailedError(
            f"use {' or '.join(UNIT_FACTOR.get(base_unit, {}))} for this item",
            {"field": field, "reason": "unit_mismatch"},
        )
    cost = round_cost(price / factor)
    if cost <= 0:
        raise ValidationFailedError(
            "the price is too small for this unit", {"field": field, "reason": "price_required"}
        )
    return cost


def computed_cost(value: Decimal) -> Decimal | None:
    """A cost derived from a PO line or a production, per base unit. Rp 0 (a free line, a price
    not known yet, or one that rounds below Rp 0,005 per base unit) is not a cost: ``None``
    keeps the item at "belum ada harga" / its current average instead of dragging it to 0."""
    cost = round_cost(value)
    return cost if cost > 0 else None


def cost_per_display_unit(avg: Decimal | None, base_unit: str) -> Decimal | None:
    """Rupiah per kg / L / pcs, as O6c shows it: whole for kg / L, up to 2 decimals for pcs
    (the average has 2 decimals per base unit, so times 1000 is always whole)."""
    if avg is None:
        return None
    factor = UNIT_FACTOR[base_unit][DISPLAY_PRICE_UNIT[base_unit]]
    value = (avg * factor).quantize(CENT)
    return value.quantize(Decimal(1)) if value == value.to_integral_value() else value


async def stock_costs(
    conn: AsyncConnection, outlet_id: UUID, *, missing: bool = False
) -> dict[str, Any]:
    """O6c table: active items the outlet carries, with cost and where it came from."""
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select si.id as stock_item_id, si.name, si.kind::text as kind, si.unit::text as unit,
               si.display_unit, os.on_hand, os.avg_unit_cost,
               m.type::text as m_type, m.created_at as m_at, m.purchase_order_id,
               po.po_no, ou.order_prefix,
               mu.display_name as m_actor, mu.role::text as m_role,
               c.created_at as c_at, cu.display_name as c_actor, cu.role::text as c_role
        from app.outlet_stock os
        join app.stock_items si on si.id = os.stock_item_id
        join app.outlets ou on ou.id = os.outlet_id
        left join app.stock_movements m on m.id = os.cost_movement_id
        left join app.purchase_orders po on po.id = m.purchase_order_id
        left join app.users mu on mu.id = m.actor_id
        left join app.stock_cost_changes c on c.id = os.cost_change_id
        left join app.users cu on cu.id = c.actor_id
        where os.outlet_id = %s and si.is_active
        order by si.name
        """,
        (outlet_id,),
    )
    rows = await cur.fetchall()
    items = []
    missing_count = missing_with_stock = 0
    for r in rows:
        avg = r["avg_unit_cost"]
        if avg is None:
            missing_count += 1
            if r["on_hand"] > 0:
                missing_with_stock += 1
        elif missing:
            continue
        items.append(
            {
                "stock_item_id": r["stock_item_id"],
                "name": r["name"],
                "kind": r["kind"],
                "unit": r["unit"],
                "display_unit": r["display_unit"],
                "on_hand": r["on_hand"],
                "avg_unit_cost": avg,
                "cost_per_display_unit": cost_per_display_unit(avg, r["unit"]),
                "price_unit": DISPLAY_PRICE_UNIT[r["unit"]],
                "cost_source": _source(r) if avg is not None else None,
            }
        )
    return {
        "missing_with_stock_count": missing_with_stock,
        "missing_count": missing_count,
        "items": items,
    }


def _source(r: dict[str, Any]) -> dict[str, Any] | None:
    if r["c_at"] is not None:
        return {
            "type": "owner",
            "purchase_order_number": None,
            "at": r["c_at"],
            "actor": {"name": r["c_actor"], "role": r["c_role"]} if r["c_actor"] else None,
        }
    if r["m_at"] is None:
        return None
    if r["purchase_order_id"] is not None:
        kind, number = "purchase_order", f"PO-{r['order_prefix']}-{r['po_no']:04d}"
    else:
        kind = {"restock": "restock", "production": "production"}.get(r["m_type"], r["m_type"])
        number = None
    return {
        "type": kind,
        "purchase_order_number": number,
        "at": r["m_at"],
        "actor": {"name": r["m_actor"], "role": r["m_role"]} if r["m_actor"] else None,
    }


async def set_stock_costs(
    conn: AsyncConnection, ctx: ActorContext, outlet_id: UUID, lines: list[dict[str, Any]]
) -> None:
    """O6c "Simpan harga": the owner sets costs, any time and as often as needed (FR4.17).
    Each line replaces the item's average; past movements keep their own cost."""
    if not lines:
        raise ValidationFailedError("enter at least one price", {"field": "lines"})
    seen: set[UUID] = set()
    prepared = []
    for i, line in enumerate(lines):
        field = f"lines.{i}.price"
        sid = line["stock_item_id"]
        if sid in seen:
            raise ValidationFailedError(
                "the same item twice", {"field": f"lines.{i}.stock_item_id"}
            )
        seen.add(sid)
        cur = await conn.execute(
            "select unit::text from app.stock_items where id = %s and is_active", (sid,)
        )
        row = await cur.fetchone()
        if row is None:
            raise NotFoundError("stock item")
        # Map contract: details {field: lines, stock_item_id, reason} so O6c marks the row.
        details = {"field": "lines", "stock_item_id": str(sid)}
        try:
            price = parse_price(line["price"], field=field)
            cost = unit_cost(price, line["unit"], row[0], field=field)
        except ValidationFailedError as exc:
            raise ValidationFailedError(str(exc), {**exc.details, **details}) from None
        prepared.append((sid, cost, price, line["unit"]))
    # Fixed order, as the movement trigger locks outlet_stock rows.
    for sid, cost, price, unit in sorted(prepared, key=lambda p: str(p[0])):
        await conn.execute(
            """
            insert into app.stock_cost_changes (tenant_id, outlet_id, stock_item_id,
              new_unit_cost, price, price_unit, actor_type, actor_id)
            values (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (ctx.tenant_id, outlet_id, sid, cost, price, unit, ctx.actor_type.value, ctx.actor_id),
        )
    await record_audit(
        conn,
        ctx,
        action="stock_cost.set",
        entity_type="outlet",
        entity_id=outlet_id,
        outlet_id=outlet_id,
        data={"lines": [{"stock_item_id": str(s), "unit_cost": str(c)} for s, c, _, _ in prepared]},
    )

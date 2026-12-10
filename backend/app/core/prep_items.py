"""Prep items (bahan setengah jadi) — T-150, PRD v0.23 FR4.12-FR4.14.

Wireframes: O6b (owner: batch recipe, yield per batch, used in menu, production simulation per
outlet) and S7b / M5b (owner + staff: record a production at an outlet).

A prep item is a stock item of kind ``prep``. Its batch recipe lists raw items only (one level)
and its ``batch_yield`` is the amount one batch makes, in the item's base unit. A production of
``n`` batches deducts ``n x`` each recipe line (``production_use``) and adds ``n x batch_yield``
of the prep item (``production``) in one transaction; if any raw item is short nothing is
written. Orders deduct the prep item itself through the ordinary menu recipe, so order and
sold-out code need no change.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID, uuid4

from psycopg import AsyncConnection, errors
from psycopg.rows import dict_row

from app.core import stock as stock_core
from app.core.actor import ActorContext
from app.core.audit import record_audit
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError

MILLI = Decimal("0.001")
# numeric(14,3) holds values below 1e11 (production_batches.yield_quantity, stock_movements).
QUANTITY_LIMIT = Decimal("1e11")
# Trigger messages a production can hit (migration 20261202120000) → API error codes.
_KIND_TRIGGER_ERRORS = {
    "production_use_needs_raw_item": "a batch recipe ingredient is no longer a raw ingredient",
    "production_needs_prep_item": "this item is no longer a prep item",
    "prep_item_needs_production": "a prep item's stock only goes up through a production",
}


def _q(value: Decimal) -> Decimal:
    """Round to the 3 decimals stock is kept in."""
    return value.quantize(MILLI, rounding=ROUND_HALF_UP)


async def _prep_item(conn: AsyncConnection, item_id: UUID) -> dict[str, Any]:
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select id, name, unit::text as unit, display_unit, batch_yield
        from app.stock_items where id = %s and is_active and kind = 'prep'
        """,
        (item_id,),
    )
    row = await cur.fetchone()
    if row is None:
        raise NotFoundError("prep item")
    return row


async def _lines(conn: AsyncConnection, prep_ids: list[UUID]) -> dict[UUID, list[dict[str, Any]]]:
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select r.prep_item_id, r.stock_item_id, si.name, si.unit::text as unit, si.display_unit,
               r.quantity
        from app.prep_recipe_items r join app.stock_items si on si.id = r.stock_item_id
        where r.prep_item_id = any(%s)
        order by si.name
        """,
        (prep_ids,),
    )
    out: dict[UUID, list[dict[str, Any]]] = {pid: [] for pid in prep_ids}
    for row in await cur.fetchall():
        out[row.pop("prep_item_id")].append(row)
    return out


# Owner: O6b ---------------------------------------------------------------------------------------


async def list_prep_items(conn: AsyncConnection) -> list[dict[str, Any]]:
    """O6b "Pilih bahan setengah jadi": active prep items by name."""
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select si.id as stock_item_id, si.name, si.unit::text as unit, si.display_unit,
               si.batch_yield,
               (select count(*) from app.prep_recipe_items r where r.prep_item_id = si.id)::int
                 as ingredient_count
        from app.stock_items si
        where si.is_active and si.kind = 'prep'
        order by si.name
        """
    )
    return await cur.fetchall()


async def get_recipe(conn: AsyncConnection, item_id: UUID) -> dict[str, Any]:
    """Batch recipe, yield, and where the prep item is used ("Dipakai di menu")."""
    item = await _prep_item(conn, item_id)
    lines = (await _lines(conn, [item_id]))[item_id]
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select r.product_id, r.addon_option_id,
               coalesce(p.name, op.name || ' · ' || o.name) as name, r.quantity
        from app.recipe_items r
        left join app.products p on p.id = r.product_id
        left join app.addon_options o on o.id = r.addon_option_id
        left join app.addon_groups g on g.id = o.group_id
        left join app.products op on op.id = g.product_id
        where r.stock_item_id = %s and r.quantity > 0
          and (p.is_active or (o.is_active and op.is_active))
        order by r.addon_option_id is not null, name
        """,
        (item_id,),
    )
    used_in = await cur.fetchall()
    return {
        "stock_item_id": item["id"],
        "name": item["name"],
        "unit": item["unit"],
        "display_unit": item["display_unit"],
        "batch_yield": item["batch_yield"],
        "lines": lines,
        "used_in": used_in,
    }


async def set_recipe(
    conn: AsyncConnection,
    ctx: ActorContext,
    item_id: UUID,
    *,
    batch_yield: Decimal,
    lines: list[tuple[UUID, Decimal]],
) -> None:
    """Replace the batch recipe. Raw items only (one level); later productions use it."""
    await _prep_item(conn, item_id)
    if not lines:
        raise ValidationFailedError("a batch needs at least one raw ingredient", {"field": "lines"})
    if batch_yield <= 0:
        raise ValidationFailedError("yield per batch must be above zero", {"field": "batch_yield"})
    if any(q <= 0 for _, q in lines):
        raise ValidationFailedError("quantities must be positive", {"field": "quantity"})
    ids = [sid for sid, _ in lines]
    if len(set(ids)) != len(ids):
        raise ValidationFailedError("each ingredient may appear once", {"field": "stock_item_id"})
    cur = await conn.execute(
        "select id, kind::text from app.stock_items where id = any(%s) and is_active", (ids,)
    )
    kinds = {r[0]: r[1] for r in await cur.fetchall()}
    if len(kinds) != len(ids):
        raise ValidationFailedError("unknown ingredient", {"field": "stock_item_id"})
    if any(k != "raw" for k in kinds.values()):
        raise ValidationFailedError(
            "a prep item can only be made from raw ingredients",
            {"field": "lines", "reason": "prep_ingredient_not_raw"},
        )
    await conn.execute(
        "update app.stock_items set batch_yield = %s where id = %s", (batch_yield, item_id)
    )
    await conn.execute("delete from app.prep_recipe_items where prep_item_id = %s", (item_id,))
    for stock_item_id, quantity in lines:
        await conn.execute(
            "insert into app.prep_recipe_items (tenant_id, prep_item_id, stock_item_id, quantity)"
            " values (%s, %s, %s, %s)",
            (ctx.tenant_id, item_id, stock_item_id, quantity),
        )
    await record_audit(
        conn,
        ctx,
        action="prep_recipe.updated",
        entity_type="stock_item",
        entity_id=item_id,
        data={"batch_yield": str(batch_yield), "lines": [[str(s), str(q)] for s, q in lines]},
    )


def _capacity(
    lines: list[dict[str, Any]], stock: dict[UUID, Decimal]
) -> tuple[int, dict[str, Any] | None]:
    """Whole batches the stock allows, and the line that limits it."""
    best: tuple[int, dict[str, Any] | None] = (0, None)
    for i, line in enumerate(lines):
        possible = int(stock.get(line["stock_item_id"], Decimal(0)) // line["quantity"])
        if i == 0 or possible < best[0]:
            best = (possible, line)
    return best


async def production_capacity(conn: AsyncConnection, item_id: UUID) -> list[dict[str, Any]]:
    """O6b "Simulasi produksi per outlet": whole batches each outlet's raw stock allows now."""
    await _prep_item(conn, item_id)
    lines = (await _lines(conn, [item_id]))[item_id]
    cur = await conn.execute("select id, name from app.outlets where is_active order by created_at")
    outlets = await cur.fetchall()
    cur = await conn.execute(
        "select outlet_id, stock_item_id, on_hand from app.outlet_stock"
        " where stock_item_id = any(%s)",
        ([line["stock_item_id"] for line in lines],),
    )
    stock: dict[UUID, dict[UUID, Decimal]] = {}
    for outlet_id, stock_item_id, qty in await cur.fetchall():
        stock.setdefault(outlet_id, {})[stock_item_id] = qty
    out = []
    for outlet_id, outlet_name in outlets:
        possible, limiting = _capacity(lines, stock.get(outlet_id, {})) if lines else (0, None)
        out.append(
            {
                "outlet_id": outlet_id,
                "outlet": outlet_name,
                "batches_possible": possible,
                "limiting_stock_item": limiting["name"] if limiting else None,
            }
        )
    return out


# Owner + staff: S7b / M5b -------------------------------------------------------------------------


async def outlet_prep_items(conn: AsyncConnection, outlet_id: UUID) -> list[dict[str, Any]]:
    """Dropdown of S7b: prep items that have a batch recipe, with raw stock at the outlet."""
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select si.id as stock_item_id, si.name, si.unit::text as unit, si.display_unit,
               si.batch_yield
        from app.stock_items si
        where si.is_active and si.kind = 'prep' and si.batch_yield is not null
          and exists (select 1 from app.prep_recipe_items r where r.prep_item_id = si.id)
        order by si.name
        """
    )
    items = await cur.fetchall()
    lines = await _lines(conn, [i["stock_item_id"] for i in items])
    cur2 = await conn.execute(
        "select stock_item_id, on_hand from app.outlet_stock where outlet_id = %s", (outlet_id,)
    )
    stock = {r[0]: r[1] for r in await cur2.fetchall()}
    for item in items:
        item["lines"] = [
            {**line, "on_hand": stock.get(line["stock_item_id"], Decimal("0.000"))}
            for line in lines[item["stock_item_id"]]
        ]
    return items


async def record_production(
    conn: AsyncConnection,
    ctx: ActorContext,
    outlet_id: UUID,
    *,
    prep_item_id: UUID,
    batches: Decimal,
    note: str | None = None,
) -> dict[str, Any]:
    """S7b "Simpan produksi": one transaction, raw rows locked, nothing saved on a shortfall."""
    if batches <= 0:
        raise ValidationFailedError("enter a number of batches above zero", {"field": "batches"})
    item = await _prep_item(conn, prep_item_id)
    lines = (await _lines(conn, [prep_item_id]))[prep_item_id]
    if item["batch_yield"] is None or not lines:
        raise ConflictError("prep_recipe_missing", "this prep item has no batch recipe yet")
    produced = _q(item["batch_yield"] * batches)
    used = [(line, _q(line["quantity"] * batches)) for line in lines]
    if produced <= 0 or any(q <= 0 for _, q in used):
        raise ValidationFailedError("the batch amount is too small", {"field": "batches"})
    if produced >= QUANTITY_LIMIT or any(q >= QUANTITY_LIMIT for _, q in used):
        raise ValidationFailedError("the batch amount is too large", {"field": "batches"})

    def shortfall(stock: dict[UUID, Decimal]) -> ConflictError | None:
        for line, needed in used:
            have = stock.get(line["stock_item_id"], Decimal("0.000"))
            if have < needed:
                return ConflictError(
                    "insufficient_stock",
                    f"not enough {line['name']} for this production",
                    {
                        "stock_item": line["name"],
                        "needed": str(needed),
                        "on_hand": str(have),
                        "unit": line["unit"],
                        "display_unit": line["display_unit"],
                    },
                )
        return None

    short = shortfall(await stock_core.on_hand(conn, outlet_id))
    if short is not None:
        raise short
    batch_id = uuid4()
    # Raw items first in a fixed order (the movement trigger locks each stock row, as orders
    # do), then the prep item; all-or-nothing.
    movements = [
        (line["stock_item_id"], "production_use", -q)
        for line, q in sorted(used, key=lambda lq: str(lq[0]["stock_item_id"]))
    ]
    movements.append((prep_item_id, "production", produced))
    try:
        async with conn.transaction():
            await conn.execute(
                """
                insert into app.production_batches
                  (id, tenant_id, outlet_id, prep_item_id, batches, yield_quantity, note,
                   actor_type, actor_id)
                values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    batch_id,
                    ctx.tenant_id,
                    outlet_id,
                    prep_item_id,
                    batches,
                    produced,
                    note,
                    ctx.actor_type.value,
                    ctx.actor_id,
                ),
            )
            for stock_item_id, mtype, qty in movements:
                await conn.execute(
                    """
                    insert into app.stock_movements
                      (tenant_id, outlet_id, stock_item_id, type, quantity, note,
                       production_batch_id, actor_type, actor_id)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        ctx.tenant_id,
                        outlet_id,
                        stock_item_id,
                        mtype,
                        qty,
                        note,
                        batch_id,
                        ctx.actor_type.value,
                        ctx.actor_id,
                    ),
                )
    except errors.NumericValueOutOfRange:
        # The prep item's on-hand total would no longer fit its column.
        raise ValidationFailedError("the batch amount is too large", {"field": "batches"}) from None
    except errors.CheckViolation as exc:
        message = getattr(exc.diag, "message_primary", None) or ""
        if message in _KIND_TRIGGER_ERRORS:
            raise ConflictError(message, _KIND_TRIGGER_ERRORS[message]) from None
        if getattr(exc.diag, "constraint_name", None) != "outlet_stock_on_hand_check":
            raise
        # Another movement took raw stock between the check and the insert: report it now.
        short = shortfall(await stock_core.on_hand(conn, outlet_id))
        raise short or ConflictError("insufficient_stock", "stock changed; try again") from None
    return {
        "production_batch_id": batch_id,
        "produced": {"stock_item_id": prep_item_id, "quantity": produced},
        "used": [{"stock_item_id": line["stock_item_id"], "quantity": q} for line, q in used],
    }

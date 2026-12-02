"""Order service (T-025, T-026, T-028, T-030 to T-032): one code path for every channel.

`create_order` checks stock and deducts every ingredient (items + add-ons) in the same
transaction as the order rows; the stock trigger's row lock plus the on_hand >= 0 check
make the last portion go to exactly one order (FR4.6, AC2.10). The counter (S1) is the
first caller; WhatsApp and the Phase 2 agent call the same function later.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID, uuid4

from psycopg import AsyncConnection, errors
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core import bills as bills_core
from app.core import crypto, order_flow, payments, stock
from app.core.actor import ActorContext
from app.core.errors import ConflictError, DomainError, NotFoundError, ValidationFailedError
from app.core.localtime import local_date, local_day_bounds
from app.core.pricing import LineInput, PricedLine, PricedOrder, outlet_pb1, quote
from app.core.tax import quote_totals
from app.core.units import NegativeQuantityError, recipe_with_addons, scale_recipe

OrderType = Literal["dine_in", "takeaway", "delivery", "pickup"]
Channel = Literal["counter", "whatsapp_online", "whatsapp_table", "web_table", "web_online"]


class SoldOutError(DomainError):
    status_code = 409

    def __init__(self, product_id: UUID, name: str) -> None:
        super().__init__(
            "item_sold_out", f"{name} habis", {"product_id": str(product_id), "name": name}
        )


def order_label(prefix: str, number: int) -> str:
    return f"#{prefix}-{number}"


# Stock -------------------------------------------------------------------------------


async def _line_requirements(
    conn: AsyncConnection, lines: tuple[PricedLine, ...]
) -> list[dict[UUID, Decimal]]:
    recipes = await stock.load_recipes(conn)
    out = []
    for line in lines:
        base = recipes.products.get(line.product_id, {})
        if not base:
            raise SoldOutError(line.product_id, line.name)  # no recipe → cannot be sold
        deltas = [recipes.options.get(a.option_id, {}) for a in line.addons]
        try:
            portion = recipe_with_addons(base, deltas)
        except NegativeQuantityError:
            raise SoldOutError(line.product_id, line.name) from None
        out.append(scale_recipe(portion, line.quantity) if portion else {})
    return out


def _first_short(
    lines: tuple[PricedLine, ...],
    per_line: list[dict[UUID, Decimal]],
    on_hand: dict[UUID, Decimal],
) -> PricedLine | None:
    """The first line whose ingredients (cumulative over the order) exceed what is on hand."""
    total: dict[UUID, Decimal] = defaultdict(Decimal)
    for line, need in zip(lines, per_line, strict=True):
        for sid, qty in need.items():
            total[sid] += qty
            if total[sid] > on_hand.get(sid, Decimal(0)):
                return line
    return None


async def _deduct_stock(
    conn: AsyncConnection,
    ctx: ActorContext,
    outlet_id: UUID,
    order_id: UUID,
    lines: tuple[PricedLine, ...],
) -> None:
    per_line = await _line_requirements(conn, lines)
    short = _first_short(lines, per_line, await stock.on_hand(conn, outlet_id))
    if short is not None:
        raise SoldOutError(short.product_id, short.name)
    total: dict[UUID, Decimal] = defaultdict(Decimal)
    for need in per_line:
        for sid, qty in need.items():
            total[sid] += qty
    try:
        async with conn.transaction():  # all-or-nothing: a failure undoes the earlier rows
            for sid, qty in sorted(total.items(), key=lambda kv: str(kv[0])):  # stable lock order
                await conn.execute(
                    "insert into app.stock_movements (tenant_id, outlet_id, stock_item_id, type,"
                    " quantity, order_id, actor_type, actor_id) values (%s, %s, %s, 'sale', %s,"
                    " %s, %s, %s)",
                    (
                        ctx.tenant_id,
                        outlet_id,
                        sid,
                        -qty,
                        order_id,
                        ctx.actor_type.value,
                        ctx.actor_id,
                    ),
                )
    except errors.CheckViolation as exc:
        if getattr(exc.diag, "constraint_name", None) != "outlet_stock_on_hand_check":
            raise
        # Another order took stock between the check and the insert. Look at the stock as it
        # is now and name the line that no longer fits (not just the first line).
        short = _first_short(lines, per_line, await stock.on_hand(conn, outlet_id))
        culprit = short or lines[0]
        raise SoldOutError(culprit.product_id, culprit.name) from None


async def _return_stock(
    conn: AsyncConnection, ctx: ActorContext, order: dict[str, Any], *, as_waste: bool
) -> None:
    """Undo the order's sale movements. `as_waste` keeps the stock out but records it as
    waste (prepared food), so history shows why it is gone."""
    cur = await conn.execute(
        "select stock_item_id, -sum(quantity) from app.stock_movements"
        " where order_id = %s and type in ('sale', 'sale_reversal') group by stock_item_id"
        " having sum(quantity) < 0 order by stock_item_id",  # same lock order as _deduct_stock
        (order["id"],),
    )
    for sid, qty in await cur.fetchall():
        await conn.execute(
            "insert into app.stock_movements (tenant_id, outlet_id, stock_item_id, type, quantity,"
            " order_id, note, actor_type, actor_id) values (%s, %s, %s, 'sale_reversal', %s, %s,"
            " %s, %s, %s)",
            (
                ctx.tenant_id,
                order["outlet_id"],
                sid,
                qty,
                order["id"],
                ctx.reason,
                ctx.actor_type.value,
                ctx.actor_id,
            ),
        )
        if as_waste:
            await conn.execute(
                "insert into app.stock_movements (tenant_id, outlet_id, stock_item_id, type,"
                " quantity, order_id, note, actor_type, actor_id) values (%s, %s, %s, 'waste',"
                " %s, %s, %s, %s, %s)",
                (
                    ctx.tenant_id,
                    order["outlet_id"],
                    sid,
                    -qty,
                    order["id"],
                    "reversal: sudah diprepare",
                    ctx.actor_type.value,
                    ctx.actor_id,
                ),
            )


# Events ------------------------------------------------------------------------------


async def _event(
    conn: AsyncConnection,
    ctx: ActorContext,
    order: dict[str, Any],
    event: str,
    *,
    from_status: str | None = None,
    to_status: str | None = None,
    from_payment: str | None = None,
    to_payment: str | None = None,
    data: dict[str, Any] | None = None,
) -> None:
    await conn.execute(
        """
        insert into app.order_events (tenant_id, outlet_id, order_id, event, from_status,
          to_status, from_payment, to_payment, reason, data, actor_type, actor_id)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            ctx.tenant_id,
            order["outlet_id"],
            order["id"],
            event,
            from_status,
            to_status,
            from_payment,
            to_payment,
            ctx.reason,
            Jsonb(data or {}),
            ctx.actor_type.value,
            ctx.actor_id,
        ),
    )


# Public name for other order services (table web page, T-134).
record_event = _event


# Create ------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class CounterOrder:
    type: Literal["dine_in", "takeaway"]
    lines: list[LineInput]
    table_id: UUID | None = None
    payment: payments.PaymentInput | None = None
    to_open_bill: bool = False


async def _outlet(conn: AsyncConnection, outlet_id: UUID) -> dict[str, Any]:
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        "select id, order_prefix, payment_mode::text as payment_mode, timezone, delivery_fee,"
        " table_qr_mode::text as table_qr_mode from app.outlets where id = %s and is_active",
        (outlet_id,),
    )
    row = await cur.fetchone()
    if row is None:
        raise NotFoundError("outlet")
    return row


async def _check_table(conn: AsyncConnection, outlet_id: UUID, table_id: UUID | None) -> None:
    if table_id is None:
        return
    cur = await conn.execute(
        "select 1 from app.tables where id = %s and outlet_id = %s and is_active",
        (table_id, outlet_id),
    )
    if await cur.fetchone() is None:
        raise ValidationFailedError("unknown table", {"field": "table_id"})


async def create_counter_order(
    conn: AsyncConnection, ctx: ActorContext, outlet_id: UUID, draft: CounterOrder
) -> dict[str, Any]:
    """S1 "Buat order & terima bayar": dine-in at an open-bill outlet goes onto the table's
    bill (opened if needed); everything else is paid now (cash or QRIS)."""
    outlet = await _outlet(conn, outlet_id)
    if draft.type == "takeaway" and draft.table_id is not None:
        raise ValidationFailedError("a takeaway order has no table", {"field": "table_id"})
    await _check_table(conn, outlet_id, draft.table_id)
    open_bill_flow = draft.type == "dine_in" and outlet["payment_mode"] == "open_bill"
    if open_bill_flow:
        if not draft.to_open_bill or draft.payment is not None:
            raise ValidationFailedError(
                "dine-in at an open-bill outlet goes to the table's bill",
                {"field": "payment"},
            )
        if draft.table_id is None:
            raise ValidationFailedError("choose a table for the open bill", {"field": "table_id"})
    else:
        if draft.to_open_bill:
            raise ValidationFailedError("this order must be paid now", {"field": "payment"})
        if draft.payment is None:
            raise ValidationFailedError("choose a payment method", {"field": "payment"})

    priced = await quote(conn, outlet_id, draft.lines)
    bill_id = None
    if open_bill_flow:
        assert draft.table_id is not None  # noqa: S101
        bill_id = await bills_core.open_bill_for_table(conn, ctx, outlet_id, draft.table_id)

    order = await _insert_order(
        conn,
        ctx,
        outlet,
        priced,
        channel="counter",
        type=draft.type,
        table_id=draft.table_id,
        bill_id=bill_id,
        payment_mode=outlet["payment_mode"] if draft.type == "dine_in" else "pay_first",
        status="confirmed",
    )
    change = None
    if draft.payment is not None:
        result = await payments.capture(
            conn,
            ctx,
            outlet_id,
            draft.payment,
            amount=priced.quote.total,
            subtotal=priced.quote.subtotal,
            pb1_amount=priced.quote.pb1_amount,
            order_id=order["id"],
        )
        await mark_paid(
            conn,
            ctx,
            order,
            from_payment="unpaid",
            data={
                "method": result.method,
                "amount": result.amount,
                "cash_received": draft.payment.cash_received,
            },
        )
        change = result.change_due
    return {
        "id": order["id"],
        "order_no": order_label(outlet["order_prefix"], order["order_no"]),
        "status": order["status"],
        "payment_status": order["payment_status"],
        "subtotal": priced.quote.subtotal,
        "pb1_amount": priced.quote.pb1_amount,
        "total": priced.quote.total,
        "change_due": change,
        "bill_id": bill_id,
    }


@dataclass(frozen=True, slots=True)
class WebOrder:
    """Web chat "Pesan & bayar" (T-134 table QR, T-141 outlet link; FR2.3, FR2.6, FR2.13).

    A table order (`table_id` set) is channel `web_table`, dine-in or takeaway (C8 "Bawa pulang":
    the table is kept so staff know who ordered, but it does not occupy the table); an outlet
    link order (`table_id` None) is pickup or delivery, channel `web_online`, with a customer
    record and, for delivery, an address and the outlet's flat delivery fee."""

    table_id: UUID | None
    lines: list[LineInput]
    access_key_hash: str
    note: str | None = None
    customer_name: str | None = None
    expected_total: int | None = None
    fulfillment: Literal["pickup", "delivery"] | None = None
    delivery_address: str | None = None
    customer_id: UUID | None = None
    table_type: Literal["dine_in", "takeaway"] = "dine_in"


def table_qr_flow(outlet: dict[str, Any]) -> Literal["pay_first", "open_bill"]:
    """How a dine-in table QR order is handled (FR10.8, FR10.10): `open_bill` only when the
    outlet is open bill AND its "Order QR meja" setting is open bill."""
    if outlet["payment_mode"] == "open_bill" and outlet["table_qr_mode"] == "open_bill":
        return "open_bill"
    return "pay_first"


async def outlet_table_qr_flow(
    conn: AsyncConnection, outlet_id: UUID
) -> Literal["pay_first", "open_bill"]:
    return table_qr_flow(await _outlet(conn, outlet_id))


async def create_web_order(
    conn: AsyncConnection, ctx: ActorContext, outlet_id: UUID, draft: WebOrder
) -> dict[str, Any]:
    """Paid first with the outlet's static QRIS and not on an open bill (FR2.3, FR10.6) —
    except a dine-in table order when `table_qr_flow` is `open_bill` (FR10.10): it starts as
    `pending_acceptance`, off any bill, until staff accept it (`accept_into_bill`). Prices,
    PB1, and the delivery fee come from the server; `expected_total` (what the page showed)
    must still match."""
    outlet = await _outlet(conn, outlet_id)
    if draft.table_id is not None:
        await _check_table(conn, outlet_id, draft.table_id)
        channel: Channel = "web_table"
        order_type: OrderType = draft.table_type
    else:
        if draft.fulfillment not in ("pickup", "delivery"):
            raise ValidationFailedError("choose pickup or delivery", {"field": "fulfillment"})
        if draft.customer_id is None:
            raise ValidationFailedError("name and phone are required", {"field": "customer"})
        if draft.fulfillment == "delivery" and not draft.delivery_address:
            raise ValidationFailedError("address is required", {"field": "address"})
        channel, order_type = "web_online", draft.fulfillment
    fee = outlet["delivery_fee"] if order_type == "delivery" else 0
    priced = await quote(conn, outlet_id, draft.lines, delivery_fee=fee)
    if draft.expected_total is not None and draft.expected_total != priced.quote.total:
        raise ConflictError(
            "price_changed",
            "prices changed since the menu was loaded",
            {
                "quote": {
                    "subtotal": priced.quote.subtotal,
                    "pb1_amount": priced.quote.pb1_amount,
                    "delivery_fee": priced.quote.delivery_fee,
                    "total": priced.quote.total,
                }
            },
        )
    flow: Literal["pay_first", "open_bill"] = (
        table_qr_flow(outlet) if channel == "web_table" and order_type == "dine_in" else "pay_first"
    )
    order = await _insert_order(
        conn,
        ctx,
        outlet,
        priced,
        channel=channel,
        type=order_type,
        table_id=draft.table_id,
        bill_id=None,
        payment_mode=flow,
        status="pending_acceptance" if flow == "open_bill" else "pending_payment",
        extra={
            "access_key_hash": draft.access_key_hash,
            "note": draft.note,
            # Personal data is stored encrypted (app.core.crypto, glossary §10).
            "customer_name": crypto.encrypt(draft.customer_name, "orders.customer_name"),
            "customer_id": draft.customer_id,
            "delivery_address": crypto.encrypt(
                draft.delivery_address if order_type == "delivery" else None,
                "orders.delivery_address",
            ),
        },
    )
    return {
        "id": order["id"],
        "order_no": order_label(outlet["order_prefix"], order["order_no"]),
        "status": order["status"],
        "payment_status": order["payment_status"],
        "subtotal": priced.quote.subtotal,
        "pb1_amount": priced.quote.pb1_amount,
        "delivery_fee": priced.quote.delivery_fee,
        "total": priced.quote.total,
        "flow": flow,
    }


async def _insert_order(
    conn: AsyncConnection,
    ctx: ActorContext,
    outlet: dict[str, Any],
    priced: PricedOrder,
    *,
    channel: Channel,
    type: OrderType,
    table_id: UUID | None,
    bill_id: UUID | None,
    payment_mode: str,
    status: str,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    order_id = uuid4()
    extra = extra or {}
    cur = await conn.execute("select app.next_order_no(%s)", (outlet["id"],))
    order_no = (await cur.fetchone())[0]  # type: ignore[index]
    q = priced.quote
    await conn.execute(
        """
        insert into app.orders (id, tenant_id, outlet_id, order_no, channel, type, payment_mode,
          status, table_id, bill_id, subtotal, pb1_rate_bps, pb1_amount, delivery_fee, total,
          created_by_actor, created_by_id, access_key_hash, note, customer_name, customer_id,
          delivery_address)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
          %s, %s)
        """,
        (
            order_id,
            ctx.tenant_id,
            outlet["id"],
            order_no,
            channel,
            type,
            payment_mode,
            status,
            table_id,
            bill_id,
            q.subtotal,
            q.pb1_rate_bps,
            q.pb1_amount,
            q.delivery_fee,
            q.total,
            ctx.actor_type.value,
            ctx.actor_id,
            extra.get("access_key_hash"),
            extra.get("note"),
            extra.get("customer_name"),
            extra.get("customer_id"),
            extra.get("delivery_address"),
        ),
    )
    for line in priced.lines:
        item_id = uuid4()
        await conn.execute(
            "insert into app.order_items (id, tenant_id, outlet_id, order_id, product_id, name,"
            " unit_price, quantity, line_total, note) values (%s, %s, %s, %s, %s, %s, %s, %s, %s,"
            " %s)",
            (
                item_id,
                ctx.tenant_id,
                outlet["id"],
                order_id,
                line.product_id,
                line.name,
                line.unit_price,
                line.quantity,
                line.line_total,
                line.note,
            ),
        )
        for addon in line.addons:
            await conn.execute(
                "insert into app.order_item_addons (tenant_id, order_item_id, addon_option_id,"
                " name, price) values (%s, %s, %s, %s, %s)",
                (ctx.tenant_id, item_id, addon.option_id, addon.name, addon.price),
            )
    order = {
        "id": order_id,
        "outlet_id": outlet["id"],
        "order_no": order_no,
        "status": status,
        "payment_status": "unpaid",
    }
    await _deduct_stock(conn, ctx, outlet["id"], order_id, priced.lines)
    await _event(
        conn,
        ctx,
        order,
        "created",
        to_status=status,
        data={"channel": channel, "type": type, "total": q.total},
    )
    return order


# Status changes ------------------------------------------------------------------------


_ORDER_SELECT = """
select o.id, o.outlet_id, o.order_no, o.channel::text as channel, o.type::text as type,
       o.payment_mode::text as payment_mode, o.status::text as status,
       o.payment_status::text as payment_status, o.table_id, o.bill_id, o.subtotal,
       o.pb1_rate_bps, o.pb1_amount, o.delivery_fee, o.total, o.created_at,
       o.customer_name, o.note, o.delivery_address, c.phone as customer_phone_enc,
       ou.order_prefix, ou.timezone, ou.unpaid_timeout_minutes,
       t.name as table_name, b.guest_name, pp.id as pending_proof_id,
       pp.kind as pending_proof_kind, pp.received_at as pending_proof_at
from app.orders o
join app.outlets ou on ou.id = o.outlet_id
left join app.tables t on t.id = o.table_id
left join app.bills b on b.id = o.bill_id
left join app.customers c on c.id = o.customer_id
left join lateral (
  select p.id, p.kind, p.received_at from app.payment_proofs p
  where p.order_id = o.id and p.status = 'pending' order by p.received_at desc limit 1
) pp on true
"""
_ORDER_SQL = _ORDER_SELECT + "where o.id = %s"


async def _load(conn: AsyncConnection, order_id: UUID, *, lock: bool = False) -> dict[str, Any]:
    cur = conn.cursor(row_factory=dict_row)
    if lock:
        await cur.execute("select 1 from app.orders where id = %s for update", (order_id,))
    await cur.execute(_ORDER_SQL, (order_id,))
    row = await cur.fetchone()
    if row is None:
        raise NotFoundError("order")
    return row


FINAL_STATUSES = order_flow.FINAL
WEB_CHANNELS = ("web_table", "web_online")


async def load_for_update(conn: AsyncConnection, order_id: UUID) -> dict[str, Any]:
    """The order row (with outlet prefix and time zone), locked for a payment decision."""
    return await _load(conn, order_id, lock=True)


async def mark_paid(
    conn: AsyncConnection,
    ctx: ActorContext,
    order: dict[str, Any],
    *,
    from_payment: str,
    data: dict[str, Any],
) -> None:
    """Payment confirmed (the ledger was posted by `payments.capture`). An order waiting for
    payment (pay-first, online) becomes `confirmed` at the same moment (glossary §5)."""
    await conn.execute(
        "update app.orders set payment_status = 'paid',"
        " status = case when status = 'pending_payment' then 'confirmed' else status end"
        " where id = %s",
        (order["id"],),
    )
    await _event(
        conn, ctx, order, "payment_changed", from_payment=from_payment, to_payment="paid", data=data
    )
    if order["status"] == "pending_payment":
        await _event(
            conn, ctx, order, "status_changed", from_status="pending_payment", to_status="confirmed"
        )
        order["status"] = "confirmed"
    order["payment_status"] = "paid"


async def cancel_rejected_proof(
    conn: AsyncConnection, ctx: ActorContext, order: dict[str, Any], proof_id: UUID
) -> None:
    """S4 rejection: cancelled at once, payment back to `unpaid`, stock returned, no ledger.
    `ctx.reason` carries the rejection reason (required on the event)."""
    await _return_stock(conn, ctx, order, as_waste=False)
    await conn.execute(
        "update app.orders set status = 'cancelled', payment_status = 'unpaid' where id = %s",
        (order["id"],),
    )
    await _event(
        conn,
        ctx,
        order,
        "proof_rejected",
        from_status=order["status"],
        to_status="cancelled",
        from_payment="proof_submitted",
        to_payment="unpaid",
        data={"proof_id": str(proof_id), "stock": "returned"},
    )


async def transition(
    conn: AsyncConnection, ctx: ActorContext, order_id: UUID, to_status: str
) -> dict[str, Any]:
    order = await _load(conn, order_id, lock=True)
    if to_status not in order_flow.next_statuses(order):
        raise ConflictError(
            "invalid_transition",
            f"cannot move from {order['status']} to {to_status}",
            {
                "from": order["status"],
                "to": to_status,
                "allowed_actions": order_flow.allowed_actions(order),
            },
        )
    await conn.execute("update app.orders set status = %s where id = %s", (to_status, order_id))
    await _event(
        conn, ctx, order, "status_changed", from_status=order["status"], to_status=to_status
    )
    return await detail(conn, order_id)


async def cancel(
    conn: AsyncConnection,
    ctx: ActorContext,
    order_id: UUID,
    reason: str | None,
    *,
    allow_pending_acceptance: bool = False,
) -> dict[str, Any]:
    """Cancel an unpaid order: stock returns (S3 "Batalkan"). With `allow_pending_acceptance`
    (the customer in the web chat, or the timeout) a table QR order waiting for staff (FR10.10)
    is cancelled too; staff use `reject`, which needs a reason."""
    order = await _load(conn, order_id, lock=True)
    waiting = allow_pending_acceptance and order["status"] == "pending_acceptance"
    if not waiting and "cancel" not in order_flow.allowed_actions(order):
        raise ConflictError(
            "invalid_transition",
            "only unpaid open orders can be cancelled; use reversal",
            {"allowed_actions": order_flow.allowed_actions(order)},
        )
    ctx = ctx.with_reason(reason) if reason and reason.strip() else ctx
    await _return_stock(conn, ctx, order, as_waste=False)
    await conn.execute("update app.orders set status = 'cancelled' where id = %s", (order_id,))
    await _event(
        conn,
        ctx,
        order,
        "status_changed",
        from_status=order["status"],
        to_status="cancelled",
        data={"stock": "returned"},
    )
    if order["bill_id"]:
        await bills_core.void_if_empty(conn, order["bill_id"])
    return await detail(conn, order_id)


async def _pending_acceptance(conn: AsyncConnection, order_id: UUID) -> dict[str, Any]:
    order = await _load(conn, order_id, lock=True)
    if order["status"] != "pending_acceptance":
        raise ConflictError(
            "invalid_transition",
            f"only an order waiting for acceptance can be accepted or rejected ({order['status']})",
            {"from": order["status"], "allowed_actions": order_flow.allowed_actions(order)},
        )
    return order


async def accept_into_bill(
    conn: AsyncConnection, ctx: ActorContext, order_id: UUID
) -> dict[str, Any]:
    """S2b "Terima · masuk bill" (FR10.10): the table QR order joins the table's open bill,
    which is opened if the table has none (one open bill per table, row-locked), and becomes
    `confirmed`, then follows the open-bill flow."""
    order = await _pending_acceptance(conn, order_id)
    if order["table_id"] is None:  # the channel check guarantees a table; defensive
        raise ConflictError("invalid_transition", "this order has no table")
    bill_id = await bills_core.open_bill_for_table(conn, ctx, order["outlet_id"], order["table_id"])
    await conn.execute(
        "update app.orders set bill_id = %s, status = 'confirmed' where id = %s",
        (bill_id, order_id),
    )
    await _event(
        conn,
        ctx,
        order,
        "accepted_into_bill",
        from_status="pending_acceptance",
        to_status="confirmed",
        data={"bill_id": str(bill_id)},
    )
    return await detail(conn, order_id)


async def reject(
    conn: AsyncConnection, ctx: ActorContext, order_id: UUID, reason: str
) -> dict[str, Any]:
    """S2b "Tolak" (FR10.10): reason required; cancelled, stock returned, no bill touched.
    The chat shows the reason (C7b)."""
    reason = (reason or "").strip()
    if not reason:
        raise ValidationFailedError("a reason is required", {"field": "reason"})
    ctx = ctx.with_reason(reason)
    order = await _pending_acceptance(conn, order_id)
    await _return_stock(conn, ctx, order, as_waste=False)
    await conn.execute("update app.orders set status = 'cancelled' where id = %s", (order_id,))
    await _event(
        conn,
        ctx,
        order,
        "rejected",
        from_status="pending_acceptance",
        to_status="cancelled",
        data={"stock": "returned"},
    )
    return await detail(conn, order_id)


async def reverse(
    conn: AsyncConnection,
    ctx: ActorContext,
    order_id: UUID,
    reason: str,
    ingredients: Literal["waste", "return"] | None,
) -> dict[str, Any]:
    """Reverse a paid order (S3): reason required, refund ledger entry, stock returned or
    recorded as waste. Money goes back to the customer outside the system."""
    ctx = ctx.with_reason(reason)
    order = await _load(conn, order_id, lock=True)
    if "reversal" not in order_flow.allowed_actions(order):
        raise ConflictError("invalid_transition", "only paid orders can be reversed")
    ingredients = ingredients or order_flow.default_ingredients(order["status"])
    cur = await conn.execute(
        "select method::text from app.payments where order_id = %s or bill_id = %s limit 1",
        (order_id, order["bill_id"]),
    )
    pay = await cur.fetchone()
    method = pay[0] if pay else "cash"
    await _return_stock(conn, ctx, order, as_waste=ingredients == "waste")
    await payments.post_refund(
        conn,
        ctx,
        order["outlet_id"],
        order_id=order_id,
        amount=order["total"],
        pb1_portion=order["pb1_amount"],
        method=method,
    )
    await conn.execute(
        "update app.orders set status = 'cancelled', payment_status = 'refunded' where id = %s",
        (order_id,),
    )
    await _event(
        conn,
        ctx,
        order,
        "reversed",
        from_status=order["status"],
        to_status="cancelled",
        from_payment="paid",
        to_payment="refunded",
        data={"ingredients": ingredients, "refund": order["total"], "method": method},
    )
    result = await detail(conn, order_id)
    result["refund"] = {"amount": order["total"], "method": method}
    return result


# Reads -------------------------------------------------------------------------------------


async def _items(conn: AsyncConnection, order_ids: list[UUID]) -> dict[UUID, list[dict[str, Any]]]:
    if not order_ids:
        return {}
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select i.order_id, i.id, i.product_id, i.name, i.unit_price, i.quantity, i.line_total,
               i.note,
               coalesce(json_agg(json_build_object('name', a.name, 'price', a.price))
                        filter (where a.id is not null), '[]') as addons
        from app.order_items i
        left join app.order_item_addons a on a.order_item_id = i.id
        where i.order_id = any(%s)
        group by i.id order by i.name
        """,
        (order_ids,),
    )
    out: dict[UUID, list[dict[str, Any]]] = defaultdict(list)
    for r in await cur.fetchall():
        out[r.pop("order_id")].append(r)
    return out


async def _payment_methods(
    conn: AsyncConnection, orders: list[dict[str, Any]]
) -> dict[UUID, dict[str, Any]]:
    """Per order: the payment that settled it (its own, or its bill's), with whether a QRIS
    payment has been cross-checked against the receiving account (S2 "Cek →"). A QRIS
    payment accepted from a proof in S4 was checked there."""
    ids = [o["id"] for o in orders]
    bill_ids = [o["bill_id"] for o in orders if o["bill_id"]]
    cur = await conn.execute(
        """
        select p.order_id, p.bill_id, p.id, p.method::text,
               c.payment_id is not null
                 or exists (select 1 from app.payment_proofs pp
                            where pp.order_id = p.order_id and pp.status = 'accepted')
        from app.payments p
        left join app.qris_checks c on c.payment_id = p.id
        where p.order_id = any(%s) or p.bill_id = any(%s)
        """,
        (ids, bill_ids),
    )
    by_order: dict[UUID, dict[str, Any]] = {}
    by_bill: dict[UUID, dict[str, Any]] = {}
    for order_id, bill_id, payment_id, method, checked in await cur.fetchall():
        info = {"payment_id": payment_id, "method": method, "checked": bool(checked)}
        if order_id:
            by_order[order_id] = info
        else:
            by_bill[bill_id] = info
    return {o["id"]: by_order.get(o["id"]) or by_bill.get(o["bill_id"]) for o in orders}  # type: ignore[misc]


def _summary(items: list[dict[str, Any]]) -> str:
    """S2 card line: "2x Es Kopi Susu (kurang manis), 1x Roti Bakar". The kitchen note is per
    item (Q2a/Q3 "Catatan untuk dapur"), so it follows the item it belongs to."""
    return ", ".join(
        f"{i['quantity']}× {i['name']}" + (f" ({i['note']})" if i.get("note") else "")  # noqa: RUF001
        for i in items
    )


async def detail(conn: AsyncConnection, order_id: UUID) -> dict[str, Any]:
    order = await _load(conn, order_id)
    items = (await _items(conn, [order_id])).get(order_id, [])
    payment = (await _payment_methods(conn, [order])).get(order_id)
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select e.created_at as at, e.event as kind, e.from_status::text as "from",
               e.to_status::text as "to", e.from_payment::text as from_payment,
               e.to_payment::text as to_payment, e.reason, e.data,
               e.actor_type::text as actor_type, u.display_name as actor_name,
               u.role::text as actor_role
        from app.order_events e left join app.users u on u.id = e.actor_id
        where e.order_id = %s order by e.id
        """,
        (order_id,),
    )
    events = await cur.fetchall()
    for e in events:
        e["actor"] = {
            "type": e.pop("actor_type"),
            "name": e.pop("actor_name"),
            "role": e.pop("actor_role"),
        }
    return {
        **_card(order, items, payment),
        "items": items,
        "subtotal": order["subtotal"],
        "pb1_rate_bps": order["pb1_rate_bps"],
        "pb1_amount": order["pb1_amount"],
        "delivery_fee": order["delivery_fee"],
        "timezone": order["timezone"],
        "events": events,
    }


def _card(
    order: dict[str, Any], items: list[dict[str, Any]], payment: dict[str, Any] | None
) -> dict[str, Any]:
    method = payment["method"] if payment else None
    # Only a paid QRIS order still waiting for the cross-check offers "qris_check".
    qris_checked = (
        payment["checked"]
        if payment and method == "qris" and order["payment_status"] == "paid"
        else None
    )
    order = {**order, "qris_unchecked": qris_checked is False}
    claimed = order.get("pending_proof_kind") == "customer_claim"
    return {
        "id": order["id"],
        "order_no": order_label(order["order_prefix"], order["order_no"]),
        "channel": order["channel"],
        "type": order["type"],
        "payment_mode": order["payment_mode"],
        "status": order["status"],
        "payment_status": order["payment_status"],
        "payment_method": method,
        "payment_id": payment["payment_id"] if payment else None,
        "qris_checked": qris_checked,
        "table": order["table_name"],
        "customer_name": crypto.decrypt(order.get("customer_name"), "orders.customer_name")
        or order.get("guest_name"),
        # Web chat orders from the outlet link: who to call and where to deliver (S2, T-146).
        # Both are cleared once the order is finished (FR12.2); stored encrypted.
        "customer_phone": crypto.decrypt(order.get("customer_phone_enc"), "customers.phone"),
        "delivery_address": crypto.decrypt(
            order.get("delivery_address"), "orders.delivery_address"
        ),
        "note": order.get("note"),
        # S2 web-order card: "Pelanggan bilang sudah bayar · 12:44" → S4 review of this proof.
        "proof_id": order.get("pending_proof_id"),
        "payment_claimed_at": order.get("pending_proof_at") if claimed else None,
        "item_summary": _summary(items),
        "total": order["total"],
        "bill_id": order["bill_id"],
        "created_at": order["created_at"],
        "auto_cancel_at": auto_cancel_at(order),
        "allowed_actions": order_flow.allowed_actions(order),
    }


def auto_cancel_at(order: dict[str, Any]) -> datetime | None:
    """When an unpaid web chat order (or a table QR order not yet accepted, FR10.10) is
    cancelled (FR10.4): created + the outlet's limit. Other channels have none."""
    if (
        order["channel"] not in WEB_CHANNELS
        or order["status"] not in ("pending_payment", "pending_acceptance")
        or order["payment_status"] != "unpaid"
    ):
        return None
    return order["created_at"] + timedelta(minutes=order["unpaid_timeout_minutes"])


BOARD_COLUMNS = (
    "awaiting_acceptance",
    "awaiting_payment",
    "confirmed",
    "preparing",
    "ready",
    "done_today",
)


def _column(order: dict[str, Any]) -> str:
    status = order["status"]
    if status == "pending_acceptance":
        return "awaiting_acceptance"  # S2b "Perlu diterima" (FR10.10)
    if status == "pending_payment":
        return "awaiting_payment"
    if status in ("ready", "out_for_delivery", "served"):
        return "ready"
    if status in ("completed", "cancelled"):
        return "done_today"
    return status


async def board(
    conn: AsyncConnection,
    outlet_id: UUID,
    *,
    channel: str | None = None,
    type: str | None = None,
    q: str | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """S2: active orders by column, plus orders finished today (outlet-local day)."""
    cur = await conn.execute("select timezone from app.outlets where id = %s", (outlet_id,))
    tz = (await cur.fetchone())[0]  # type: ignore[index]
    start, _ = local_day_bounds(local_date(datetime.now(UTC), tz), tz)
    dcur = conn.cursor(row_factory=dict_row)
    await dcur.execute(
        _ORDER_SELECT
        + """
        where o.outlet_id = %s
          and (o.status not in ('completed', 'cancelled') or o.updated_at >= %s)
          and (%s::text is null or o.channel::text = %s)
          and (%s::text is null or o.type::text = %s)
        order by o.created_at
        """,
        (outlet_id, start, channel, channel, type, type),
    )
    orders = await dcur.fetchall()
    items = await _items(conn, [o["id"] for o in orders])
    methods = await _payment_methods(conn, orders) if orders else {}
    needle = (q or "").strip().lower().lstrip("#")
    previews = await _bill_previews(
        conn, outlet_id, [o for o in orders if o["status"] == "pending_acceptance"]
    )
    columns: dict[str, list[dict[str, Any]]] = {c: [] for c in BOARD_COLUMNS}
    for o in orders:
        card = _card(o, items.get(o["id"], []), methods.get(o["id"]))
        if o["status"] == "pending_acceptance":
            card["bill_preview"] = previews.get(o["table_id"])
        haystack = f"{card['order_no']} {card['table'] or ''} {card['customer_name'] or ''}".lower()
        if needle and needle not in haystack:
            continue
        columns[_column(o)].append(card)
    columns["done_today"].reverse()
    return columns


async def _bill_previews(
    conn: AsyncConnection, outlet_id: UUID, pending: list[dict[str, Any]]
) -> dict[UUID, dict[str, Any] | None]:
    """S2b: per table of a waiting QR order, the table's open bill (running total with PB1 once
    on the bill, live order count), or None → "Terima membuka bill baru"."""
    table_ids = list({o["table_id"] for o in pending if o["table_id"]})
    if not table_ids:
        return {}
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select b.table_id, b.id as bill_id,
               coalesce(sum(o.subtotal) filter (where o.status <> 'cancelled'), 0) as subtotal,
               count(o.id) filter (where o.status <> 'cancelled') as order_count
        from app.bills b left join app.orders o on o.bill_id = b.id
        where b.outlet_id = %s and b.status = 'open' and b.table_id = any(%s)
        group by b.id
        """,
        (outlet_id, table_ids),
    )
    rows = await cur.fetchall()
    pb1 = await outlet_pb1(conn, outlet_id) if rows else None
    out: dict[UUID, dict[str, Any] | None] = dict.fromkeys(table_ids)
    for r in rows:
        out[r["table_id"]] = {
            "bill_id": r["bill_id"],
            "running_total": quote_totals(int(r["subtotal"]), pb1).total,  # type: ignore[arg-type]
            "order_count": r["order_count"],
        }
    return out

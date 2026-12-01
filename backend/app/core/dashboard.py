"""Owner dashboard queries — O2 Dashboard tab Ringkasan + keramaian (T-071, T-123).

Contract: docs/architecture/screen-endpoint-map.md → O2.

Periods are outlet-local (glossary §3): "today" at a WIB outlet and at a WITA outlet are each
outlet's own calendar day, week, month, or year, so an all-outlets figure sums those periods.

What counts (one time basis for every card, product owner decision 2026-11-20):
- Everything follows the outlet-local time the **order was created**. Order counts (orders,
  cash/QRIS split, delivery orders, channel mix, orders per hour, the busyness map) count paid
  orders (``payment_status = paid``, not cancelled), like "Item terlaris".
- Money (revenue, PB1, delivery fee, payment-method amounts and transactions) comes from the
  ledger, but each row is dated by its order's creation time (an open bill's rows by the time
  the bill was opened), not by the payment date. A bill opened at 23:30 and paid at 00:20
  counts on the first day, and a refund lowers the day of the order it refunds. So the
  dashboard can differ from O9 (which follows the payment date) around midnight.
- A refund row is the order total given back: menu revenue + PB1 (``pb1_portion``) + the
  order's delivery fee, each subtracted from its own tile.
- Busy and quiet hours (T-123): an hour of the day is busy when its orders are at least 130%
  of the average per shown hour in the period, quiet when at most 60%. Shown hours are the
  opening hours plus any hour that had orders; for today, hours that have not started yet
  are left out. The header filter ``hours=busy|quiet`` keeps only those hours.
"""

from __future__ import annotations

import base64
import re
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from psycopg import AsyncConnection
from psycopg.rows import dict_row

from app.core import crypto
from app.core.errors import NotFoundError, ValidationFailedError
from app.core.occupancy import OCCUPIED_SQL
from app.core.orders import _items as order_items
from app.core.orders import _summary as item_summary
from app.core.orders import order_label
from app.core.reports import change_pct, previous_period
from app.core.stock import stock_status

# O2 "Komposisi per kanal": the MVP channels always, plus the Phase 3 WhatsApp channels only
# when an order has one, so the shares always add up to 100% of `kpis.orders`.
MIX_CHANNELS = ("web_online", "web_table", "counter")
PHASE3_CHANNELS = ("whatsapp_online", "whatsapp_table")

TopItemsPeriod = Literal["day", "month", "year"]
TOP_ITEMS_LIMIT = 5

# Paid orders only: unpaid and proof-submitted orders are not sales yet, a cancelled order
# never counts, and a reversed paid order becomes `refunded` (glossary §5), so it drops out.
# Add-on variants are grouped under their menu item; `line_total` already includes add-ons
# and excludes PB1 and the delivery fee.
_TOP_ITEMS_SQL = """
select p.id as product_id, p.name, sum(oi.quantity)::int as quantity_sold,
       sum(oi.line_total)::bigint as revenue
from app.order_items oi
join app.orders o on o.id = oi.order_id and o.outlet_id = oi.outlet_id
join app.outlets ol on ol.id = o.outlet_id
join app.products p on p.id = oi.product_id
where o.payment_status = 'paid'
  and o.status <> 'cancelled'
  and (%(outlet_id)s::uuid is null or o.outlet_id = %(outlet_id)s::uuid)
  and o.created_at >= (
    date_trunc(%(unit)s, now() at time zone ol.timezone) at time zone ol.timezone
  )
group by p.id, p.name
order by quantity_sold desc, revenue desc, p.name
limit %(limit)s
"""


async def top_items(
    conn: AsyncConnection, *, outlet_id: UUID | None, period: TopItemsPeriod
) -> list[dict[str, Any]]:
    """Top 5 menu items by quantity sold since the start of the outlet-local day, month, or
    year; ties go to the higher revenue. RLS limits the rows to the caller's tenant."""
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        _TOP_ITEMS_SQL, {"outlet_id": outlet_id, "unit": period, "limit": TOP_ITEMS_LIMIT}
    )
    return await cur.fetchall()


# --- O2 tab Ringkasan: GET /owner/dashboard ------------------------------------------------

DashboardPeriod = Literal["today", "week", "month", "range"]
# O2b drill-down: the header periods plus "year" (an Item terlaris row with "Tahun ini").
OrdersPeriod = Literal["today", "week", "month", "year", "range"]
HoursFilter = Literal["all", "busy", "quiet"]
CrowdLevel = Literal["ramai", "normal", "sepi"]

# T-123 thresholds. The wireframe calls them placeholders (WIREFRAME-TRACEABILITY open points);
# change them here only.
BUSY_PCT = 130  # an hour is busy at >= 130% of the average orders per opening hour
QUIET_PCT = 60  # and quiet at <= 60%
CROWD_RAMAI_PCT = 75  # current crowd: tables occupied >= 75% → Ramai
CROWD_SEPI_PCT = 30  # <= 30% → Sepi; in between → Normal
MAP_WEEKS = 4  # busyness map: average over the last 4 complete weeks
# Seated guests and tables in use (open dine-in orders or open bills, `app.core.occupancy`, the
# same rule as booking availability, FR9.11) make an outlet crowded now. Ones older than 12 hours
# are left out, so a table nobody closed does not keep an outlet "Ramai" for days.
ACTIVE_STATUSES = ("confirmed", "preparing", "ready", "out_for_delivery")
ACTIVE_WINDOW = timedelta(hours=12)
MAX_RANGE_DAYS = 92  # "Rentang": at most about three months, so the queries stay bounded


def period_range(
    today: date, period: OrdersPeriod, custom: tuple[date, date] | None = None
) -> tuple[date, date]:
    """Today, this week (from Monday), this month, or this year, up to and including today;
    or the custom range ("Rentang") as given."""
    if period == "range":
        if custom is None:  # check_range runs first
            raise ValidationFailedError("from and to are required for period=range")
        return custom
    if period == "week":
        return today - timedelta(days=today.weekday()), today
    if period == "month":
        return today.replace(day=1), today
    if period == "year":
        return today.replace(month=1, day=1), today
    return today, today


def previous_range(
    today: date, period: DashboardPeriod, custom: tuple[date, date] | None = None
) -> tuple[date, date]:
    """What the revenue tile compares with: yesterday, the same days of last week, the same
    days of last month ("▲ 8% vs kemarin"), or for a custom range the O9 rule
    (`previous_period`)."""
    if period == "range":
        return previous_period(*period_range(today, period, custom))
    if period == "week":
        start, end = period_range(today, period)
        return start - timedelta(days=7), end - timedelta(days=7)
    if period == "month":
        return previous_period(*period_range(today, period))
    return today - timedelta(days=1), today - timedelta(days=1)


def check_range(
    period: str, date_from: date | None, date_to: date | None, latest_today: date
) -> tuple[date, date] | None:
    """`period=range` needs `from` and `to`: from <= to, at most MAX_RANGE_DAYS days, and `to`
    not after today (the latest outlet-local today among the selected outlets). Other
    periods ignore both."""
    if period != "range":
        return None
    if date_from is None:
        raise ValidationFailedError("from is required for period=range", {"field": "from"})
    if date_to is None:
        raise ValidationFailedError("to is required for period=range", {"field": "to"})
    if date_from > date_to:
        raise ValidationFailedError("from must not be after to", {"field": "from"})
    if date_to > latest_today:
        raise ValidationFailedError("to must not be after today", {"field": "to"})
    if (date_to - date_from).days + 1 > MAX_RANGE_DAYS:
        raise ValidationFailedError(
            f"a range covers at most {MAX_RANGE_DAYS} days", {"field": "from"}
        )
    return date_from, date_to


def open_hours(rows: Iterable[Mapping[str, Any]]) -> dict[int, set[int]]:
    """ISO weekday → local hours (0..23) the outlet is open for at least part of the hour.
    An outlet that closes after midnight (``closes_at <= opens_at``) has the hours after
    midnight on the next weekday."""
    out: dict[int, set[int]] = defaultdict(set)
    for r in rows:
        opens = r["opens_at"].hour * 60 + r["opens_at"].minute
        closes = r["closes_at"].hour * 60 + r["closes_at"].minute
        day = int(r["weekday"])
        if closes > opens:
            out[day].update(h for h in range(24) if h * 60 < closes and (h + 1) * 60 > opens)
        else:
            out[day].update(h for h in range(24) if (h + 1) * 60 > opens)
            out[day % 7 + 1].update(h for h in range(24) if h * 60 < closes)
    return out


def circular_order(hours: Iterable[int]) -> list[int]:
    """Hours in day order starting after the longest closed stretch, so an outlet open
    18:00-02:00 reads 18 … 23, 00, 01 (not 00, 01, 18 …)."""
    ordered = sorted(set(hours))
    if len(ordered) < 2:
        return ordered
    gaps = [((ordered[(i + 1) % len(ordered)] - h) % 24 or 24, i) for i, h in enumerate(ordered)]
    start = (max(gaps)[1] + 1) % len(ordered)
    return ordered[start:] + ordered[:start]


def mark_hours(counts: Mapping[int, int], hours: Iterable[int]) -> list[dict[str, Any]]:
    """Orders per hour with busy/quiet marks against the average over the shown hours."""
    shown = circular_order(hours)
    total = sum(counts.get(h, 0) for h in shown)
    out = []
    for h in shown:
        n = counts.get(h, 0)
        mark = None
        if total:
            # n >= BUSY_PCT% of (total / len(shown)), in integers.
            if n * 100 * len(shown) >= BUSY_PCT * total:
                mark = "busy"
            elif n * 100 * len(shown) <= QUIET_PCT * total:
                mark = "quiet"
        out.append({"hour": h, "orders": n, "mark": mark})
    return out


def hour_summary(series: list[dict[str, Any]], mark: str) -> dict[str, Any]:
    total = sum(s["orders"] for s in series)
    picked = [s for s in series if s["mark"] == mark]
    orders = sum(s["orders"] for s in picked)
    return {
        "hours": [s["hour"] for s in picked],
        "orders": orders,
        "share_pct": round(orders * 100 / total) if total else 0,
    }


def crowd_level(occupied: int, total_tables: int, active: int, usual: float) -> CrowdLevel:
    """Ramai / Normal / Sepi now. With tables: by the share of tables occupied. Without tables
    (takeaway-only outlet): active orders against the usual orders for this weekday and hour
    (the busyness-map average), with the busy/quiet thresholds."""
    if total_tables:
        pct = occupied * 100 / total_tables
        if pct >= CROWD_RAMAI_PCT:
            return "ramai"
        return "sepi" if pct <= CROWD_SEPI_PCT else "normal"
    if usual <= 0:
        return "normal" if active else "sepi"
    if active * 100 >= BUSY_PCT * usual:
        return "ramai"
    return "sepi" if active * 100 <= QUIET_PCT * usual else "normal"


_RANGES = (
    "unnest(%(ids)s::uuid[], %(froms)s::date[], %(tos)s::date[]) as r(outlet_id, d_from, d_to)"
)
_PAID = "o.payment_status = 'paid' and o.status <> 'cancelled'"
_LOCAL_DATE = "(o.created_at at time zone ol.timezone)::date"
_LOCAL_HOUR = "extract(hour from o.created_at at time zone ol.timezone)::int"
# Money rows are dated by their order's creation time (an open bill's by when it was opened).
_ANCHOR = "coalesce(o.created_at, b.opened_at)"
_ANCHOR_DATE = f"({_ANCHOR} at time zone ol.timezone)::date"
_ANCHOR_HOUR = f"extract(hour from {_ANCHOR} at time zone ol.timezone)::int"


def _range_params(outlets: list[dict[str, Any]], key: str) -> dict[str, Any]:
    return {
        "ids": [o["id"] for o in outlets],
        "froms": [o[key][0] for o in outlets],
        "tos": [o[key][1] for o in outlets],
    }


async def _load_outlets(conn: AsyncConnection, outlet_id: UUID | None) -> list[dict[str, Any]]:
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        "select id, name, timezone from app.outlets"
        " where is_active and (%(o)s::uuid is null or id = %(o)s) order by created_at",
        {"o": outlet_id},
    )
    outlets = await cur.fetchall()
    await cur.execute(
        "select outlet_id, weekday, opens_at, closes_at from app.outlet_opening_hours"
        " where outlet_id = any(%s)",
        ([o["id"] for o in outlets],),
    )
    hours: dict[UUID, list[dict[str, Any]]] = defaultdict(list)
    for r in await cur.fetchall():
        hours[r["outlet_id"]].append(r)
    for o in outlets:
        o["open"] = open_hours(hours[o["id"]])
    return outlets


def _hours_in(outlets: list[dict[str, Any]], key: str) -> set[int]:
    """Every hour any selected outlet is open on any day of its range. On the outlet's today,
    only hours that have started: future hours have no orders yet and would pull the
    average down (and all show as quiet)."""
    out: set[int] = set()
    for o in outlets:
        day, end = o[key]
        while day <= end:
            hours = o["open"].get(day.isoweekday(), set())
            if day == o["today"]:
                hours = {h for h in hours if h <= o["now_hour"]}
            out |= hours
            day += timedelta(days=1)
    return out


async def _orders_per_hour(
    conn: AsyncConnection, outlets: list[dict[str, Any]], key: str
) -> list[dict[str, Any]]:
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        f"""
        select {_LOCAL_HOUR} as hour, count(*)::int as orders
        from app.orders o
        join app.outlets ol on ol.id = o.outlet_id
        join {_RANGES} on r.outlet_id = o.outlet_id
        where {_PAID} and {_LOCAL_DATE} between r.d_from and r.d_to
        group by 1
        """,  # noqa: S608 - constant SQL fragments only
        _range_params(outlets, key),
    )
    counts = {r["hour"]: r["orders"] for r in await cur.fetchall()}
    # Opening hours plus any hour that had orders, so busy + normal + quiet add up to the KPI.
    return mark_hours(counts, _hours_in(outlets, key) | set(counts))


# Money on O2 (tiles) and O2b (drawer): ledger rows, each dated by its order's creation time
# (an open bill's by when it was opened), per outlet, category, and payment method. `hours`
# (busy / quiet hours) and `hour` (one bar of Order per jam) filter on that same time.
_LEDGER_MONEY = f"""
select l.outlet_id, coalesce(rv.type, l.type)::text as category,
       l.payment_method::text as method,
       sum(l.amount)::bigint as amount, sum(l.pb1_portion)::bigint as pb1_portion,
       coalesce(sum(o.delivery_fee), 0)::bigint as order_delivery_fee
from app.ledger_entries l
left join app.ledger_entries rv on rv.id = l.reverses_entry_id
left join app.orders o on o.id = coalesce(l.order_id, rv.order_id)
left join app.bills b on b.id = coalesce(l.bill_id, rv.bill_id)
join app.outlets ol on ol.id = l.outlet_id
join {_RANGES} on r.outlet_id = l.outlet_id
where coalesce(rv.type, l.type) in ('revenue', 'pb1', 'delivery_fee', 'refund')
  and {_ANCHOR_DATE} between r.d_from and r.d_to
  and (%(hours)s::int[] is null or {_ANCHOR_HOUR} = any(%(hours)s::int[]))
  and (%(hour)s::int is null or {_ANCHOR_HOUR} = %(hour)s::int)
group by 1, 2, 3
"""  # noqa: S608 - constant SQL fragments only


async def _ledger_money(conn: AsyncConnection, params: Mapping[str, Any]) -> list[dict[str, Any]]:
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(_LEDGER_MONEY, params)
    return await cur.fetchall()


def _money_parts(row: Mapping[str, Any]) -> dict[str, int]:
    """One `_LEDGER_MONEY` row as revenue (excl. PB1 and delivery fee), PB1, and delivery fee."""
    amount = int(row["amount"])
    if row["category"] in ("revenue", "pb1", "delivery_fee"):
        return {row["category"]: amount}
    # A refund row is the order total given back (negative): menu revenue + PB1 (pb1_portion)
    # + the refunded order's delivery fee, each subtracted from its own figure.
    pb1, delivery = int(row["pb1_portion"]), int(row["order_delivery_fee"])
    return {"revenue": amount + pb1 + delivery, "pb1": -pb1, "delivery_fee": -delivery}


async def _figures(
    conn: AsyncConnection, outlets: list[dict[str, Any]], key: str, hours: list[int] | None
) -> dict[str, Any]:
    """KPI sums, channel mix, and payment methods for one range and hour filter."""
    params = {**_range_params(outlets, key), "hours": hours}
    hour_filter = "(%(hours)s::int[] is null or {expr} = any(%(hours)s::int[]))"
    cur = conn.cursor(row_factory=dict_row)
    k: dict[str, int] = defaultdict(int)
    method_amount: dict[str, int] = defaultdict(int)
    for r in await _ledger_money(conn, {**params, "hour": None}):
        for category, value in _money_parts(r).items():
            k[category] += value
        if r["method"] in ("cash", "qris"):
            method_amount[r["method"]] += int(r["amount"])
    await cur.execute(
        f"""
        select o.channel::text as channel, o.type::text as type,
               coalesce(p.method, bp.method)::text as method, count(*)::int as orders
        from app.orders o
        join app.outlets ol on ol.id = o.outlet_id
        join {_RANGES} on r.outlet_id = o.outlet_id
        left join app.payments p on p.order_id = o.id
        left join app.payments bp on bp.bill_id = o.bill_id
        where {_PAID} and {_LOCAL_DATE} between r.d_from and r.d_to
          and {hour_filter.format(expr=_LOCAL_HOUR)}
        group by 1, 2, 3
        """,  # noqa: S608 - constant SQL fragments only
        params,
    )
    channels: dict[str, int] = defaultdict(int)
    for r in await cur.fetchall():
        n = r["orders"]
        k["orders"] += n
        channels[r["channel"]] += n
        if r["method"] in ("cash", "qris"):
            k[f"{r['method']}_count"] += n
        if r["type"] == "delivery":
            k["delivery_orders"] += n
    await cur.execute(
        f"""
        select p.method::text as method, count(*)::int as transactions
        from app.payments p
        left join app.orders o on o.id = p.order_id
        left join app.bills b on b.id = p.bill_id
        join app.outlets ol on ol.id = p.outlet_id
        join {_RANGES} on r.outlet_id = p.outlet_id
        where p.method in ('cash', 'qris')
          and {_ANCHOR_DATE} between r.d_from and r.d_to
          and {hour_filter.format(expr=_ANCHOR_HOUR)}
        group by 1
        """,  # noqa: S608 - constant SQL fragments only
        params,
    )
    transactions = {r["method"]: r["transactions"] for r in await cur.fetchall()}
    total = k["orders"]
    return {
        "kpis": k,
        "channel_mix": [
            {
                "channel": c,
                "orders": channels[c],
                "share_pct": round(channels[c] * 100 / total) if total else 0,
            }
            for c in (*MIX_CHANNELS, *(c for c in PHASE3_CHANNELS if channels[c]))
        ],
        "payment_methods": [
            {"method": m, "amount": method_amount[m], "transactions": transactions.get(m, 0)}
            for m in ("cash", "qris")
        ],
    }


async def _busyness_map(
    conn: AsyncConnection, outlets: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Average paid orders per weekday and local hour over the last 4 complete weeks, in
    opening hours plus any cell that had orders (summed across the selected outlets)."""
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        f"""
        select extract(isodow from o.created_at at time zone ol.timezone)::int as weekday,
               {_LOCAL_HOUR} as hour, count(*)::int as orders
        from app.orders o
        join app.outlets ol on ol.id = o.outlet_id
        join {_RANGES} on r.outlet_id = o.outlet_id
        where {_PAID} and {_LOCAL_DATE} between r.d_from and r.d_to
        group by 1, 2
        """,  # noqa: S608 - constant SQL fragments only
        _range_params(outlets, "map_range"),
    )
    counts = {(r["weekday"], r["hour"]): r["orders"] for r in await cur.fetchall()}
    cells: set[tuple[int, int]] = set(counts)
    for o in outlets:
        for day, hours in o["open"].items():
            cells |= {(day, h) for h in hours}
    return [
        {"weekday": d, "hour": h, "avg_orders": round(counts.get((d, h), 0) / MAP_WEEKS, 1)}
        for d, h in sorted(cells)
    ]


async def _current_crowd(
    conn: AsyncConnection, outlets: list[dict[str, Any]], now: datetime
) -> list[dict[str, Any]]:
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        f"""
        select ol.id as outlet_id,
          (select count(*) from app.tables t where t.outlet_id = ol.id and t.is_active)::int
            as total_tables,
          (select count(distinct t.id) from app.tables t
           where t.outlet_id = ol.id and t.is_active and (
             exists (select 1 from app.reservations rs
                     where rs.table_id = t.id and rs.status = 'seated'
                       and rs.starts_at > %(since)s)
             or {OCCUPIED_SQL}))::int as occupied_tables,
          (select count(*) from app.orders o where o.outlet_id = ol.id
             and o.status = any(%(active)s::app.order_status[])
             and o.created_at > %(since)s)::int as active_orders
        from app.outlets ol where ol.id = any(%(ids)s)
        """,  # noqa: S608 - constant SQL fragments only
        {
            "ids": [o["id"] for o in outlets],
            "active": list(ACTIVE_STATUSES),
            "since": now - ACTIVE_WINDOW,
        },
    )
    live = {r["outlet_id"]: r for r in await cur.fetchall()}
    # The usual orders for this weekday and hour, for outlets without tables.
    await cur.execute(
        f"""
        select o.outlet_id, count(*)::int as orders
        from app.orders o
        join app.outlets ol on ol.id = o.outlet_id
        join {_RANGES} on r.outlet_id = o.outlet_id
        where {_PAID} and {_LOCAL_DATE} between r.d_from and r.d_to
          and extract(isodow from o.created_at at time zone ol.timezone)
              = extract(isodow from %(now)s at time zone ol.timezone)
          and {_LOCAL_HOUR} = extract(hour from %(now)s at time zone ol.timezone)
        group by 1
        """,  # noqa: S608 - constant SQL fragments only
        {**_range_params(outlets, "map_range"), "now": now},
    )
    usual = {r["outlet_id"]: r["orders"] / MAP_WEEKS for r in await cur.fetchall()}
    out = []
    for o in outlets:
        r = live[o["id"]]
        out.append(
            {
                "outlet_id": o["id"],
                "name": o["name"],
                "timezone": o["timezone"],
                "occupied_tables": r["occupied_tables"],
                "total_tables": r["total_tables"],
                "active_orders": r["active_orders"],
                "level": crowd_level(
                    r["occupied_tables"],
                    r["total_tables"],
                    r["active_orders"],
                    usual.get(o["id"], 0.0),
                ),
            }
        )
    return out


async def _low_stock(conn: AsyncConnection, outlets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Active stock items that are out or at/below their low threshold, per outlet; sold out
    first. Only items the outlet carries (an `outlet_stock` row): an item never stocked at an
    outlet is not "sold out" there."""
    cur = conn.cursor(row_factory=dict_row)
    await cur.execute(
        """
        select si.name as stock_item, ol.id as outlet_id, ol.name as outlet,
               os.on_hand, os.low_threshold, si.unit::text as unit, si.display_unit
        from app.outlet_stock os
        join app.stock_items si on si.id = os.stock_item_id
        join app.outlets ol on ol.id = os.outlet_id
        where si.is_active and ol.id = any(%s)
        order by si.name, ol.created_at
        """,
        ([o["id"] for o in outlets],),
    )
    rows = []
    for r in await cur.fetchall():
        status = stock_status(r["on_hand"], r["low_threshold"])
        if status != "ok":
            rows.append({**r, "status": status})
    rows.sort(key=lambda r: r["status"] != "out")  # stable: sold out first, then by name
    return rows


def _set_ranges(
    outlets: list[dict[str, Any]],
    period: OrdersPeriod,
    date_from: date | None,
    date_to: date | None,
    now: datetime,
) -> None:
    """Each outlet's own today, current hour, and period range (validated for "range")."""
    for o in outlets:
        local = now.astimezone(ZoneInfo(o["timezone"]))
        o["today"], o["now_hour"] = local.date(), local.hour
    custom = check_range(period, date_from, date_to, max(o["today"] for o in outlets))
    for o in outlets:
        today = o["today"]
        o["range"] = period_range(today, period, custom)
        if period != "year":
            o["prev_range"] = previous_range(today, period, custom)
        o["map_range"] = (today - timedelta(weeks=MAP_WEEKS), today - timedelta(days=1))


def _fallback_range(
    period: OrdersPeriod, date_from: date | None, date_to: date | None, now: datetime
) -> tuple[date, date]:
    """The range shown when no outlet is selected (a business without active outlets): WIB."""
    today = now.astimezone(ZoneInfo("Asia/Jakarta")).date()
    return period_range(today, period, check_range(period, date_from, date_to, today))


async def summary(
    conn: AsyncConnection,
    *,
    outlet_id: UUID | None,
    period: DashboardPeriod,
    hours: HoursFilter,
    date_from: date | None = None,
    date_to: date | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """O2 tab Ringkasan: every card except "Item terlaris" (its own endpoint)."""
    now = now or datetime.now(UTC)
    outlets = await _load_outlets(conn, outlet_id)
    if not outlets:
        start, end = _fallback_range(period, date_from, date_to, now)
        return {**_empty_summary(period, hours, now), "from": start, "to": end}
    _set_ranges(outlets, period, date_from, date_to, now)

    series = await _orders_per_hour(conn, outlets, "range")
    hour_set = None if hours == "all" else [s["hour"] for s in series if s["mark"] == hours]
    cur = await _figures(conn, outlets, "range", hour_set)
    prev = await _figures(conn, outlets, "prev_range", hour_set)
    k, pk = cur["kpis"], prev["kpis"]
    return {
        "period": period,
        "from": outlets[0]["range"][0],
        "to": outlets[0]["range"][1],
        "hours": hours,
        "as_of": now,
        "kpis": {
            "revenue_excl_pb1": k["revenue"],
            "change_pct": change_pct(k["revenue"], pk["revenue"]),
            "orders": k["orders"],
            "cash_count": k["cash_count"],
            "qris_count": k["qris_count"],
            "pb1_collected": k["pb1"],
            "delivery_fee": k["delivery_fee"],
            "delivery_orders": k["delivery_orders"],
        },
        "busyness_map": await _busyness_map(conn, outlets),
        "current_crowd": await _current_crowd(conn, outlets, now),
        "orders_per_hour": series,
        "busy_summary": hour_summary(series, "busy"),
        "quiet_summary": hour_summary(series, "quiet"),
        "low_stock": await _low_stock(conn, outlets),
        "channel_mix": cur["channel_mix"],
        "payment_methods": cur["payment_methods"],
    }


def _empty_summary(period: str, hours: str, now: datetime) -> dict[str, Any]:
    none = {"hours": [], "orders": 0, "share_pct": 0}
    return {
        "period": period,
        "hours": hours,
        "as_of": now,
        "kpis": {
            "revenue_excl_pb1": 0,
            "change_pct": None,
            "orders": 0,
            "cash_count": 0,
            "qris_count": 0,
            "pb1_collected": 0,
            "delivery_fee": 0,
            "delivery_orders": 0,
        },
        "busyness_map": [],
        "current_crowd": [],
        "orders_per_hour": [],
        "busy_summary": none,
        "quiet_summary": dict(none),
        "low_stock": [],
        "channel_mix": [{"channel": c, "orders": 0, "share_pct": 0} for c in MIX_CHANNELS],
        "payment_methods": [
            {"method": m, "amount": 0, "transactions": 0} for m in ("cash", "qris")
        ],
    }


# --- O2b drawer detail Revenue / Order: GET /owner/dashboard/orders -------------------------

OrderChannel = Literal["whatsapp_online", "whatsapp_table", "web_table", "web_online", "counter"]
PaymentMethod = Literal["cash", "qris"]
ORDERS_LIMIT_DEFAULT = 30
ORDERS_LIMIT_MAX = 100
_MAX_ORDER_NO = 2**31 - 1  # order_no is a Postgres integer
_ORDER_NO = re.compile(r"#?\s*(?:([A-Za-z]+)\s*-?\s*)?(\d+)")

# The paid orders behind an O2 figure: same basis as the KPI tiles (outlet-local creation
# time; payment method of the order or, for an open-bill order, of its bill).
_SCOPE = f"""
select o.id, o.outlet_id, o.order_no, o.channel::text as channel, o.type::text as type,
       o.subtotal, o.total, o.created_at, o.customer_name, ol.name as outlet, ol.timezone,
       ol.order_prefix, t.name as table_name, b.guest_name,
       coalesce(p.method, bp.method)::text as method
from app.orders o
join app.outlets ol on ol.id = o.outlet_id
join {_RANGES} on r.outlet_id = o.outlet_id
left join app.tables t on t.id = o.table_id
left join app.bills b on b.id = o.bill_id
left join app.payments p on p.order_id = o.id
left join app.payments bp on bp.bill_id = o.bill_id
where {_PAID} and {_LOCAL_DATE} between r.d_from and r.d_to
  and (%(hours)s::int[] is null or {_LOCAL_HOUR} = any(%(hours)s::int[]))
  and (%(hour)s::int is null or {_LOCAL_HOUR} = %(hour)s::int)
  and (%(product)s::uuid is null or exists (
    select 1 from app.order_items oi where oi.order_id = o.id and oi.product_id = %(product)s))
"""  # noqa: S608 - constant SQL fragments only


def _encode_order_cursor(row: Mapping[str, Any]) -> str:
    raw = f"{row['created_at'].isoformat()}|{row['id']}"
    return base64.urlsafe_b64encode(raw.encode()).decode()


def _decode_order_cursor(cursor: str) -> tuple[datetime, UUID]:
    try:
        at, order_id = base64.urlsafe_b64decode(cursor.encode()).decode().split("|")
        return datetime.fromisoformat(at), UUID(order_id)
    except (ValueError, UnicodeDecodeError):
        raise ValidationFailedError("invalid cursor", {"field": "cursor"}) from None


def parse_order_no(q: str) -> tuple[str | None, int] | None:
    """Search box: "1036", "A-1036", "#A-1036" → (prefix or None, 1036); else None."""
    m = _ORDER_NO.fullmatch(q.strip())
    if not m:
        return None
    no = int(m.group(2))
    if no > _MAX_ORDER_NO:  # e.g. a pasted phone number: no such order, not a DB error
        return None
    return (m.group(1).upper() if m.group(1) else None), no


async def drill_orders(
    conn: AsyncConnection,
    *,
    outlet_id: UUID | None,
    period: OrdersPeriod,
    hours: HoursFilter = "all",
    date_from: date | None = None,
    date_to: date | None = None,
    hour: int | None = None,
    product_id: UUID | None = None,
    method: PaymentMethod | None = None,
    channel: OrderChannel | None = None,
    q: str | None = None,
    cursor: str | None = None,
    limit: int = ORDERS_LIMIT_DEFAULT,
    now: datetime | None = None,
) -> dict[str, Any]:
    """O2b: the paid orders behind the Revenue / Order tile, an Order per jam bar, or an
    Item terlaris row. `summary`, `by_outlet`, and `item` follow the period, hours, hour, and
    product; the list also applies the chip (`method`), Kanal (`channel`), and search (`q`)."""
    now = now or datetime.now(UTC)
    after = _decode_order_cursor(cursor) if cursor else None
    cur = conn.cursor(row_factory=dict_row)
    item: dict[str, Any] | None = None
    if product_id:
        await cur.execute("select id, name from app.products where id = %s", (product_id,))
        product = await cur.fetchone()
        if product is None:
            raise NotFoundError("product")
        item = {"product_id": product["id"], "name": product["name"], "quantity": 0, "revenue": 0}

    outlets = await _load_outlets(conn, outlet_id)
    empty = {"orders": 0, "revenue_excl_pb1": 0, "cash_count": 0, "qris_count": 0}
    if not outlets:
        _fallback_range(period, date_from, date_to, now)  # still validates the range
        return {"period": period, "summary": empty, "item": item, "by_outlet": [], "orders": [],
                "next_cursor": None}  # fmt: skip
    _set_ranges(outlets, period, date_from, date_to, now)
    hour_set = None
    if hours != "all":
        series = await _orders_per_hour(conn, outlets, "range")
        hour_set = [s["hour"] for s in series if s["mark"] == hours]
    params: dict[str, Any] = {
        **_range_params(outlets, "range"),
        "hours": hour_set,
        "hour": hour,
        "product": product_id,
    }

    await cur.execute(
        f"""
        with scope as ({_SCOPE})
        select outlet_id, outlet, count(*)::int as orders,
               coalesce(sum(subtotal), 0)::bigint as revenue_excl_pb1,
               (count(*) filter (where method = 'cash'))::int as cash_count,
               (count(*) filter (where method = 'qris'))::int as qris_count
        from scope group by outlet_id, outlet
        """,  # noqa: S608 - constant SQL fragments only
        params,
    )
    per_outlet = await cur.fetchall()
    if product_id is None:
        # Revenue as on the tile that opened the drawer (#78): ledger rows dated by the order's
        # (or the open bill's) creation time, refunds subtracted from the refunded order's day.
        # An item row keeps the sum of its orders' subtotals (the ledger has no per-item rows).
        revenue: dict[UUID, int] = defaultdict(int)
        for r in await _ledger_money(conn, params):
            revenue[r["outlet_id"]] += _money_parts(r).get("revenue", 0)
        names = {o["id"]: o["name"] for o in outlets}
        seen = {r["outlet_id"] for r in per_outlet}
        per_outlet = [{**r, "revenue_excl_pb1": revenue.get(r["outlet_id"], 0)} for r in per_outlet]
        per_outlet += [
            {"outlet_id": o, "outlet": names[o], "orders": 0, "revenue_excl_pb1": v,
             "cash_count": 0, "qris_count": 0}
            for o, v in revenue.items() if o not in seen and v
        ]  # fmt: skip
    per_outlet.sort(key=lambda r: (-int(r["revenue_excl_pb1"]), r["outlet"]))
    summary = {
        key: sum(int(r[key]) for r in per_outlet)
        for key in ("orders", "revenue_excl_pb1", "cash_count", "qris_count")
    }
    by_outlet = [
        {
            "outlet_id": r["outlet_id"],
            "name": r["outlet"],
            "orders": r["orders"],
            "revenue_excl_pb1": int(r["revenue_excl_pb1"]),
        }
        for r in per_outlet
    ]
    if item is not None:
        await cur.execute(
            f"""
            with scope as ({_SCOPE})
            select coalesce(sum(oi.quantity), 0)::int as quantity,
                   coalesce(sum(oi.line_total), 0)::bigint as revenue
            from app.order_items oi join scope s on s.id = oi.order_id
            where oi.product_id = %(product)s
            """,  # noqa: S608 - constant SQL fragments only
            params,
        )
        sold = await cur.fetchone() or {"quantity": 0, "revenue": 0}
        item = {**item, "quantity": sold["quantity"], "revenue": int(sold["revenue"])}

    number = parse_order_no(q) if q and q.strip() else None
    await cur.execute(
        f"""
        with scope as ({_SCOPE})
        select * from scope
        where (%(method)s::text is null or method = %(method)s::text)
          and (%(channel)s::text is null or channel = %(channel)s::text)
          and (not %(search)s or (order_no = %(no)s::int
               and (%(prefix)s::text is null or upper(order_prefix) = %(prefix)s::text)))
          and (%(after_at)s::timestamptz is null
               or (created_at, id) < (%(after_at)s::timestamptz, %(after_id)s::uuid))
        order by created_at desc, id desc
        limit %(limit)s
        """,  # noqa: S608 - constant SQL fragments only
        {
            **params,
            "method": method,
            "channel": channel,
            # Text that is not an order number matches nothing.
            "search": bool(q and q.strip()),
            "no": number[1] if number else -1,
            "prefix": number[0] if number else None,
            "after_at": after[0] if after else None,
            "after_id": after[1] if after else None,
            "limit": limit + 1,
        },
    )
    rows = await cur.fetchall()
    more = len(rows) > limit
    rows = rows[:limit]
    lines = await order_items(conn, [r["id"] for r in rows])
    return {
        "period": period,
        "summary": summary,
        "item": item,
        "by_outlet": by_outlet,
        "orders": [
            {
                "id": r["id"],
                "order_no": order_label(r["order_prefix"], r["order_no"]),
                "outlet_id": r["outlet_id"],
                "outlet": r["outlet"],
                "timezone": r["timezone"],
                "created_at": r["created_at"],
                "channel": r["channel"],
                "type": r["type"],
                "table": r["table_name"],
                "customer_name": crypto.decrypt(r["customer_name"], "orders.customer_name")
                or r["guest_name"],
                "payment_method": r["method"],
                "item_summary": item_summary(lines.get(r["id"], [])),
                "revenue_excl_pb1": int(r["subtotal"]),
                "total": int(r["total"]),
            }
            for r in rows
        ],
        "next_cursor": _encode_order_cursor(rows[-1]) if more and rows else None,
    }

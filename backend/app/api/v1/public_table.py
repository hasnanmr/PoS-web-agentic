"""Customer web chat from a table QR — wireframe C8 on page 07 (T-134 rework, T-145).

Contract: docs/architecture/screen-endpoint-map.md → "Customer web chat (C1-C15)" and the Q0-Q5
section it replaces. No sign-in: the table token in the path is the only credential, plus the
per-order access key (`X-Order-Key`). Unknown or replaced tokens are `table_qr_invalid` (404,
C13 card 2). Orders are dine-in or takeaway (a takeaway still records this table), always paid
first with the static QRIS. The routes shared with the outlet link (menu, quote, chat session,
status, payment) live in `public_chat.py`.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Header, Request, Response, status
from pydantic import BaseModel, Field, field_validator

from app import db
from app.api.errors import ApiError
from app.api.v1 import public_chat as chat
from app.api.v1.public_chat import ChatOutlet, LineIn, PrivacyNotice, WebOrderCreated
from app.core import orders, web_chat
from app.core import table_qr as core
from app.core.errors import NotFoundError

router = APIRouter(prefix="/api/v1/public/t", tags=["public: web chat from a table QR (C8)"])


async def _resolve(token: str, request: Request) -> core.TableRef:
    chat.limit_scope(request, f"t:{token}")
    async with chat.pool(request).connection() as conn, conn.transaction():
        ref = await core.resolve(conn, token)
    if ref is None:
        raise ApiError(404, "table_qr_invalid", "QR ini sudah tidak berlaku")
    return ref


async def current_scope(token: str, request: Request) -> web_chat.ChatScope:
    scope = (await _resolve(token, request)).scope
    await chat.expire_unpaid(request, scope)
    return scope


chat.register(router, "token", current_scope)


# C8 greeting -----------------------------------------------------------------------------------


class TableOut(BaseModel):
    name: str
    area: str | None


class TablePage(BaseModel):
    outlet: ChatOutlet
    table: TableOut
    web_ordering: bool = Field(
        description='False without a static QRIS: "Pesan di kasir" (unless table_qr_flow is'
        " open_bill, which is paid at the counter)"
    )
    table_qr_flow: Literal["pay_first", "open_bill"] = Field(
        description='C8 (pay first, QRIS) or C8b (open bill: "Kirim pesanan", staff accept first)'
    )
    takeaway_available: bool = Field(
        description='"Bawa pulang" is paid first, so it needs the static QRIS'
    )
    agent_enabled: bool = Field(
        description="Free-text agent (C9/C14) is set up (OPENAI_BASE_URL + MODEL_NAME)"
    )
    privacy_notice: PrivacyNotice


@router.get("/{token}")
async def table_page(token: str, request: Request) -> TablePage:
    """C8: the outlet and table, and whether ordering is possible here."""
    ref = await _resolve(token, request)
    scope = ref.scope
    async with db.transaction(chat.pool(request), scope.actor()) as conn:
        await web_chat.expire_unpaid(conn, scope.actor(), scope.outlet_id)
        info = await web_chat.outlet_info(conn, scope)
        flow = await web_chat.table_qr_flow(conn, scope)
        ordering = await web_chat.can_order(conn, scope, "dine_in")
    return TablePage(
        outlet=ChatOutlet(**info),
        table=TableOut(name=ref.table_name, area=ref.area),
        web_ordering=ordering,
        table_qr_flow=flow,
        takeaway_available=scope.has_qris,
        agent_enabled=chat.agent_enabled(request),
        privacy_notice=chat.privacy_notice(),
    )


# C8 Pesan & bayar --------------------------------------------------------------------------------


class TableOrderIn(chat.OrderTextFields):
    items: list[LineIn] = Field(min_length=1, max_length=50)
    fulfillment: Literal["dine_in", "takeaway"] = Field(
        default="dine_in",
        description='C8 "Makan di sini" / "Bawa pulang"; a takeaway order keeps its table',
    )
    customer_name: str | None = Field(default=None, max_length=40)
    privacy_notice_version: str | None = Field(
        default=None,
        max_length=40,
        description="The notice the chat showed before the name was sent (FR12.1)",
    )

    @field_validator("customer_name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        return (v or "").strip() or None


@router.post("/{token}/orders", status_code=status.HTTP_201_CREATED)
async def place_order(
    token: str,
    body: TableOrderIn,
    request: Request,
    response: Response,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    order_key: str | None = Header(
        default=None,
        alias="X-Order-Key",
        description="Access key made by the page (32-128 URL-safe characters); recommended",
    ),
) -> WebOrderCreated:
    """C8 "Pesan & bayar": a pay-first dine-in or takeaway order from this table (stock taken)."""
    scope = await current_scope(token, request)
    ctx = scope.actor()

    async def build(conn: Any, key_hash: str) -> orders.WebOrder:
        customer_id = None
        if body.customer_name and body.privacy_notice_version is not None:
            customer_id = await web_chat.record_customer(
                conn,
                ctx,
                scope.outlet_id,
                name=body.customer_name,
                phone=None,
                notice_version=body.privacy_notice_version,
            )
        assert scope.table_id is not None  # noqa: S101
        return orders.WebOrder(
            table_id=scope.table_id,
            table_type=body.fulfillment,
            lines=chat.lines(body.items),
            access_key_hash=key_hash,
            note=body.note,
            customer_name=body.customer_name,
            expected_total=body.expected_total,
            customer_id=customer_id,
        )

    return await chat.create_order(
        request, response, scope, idempotency_key, order_key, body, build
    )


# C7c Bill meja (FR10.10) -------------------------------------------------------------------------


class BillLine(BaseModel):
    name: str
    quantity: int
    addons: list[str]
    line_total: int


class TableBill(BaseModel):
    status: Literal["open", "closed"]
    opened_at: datetime | None = None
    order_count: int | None = None
    items: list[BillLine] = Field(default_factory=list)
    subtotal: int | None = None
    pb1_amount: int | None = None
    total: int | None = None
    paid_amount: int | None = None
    remaining: int | None = None
    timezone: str | None = None


@router.get("/{token}/bill")
async def table_bill(
    token: str,
    request: Request,
    order_key: str | None = Header(
        default=None,
        alias="X-Order-Key",
        description="The access key of a table QR order staff accepted onto this bill",
    ),
) -> TableBill:
    """C7c: the table's open bill (items, PB1, total, paid, left; no names, no actions), only
    for a phone with an accepted order on it. Closed → `{status: closed}`; otherwise
    `bill_not_available` (404). Polled with C7."""
    scope = await current_scope(token, request)
    async with db.transaction(chat.pool(request), scope.actor()) as conn:
        try:
            row = await web_chat.table_bill(conn, scope, order_key)
        except NotFoundError:
            raise ApiError(404, "bill_not_available", "bill meja belum bisa dilihat") from None
    return TableBill(**row)

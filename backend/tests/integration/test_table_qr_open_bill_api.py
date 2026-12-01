"""Table QR orders on the open bill (T-151, PRD v0.24 FR10.10) against Postgres via RLS.

Wireframes C8b, C7b, C7c, S2b and the O3 "Order QR meja" row on page 07 / page 01;
AC10.16-AC10.21. Contract: docs/architecture/screen-endpoint-map.md (S2b, C8b, C7b, C7c, O3).
"""

from __future__ import annotations

import secrets
from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.web_chat import PRIVACY_NOTICE_VERSION
from app.main import create_app

from ..auth.keys import make_token, make_verifier
from ._db import ADMIN_URL, APP_URL, admin_sql, cleanup_domain, invite_owner, plain

pytestmark = pytest.mark.skipif(
    not (ADMIN_URL and APP_URL), reason="TEST_DATABASE_URL / TEST_APP_DATABASE_URL not set"
)

DOMAIN = "qrbill.test"
OWNER = UUID("72000000-0000-0000-0000-0000000000a0")
STAFF = UUID("72000000-0000-0000-0000-0000000000a1")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def _bearer(sub: UUID, tenant: str | None, role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(sub), tenant_id=tenant, app_role=role)}"}


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    cleanup_domain(DOMAIN)
    invite_owner(OWNER, f"owner@{DOMAIN}")
    settings = Settings(database_url=APP_URL, admin_app_url="https://admin.test")
    with TestClient(create_app(settings, token_verifier=make_verifier())) as c:
        yield c
    cleanup_domain(DOMAIN)


@pytest.fixture(scope="module")
def ctx(client: TestClient) -> dict[str, Any]:
    res = client.post(
        "/api/v1/owner/onboarding",
        headers=_bearer(OWNER, None, "owner_pending"),
        json={"business": {"name": "Kopi Bill", "type": "cafe"}, "outlet": {"name": "Senja"}},
    )
    assert res.status_code == 201, res.text
    tenant, outlet = res.json()["tenant_id"], res.json()["outlet_id"]
    admin_sql("insert into auth.users (id, email) values (%s, %s)", (STAFF, f"rina@{DOMAIN}"))
    admin_sql(
        "insert into app.users (id, tenant_id, email, display_name, role,"
        " invitation_accepted_at) values (%s, %s, %s, 'Rina', 'staff', now())",
        (STAFF, tenant, f"rina@{DOMAIN}"),
    )
    admin_sql(
        "insert into app.staff_outlets (user_id, outlet_id, tenant_id) values (%s, %s, %s)",
        (STAFF, outlet, tenant),
    )
    owner = _bearer(OWNER, tenant, "owner")
    res = client.patch(
        f"/api/v1/owner/outlets/{outlet}",
        headers=owner,
        json={"pb1_enabled": True, "pb1_rate_bps": 1000},
    )
    assert res.status_code == 200, res.text
    tokens = {}
    for name in ("M05", "M06", "M07", "M08"):
        res = client.post(
            f"/api/v1/owner/outlets/{outlet}/tables",
            headers=owner,
            json={"name": name, "capacity": 4, "area": "Indoor"},
        )
        assert res.status_code == 201, res.text
        enc = admin_sql("select qr_token from app.tables where id = %s", (res.json()["id"],))
        tokens[name] = {"id": res.json()["id"], "token": plain(enc[0][0], "tables.qr_token")}
    return {
        "tenant": tenant,
        "outlet": outlet,
        "owner": owner,
        "staff": _bearer(STAFF, tenant, "staff"),
        "tables": tokens,
    }


def _key() -> str:
    return secrets.token_urlsafe(32)


def _menu(client: TestClient, token: str) -> dict[str, str]:
    res = client.get(f"/api/v1/public/t/{token}/menu")
    assert res.status_code == 200, res.text
    return {m["name"]: m["product_id"] for m in res.json()}


def _qr_order(
    client: TestClient,
    token: str,
    *,
    item: str = "Americano",
    quantity: int = 1,
    fulfillment: str = "dine_in",
    idem: str | None = None,
    key: str | None = None,
) -> tuple[Any, str]:
    key = key or _key()
    res = client.post(
        f"/api/v1/public/t/{token}/orders",
        headers={"Idempotency-Key": idem or uuid4().hex, "X-Order-Key": key},
        json={
            "items": [{"product_id": _menu(client, token)[item], "quantity": quantity}],
            "fulfillment": fulfillment,
            "customer_name": "Rina",
            "privacy_notice_version": PRIVACY_NOTICE_VERSION,
        },
    )
    return res, key


def _status(client: TestClient, token: str, order_id: str, key: str) -> dict[str, Any]:
    res = client.get(f"/api/v1/public/t/{token}/orders/{order_id}", headers={"X-Order-Key": key})
    assert res.status_code == 200, res.text
    return res.json()


def _board(client: TestClient, ctx: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    res = client.get(f"/api/v1/ops/outlets/{ctx['outlet']}/orders/board", headers=ctx["staff"])
    assert res.status_code == 200, res.text
    return res.json()


def _set_modes(client: TestClient, ctx: dict[str, Any], payment: str, table_qr: str) -> None:
    res = client.patch(
        f"/api/v1/owner/outlets/{ctx['outlet']}",
        headers=ctx["owner"],
        json={"payment_mode": payment, "table_qr_mode": table_qr},
    )
    assert res.status_code == 200, res.text
    assert (res.json()["payment_mode"], res.json()["table_qr_mode"]) == (payment, table_qr)


def test_setting_defaults_to_pay_first_and_is_owner_only(
    client: TestClient, ctx: dict[str, Any]
) -> None:
    res = client.get(f"/api/v1/owner/outlets/{ctx['outlet']}", headers=ctx["owner"])
    assert res.json()["table_qr_mode"] == "pay_first"
    res = client.patch(
        f"/api/v1/owner/outlets/{ctx['outlet']}",
        headers=ctx["staff"],
        json={"table_qr_mode": "open_bill"},
    )
    assert res.status_code == 403
    # Stored but ignored while the outlet is pay first (AC10.10).
    _set_modes(client, ctx, "pay_first", "open_bill")
    page = client.get(f"/api/v1/public/t/{ctx['tables']['M05']['token']}").json()
    assert page["table_qr_flow"] == "pay_first"


def test_ac10_16_qr_order_waits_then_opens_the_bill(
    client: TestClient, ctx: dict[str, Any]
) -> None:
    _set_modes(client, ctx, "open_bill", "open_bill")
    token = ctx["tables"]["M05"]["token"]
    page = client.get(f"/api/v1/public/t/{token}").json()
    # No static QRIS yet: dine-in on the bill still works, takeaway (paid first) does not.
    assert (page["table_qr_flow"], page["web_ordering"], page["takeaway_available"]) == (
        "open_bill",
        True,
        False,
    )

    idem = uuid4().hex
    res, key = _qr_order(client, token, quantity=2, idem=idem)
    assert res.status_code == 201, res.text
    created = res.json()
    assert (created["status"], created["payment_status"], created["flow"]) == (
        "pending_acceptance",
        "unpaid",
        "open_bill",
    )
    # Double tap: the same order comes back.
    again, _ = _qr_order(client, token, quantity=2, idem=idem, key=key)
    assert again.status_code == 200 and again.json()["order_id"] == created["order_id"]

    order_id = created["order_id"]
    row = admin_sql("select bill_id, payment_mode::text from app.orders where id = %s", (order_id,))
    assert row == [(None, "open_bill")]
    assert admin_sql(
        "select count(*) from app.bills where table_id = %s", (ctx["tables"]["M05"]["id"],)
    ) == [(0,)]
    assert (
        admin_sql(
            "select count(*) from app.stock_movements where order_id = %s and type = 'sale'",
            (order_id,),
        )[0][0]
        > 0
    )

    card = next(c for c in _board(client, ctx)["awaiting_acceptance"] if c["id"] == order_id)
    assert card["allowed_actions"] == ["accept_into_bill", "reject"]
    assert card["bill_preview"] is None and card["auto_cancel_at"] is not None
    assert card["table"] == "M05" and card["customer_name"] == "Rina"

    staff = ctx["staff"]
    move = client.post(
        f"/api/v1/ops/orders/{order_id}/transitions", headers=staff, json={"to_status": "preparing"}
    )
    assert move.status_code == 409  # not in the kitchen before acceptance
    cancel = client.post(f"/api/v1/ops/orders/{order_id}/cancel", headers=staff, json={})
    assert cancel.status_code == 409  # staff reject with a reason instead
    status = _status(client, token, order_id, key)
    assert (status["status"], status["flow"], status["on_bill"]) == (
        "pending_acceptance",
        "open_bill",
        False,
    )

    res = client.post(f"/api/v1/ops/orders/{order_id}/accept", headers=staff)
    assert res.status_code == 200, res.text
    assert res.json()["status"] == "confirmed" and res.json()["bill_id"]
    bill = client.get(f"/api/v1/ops/bills/{res.json()['bill_id']}", headers=staff).json()
    assert bill["subtotal"] == 44000 and bill["orders"][0]["customer_name"] == "Rina"
    status = _status(client, token, order_id, key)
    assert status["status"] == "confirmed" and status["accepted_at"] and status["on_bill"]
    again = client.post(f"/api/v1/ops/orders/{order_id}/accept", headers=staff)
    assert again.status_code == 409


def test_ac10_17_joins_the_counter_bill_and_pb1_once(
    client: TestClient, ctx: dict[str, Any]
) -> None:
    _set_modes(client, ctx, "open_bill", "open_bill")
    table = ctx["tables"]["M06"]
    americano = _menu(client, table["token"])["Americano"]
    counter = client.post(
        f"/api/v1/ops/outlets/{ctx['outlet']}/orders",
        headers={**ctx["staff"], "Idempotency-Key": uuid4().hex},
        json={
            "type": "dine_in",
            "table_id": table["id"],
            "items": [{"product_id": americano, "quantity": 1}],
            "payment": {"to_open_bill": True},
        },
    )
    assert counter.status_code == 201, counter.text
    bill_id = counter.json()["bill_id"]

    res, _ = _qr_order(client, table["token"], quantity=2)
    order_id = res.json()["order_id"]
    card = next(c for c in _board(client, ctx)["awaiting_acceptance"] if c["id"] == order_id)
    assert card["bill_preview"] == {"bill_id": bill_id, "running_total": 24200, "order_count": 1}

    accepted = client.post(f"/api/v1/ops/orders/{order_id}/accept", headers=ctx["staff"])
    assert accepted.json()["bill_id"] == bill_id
    bill = client.get(f"/api/v1/ops/bills/{bill_id}", headers=ctx["staff"]).json()
    # 22.000 + 44.000 = 66.000, PB1 once on the bill: 6.600.
    assert (bill["subtotal"], bill["pb1_amount"], bill["total"]) == (66000, 6600, 72600)
    assert admin_sql(
        "select count(*) from app.bills where table_id = %s and status = 'open'", (table["id"],)
    ) == [(1,)]


def test_ac10_18_reject_and_customer_cancel(client: TestClient, ctx: dict[str, Any]) -> None:
    _set_modes(client, ctx, "open_bill", "open_bill")
    token = ctx["tables"]["M07"]["token"]
    staff = ctx["staff"]

    res, key = _qr_order(client, token)
    order_id = res.json()["order_id"]
    sold = admin_sql(
        "select coalesce(sum(quantity), 0) from app.stock_movements where order_id = %s",
        (order_id,),
    )[0][0]
    assert sold < 0
    blank = client.post(
        f"/api/v1/ops/orders/{order_id}/reject", headers=staff, json={"reason": " "}
    )
    assert blank.status_code == 422
    res = client.post(
        f"/api/v1/ops/orders/{order_id}/reject", headers=staff, json={"reason": "Meja kosong"}
    )
    assert res.status_code == 200 and res.json()["status"] == "cancelled"
    assert admin_sql(
        "select coalesce(sum(quantity), 0) from app.stock_movements where order_id = %s",
        (order_id,),
    ) == [(0,)]
    status = _status(client, token, order_id, key)
    assert (status["status"], status["reject_reason"]) == ("cancelled", "Meja kosong")
    assert admin_sql(
        "select count(*) from app.bills where table_id = %s", (ctx["tables"]["M07"]["id"],)
    ) == [(0,)]

    res, key = _qr_order(client, token)
    order_id = res.json()["order_id"]
    res = client.post(
        f"/api/v1/public/t/{token}/orders/{order_id}/cancel", headers={"X-Order-Key": key}
    )
    assert res.status_code == 200 and res.json()["status"] == "cancelled"
    assert res.json()["reject_reason"] is None and res.json()["cancel_reason"]

    res, key = _qr_order(client, token)
    order_id = res.json()["order_id"]
    client.post(f"/api/v1/ops/orders/{order_id}/accept", headers=staff)
    late = client.post(
        f"/api/v1/public/t/{token}/orders/{order_id}/cancel", headers={"X-Order-Key": key}
    )
    assert late.status_code == 409 and late.json()["error"]["code"] == "order_not_cancellable"


def test_ac10_19_not_accepted_in_time_is_cancelled(client: TestClient, ctx: dict[str, Any]) -> None:
    _set_modes(client, ctx, "open_bill", "open_bill")
    token = ctx["tables"]["M08"]["token"]
    res, key = _qr_order(client, token)
    order_id = res.json()["order_id"]
    admin_sql(
        "update app.orders set created_at = now() - interval '16 minutes' where id = %s",
        (order_id,),
    )
    client.get(f"/api/v1/public/t/{token}")  # the lazy timeout runs on read
    status = _status(client, token, order_id, key)
    assert status["status"] == "cancelled"
    assert status["cancel_reason"] == "Batal otomatis: belum diterima staf sebelum batas waktu"
    assert admin_sql(
        "select coalesce(sum(quantity), 0) from app.stock_movements where order_id = %s",
        (order_id,),
    ) == [(0,)]


def test_ac10_20_table_bill_only_for_accepted_phones(
    client: TestClient, ctx: dict[str, Any]
) -> None:
    _set_modes(client, ctx, "open_bill", "open_bill")
    token = ctx["tables"]["M06"]["token"]  # bill from AC10.17: counter + one accepted QR order
    res, waiting_key = _qr_order(client, token, item="Americano")
    waiting = res.json()["order_id"]
    res, accepted_key = _qr_order(client, token, item="Americano", quantity=1)
    accepted_id = res.json()["order_id"]
    client.post(f"/api/v1/ops/orders/{accepted_id}/accept", headers=ctx["staff"])

    url = f"/api/v1/public/t/{token}/bill"
    assert client.get(url).status_code == 404
    assert client.get(url, headers={"X-Order-Key": waiting_key}).status_code == 404
    assert client.get(url, headers={"X-Order-Key": _key()}).status_code == 404
    other = client.get(
        f"/api/v1/public/t/{ctx['tables']['M05']['token']}/bill",
        headers={"X-Order-Key": accepted_key},
    )
    assert other.status_code == 404  # the key belongs to another table

    res = client.get(url, headers={"X-Order-Key": accepted_key})
    assert res.status_code == 200, res.text
    bill = res.json()
    # Counter 1x + QR 2x + QR 1x Americano (22.000) = 88.000; the waiting order is not counted.
    assert (bill["status"], bill["order_count"], bill["subtotal"]) == ("open", 3, 88000)
    assert (bill["pb1_amount"], bill["total"], bill["paid_amount"], bill["remaining"]) == (
        8800,
        96800,
        0,
        96800,
    )
    assert sum(i["quantity"] for i in bill["items"]) == 4
    assert "Rina" not in res.text

    bill_id = admin_sql("select bill_id from app.orders where id = %s", (accepted_id,))[0][0]
    client.post(f"/api/v1/ops/orders/{waiting}/reject", headers=ctx["staff"], json={"reason": "x"})
    _upload_qris(client, ctx)
    close = client.post(
        f"/api/v1/ops/bills/{bill_id}/close",
        headers={**ctx["staff"], "Idempotency-Key": uuid4().hex},
        json={"method": "qris"},
    )
    assert close.status_code == 200, close.text
    res = client.get(url, headers={"X-Order-Key": accepted_key})
    assert res.json()["status"] == "closed" and res.json()["items"] == []


def _upload_qris(client: TestClient, ctx: dict[str, Any]) -> None:
    res = client.put(
        f"/api/v1/owner/outlets/{ctx['outlet']}/qris?filename=qris.png",
        headers={**ctx["owner"], "Content-Type": "image/png"},
        content=PNG,
    )
    assert res.status_code == 200, res.text


def test_ac10_21_takeaway_and_mode_switch_stay_pay_first(
    client: TestClient, ctx: dict[str, Any]
) -> None:
    admin_sql("delete from app.outlet_qris where outlet_id = %s", (ctx["outlet"],))
    _set_modes(client, ctx, "open_bill", "open_bill")
    token = ctx["tables"]["M08"]["token"]
    res, _ = _qr_order(client, token, fulfillment="takeaway")
    assert res.status_code == 409 and res.json()["error"]["code"] == "web_ordering_unavailable"

    _upload_qris(client, ctx)
    res, _ = _qr_order(client, token, fulfillment="takeaway")
    assert (res.json()["status"], res.json()["flow"]) == ("pending_payment", "pay_first")

    res, key = _qr_order(client, token)
    waiting = res.json()["order_id"]
    assert res.json()["status"] == "pending_acceptance"
    _set_modes(client, ctx, "pay_first", "open_bill")
    res, _ = _qr_order(client, token)
    assert (res.json()["status"], res.json()["flow"]) == ("pending_payment", "pay_first")
    status = _status(client, token, waiting, key)
    assert (status["status"], status["flow"]) == ("pending_acceptance", "open_bill")
    res = client.post(f"/api/v1/ops/orders/{waiting}/accept", headers=ctx["staff"])
    assert res.status_code == 200 and res.json()["bill_id"]  # keeps its original flow

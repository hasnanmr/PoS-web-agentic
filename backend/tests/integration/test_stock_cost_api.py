"""T-156 stock cost (harga pokok) against Postgres through RLS as app_backend.

AC4.13: a manual restock needs a price and moves the moving average; a sale goes out at the
average and a cancelled order comes back at the sale's cost. AC4.15: a production costs its raw
items ÷ the quantity made; without a raw cost it is valued at the prep item's average.
AC4.16: the owner sets costs any time (decimals optional, at most 2); past movements keep their
cost. AC4.17: staff never see or set costs. (AC4.14, PO receipts: test_purchase_orders_api.)
Screens O6c, S7, M5c.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

from ..auth.keys import make_token, make_verifier
from ._db import ADMIN_URL, APP_URL, admin_sql, cleanup_domain, invite_owner

pytestmark = pytest.mark.skipif(
    not (ADMIN_URL and APP_URL), reason="TEST_DATABASE_URL / TEST_APP_DATABASE_URL not set"
)

DOMAIN = "stockcost.test"
OWNER = UUID("30000000-0000-0000-0000-0000000016f0")
STAFF = UUID("30000000-0000-0000-0000-0000000016f1")


def _bearer(sub: UUID, tenant: str, role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(sub), tenant_id=tenant, app_role=role)}"}


def _key() -> dict[str, str]:
    return {"Idempotency-Key": uuid4().hex}


@pytest.fixture(scope="module")
def client() -> Iterator[TestClient]:
    cleanup_domain(DOMAIN)
    invite_owner(OWNER, f"owner@{DOMAIN}")
    with TestClient(
        create_app(Settings(database_url=APP_URL), token_verifier=make_verifier())
    ) as c:
        yield c
    cleanup_domain(DOMAIN)


@pytest.fixture(scope="module")
def ctx(client: TestClient) -> dict[str, Any]:
    token = make_token(sub=str(OWNER), tenant_id=None, app_role="owner_pending")
    res = client.post(
        "/api/v1/owner/onboarding",
        headers={"Authorization": f"Bearer {token}"},
        json={"business": {"name": "Kopi Harga", "type": "cafe"}, "outlet": {"name": "Dago"}},
    )
    assert res.status_code == 201, res.text
    tenant, outlet = res.json()["tenant_id"], res.json()["outlet_id"]
    admin_sql("insert into auth.users (id, email) values (%s, %s)", (STAFF, f"rina@{DOMAIN}"))
    admin_sql(
        "insert into app.users (id, tenant_id, email, display_name, role, invitation_accepted_at)"
        " values (%s, %s, %s, 'Rina', 'staff', now())",
        (STAFF, tenant, f"rina@{DOMAIN}"),
    )
    admin_sql(
        "insert into app.staff_outlets (user_id, outlet_id, tenant_id) values (%s, %s, %s)",
        (STAFF, outlet, tenant),
    )
    owner = _bearer(OWNER, tenant, "owner")

    def item(name: str, unit: str, kind: str = "raw") -> str:
        r = client.post(
            "/api/v1/owner/stock-items",
            headers=owner,
            json={"name": name, "unit": unit, "kind": kind},
        )
        assert r.status_code == 201, r.text
        return r.json()["id"]

    return {
        "tenant": tenant,
        "outlet": outlet,
        "owner": owner,
        "staff": _bearer(STAFF, tenant, "staff"),
        "kopi": item("Biji kopi uji", "g"),
        "uht": item("Susu UHT uji", "ml"),
        "skm": item("SKM uji", "ml"),
        "aren": item("Aren uji", "ml"),
        "sirup": item("Sirup uji", "ml"),
        "matcha": item("Matcha uji", "g"),
        "milk_base": item("Milk base uji", "ml", "prep"),
        "saus": item("Saus uji", "ml", "prep"),
        "cup": item("Cup uji", "pcs"),
    }


def _move(client, ctx, item: str, type_: str, qty: str, **price: str):
    return client.post(
        f"/api/v1/ops/outlets/{ctx['outlet']}/stock-movements",
        headers=ctx["staff"],
        json={"type": type_, "stock_item_id": ctx[item], "quantity": qty, **price},
    )


def _costs(client, ctx, who: str = "owner", **params: str):
    return client.get(
        f"/api/v1/owner/outlets/{ctx['outlet']}/stock-costs", headers=ctx[who], params=params
    )


def _row(client, ctx, item: str) -> dict[str, Any]:
    items = _costs(client, ctx).json()["items"]
    return next(i for i in items if i["stock_item_id"] == ctx[item])


def _set(client, ctx, *lines: tuple[str, str, str], who: str = "owner"):
    return client.post(
        f"/api/v1/owner/outlets/{ctx['outlet']}/stock-costs",
        headers={**ctx[who], **_key()},
        json={"lines": [{"stock_item_id": ctx[i], "price": p, "unit": u} for i, p, u in lines]},
    )


def _last_cost(ctx, item: str, type_: str) -> Decimal | None:
    return admin_sql(
        "select unit_cost from app.stock_movements where stock_item_id = %s and type::text = %s"
        " order by id desc limit 1",
        (ctx[item], type_),
    )[0][0]


def test_manual_restock_needs_a_price_and_moves_the_average(client, ctx) -> None:
    """AC4.13 (FR4.15, FR4.16)."""
    assert _move(client, ctx, "kopi", "restock", "2000", unit_price="140000", price_unit="kg")
    assert Decimal(_row(client, ctx, "kopi")["avg_unit_cost"]) == 140

    res = _move(client, ctx, "kopi", "restock", "2000")
    assert res.status_code == 422
    assert res.json()["error"]["details"] == {"field": "unit_price", "reason": "required"}
    res = _move(client, ctx, "kopi", "restock", "2000", unit_price="0", price_unit="kg")
    assert res.status_code == 422 and res.json()["error"]["details"]["reason"] == "price_required"
    res = _move(client, ctx, "kopi", "restock", "2000", unit_price="150000", price_unit="L")
    assert res.status_code == 422 and res.json()["error"]["details"]["reason"] == "unit_mismatch"
    res = _move(client, ctx, "kopi", "waste", "10", unit_price="150000", price_unit="kg")
    assert res.status_code == 422 and res.json()["error"]["details"]["reason"] == "not_allowed"
    res = _move(client, ctx, "kopi", "restock", "2000", unit_price="1e30", price_unit="kg")
    assert res.status_code == 422 and res.json()["error"]["details"]["reason"] == "too_large"
    assert Decimal(_row(client, ctx, "kopi")["on_hand"]) == 2000

    res = _move(client, ctx, "kopi", "restock", "2000", unit_price="160000", price_unit="kg")
    assert res.status_code == 201, res.text
    row = _row(client, ctx, "kopi")
    assert Decimal(row["on_hand"]) == 4000
    assert Decimal(row["avg_unit_cost"]) == 150 and row["cost_per_display_unit"] == "150000"
    assert row["price_unit"] == "kg"
    assert row["cost_source"]["type"] == "restock" and row["cost_source"]["actor"]["name"] == "Rina"
    assert _last_cost(ctx, "kopi", "restock") == 160

    # The price typed shows in the history (S7 "@ Rp 160.000/kg"); the average does not.
    history = client.get(
        f"/api/v1/ops/outlets/{ctx['outlet']}/stock-movements",
        headers=ctx["staff"],
        params={"stock_item_id": ctx["kopi"]},
    ).json()["items"]
    assert history[0]["purchase_price"] == {"price": "160000.00", "unit": "kg"}
    assert "unit_cost" not in history[0] and "avg_unit_cost" not in history[0]

    # A sale goes out at the average; cancelling brings the 18 g back at that cost.
    outlet, owner, staff = ctx["outlet"], ctx["owner"], ctx["staff"]
    products = client.get(f"/api/v1/owner/products?price_outlet_id={outlet}", headers=owner).json()
    kopi = next(p for p in products if p["name"] == "Es Kopi Susu Senja")
    res = client.put(
        f"/api/v1/owner/products/{kopi['id']}/recipe",
        headers=owner,
        json=[{"stock_item_id": ctx["kopi"], "quantity": "18"}],
    )
    assert res.status_code == 200, res.text
    client.patch(
        f"/api/v1/owner/outlets/{outlet}", headers=owner, json={"payment_mode": "open_bill"}
    )
    table = admin_sql(
        "insert into app.tables (tenant_id, outlet_id, name, capacity)"
        " values (%s, %s, 'M01', 4) returning id",
        (ctx["tenant"], outlet),
    )[0][0]
    menu = {
        m["name"]: m for m in client.get(f"/api/v1/ops/outlets/{outlet}/menu", headers=staff).json()
    }
    kopi_menu = menu["Es Kopi Susu Senja"]
    regular = next(
        o["id"] for g in kopi_menu["addon_groups"] for o in g["options"] if o["name"] == "Regular"
    )
    res = client.post(
        f"/api/v1/ops/outlets/{outlet}/orders",
        headers=staff,
        json={
            "type": "dine_in",
            "table_id": str(table),
            "items": [
                {
                    "product_id": kopi_menu["product_id"],
                    "quantity": 1,
                    "addon_option_ids": [regular],
                }
            ],
            "payment": {"to_open_bill": True},
        },
    )
    assert res.status_code == 201, res.text
    assert _last_cost(ctx, "kopi", "sale") == 150
    assert Decimal(_row(client, ctx, "kopi")["avg_unit_cost"]) == 150

    # Someone restocks at a new price before the cancel: the return still uses the sale's cost.
    _move(client, ctx, "kopi", "restock", "3982", unit_price="170000", price_unit="kg")
    assert Decimal(_row(client, ctx, "kopi")["avg_unit_cost"]) == 160  # (3982x150 + 3982x170)/7964
    res = client.post(
        f"/api/v1/ops/orders/{res.json()['id']}/cancel", headers=staff, json={"reason": "batal"}
    )
    assert res.status_code in (200, 204), res.text
    assert _last_cost(ctx, "kopi", "sale_reversal") == 150


def test_production_costs_its_raw_items(client, ctx) -> None:
    """AC4.15 (FR4.15, FR4.13)."""
    owner = ctx["owner"]
    res = client.put(
        f"/api/v1/owner/prep-items/{ctx['milk_base']}/recipe",
        headers=owner,
        json={
            "batch_yield": "2000",
            "lines": [
                {"stock_item_id": ctx["uht"], "quantity": "1700"},
                {"stock_item_id": ctx["skm"], "quantity": "200"},
                {"stock_item_id": ctx["aren"], "quantity": "100"},
            ],
        },
    )
    assert res.status_code == 200, res.text
    for item, price in (("uht", "18000"), ("skm", "26500"), ("aren", "30000")):
        assert _move(client, ctx, item, "restock", "5000", unit_price=price, price_unit="L")
    res = client.post(
        f"/api/v1/ops/outlets/{ctx['outlet']}/production-batches",
        headers={**ctx["staff"], **_key()},
        json={"prep_item_id": ctx["milk_base"], "batches": "1"},
    )
    assert res.status_code == 201, res.text
    assert _last_cost(ctx, "uht", "production_use") == 18
    assert _last_cost(ctx, "milk_base", "production") == Decimal("19.45")  # 38.900 / 2.000 ml
    row = _row(client, ctx, "milk_base")
    assert Decimal(row["avg_unit_cost"]) == Decimal("19.45")
    assert row["cost_per_display_unit"] == "19450" and row["cost_source"]["type"] == "production"

    # A raw item without a cost: the production has none of its own, so the prep item comes in
    # at its current average, which does not change.
    res = client.put(
        f"/api/v1/owner/prep-items/{ctx['saus']}/recipe",
        headers=owner,
        json={"batch_yield": "1000", "lines": [{"stock_item_id": ctx["sirup"], "quantity": "500"}]},
    )
    assert res.status_code == 200, res.text
    assert _move(client, ctx, "sirup", "adjustment", "1000").status_code == 201  # no cost
    assert _set(client, ctx, ("saus", "5000", "L")).status_code == 200
    res = client.post(
        f"/api/v1/ops/outlets/{ctx['outlet']}/production-batches",
        headers={**ctx["staff"], **_key()},
        json={"prep_item_id": ctx["saus"], "batches": "1"},
    )
    assert res.status_code == 201, res.text
    assert _last_cost(ctx, "sirup", "production_use") is None
    assert _last_cost(ctx, "saus", "production") == 5
    assert Decimal(_row(client, ctx, "saus")["avg_unit_cost"]) == 5


def test_owner_sets_costs_any_time(client, ctx) -> None:
    """AC4.16 (FR4.17, FR4.18)."""
    before = _costs(client, ctx).json()["missing_with_stock_count"]
    assert _move(client, ctx, "matcha", "adjustment", "180").status_code == 201
    body = _costs(client, ctx, missing="true").json()
    names = {i["name"] for i in body["items"]}
    assert "Matcha uji" in names and "Biji kopi uji" not in names  # filter: no cost only
    assert all(i["avg_unit_cost"] is None for i in body["items"])
    assert body["missing_with_stock_count"] == before + 1
    row = next(i for i in body["items"] if i["name"] == "Matcha uji")
    assert row["cost_source"] is None

    res = _set(client, ctx, ("matcha", "400000", "kg"))
    assert res.status_code == 200, res.text
    assert res.json()["missing_with_stock_count"] == before
    row = _row(client, ctx, "matcha")
    assert Decimal(row["avg_unit_cost"]) == 400 and row["cost_source"]["type"] == "owner"
    assert _move(client, ctx, "matcha", "waste", "10").status_code == 201

    # A week later the price changes: set again, as often as needed.
    assert _set(client, ctx, ("matcha", "450000", "kg")).status_code == 200
    assert Decimal(_row(client, ctx, "matcha")["avg_unit_cost"]) == 450
    changes = admin_sql(
        "select old_unit_cost, new_unit_cost, on_hand_at_change from app.stock_cost_changes"
        " where stock_item_id = %s order by created_at",
        (ctx["matcha"],),
    )
    assert changes == [
        (None, Decimal("400.00"), Decimal("180.000")),
        (Decimal("400.00"), Decimal("450.00"), Decimal("170.000")),
    ]
    assert _last_cost(ctx, "matcha", "waste") == 400  # past movements keep their cost

    # Decimals are optional, at most 2.
    assert _set(client, ctx, ("sirup", "1450.50", "L")).status_code == 200
    assert Decimal(_row(client, ctx, "sirup")["avg_unit_cost"]) == Decimal("1.45")
    # Errors name the row (map: details {field: lines, stock_item_id, reason}).
    res = _set(client, ctx, ("matcha", "450000", "kg"), ("sirup", "1.234", "L"))
    assert res.status_code == 422
    assert res.json()["error"]["details"] == {
        "field": "lines",
        "stock_item_id": ctx["sirup"],
        "reason": "too_many_decimals",
    }
    res = _set(client, ctx, ("sirup", "1000", "kg"))
    assert res.status_code == 422
    assert res.json()["error"]["details"] == {
        "field": "lines",
        "stock_item_id": ctx["sirup"],
        "reason": "unit_mismatch",
    }
    # Per pcs, the 2 decimals typed show as typed (O6c "Rp 450,50 / pcs").
    assert _move(client, ctx, "cup", "adjustment", "10").status_code == 201
    assert _set(client, ctx, ("cup", "450.50", "pcs")).status_code == 200
    assert _row(client, ctx, "cup")["cost_per_display_unit"] == "450.50"
    res = _set(client, ctx, ("sirup", "0", "L"))
    assert res.status_code == 422


def test_staff_never_see_or_set_costs(client, ctx) -> None:
    """AC4.17 (FR4.18, FR1.5)."""
    assert _costs(client, ctx, who="staff").status_code == 403
    assert _set(client, ctx, ("kopi", "1", "kg"), who="staff").status_code == 403

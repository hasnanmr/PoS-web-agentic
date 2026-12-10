"""T-150 prep items (bahan setengah jadi) against Postgres through RLS as app_backend.

AC4.11: batch recipe + production (raw down, prep up, one production; shortfall writes nothing;
one level). AC4.12: an order deducts the prep item, not its raw items; sold out follows the prep
item's stock; no restock / positive adjustment / PO line for a prep item; cancel returns it.
Screens O6b, S7b, M5b.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

from ..auth.keys import make_token, make_verifier
from ._db import ADMIN_URL, APP_URL, admin_sql, cleanup_domain, invite_owner

pytestmark = pytest.mark.skipif(
    not (ADMIN_URL and APP_URL), reason="TEST_DATABASE_URL / TEST_APP_DATABASE_URL not set"
)

DOMAIN = "prep.test"
OWNER = UUID("30000000-0000-0000-0000-0000000015f0")
STAFF = UUID("30000000-0000-0000-0000-0000000015f1")


def _bearer(sub: UUID, tenant: str, role: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub=str(sub), tenant_id=tenant, app_role=role)}"}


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
    pending = {"Authorization": f"Bearer {token}"}
    res = client.post(
        "/api/v1/owner/onboarding",
        headers=pending,
        json={"business": {"name": "Kopi Prep", "type": "cafe"}, "outlet": {"name": "Dago"}},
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
    staff = _bearer(STAFF, tenant, "staff")

    def item(name: str, unit: str, kind: str = "raw") -> str:
        r = client.post(
            "/api/v1/owner/stock-items",
            headers=owner,
            json={"name": name, "unit": unit, "kind": kind},
        )
        assert r.status_code == 201, r.text
        return r.json()["id"]

    ids = {
        "heavy": item("Heavy cream", "ml"),
        "gula": item("Gula halus", "g"),
        "skm": item("Susu kental manis", "ml"),
        "aren": item("Gula aren cair cup", "ml"),
        "whipped": item("Whipped cream", "g", "prep"),
        "milk_base": item("Milk base", "ml", "prep"),
        "bechamel": item("Saus bechamel", "ml", "prep"),
    }
    items = client.get("/api/v1/owner/stock-items", headers=owner).json()
    ids["uht"] = next(i["id"] for i in items if i["name"] == "Susu UHT")
    return {"tenant": tenant, "outlet": outlet, "owner": owner, "staff": staff, **ids}


def _move(client, ctx, item: str, type_: str, qty: str, who: str = "staff", price: str = "10"):
    body = {"type": type_, "stock_item_id": ctx[item], "quantity": qty}
    if type_ == "restock":  # FR4.16: a manual restock needs a price (here per base unit)
        view = client.get(f"/api/v1/ops/outlets/{ctx['outlet']}/stock", headers=ctx[who]).json()
        unit = next(i for i in view["items"] if i["stock_item_id"] == ctx[item])["unit"]
        body |= {"unit_price": price, "price_unit": unit}
    return client.post(
        f"/api/v1/ops/outlets/{ctx['outlet']}/stock-movements", headers=ctx[who], json=body
    )


def _on_hand(client, ctx, item: str) -> Decimal:
    view = client.get(f"/api/v1/ops/outlets/{ctx['outlet']}/stock", headers=ctx["staff"]).json()
    return Decimal(next(i for i in view["items"] if i["stock_item_id"] == ctx[item])["on_hand"])


def _produce(client, ctx, item: str, batches: str, key: str | None = None):
    headers = dict(ctx["staff"])
    if key:
        headers["Idempotency-Key"] = key
    return client.post(
        f"/api/v1/ops/outlets/{ctx['outlet']}/production-batches",
        headers=headers,
        json={"prep_item_id": ctx[item], "batches": batches, "note": "Kocok pagi"},
    )


def test_batch_recipe_is_raw_only_and_owner_only(client, ctx) -> None:
    url = f"/api/v1/owner/prep-items/{ctx['whipped']}/recipe"
    body = {
        "batch_yield": "500",
        "lines": [
            {"stock_item_id": ctx["heavy"], "quantity": "450"},
            {"stock_item_id": ctx["gula"], "quantity": "50"},
        ],
    }
    assert client.put(url, headers=ctx["staff"], json=body).status_code == 403
    res = client.put(url, headers=ctx["owner"], json=body)
    assert res.status_code == 200, res.text
    recipe = res.json()
    assert Decimal(recipe["batch_yield"]) == 500
    assert [(line["name"], Decimal(line["quantity"])) for line in recipe["lines"]] == [
        ("Gula halus", Decimal(50)),
        ("Heavy cream", Decimal(450)),
    ]

    # One level: Whipped cream can't go into the batch recipe of Saus bechamel (AC4.11).
    res = client.put(
        f"/api/v1/owner/prep-items/{ctx['bechamel']}/recipe",
        headers=ctx["owner"],
        json={"batch_yield": "1000", "lines": [{"stock_item_id": ctx["whipped"], "quantity": "1"}]},
    )
    assert res.status_code == 422
    assert res.json()["error"]["details"]["reason"] == "prep_ingredient_not_raw"
    # A raw item has no batch recipe.
    res = client.get(f"/api/v1/owner/prep-items/{ctx['heavy']}/recipe", headers=ctx["owner"])
    assert res.status_code == 404

    listed = client.get("/api/v1/owner/prep-items", headers=ctx["owner"]).json()
    assert [(p["name"], p["ingredient_count"]) for p in listed] == [
        ("Milk base", 0),
        ("Saus bechamel", 0),
        ("Whipped cream", 2),
    ]
    # Only prep items with a recipe can be produced (S7b dropdown).
    dropdown = client.get(
        f"/api/v1/ops/outlets/{ctx['outlet']}/prep-items", headers=ctx["staff"]
    ).json()
    assert [p["name"] for p in dropdown] == ["Whipped cream"]


def test_production_deducts_raw_and_refuses_shortfall(client, ctx) -> None:
    assert _move(client, ctx, "heavy", "restock", "900").status_code == 201
    assert _move(client, ctx, "gula", "restock", "800").status_code == 201

    capacity = client.get(
        f"/api/v1/owner/prep-items/{ctx['whipped']}/production-capacity", headers=ctx["owner"]
    ).json()
    assert [(c["outlet"], c["batches_possible"], c["limiting_stock_item"]) for c in capacity] == [
        ("Dago", 2, "Heavy cream")
    ]

    res = _produce(client, ctx, "whipped", "1", key="prod-key-0001")
    assert res.status_code == 201, res.text
    batch = res.json()
    assert Decimal(batch["produced"]["quantity"]) == 500
    assert (_on_hand(client, ctx, "heavy"), _on_hand(client, ctx, "gula")) == (450, 750)
    assert _on_hand(client, ctx, "whipped") == 500
    rows = admin_sql(
        "select type::text, quantity from app.stock_movements where production_batch_id = %s"
        " order by type::text, quantity",
        (batch["production_batch_id"],),
    )
    assert rows == [
        ("production", Decimal(500)),
        ("production_use", Decimal(-450)),
        ("production_use", Decimal(-50)),
    ]

    # Same key: same production back, nothing deducted twice.
    again = _produce(client, ctx, "whipped", "1", key="prod-key-0001")
    assert again.json()["production_batch_id"] == batch["production_batch_id"]
    assert _on_hand(client, ctx, "heavy") == 450

    # 2 more batches need 900 ml heavy cream; only 450 left → nothing changes (AC4.11).
    res = _produce(client, ctx, "whipped", "2")
    assert res.status_code == 409
    err = res.json()["error"]
    assert err["code"] == "insufficient_stock"
    assert (err["details"]["stock_item"], err["details"]["needed"], err["details"]["on_hand"]) == (
        "Heavy cream",
        "900.000",
        "450.000",
    )
    assert (_on_hand(client, ctx, "heavy"), _on_hand(client, ctx, "whipped")) == (450, 500)

    # Half a batch is allowed.
    assert _produce(client, ctx, "whipped", "0.5").status_code == 201
    assert _on_hand(client, ctx, "whipped") == 750

    # History: the Produksi filter covers productions and the raw items they used.
    hist = client.get(
        f"/api/v1/ops/outlets/{ctx['outlet']}/stock-movements",
        headers=ctx["staff"],
        params={"type": "production"},
    ).json()["items"]
    assert {r["type"] for r in hist} == {"production", "production_use"} and len(hist) == 6
    assert hist[0]["actor"] == "Rina"


def test_raw_item_used_by_prep_only_shows_lewat(client, ctx) -> None:
    view = client.get(f"/api/v1/ops/outlets/{ctx['outlet']}/stock", headers=ctx["staff"]).json()
    rows = {i["name"]: i for i in view["items"]}
    assert rows["Whipped cream"]["kind"] == "prep" and rows["Heavy cream"]["kind"] == "raw"
    assert rows["Heavy cream"]["used_in_prep"] == ["Whipped cream"]
    assert rows["Susu UHT"]["used_in_prep"] == []


def test_order_deducts_prep_item_and_cancel_returns_it(client, ctx) -> None:
    owner, staff, outlet = ctx["owner"], ctx["staff"], ctx["outlet"]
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
    products = client.get(f"/api/v1/owner/products?price_outlet_id={outlet}", headers=owner).json()
    kopi = next(p for p in products if p["name"] == "Es Kopi Susu Senja")
    res = client.put(
        f"/api/v1/owner/products/{kopi['id']}/recipe",
        headers=owner,
        json=[{"stock_item_id": ctx["milk_base"], "quantity": "150"}],
    )
    assert res.status_code == 200 and res.json()[0]["kind"] == "prep"

    # No Milk base yet → sold out (AC4.12).
    menu = {
        m["name"]: m for m in client.get(f"/api/v1/ops/outlets/{outlet}/menu", headers=staff).json()
    }
    assert menu["Es Kopi Susu Senja"]["sold_out"] is True

    for item, qty in (("uht", "5000"), ("skm", "1000"), ("aren", "1000")):
        _move(client, ctx, item, "restock", qty)
    assert _produce(client, ctx, "milk_base", "1").status_code == 201
    menu = {
        m["name"]: m for m in client.get(f"/api/v1/ops/outlets/{outlet}/menu", headers=staff).json()
    }
    assert menu["Es Kopi Susu Senja"]["sold_out"] is False

    client.patch(
        f"/api/v1/owner/outlets/{outlet}", headers=owner, json={"payment_mode": "open_bill"}
    )
    m01 = {
        "id": admin_sql(
            "insert into app.tables (tenant_id, outlet_id, name, capacity)"
            " values (%s, %s, 'M01', 4) returning id",
            (ctx["tenant"], outlet),
        )[0][0]
    }
    kopi_menu = menu["Es Kopi Susu Senja"]
    regular = next(
        o["id"] for g in kopi_menu["addon_groups"] for o in g["options"] if o["name"] == "Regular"
    )
    uht_before = _on_hand(client, ctx, "uht")
    res = client.post(
        f"/api/v1/ops/outlets/{outlet}/orders",
        headers=staff,
        json={
            "type": "dine_in",
            "table_id": str(m01["id"]),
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
    assert _on_hand(client, ctx, "milk_base") == 1850
    assert _on_hand(client, ctx, "uht") == uht_before

    res = client.post(
        f"/api/v1/ops/orders/{res.json()['id']}/cancel", headers=staff, json={"reason": "batal"}
    )
    assert res.status_code in (200, 204), res.text
    assert _on_hand(client, ctx, "milk_base") == 2000
    assert _on_hand(client, ctx, "uht") == uht_before


def test_prep_item_never_restocked_bought_or_adjusted_up(client, ctx) -> None:
    for type_, qty in (("restock", "100"), ("adjustment", "100")):
        res = _move(client, ctx, "milk_base", type_, qty)
        assert res.status_code == 409
        assert res.json()["error"]["code"] == "prep_item_needs_production"
    # Opname (negative adjustment) and waste are fine.
    assert _move(client, ctx, "milk_base", "adjustment", "-50").status_code == 201
    assert _move(client, ctx, "milk_base", "waste", "50").status_code == 201

    supplier = client.post(
        "/api/v1/owner/suppliers", headers=ctx["owner"], json={"name": "CV Susu"}
    ).json()
    res = client.post(
        f"/api/v1/ops/outlets/{ctx['outlet']}/purchase-orders",
        headers=ctx["staff"],
        json={
            "supplier_id": supplier["id"],
            "ordered_on": str(date.today()),
            "payment_term": "pay_later",
            "due_date": str(date.today() + timedelta(days=7)),
            "lines": [
                {"stock_item_id": ctx["milk_base"], "quantity": "2", "unit": "L", "unit_price": 1}
            ],
        },
    )
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "prep_item_needs_production"

    # The DB refuses it too, even past the API.
    with pytest.raises(Exception, match="prep_item_needs_production"):
        admin_sql(
            "insert into app.stock_movements (tenant_id, outlet_id, stock_item_id, type, quantity,"
            " actor_type) values (%s, %s, %s, 'restock', 1, 'system')",
            (ctx["tenant"], ctx["outlet"], ctx["milk_base"]),
        )


def test_kind_locked_and_archive_guard(client, ctx) -> None:
    owner = ctx["owner"]
    res = client.patch(
        f"/api/v1/owner/stock-items/{ctx['whipped']}", headers=owner, json={"kind": "raw"}
    )
    assert res.status_code == 409 and res.json()["error"]["code"] == "stock_item_kind_locked"
    res = client.delete(f"/api/v1/owner/stock-items/{ctx['heavy']}", headers=owner)
    assert res.status_code == 409 and res.json()["error"]["code"] == "stock_item_in_prep_recipe"

    # An unused item may still switch kind.
    fresh = client.post(
        "/api/v1/owner/stock-items", headers=owner, json={"name": "Saus keju", "unit": "ml"}
    ).json()["id"]
    res = client.patch(f"/api/v1/owner/stock-items/{fresh}", headers=owner, json={"kind": "prep"})
    assert res.status_code == 204
    items = {i["name"]: i for i in client.get("/api/v1/owner/stock-items", headers=owner).json()}
    assert items["Saus keju"]["kind"] == "prep" and items["Heavy cream"]["kind"] == "raw"

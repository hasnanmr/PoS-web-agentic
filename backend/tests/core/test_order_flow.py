"""Order status machine: table QR orders waiting for staff acceptance (FR10.10, T-151)."""

from __future__ import annotations

from typing import Any

from app.core import order_flow


def _order(**over: Any) -> dict[str, Any]:
    return {
        "channel": "web_table",
        "type": "dine_in",
        "payment_mode": "open_bill",
        "status": "pending_acceptance",
        "payment_status": "unpaid",
        **over,
    }


def test_pending_acceptance_offers_only_accept_and_reject() -> None:
    order = _order()
    assert order_flow.flow_of(order) == "open_bill"
    assert order_flow.next_statuses(order) == ()
    assert order_flow.allowed_actions(order) == ["accept_into_bill", "reject"]


def test_accepted_qr_order_follows_the_open_bill_flow() -> None:
    order = _order(status="confirmed")
    assert order_flow.next_statuses(order) == ("preparing",)
    assert order_flow.allowed_actions(order) == ["preparing", "cancel"]
    served = _order(status="served")
    assert "completed" not in order_flow.allowed_actions(served)


def test_pay_first_table_order_is_unchanged() -> None:
    order = _order(payment_mode="pay_first", status="pending_payment")
    assert order_flow.flow_of(order) == "pay_first"
    assert order_flow.allowed_actions(order) == ["cancel"]

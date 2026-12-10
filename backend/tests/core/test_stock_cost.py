"""T-156 stock cost helpers (stock_cost.py): price parsing, derived costs, O6c display."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.core import stock_cost
from app.core.errors import ValidationFailedError


def test_a_huge_price_is_too_large_not_a_crash() -> None:
    # quantize() would raise InvalidOperation past 28 digits; the size check runs first.
    for value in ("1e30", "1000000000000"):
        with pytest.raises(ValidationFailedError) as exc:
            stock_cost.parse_price(value, field="unit_price")
        assert exc.value.details == {"field": "unit_price", "reason": "too_large"}


def test_a_rp_0_derived_cost_is_no_cost() -> None:
    """A Rp 0 PO line, or a production / per-kg price that rounds below Rp 0,005 per base unit,
    must not set a Rp 0 average."""
    assert stock_cost.computed_cost(Decimal(0) / 1000) is None
    assert stock_cost.computed_cost(Decimal(4) / 1000) is None
    assert stock_cost.computed_cost(Decimal(18000) / 1000) == Decimal("18.00")
    assert stock_cost.computed_cost(Decimal(38900) / 2000) == Decimal("19.45")


def test_cost_per_display_unit_keeps_pcs_decimals() -> None:
    assert stock_cost.cost_per_display_unit(Decimal("450.50"), "pcs") == Decimal("450.50")
    assert str(stock_cost.cost_per_display_unit(Decimal("450.00"), "pcs")) == "450"
    assert str(stock_cost.cost_per_display_unit(Decimal("19.45"), "ml")) == "19450"
    assert stock_cost.cost_per_display_unit(None, "g") is None

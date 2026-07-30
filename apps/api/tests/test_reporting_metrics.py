from decimal import Decimal

from stockhub.modules.reporting.service import _margin


def test_gross_margin_uses_net_sales_excluding_tax() -> None:
    assert _margin(Decimal("25000"), Decimal("100000")) == Decimal("25.00")


def test_gross_margin_is_zero_without_net_sales() -> None:
    assert _margin(Decimal("0"), Decimal("0")) == Decimal("0")

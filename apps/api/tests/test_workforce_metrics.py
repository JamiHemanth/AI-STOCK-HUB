from decimal import Decimal

from stockhub.modules.workforce.service import _attainment, _overall


def test_attainment_uses_verified_actual_against_configured_target() -> None:
    assert _attainment(Decimal("125000"), Decimal("100000")) == Decimal("125.00")
    assert _attainment(Decimal("50"), Decimal("0")) == Decimal("0")


def test_overall_ignores_unconfigured_targets() -> None:
    result = _overall(
        [
            (Decimal("120"), Decimal("100")),
            (Decimal("8"), Decimal("10")),
            (Decimal("99"), Decimal("0")),
        ]
    )
    assert result == Decimal("100.00")

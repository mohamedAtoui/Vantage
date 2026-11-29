from decimal import Decimal

import pytest
from pydantic import ValidationError

from backend.agents.nodes.financial_modeler import projection_from_model
from backend.agents.state import BenefitItem, CostItem
from backend.services.finance import calculate_projection


def cost(values):
    return CostItem(
        category="Test",
        description="Assumed cost",
        **dict(zip(("year_1", "year_2", "year_3"), values, strict=True)),
    )


def benefit(values):
    return BenefitItem(
        category="Test",
        description="Assumed saving",
        confidence=0.5,
        **dict(zip(("year_1", "year_2", "year_3"), values, strict=True)),
    )


def test_projection_matches_hand_calculation():
    result = calculate_projection(
        [cost([120000, 40000, 40000])], [benefit([60000, 120000, 150000])]
    )
    # Net flows -60k, +80k, +110k; NPV = (-72600 + 88000 + 110000) / 1.331.
    assert result.net_present_value == Decimal("94214.88")
    assert result.roi_percentage == Decimal("65.00")  # (330k - 200k) / 200k
    assert result.break_even_months == 24
    assert result.best_case_roi == Decimal("147.50")  # 396k / 160k - 1
    assert result.worst_case_roi == Decimal("10.00")  # 264k / 240k - 1
    assert result.cash_flow_timing == "end_of_year"


def test_year_end_discounting_and_decimal_addition():
    result = calculate_projection(
        [cost(["0.10", 0, 0]), cost(["0.20", 0, 0])], [benefit(["1.40", 0, 0])]
    )
    assert result.total_cost_year_1 == Decimal("0.30")
    assert result.net_present_value == Decimal("1.00")  # 1.10 / 1.10
    assert result.break_even_months == 12


def test_generated_totals_are_ignored():
    result = projection_from_model(
        {
            "implementation_costs": [cost([100, 0, 0]).model_dump(mode="json")],
            "projected_benefits": [benefit([0, 0, 0]).model_dump(mode="json")],
            "total_cost_year_1": 0,
            "net_present_value": 999999,
            "roi_percentage": 99999,
            "break_even_months": 0,
        }
    )
    assert result.total_cost_year_1 == Decimal("100.00")
    assert result.net_present_value == Decimal("-90.91")
    assert result.roi_percentage == Decimal("-100.00")
    assert result.break_even_months is None
    assert "Not reached" in result.payback_period


def test_zero_cost_roi_and_payback_are_undefined():
    result = calculate_projection([cost([0, 0, 0])], [benefit([10, 10, 10])])
    assert result.roi_percentage is None
    assert result.best_case_roi is None
    assert result.worst_case_roi is None
    assert result.break_even_months is None


def test_empty_initial_year_does_not_claim_early_payback():
    result = calculate_projection([cost([0, 100, 0])], [benefit([0, 0, 200])])
    assert result.break_even_months == 36


@pytest.mark.parametrize("amount", [-1, "NaN", "Infinity", True, "0.001"])
def test_invalid_money_rejected(amount):
    with pytest.raises(ValidationError):
        cost([amount, 0, 0])


def test_empty_line_items_rejected():
    with pytest.raises(ValueError):
        calculate_projection([], [benefit([0, 0, 0])])

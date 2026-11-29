"""Deterministic three-year arithmetic; input estimates are not observed outcomes."""

from decimal import ROUND_HALF_UP, Decimal, localcontext

from backend.agents.state import BenefitItem, CostItem, ROIProjection

CENT = Decimal("0.01")
DISCOUNT = Decimal("0.10")
SENSITIVITY = Decimal("0.20")


def rounded(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def percent(value) -> str:
    return "Not defined" if value is None else f"{value:.1f}%"


def calculate_projection(
    costs: list[CostItem],
    benefits: list[BenefitItem],
    *,
    assumptions: list[str] | None = None,
    risk_factors: list[str] | None = None,
    confidence_level: float = 0.0,
) -> ROIProjection:
    if not costs or not benefits:
        raise ValueError("Provide explicit cost and benefit line items")
    with localcontext() as context:
        context.prec = 28
        annual_cost = [
            sum((getattr(row, f"year_{year}") for row in costs), Decimal(0)) for year in range(1, 4)
        ]
        annual_benefit = [
            sum((getattr(row, f"year_{year}") for row in benefits), Decimal(0))
            for year in range(1, 4)
        ]
        total_cost, total_benefit = sum(annual_cost), sum(annual_benefit)

        def roi(cost, benefit):
            return rounded(100 * (benefit - cost) / cost) if cost else None

        npv = sum(
            (benefit - cost) / (1 + DISCOUNT) ** year
            for year, (cost, benefit) in enumerate(zip(annual_cost, annual_benefit), 1)
        )
        cumulative = Decimal(0)
        break_even = None
        costs_incurred = Decimal(0)
        for year, (cost, benefit) in enumerate(zip(annual_cost, annual_benefit), 1):
            cumulative += benefit - cost
            costs_incurred += cost
            if costs_incurred and cumulative >= 0 and break_even is None:
                break_even = 12 * year
        if not total_cost:
            payback = "Not defined: no modeled costs"
        elif break_even is None:
            payback = "Not reached within 36 months"
        else:
            payback = f"End of Year {break_even // 12} ({break_even} months; annual resolution)"
        fixed_assumptions = [
            "USD nominal flows, all at year end; no terminal value.",
            "NPV uses 10% annual discounting; ROI is undiscounted net benefits / costs.",
            "Payback uses annual boundaries only; no month-by-month interpolation is claimed.",
            "Sensitivity: best costs -20%, benefits +20%; worst costs +20%, benefits -20%.",
            "Sensitivity scenarios are not confidence intervals.",
            "Line items and confidence scores are assumptions requiring review.",
        ]
        return ROIProjection(
            implementation_costs=costs,
            projected_benefits=benefits,
            **{
                f"total_cost_year_{year}": rounded(value)
                for year, value in enumerate(annual_cost, 1)
            },
            **{
                f"total_benefit_year_{year}": rounded(value)
                for year, value in enumerate(annual_benefit, 1)
            },
            net_present_value=rounded(npv),
            roi_percentage=roi(total_cost, total_benefit),
            break_even_months=break_even,
            payback_period=payback,
            confidence_level=confidence_level,
            risk_factors=risk_factors or [],
            best_case_roi=roi(total_cost * (1 - SENSITIVITY), total_benefit * (1 + SENSITIVITY)),
            worst_case_roi=roi(total_cost * (1 + SENSITIVITY), total_benefit * (1 - SENSITIVITY)),
            discount_rate=DISCOUNT,
            sensitivity_fraction=SENSITIVITY,
            assumptions=[*(assumptions or []), *fixed_assumptions],
        )

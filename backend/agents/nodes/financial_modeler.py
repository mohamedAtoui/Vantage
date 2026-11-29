"""Ask for explicit assumptions and line items; compute every aggregate in code."""

import json
import logging
from decimal import Decimal

from anthropic import Anthropic
from langchain_core.messages import AIMessage

from backend.agents.state import BenefitItem, CostItem, ROIProjection, VantageState
from backend.config import get_settings
from backend.services.finance import calculate_projection, percent

logger = logging.getLogger(__name__)


def projection_from_model(data: dict) -> ROIProjection:
    return calculate_projection(
        [CostItem(**row) for row in data.get("implementation_costs", [])],
        [BenefitItem(**row) for row in data.get("projected_benefits", [])],
        confidence_level=data.get("confidence_level", 0),
        assumptions=data.get("assumptions", []),
        risk_factors=data.get("risk_factors", []),
    )


def financial_modeler(state: VantageState) -> dict:
    assessment = state.get("assessment_request")
    if assessment is None:
        return {"errors": state.get("errors", []) + ["Financial modeling needs an assessment"]}
    settings = get_settings()
    prompt = f"""Estimate explicit three-year USD line items for this proposed project.
{assessment.model_dump_json()}

These are assumptions, not observed financial outcomes. No verified benchmark is
implied by the supplied project description. State the operational quantities,
unit prices, adoption and ramp-up assumptions behind every benefit estimate.
Do not calculate totals, NPV, ROI, payback or scenario results; application code does that.
Return JSON only:
{{"implementation_costs":[{{"category":"Implementation",
"description":"Work and unit-price assumptions",
"year_1":0,"year_2":0,"year_3":0,"is_recurring":false}}],
"projected_benefits":[{{"category":"Savings","description":"Quantity × unit value assumptions",
"year_1":0,"year_2":0,"year_3":0,"confidence":0}}],
"confidence_level":0,"risk_factors":[],"assumptions":[]}}
Use nonnegative finite amounts. Confidence is subjective, not a statistical interval."""
    try:
        client = Anthropic(api_key=settings.anthropic_api_key)
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=3000,
            temperature=settings.agent_temperature,
            messages=[{"role": "user", "content": prompt}],
        )
        text = response.content[0].text
        if "```json" in text:
            text = text.split("```json", 1)[1].split("```", 1)[0]
        projection = projection_from_model(json.loads(text, parse_float=Decimal))
        return {
            "roi_projection": projection,
            "current_phase": "strategy",
            "messages": [AIMessage(content=format_financial_summary(projection))],
        }
    except Exception as exc:
        logger.warning("Financial modeling failed: %s", type(exc).__name__)
        return {
            "errors": state.get("errors", [])
            + [f"Financial modeling failed: {type(exc).__name__}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }


def format_financial_summary(roi: ROIProjection) -> str:
    rows = [
        "## Financial assumptions",
        "",
        "| USD | Year 1 | Year 2 | Year 3 |",
        "| --- | ---: | ---: | ---: |",
    ]
    for name, prefix in [("Costs", "cost"), ("Benefits", "benefit")]:
        values = [getattr(roi, f"total_{prefix}_year_{year}") for year in range(1, 4)]
        rows.append(f"| {name} | " + " | ".join(f"{value:,.2f}" for value in values) + " |")
    rows += [
        "",
        f"NPV (10%, year-end): **${roi.net_present_value:,.2f}**. "
        f"Undiscounted ROI: **{percent(roi.roi_percentage)}**.",
        f"Payback: {roi.payback_period}.",
        "",
        f"Sensitivity ROI: best {percent(roi.best_case_roi)}, worst {percent(roi.worst_case_roi)}.",
        "",
        "Assumptions:",
        "",
        *[f"- {value}" for value in roi.assumptions],
        "",
        "Risks:",
        "",
        *[f"- {value}" for value in roi.risk_factors],
    ]
    return "\n".join(rows)

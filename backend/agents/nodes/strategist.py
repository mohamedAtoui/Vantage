"""Draft a conditional implementation recommendation from the supplied evidence."""

import json
import logging

from anthropic import Anthropic
from langchain_core.messages import AIMessage

from backend.agents.nodes.financial_modeler import format_financial_summary
from backend.agents.state import StrategicRecommendation, VantageState
from backend.config import get_settings
from backend.prompts.templates import STRATEGIST_SYSTEM

logger = logging.getLogger(__name__)


def grounded_recommendation(data: dict, state: VantageState) -> StrategicRecommendation:
    """Keep only retrieved, curator-verified IDs; generated citations are not evidence."""
    result = state.get("benchmark_results")
    allowed = (
        {case.id for case in result.similar_cases if case.evidence_status == "verified_source"}
        if result
        else set()
    )
    values = {
        **data,
        "evidence_ids": [
            key for key in dict.fromkeys(data.get("evidence_ids", [])) if key in allowed
        ],
    }
    return StrategicRecommendation.model_validate(values)


def strategist(state: VantageState) -> dict:
    assessment = state.get("assessment_request")
    if assessment is None:
        return {"errors": ["Strategy requires an assessment request"]}
    settings = get_settings()
    context = [assessment.model_dump_json()]
    if feasibility := state.get("feasibility_score"):
        context.append("Subjective feasibility judgment:\n" + feasibility.model_dump_json())
    if roi := state.get("roi_projection"):
        context.append(format_financial_summary(roi))
    benchmarks = state.get("benchmark_results")
    verified = (
        [
            case.model_dump(mode="json")
            for case in benchmarks.similar_cases
            if case.evidence_status == "verified_source"
        ]
        if benchmarks
        else []
    )
    context.append(
        "Curator-verified source records (empty means no benchmark evidence):\n"
        + json.dumps(verified)
    )
    schema = json.dumps(StrategicRecommendation.model_json_schema())
    prompt = (
        "\n\n".join(context)
        + f"""

Return JSON matching this schema: {schema}
Identify assumptions explicitly. Cite only IDs in the supplied verified records in evidence_ids.
Use an empty evidence_ids list when no verified source supports the recommendation.
Do not invent publications, success rates, case outcomes or financial measurements.
Source-backed records establish attributed page claims, not independent audited outcomes.
Null quantities are unknown. Adoption or hours saved do not establish ROI or cash savings.
Propose measurable pilot acceptance criteria and explain remaining evidence gaps.
"""
    )
    try:
        response = Anthropic(api_key=settings.anthropic_api_key).messages.create(
            model=settings.anthropic_model,
            max_tokens=3500,
            system=STRATEGIST_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
            temperature=settings.agent_temperature,
        )
        text = response.content[0].text
        if "```json" in text:
            text = text.split("```json", 1)[1].split("```", 1)[0]
        strategy = grounded_recommendation(json.loads(text), state)
        review = should_trigger_human_review(state, strategy)
        return {
            "strategic_recommendation": strategy,
            "requires_human_review": review,
            "current_phase": "review" if review else "report",
            "messages": [AIMessage(content=f"{strategy.decision.upper()}: {strategy.headline}")],
        }
    except Exception as exc:
        logger.warning("Strategy failed: %s", type(exc).__name__)
        return {"errors": [f"Strategy failed: {type(exc).__name__}"]}


def should_trigger_human_review(state: VantageState, strategy: StrategicRecommendation) -> bool:
    settings = get_settings()
    if strategy.confidence < settings.confidence_threshold:
        return True
    roi = state.get("roi_projection")
    if roi is None:
        return True
    total = roi.total_cost_year_1 + roi.total_cost_year_2 + roi.total_cost_year_3
    return (strategy.decision == "conditional" and total > 500000) or abs(
        roi.net_present_value
    ) > settings.high_impact_threshold

"""
Technical Feasibility Analyst Node

Evaluates AI implementation feasibility across technical complexity,
data readiness, organizational capacity, and implementation risk.
"""

import json
import logging

from anthropic import Anthropic
from langchain_core.messages import AIMessage

from backend.agents.state import FeasibilityScore, VantageState
from backend.config import get_settings
from backend.prompts.templates import TECHNICAL_ANALYST_SYSTEM

logger = logging.getLogger(__name__)
settings = get_settings()


def technical_analyst(state: VantageState) -> dict:
    """
    Analyze technical feasibility of the AI implementation.

    This node:
    1. Takes the structured assessment request
    2. Evaluates across 4 dimensions
    3. Returns feasibility scores and recommendations

    Args:
        state: Current workflow state with assessment_request

    Returns:
        Dict with feasibility_score and state updates
    """
    client = Anthropic(api_key=settings.anthropic_api_key)

    assessment = state.get("assessment_request")
    if not assessment:
        return {
            "errors": state.get("errors", []) + ["No assessment request found"],
        }

    # Build analysis prompt
    analysis_prompt = f"""Analyze the technical feasibility of this AI implementation opportunity:

## Business Context
- **Industry:** {assessment.industry}
- **Organization Size:** {assessment.organization_size}
- **Technical Maturity:** {assessment.technical_maturity}

## Proposed Use Case
{assessment.use_case_description}

## Current State
{assessment.current_state}

## Pain Points
{chr(10).join(f"- {p}" for p in assessment.pain_points)}

## Constraints
{chr(10).join(assessment.constraints) or "None specified"}

## Additional Context
- Budget Range: {assessment.budget_range or "Not specified"}
- Timeline: {assessment.timeline_preference or "Not specified"}

---

Provide your feasibility assessment as a JSON object:
```json
{{
    "technical_complexity": <1-10>,
    "data_readiness": <1-10>,
    "organizational_capacity": <1-10>,
    "implementation_risk": <1-10>,
    "overall_score": <calculated weighted average>,
    "confidence": <0-1>,
    "bottlenecks": ["list of primary blockers"],
    "recommendations": ["list of specific recommendations"],
    "go_no_go": "go | no_go | conditional",
    "rationale": "brief explanation"
}}
```

Remember:
- technical_complexity: Higher = more complex
- data_readiness: Higher = better prepared
- organizational_capacity: Higher = more capable
- implementation_risk: Higher = more risky
- overall_score = ((11-technical)×0.25 + data×0.30 + org×0.25 + (11-risk)×0.20)
- go >= 6.5, conditional 4.5-6.5, no_go < 4.5"""

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=2500,
            system=TECHNICAL_ANALYST_SYSTEM,
            messages=[{"role": "user", "content": analysis_prompt}],
            temperature=settings.agent_temperature,
        )

        response_text = response.content[0].text

        # Parse JSON from response
        json_match = (
            response_text.split("```json")[-1].split("```")[0]
            if "```json" in response_text
            else response_text
        )
        data = json.loads(json_match.strip())

        # Validate with Pydantic
        feasibility_score = feasibility_from_model(data)

        summary = (
            f"Feasibility judgment: {feasibility_score.go_no_go.upper()} "
            f"({feasibility_score.overall_score:.1f}/10).\n"
            f"{feasibility_score.rationale}\nScores are subjective and require review."
        )

        return {
            "feasibility_score": feasibility_score,
            "messages": [AIMessage(content=summary)],
        }

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse technical analysis: {e}")
        return {
            "errors": state.get("errors", []) + [f"Technical analysis parsing error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }
    except Exception as e:
        logger.error(f"Technical analyst error: {e}")
        return {
            "errors": state.get("errors", []) + [f"Technical analysis error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }


def feasibility_from_model(data: dict) -> FeasibilityScore:
    result = FeasibilityScore.model_validate(data)
    score = (
        (11 - result.technical_complexity) * 0.25
        + result.data_readiness * 0.30
        + result.organizational_capacity * 0.25
        + (11 - result.implementation_risk) * 0.20
    )
    result.overall_score = round(score, 2)
    result.go_no_go = "go" if score >= 6.5 else "conditional" if score >= 4.5 else "no_go"
    return result

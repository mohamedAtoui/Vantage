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
{chr(10).join(f'- {p}' for p in assessment.pain_points)}

## Constraints
{chr(10).join(f'- {c}' for c in assessment.constraints) if assessment.constraints else 'None specified'}

## Additional Context
- Budget Range: {assessment.budget_range or 'Not specified'}
- Timeline: {assessment.timeline_preference or 'Not specified'}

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
- overall_score = (technical×0.25 + data×0.30 + org×0.25 + (10-risk)×0.20)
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
        json_match = response_text.split("```json")[-1].split("```")[0] if "```json" in response_text else response_text
        data = json.loads(json_match.strip())

        # Validate with Pydantic
        feasibility_score = FeasibilityScore(**data)

        # Create formatted summary
        score_bar = lambda score: "█" * int(score) + "░" * (10 - int(score))

        summary = f"""## Technical Feasibility Analysis

### Dimension Scores

| Dimension | Score | Assessment |
|-----------|-------|------------|
| Technical Complexity | {score_bar(feasibility_score.technical_complexity)} {feasibility_score.technical_complexity}/10 | {"Low" if feasibility_score.technical_complexity <= 3 else "Moderate" if feasibility_score.technical_complexity <= 6 else "High"} complexity |
| Data Readiness | {score_bar(feasibility_score.data_readiness)} {feasibility_score.data_readiness}/10 | {"Poor" if feasibility_score.data_readiness <= 3 else "Adequate" if feasibility_score.data_readiness <= 6 else "Strong"} |
| Org Capacity | {score_bar(feasibility_score.organizational_capacity)} {feasibility_score.organizational_capacity}/10 | {"Limited" if feasibility_score.organizational_capacity <= 3 else "Moderate" if feasibility_score.organizational_capacity <= 6 else "High"} |
| Implementation Risk | {score_bar(feasibility_score.implementation_risk)} {feasibility_score.implementation_risk}/10 | {"Low" if feasibility_score.implementation_risk <= 3 else "Moderate" if feasibility_score.implementation_risk <= 6 else "High"} risk |

### Overall Feasibility Score: {feasibility_score.overall_score:.1f}/10

**Recommendation: {feasibility_score.go_no_go.upper()}** (Confidence: {feasibility_score.confidence:.0%})

**Rationale:** {feasibility_score.rationale}

### Key Bottlenecks
{chr(10).join(f'- {b}' for b in feasibility_score.bottlenecks)}

### Recommendations
{chr(10).join(f'- {r}' for r in feasibility_score.recommendations)}

---
*Proceeding to {"financial analysis" if feasibility_score.go_no_go != "no_go" else "generating final report"}...*"""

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

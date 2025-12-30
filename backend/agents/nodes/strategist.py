"""
Strategist Node

Synthesizes all analysis into strategic recommendations including
build/buy analysis, implementation roadmap, and risk mitigation.
"""

import json
import logging

from anthropic import Anthropic
from langchain_core.messages import AIMessage

from backend.agents.state import (
    RoadmapPhase,
    StrategicRecommendation,
    VantageState,
)
from backend.config import get_settings
from backend.prompts.templates import STRATEGIST_SYSTEM

logger = logging.getLogger(__name__)
settings = get_settings()


def strategist(state: VantageState) -> dict:
    """
    Generate strategic recommendations synthesizing all analysis.

    This node:
    1. Reviews feasibility, financial, and benchmark data
    2. Makes go/no-go recommendation with confidence
    3. Provides build vs buy analysis
    4. Creates phased implementation roadmap
    5. Identifies risks and mitigation strategies

    Args:
        state: Current workflow state with all analysis

    Returns:
        Dict with strategic_recommendation and state updates
    """
    client = Anthropic(api_key=settings.anthropic_api_key)

    assessment = state.get("assessment_request")
    feasibility = state.get("feasibility_score")
    roi = state.get("roi_projection")
    benchmarks = state.get("benchmark_results")

    if not assessment:
        return {
            "errors": state.get("errors", []) + ["No assessment request for strategy"],
        }

    # Build comprehensive context
    context_parts = []

    context_parts.append(f"""## Business Context
- Industry: {assessment.industry}
- Organization Size: {assessment.organization_size}
- Technical Maturity: {assessment.technical_maturity}
- Use Case: {assessment.use_case_description}
- Current State: {assessment.current_state}
- Pain Points: {', '.join(assessment.pain_points)}
- Constraints: {', '.join(assessment.constraints) if assessment.constraints else 'None specified'}
- Budget: {assessment.budget_range or 'Not specified'}
- Timeline: {assessment.timeline_preference or 'Not specified'}""")

    if feasibility:
        context_parts.append(f"""## Feasibility Assessment
- Overall Score: {feasibility.overall_score:.1f}/10
- Technical Complexity: {feasibility.technical_complexity}/10
- Data Readiness: {feasibility.data_readiness}/10
- Organizational Capacity: {feasibility.organizational_capacity}/10
- Implementation Risk: {feasibility.implementation_risk}/10
- Preliminary Recommendation: {feasibility.go_no_go.upper()}
- Confidence: {feasibility.confidence:.0%}
- Bottlenecks: {', '.join(feasibility.bottlenecks)}
- Recommendations: {', '.join(feasibility.recommendations)}""")

    if roi:
        context_parts.append(f"""## Financial Analysis
- 3-Year Investment: ${roi.total_cost_year_1 + roi.total_cost_year_2 + roi.total_cost_year_3:,.0f}
- 3-Year Benefits: ${roi.total_benefit_year_1 + roi.total_benefit_year_2 + roi.total_benefit_year_3:,.0f}
- NPV: ${roi.net_present_value:,.0f}
- ROI: {roi.roi_percentage:.0f}%
- Break-Even: {roi.payback_period}
- Best/Base/Worst Case: {roi.best_case_roi:.0f}% / {roi.roi_percentage:.0f}% / {roi.worst_case_roi:.0f}%
- Risk Factors: {', '.join(roi.risk_factors[:3])}""")

    if benchmarks and benchmarks.similar_cases:
        approaches = {}
        for case in benchmarks.similar_cases:
            approach = case.implementation_approach
            if approach not in approaches:
                approaches[approach] = []
            approaches[approach].append(f"{case.title} ({case.roi_achieved:.0f}% ROI)")

        context_parts.append(f"""## Benchmark Insights
- Average ROI: {benchmarks.average_roi:.0f}%
- Success Rate: {benchmarks.success_rate:.0%}
- Typical Timeline: {benchmarks.typical_timeline}
- Success Patterns: {', '.join(benchmarks.success_patterns[:3])}
- Failure Modes: {', '.join(benchmarks.failure_modes[:3])}
- Implementation Approaches Used:
{chr(10).join(f'  - {approach}: {", ".join(cases[:2])}' for approach, cases in approaches.items())}""")

    context = "\n\n".join(context_parts)

    # Request strategic recommendation
    strategy_prompt = f"""{context}

---

Provide your strategic recommendation as JSON:
```json
{{
    "decision": "go|no_go|conditional",
    "confidence": 0.85,
    "headline": "One-line executive summary of recommendation",
    "recommended_approach": "build|buy|hybrid|defer",
    "approach_rationale": "Why this approach is best for this situation",
    "alternatives": [
        "Alternative 1 and why it was not recommended",
        "Alternative 2 and why it was not recommended"
    ],
    "roadmap": [
        {{
            "phase_number": 1,
            "name": "Pilot",
            "objectives": ["Validate core hypothesis", "Prove technical feasibility"],
            "deliverables": ["Working prototype", "Initial metrics"],
            "resources_needed": ["2 ML engineers", "1 PM"],
            "success_criteria": ["80% accuracy on test set", "User feedback positive"],
            "risks": ["Data quality issues", "Scope creep"]
        }},
        {{
            "phase_number": 2,
            "name": "Scale",
            "objectives": ["Expand to full deployment"],
            "deliverables": ["Production system", "Training materials"],
            "resources_needed": ["4 ML engineers", "2 DevOps"],
            "success_criteria": ["95% uptime", "20% efficiency gain"],
            "risks": ["Integration challenges", "Change management"]
        }},
        {{
            "phase_number": 3,
            "name": "Optimize",
            "objectives": ["Continuous improvement", "Expand capabilities"],
            "deliverables": ["Enhanced features", "ROI report"],
            "resources_needed": ["2 ML engineers", "Data analyst"],
            "success_criteria": ["Target ROI achieved", "User satisfaction >4/5"],
            "risks": ["Model drift", "Competing priorities"]
        }}
    ],
    "key_risks": [
        "Risk 1 description",
        "Risk 2 description"
    ],
    "mitigation_strategies": [
        "Mitigation for risk 1",
        "Mitigation for risk 2"
    ],
    "team_composition": [
        "Role 1: responsibilities",
        "Role 2: responsibilities"
    ],
    "estimated_budget": "$X-Y range",
    "critical_success_factors": [
        "Success factor 1",
        "Success factor 2"
    ],
    "early_warning_signs": [
        "Warning sign 1",
        "Warning sign 2"
    ]
}}
```

Be decisive and specific. Executives want clear guidance, not endless caveats."""

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=3500,
            system=STRATEGIST_SYSTEM,
            messages=[{"role": "user", "content": strategy_prompt}],
            temperature=settings.agent_temperature,
        )

        response_text = response.content[0].text

        # Parse JSON
        json_match = response_text.split("```json")[-1].split("```")[0] if "```json" in response_text else response_text
        data = json.loads(json_match.strip())

        # Convert roadmap to RoadmapPhase objects
        roadmap = []
        for phase_data in data.get("roadmap", []):
            try:
                roadmap.append(RoadmapPhase(**phase_data))
            except Exception as e:
                logger.warning(f"Failed to parse roadmap phase: {e}")

        strategic_recommendation = StrategicRecommendation(
            decision=data.get("decision", "conditional"),
            confidence=data.get("confidence", 0.7),
            headline=data.get("headline", ""),
            recommended_approach=data.get("recommended_approach", "hybrid"),
            approach_rationale=data.get("approach_rationale", ""),
            alternatives=data.get("alternatives", []),
            roadmap=roadmap,
            key_risks=data.get("key_risks", []),
            mitigation_strategies=data.get("mitigation_strategies", []),
            team_composition=data.get("team_composition", []),
            estimated_budget=data.get("estimated_budget", "Not estimated"),
            critical_success_factors=data.get("critical_success_factors", []),
            early_warning_signs=data.get("early_warning_signs", []),
        )

        # Check if human review is needed
        requires_review = should_trigger_human_review(state, strategic_recommendation)

        # Create summary message
        summary = format_strategy_summary(strategic_recommendation)

        return {
            "strategic_recommendation": strategic_recommendation,
            "requires_human_review": requires_review,
            "current_phase": "review" if requires_review else "report",
            "messages": [AIMessage(content=summary)],
        }

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse strategy: {e}")
        return {
            "errors": state.get("errors", []) + [f"Strategy parsing error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }
    except Exception as e:
        logger.error(f"Strategist error: {e}")
        return {
            "errors": state.get("errors", []) + [f"Strategy error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }


def should_trigger_human_review(state: VantageState, strategy: StrategicRecommendation) -> bool:
    """Determine if human review should be triggered."""
    settings = get_settings()

    # Low confidence triggers review
    if strategy.confidence < settings.confidence_threshold:
        logger.info(f"Human review triggered: confidence {strategy.confidence} < {settings.confidence_threshold}")
        return True

    # Conditional decision with significant investment
    roi = state.get("roi_projection")
    if strategy.decision == "conditional" and roi:
        total_investment = roi.total_cost_year_1 + roi.total_cost_year_2 + roi.total_cost_year_3
        if total_investment > 500000:  # $500K+ conditional decisions need review
            logger.info(f"Human review triggered: conditional decision with ${total_investment:,.0f} investment")
            return True

    # High-impact NPV decisions
    if roi and abs(roi.net_present_value) > settings.high_impact_threshold:
        logger.info(f"Human review triggered: NPV ${roi.net_present_value:,.0f} > ${settings.high_impact_threshold:,.0f}")
        return True

    return False


def format_strategy_summary(strategy: StrategicRecommendation) -> str:
    """Format strategic recommendation as a summary message."""

    decision_emoji = {"go": "🟢", "conditional": "🟡", "no_go": "🔴"}.get(strategy.decision, "⚪")

    roadmap_summary = []
    for phase in strategy.roadmap[:3]:
        roadmap_summary.append(
            f"**Phase {phase.phase_number}: {phase.name}**\n"
            f"  - Objectives: {', '.join(phase.objectives[:2])}\n"
            f"  - Key Deliverables: {', '.join(phase.deliverables[:2])}"
        )

    return f"""## Strategic Recommendation

### Decision: {decision_emoji} {strategy.decision.upper()}

**{strategy.headline}**

**Confidence:** {strategy.confidence:.0%}

---

### Recommended Approach: {strategy.recommended_approach.upper()}

{strategy.approach_rationale}

### Alternatives Considered
{chr(10).join(f'- {alt}' for alt in strategy.alternatives[:3])}

---

### Implementation Roadmap

{chr(10).join(roadmap_summary)}

---

### Team Requirements
{chr(10).join(f'- {t}' for t in strategy.team_composition[:4])}

**Estimated Budget:** {strategy.estimated_budget}

---

### Risk Management

**Key Risks:**
{chr(10).join(f'- {r}' for r in strategy.key_risks[:4])}

**Mitigation Strategies:**
{chr(10).join(f'- {m}' for m in strategy.mitigation_strategies[:4])}

---

### Success Factors

**Critical for Success:**
{chr(10).join(f'- {s}' for s in strategy.critical_success_factors[:4])}

**Watch for These Warning Signs:**
{chr(10).join(f'- {w}' for w in strategy.early_warning_signs[:4])}

---
*Generating executive report...*"""

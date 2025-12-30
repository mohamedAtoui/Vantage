"""
Report Generator Node

Synthesizes all analysis into a polished executive-ready assessment report.
"""

import logging

from anthropic import Anthropic
from langchain_core.messages import AIMessage

from backend.agents.state import VantageState
from backend.config import get_settings
from backend.prompts.templates import REPORT_GENERATOR_SYSTEM

logger = logging.getLogger(__name__)
settings = get_settings()


def report_generator(state: VantageState) -> dict:
    """
    Generate the final executive report synthesizing all analysis.

    This node:
    1. Gathers all agent outputs
    2. Synthesizes into a comprehensive report
    3. Formats for executive consumption

    Args:
        state: Current workflow state with all analysis results

    Returns:
        Dict with executive_report and state updates
    """
    client = Anthropic(api_key=settings.anthropic_api_key)

    # Gather all analysis components
    assessment = state.get("assessment_request")
    feasibility = state.get("feasibility_score")
    roi = state.get("roi_projection")
    benchmarks = state.get("benchmark_results")
    strategy = state.get("strategic_recommendation")

    # Build comprehensive context for report generation
    context_parts = []

    if assessment:
        context_parts.append(f"""## Assessment Request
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
        context_parts.append(f"""## Feasibility Analysis
- Technical Complexity: {feasibility.technical_complexity}/10
- Data Readiness: {feasibility.data_readiness}/10
- Organizational Capacity: {feasibility.organizational_capacity}/10
- Implementation Risk: {feasibility.implementation_risk}/10
- Overall Score: {feasibility.overall_score:.1f}/10
- Recommendation: {feasibility.go_no_go.upper()}
- Confidence: {feasibility.confidence:.0%}
- Rationale: {feasibility.rationale}
- Bottlenecks: {', '.join(feasibility.bottlenecks)}
- Recommendations: {', '.join(feasibility.recommendations)}""")

    if roi:
        context_parts.append(f"""## Financial Analysis
### Costs
- Year 1: ${roi.total_cost_year_1:,.0f}
- Year 2: ${roi.total_cost_year_2:,.0f}
- Year 3: ${roi.total_cost_year_3:,.0f}

### Benefits
- Year 1: ${roi.total_benefit_year_1:,.0f}
- Year 2: ${roi.total_benefit_year_2:,.0f}
- Year 3: ${roi.total_benefit_year_3:,.0f}

### Key Metrics
- NPV: ${roi.net_present_value:,.0f}
- ROI: {roi.roi_percentage:.0f}%
- Payback: {roi.payback_period}
- Break-even: {roi.break_even_months} months

### Scenarios
- Best Case ROI: {roi.best_case_roi:.0f}%
- Worst Case ROI: {roi.worst_case_roi:.0f}%

### Assumptions
{chr(10).join(f'- {a}' for a in roi.assumptions)}

### Risks
{chr(10).join(f'- {r}' for r in roi.risk_factors)}""")

    if benchmarks:
        cases_summary = []
        for case in benchmarks.similar_cases[:3]:
            cases_summary.append(f"- {case.title} ({case.industry}, {case.company_size}): {case.roi_achieved:.0f}% ROI, {case.success_level} success")

        context_parts.append(f"""## Benchmark Analysis
### Similar Cases
{chr(10).join(cases_summary)}

### Success Patterns
{chr(10).join(f'- {p}' for p in benchmarks.success_patterns)}

### Failure Modes
{chr(10).join(f'- {f}' for f in benchmarks.failure_modes)}

### Industry Insights
{chr(10).join(f'- {i}' for i in benchmarks.industry_insights)}

### Benchmarks
- Average ROI: {benchmarks.average_roi:.0f}%
- Success Rate: {benchmarks.success_rate:.0%}
- Typical Timeline: {benchmarks.typical_timeline}""")

    if strategy:
        roadmap_summary = []
        for phase in strategy.roadmap:
            roadmap_summary.append(f"- Phase {phase.phase_number} ({phase.name}): {', '.join(phase.objectives[:2])}")

        context_parts.append(f"""## Strategic Recommendation
- Decision: {strategy.decision.upper()}
- Confidence: {strategy.confidence:.0%}
- Headline: {strategy.headline}
- Recommended Approach: {strategy.recommended_approach.upper()}
- Rationale: {strategy.approach_rationale}

### Alternatives Considered
{chr(10).join(f'- {a}' for a in strategy.alternatives)}

### Implementation Roadmap
{chr(10).join(roadmap_summary)}

### Key Risks
{chr(10).join(f'- {r}' for r in strategy.key_risks)}

### Mitigation Strategies
{chr(10).join(f'- {m}' for m in strategy.mitigation_strategies)}

### Team Composition
{chr(10).join(f'- {t}' for t in strategy.team_composition)}

### Budget: {strategy.estimated_budget}

### Critical Success Factors
{chr(10).join(f'- {c}' for c in strategy.critical_success_factors)}""")

    context = "\n\n".join(context_parts)

    # Generate report
    report_prompt = f"""Based on the following comprehensive analysis, generate an executive-ready assessment report.

{context}

---

Generate a polished report following the structure in your system prompt.
The report should be 1500-2500 words, formatted with clear sections, and ready for executive presentation.

Focus on:
1. Clear recommendation with supporting rationale
2. Quantified impacts and metrics
3. Actionable next steps
4. Risk-aware but decisive tone"""

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=4000,
            system=REPORT_GENERATOR_SYSTEM,
            messages=[{"role": "user", "content": report_prompt}],
            temperature=0.7,
        )

        report = response.content[0].text

        # Determine overall recommendation for the header
        if strategy:
            recommendation = strategy.decision.upper()
        elif feasibility:
            recommendation = feasibility.go_no_go.upper()
        else:
            recommendation = "ASSESSMENT COMPLETE"

        final_report = f"""# Vantage AI Investment Assessment Report

**Assessment ID:** {state.get('session_id', 'N/A')}
**Recommendation:** {recommendation}

---

{report}

---

*Report generated by Vantage AI Assessment Platform*
*Powered by Claude Sonnet 4*"""

        return {
            "executive_report": final_report,
            "current_phase": "complete",
            "messages": [AIMessage(content="## Report Generated\n\nYour executive assessment report is ready. See the full report in the output.")],
        }

    except Exception as e:
        logger.error(f"Report generator error: {e}")

        # Generate a fallback report with available data
        fallback_report = _generate_fallback_report(state)

        return {
            "executive_report": fallback_report,
            "current_phase": "complete",
            "errors": state.get("errors", []) + [f"Report generation error (fallback used): {str(e)}"],
        }


def _generate_fallback_report(state: VantageState) -> str:
    """Generate a basic report if AI generation fails."""
    assessment = state.get("assessment_request")
    feasibility = state.get("feasibility_score")

    report = f"""# Vantage AI Investment Assessment Report

**Assessment ID:** {state.get('session_id', 'N/A')}

## Executive Summary

This report provides an analysis of the proposed AI implementation opportunity.

"""

    if assessment:
        report += f"""## Business Context

**Industry:** {assessment.industry}
**Organization Size:** {assessment.organization_size}
**Use Case:** {assessment.use_case_description}

"""

    if feasibility:
        report += f"""## Feasibility Assessment

**Overall Score:** {feasibility.overall_score:.1f}/10
**Recommendation:** {feasibility.go_no_go.upper()}

**Key Findings:**
- Technical Complexity: {feasibility.technical_complexity}/10
- Data Readiness: {feasibility.data_readiness}/10
- Organizational Capacity: {feasibility.organizational_capacity}/10
- Implementation Risk: {feasibility.implementation_risk}/10

**Rationale:** {feasibility.rationale}

"""

    report += """---

*Report generated by Vantage AI Assessment Platform*"""

    return report

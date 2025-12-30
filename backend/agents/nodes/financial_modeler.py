"""
Financial Modeler Node

Builds comprehensive 3-year ROI projections for AI implementations,
including cost breakdowns, benefit estimates, and sensitivity analysis.
"""

import json
import logging

from anthropic import Anthropic
from langchain_core.messages import AIMessage

from backend.agents.state import (
    BenefitItem,
    CostItem,
    ROIProjection,
    VantageState,
)
from backend.config import get_settings
from backend.prompts.templates import FINANCIAL_MODELER_SYSTEM

logger = logging.getLogger(__name__)
settings = get_settings()


def financial_modeler(state: VantageState) -> dict:
    """
    Build a 3-year ROI projection for the AI implementation.

    This node:
    1. Analyzes feasibility and benchmark data
    2. Models implementation costs and benefits
    3. Calculates NPV, ROI, and break-even
    4. Provides sensitivity analysis

    Args:
        state: Current workflow state

    Returns:
        Dict with roi_projection and state updates
    """
    client = Anthropic(api_key=settings.anthropic_api_key)

    assessment = state.get("assessment_request")
    feasibility = state.get("feasibility_score")
    benchmarks = state.get("benchmark_results")

    if not assessment:
        return {
            "errors": state.get("errors", []) + ["No assessment request for financial modeling"],
        }

    # Build context from available data
    context_parts = []

    context_parts.append(f"""## Business Context
- Industry: {assessment.industry}
- Organization Size: {assessment.organization_size}
- Technical Maturity: {assessment.technical_maturity}
- Use Case: {assessment.use_case_description}
- Pain Points: {', '.join(assessment.pain_points)}
- Budget Range: {assessment.budget_range or 'Not specified'}
- Timeline: {assessment.timeline_preference or 'Not specified'}""")

    if feasibility:
        context_parts.append(f"""## Feasibility Analysis
- Technical Complexity: {feasibility.technical_complexity}/10
- Data Readiness: {feasibility.data_readiness}/10
- Organizational Capacity: {feasibility.organizational_capacity}/10
- Implementation Risk: {feasibility.implementation_risk}/10
- Overall Score: {feasibility.overall_score:.1f}/10
- Key Bottlenecks: {', '.join(feasibility.bottlenecks)}""")

    if benchmarks and benchmarks.similar_cases:
        benchmark_data = []
        for case in benchmarks.similar_cases[:3]:
            benchmark_data.append(
                f"- {case.title}: ${case.total_investment:,.0f} investment, "
                f"{case.roi_achieved:.0f}% ROI, {case.timeline_months} months, "
                f"team of {case.team_size}"
            )
        context_parts.append(f"""## Benchmark Data
Average ROI from similar cases: {benchmarks.average_roi:.0f}%
Typical Timeline: {benchmarks.typical_timeline}
Comparable Implementations:
{chr(10).join(benchmark_data)}""")

    context = "\n\n".join(context_parts)

    # Request financial model
    modeling_prompt = f"""{context}

---

Build a comprehensive 3-year financial projection for this AI implementation.
Consider the organization size, industry norms, and benchmark data when estimating costs and benefits.

Return your analysis as JSON:
```json
{{
    "implementation_costs": [
        {{
            "category": "Infrastructure",
            "description": "Cloud compute, storage, ML platform",
            "year_1": 100000,
            "year_2": 50000,
            "year_3": 50000,
            "is_recurring": true
        }}
    ],
    "total_cost_year_1": 500000,
    "total_cost_year_2": 200000,
    "total_cost_year_3": 200000,
    "projected_benefits": [
        {{
            "category": "Labor Savings",
            "description": "Reduced manual processing time",
            "year_1": 100000,
            "year_2": 300000,
            "year_3": 400000,
            "confidence": 0.8
        }}
    ],
    "total_benefit_year_1": 150000,
    "total_benefit_year_2": 450000,
    "total_benefit_year_3": 600000,
    "net_present_value": 350000,
    "roi_percentage": 120,
    "break_even_months": 18,
    "payback_period": "18 months",
    "confidence_level": 0.75,
    "risk_factors": ["Model accuracy dependency", "User adoption rate"],
    "best_case_roi": 180,
    "worst_case_roi": 60,
    "assumptions": ["80% user adoption by month 6", "15% efficiency gain"]
}}
```

Guidelines:
- Be conservative with benefit estimates (executives prefer under-promise)
- Year 1 costs are typically higher (implementation), Years 2-3 are maintenance
- Year 1 benefits are typically lower (ramp-up), increasing in Years 2-3
- Use a 10% discount rate for NPV calculation
- Round costs UP and benefits DOWN for conservatism"""

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=3000,
            system=FINANCIAL_MODELER_SYSTEM,
            messages=[{"role": "user", "content": modeling_prompt}],
            temperature=settings.agent_temperature,
        )

        response_text = response.content[0].text

        # Parse JSON
        json_match = response_text.split("```json")[-1].split("```")[0] if "```json" in response_text else response_text
        data = json.loads(json_match.strip())

        # Convert to Pydantic models
        implementation_costs = [CostItem(**c) for c in data.get("implementation_costs", [])]
        projected_benefits = [BenefitItem(**b) for b in data.get("projected_benefits", [])]

        roi_projection = ROIProjection(
            implementation_costs=implementation_costs,
            total_cost_year_1=data.get("total_cost_year_1", 0),
            total_cost_year_2=data.get("total_cost_year_2", 0),
            total_cost_year_3=data.get("total_cost_year_3", 0),
            projected_benefits=projected_benefits,
            total_benefit_year_1=data.get("total_benefit_year_1", 0),
            total_benefit_year_2=data.get("total_benefit_year_2", 0),
            total_benefit_year_3=data.get("total_benefit_year_3", 0),
            net_present_value=data.get("net_present_value", 0),
            roi_percentage=data.get("roi_percentage", 0),
            break_even_months=data.get("break_even_months", 0),
            payback_period=data.get("payback_period", "Unknown"),
            confidence_level=data.get("confidence_level", 0.7),
            risk_factors=data.get("risk_factors", []),
            best_case_roi=data.get("best_case_roi", 0),
            worst_case_roi=data.get("worst_case_roi", 0),
            assumptions=data.get("assumptions", []),
        )

        # Create summary message
        summary = format_financial_summary(roi_projection)

        return {
            "roi_projection": roi_projection,
            "current_phase": "strategy",
            "messages": [AIMessage(content=summary)],
        }

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse financial model: {e}")
        return {
            "errors": state.get("errors", []) + [f"Financial modeling parsing error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }
    except Exception as e:
        logger.error(f"Financial modeler error: {e}")
        return {
            "errors": state.get("errors", []) + [f"Financial modeling error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }


def format_financial_summary(roi: ROIProjection) -> str:
    """Format ROI projection as a summary message."""

    # Cost breakdown
    cost_rows = []
    for cost in roi.implementation_costs[:5]:
        cost_rows.append(
            f"| {cost.category} | ${cost.year_1:,.0f} | ${cost.year_2:,.0f} | ${cost.year_3:,.0f} |"
        )

    # Benefit breakdown
    benefit_rows = []
    for benefit in roi.projected_benefits[:5]:
        benefit_rows.append(
            f"| {benefit.category} | ${benefit.year_1:,.0f} | ${benefit.year_2:,.0f} | ${benefit.year_3:,.0f} |"
        )

    total_costs = roi.total_cost_year_1 + roi.total_cost_year_2 + roi.total_cost_year_3
    total_benefits = roi.total_benefit_year_1 + roi.total_benefit_year_2 + roi.total_benefit_year_3

    return f"""## Financial Analysis

### 3-Year Cost Projection
| Category | Year 1 | Year 2 | Year 3 |
|----------|--------|--------|--------|
{chr(10).join(cost_rows)}
| **TOTAL** | **${roi.total_cost_year_1:,.0f}** | **${roi.total_cost_year_2:,.0f}** | **${roi.total_cost_year_3:,.0f}** |

### 3-Year Benefit Projection
| Category | Year 1 | Year 2 | Year 3 |
|----------|--------|--------|--------|
{chr(10).join(benefit_rows)}
| **TOTAL** | **${roi.total_benefit_year_1:,.0f}** | **${roi.total_benefit_year_2:,.0f}** | **${roi.total_benefit_year_3:,.0f}** |

### Key Financial Metrics
| Metric | Value |
|--------|-------|
| 3-Year Total Investment | ${total_costs:,.0f} |
| 3-Year Total Benefits | ${total_benefits:,.0f} |
| Net Present Value (10% discount) | ${roi.net_present_value:,.0f} |
| ROI | {roi.roi_percentage:.0f}% |
| Break-Even | {roi.payback_period} |
| Confidence | {roi.confidence_level:.0%} |

### Scenario Analysis
- **Best Case ROI:** {roi.best_case_roi:.0f}%
- **Base Case ROI:** {roi.roi_percentage:.0f}%
- **Worst Case ROI:** {roi.worst_case_roi:.0f}%

### Key Assumptions
{chr(10).join(f'- {a}' for a in roi.assumptions[:4])}

### Risk Factors
{chr(10).join(f'- {r}' for r in roi.risk_factors[:4])}

---
*Proceeding to strategic recommendations...*"""

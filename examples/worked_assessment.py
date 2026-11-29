"""Reproduce a hypothetical assessment without keys, embeddings or network access."""

import argparse
from pathlib import Path

from backend.agents.nodes.benchmark_researcher import build_benchmark_result
from backend.agents.nodes.report_generator import render_report
from backend.agents.state import (
    AssessmentRequest,
    BenefitItem,
    CostItem,
    FeasibilityScore,
    RoadmapPhase,
    StrategicRecommendation,
    create_initial_state,
)
from backend.services.finance import calculate_projection

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "worked-assessment.md"


def example_state():
    state = create_initial_state("hypothetical-support-pilot", "Authored offline example")
    state["assessment_request"] = AssessmentRequest(
        industry="Hypothetical support service",
        organization_size="mid_market",
        technical_maturity="medium",
        use_case_description=(
            "Pilot retrieval-assisted support drafting with staff approval before sending. "
            "This is an authored hypothetical assessment, not a real company's result."
        ),
        current_state="Staff search approved internal documents and write each reply manually.",
        pain_points=["Time spent finding approved answers"],
        constraints=[
            "Staff approve every response",
            "Use approved documents only",
            "Savings mean redeployed capacity, not guaranteed cash reductions",
        ],
        budget_range="$120,000 assumed Year 1 cost",
        timeline_preference="Twelve-week pilot",
    )
    state["feasibility_score"] = FeasibilityScore(
        technical_complexity=4,
        data_readiness=6,
        organizational_capacity=5,
        implementation_risk=6,
        overall_score=5.8,
        confidence=0.5,
        bottlenecks=["Document access controls and answer quality have not been tested"],
        recommendations=[
            "Measure assisted and unassisted handling time on the same held-out cases"
        ],
        go_no_go="conditional",
        rationale="Test quality and time savings before buying annual capacity.",
    )
    state["roi_projection"] = calculate_projection(
        [
            CostItem(
                category="Implementation",
                description="800 engineering hours × $100 in Year 1",
                year_1=80000,
                year_2=0,
                year_3=0,
                is_recurring=False,
            ),
            CostItem(
                category="Operations",
                description="$20,000 hosting + $20,000 review/maintenance per year",
                year_1=40000,
                year_2=40000,
                year_3=40000,
            ),
        ],
        [
            BenefitItem(
                category="Redeployed capacity",
                description=(
                    "2,000 / 4,000 / 5,000 net hours saved × $30 per hour; after review effort"
                ),
                year_1=60000,
                year_2=120000,
                year_3=150000,
                confidence=0.5,
            )
        ],
        assumptions=[
            "All values are illustrative USD assumptions; no observed deployment results.",
            "No revenue uplift, headcount reduction, taxes, inflation or terminal value modeled.",
            "Only net time saved counts; avoid double-counting faster work as extra revenue.",
            "Year-end timing simplifies implementation spend; actual upfront spend reduces NPV.",
        ],
        risk_factors=[
            "Adoption or realized time savings may be lower",
            "Access-control failures",
            "Redeployed hours may not translate into cash savings",
        ],
        confidence_level=0.5,
    )
    state["benchmark_results"] = build_benchmark_result([])
    state["strategic_recommendation"] = StrategicRecommendation(
        decision="conditional",
        confidence=0.5,
        headline="Approve a capped pilot, then re-estimate",
        recommended_approach="hybrid",
        approach_rationale=(
            "Compare a managed retrieval tool with a small internal prototype. "
            "No verified case-study evidence supports either option in this example."
        ),
        alternatives=[
            "Defer: retain manual work if quality or access checks fail",
            "Full custom build: defer until measured needs justify maintenance costs",
        ],
        roadmap=[
            RoadmapPhase(
                phase_number=1,
                name="Twelve-week pilot",
                objectives=["Validate net time savings and answer quality"],
                deliverables=["Paired handling-time measurements and access-control audit"],
                resources_needed=["Support lead", "Engineer", "Independent quality reviewer"],
                success_criteria=[
                    "At least 2,000 annualized net hours saved on held-out cases",
                    "No unauthorized document exposure in the pilot test set",
                    "Answer quality meets an agreed rubric without worse escalations",
                ],
                risks=["Pilot cases may not represent future traffic"],
            )
        ],
        key_risks=["Assumed savings and cost rates are unvalidated"],
        mitigation_strategies=[
            "Freeze the evaluation set and acceptance criteria before the pilot"
        ],
        team_composition=["Support lead and engineer with security review"],
        estimated_budget="$120,000 Year 1 assumption; obtain quotes before approval",
        critical_success_factors=["Representative held-out cases", "Staff adoption"],
        early_warning_signs=["Quality deterioration", "Net time savings below the assumed ramp"],
    )
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Check the committed report is current"
    )
    args = parser.parse_args()
    report = render_report(example_state())
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != report:
            raise SystemExit("Worked assessment differs; rerun without --check")
        print("Worked assessment matches")
    else:
        OUTPUT.write_text(report)
        print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()

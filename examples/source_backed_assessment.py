"""Render an authored source-linked proposal without providers or embeddings."""

import argparse
from pathlib import Path

from backend.agents.nodes.benchmark_researcher import build_benchmark_result
from backend.agents.nodes.report_generator import render_report
from backend.agents.nodes.strategist import grounded_recommendation
from backend.agents.state import AssessmentRequest, create_initial_state
from backend.services.chroma_client import load_bundled_case_studies

OUTPUT = Path(__file__).resolve().parents[1] / "docs/source-backed-assessment.md"


def example_state():
    state = create_initial_state("source-linked-proposal", "Authored offline example")
    state["assessment_request"] = AssessmentRequest(
        industry="Finance",
        organization_size="enterprise",
        use_case_description="Evaluate an internal knowledge assistant; an illustrative proposal.",
        current_state="Staff manually search approved internal documents.",
        pain_points=["Document search time"],
        constraints=["Human review of answers", "Approved data access only", "No assumed ROI"],
    )
    # Explicit authored selection, not a semantic ranking or a live assessment.
    rows = [
        {**document.model_dump(mode="json"), "relevance_score": 0}
        for document in load_bundled_case_studies()
        if document.evidence_status == "verified_source"
    ]
    state["benchmark_results"] = build_benchmark_result(rows)
    state["strategic_recommendation"] = grounded_recommendation(
        {
            "decision": "conditional",
            "confidence": 0.4,
            "headline": "Design a measured pilot before making an investment decision",
            "recommended_approach": "defer",
            "approach_rationale": (
                "The linked stories motivate evaluating governance and expert review. "
                "Their reported outcomes do not establish our savings, costs, or ROI."
            ),
            "alternatives": ["Continue manual search until access and quality checks are ready"],
            "roadmap": [],
            "key_risks": ["Vendor-reported outcomes may not transfer to this organization"],
            "mitigation_strategies": [
                "Measure our own answer quality and net task time on frozen representative cases"
            ],
            "team_composition": [],
            "estimated_budget": "Unknown; obtain scoped costs before approval",
            "critical_success_factors": [
                "Representative evaluation and authorized document access"
            ],
            "early_warning_signs": ["Poor answer quality or no measured net time saving"],
            "evidence_ids": [row["id"] for row in rows],
        },
        state,
    )
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = render_report(example_state())
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != report:
            raise SystemExit("Source-backed example differs; rerun without --check")
        print("Source-backed example matches")
    else:
        OUTPUT.write_text(report)
        print(f"Wrote {OUTPUT}")


if __name__ == "__main__":
    main()

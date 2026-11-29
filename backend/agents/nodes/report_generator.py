"""Render the structured assessment without asking a model to rewrite its numbers."""

from langchain_core.messages import AIMessage

from backend.agents.nodes.financial_modeler import format_financial_summary
from backend.agents.state import VantageState

SEED_RECORD = "data/case_studies/processed/case_studies.json"


def render_report(state: VantageState) -> str:
    assessment = state.get("assessment_request")
    feasibility = state.get("feasibility_score")
    roi = state.get("roi_projection")
    benchmarks = state.get("benchmark_results")
    strategy = state.get("strategic_recommendation")
    lines = [
        "# Vantage assessment",
        "",
        f"Assessment: `{state.get('session_id', 'unknown')}`",
        "",
        "Estimates and recommendations require review. Generated confidence scores are subjective.",
    ]
    if assessment:
        lines += [
            "",
            "## Proposal",
            "",
            assessment.use_case_description,
            f"Industry: {assessment.industry}. Organization: {assessment.organization_size}.",
            f"Current process: {assessment.current_state}",
            "",
            "Constraints:",
            "",
            *[f"- {value}" for value in assessment.constraints],
        ]
    if feasibility:
        lines += [
            "",
            "## Feasibility judgment",
            "",
            f"{feasibility.go_no_go.upper()}: {feasibility.rationale}",
            f"Subjective score: {feasibility.overall_score:.1f}/10; not an observed success rate.",
            *[f"- {value}" for value in feasibility.bottlenecks],
        ]
    if roi:
        lines += ["", format_financial_summary(roi), "", "Line items (USD):", ""]
        for kind, items in [
            ("Cost", roi.implementation_costs),
            ("Benefit", roi.projected_benefits),
        ]:
            for item in items:
                lines.append(
                    f"- {kind} — {item.description}: {item.year_1:,.2f} / "
                    f"{item.year_2:,.2f} / {item.year_3:,.2f} (Years 1/2/3)."
                )
    if strategy:
        lines += [
            "",
            "## Recommendation",
            "",
            f"**{strategy.decision.upper()}: {strategy.headline}**",
            f"Approach: {strategy.recommended_approach}. {strategy.approach_rationale}",
            "",
            "Alternatives:",
            "",
            *[f"- {value}" for value in strategy.alternatives],
        ]
        if strategy.roadmap:
            lines += ["", "Plan:", ""]
        for phase in strategy.roadmap:
            lines += [
                f"- {phase.name}: {'; '.join(phase.objectives)}",
                f"  Acceptance: {'; '.join(phase.success_criteria)}",
            ]
        lines += [
            "",
            "Risks and mitigations:",
            "",
            *[f"- {value}" for value in strategy.key_risks],
            *[f"- {value}" for value in strategy.mitigation_strategies],
        ]
    lines += [
        "",
        "## Source records",
        "",
        "Seed records are unverified and excluded from empirical benchmark claims.",
    ]
    verified = (
        {
            case.id: case
            for case in benchmarks.similar_cases
            if case.evidence_status == "verified_source"
        }
        if benchmarks
        else {}
    )
    supported = [key for key in strategy.evidence_ids if key in verified] if strategy else []
    if supported:
        lines += ["", "The recommendation cites the source records marked below."]
    else:
        lines += [
            "",
            "No verified case source supports this recommendation; treat it as a proposal.",
        ]
    if benchmarks:
        for case in benchmarks.similar_cases:
            if case.id in verified:
                usage = "cited by recommendation" if case.id in supported else "background record"
                lines += [
                    "",
                    f"- [{case.id}: {case.title}]({case.source_url}) — source-backed; {usage}.",
                    f"  Attribution: {case.source_attribution or 'not recorded'}.",
                    f"  Published: {case.source_published_on or 'not stated'}; "
                    f"accessed: {case.source_accessed_on or 'not recorded'}.",
                    *[f"  - {value}" for value in case.reported_outcomes],
                ]
                if case.source_date_note:
                    lines.append(f"  Date note: {case.source_date_note}")
            else:
                # Link only the checked-in fixture, never a generated path.
                link = (
                    f"[local seed record](https://github.com/mohamedAtoui/Vantage/blob/main/{SEED_RECORD})"
                    if case.source_record == SEED_RECORD
                    else "source unavailable"
                )
                lines.append(f"- `{case.id}` — unverified seed; {link}. Numerical claims excluded.")
    if state.get("errors"):
        lines += ["", "## Incomplete steps", "", *[f"- {value}" for value in state["errors"]]]
    return "\n".join(lines) + "\n"


def report_generator(state: VantageState) -> dict:
    return {
        "executive_report": render_report(state),
        "current_phase": "complete",
        "messages": [AIMessage(content="Assessment report assembled from structured outputs.")],
    }

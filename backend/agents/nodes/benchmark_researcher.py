"""Retrieve original records; never let generated text rewrite source evidence."""

from langchain_core.messages import AIMessage

from backend.agents.state import BenchmarkResult, CaseStudy, VantageState
from backend.services.chroma_client import get_chroma_service


def build_benchmark_result(retrieved: list[dict], selected_ids: list[str] | None = None):
    by_id = {}
    for row in retrieved:
        by_id.setdefault(row["id"], row)
    ids = selected_ids if selected_ids is not None else list(by_id)[:5]
    cases = []
    for case_id in dict.fromkeys(ids):
        if case_id not in by_id:
            continue
        original = by_id[case_id]
        values = {key: value for key, value in original.items() if key in CaseStudy.model_fields}
        for key in ("key_challenges", "success_factors", "lessons_learned"):
            values.setdefault(key, [])
        cases.append(CaseStudy(**values))
    verified = [case for case in cases if case.evidence_status == "verified_source"]

    def sourced(field):
        return [f"[{case.id}] {value}" for case in verified for value in getattr(case, field)]

    return BenchmarkResult(
        similar_cases=cases,
        success_patterns=sourced("success_factors"),
        failure_modes=sourced("key_challenges"),
        industry_insights=sourced("lessons_learned"),
        average_roi=sum(case.roi_achieved for case in verified) / len(verified)
        if verified
        else None,
        success_rate=sum(case.success_level in ("high", "medium") for case in verified)
        / len(verified)
        if verified
        else None,
        typical_timeline=(
            f"{min(case.timeline_months for case in verified)}–"
            f"{max(case.timeline_months for case in verified)} months"
        )
        if verified
        else "No verified cases",
        confidence=0,  # Similarity does not establish evidence quality.
    )


def benchmark_researcher(state: VantageState) -> dict:
    assessment = state.get("assessment_request")
    if assessment is None:
        return {"errors": state.get("errors", []) + ["Benchmarking needs an assessment"]}
    try:
        service = get_chroma_service()
        query = f"{assessment.use_case_description}\nIndustry: {assessment.industry}"
        rows = service.search(
            query=query,
            n_results=5,
            industry=assessment.industry,
            company_size=assessment.organization_size,
        )
        rows += service.search(query=query, n_results=5, company_size=assessment.organization_size)
        rows.sort(key=lambda row: row.get("relevance_score", 0), reverse=True)
        result = build_benchmark_result(rows)
        return {
            "benchmark_results": result,
            "messages": [AIMessage(content=format_benchmark_summary(result))],
        }
    except Exception as exc:
        return {
            "errors": state.get("errors", [])
            + [f"Benchmark retrieval failed: {type(exc).__name__}"]
        }


def format_benchmark_summary(result: BenchmarkResult) -> str:
    verified = sum(case.evidence_status == "verified_source" for case in result.similar_cases)
    return "\n".join(
        [
            "## Source records",
            "",
            f"{len(result.similar_cases)} records; {verified} curator-verified sources.",
            "Unverified seed values are excluded from aggregate benchmark metrics.",
            "",
            *[
                f"- [{case.id}] {case.title} — {case.evidence_status}"
                for case in result.similar_cases
            ],
        ]
    )

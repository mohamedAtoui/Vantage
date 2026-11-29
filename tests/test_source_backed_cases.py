import json
from datetime import date
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from backend.agents.nodes.benchmark_researcher import build_benchmark_result
from backend.agents.state import CaseStudy
from backend.services.chroma_client import ChromaService, load_bundled_case_studies


def sourced_rows():
    return [
        {**document.model_dump(mode="json"), "relevance_score": 0}
        for document in load_bundled_case_studies()
        if document.evidence_status == "verified_source"
    ]


def test_real_records_preserve_missing_finances_and_explicit_provenance():
    documents = load_bundled_case_studies()
    assert len(documents) == 52
    assert sum(doc.evidence_status == "unverified_seed" for doc in documents) == 50
    sourced = sourced_rows()
    assert {row["id"] for row in sourced} == {"openai-bbva-2025", "openai-morgan-stanley-assistant"}
    for row in sourced:
        case = CaseStudy(**row)
        assert str(case.source_url).startswith("https://openai.com/index/")
        assert case.source_accessed_on == date(2026, 11, 29)
        assert "not independently audited" in case.source_attribution
        assert case.reported_outcomes
        for field in (
            "roi_achieved",
            "total_investment",
            "team_size",
            "timeline_months",
            "payback_months",
            "success_level",
        ):
            assert getattr(case, field) is None
    assert sourced[0]["source_published_on"] == "2025-11-06"
    assert sourced[1]["source_published_on"] is None and sourced[1]["source_date_note"]


def test_source_dates_cannot_claim_access_before_publication():
    row = sourced_rows()[0]
    row["source_accessed_on"] = "2020-01-01"
    with pytest.raises(ValidationError, match="Publication cannot follow"):
        CaseStudy(**row)


def test_null_metrics_are_not_zero_or_missing_metric_denominators():
    result = build_benchmark_result(sourced_rows())
    assert result.average_roi is None and result.success_rate is None
    assert result.typical_timeline == "No reported timeline"
    assert result.metric_counts == {"roi": 0, "success_rating": 0, "timeline": 0}
    # An explicit zero is a reported value, unlike missing financial data.
    measured = {
        **sourced_rows()[0],
        "id": "test-only-reported-metric",
        "roi_achieved": 0,
        "timeline_months": 0,
        "success_level": "failed",
    }
    mixed = build_benchmark_result([*sourced_rows(), measured])
    assert mixed.average_roi == 0 and mixed.success_rate == 0
    assert mixed.typical_timeline == "0–0 months"
    assert mixed.metric_counts == {"roi": 1, "success_rating": 1, "timeline": 1}


def test_chroma_metadata_omits_null_filters_and_preserves_original_record():
    document = next(doc for doc in load_bundled_case_studies() if doc.id == "openai-bbva-2025")
    metadata = document.to_metadata()
    assert all(value is not None for value in metadata.values())
    assert "roi_achieved" not in metadata and "timeline_months" not in metadata
    assert json.loads(metadata["record_json"])["roi_achieved"] is None
    assert "not reported" in document.to_embedding_text()
    assert "None%" not in document.to_embedding_text()
    service = object.__new__(ChromaService)
    service.collection = SimpleNamespace(
        query=lambda **kwargs: {
            "ids": [[document.id]],
            "metadatas": [[metadata]],
            "distances": [[0.4]],
        }
    )
    case = build_benchmark_result(service.search("offline mock")).similar_cases[0]
    assert case.reported_outcomes == document.reported_outcomes
    assert case.source_accessed_on == document.source_accessed_on
    assert case.roi_achieved is None

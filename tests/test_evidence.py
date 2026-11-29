import copy
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from backend.agents.nodes.benchmark_researcher import build_benchmark_result
from backend.agents.nodes.report_generator import render_report
from backend.agents.nodes.strategist import grounded_recommendation
from backend.agents.state import CaseStudy
from backend.services.chroma_client import CaseStudyDocument, ChromaService

SEEDS = Path("data/case_studies/processed/case_studies.json")


def row():
    return {**json.loads(SEEDS.read_text())[0], "relevance_score": 0.8}


def recommendation():
    return dict(
        decision="conditional",
        confidence=0.5,
        headline="Pilot first",
        recommended_approach="hybrid",
        approach_rationale="Validate assumptions",
        alternatives=[],
        roadmap=[],
        key_risks=[],
        mitigation_strategies=[],
        team_composition=[],
        estimated_budget="Unconfirmed",
        critical_success_factors=[],
        early_warning_signs=[],
    )


def test_seed_data_cannot_become_empirical_benchmarks():
    result = build_benchmark_result([row()])
    assert result.average_roi is None and result.success_rate is None
    assert not result.success_patterns and not result.industry_insights
    report = render_report({"benchmark_results": result})
    assert "unverified seed" in report and "Numerical claims excluded" in report
    assert "340%" not in report and "JP Morgan" not in report
    assert "github.com/mohamedAtoui/Vantage/blob/main/data/" in report


def test_selects_only_retrieved_ids_preserving_metadata():
    original = row()
    snapshot = copy.deepcopy(original)
    result = build_benchmark_result([original], ["invented", original["id"], original["id"]])
    assert len(result.similar_cases) == 1
    assert result.similar_cases[0].source == original["source"]
    assert original == snapshot


def test_duplicate_records_keep_first_ranked_match():
    first = row()
    result = build_benchmark_result([first, {**first, "title": "Lower-ranked duplicate"}])
    assert result.similar_cases[0].title == first["title"]


def test_verified_requires_url_and_only_verified_enter_aggregates():
    verified = {**row(), "id": "verified", "evidence_status": "verified_source"}
    with pytest.raises(ValidationError):
        CaseStudy(**verified)
    verified["source_url"] = "https://example.org/source"
    verified["roi_achieved"] = 20
    result = build_benchmark_result([row(), verified])
    assert result.average_roi == 20
    assert result.success_patterns[0].startswith("[verified]")
    draft = {**recommendation(), "evidence_ids": ["verified", "cs-001", "fabricated"]}
    strategy = grounded_recommendation(draft, {"benchmark_results": result})
    assert strategy.evidence_ids == ["verified"]
    report = render_report({"benchmark_results": result, "strategic_recommendation": strategy})
    assert "https://example.org/source" in report
    assert "fabricated" not in report


def test_chroma_round_trip_preserves_original_lists_and_source_status():
    doc = CaseStudyDocument(**row())
    service = object.__new__(ChromaService)
    service.collection = SimpleNamespace(
        query=lambda **kwargs: {
            "ids": [[doc.id]],
            "metadatas": [[doc.to_metadata()]],
            "distances": [[0.4]],
        }
    )
    retrieved = service.search("irrelevant in mock")
    assert retrieved[0]["success_factors"] == doc.success_factors
    assert retrieved[0]["evidence_status"] == "unverified_seed"
    assert retrieved[0]["source_url"] is None


def test_all_bundled_records_explicitly_unverified():
    records = json.loads(SEEDS.read_text())
    assert records
    assert all(record["evidence_status"] == "unverified_seed" for record in records)
    assert all(record["source_url"] is None for record in records)

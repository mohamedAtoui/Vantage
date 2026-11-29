import backend.agents.graph as graph
from backend.agents.state import AssessmentRequest


def test_parallel_failures_reach_report_without_state_conflicts(monkeypatch):
    request = AssessmentRequest(
        industry="Hypothetical",
        use_case_description="Offline only",
        current_state="Manual",
        pain_points=["Delay"],
        organization_size="startup",
    )
    monkeypatch.setattr(graph, "intake_analyst", lambda state: {"assessment_request": request})
    monkeypatch.setattr(
        graph, "technical_analyst", lambda state: {"errors": ["Technical unavailable"]}
    )
    monkeypatch.setattr(
        graph, "benchmark_researcher", lambda state: {"errors": ["Sources unavailable"]}
    )
    app = graph.create_vantage_app()
    result = graph.run_assessment_sync("Offline test", "test-parallel-errors", app)
    assert set(result["errors"]) == {"Technical unavailable", "Sources unavailable"}
    assert "Incomplete steps" in result["executive_report"]
    assert result["current_phase"] == "complete"


def test_feasibility_heuristic_rewards_simplicity_and_low_risk():
    from backend.agents.nodes.technical_analyst import feasibility_from_model

    base = dict(
        technical_complexity=10,
        data_readiness=8,
        organizational_capacity=8,
        implementation_risk=10,
        overall_score=9,
        confidence=0.5,
        bottlenecks=[],
        recommendations=[],
        go_no_go="go",
        rationale="Subjective",
    )
    hard = feasibility_from_model(base)
    simple = feasibility_from_model({**base, "technical_complexity": 1, "implementation_risk": 1})
    assert hard.overall_score == 4.85
    assert hard.go_no_go == "conditional"
    assert simple.overall_score == 8.9
    assert simple.go_no_go == "go"

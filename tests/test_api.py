from types import SimpleNamespace

from fastapi.testclient import TestClient

from backend import main
from backend.services import readiness

INPUT = {
    "user_input": "Assess a document-search pilot using our existing internal support documents."
}


def test_api_starts_without_optional_retrieval(monkeypatch):
    monkeypatch.setattr(readiness, "find_spec", lambda name: None)
    monkeypatch.setattr(readiness, "get_settings", lambda: SimpleNamespace(anthropic_api_key=""))
    with TestClient(main.app) as client:
        health = client.get("/health").json()
        assert health["workflow_ready"] is True
        assert health["assessment_ready"] is False
        assert len(health["setup_issues"]) == 2
        assert client.get("/docs").status_code == 200
        response = client.post("/assess", json=INPUT)
        assert response.status_code == 503
        assert "ANTHROPIC_API_KEY" in str(response.json())
        assert client.get("/assess/missing-session").status_code == 404


def test_mock_assessment_serializes_calculated_numbers(monkeypatch):
    from backend.services.finance import calculate_projection
    from tests.test_finance import benefit, cost

    result = calculate_projection([cost([100, 0, 0])], [benefit([0, 0, 0])])

    async def fake_run(**kwargs):
        return {
            "current_phase": "complete",
            "executive_report": "Reviewed offline",
            "roi_projection": result,
        }

    monkeypatch.setattr(main, "readiness_issues", lambda: [])
    monkeypatch.setattr(main, "run_assessment", fake_run)
    with TestClient(main.app) as client:
        response = client.post("/assess", json=INPUT)
        assert response.status_code == 200
        assert response.json()["roi_projection"]["net_present_value"] == "-90.91"
        assert response.json()["roi_projection"]["break_even_months"] is None


def test_readiness_rejects_empty_store_before_paid_execution(monkeypatch):
    from backend.services import chroma_client

    monkeypatch.setattr(readiness, "find_spec", lambda name: object())
    monkeypatch.setattr(
        readiness, "get_settings", lambda: SimpleNamespace(anthropic_api_key="test")
    )
    monkeypatch.setattr(
        chroma_client,
        "get_chroma_service",
        lambda: SimpleNamespace(collection=SimpleNamespace(count=lambda: 0)),
    )
    assert "Seed the local" in readiness.readiness_issues()[0]

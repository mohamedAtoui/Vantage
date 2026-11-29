"""Configuration checks that do not initialize embeddings or contact a provider."""

from importlib.util import find_spec

from backend.config import get_settings


def readiness_issues() -> list[str]:
    issues = []
    if not get_settings().anthropic_api_key.strip():
        issues.append("Set ANTHROPIC_API_KEY before requesting a paid assessment")
    if find_spec("chromadb") is None:
        issues.append("Install retrieval dependencies: uv sync --extra rag --extra dev")
    else:
        from backend.services.chroma_client import get_chroma_service

        try:
            if not get_chroma_service().collection.count():
                issues.append(
                    "Seed the local case collection: uv run python data/scripts/seed_chromadb.py"
                )
        except Exception:
            issues.append("Local case collection unavailable; check Chroma setup")
    return issues

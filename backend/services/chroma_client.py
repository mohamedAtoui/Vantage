"""
ChromaDB Service

Provides vector database operations for case study retrieval.
Supports semantic search with metadata filtering for the Benchmark Researcher agent.
"""

import json
import logging
from pathlib import Path
from typing import Optional

from pydantic import Field

from backend.config import get_settings
from backend.models.evidence import SourceEvidence

logger = logging.getLogger(__name__)
settings = get_settings()


class CaseStudyDocument(SourceEvidence):
    """Case study document for embedding and retrieval."""

    id: str
    title: str
    company_size: str
    industry: str
    use_case_category: str
    use_case_description: str
    implementation_approach: str | None = None
    timeline_months: int | None = Field(default=None, ge=0)
    team_size: int | None = Field(default=None, ge=0)
    total_investment: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    roi_achieved: float | None = Field(default=None, allow_inf_nan=False)
    payback_months: int | None = Field(default=None, ge=0)
    success_level: str | None = None
    key_challenges: list[str]
    success_factors: list[str]
    lessons_learned: list[str]
    publication_year: int | None = None
    full_description: str

    def to_embedding_text(self) -> str:
        """Generate text for embedding that captures key aspects."""
        roi = f"{self.roi_achieved}%" if self.roi_achieved is not None else "not reported"
        timeline = (
            f"{self.timeline_months} months" if self.timeline_months is not None else "not reported"
        )
        return f"""
{self.title}
Industry: {self.industry}
Use Case: {self.use_case_category} - {self.use_case_description}
Company Size: {self.company_size}
Approach: {self.implementation_approach or "not reported"}
Evidence: {self.evidence_status}; {self.source_attribution or "attribution unspecified"}
Reported ROI: {roi}
Reported timeline: {timeline}
Reported outcomes: {"; ".join(self.reported_outcomes) or "not supplied"}

Key Challenges: {", ".join(self.key_challenges)}
Success Factors: {", ".join(self.success_factors)}

{self.full_description}
""".strip()

    def to_metadata(self) -> dict:
        """Extract metadata for filtering."""
        values = {
            "title": self.title,
            "company_size": self.company_size,
            "industry": self.industry,
            "use_case_category": self.use_case_category,
            "implementation_approach": self.implementation_approach,
            "timeline_months": self.timeline_months,
            "team_size": self.team_size,
            "total_investment": self.total_investment,
            "roi_achieved": self.roi_achieved,
            "payback_months": self.payback_months,
            "success_level": self.success_level,
            "source": self.source,
            "publication_year": self.publication_year,
            "record_json": self.model_dump_json(),
        }
        # Chroma metadata cannot contain null; record_json retains explicit nulls.
        return {key: value for key, value in values.items() if value is not None}


class ChromaService:
    """
    ChromaDB service for case study vector storage and retrieval.

    Supports:
    - Semantic search using embeddings
    - Metadata filtering (industry, company size, etc.)
    - Hybrid queries combining both
    """

    def __init__(
        self,
        persist_directory: Optional[str] = None,
        collection_name: Optional[str] = None,
    ):
        """
        Initialize ChromaDB client.

        Args:
            persist_directory: Directory for persistent storage
            collection_name: Name of the collection
        """
        try:
            import chromadb
            from chromadb.config import Settings as ChromaSettings
        except ImportError as exc:
            raise RuntimeError("Install retrieval dependencies with: uv sync --extra rag") from exc
        self.persist_directory = persist_directory or settings.chroma_persist_dir
        self.collection_name = collection_name or settings.chroma_collection_name

        # Ensure persist directory exists
        Path(self.persist_directory).mkdir(parents=True, exist_ok=True)

        # Initialize ChromaDB with persistence
        self.client = chromadb.PersistentClient(
            path=self.persist_directory,
            settings=ChromaSettings(anonymized_telemetry=False),
        )

        # Get or create collection with default embedding function
        # ChromaDB will use its default all-MiniLM-L6-v2 embeddings
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "AI implementation case studies for benchmarking"},
        )

        logger.info(
            f"ChromaDB initialized: {self.collection_name} ({self.collection.count()} documents)"
        )

    def add_case_study(self, case_study: CaseStudyDocument) -> None:
        """Add a single case study to the collection."""
        self.collection.upsert(
            ids=[case_study.id],
            documents=[case_study.to_embedding_text()],
            metadatas=[case_study.to_metadata()],
        )

    def add_case_studies(self, case_studies: list[CaseStudyDocument]) -> None:
        """Add multiple case studies to the collection."""
        if not case_studies:
            return

        self.collection.upsert(
            ids=[cs.id for cs in case_studies],
            documents=[cs.to_embedding_text() for cs in case_studies],
            metadatas=[cs.to_metadata() for cs in case_studies],
        )
        logger.info(f"Added {len(case_studies)} case studies to ChromaDB")

    def search(
        self,
        query: str,
        n_results: int = 10,
        industry: Optional[str] = None,
        company_size: Optional[str] = None,
        use_case_category: Optional[str] = None,
        success_level: Optional[str] = None,
        min_roi: Optional[float] = None,
    ) -> list[dict]:
        """
        Search for relevant case studies.

        Args:
            query: Semantic search query
            n_results: Number of results to return
            industry: Filter by industry
            company_size: Filter by company size (startup, mid_market, enterprise)
            use_case_category: Filter by use case type
            success_level: Filter by success level (high, medium, low, failed)
            min_roi: Minimum ROI percentage

        Returns:
            List of matching case studies with relevance scores
        """
        # Build where filter
        where_filter = None
        conditions = []

        if industry:
            conditions.append({"industry": {"$eq": industry}})
        if company_size:
            conditions.append({"company_size": {"$eq": company_size}})
        if use_case_category:
            conditions.append({"use_case_category": {"$eq": use_case_category}})
        if success_level:
            conditions.append({"success_level": {"$eq": success_level}})
        if min_roi is not None:
            conditions.append({"roi_achieved": {"$gte": min_roi}})

        if len(conditions) == 1:
            where_filter = conditions[0]
        elif len(conditions) > 1:
            where_filter = {"$and": conditions}

        # Execute query
        results = self.collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        # Format results
        case_studies = []
        if results["ids"] and results["ids"][0]:
            for i, doc_id in enumerate(results["ids"][0]):
                metadata = results["metadatas"][0][i] if results["metadatas"] else {}
                distance = results["distances"][0][i] if results["distances"] else 0

                # Convert distance to relevance score (0-1, higher is better)
                # ChromaDB returns L2 distance, so smaller is better
                relevance = max(0, 1 - (distance / 2))

                original = json.loads(metadata.get("record_json", "{}"))
                case_studies.append(
                    {**(original or metadata), "id": doc_id, "relevance_score": relevance}
                )

        return case_studies

    def get_by_id(self, case_study_id: str) -> Optional[dict]:
        """Get a specific case study by ID."""
        results = self.collection.get(
            ids=[case_study_id],
            include=["documents", "metadatas"],
        )

        if results["ids"]:
            return {
                "id": results["ids"][0],
                "document": results["documents"][0] if results["documents"] else None,
                "metadata": results["metadatas"][0] if results["metadatas"] else {},
            }
        return None

    def get_statistics(self) -> dict:
        """Get collection statistics."""
        return {
            "collection_name": self.collection_name,
            "document_count": self.collection.count(),
            "persist_directory": self.persist_directory,
        }

    def clear(self) -> None:
        """Clear all documents from the collection."""
        # Delete and recreate the collection
        self.client.delete_collection(self.collection_name)
        self.collection = self.client.get_or_create_collection(
            name=self.collection_name,
            metadata={"description": "AI implementation case studies for benchmarking"},
        )
        logger.info(f"Cleared collection: {self.collection_name}")


def load_case_studies_from_json(file_path: str) -> list[CaseStudyDocument]:
    """Load case studies from JSON file."""
    with open(file_path, "r") as f:
        data = json.load(f)

    return [CaseStudyDocument(**cs) for cs in data]


def load_bundled_case_studies() -> list[CaseStudyDocument]:
    """Keep inherited fixtures and attributed source records in separate files."""
    root = Path(__file__).resolve().parents[2] / "data/case_studies"
    documents = [
        *load_case_studies_from_json(str(root / "processed/case_studies.json")),
        *load_case_studies_from_json(str(root / "sourced/customer_stories.json")),
    ]
    ids = [document.id for document in documents]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate case ID across bundled datasets")
    return documents


# Singleton instance
_chroma_service: Optional[ChromaService] = None


def get_chroma_service() -> ChromaService:
    """Get or create the ChromaDB service singleton."""
    global _chroma_service
    if _chroma_service is None:
        _chroma_service = ChromaService()
    return _chroma_service

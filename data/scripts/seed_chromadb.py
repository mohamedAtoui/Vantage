#!/usr/bin/env python3
"""
Seed ChromaDB with Case Studies

Loads case studies from JSON and populates the ChromaDB vector store.
Run this script after setting up the environment to initialize the benchmark database.
"""

import argparse
import logging
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from backend.services.chroma_client import (  # noqa: E402
    ChromaService,
    load_bundled_case_studies,
    load_case_studies_from_json,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def seed_database(
    json_path: str | None = None,
    clear_existing: bool = False,
) -> dict:
    """
    Seed the ChromaDB with case studies.

    Args:
        json_path: Path to case studies JSON file
        clear_existing: Whether to clear existing data first

    Returns:
        Statistics about the seeding operation
    """
    logger.info(f"Loading case studies from: {json_path}")

    # Load case studies from JSON
    case_studies = (
        load_case_studies_from_json(json_path) if json_path else load_bundled_case_studies()
    )
    logger.info(f"Loaded {len(case_studies)} case studies")

    # Initialize ChromaDB service
    chroma_service = ChromaService()

    if clear_existing:
        logger.info("Clearing existing data...")
        chroma_service.clear()

    # Get count before
    count_before = chroma_service.collection.count()

    # Add case studies
    logger.info("Adding case studies to ChromaDB...")
    chroma_service.add_case_studies(case_studies)

    # Get count after
    count_after = chroma_service.collection.count()

    stats = {
        "json_file": json_path,
        "case_studies_loaded": len(case_studies),
        "documents_before": count_before,
        "documents_after": count_after,
        "documents_added": count_after - count_before,
    }

    logger.info(f"Seeding complete: {stats}")
    return stats


def verify_database() -> None:
    """Verify the database by running sample queries."""
    logger.info("Verifying database with sample queries...")

    chroma_service = ChromaService()

    # Test 1: Basic semantic search
    results = chroma_service.search(
        query="customer service chatbot automation",
        n_results=3,
    )
    logger.info(f"Semantic search returned {len(results)} results")
    for r in results:
        logger.info(f"  - {r['title']} (relevance: {r['relevance_score']:.2f})")

    # Test 2: Filtered search by industry
    results = chroma_service.search(
        query="fraud detection",
        n_results=3,
        industry="Finance",
    )
    logger.info(f"Finance industry search returned {len(results)} results")
    for r in results:
        logger.info(f"  - {r['title']} (industry: {r['industry']})")

    # Test 3: Filtered by company size
    results = chroma_service.search(
        query="AI implementation",
        n_results=3,
        company_size="startup",
    )
    logger.info(f"Startup search returned {len(results)} results")
    for r in results:
        logger.info(f"  - {r['title']} (size: {r['company_size']})")

    # Print statistics
    stats = chroma_service.get_statistics()
    logger.info(f"Database statistics: {stats}")


def main():
    parser = argparse.ArgumentParser(
        description="Seed ChromaDB with AI implementation case studies"
    )
    parser.add_argument(
        "--json-path",
        type=str,
        default=None,
        help="Custom JSON; default loads separate bundled seed and source-backed records",
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Clear existing data before seeding",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Run verification queries after seeding",
    )

    args = parser.parse_args()

    # Seed the database
    stats = seed_database(
        json_path=args.json_path,
        clear_existing=args.clear,
    )

    print("\n" + "=" * 50)
    print("SEEDING COMPLETE")
    print("=" * 50)
    print(f"Case studies loaded: {stats['case_studies_loaded']}")
    print(f"Documents in database: {stats['documents_after']}")
    print("=" * 50)

    # Optionally verify
    if args.verify:
        print("\nRunning verification queries...")
        verify_database()


if __name__ == "__main__":
    main()

"""
Benchmark Researcher Node

RAG-powered agent that retrieves relevant case studies from ChromaDB
and synthesizes insights for the assessment.
"""

import json
import logging
from typing import Optional

from anthropic import Anthropic
from langchain_core.messages import AIMessage

from backend.agents.state import BenchmarkResult, CaseStudy, VantageState
from backend.config import get_settings
from backend.prompts.templates import BENCHMARK_RESEARCHER_SYSTEM
from backend.services.chroma_client import get_chroma_service

logger = logging.getLogger(__name__)
settings = get_settings()


def benchmark_researcher(state: VantageState) -> dict:
    """
    Retrieve and analyze relevant case studies for benchmarking.

    This node:
    1. Queries ChromaDB for relevant case studies
    2. Filters by industry, company size, use case
    3. Uses Claude to synthesize insights
    4. Returns structured BenchmarkResult

    Args:
        state: Current workflow state with assessment_request

    Returns:
        Dict with benchmark_results and state updates
    """
    client = Anthropic(api_key=settings.anthropic_api_key)
    chroma_service = get_chroma_service()

    assessment = state.get("assessment_request")
    if not assessment:
        return {
            "errors": state.get("errors", []) + ["No assessment request found for benchmarking"],
        }

    # Build search query from assessment context
    search_query = f"""
    {assessment.use_case_description}
    Industry: {assessment.industry}
    Pain points: {', '.join(assessment.pain_points)}
    Organization: {assessment.organization_size} with {assessment.technical_maturity} technical maturity
    """

    # Map organization size to our categories
    size_mapping = {
        "startup": "startup",
        "mid_market": "mid_market",
        "enterprise": "enterprise",
    }
    company_size = size_mapping.get(assessment.organization_size, None)

    # Search ChromaDB for relevant case studies
    logger.info(f"Searching for case studies: industry={assessment.industry}, size={company_size}")

    # First search: industry-specific
    industry_results = chroma_service.search(
        query=search_query,
        n_results=5,
        industry=assessment.industry,
        company_size=company_size,
    )

    # Second search: broader (same use case category across industries)
    broader_results = chroma_service.search(
        query=search_query,
        n_results=5,
        company_size=company_size,
    )

    # Combine and deduplicate results
    seen_ids = set()
    all_results = []
    for result in industry_results + broader_results:
        if result["id"] not in seen_ids:
            seen_ids.add(result["id"])
            all_results.append(result)

    # Sort by relevance
    all_results.sort(key=lambda x: x.get("relevance_score", 0), reverse=True)
    top_results = all_results[:8]

    logger.info(f"Found {len(top_results)} relevant case studies")

    if not top_results:
        # No case studies found - return empty result
        return {
            "benchmark_results": BenchmarkResult(
                similar_cases=[],
                success_patterns=["Insufficient benchmark data for this specific context"],
                failure_modes=["Unable to identify failure modes without comparable cases"],
                industry_insights=["Limited industry-specific data available"],
                average_roi=0,
                success_rate=0,
                typical_timeline="Unable to estimate",
                confidence=0.3,
            ),
            "messages": [AIMessage(content="## Benchmark Research\n\nLimited case study data available for this specific context. Proceeding with available analysis.")],
        }

    # Format case studies for Claude
    case_studies_text = format_case_studies_for_prompt(top_results)

    # Use Claude to synthesize insights
    analysis_prompt = f"""Analyze these case studies to provide benchmarking insights for an AI implementation assessment.

## Assessment Context
- **Industry:** {assessment.industry}
- **Organization Size:** {assessment.organization_size}
- **Technical Maturity:** {assessment.technical_maturity}
- **Use Case:** {assessment.use_case_description}
- **Pain Points:** {', '.join(assessment.pain_points)}

## Retrieved Case Studies
{case_studies_text}

---

Based on these case studies, provide your analysis as JSON:
```json
{{
    "similar_cases": [
        {{
            "id": "case study id",
            "title": "case study title",
            "company_size": "startup|mid_market|enterprise",
            "industry": "industry name",
            "use_case_category": "category",
            "implementation_approach": "build|buy|hybrid",
            "timeline_months": 12,
            "team_size": 10,
            "total_investment": 1000000,
            "roi_achieved": 150.0,
            "payback_months": 12,
            "success_level": "high|medium|low|failed",
            "key_challenges": ["challenge 1", "challenge 2"],
            "success_factors": ["factor 1", "factor 2"],
            "lessons_learned": ["lesson 1", "lesson 2"],
            "source": "source name",
            "relevance_score": 0.85
        }}
    ],
    "success_patterns": ["pattern 1", "pattern 2", "pattern 3"],
    "failure_modes": ["failure mode 1", "failure mode 2"],
    "industry_insights": ["insight 1", "insight 2"],
    "average_roi": 180.0,
    "success_rate": 0.75,
    "typical_timeline": "12-18 months",
    "confidence": 0.8
}}
```

Focus on:
1. Select the 3-5 MOST relevant case studies (not all of them)
2. Extract patterns that apply to this specific assessment
3. Be specific about lessons learned and failure modes
4. Calculate realistic averages from comparable cases only"""

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=3000,
            system=BENCHMARK_RESEARCHER_SYSTEM,
            messages=[{"role": "user", "content": analysis_prompt}],
            temperature=settings.agent_temperature,
        )

        response_text = response.content[0].text

        # Parse JSON from response
        json_match = response_text.split("```json")[-1].split("```")[0] if "```json" in response_text else response_text
        data = json.loads(json_match.strip())

        # Convert similar_cases to CaseStudy objects
        similar_cases = []
        for case_data in data.get("similar_cases", [])[:5]:
            try:
                similar_cases.append(CaseStudy(**case_data))
            except Exception as e:
                logger.warning(f"Failed to parse case study: {e}")

        # Build BenchmarkResult
        benchmark_result = BenchmarkResult(
            similar_cases=similar_cases,
            success_patterns=data.get("success_patterns", []),
            failure_modes=data.get("failure_modes", []),
            industry_insights=data.get("industry_insights", []),
            average_roi=data.get("average_roi", 0),
            success_rate=data.get("success_rate", 0),
            typical_timeline=data.get("typical_timeline", "12-24 months"),
            confidence=data.get("confidence", 0.7),
        )

        # Format summary message
        summary = format_benchmark_summary(benchmark_result)

        return {
            "benchmark_results": benchmark_result,
            "messages": [AIMessage(content=summary)],
        }

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse benchmark response: {e}")
        return {
            "errors": state.get("errors", []) + [f"Benchmark parsing error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }
    except Exception as e:
        logger.error(f"Benchmark researcher error: {e}")
        return {
            "errors": state.get("errors", []) + [f"Benchmark error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }


def format_case_studies_for_prompt(results: list[dict]) -> str:
    """Format case study results for the Claude prompt."""
    formatted = []
    for i, result in enumerate(results, 1):
        formatted.append(f"""
### Case Study {i}: {result.get('title', 'Unknown')}
- **ID:** {result.get('id', 'unknown')}
- **Industry:** {result.get('industry', 'Unknown')}
- **Company Size:** {result.get('company_size', 'Unknown')}
- **Use Case:** {result.get('use_case_category', 'Unknown')}
- **Approach:** {result.get('implementation_approach', 'Unknown')}
- **Timeline:** {result.get('timeline_months', 'Unknown')} months
- **Team Size:** {result.get('team_size', 'Unknown')}
- **Investment:** ${result.get('total_investment', 0):,.0f}
- **ROI Achieved:** {result.get('roi_achieved', 0)}%
- **Payback:** {result.get('payback_months', 'Unknown')} months
- **Success Level:** {result.get('success_level', 'Unknown')}
- **Source:** {result.get('source', 'Unknown')}
- **Relevance Score:** {result.get('relevance_score', 0):.2f}
""")
    return "\n".join(formatted)


def format_benchmark_summary(result: BenchmarkResult) -> str:
    """Format benchmark results as a summary message."""
    cases_summary = []
    for case in result.similar_cases[:3]:
        cases_summary.append(
            f"- **{case.title}** ({case.industry}, {case.company_size}): "
            f"{case.roi_achieved:.0f}% ROI, {case.success_level} success"
        )

    return f"""## Benchmark Analysis

### Most Relevant Case Studies
{chr(10).join(cases_summary) if cases_summary else '- No closely matching cases found'}

### Key Metrics from Comparable Cases
| Metric | Value |
|--------|-------|
| Average ROI | {result.average_roi:.0f}% |
| Success Rate | {result.success_rate:.0%} |
| Typical Timeline | {result.typical_timeline} |

### Success Patterns Identified
{chr(10).join(f'- {p}' for p in result.success_patterns[:4])}

### Common Failure Modes
{chr(10).join(f'- {f}' for f in result.failure_modes[:3])}

### Industry-Specific Insights
{chr(10).join(f'- {i}' for i in result.industry_insights[:3])}

**Confidence in Benchmarks:** {result.confidence:.0%}

---
*Based on {len(result.similar_cases)} comparable implementations*"""

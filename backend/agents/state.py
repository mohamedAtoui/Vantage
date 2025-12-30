"""
Vantage State Management

Defines the central state object that flows through the LangGraph workflow,
along with all Pydantic models for structured agent outputs.
"""

from typing import Annotated, Literal, Optional

from langgraph.graph.message import add_messages
from pydantic import BaseModel, Field
from typing_extensions import TypedDict


# =============================================================================
# Domain Models - Structured outputs from each agent
# =============================================================================


class AssessmentRequest(BaseModel):
    """Structured input gathered by Intake Analyst"""

    industry: str = Field(description="Industry sector (e.g., Finance, Healthcare, Retail)")
    use_case_description: str = Field(description="Detailed description of the AI use case")
    current_state: str = Field(description="Current process/tools being used")
    pain_points: list[str] = Field(description="Key pain points to address")
    constraints: list[str] = Field(default_factory=list, description="Budget, timeline, or other constraints")
    organization_size: Literal["startup", "mid_market", "enterprise"] = Field(
        description="Size of the organization"
    )
    technical_maturity: Literal["low", "medium", "high"] = Field(
        default="medium", description="Current technical/AI maturity level"
    )
    budget_range: Optional[str] = Field(default=None, description="Approximate budget range if known")
    timeline_preference: Optional[str] = Field(default=None, description="Desired timeline")


class FeasibilityScore(BaseModel):
    """Output from Technical Feasibility Analyst"""

    technical_complexity: int = Field(ge=1, le=10, description="Complexity of AI/ML implementation (1=simple, 10=cutting-edge)")
    data_readiness: int = Field(ge=1, le=10, description="Data quality, volume, and accessibility (1=poor, 10=excellent)")
    organizational_capacity: int = Field(ge=1, le=10, description="Talent, change management, stakeholder alignment (1=unprepared, 10=ready)")
    implementation_risk: int = Field(ge=1, le=10, description="Risk of failure, data drift, maintenance burden (1=low risk, 10=high risk)")

    overall_score: float = Field(ge=0, le=10, description="Weighted average feasibility score")
    confidence: float = Field(ge=0, le=1, description="Confidence in this assessment")

    bottlenecks: list[str] = Field(description="Primary blockers or challenges identified")
    recommendations: list[str] = Field(description="Specific recommendations to improve feasibility")

    go_no_go: Literal["go", "no_go", "conditional"] = Field(
        description="High-level recommendation based on feasibility"
    )
    rationale: str = Field(description="Brief explanation for the recommendation")


class CostItem(BaseModel):
    """Individual cost line item"""

    category: str = Field(description="Cost category (e.g., Infrastructure, Talent, Tools)")
    description: str = Field(description="What this cost covers")
    year_1: float = Field(description="Year 1 cost in USD")
    year_2: float = Field(description="Year 2 cost in USD")
    year_3: float = Field(description="Year 3 cost in USD")
    is_recurring: bool = Field(default=True, description="Whether this is a recurring cost")


class BenefitItem(BaseModel):
    """Individual benefit/savings line item"""

    category: str = Field(description="Benefit category (e.g., Labor Savings, Error Reduction)")
    description: str = Field(description="What this benefit represents")
    year_1: float = Field(description="Year 1 benefit in USD")
    year_2: float = Field(description="Year 2 benefit in USD")
    year_3: float = Field(description="Year 3 benefit in USD")
    confidence: float = Field(ge=0, le=1, description="Confidence in this estimate")


class ROIProjection(BaseModel):
    """Output from Financial Modeler - 3-year ROI projection"""

    # Cost breakdown
    implementation_costs: list[CostItem] = Field(description="All implementation and operational costs")
    total_cost_year_1: float = Field(description="Total Year 1 costs")
    total_cost_year_2: float = Field(description="Total Year 2 costs")
    total_cost_year_3: float = Field(description="Total Year 3 costs")

    # Benefit breakdown
    projected_benefits: list[BenefitItem] = Field(description="All projected benefits and savings")
    total_benefit_year_1: float = Field(description="Total Year 1 benefits")
    total_benefit_year_2: float = Field(description="Total Year 2 benefits")
    total_benefit_year_3: float = Field(description="Total Year 3 benefits")

    # Summary metrics
    net_present_value: float = Field(description="NPV over 3 years (10% discount rate)")
    roi_percentage: float = Field(description="3-year ROI percentage")
    break_even_months: int = Field(ge=0, le=36, description="Months to break even (0 if never)")
    payback_period: str = Field(description="Human-readable payback period")

    # Risk adjustment
    confidence_level: float = Field(ge=0, le=1, description="Overall confidence in projections")
    risk_factors: list[str] = Field(description="Key risks that could impact ROI")

    # Sensitivity
    best_case_roi: float = Field(description="Optimistic scenario ROI %")
    worst_case_roi: float = Field(description="Pessimistic scenario ROI %")

    assumptions: list[str] = Field(description="Key assumptions underlying the projection")


class CaseStudy(BaseModel):
    """A benchmark case study from the knowledge base"""

    id: str = Field(description="Unique identifier")
    title: str = Field(description="Case study title")
    company_size: Literal["startup", "mid_market", "enterprise"]
    industry: str
    use_case_category: str = Field(description="Type of AI use case")

    implementation_approach: Literal["build", "buy", "hybrid"]
    timeline_months: int
    team_size: int
    total_investment: float

    roi_achieved: float = Field(description="Actual ROI percentage achieved")
    payback_months: int
    success_level: Literal["high", "medium", "low", "failed"]

    key_challenges: list[str]
    success_factors: list[str]
    lessons_learned: list[str]

    source: str = Field(description="Source (McKinsey, BCG, etc.)")
    relevance_score: float = Field(ge=0, le=1, description="How relevant to current assessment")


class BenchmarkResult(BaseModel):
    """Output from Benchmark Researcher"""

    similar_cases: list[CaseStudy] = Field(description="Most relevant case studies")
    success_patterns: list[str] = Field(description="Common patterns in successful implementations")
    failure_modes: list[str] = Field(description="Common reasons for failure")
    industry_insights: list[str] = Field(description="Industry-specific observations")

    average_roi: float = Field(description="Average ROI across similar cases")
    success_rate: float = Field(ge=0, le=1, description="% of similar cases that succeeded")
    typical_timeline: str = Field(description="Typical implementation timeline")

    confidence: float = Field(ge=0, le=1, description="Confidence based on case similarity")


class RoadmapPhase(BaseModel):
    """A phase in the implementation roadmap"""

    phase_number: int
    name: str = Field(description="Phase name (e.g., 'Pilot', 'Scale')")
    objectives: list[str] = Field(description="Key objectives for this phase")
    deliverables: list[str] = Field(description="Expected deliverables")
    resources_needed: list[str] = Field(description="Team/resources required")
    success_criteria: list[str] = Field(description="How to measure success")
    risks: list[str] = Field(description="Phase-specific risks")


class StrategicRecommendation(BaseModel):
    """Output from Strategist"""

    # Core recommendation
    decision: Literal["go", "no_go", "conditional"] = Field(description="Final recommendation")
    confidence: float = Field(ge=0, le=1, description="Confidence in recommendation")
    headline: str = Field(description="One-line summary of recommendation")

    # Build vs Buy analysis
    recommended_approach: Literal["build", "buy", "hybrid", "defer"] = Field(
        description="Recommended implementation approach"
    )
    approach_rationale: str = Field(description="Why this approach is recommended")

    # Alternative approaches considered
    alternatives: list[str] = Field(description="Other approaches considered and why rejected")

    # Implementation roadmap
    roadmap: list[RoadmapPhase] = Field(description="Phased implementation plan")

    # Risk mitigation
    key_risks: list[str] = Field(description="Top risks to address")
    mitigation_strategies: list[str] = Field(description="How to mitigate each risk")

    # Resource requirements
    team_composition: list[str] = Field(description="Recommended team structure")
    estimated_budget: str = Field(description="Budget range recommendation")

    # Success factors
    critical_success_factors: list[str] = Field(description="Must-haves for success")
    early_warning_signs: list[str] = Field(description="Red flags to watch for")


# =============================================================================
# Central State Object - Flows through the entire LangGraph workflow
# =============================================================================


class VantageState(TypedDict):
    """
    Central state object for the Vantage assessment workflow.

    This state flows through all agents in the LangGraph, accumulating
    results as each agent completes its analysis.
    """

    # Conversation history - uses add_messages reducer for proper message handling
    messages: Annotated[list, add_messages]

    # Session metadata
    session_id: str
    current_phase: Literal[
        "intake",
        "analysis",  # Technical + Benchmark run in parallel
        "financial",
        "strategy",
        "review",  # Human-in-the-loop checkpoint
        "report",
        "complete"
    ]

    # Human-in-the-loop
    requires_human_review: bool
    human_review_decision: Optional[str]
    human_review_notes: Optional[str]

    # Raw user input (before structured extraction)
    user_input: str

    # Agent outputs - populated as workflow progresses
    assessment_request: Optional[AssessmentRequest]
    feasibility_score: Optional[FeasibilityScore]
    roi_projection: Optional[ROIProjection]
    benchmark_results: Optional[BenchmarkResult]
    strategic_recommendation: Optional[StrategicRecommendation]

    # Final output
    executive_report: Optional[str]

    # Error tracking
    errors: list[str]
    retry_count: int


def create_initial_state(session_id: str, user_input: str) -> VantageState:
    """Create a fresh state for a new assessment session."""
    return VantageState(
        messages=[],
        session_id=session_id,
        current_phase="intake",
        requires_human_review=False,
        human_review_decision=None,
        human_review_notes=None,
        user_input=user_input,
        assessment_request=None,
        feasibility_score=None,
        roi_projection=None,
        benchmark_results=None,
        strategic_recommendation=None,
        executive_report=None,
        errors=[],
        retry_count=0,
    )

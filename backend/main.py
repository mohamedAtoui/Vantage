"""
Vantage API - FastAPI Entry Point

Exposes the multi-agent assessment workflow via REST API.
"""

import logging
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from backend.agents.graph import create_vantage_app, run_assessment
from backend.agents.state import (
    AssessmentRequest,
    FeasibilityScore,
    ROIProjection,
    BenchmarkResult,
    StrategicRecommendation,
)
from backend.config import get_settings

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

settings = get_settings()

# Global app instance for the workflow
vantage_app = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize resources on startup, cleanup on shutdown."""
    global vantage_app

    logger.info("Starting Vantage API...")
    logger.info(f"Environment: {settings.environment}")

    # Initialize the LangGraph workflow
    vantage_app = create_vantage_app()
    logger.info("LangGraph workflow initialized")

    yield

    # Cleanup
    logger.info("Shutting down Vantage API...")


# Create FastAPI app
app = FastAPI(
    title="Vantage AI Assessment API",
    description="Strategic AI investment assessment platform powered by multi-agent workflows",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =============================================================================
# Request/Response Models
# =============================================================================


class AssessmentInput(BaseModel):
    """Input for starting a new assessment."""
    user_input: str = Field(
        ...,
        description="Description of the AI opportunity to assess",
        min_length=50,
        examples=[
            "We're a mid-size retail company looking to implement AI-powered demand forecasting. Currently we use Excel spreadsheets and manual analysis, which takes our team 2 days per week. We have 3 years of sales data and want to reduce inventory costs while improving stock availability."
        ]
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Optional session ID. If not provided, one will be generated."
    )


class AssessmentResponse(BaseModel):
    """Response from assessment endpoint."""
    session_id: str
    status: str
    current_phase: str
    executive_report: Optional[str] = None
    feasibility_score: Optional[FeasibilityScore] = None
    roi_projection: Optional[ROIProjection] = None
    benchmark_results: Optional[BenchmarkResult] = None
    strategic_recommendation: Optional[StrategicRecommendation] = None
    errors: list[str] = []


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    environment: str
    workflow_ready: bool


# =============================================================================
# API Endpoints
# =============================================================================


@app.get("/", response_model=dict)
async def root():
    """Root endpoint with API info."""
    return {
        "name": "Vantage AI Assessment API",
        "version": "0.1.0",
        "description": "Strategic AI investment assessment platform",
        "docs": "/docs",
    }


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        environment=settings.environment,
        workflow_ready=vantage_app is not None,
    )


@app.post("/assess", response_model=AssessmentResponse)
async def run_full_assessment(input_data: AssessmentInput):
    """
    Run a complete AI investment assessment.

    This endpoint triggers the full multi-agent workflow:
    1. Intake Analyst - Gathers structured context
    2. Technical Analyst - Evaluates feasibility
    3. Report Generator - Creates executive summary

    Future phases will add:
    - Benchmark Researcher (RAG-powered)
    - Financial Modeler
    - Strategist
    - Human-in-the-loop review
    """
    if vantage_app is None:
        raise HTTPException(
            status_code=503,
            detail="Workflow not initialized. Please try again."
        )

    # Generate or use provided session ID
    session_id = input_data.session_id or str(uuid.uuid4())

    logger.info(f"Starting assessment {session_id}")

    try:
        # Run the assessment workflow
        final_state = await run_assessment(
            user_input=input_data.user_input,
            session_id=session_id,
            app=vantage_app,
        )

        logger.info(f"Assessment {session_id} completed: {final_state.get('current_phase')}")

        return AssessmentResponse(
            session_id=session_id,
            status="completed" if final_state.get("current_phase") == "complete" else "in_progress",
            current_phase=final_state.get("current_phase", "unknown"),
            executive_report=final_state.get("executive_report"),
            feasibility_score=final_state.get("feasibility_score"),
            roi_projection=final_state.get("roi_projection"),
            benchmark_results=final_state.get("benchmark_results"),
            strategic_recommendation=final_state.get("strategic_recommendation"),
            errors=final_state.get("errors", []),
        )

    except Exception as e:
        logger.error(f"Assessment {session_id} failed: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Assessment failed: {str(e)}"
        )


@app.get("/assess/{session_id}", response_model=AssessmentResponse)
async def get_assessment_status(session_id: str):
    """
    Get the status of an existing assessment.

    Retrieves the current state from the checkpointer.
    """
    if vantage_app is None:
        raise HTTPException(
            status_code=503,
            detail="Workflow not initialized."
        )

    try:
        config = {"configurable": {"thread_id": session_id}}
        state = vantage_app.get_state(config)

        if state.values is None:
            raise HTTPException(
                status_code=404,
                detail=f"Assessment {session_id} not found"
            )

        values = state.values

        return AssessmentResponse(
            session_id=session_id,
            status="completed" if values.get("current_phase") == "complete" else "in_progress",
            current_phase=values.get("current_phase", "unknown"),
            executive_report=values.get("executive_report"),
            feasibility_score=values.get("feasibility_score"),
            roi_projection=values.get("roi_projection"),
            benchmark_results=values.get("benchmark_results"),
            strategic_recommendation=values.get("strategic_recommendation"),
            errors=values.get("errors", []),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get assessment {session_id}: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to retrieve assessment: {str(e)}"
        )


# =============================================================================
# CLI Demo Runner
# =============================================================================


def run_demo():
    """Run a demo assessment from the command line."""
    import asyncio

    demo_input = """
    We're a mid-size e-commerce company (500 employees) looking to implement
    AI-powered customer service automation. Currently, our support team of 50 agents
    handles 10,000 tickets per week using Zendesk.

    Pain points:
    - Average response time is 4 hours
    - 60% of tickets are repetitive questions about orders and returns
    - Agent burnout is high, 30% annual turnover
    - Weekend coverage is expensive

    We want to automate at least 40% of tier-1 tickets while maintaining
    customer satisfaction. Budget is around $200-500K for year 1.

    We have 2 years of ticket history with resolution data.
    Our tech team is familiar with APIs but has no ML experience.
    """

    async def main():
        session_id = str(uuid.uuid4())
        print(f"\n{'='*60}")
        print("VANTAGE AI ASSESSMENT DEMO")
        print(f"{'='*60}")
        print(f"\nSession ID: {session_id}")
        print(f"\nInput:\n{demo_input.strip()}")
        print(f"\n{'='*60}")
        print("Running assessment...\n")

        app = create_vantage_app()
        result = await run_assessment(demo_input, session_id, app)

        print(f"\n{'='*60}")
        print("ASSESSMENT COMPLETE")
        print(f"{'='*60}")
        print(f"\nPhase: {result.get('current_phase')}")

        if result.get("feasibility_score"):
            fs = result["feasibility_score"]
            print(f"\nFeasibility Score: {fs.overall_score:.1f}/10")
            print(f"Recommendation: {fs.go_no_go.upper()}")
            print(f"Confidence: {fs.confidence:.0%}")

        if result.get("executive_report"):
            print(f"\n{'='*60}")
            print("EXECUTIVE REPORT")
            print(f"{'='*60}")
            print(result["executive_report"])

        if result.get("errors"):
            print(f"\nErrors: {result['errors']}")

    asyncio.run(main())


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        run_demo()
    else:
        import uvicorn
        uvicorn.run(
            "backend.main:app",
            host=settings.api_host,
            port=settings.api_port,
            reload=settings.is_development,
        )

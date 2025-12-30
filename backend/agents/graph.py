"""
Vantage LangGraph Workflow

The core multi-agent orchestration system - this is the showcase piece.

Features demonstrated:
- Multi-agent workflow with 6 specialized roles
- State management with checkpointing
- Conditional routing based on analysis results
- Human-in-the-loop interrupts for high-stakes decisions
- Parallel agent execution (Technical Analyst + Benchmark Researcher)
"""

import logging
from typing import Literal

from langgraph.checkpoint.memory import MemorySaver
from langgraph.constants import Send
from langgraph.graph import END, StateGraph

from backend.agents.nodes.benchmark_researcher import benchmark_researcher
from backend.agents.nodes.financial_modeler import financial_modeler
from backend.agents.nodes.intake_analyst import intake_analyst
from backend.agents.nodes.report_generator import report_generator
from backend.agents.nodes.strategist import strategist
from backend.agents.nodes.technical_analyst import technical_analyst
from backend.agents.state import VantageState
from backend.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


# =============================================================================
# Routing Logic
# =============================================================================


def route_after_intake(state: VantageState) -> list[Send]:
    """
    Route after intake to parallel analysis nodes.

    This implements the fan-out pattern: both technical_analyst and
    benchmark_researcher run concurrently after intake.
    """
    if state.get("assessment_request") is None:
        # No valid assessment - go to report with whatever we have
        if state.get("retry_count", 0) >= settings.max_retries:
            return [Send("report_generator", state)]
        # Try again (will likely fail but maintains flow)
        return [Send("analysis_aggregator", state)]

    # Fan out to both analysts in parallel
    logger.info("Fanning out to technical_analyst and benchmark_researcher")
    return [
        Send("technical_analyst", state),
        Send("benchmark_researcher", state),
    ]


def analysis_aggregator(state: VantageState) -> dict:
    """
    Aggregates results from parallel analysis nodes.

    This node receives the merged state after both technical_analyst
    and benchmark_researcher complete.
    """
    logger.info("Aggregating analysis results")

    feasibility = state.get("feasibility_score")

    # Determine next phase based on feasibility
    if feasibility and feasibility.go_no_go == "no_go":
        # Skip financial modeling for no-go recommendations
        return {"current_phase": "report"}

    return {"current_phase": "financial"}


def route_after_analysis(state: VantageState) -> Literal["financial_modeler", "report_generator"]:
    """
    Route after analysis aggregation.

    If feasibility is no-go, skip to report.
    Otherwise, proceed to financial modeling.
    """
    feasibility = state.get("feasibility_score")

    if feasibility is None:
        return "report_generator"

    # Low feasibility = skip financial modeling
    if feasibility.go_no_go == "no_go":
        logger.info(f"Skipping financial modeling: no-go recommendation")
        return "report_generator"

    return "financial_modeler"


def route_after_financial(state: VantageState) -> Literal["strategist"]:
    """Route from financial modeler to strategist."""
    return "strategist"


def route_after_strategy(state: VantageState) -> Literal["human_review", "report_generator"]:
    """
    Route after strategy based on human review requirement.

    Triggers human review for:
    - Low confidence recommendations
    - High-impact financial decisions
    - Conditional recommendations with large investments
    """
    if state.get("requires_human_review", False):
        logger.info("Routing to human review")
        return "human_review"

    return "report_generator"


def human_review_node(state: VantageState) -> dict:
    """
    Human review checkpoint node.

    This node is a passthrough - the actual review happens via
    interrupt_before in the graph compilation. The workflow pauses
    here until human input is received.
    """
    logger.info("Human review checkpoint reached")
    return {
        "requires_human_review": True,
        "current_phase": "review",
    }


def route_after_human_review(state: VantageState) -> Literal["report_generator"]:
    """
    Process human review decision and continue to report.

    In a full implementation, this could route back to earlier nodes
    for revision based on human feedback.
    """
    decision = state.get("human_review_decision")
    if decision:
        logger.info(f"Human review decision: {decision}")

    return "report_generator"


# =============================================================================
# Graph Construction
# =============================================================================


def build_vantage_graph() -> StateGraph:
    """
    Build the Vantage assessment workflow graph.

    Full Architecture:
    ```
    START
      │
      ▼
    intake_analyst
      │
      ├──────────────────────┐
      ▼                      ▼
    technical_analyst    benchmark_researcher  (PARALLEL)
      │                      │
      └──────────┬───────────┘
                 ▼
         analysis_aggregator
                 │
         ┌───────┴───────┐
         ▼               ▼
    (no-go)          (go/conditional)
         │               │
         │               ▼
         │        financial_modeler
         │               │
         │               ▼
         │          strategist
         │               │
         │        ┌──────┴──────┐
         │        ▼             ▼
         │   (low confidence)  (high confidence)
         │        │             │
         │        ▼             │
         │   human_review       │
         │        │             │
         └────────┴─────────────┘
                  │
                  ▼
           report_generator
                  │
                  ▼
                 END
    ```
    """
    # Create the graph
    workflow = StateGraph(VantageState)

    # Add all nodes
    workflow.add_node("intake_analyst", intake_analyst)
    workflow.add_node("technical_analyst", technical_analyst)
    workflow.add_node("benchmark_researcher", benchmark_researcher)
    workflow.add_node("analysis_aggregator", analysis_aggregator)
    workflow.add_node("financial_modeler", financial_modeler)
    workflow.add_node("strategist", strategist)
    workflow.add_node("human_review", human_review_node)
    workflow.add_node("report_generator", report_generator)

    # Set entry point
    workflow.set_entry_point("intake_analyst")

    # Fan-out from intake to parallel analysis nodes
    workflow.add_conditional_edges(
        "intake_analyst",
        route_after_intake,
    )

    # Both analysis nodes converge to aggregator
    workflow.add_edge("technical_analyst", "analysis_aggregator")
    workflow.add_edge("benchmark_researcher", "analysis_aggregator")

    # Route from aggregator based on feasibility
    workflow.add_conditional_edges(
        "analysis_aggregator",
        route_after_analysis,
        {
            "financial_modeler": "financial_modeler",
            "report_generator": "report_generator",
        }
    )

    # Financial modeler to strategist
    workflow.add_edge("financial_modeler", "strategist")

    # Strategist routes based on human review requirement
    workflow.add_conditional_edges(
        "strategist",
        route_after_strategy,
        {
            "human_review": "human_review",
            "report_generator": "report_generator",
        }
    )

    # Human review routes to report
    workflow.add_conditional_edges(
        "human_review",
        route_after_human_review,
        {
            "report_generator": "report_generator",
        }
    )

    # Report generator is the final node
    workflow.add_edge("report_generator", END)

    return workflow


def create_vantage_app(checkpointer=None):
    """
    Create the compiled Vantage workflow app.

    Args:
        checkpointer: Optional checkpointer for state persistence.
                     If None, uses MemorySaver for in-memory checkpointing.

    Returns:
        Compiled LangGraph app ready for execution
    """
    workflow = build_vantage_graph()

    # Use provided checkpointer or default to memory
    if checkpointer is None:
        checkpointer = MemorySaver()

    # Compile with checkpointing and human-in-the-loop
    app = workflow.compile(
        checkpointer=checkpointer,
        interrupt_before=["human_review"],  # Pause before human review node
    )

    return app


# =============================================================================
# Convenience Functions
# =============================================================================


async def run_assessment(user_input: str, session_id: str, app=None) -> dict:
    """
    Run a complete assessment workflow.

    Args:
        user_input: User's description of their AI opportunity
        session_id: Unique session identifier
        app: Optional pre-compiled app (will create if not provided)

    Returns:
        Final state with all analysis results
    """
    from backend.agents.state import create_initial_state

    if app is None:
        app = create_vantage_app()

    initial_state = create_initial_state(session_id, user_input)

    config = {"configurable": {"thread_id": session_id}}

    # Run the workflow
    final_state = await app.ainvoke(initial_state, config=config)

    return final_state


def run_assessment_sync(user_input: str, session_id: str, app=None) -> dict:
    """
    Synchronous version of run_assessment for simpler use cases.
    """
    from backend.agents.state import create_initial_state

    if app is None:
        app = create_vantage_app()

    initial_state = create_initial_state(session_id, user_input)

    config = {"configurable": {"thread_id": session_id}}

    # Run the workflow
    final_state = app.invoke(initial_state, config=config)

    return final_state


# Create default app instance
default_app = None


def get_app():
    """Get or create the default app instance."""
    global default_app
    if default_app is None:
        default_app = create_vantage_app()
    return default_app

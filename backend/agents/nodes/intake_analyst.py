"""
Intake Analyst Node

Gathers structured context from user input about their AI investment opportunity.
"""

import json
import logging

from anthropic import Anthropic
from langchain_core.messages import AIMessage, HumanMessage

from backend.agents.state import AssessmentRequest, VantageState
from backend.config import get_settings
from backend.prompts.templates import INTAKE_ANALYST_SYSTEM

logger = logging.getLogger(__name__)
settings = get_settings()


def intake_analyst(state: VantageState) -> dict:
    """
    Process user input and extract structured assessment request.

    This node:
    1. Takes the raw user input
    2. Uses Claude to extract structured information
    3. Returns updated state with AssessmentRequest

    Args:
        state: Current workflow state

    Returns:
        Dict with state updates
    """
    client = Anthropic(api_key=settings.anthropic_api_key)

    # Build conversation context
    messages = []

    # Add any prior messages from conversation
    for msg in state.get("messages", []):
        if isinstance(msg, HumanMessage):
            messages.append({"role": "user", "content": msg.content})
        elif isinstance(msg, AIMessage):
            messages.append({"role": "assistant", "content": msg.content})

    # Add current user input
    user_input = state.get("user_input", "")
    if user_input:
        messages.append({"role": "user", "content": user_input})

    # Request structured extraction
    extraction_prompt = """Based on the user's input, extract structured information for an AI investment assessment.

Return your response as a JSON object matching this schema:
{
    "industry": "string - industry sector",
    "use_case_description": "string - detailed description",
    "current_state": "string - current process/tools",
    "pain_points": ["list of key pain points"],
    "constraints": ["list of constraints"],
    "organization_size": "startup | mid_market | enterprise",
    "technical_maturity": "low | medium | high",
    "budget_range": "string or null",
    "timeline_preference": "string or null"
}

If any information is unclear or missing, make reasonable inferences based on context and industry norms.
Wrap your JSON in ```json``` code blocks."""

    messages.append({"role": "user", "content": extraction_prompt})

    try:
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=2000,
            system=INTAKE_ANALYST_SYSTEM,
            messages=messages,
            temperature=0.3,  # Lower temp for extraction
        )

        response_text = response.content[0].text

        # Parse JSON from response
        json_match = response_text.split("```json")[-1].split("```")[0] if "```json" in response_text else response_text
        data = json.loads(json_match.strip())

        # Validate with Pydantic
        assessment_request = AssessmentRequest(**data)

        # Create summary message
        summary = f"""## Assessment Context Captured

**Industry:** {assessment_request.industry}
**Organization Size:** {assessment_request.organization_size}
**Technical Maturity:** {assessment_request.technical_maturity}

**Use Case:** {assessment_request.use_case_description}

**Current State:** {assessment_request.current_state}

**Key Pain Points:**
{chr(10).join(f'- {p}' for p in assessment_request.pain_points)}

**Constraints:**
{chr(10).join(f'- {c}' for c in assessment_request.constraints) if assessment_request.constraints else '- None specified'}

---
*Proceeding to technical feasibility analysis...*"""

        return {
            "assessment_request": assessment_request,
            "current_phase": "analysis",
            "messages": [AIMessage(content=summary)],
        }

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse intake response: {e}")
        return {
            "errors": state.get("errors", []) + [f"Intake parsing error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }
    except Exception as e:
        logger.error(f"Intake analyst error: {e}")
        return {
            "errors": state.get("errors", []) + [f"Intake error: {str(e)}"],
            "retry_count": state.get("retry_count", 0) + 1,
        }

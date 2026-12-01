from typing import TypedDict, Literal

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from nodes import (
    analyze_change,
    find_alternatives,
    propose_changes,
    validate_proposal
)


MAX_RETRIES = 2


# =========================
# Graph state
# =========================

class AgentState(TypedDict, total=False):

    current_itinerary: dict
    user_change: str

    target_day: int | None
    change_analysis: dict

    alternatives: list[dict]

    proposal: dict
    proposed_itinerary: dict | None

    validation_errors: list[str]
    validation_warnings: list[str]

    retry_count: int
    status: str

    human_decision: str
    user_feedback: str


# =========================
# Conditional routing
# =========================

def route_after_analysis(
    state: AgentState
) -> Literal["find_alternatives", "end"]:

    if state["status"] == "needs_information":
        return "end"

    return "find_alternatives"


def route_after_validation(
    state: AgentState
) -> Literal["retry", "end"]:

    if state["status"] == "valid_proposal":
        return "end"

    if state.get("retry_count", 0) <= MAX_RETRIES:
        return "retry"

    return "end"


# =========================
# Build graph
# =========================

def build_graph():

    builder = StateGraph(AgentState)

    # Nodes

    builder.add_node(
        "analyze_change",
        analyze_change
    )

    builder.add_node(
        "find_alternatives",
        find_alternatives
    )

    builder.add_node(
        "propose_changes",
        propose_changes
    )

    builder.add_node(
        "validate_proposal",
        validate_proposal
    )

    # Entry point

    builder.add_edge(
        START,
        "analyze_change"
    )

    # Conditional edge after analysis

    builder.add_conditional_edges(
        "analyze_change",
        route_after_analysis,
        {
            "find_alternatives": "find_alternatives",
            "end": END
        }
    )

    # Regular edges

    builder.add_edge(
        "find_alternatives",
        "propose_changes"
    )

    builder.add_edge(
        "propose_changes",
        "validate_proposal"
    )

    # Validation and retry loop

    builder.add_conditional_edges(
        "validate_proposal",
        route_after_validation,
        {
            "retry": "propose_changes",
            "end": END
        }
    )

    # State persistence

    checkpointer = InMemorySaver()

    return builder.compile(
        checkpointer=checkpointer
    )


graph = build_graph()
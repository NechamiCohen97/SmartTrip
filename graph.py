from typing import TypedDict, Literal

from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from nodes import (
    analyze_change,
    find_alternatives,
    propose_changes,
    validate_proposal,
    human_approval,
    apply_changes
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
) -> Literal["approval", "retry", "end"]:

    if state["status"] == "valid_proposal":
        return "approval"

    if state.get("retry_count", 0) <= MAX_RETRIES:
        return "retry"

    return "end"


def route_after_approval(
    state: AgentState
) -> Literal["apply", "revise", "end"]:

    decision = state.get("human_decision")

    if decision == "approve":
        return "apply"

    if decision == "revise":
        return "revise"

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

    builder.add_node(
        "human_approval",
        human_approval
    )

    builder.add_node(
        "apply_changes",
        apply_changes
    )

    # Entry point

    builder.add_edge(
        START,
        "analyze_change"
    )

    # Analysis routing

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

    # Validation routing

    builder.add_conditional_edges(
        "validate_proposal",
        route_after_validation,
        {
            "approval": "human_approval",
            "retry": "propose_changes",
            "end": END
        }
    )

    # Human approval routing

    builder.add_conditional_edges(
        "human_approval",
        route_after_approval,
        {
            "apply": "apply_changes",
            "revise": "propose_changes",
            "end": END
        }
    )

    builder.add_edge(
        "apply_changes",
        END
    )

    # State persistence

    checkpointer = InMemorySaver()

    return builder.compile(
        checkpointer=checkpointer
    )


graph = build_graph()
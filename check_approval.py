from uuid import uuid4
from unittest.mock import patch

from langgraph.types import Command

from models import (
    Activity,
    DayPlan,
    Itinerary,
    TripConstraints,
    ChangeAnalysis,
    ActivityChange,
    AdaptationProposal
)

from nodes import build_proposed_itinerary
from graph import build_graph


# Sample itinerary

itinerary = Itinerary(
    destination="טבריה והכנרת",
    constraints=TripConstraints(
        participants=4,
        daily_budget=500
    ),
    days=[
        DayPlan(
            day_number=1,
            activities=[
                Activity(
                    id="activity_1",
                    name="גן לאומי ארבל",
                    start_time="10:00",
                    end_time="13:00",
                    duration_minutes=180,
                    cost=120,
                    activity_type="outdoor",
                    attraction_id="A002",
                    location="kinneret"
                )
            ]
        )
    ]
)


analysis = ChangeAnalysis(
    change_types=["weather"],
    target_day=1,
    affected_activity_ids=["activity_1"],
    requires_indoor=True,
    summary="נדרשת פעילות מקורה בגלל הגשם."
)


proposal = AdaptationProposal(
    target_day=1,
    changes=[
        ActivityChange(
            activity_id="activity_1",
            action="replace",
            replacement_attraction_id="A001",
            new_start_time="10:00",
            reason="פעילות מקורה."
        )
    ],
    explanation="החלפה לסדנת שוקולד."
)


# Mock AI nodes

def mock_analyze(state):

    return {
        "change_analysis": analysis.model_dump(),
        "target_day": 1,
        "retry_count": 0,
        "validation_errors": [],
        "validation_warnings": [],
        "status": "analyzed"
    }


def mock_propose(state):

    selected_proposal = proposal.model_copy(deep=True)

    if state.get("user_feedback"):

        selected_proposal.changes[0].replacement_attraction_id = (
            "A007"
        )

        selected_proposal.explanation = (
            "החלפה למוזיאון בהתאם למשוב."
        )

    proposed = build_proposed_itinerary(
        Itinerary.model_validate(
            state["current_itinerary"]
        ),
        selected_proposal
    )

    return {
        "proposal": selected_proposal.model_dump(),
        "proposed_itinerary": proposed.model_dump(),
        "validation_errors": [],
        "status": "proposed"
    }


# Build graph without AI calls

with patch("graph.analyze_change", mock_analyze), \
     patch("graph.propose_changes", mock_propose):

    graph = build_graph()


def start_test():

    config = {
        "configurable": {
            "thread_id": str(uuid4())
        }
    }

    result = graph.invoke(
        {
            "current_itinerary": itinerary.model_dump(),
            "user_change": "התחיל לרדת גשם."
        },
        config=config
    )

    assert result.get("__interrupt__")

    assert result["current_itinerary"] == (
        itinerary.model_dump()
    )

    return config, result


# Test 1: Approve

config, initial = start_test()

result = graph.invoke(
    Command(resume={"decision": "approve"}),
    config=config
)

assert result["status"] == "applied"

assert result["current_itinerary"] == (
    initial["proposed_itinerary"]
)

assert graph.get_state(config).next == ()

print("TEST 1 PASSED - Approval")


# Test 2: Reject

config, initial = start_test()

result = graph.invoke(
    Command(resume={"decision": "reject"}),
    config=config
)

assert result["status"] == "rejected"

assert result["current_itinerary"] == (
    itinerary.model_dump()
)

assert graph.get_state(config).next == ()

print("TEST 2 PASSED - Rejection")


# Test 3: Request revision

config, initial = start_test()

result = graph.invoke(
    Command(resume={
        "decision": "revise",
        "feedback": "אני מעדיפה מוזיאון."
    }),
    config=config
)

assert result.get("__interrupt__")

assert result["status"] == "valid_proposal"

assert result["current_itinerary"] == (
    itinerary.model_dump()
)

assert result["proposed_itinerary"] != (
    initial["proposed_itinerary"]
)

assert result["proposal"]["changes"][0][
    "replacement_attraction_id"
] == "A007"

revised_itinerary = result["proposed_itinerary"]

# Approve the revised proposal

result = graph.invoke(
    Command(resume={"decision": "approve"}),
    config=config
)

assert result["status"] == "applied"

assert result["current_itinerary"] == (
    revised_itinerary
)

assert graph.get_state(config).next == ()

print("TEST 3 PASSED - Revision and approval")

print("\nALL 3 APPROVAL TESTS PASSED")
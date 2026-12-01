from uuid import uuid4

from models import (
    Activity,
    DayPlan,
    Itinerary,
    TripConstraints,
    ChangeAnalysis,
    ActivityChange,
    AdaptationProposal
)

from nodes import (
    load_attractions,
    find_alternatives,
    build_proposed_itinerary
)

from validators import validate_adaptation

from graph import graph, route_after_validation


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
                    name="ארוחת בוקר",
                    start_time="08:00",
                    end_time="09:00",
                    duration_minutes=60,
                    cost=100,
                    activity_type="indoor",
                    completed=True
                ),
                Activity(
                    id="activity_2",
                    name="גן לאומי ארבל",
                    start_time="10:00",
                    end_time="13:00",
                    duration_minutes=180,
                    cost=120,
                    activity_type="outdoor",
                    location="kinneret",
                    attraction_id="A002"
                )
            ]
        )
    ]
)


analysis = ChangeAnalysis(
    change_types=["weather"],
    target_day=1,
    affected_activity_ids=["activity_2"],
    requires_indoor=True,
    summary="גשם מחייב החלפת פעילות בחוץ."
)


proposal = AdaptationProposal(
    target_day=1,
    changes=[
        ActivityChange(
            activity_id="activity_2",
            action="replace",
            replacement_attraction_id="A001",
            new_start_time="10:00",
            reason="פעילות מקורה המתאימה לגשם."
        )
    ],
    explanation="החלפת הטיול בסדנת שוקולד."
)


# Test 1: Catalog

catalog = load_attractions()

assert len(catalog) == 20
assert len({item.id for item in catalog}) == 20
assert sum(item.is_indoor for item in catalog) == 9

print("TEST 1 PASSED - Catalog")


# Test 2: Indoor filtering

state = {
    "current_itinerary": itinerary.model_dump(),
    "change_analysis": analysis.model_dump()
}

result = find_alternatives(state)

assert len(result["alternatives"]) == 9
assert all(
    item["is_indoor"]
    for item in result["alternatives"]
)

print("TEST 2 PASSED - Indoor filtering")


# Test 3: Build and validate proposal

proposed = build_proposed_itinerary(
    itinerary,
    proposal
)

assert proposed.days[0].activities[0] == (
    itinerary.days[0].activities[0]
)

assert proposed.days[0].activities[1].name == (
    catalog[0].name
)

assert proposed.days[0].activities[1].cost == 220

assert itinerary.days[0].activities[1].name == (
    "גן לאומי ארבל"
)

validation = validate_adaptation(
    itinerary,
    proposed,
    analysis,
    proposal,
    catalog
)

assert validation.is_valid, validation.errors

print("TEST 3 PASSED - Valid proposal")


# Test 4: Invalid proposal

invalid_proposal = proposal.model_copy(deep=True)

invalid_proposal.changes[0].replacement_attraction_id = (
    "A003"
)

invalid_itinerary = build_proposed_itinerary(
    itinerary,
    invalid_proposal
)

validation = validate_adaptation(
    itinerary,
    invalid_itinerary,
    analysis,
    invalid_proposal,
    catalog
)

assert not validation.is_valid

print("TEST 4 PASSED - Invalid proposal detected")


# Test 5: Retry limit

for count in [1, 2]:

    assert route_after_validation({
        "status": "invalid_proposal",
        "retry_count": count
    }) == "retry"

assert route_after_validation({
    "status": "invalid_proposal",
    "retry_count": 3
}) == "end"

assert route_after_validation({
    "status": "valid_proposal",
    "retry_count": 0
}) == "approval"

print("TEST 5 PASSED - Retry limit")


# Test 6: Full graph with AI

config = {
    "configurable": {
        "thread_id": str(uuid4())
    }
}

result = graph.invoke(
    {
        "current_itinerary": itinerary.model_dump(),
        "user_change": (
            "ביום הראשון התחיל לרדת גשם. "
            "צריך להחליף את הטיול בארבל "
            "בפעילות מקורה."
        )
    },
    config=config
)

print("\nGraph status:", result["status"])
print("Retry count:", result.get("retry_count", 0))
print("Errors:", result.get("validation_errors", []))

assert result["status"] == "valid_proposal", result
assert graph.get_state(config).next == (
    "human_approval",
)

assert result.get("__interrupt__")


assert result["current_itinerary"] == (
    itinerary.model_dump()
)

final_itinerary = Itinerary.model_validate(
    result["proposed_itinerary"]
)

assert final_itinerary.days[0].activities[0] == (
    itinerary.days[0].activities[0]
)

assert len(final_itinerary.days[0].activities) == 2

assert final_itinerary.days[0].activities[1].activity_type == (
    "indoor"
)

print("\nProposed itinerary:")

for day in final_itinerary.days:

    for activity in day.activities:

        print(
            activity.start_time,
            activity.end_time,
            activity.name,
            activity.cost
        )

print("\nTEST 6 PASSED - Full graph")

print("\nALL 6 TESTS PASSED")
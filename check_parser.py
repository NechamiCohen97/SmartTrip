from parser import parse_itinerary, normalize_itinerary
from models import (
    ExtractedActivity,
    ExtractedDayPlan,
    ExtractedItinerary,
)
from validators import validate_itinerary


# Test 1: Complete itinerary
print("\n--- TEST 1: Complete itinerary ---")

trip1 = parse_itinerary(
    """
    יום ראשון:
    ביקור בכנרת בשעה 09:00 למשך שעתיים.
    ארוחת צהריים בשעה 12:00 בעלות כוללת של 200 ש"ח.
    """
    ,
    "4 משתתפים, תקציב יומי 500 ש\"ח"
)

activities = trip1.days[0].activities

assert activities[0].start_time == "09:00"
assert activities[0].end_time == "11:00"
assert activities[0].duration_minutes == 120
assert activities[1].cost == 200
assert trip1.constraints.participants == 4
assert trip1.constraints.daily_budget == 500

print(trip1.model_dump_json(indent=2))
print("PASS")


# Test 2: Missing information
print("\n--- TEST 2: Missing information ---")

trip2 = parse_itinerary(
    """
    בבוקר ביקור בטבריה.
    בצהריים ארוחה במסעדה.
    בערב טיול בטיילת.
    """
)

activities = trip2.days[0].activities

assert len(activities) == 3
assert all(a.start_time is None for a in activities)
assert all(a.cost is None for a in activities)

print(trip2.model_dump_json(indent=2))
print("PASS")


# Test 3: Multiple days
print("\n--- TEST 3: Multiple days ---")

trip3 = parse_itinerary(
    """
    יום 1:
    ביקור בכנרת.
    טיול בטיילת בטבריה.

    יום 2:
    ביקור בראש פינה.
    טיול באגמון החולה.
    """
)

assert len(trip3.days) == 2
assert len(trip3.days[0].activities) == 2
assert len(trip3.days[1].activities) == 2

print(trip3.model_dump_json(indent=2))
print("PASS")


# Test 4: Overlapping activities
print("\n--- TEST 4: Overlapping activities ---")

extracted = ExtractedItinerary(
    days=[
        ExtractedDayPlan(
            day_number=1,
            activities=[
                ExtractedActivity(
                    name="Activity A",
                    start_time="09:00",
                    end_time="11:00",
                ),
                ExtractedActivity(
                    name="Activity B",
                    start_time="10:00",
                    end_time="12:00",
                ),
            ],
        )
    ]
)

trip4 = normalize_itinerary(extracted)
errors = validate_itinerary(trip4)

assert any("חפיפה" in error for error in errors)

print(errors)
print("PASS")


# Test 5: Empty input
print("\n--- TEST 5: Empty input ---")

try:
    parse_itinerary("")
except ValueError as error:
    print(error)
    print("PASS")
else:
    raise AssertionError("Empty input was accepted")


# Test 6: Invalid time
print("\n--- TEST 6: Invalid time ---")

extracted = ExtractedItinerary(
    days=[
        ExtractedDayPlan(
            day_number=1,
            activities=[
                ExtractedActivity(
                    name="Activity A",
                    start_time="25:00",
                )
            ],
        )
    ]
)

trip6 = normalize_itinerary(extracted)
errors = validate_itinerary(trip6)

assert any("שעת התחלה לא תקינה" in error for error in errors)

print(errors)
print("PASS")


print("\nALL 6 TESTS PASSED")
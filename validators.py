import re
from datetime import datetime, date

from models import (
    Activity,
    Attraction,
    Itinerary,
    ChangeAnalysis,
    AdaptationProposal,
    ValidationResult
)


EFFORT_LEVELS = {
    "low": 1,
    "medium": 2,
    "high": 3
}


# =========================
# Basic validation
# =========================

def is_valid_time(value: str) -> bool:
    if not re.fullmatch(r"\d{2}:\d{2}", value):
        return False

    try:
        datetime.strptime(value, "%H:%M")
        return True
    except ValueError:
        return False


def is_valid_date(value: str) -> bool:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False

    try:
        date.fromisoformat(value)
        return True
    except ValueError:
        return False


def time_to_minutes(value: str) -> int:
    hours, minutes = map(int, value.split(":"))
    return hours * 60 + minutes


def validate_itinerary(itinerary: Itinerary) -> list[str]:

    errors = []
    day_numbers = set()
    activity_ids = set()

    if not itinerary.days:
        return ["המסלול אינו מכיל ימי טיול."]

    for day in itinerary.days:

        label = f"יום {day.day_number}"

        if day.day_number in day_numbers:
            errors.append(f"{label}: מספר יום כפול.")

        day_numbers.add(day.day_number)

        if day.date and not is_valid_date(day.date):
            errors.append(f"{label}: תאריך לא תקין.")

        if not day.activities:
            errors.append(f"{label}: אין פעילויות.")

        intervals = []

        for activity in day.activities:

            name = activity.name

            if not name.strip():
                errors.append(f"{label}: שם פעילות חסר.")

            if activity.id in activity_ids:
                errors.append(f"{name}: מזהה כפול.")

            activity_ids.add(activity.id)

            start = activity.start_time
            end = activity.end_time

            if start is not None and not is_valid_time(start):
                errors.append(f"{name}: שעת התחלה לא תקינה.")
                continue

            if end is not None and not is_valid_time(end):
                errors.append(f"{name}: שעת סיום לא תקינה.")
                continue

            if start and end:

                start_minutes = time_to_minutes(start)
                end_minutes = time_to_minutes(end)

                if end_minutes <= start_minutes:
                    errors.append(f"{name}: טווח שעות לא תקין.")
                    continue

                duration = end_minutes - start_minutes

                if (
                    activity.duration_minutes is not None
                    and activity.duration_minutes != duration
                ):
                    errors.append(
                        f"{name}: משך הפעילות אינו תואם לשעות."
                    )

                intervals.append(
                    (start_minutes, end_minutes, name)
                )

        intervals.sort()

        for i, first in enumerate(intervals):

            for second in intervals[i + 1:]:

                if second[0] >= first[1]:
                    break

                errors.append(
                    f"{label}: חפיפה בין "
                    f"{first[2]} לבין {second[2]}."
                )

    return errors


# =========================
# Catalog lookup
# =========================

def find_catalog_attraction(
    activity: Activity,
    catalog: list[Attraction]
) -> Attraction | None:

    if activity.attraction_id is not None:
        return next(
            (
                item for item in catalog
                if item.id == activity.attraction_id
            ),
            None
        )

    return next(
        (
            item for item in catalog
            if item.name.strip().casefold()
            == activity.name.strip().casefold()
        ),
        None
    )


# =========================
# Budget validation
# =========================

def validate_budget(
    itinerary: Itinerary,
    analysis: ChangeAnalysis
) -> list[str]:

    errors = []

    daily_budget = (
        analysis.new_daily_budget
        if analysis.new_daily_budget is not None
        else itinerary.constraints.daily_budget
    )

    total_budget = (
        analysis.new_total_budget
        if analysis.new_total_budget is not None
        else itinerary.constraints.total_budget
    )

    def check_cost(activities, budget, label):

        if budget is None:
            return

        known_cost = sum(
            activity.cost
            for activity in activities
            if activity.cost is not None
        )

        if known_cost > budget:
            errors.append(f"חריגה מהתקציב {label}.")

        elif any(a.cost is None for a in activities):
            errors.append(
                f"לא ניתן לאמת את התקציב {label}: "
                "חסרים מחירים."
            )

    all_activities = []

    for day in itinerary.days:

        all_activities.extend(day.activities)

        if day.day_number == analysis.target_day:
            check_cost(
                day.activities,
                daily_budget,
                "היומי"
            )

    check_cost(
        all_activities,
        total_budget,
        "הכולל"
    )

    return errors


# =========================
# Opening hours validation
# =========================

def validate_opening_hours(
    activity: Activity,
    attraction: Attraction
) -> list[str]:

    if not activity.start_time or not activity.end_time:
        return [
            f"{activity.name}: חסרות שעות פעילות."
        ]

    times = [
        activity.start_time,
        activity.end_time,
        attraction.opening_time,
        attraction.closing_time
    ]

    if not all(is_valid_time(value) for value in times):
        return [f"{activity.name}: שעות לא תקינות."]

    start = time_to_minutes(activity.start_time)
    end = time_to_minutes(activity.end_time)

    opening = time_to_minutes(attraction.opening_time)
    closing = time_to_minutes(attraction.closing_time)

    if start < opening or end > closing:
        return [
            f"{activity.name}: מחוץ לשעות הפתיחה."
        ]

    return []


# =========================
# Adaptation validation
# =========================

def validate_adaptation(
    original: Itinerary,
    proposed: Itinerary,
    analysis: ChangeAnalysis,
    proposal: AdaptationProposal,
    catalog: list[Attraction]
) -> ValidationResult:

    result = ValidationResult()
    errors = result.errors
    warnings = result.warnings

    errors.extend(validate_itinerary(proposed))

    original_days = {
        day.day_number: day
        for day in original.days
    }

    proposed_days = {
        day.day_number: day
        for day in proposed.days
    }

    target = analysis.target_day

    if (
        target not in original_days
        or target not in proposed_days
        or proposal.target_day != target
    ):
        errors.append("יום הטיול המושפע אינו תקין.")
        return result

    if original_days.keys() != proposed_days.keys():
        errors.append("אין להוסיף או להסיר ימי טיול.")
        return result

    # Preserve unaffected days

    for number, day in original_days.items():

        if number != target and day != proposed_days[number]:
            errors.append(
                f"יום {number}: בוצע שינוי ביום שאינו מושפע."
            )

    original_day = original_days[target]
    proposed_day = proposed_days[target]

    if original_day.date != proposed_day.date:
        errors.append("אין לשנות את תאריך הטיול.")

    old_activities = {
        activity.id: activity
        for activity in original_day.activities
    }

    new_activities = {
        activity.id: activity
        for activity in proposed_day.activities
    }

    affected_ids = set(analysis.affected_activity_ids)
    closed_ids = set(analysis.closed_activity_ids)

    allowed_ids = affected_ids | closed_ids

    changed_ids = {
        change.activity_id
        for change in proposal.changes
    }

    if len(changed_ids) != len(proposal.changes):
        errors.append("הוצעו שינויים כפולים לאותה פעילות.")

    if not allowed_ids.issubset(old_activities):
        errors.append("ניתוח השינוי כולל פעילות לא מוכרת.")

    if not changed_ids.issubset(allowed_ids):
        errors.append("הוצע שינוי לפעילות שאינה מושפעת.")

    # Preserve completed and unchanged activities

    for activity_id, activity in old_activities.items():

        if activity.completed or activity_id not in changed_ids:

            if new_activities.get(activity_id) != activity:
                errors.append(
                    f"{activity.name}: בוצע שינוי אסור."
                )

        if activity.completed and activity_id in changed_ids:
            errors.append(
                f"{activity.name}: הפעילות כבר בוצעה."
            )

    if not new_activities.keys() <= old_activities.keys():
        errors.append("נוספה פעילות ללא מזהה מקורי מתאים.")

    # Validate proposed changes

    catalog_by_id = {
        item.id: item
        for item in catalog
    }

    closed_attraction_ids = set()

    for activity_id in closed_ids:

        old = old_activities.get(activity_id)

        if old is not None:

            attraction = find_catalog_attraction(old, catalog)

            if attraction is not None:
                closed_attraction_ids.add(attraction.id)

    for change in proposal.changes:

        old = old_activities.get(change.activity_id)
        new = new_activities.get(change.activity_id)

        if old is None:
            errors.append("פעילות מקורית אינה קיימת.")
            continue

        if change.action == "remove":

            if new is not None:
                errors.append(
                    f"{old.name}: הפעילות לא הוסרה."
                )

            continue

        if new is None:
            errors.append(
                f"{old.name}: הפעילות חסרה בהצעה."
            )
            continue

        if new.completed != old.completed:
            errors.append("אין לשנות סטטוס ביצוע.")

        if change.action == "replace":

            attraction = catalog_by_id.get(
                change.replacement_attraction_id
            )

            if attraction is None:
                errors.append("החלופה אינה קיימת במאגר.")
                continue

            participants = original.constraints.participants

            expected_cost = (
                attraction.price_per_person * participants
                if participants is not None
                else 0.0
                if attraction.price_per_person == 0
                else None
            )

            if (
                new.attraction_id != attraction.id
                or new.name != attraction.name
                or new.duration_minutes != attraction.duration_minutes
                or new.cost != expected_cost
                or new.location != attraction.region
                or new.activity_type
                != ("indoor" if attraction.is_indoor else "outdoor")
            ):
                errors.append(
                    "פרטי החלופה אינם תואמים למאגר."
                )

            if attraction.id in closed_attraction_ids:
                errors.append(
                    f"{attraction.name}: האטרקציה סגורה."
                )

        else:

            attraction = find_catalog_attraction(new, catalog)

            if change.activity_id in closed_ids:
                errors.append(
                    f"{old.name}: שינוי שעה אינו פותר סגירה."
                )

            if change.new_start_time is None:
                errors.append("חסרה שעת התחלה חדשה.")

            excluded = {"start_time", "end_time", "part_of_day"}

            if (
                new.model_dump(exclude=excluded)
                != old.model_dump(exclude=excluded)
            ):
                errors.append(
                    "שינוי שעה אינו מאפשר שינוי פרטי פעילות."
                )

        expected_start = (
            change.new_start_time
            if change.new_start_time is not None
            else old.start_time
        )

        if new.start_time != expected_start:
            errors.append(
                f"{new.name}: שעת ההתחלה אינה תואמת להצעה."
            )

        if attraction is not None:
            errors.extend(
                validate_opening_hours(new, attraction)
            )
        else:
            warnings.append(
                f"{new.name}: שעות הפתיחה אינן ידועות."
            )

    # Validate remaining activities

    for activity in proposed_day.activities:

        if activity.completed:
            continue

        attraction = find_catalog_attraction(
            activity, catalog
        )

        # Closure

        if activity.id in closed_ids:

            old = old_activities[activity.id]

            if (
                activity.name.strip().casefold()
                == old.name.strip().casefold()
            ):
                errors.append(
                    f"{activity.name}: פעילות שנסגרה לא הוחלפה."
                )

        if (
            attraction is not None
            and attraction.id in closed_attraction_ids
        ):
            errors.append(
                f"{activity.name}: האטרקציה סגורה."
            )

        # Weather

        if analysis.requires_indoor:

            activity_type = (
                "indoor" if attraction.is_indoor else "outdoor"
            ) if attraction is not None else activity.activity_type

            if activity_type != "indoor":
                errors.append(
                    f"{activity.name}: נדרשת פעילות מקורה."
                )

        # Fatigue

        if (
            analysis.max_effort_level is not None
            and activity.id in allowed_ids
        ):

            if attraction is None:
                errors.append(
                    f"{activity.name}: רמת המאמץ אינה ידועה."
                )

            elif (
                EFFORT_LEVELS[attraction.effort_level]
                > EFFORT_LEVELS[analysis.max_effort_level]
            ):
                errors.append(
                    f"{activity.name}: רמת מאמץ גבוהה מהמותר."
                )

    # Delay

    if analysis.delay_minutes is not None:

        affected = [
            activity
            for activity in original_day.activities
            if activity.id in affected_ids
            and not activity.completed
        ]

        if affected:

            first = affected[0]

            if first.start_time and is_valid_time(first.start_time):

                earliest = (
                    time_to_minutes(first.start_time)
                    + analysis.delay_minutes
                )

                for activity in proposed_day.activities:

                    if (
                        activity.id in affected_ids
                        and not activity.completed
                    ):

                        if (
                            not activity.start_time
                            or not is_valid_time(activity.start_time)
                            or time_to_minutes(activity.start_time)
                            < earliest
                        ):
                            errors.append(
                                f"{activity.name}: "
                                "הפעילות אינה מתאימה לעיכוב."
                            )

            else:
                errors.append(
                    "חסרה שעת התחלה לבדיקת העיכוב."
                )

    # Budget

    errors.extend(
        validate_budget(proposed, analysis)
    )

    result.errors = list(dict.fromkeys(errors))
    result.warnings = list(dict.fromkeys(warnings))

    return result
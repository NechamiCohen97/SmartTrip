import re
from datetime import datetime, date

from models import Itinerary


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

    if not itinerary.days:
        errors.append("המסלול אינו מכיל ימי טיול.")
        return errors

    day_numbers = set()
    activity_ids = set()

    for day in itinerary.days:
        day_label = f"יום {day.day_number}"

        if day.day_number in day_numbers:
            errors.append(f"{day_label}: מספר יום כפול.")

        day_numbers.add(day.day_number)

        if day.date is not None and not is_valid_date(day.date):
            errors.append(f"{day_label}: תאריך לא תקין.")

        if not day.activities:
            errors.append(f"{day_label}: אין פעילויות.")

        intervals = []

        for activity in day.activities:
            label = f"{day_label}, {activity.name}"

            if not activity.name.strip():
                errors.append(f"{day_label}: שם פעילות חסר.")

            if activity.id in activity_ids:
                errors.append(f"{label}: מזהה פעילות כפול.")

            activity_ids.add(activity.id)

            start = activity.start_time
            end = activity.end_time

            start_valid = start is not None and is_valid_time(start)
            end_valid = end is not None and is_valid_time(end)

            if start is not None and not start_valid:
                errors.append(f"{label}: שעת התחלה לא תקינה.")

            if end is not None and not end_valid:
                errors.append(f"{label}: שעת סיום לא תקינה.")

            if start_valid and end_valid:
                start_minutes = time_to_minutes(start)
                end_minutes = time_to_minutes(end)

                if end_minutes <= start_minutes:
                    errors.append(
                        f"{label}: שעת הסיום חייבת להיות "
                        "מאוחרת משעת ההתחלה."
                    )
                    continue

                actual_duration = end_minutes - start_minutes

                if (
                    activity.duration_minutes is not None
                    and activity.duration_minutes != actual_duration
                ):
                    errors.append(
                        f"{label}: משך הפעילות אינו תואם לשעות."
                    )

                intervals.append(
                    (start_minutes, end_minutes, activity.name)
                )

        intervals.sort(key=lambda item: item[0])

        for i in range(len(intervals)):
            for j in range(i + 1, len(intervals)):
                first = intervals[i]
                second = intervals[j]

                if second[0] >= first[1]:
                    break

                errors.append(
                    f"{day_label}: קיימת חפיפה בין "
                    f"{first[2]} לבין {second[2]}."
                )

    return errors
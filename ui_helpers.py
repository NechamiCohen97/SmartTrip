from pathlib import Path
from html import escape
from base64 import b64encode

import streamlit as st

from models import Itinerary, Activity


# =========================
# Local icons
# =========================

ICONS = {
    "map": (
        '<path d="m3 6 6-3 6 3 6-3v15'
        'l-6 3-6-3-6 3zM9 3v15M15 6v15"/>'
    ),
    "calendar": (
        '<rect x="3" y="5" width="18" height="16" rx="2"/>'
        '<path d="M7 3v4M17 3v4M3 10h18"/>'
    ),
    "users": (
        '<circle cx="9" cy="7" r="3"/>'
        '<path d="M2 21v-3a7 7 0 0 1 14 0v3'
        'M17 4a3 3 0 0 1 0 6M18 14a5 5 0 0 1 4 5"/>'
    ),
    "wallet": (
        '<rect x="3" y="5" width="18" height="15" rx="3"/>'
        '<path d="M21 10h-6v5h6"/>'
    ),
    "clock": (
        '<circle cx="12" cy="12" r="9"/>'
        '<path d="M12 7v5l3 2"/>'
    ),
    "home": (
        '<path d="m3 10 9-7 9 7v11H3z'
        'M9 21v-8h6v8"/>'
    ),
    "tree": (
        '<path d="m12 3-6 8h3l-5 6h16l-5-6h3z'
        'M12 17v4"/>'
    ),
    "pin": (
        '<path d="M20 10c0 6-8 11-8 11S4 16 4 10'
        'a8 8 0 1 1 16 0z"/>'
        '<circle cx="12" cy="10" r="3"/>'
    ),
    "check": (
        '<path d="m5 12 4 4L19 6"/>'
    ),
    "activity": (
        '<rect x="4" y="4" width="16" height="16" rx="3"/>'
        '<path d="M8 9h8M8 13h8M8 17h5"/>'
    ),
    "route": (
        '<circle cx="5" cy="5" r="2"/>'
        '<circle cx="19" cy="19" r="2"/>'
        '<path d="M7 5h9a4 4 0 0 1 0 8H8'
        'a3 3 0 0 0 0 6h9"/>'
    ),
    "difference": (
        '<path d="M4 8h16m-4-4 4 4-4 4'
        'M20 16H4m4-4-4 4 4 4"/>'
    ),
    "remove": (
        '<path d="M5 12h14"/>'
    )
}


def icon(name, css_class="line-icon", color="#254E63"):

    content = ICONS.get(name, ICONS["activity"])

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.7" '
        'stroke-linecap="round" '
        'stroke-linejoin="round">'
        f'{content}</svg>'
    )

    encoded = b64encode(
        svg.encode("utf-8")
    ).decode("ascii")

    return (
        f'<img class="{css_class}" '
        f'src="data:image/svg+xml;base64,{encoded}" '
        'alt="" aria-hidden="true">'
    )


def icon_label(icon_name, value, ltr=False):

    safe_value = escape(str(value))

    if ltr:
        safe_value = (
            f'<bdi class="ltr-value" dir="ltr">'
            f'{safe_value}</bdi>'
        )

    return (
        '<span class="icon-label">'
        f'{icon(icon_name)}'
        f'{safe_value}'
        '</span>'
    )


# =========================
# General layout
# =========================

def load_css():

    root = Path(__file__).parent

    css = (
        root / "styles.css"
    ).read_text(encoding="utf-8")

    font_path = (
        root
        / "fonts"
        / "Heebo-VariableFont_wght.ttf"
    )

    font_css = ""

    if font_path.exists():

        encoded_font = b64encode(
            font_path.read_bytes()
        ).decode("ascii")

        font_css = f"""
        @font-face {{
            font-family: "Heebo";
            src: url(
                "data:font/ttf;base64,{encoded_font}"
            ) format("truetype");
            font-weight: 100 900;
            font-style: normal;
            font-display: swap;
        }}
        """

    st.markdown(
        f"<style>{font_css}{css}</style>",
        unsafe_allow_html=True
    )


def render_header():

    st.markdown(
        f"""
        <div class="smarttrip-header">
            {icon("map", "header-icon", "#FFFFFF")}
            <div>
                <h1>SmartTrip</h1>
                <p>הטיול שלך, גם כשהתוכניות משתנות</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def render_footer():

    st.markdown(
        """
        <div class="smarttrip-footer">
            SmartTrip · Adaptive Travel Agent
        </div>
        """,
        unsafe_allow_html=True
    )


# =========================
# Formatting
# =========================

def format_cost(cost):

    if cost is None:
        return "עלות לא ידועה"

    return f"{cost:,.0f} ₪"


def format_time(activity: Activity):

    if activity.start_time and activity.end_time:
        return (
            f"{activity.start_time}–"
            f"{activity.end_time}"
        )

    if activity.start_time:
        return activity.start_time

    if activity.end_time:
        return f"עד {activity.end_time}"

    if activity.part_of_day:
        return {
            "morning": "בוקר",
            "noon": "צהריים",
            "afternoon": "אחר הצהריים",
            "evening": "ערב",
            "night": "לילה"
        }.get(activity.part_of_day.lower(), activity.part_of_day)

    return "ללא שעה מוגדרת"


def format_activity_type(activity: Activity):

    labels = {
        "indoor": "פעילות מקורה",
        "outdoor": "פעילות בחוץ",
        "unknown": "סוג פעילות לא ידוע"
    }

    return labels[activity.activity_type]


# =========================
# Metric cards
# =========================

def metric_card(label, value, icon_name, ltr=False):

    safe_value = escape(str(value))

    if ltr:
        safe_value = (
            f'<bdi class="ltr-value" dir="ltr">'
            f'{safe_value}</bdi>'
        )

    return (
        '<div class="metric-card">'
        f'{icon(icon_name)}'
        f'<div class="metric-label">{escape(label)}</div>'
        f'<div class="metric-value">{safe_value}</div>'
        '</div>'
    )


def render_metrics(cards):

    st.markdown(
        '<div class="metrics-grid">'
        + "".join(cards)
        + '</div>',
        unsafe_allow_html=True
    )


# =========================
# Trip summary
# =========================

def render_trip_summary(itinerary: Itinerary):

    constraints = itinerary.constraints

    st.subheader(
        itinerary.destination or "הטיול שלי"
    )

    participants = (
        constraints.participants
        if constraints.participants is not None
        else "לא הוגדר"
    )

    daily_budget = (
        format_cost(constraints.daily_budget)
        if constraints.daily_budget is not None
        else "לא הוגדר"
    )

    render_metrics([
        metric_card(
            "ימי טיול",
            len(itinerary.days),
            "calendar"
        ),
        metric_card(
            "משתתפים",
            participants,
            "users"
        ),
        metric_card(
            "תקציב יומי",
            daily_budget,
            "wallet",
            ltr=constraints.daily_budget is not None
        )
    ])

    if constraints.total_budget is not None:

        st.markdown(
            '<div class="activity-details">'
            'תקציב כולל: '
            f'{icon_label("wallet", format_cost(constraints.total_budget), True)}'
            '</div>',
            unsafe_allow_html=True
        )

    if constraints.preferences:

        st.caption(
            "העדפות: "
            + ", ".join(constraints.preferences)
        )

    activities = [
        activity
        for day in itinerary.days
        for activity in day.activities
    ]

    total = len(activities)

    completed = sum(
        activity.completed
        for activity in activities
    )

    percent = round(
        completed / total * 100
    ) if total else 0

    st.markdown(
        f"""
        <div class="progress-section">
            <div class="progress-label">
                <span>התקדמות בטיול</span>
                <span>
                    {completed} מתוך {total} פעילויות
                    · {percent}%
                </span>
            </div>
            <div class="progress-track"
                 role="progressbar"
                 aria-valuemin="0"
                 aria-valuemax="100"
                 aria-valuenow="{percent}"
                 aria-label="התקדמות בטיול">
                <div class="progress-fill"
                     style="width:{percent}%">
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


# =========================
# Activity display
# =========================

def activity_html(activity: Activity):

    name_class = "activity-name"

    if activity.completed:
        name_class += " activity-completed"

    activity_icon = {
        "indoor": "home",
        "outdoor": "tree",
        "unknown": "activity"
    }[activity.activity_type]

    if activity.completed:
        activity_icon = "check"

    details = [
        icon_label(
            "clock",
            format_time(activity),
            ltr=bool(activity.start_time)
        ),
        icon_label(
            "wallet",
            format_cost(activity.cost),
            ltr=activity.cost is not None
        )
    ]

    if activity.activity_type != "unknown":
        details.append(
            icon_label(
                "home" if activity.activity_type == "indoor" else "tree",
                format_activity_type(activity)
            )
        )

    if activity.location:

        regions = {
            "kinneret": "טבריה והכנרת",
            "lower_galilee": "הגליל התחתון",
            "upper_galilee": "הגליל העליון"
        }

        location = regions.get(
            activity.location,
            activity.location
        )

        details.append(
            icon_label("pin", location)
        )

    return (
        '<div class="activity-row">'
        '<div class="activity-icon">'
        f'{icon(activity_icon)}'
        '</div>'
        '<div class="activity-content">'
        f'<div class="{name_class}">'
        f'{escape(activity.name)}'
        '</div>'
        '<div class="activity-details">'
        + "".join(details)
        + '</div></div></div>'
    )


def render_activity(
    activity: Activity,
    editable: bool = False,
    key_prefix: str = "trip"
):

    st.markdown(
        activity_html(activity),
        unsafe_allow_html=True
    )

    if editable:

        activity.completed = st.checkbox(
            "הפעילות הושלמה",
            value=activity.completed,
            key=f"{key_prefix}_{activity.id}"
        )

    elif activity.completed:

        st.caption("הפעילות הושלמה")


# =========================
# Itinerary display
# =========================

def render_itinerary(
    itinerary: Itinerary,
    editable: bool = False,
    key_prefix: str = "trip"
) -> Itinerary:

    for day in itinerary.days:

        with st.container(
            border=True,
            key=f"day_{key_prefix}_{day.day_number}"
        ):

            heading = f"יום {day.day_number}"

            if day.date:
                heading += f" | {day.date}"

            st.markdown(
                '<div class="day-heading">'
                f'{icon("calendar")}'
                f'{escape(heading)}'
                '</div>',
                unsafe_allow_html=True
            )

            for index, activity in enumerate(
                day.activities
            ):

                render_activity(
                    activity,
                    editable=editable,
                    key_prefix=key_prefix
                )

                if index < len(day.activities) - 1:

                    st.markdown(
                        '<hr class="activity-divider">',
                        unsafe_allow_html=True
                    )

            known_cost = sum(
                activity.cost
                for activity in day.activities
                if activity.cost is not None
            )

            unknown_cost = any(
                activity.cost is None
                for activity in day.activities
            )

            cost_label = (
                "עלות ידועה ליום (חלקית)"
                if unknown_cost
                else "עלות ליום"
            )

            st.markdown(
                f"""
                <div class="day-cost">
                    <span class="icon-label">
                        {icon("wallet")}
                        {cost_label}
                    </span>
                    <strong>
                        <bdi class="ltr-value" dir="ltr">
                            {format_cost(known_cost)}
                        </bdi>
                    </strong>
                </div>
                """,
                unsafe_allow_html=True
            )

    return itinerary


# =========================
# Proposal comparison
# =========================

def render_proposal(result: dict):

    original = Itinerary.model_validate(
        result["current_itinerary"]
    )

    proposed = Itinerary.model_validate(
        result["proposed_itinerary"]
    )

    proposal = result["proposal"]

    target_day = proposal["target_day"]

    st.subheader("הצעה להתאמת המסלול")

    st.info(proposal["explanation"])

    original_day = next(
        day for day in original.days
        if day.day_number == target_day
    )

    proposed_day = next(
        day for day in proposed.days
        if day.day_number == target_day
    )

    st.markdown(f"**השינויים ביום {target_day}**")

    original_activities = {
        activity.id: activity
        for activity in original_day.activities
    }

    proposed_activities = {
        activity.id: activity
        for activity in proposed_day.activities
    }

    action_labels = {
        "replace": "החלפת פעילות",
        "reschedule": "שינוי שעה",
        "remove": "הסרת פעילות"
    }

    for change in proposal["changes"]:

        activity_id = change["activity_id"]

        before = original_activities.get(
            activity_id
        )

        after = proposed_activities.get(
            activity_id
        )

        before_html = (
            activity_html(before)
            if before else ""
        )

        after_html = (
            activity_html(after)
            if after
            else icon_label(
                "remove",
                "הפעילות תוסר מהמסלול"
            )
        )

        with st.container(border=True):

            st.markdown(
                f'**{action_labels[change["action"]]}**'
            )

            st.markdown(
                '<div class="comparison-grid">'
                '<div class="original-activity">'
                '<div class="comparison-title">'
                f'{icon("activity")}'
                'פעילות מקורית'
                '</div>'
                f'{before_html}'
                '</div>'
                '<div class="proposed-activity">'
                '<div class="comparison-title">'
                f'{icon("route")}'
                'פעילות מוצעת'
                '</div>'
                f'{after_html}'
                '</div>'
                '</div>'
                '<div class="change-reason">'
                f'{escape(change["reason"])}'
                '</div>',
                unsafe_allow_html=True
            )

    # Cost comparison

    before_costs = [
        activity.cost
        for activity in original_day.activities
    ]

    after_costs = [
        activity.cost
        for activity in proposed_day.activities
    ]

    if (
        all(cost is not None for cost in before_costs)
        and
        all(cost is not None for cost in after_costs)
    ):

        original_cost = sum(before_costs)
        proposed_cost = sum(after_costs)

        difference = proposed_cost - original_cost

        render_metrics([
            metric_card(
                "עלות מקורית ליום",
                format_cost(original_cost),
                "wallet",
                ltr=True
            ),
            metric_card(
                "עלות מוצעת ליום",
                format_cost(proposed_cost),
                "wallet",
                ltr=True
            ),
            metric_card(
                "הפרש בעלות",
                f"{difference:+,.0f} ₪",
                "difference",
                ltr=True
            )
        ])

    else:

        st.caption(
            "לא ניתן לחשב את הפרש העלויות המלא, "
            "משום שחלק מהעלויות אינן ידועות."
        )

    # Budget changes

    analysis = result["change_analysis"]

    if analysis.get("new_daily_budget") is not None:

        st.info(
            "תקציב יומי מוצע: "
            + format_cost(
                analysis["new_daily_budget"]
            )
        )

    if analysis.get("new_total_budget") is not None:

        st.info(
            "תקציב כולל מוצע: "
            + format_cost(
                analysis["new_total_budget"]
            )
        )

    # Validation warnings

    for warning in result.get(
        "validation_warnings", []
    ):

        st.warning(warning)

    with st.expander("הצגת המסלול המוצע המלא"):

        render_itinerary(
            proposed,
            editable=False,
            key_prefix="proposal"
        )

    st.caption(
        "המסלול הנוכחי יתעדכן רק לאחר אישור ההצעה."
    )
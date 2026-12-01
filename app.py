from uuid import uuid4

import streamlit as st

from langgraph.types import Command

from models import Itinerary
from parser import parse_itinerary
from graph import build_graph

from ui_helpers import (
    load_css,
    render_header,
    render_footer,
    render_trip_summary,
    render_itinerary,
    render_proposal
)


# =========================
# Page configuration
# =========================

st.set_page_config(
    page_title="SmartTrip",
    page_icon=":material/map:",
    layout="centered"
)

load_css()


# =========================
# Session state
# =========================

def initialize_state():

    defaults = {
        "ui_stage": "input",
        "current_itinerary": None,
        "parsed_itinerary": None,
        "graph_result": None,
        "graph_config": None,
        "notice": None,
        "widget_version": 0,
        "pending_change": ""
    }

    for key, value in defaults.items():

        if key not in st.session_state:
            st.session_state[key] = value

    if "agent_graph" not in st.session_state:
        st.session_state.agent_graph = build_graph()


def reset_trip():

    st.session_state.ui_stage = "input"
    st.session_state.current_itinerary = None
    st.session_state.parsed_itinerary = None
    st.session_state.graph_result = None
    st.session_state.graph_config = None
    st.session_state.notice = None
    st.session_state.pending_change = ""

    st.session_state.widget_version += 1

    st.session_state.agent_graph = build_graph()


# =========================
# Graph result handling
# =========================

def handle_graph_result(result):

    st.session_state.graph_result = result

    status = result.get("status")

    if result.get("__interrupt__"):

        st.session_state.ui_stage = "approval"

    elif status == "applied":

        st.session_state.current_itinerary = (
            result["current_itinerary"]
        )

        st.session_state.widget_version += 1

        st.session_state.pending_change = ""

        st.session_state.notice = (
            "success",
            "המסלול עודכן בהצלחה."
        )

        st.session_state.ui_stage = "trip"

    elif status == "rejected":

        st.session_state.pending_change = ""

        st.session_state.notice = (
            "info",
            "ההצעה נדחתה. המסלול המקורי נשמר."
        )

        st.session_state.ui_stage = "trip"

    elif status == "needs_information":

        st.session_state.ui_stage = "clarification"

    else:

        st.session_state.notice = (
            "warning",
            "לא נמצאה הצעה תקינה. "
            "המסלול המקורי נשמר."
        )

        st.session_state.ui_stage = "trip"


# =========================
# Graph execution
# =========================

def start_adaptation(user_change):

    st.session_state.pending_change = user_change

    config = {
        "configurable": {
            "thread_id": str(uuid4())
        }
    }

    st.session_state.graph_config = config

    try:

        with st.spinner("מתאימים את מסלול הטיול..."):

            result = st.session_state.agent_graph.invoke(
                {
                    "current_itinerary":
                        st.session_state.current_itinerary,

                    "user_change": user_change
                },
                config=config
            )

        handle_graph_result(result)

    except Exception:

        st.session_state.notice = (
            "error",
            "אירעה שגיאה בהתאמת המסלול. "
            "המסלול המקורי נשמר."
        )

        st.session_state.ui_stage = "trip"

    st.rerun()


def resume_adaptation(decision, feedback=""):

    try:

        with st.spinner("מעבדים את החלטתך..."):

            result = st.session_state.agent_graph.invoke(
                Command(
                    resume={
                        "decision": decision,
                        "feedback": feedback
                    }
                ),
                config=st.session_state.graph_config
            )

        handle_graph_result(result)

    except Exception:

        st.session_state.notice = (
            "error",
            "אירעה שגיאה בעיבוד ההחלטה. "
            "המסלול המקורי נשמר."
        )

        st.session_state.ui_stage = "trip"

    st.rerun()


# =========================
# Notifications
# =========================

def render_notice():

    notice = st.session_state.notice

    if notice is None:
        return

    notice_type, message = notice

    if notice_type == "success":
        st.success(message)

    elif notice_type == "warning":
        st.warning(message)

    elif notice_type == "error":
        st.error(message)

    else:
        st.info(message)

    st.session_state.notice = None


# =========================
# Screen 1: Itinerary input
# =========================

def render_input_screen():

    st.subheader("הזנת מסלול הטיול")

    st.write(
        "הדביקי את מסלול הטיול הקיים שלך. "
        "המערכת תארגן אותו לפי ימים ופעילויות."
    )


    with st.form("itinerary_form"):

        itinerary_text = st.text_area(
            "מסלול הטיול",
            height=220,
            placeholder=(
                "יום ראשון:\n"
                "08:00 ארוחת בוקר\n"
                "10:00 טיול בארבל\n\n"
                "יום שני:\n"
                "09:00 אגמון החולה"
            )
        )

        additional_details = st.text_area(
            "פרטים נוספים והעדפות (לא חובה)",
            height=100,
            placeholder=(
                "4 משתתפים, תקציב יומי 500 ₪, "
                "העדפה לפעילויות בטבע"
            )
        )

        submitted = st.form_submit_button(
            "קליטת המסלול",
            icon=":material/list_alt:",
            type="primary",
            use_container_width=True
        )

    if submitted:

        if not itinerary_text.strip():

            st.warning("יש להזין מסלול טיול.")

            return

        try:

            with st.spinner("מארגנים את מסלול הטיול..."):

                itinerary = parse_itinerary(
                    itinerary_text,
                    additional_details
                )

            st.session_state.parsed_itinerary = (
                itinerary.model_dump()
            )

            st.session_state.ui_stage = "preview"

            st.rerun()

        except ValueError as error:

            st.error(str(error))

        except Exception:

            st.error("לא הצלחנו לקלוט את המסלול. נסי שוב בעוד רגע.")

    st.caption(
        "המערכת אינה משלימה פרטים שלא הוזנו."
    )


# =========================
# Screen 2: Initial approval
# =========================

def render_preview_screen():

    itinerary = Itinerary.model_validate(
        st.session_state.parsed_itinerary
    )

    st.subheader("המסלול שנקלט")

    st.info(
        "בדקי שהמסלול תואם לתוכנית שלך "
        "לפני תחילת השימוש."
    )

    render_trip_summary(itinerary)

    render_itinerary(
        itinerary,
        editable=False
    )

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "אישור המסלול",
            icon=":material/check:",
            type="primary",
            use_container_width=True
        ):

            st.session_state.current_itinerary = (
                itinerary.model_dump()
            )

            st.session_state.parsed_itinerary = None

            st.session_state.ui_stage = "trip"

            st.rerun()

    with col2:

        if st.button(
            "חזרה להזנה",
            icon=":material/arrow_forward:",
            use_container_width=True
        ):

            st.session_state.ui_stage = "input"

            st.rerun()


# =========================
# Screen 3: Current trip
# =========================

def render_trip_screen():

    itinerary = Itinerary.model_validate(
        st.session_state.current_itinerary
    )

    render_trip_summary(itinerary)

    updated_itinerary = render_itinerary(
        itinerary,
        editable=True,
        key_prefix=(
            f"trip_{st.session_state.widget_version}"
        )
    )

    updated_data = updated_itinerary.model_dump()

    if updated_data != st.session_state.current_itinerary:

        st.session_state.current_itinerary = updated_data

        st.rerun()

    with st.container(border=True):

        st.subheader("משהו השתנה בתוכנית?")

        st.write(
            "מזג אוויר, עיכוב, אתר שנסגר "
            "או שינוי בתקציב? ספרי לנו מה קרה."
        )

        with st.form("change_form", border=False):

            user_change = st.text_area(
                "תיאור השינוי",
                height=110,
                placeholder=(
                    "התחיל לרדת גשם ביום הראשון "
                    "ואנחנו מחפשים פעילות מקורה."
                )
            )

            submitted = st.form_submit_button(
                "התאמת המסלול",
                icon=":material/route:",
                type="primary",
                use_container_width=True
            )

        if submitted:

            if user_change.strip():

                start_adaptation(user_change.strip())

            else:

                st.warning("יש לתאר את השינוי.")

    with st.expander("התחלת טיול חדש"):

        st.warning(
            "פעולה זו תמחק את המסלול הנוכחי."
        )

        if st.button("איפוס המסלול", icon=":material/refresh:"):

            reset_trip()

            st.rerun()


# =========================
# Screen 4: Clarification
# =========================

def render_clarification_screen():

    result = st.session_state.graph_result

    analysis = result["change_analysis"]

    st.subheader("נדרש מידע נוסף")

    st.info(analysis["summary"])

    for question in analysis.get(
        "missing_information", []
    ):

        st.write("• " + question)

    with st.form("clarification_form"):

        clarification = st.text_area(
            "השלמת הפרטים החסרים"
        )

        submitted = st.form_submit_button(
            "המשך התאמת המסלול",
            icon=":material/arrow_back:",
            type="primary",
            use_container_width=True
        )

    if submitted:

        if clarification.strip():

            full_change = (
                st.session_state.pending_change
                + "\nמידע נוסף: "
                + clarification.strip()
            )

            start_adaptation(full_change)

        else:

            st.warning("יש להשלים את הפרטים.")

    if st.button("ביטול וחזרה למסלול", icon=":material/close:"):

        st.session_state.pending_change = ""

        st.session_state.ui_stage = "trip"

        st.rerun()


# =========================
# Screen 5: Human approval
# =========================

def render_approval_screen():

    result = st.session_state.graph_result

    render_proposal(result)

    col1, col2 = st.columns(2)

    with col1:

        if st.button(
            "אישור ההצעה",
            icon=":material/check:",
            type="primary",
            use_container_width=True
        ):

            resume_adaptation("approve")

    with col2:

        if st.button(
            "דחיית ההצעה",
            icon=":material/close:",
            use_container_width=True
        ):

            resume_adaptation("reject")

    with st.expander("בקשת תיקון להצעה"):

        with st.form("revision_form", border=False):

            feedback = st.text_area(
                "מה תרצי לשנות בהצעה?",
                placeholder=(
                    "למשל: אני מעדיפה "
                    "פעילות זולה יותר."
                )
            )

            submitted = st.form_submit_button(
                "שליחת בקשת תיקון",
                icon=":material/edit:",
                use_container_width=True
            )

        if submitted:

            if feedback.strip():

                resume_adaptation(
                    "revise",
                    feedback.strip()
                )

            else:

                st.warning(
                    "יש לתאר את התיקון המבוקש."
                )


# =========================
# Main application
# =========================

initialize_state()

render_header()

render_notice()

stage = st.session_state.ui_stage

if stage == "input":

    render_input_screen()

elif stage == "preview":

    render_preview_screen()

elif stage == "trip":

    render_trip_screen()

elif stage == "clarification":

    render_clarification_screen()

elif stage == "approval":

    render_approval_screen()

render_footer()
from __future__ import annotations

import os

import httpx
import streamlit as st


PLATFORM_API_URL = os.getenv("PLATFORM_API_URL", "http://api:8000").rstrip("/")
LOCAL_USERS = ["local_builder", "local_reviewer", "local_readonly"]


def api_get(path: str) -> dict[str, object] | None:
    try:
        response = httpx.get(f"{PLATFORM_API_URL}{path}", timeout=10.0)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        st.error(f"GET {path} failed: {exc}")
        return None


def api_post(path: str, payload: dict[str, object]) -> dict[str, object] | None:
    try:
        response = httpx.post(f"{PLATFORM_API_URL}{path}", json=payload, timeout=60.0)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        st.error(f"POST {path} failed: {exc}")
        return None


def refresh_run() -> dict[str, object] | None:
    run_id = st.session_state.get("run_id")
    if not run_id:
        return None
    run = api_get(f"/runs/{run_id}")
    if run is not None:
        st.session_state["run"] = run
    return run


def current_messages(run: dict[str, object] | None) -> list[dict[str, object]]:
    if not run:
        return []
    messages = run.get("messages", [])
    if isinstance(messages, list):
        return [message for message in messages if isinstance(message, dict)]
    return []


def assistant_messages(run: dict[str, object] | None) -> list[dict[str, object]]:
    return [message for message in current_messages(run) if message.get("role") == "assistant"]


def message_label(message: dict[str, object]) -> str:
    message_id = str(message.get("message_id", "message"))
    content = str(message.get("content_redacted", ""))
    return f"{message_id}: {content[:80]}"


def render_chat(run: dict[str, object] | None) -> None:
    for message in current_messages(run):
        role = str(message.get("role", "assistant"))
        content = str(message.get("content_redacted", ""))
        with st.chat_message(role):
            st.write(content)
            if message.get("message_id"):
                st.caption(str(message["message_id"]))


def render_tool_calls(run: dict[str, object] | None) -> None:
    if not run:
        return
    tool_calls = run.get("tool_calls", [])
    if isinstance(tool_calls, list) and tool_calls:
        with st.expander("Tool calls JSON", expanded=False):
            st.json(tool_calls)


def render_service_actions(run: dict[str, object] | None, reviewer_actor_id: str) -> None:
    if not run:
        return
    actions = run.get("service_actions", [])
    if not isinstance(actions, list) or not actions:
        return

    st.subheader("Proposed Actions")
    for action in actions:
        if not isinstance(action, dict):
            continue
        action_id = str(action.get("service_action_id", ""))
        status = str(action.get("status", "unknown"))
        with st.expander(f"{action_id or 'service action'} ({status})", expanded=status == "proposed"):
            st.json(action)
            reason = st.text_input("Decision reason", key=f"reason:{action_id}")
            col_confirm, col_reject = st.columns(2)
            if col_confirm.button("confirm_local_only", key=f"confirm:{action_id}", disabled=status != "proposed"):
                api_post(
                    f"/service-actions/{action_id}/decisions",
                    {
                        "reviewer_actor_id": reviewer_actor_id,
                        "decision": "confirm_local_only",
                        "reason": reason or None,
                    },
                )
                refresh_run()
                st.rerun()
            if col_reject.button("reject", key=f"reject:{action_id}", disabled=status != "proposed"):
                api_post(
                    f"/service-actions/{action_id}/decisions",
                    {
                        "reviewer_actor_id": reviewer_actor_id,
                        "decision": "reject",
                        "reason": reason or None,
                    },
                )
                refresh_run()
                st.rerun()


def render_feedback(run: dict[str, object] | None, actor_id: str) -> None:
    if not run:
        return

    messages = assistant_messages(run)
    st.subheader("Feedback")
    selected_message_id = None
    if messages:
        labels = [message_label(message) for message in messages]
        selected_label = st.selectbox("Assistant message", labels)
        selected_message = messages[labels.index(selected_label)]
        selected_message_id = str(selected_message.get("message_id"))
    else:
        st.caption("No assistant messages yet.")

    rating = st.selectbox("Rating", ["thumbs_up", "thumbs_down", "neutral"])
    comment = st.text_area("Comment")
    mark_now = st.checkbox("Mark as eval candidate")
    if st.button("Record feedback", disabled=not selected_message_id):
        result = api_post(
            f"/runs/{run['prototype_run_id']}/feedback",
            {
                "actor_id": actor_id,
                "message_id": selected_message_id,
                "rating": rating,
                "comment": comment or None,
                "is_eval_candidate": mark_now,
            },
        )
        if result is not None:
            st.success(f"Recorded feedback {result.get('feedback_event_id')}")
            refresh_run()

    feedback_events = run.get("feedback_events", [])
    if isinstance(feedback_events, list) and feedback_events:
        st.write("Feedback events")
        st.json(feedback_events)
        candidate_options = [
            str(event.get("feedback_event_id"))
            for event in feedback_events
            if isinstance(event, dict) and event.get("feedback_event_id")
        ]
        if candidate_options:
            feedback_event_id = st.selectbox("Feedback event", candidate_options)
            reason = st.text_input("Eval-candidate reason")
            if st.button("Mark eval candidate"):
                api_post(
                    f"/runs/{run['prototype_run_id']}/eval-candidates",
                    {
                        "actor_id": actor_id,
                        "feedback_event_id": feedback_event_id,
                        "reason": reason or None,
                    },
                )
                refresh_run()
                st.rerun()


st.set_page_config(page_title="Agentic Platform Chat Playground", layout="wide")
st.title("Agentic Platform Chat Playground")
st.caption(f"API: {PLATFORM_API_URL}")

health = api_get("/health")
if health:
    st.sidebar.success(f"API health: {health.get('status', 'unknown')}")

prototypes_response = api_get("/prototypes") or {}
prototypes = prototypes_response.get("prototypes", [])
prototype_names = [
    str(prototype.get("name"))
    for prototype in prototypes
    if isinstance(prototype, dict) and prototype.get("name")
]

with st.sidebar:
    st.header("Run")
    if not prototype_names:
        st.warning("No prototypes returned by /prototypes.")
    prototype_name = st.selectbox("Prototype", prototype_names or ["support_agent"])
    actor_id = st.selectbox("Local user", LOCAL_USERS)
    reviewer_actor_id = st.selectbox("Action reviewer", LOCAL_USERS, index=1)

    if st.button("Start new run"):
        created = api_post("/runs", {"prototype_name": prototype_name, "actor_id": actor_id})
        if created is not None:
            st.session_state["run_id"] = created.get("prototype_run_id")
            st.session_state["run"] = created
            refresh_run()
            st.rerun()

    run_id = st.text_input("Run ID", value=str(st.session_state.get("run_id", "")))
    if run_id and run_id != st.session_state.get("run_id"):
        st.session_state["run_id"] = run_id
        refresh_run()
    if st.button("Refresh run", disabled=not st.session_state.get("run_id")):
        refresh_run()
        st.rerun()

run = st.session_state.get("run")
if st.session_state.get("run_id") and not isinstance(run, dict):
    run = refresh_run()
if not isinstance(run, dict):
    run = None

left, right = st.columns([2, 1])
with left:
    if run:
        st.caption(
            f"Run {run.get('prototype_run_id')} · {run.get('status')} · {run.get('model_alias', 'model unknown')}"
        )
    render_chat(run)
    prompt = st.chat_input("Message the selected prototype")
    if prompt:
        if not st.session_state.get("run_id"):
            created = api_post("/runs", {"prototype_name": prototype_name, "actor_id": actor_id})
            if created is not None:
                st.session_state["run_id"] = created.get("prototype_run_id")
        run_id_for_message = st.session_state.get("run_id")
        if run_id_for_message:
            api_post(f"/runs/{run_id_for_message}/messages", {"message": prompt})
            refresh_run()
            st.rerun()
        else:
            st.error("Start a run before sending a message.")

with right:
    render_tool_calls(run)
    render_service_actions(run, reviewer_actor_id)
    render_feedback(run, actor_id)

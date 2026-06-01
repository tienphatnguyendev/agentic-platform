from __future__ import annotations

import os
from typing import Any

import httpx
import streamlit as st


API_URL = os.getenv("PLATFORM_API_URL", "http://api:8000")
LOCAL_USERS = ["local_builder", "local_reviewer", "local_readonly"]


def api_get(path: str, **params: object) -> dict[str, Any]:
    response = httpx.get(
        f"{API_URL}{path}",
        params={key: value for key, value in params.items() if value is not None},
        timeout=10.0,
    )
    response.raise_for_status()
    return response.json()


def api_post(path: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = httpx.post(f"{API_URL}{path}", json=payload, timeout=60.0)
    response.raise_for_status()
    return response.json()


def prototypes() -> list[dict[str, Any]]:
    try:
        return api_get("/prototypes").get("prototypes", [])
    except Exception as exc:
        st.warning(f"Prototype listing unavailable: {exc}")
        return []


def selected_prototype(prototype_rows: list[dict[str, Any]]) -> str | None:
    names = [row["name"] for row in prototype_rows]
    if not names:
        st.warning("No registered prototypes found. Register support_agent first.")
        return None
    return st.selectbox("Prototype", names)


st.set_page_config(page_title="Platform Engineer Console", layout="wide")
st.title("Platform Engineer Console")

try:
    health = api_get("/health")
except Exception as exc:
    health = {"status": "unavailable", "detail": str(exc)}

st.caption(f"Platform API: {health}")
prototype_rows = prototypes()
prototype_name = selected_prototype(prototype_rows)
actor_id = st.sidebar.selectbox("Local user", LOCAL_USERS)

chat_tab, runs_tab, evaluations_tab, dashboard_tab, evidence_tab = st.tabs(
    ["Chat", "Runs", "Evaluations", "Dashboard", "Evidence"]
)

with chat_tab:
    st.subheader("Chat")
    if prototype_name:
        message = st.chat_input("Send a governed test message")
        if message:
            run = api_post("/runs", {"prototype_name": prototype_name, "actor_id": actor_id})
            response = api_post(f"/runs/{run['prototype_run_id']}/messages", {"message": message})
            read_model = api_get(f"/runs/{run['prototype_run_id']}")
            st.write(response.get("assistant_message", ""))
            st.json(read_model)

with runs_tab:
    st.subheader("Runs")
    if prototype_name:
        limit = st.slider("Run rows", min_value=5, max_value=50, value=25, step=5)
        rows = api_get("/dashboard/runs", prototype_name=prototype_name, limit=limit).get("runs", [])
        st.dataframe(rows, use_container_width=True)

with evaluations_tab:
    st.subheader("Evaluations")
    if prototype_name:
        judge_mode = st.segmented_control("Judge mode", ["auto", "disabled", "enabled"], default="auto")
        include_candidates = st.checkbox("Include eval candidates", value=False)
        if st.button("Run Evaluation"):
            result = api_post(
                f"/evaluations/{prototype_name}/runs",
                {
                    "actor_id": actor_id,
                    "case_ids": None,
                    "include_eval_candidates": include_candidates,
                    "judge_mode": judge_mode,
                },
            )
            st.session_state["latest_evaluation_run_id"] = result["evaluation_run_id"]
            st.json(result)
        evaluation_run_id = st.text_input(
            "Evaluation run ID",
            value=st.session_state.get("latest_evaluation_run_id", ""),
        )
        if evaluation_run_id:
            st.json(api_get(f"/evaluations/{evaluation_run_id}"))

with dashboard_tab:
    st.subheader("Dashboard")
    if prototype_name:
        summary = api_get("/dashboard/summary", prototype_name=prototype_name)
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Runs", summary["usage"]["run_count"])
        c2.metric("Failures", summary["usage"]["failed_count"])
        c3.metric("Auth denials", summary["auth_denials"]["count"])
        c4.metric("Eval pass rate", summary["evaluations"].get("latest_pass_rate"))
        st.json(summary)
        st.dataframe(
            api_get("/dashboard/errors", prototype_name=prototype_name).get("errors", []),
            use_container_width=True,
        )

with evidence_tab:
    st.subheader("Evidence")
    run_id = st.text_input("Prototype run ID")
    evaluation_run_id = st.text_input("Evaluation run ID for evidence")
    if run_id:
        st.json(api_get(f"/runs/{run_id}"))
    if evaluation_run_id:
        st.json(api_get(f"/evaluations/{evaluation_run_id}"))
    st.caption(
        "Evidence chain: dashboard metric -> evaluation_run -> evaluation_item -> prototype_run -> "
        "messages/model/tool/action/feedback/audit -> MLflow/LiteLLM references."
    )

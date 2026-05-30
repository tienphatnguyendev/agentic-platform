from __future__ import annotations

import os

import httpx
import streamlit as st


API_URL = os.getenv("PLATFORM_API_URL", "http://api:8000")

st.set_page_config(page_title="Agentic Platform Testbench", layout="wide")
st.title("Agentic Platform Testbench")

try:
    response = httpx.get(f"{API_URL}/health", timeout=3.0)
    response.raise_for_status()
    health = response.json()
except Exception as exc:
    health = {"status": "unavailable", "detail": str(exc)}

st.subheader("Platform API")
st.json(health)

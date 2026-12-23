# streamlit/utils.py
"""Utility helpers for the Streamlit front‑end.
All HTTP calls go through this module so that the base URL can be
changed in one place.
"""
import os
import requests
from typing import Any, Dict

def _backend_url() -> str:
    """Read the backend URL from environment or Streamlit Cloud secrets."""
    value = os.getenv("STREAMLIT_BACKEND_URL", "")
    if not value:
        try:
            import streamlit as st
            value = st.secrets.get("STREAMLIT_BACKEND_URL", "")
        except Exception:
            value = ""
    return (value or "http://localhost:8000").rstrip("/")


BASE_URL = _backend_url()

def _post(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """POST JSON payload to FastAPI endpoint and return parsed JSON.
    Raises ``requests.HTTPError`` on failure.
    """
    url = f"{BASE_URL}{endpoint}"
    resp = requests.post(url, json=payload, timeout=30)
    resp.raise_for_status()
    return resp.json()

def _get(endpoint: str) -> Dict[str, Any]:
    """GET request – return parsed JSON.
    """
    url = f"{BASE_URL}{endpoint}"
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    return resp.json()

def health_check() -> Dict[str, Any]:
    return _get("/health")

def get_info() -> Dict[str, Any]:
    """Dataset summary used on the dashboard header.
    Endpoint defined in ``api/routers/info.py``.
    """
    return _get("/info")

def visualize_query(pipeline: str, query: str, top_k: int = 5) -> Dict[str, Any]:
    """Call the visualization endpoint for *pipeline* (flat or raptor).
    Returns the full AnswerResponse JSON (including ``diagram_md``).
    """
    endpoint = f"/visualize/{pipeline}"
    return _post(endpoint, {"query": query, "top_k": top_k})

def get_evaluation() -> Dict[str, Any]:
    """Fetch the evaluation JSON used on the Results page.
    Defined in ``api/routers/info.py`` under ``/evaluation``.
    """
    return _get("/info/evaluation")

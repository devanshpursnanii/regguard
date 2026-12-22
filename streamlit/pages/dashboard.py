"""RegGuard dashboard with source document previews."""

import base64
from pathlib import Path

import streamlit as st
import utils as su
from streamlit_pdf_viewer import pdf_viewer


PROJECT_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_DIR / "data"

DOCUMENTS = {
    "GDPR Regulation": {
        "file": "CELEX_32016R0679_EN_TXT.pdf",
        "description": "EU General Data Protection Regulation",
        "pages": 88,
        "color": "#2563eb",
    },
    "Google Privacy Policy": {
        "file": "google_privacy_policy_en.pdf",
        "description": "Company privacy policy",
        "pages": 36,
        "color": "#16a34a",
    },
}

def render_document_preview():
    """Render source document cards and the selected PDF."""

    st.subheader("Source Documents")
    st.caption("Documents loaded into the compliance engine.")

    col1, col2 = st.columns(2)

    # Document cards
    for column, (name, document) in zip(
        [col1, col2],
        DOCUMENTS.items(),
    ):
        with column:
            with st.container(border=True):
                st.markdown(f"### {name}")
                st.caption(document["description"])
                st.markdown(f"**{document['pages']} pages**")

                st.button(
                    "Preview document",
                    key=f"preview_{name}",
                    use_container_width=True,
                    on_click=lambda selected=name: st.session_state.update(
                        dashboard_pdf_selector=selected
            ),
        )

    st.divider()
    st.subheader("Document Preview")

    document_names = list(DOCUMENTS.keys())

    # Initialize selected document
    if "dashboard_pdf_selector" not in st.session_state:
        st.session_state["dashboard_pdf_selector"] = (
            "GDPR Regulation"
        )

    selected = st.selectbox(
        "Select document",
        options=document_names,
        key="dashboard_pdf_selector",
    )

    document = DOCUMENTS[selected]
    pdf_path = DATA_DIR / document["file"]

    if not pdf_path.exists():
        st.error(f"PDF not found: {pdf_path}")
        return

    try:
        pdf_bytes = pdf_path.read_bytes()

        pdf_viewer(
            pdf_bytes,
            width=1800,
            height=2000,
        )

    except OSError as exc:
        st.error(f"Unable to preview PDF: {exc}")


def render():
    """Render the dashboard."""

    st.title("Dashboard")
    st.caption("GDPR Compliance Analysis")

    # Backend health
    st.subheader("Backend Health")

    try:
        health = su.health_check()
        status = health.get("status", "unknown")

        if str(status).lower() in ["healthy", "ok", "online"]:
            st.success(f"Backend status: {status}")
        else:
            st.warning(f"Backend status: {status}")

    except Exception as exc:
        st.error(f"Failed to reach backend: {exc}")

    # Dataset summary 
    st.subheader("Dataset Summary")

    try:
        info = su.get_info()

        # Load structured data counts
        policy_sections = 11
        gdpr_articles = 99
        requirements = info.get("total_requirements", 14)

        # Use backend chunk count
        policy_chunks = info.get("total_chunks", 79)

        col1, col2, col3 = st.columns(3)

        col1.metric("Company", "Google")
        col2.metric("Policy Sections", policy_sections)
        col3.metric("Policy Chunks", policy_chunks)

        col4, col5, col6 = st.columns(3)

        col4.metric("GDPR Articles", gdpr_articles)
        col5.metric("Extracted Requirements", requirements)
        col6.metric(
            "Requirement Chunks",
            requirements,
        )

    except Exception as e:
        st.error(f"Failed to load dataset information: {e}")
    # Document preview
    render_document_preview()

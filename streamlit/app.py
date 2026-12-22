# streamlit/app.py

import sys
import streamlit as st
import importlib.util
from pathlib import Path

st.set_page_config(
    page_title="RegGuard RAG",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).parent
PAGES_DIR = BASE_DIR / "pages"

if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def load_css():
    css_file = BASE_DIR / "style.css"
    if css_file.exists():
        st.markdown(
            f"<style>{css_file.read_text()}</style>",
            unsafe_allow_html=True,
        )


load_css()

st.sidebar.title("RegGuard RAG")
st.sidebar.caption("GDPR Compliance Analysis")

pages = {
    "Dashboard": "dashboard",
    "Flat RAG": "flat_rag",
    "RAPTOR": "raptor",
    "GraphRAG": "graph_rag",
    "Compare": "compare",
    "Results": "results",
}

selection = st.sidebar.radio("Navigation", list(pages.keys()))
page_module_name = pages[selection]
page_file = PAGES_DIR / f"{page_module_name}.py"

if not page_file.exists():
    st.error(f"Page file not found: {page_file}")
    st.info("Check that the filename matches the navigation configuration.")
else:
    spec = importlib.util.spec_from_file_location(page_module_name, page_file)
    if spec is None or spec.loader is None:
        st.error("Could not load the selected page.")
    else:
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        if hasattr(module, "render"):
            module.render()
        else:
            st.error(
                f"{page_module_name}.py does not contain a render() function."
            )

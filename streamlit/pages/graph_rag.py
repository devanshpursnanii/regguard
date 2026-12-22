"""GraphRAG page for RegGuard, following the Flat RAG and RAPTOR page layout."""

import json
import sys
from pathlib import Path

import requests
import streamlit as st
import streamlit.components.v1 as components


PROJECT_DIR = Path(__file__).resolve().parents[2]
if str(PROJECT_DIR / "streamlit") not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR / "streamlit"))

import utils


# --------------------------------------------------
# Evaluation data
# --------------------------------------------------

def load_evaluation() -> dict:
    """Load GraphRAG evaluation metrics."""

    metrics_path = (
        PROJECT_DIR
        / "data"
        / "graph_evaluation"
        / "graph_metrics.json"
    )

    if not metrics_path.exists():
        st.warning(f"GraphRAG metrics file not found: {metrics_path}")
        return {}

    try:
        with metrics_path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError) as exc:
        st.error(f"Unable to load GraphRAG metrics: {exc}")
        return {}


# --------------------------------------------------
# Metrics
# --------------------------------------------------

def render_metrics(metrics: dict) -> None:
    """Display GraphRAG evaluation summary."""

    st.subheader("Evaluation Metrics")

    accuracy = metrics.get("accuracy", 0)
    evaluated = metrics.get("evaluated", 0)
    macro_f1 = metrics.get("macro_f1", 0)

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Accuracy",
        f"{accuracy:.2%}",
        help="Correct predictions divided by evaluated requirements.",
    )
    col2.metric(
        "Evaluated",
        f"{evaluated}/14",
        help="Number of GDPR requirements evaluated.",
    )
    col3.metric(
        "Macro F1",
        f"{macro_f1:.2%}",
        help="Macro-averaged F1 across Covered, Partial, and Absent.",
    )


# --------------------------------------------------
# Retrieved chunks
# --------------------------------------------------

def display_chunks(chunks: list) -> None:
    """Display retrieved policy chunks."""

    if not chunks:
        st.info("No retrieved chunks returned.")
        return

    st.subheader("Retrieved Evidence")

    with st.expander(
        f"View {len(chunks)} retrieved chunks",
        expanded=False,
    ):
        for index, chunk in enumerate(chunks, start=1):
            title = chunk.get("section_title", "Untitled section")
            snippet = chunk.get("snippet", "")

            st.markdown(f"### Chunk {index}")
            st.markdown(f"**Section:** {title}")

            metadata_parts = []
            if chunk.get("chunk_id"):
                metadata_parts.append(f"Chunk ID: {chunk['chunk_id']}")
            if chunk.get("section_id"):
                metadata_parts.append(f"Section ID: {chunk['section_id']}")
            if chunk.get("page_number") is not None:
                metadata_parts.append(f"Page: {chunk['page_number']}")
            if chunk.get("document_id"):
                metadata_parts.append(f"Document: {chunk['document_id']}")

            if metadata_parts:
                st.caption(" | ".join(metadata_parts))

            st.markdown("**Content preview**")
            if snippet:
                st.text(snippet)
            else:
                st.warning("No content preview returned.")

            st.json(chunk)

            if index < len(chunks):
                st.divider()


# --------------------------------------------------
# Mermaid diagram
# --------------------------------------------------

def render_mermaid(diagram_md: str) -> None:
    """Render the GraphRAG graph traversal returned by the backend."""

    if not diagram_md:
        st.info("No graph visualization returned by the backend.")
        return

    st.subheader("GraphRAG Visualization")

    diagram = diagram_md.strip()
    if diagram.startswith("```mermaid"):
        diagram = diagram[len("```mermaid"):].strip()
    if diagram.endswith("```"):
        diagram = diagram[:-3].strip()

    mermaid_html = f"""
    <div class="mermaid">
        {diagram}
    </div>

    <script type="module">
        import mermaid from
        "https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs";

        mermaid.initialize({{
            startOnLoad: true,
            theme: "default",
            securityLevel: "loose",
            flowchart: {{
                useMaxWidth: false,
                htmlLabels: true,
                curve: "basis"
            }}
        }});

        await mermaid.run();
    </script>
    """

    components.html(
        mermaid_html,
        height=1000,
        scrolling=True,
    )


# --------------------------------------------------
# Chat
# --------------------------------------------------

def render_chat() -> None:
    """Render the GraphRAG question-answer interface."""

    st.header("Ask a Question")

    query = st.text_area(
        "Enter your GDPR compliance question",
        placeholder=(
            "Example: How does Google handle international "
            "transfers of personal data?"
        ),
        key="graph_query",
        height=100,
    )

    top_k = st.slider(
        "Number of retrieved chunks",
        min_value=1,
        max_value=10,
        value=5,
        key="graph_top_k",
    )

    if st.button(
        "Run GraphRAG",
        type="primary",
        key="graph_submit",
    ):
        if not query.strip():
            st.warning("Enter a question before submitting.")
            return

        try:
            with st.spinner(
                "Traversing the knowledge graph and generating answer..."
            ):
                history = st.session_state.get("graph_history", [])
                response = requests.post(
                    "http://127.0.0.1:8000/graph/query",
                    json={
                        "query": query.strip(),
                        "top_k": top_k,
                        "history": history,
                    },
                    timeout=180,
                )

                if not response.ok:
                    try:
                        detail = response.json().get("detail", response.text)
                    except ValueError:
                        detail = response.text
                    st.error(
                        f"Backend request failed ({response.status_code}): "
                        f"{detail}"
                    )
                    return

                result = response.json()
                if not isinstance(result, dict):
                    st.error("Backend returned an invalid response.")
                    return

                st.session_state["graph_response"] = result
                st.session_state["graph_history"] = history + [
                    {"role": "user", "content": query.strip()},
                    {
                        "role": "assistant",
                        "content": result.get("answer", ""),
                    },
                ]

        except requests.RequestException as exc:
            st.error(f"Backend request failed: {exc}")
            return

    # Display the most recent response.
    response = st.session_state.get("graph_response")
    if not response:
        return

    st.divider()
    st.subheader("Answer")
    st.markdown(
        response.get("answer", "The backend did not return an answer.")
    )

    model_used = response.get("model_used")
    if model_used:
        st.caption(f"Model: {model_used}")

    display_chunks(response.get("retrieved_chunks", []))
    render_mermaid(response.get("diagram_md", ""))


# --------------------------------------------------
# Page
# --------------------------------------------------

def render() -> None:
    """Render the GraphRAG page."""

    st.title("GraphRAG")
    st.caption(
        "Knowledge-graph-guided retrieval-augmented generation "
        "for GDPR compliance analysis."
    )

    evaluation = load_evaluation()
    if evaluation:
        render_metrics(evaluation)

    st.divider()
    render_chat()

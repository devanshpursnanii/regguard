# streamlit/pages/raptor.py

"""RAPTOR page for RegGuard."""

import json
import sys
from pathlib import Path
from raptor_tree_viewer import render_raptor_tree
import streamlit as st
import streamlit.components.v1 as components
from raptor_icicle_viewer import render_raptor_icicle


# --------------------------------------------------
# Paths and imports
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parents[2]

if str(PROJECT_DIR / "streamlit") not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR / "streamlit"))

import utils


# --------------------------------------------------
# Evaluation data
# --------------------------------------------------

def load_evaluation() -> dict:
    """Load RAPTOR evaluation results."""

    eval_path = (
        PROJECT_DIR
        / "data"
        / "results"
        / "raptor_evaluation.json"
    )

    if not eval_path.exists():
        st.warning(f"Evaluation file not found: {eval_path}")
        return {}

    try:
        with open(eval_path, "r", encoding="utf-8") as file:
            return json.load(file)

    except (json.JSONDecodeError, OSError) as exc:
        st.error(f"Unable to load evaluation data: {exc}")
        return {}


# --------------------------------------------------
# Metrics
# --------------------------------------------------

def calculate_macro_f1(confusion_matrix: dict) -> float:
    """Calculate macro F1 across Absent, Covered, and Partial."""

    labels = ["Absent", "Covered", "Partial"]
    f1_scores = []

    for label in labels:
        true_positive = confusion_matrix.get(label, {}).get(label, 0)

        false_positive = sum(
            confusion_matrix.get(actual, {}).get(label, 0)
            for actual in labels
            if actual != label
        )

        false_negative = sum(
            confusion_matrix.get(label, {}).get(predicted, 0)
            for predicted in labels
            if predicted != label
        )

        precision_denominator = true_positive + false_positive
        recall_denominator = true_positive + false_negative

        precision = (
            true_positive / precision_denominator
            if precision_denominator
            else 0
        )

        recall = (
            true_positive / recall_denominator
            if recall_denominator
            else 0
        )

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0
        )

        f1_scores.append(f1)

    return sum(f1_scores) / len(f1_scores) if f1_scores else 0


def render_metrics(evaluation: dict) -> None:
    """Display RAPTOR evaluation summary."""

    metrics = evaluation.get("metrics", evaluation)

    accuracy = metrics.get("accuracy", 0)
    successful = metrics.get("successful_predictions", 0)
    total = metrics.get("total_requirements", 0)

    confusion_matrix = metrics.get("confusion_matrix", {})
    macro_f1 = calculate_macro_f1(confusion_matrix)

    st.subheader("Evaluation Metrics")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Accuracy",
        f"{accuracy:.2%}",
        help="Correct predictions divided by total requirements.",
    )

    col2.metric(
        "Evaluated",
        f"{successful}/{total}",
        help="Requirements successfully evaluated.",
    )

    col3.metric(
        "Macro F1",
        f"{macro_f1:.2%}",
        help="Average F1 score across Absent, Covered, and Partial.",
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

            title = chunk.get(
                "section_title",
                chunk.get("title", "Untitled section"),
            )

            snippet = chunk.get("snippet", "")

            st.markdown(f"### Chunk {index}")
            st.markdown(f"**Section:** {title}")

            metadata_parts = []

            if chunk.get("section_id"):
                metadata_parts.append(
                    f"Section ID: {chunk['section_id']}"
                )

            if chunk.get("page_number") is not None:
                metadata_parts.append(
                    f"Page: {chunk['page_number']}"
                )

            if chunk.get("document_id"):
                metadata_parts.append(
                    f"Document: {chunk['document_id']}"
                )

            if metadata_parts:
                st.caption(" | ".join(metadata_parts))

            st.markdown("**Content preview**")

            if snippet:
                st.text(snippet)
            else:
                st.warning("No content preview returned.")

            # Metadata is displayed directly.
            # Avoid nested expanders.
            st.json(chunk)

            if index < len(chunks):
                st.divider()


# --------------------------------------------------
# Mermaid diagram
# --------------------------------------------------

def render_mermaid(diagram_md: str) -> None:
    """Render the RAPTOR hierarchy visualization."""

    if not diagram_md:
        st.info("No pipeline visualization returned.")
        return

    st.subheader("RAPTOR Pipeline Visualization")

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
        height=1800,
        scrolling=True,
    )


# --------------------------------------------------
# Chat
# --------------------------------------------------

def render_chat() -> None:
    """Render the RAPTOR question-answer interface."""

    st.header("Ask a Question")

    query = st.text_area(
        "Enter your GDPR compliance question",
        placeholder=(
            "Example: What information does Google disclose "
            "about data retention?"
        ),
        key="raptor_query",
        height=100,
    )

    top_k = st.slider(
        "Number of retrieved chunks",
        min_value=1,
        max_value=10,
        value=5,
        key="raptor_top_k",
    )

    if st.button(
        "Run RAPTOR",
        type="primary",
        key="raptor_submit",
    ):

        if not query.strip():
            st.warning("Enter a question before submitting.")
            return

        try:
            with st.spinner(
                "Retrieving hierarchical evidence and generating answer..."
            ):
                response = utils.visualize_query(
                    pipeline="raptor",
                    query=query.strip(),
                    top_k=top_k,
                )

            if not isinstance(response, dict):
                st.error("Backend returned an invalid response.")
                return

            st.session_state["raptor_response"] = response

        except Exception as exc:
            st.error(f"Backend request failed: {exc}")
            return

    # Display the most recent response.
    response = st.session_state.get("raptor_response")

    if not response:
        return

    st.divider()

    st.subheader("Answer")

    answer = response.get(
        "answer",
        "The backend did not return an answer.",
    )

    st.markdown(answer)

    model_used = response.get("model_used")

    if model_used:
        st.caption(f"Model: {model_used}")

    display_chunks(
        response.get("retrieved_chunks", [])
    )

    render_mermaid(
        response.get("diagram_md", "")
    )



# --------------------------------------------------
# Page
# --------------------------------------------------

def render() -> None:
    """Render the RAPTOR page."""

    st.title("RAPTOR")

    st.caption(
        "Hierarchical retrieval-augmented generation "
        "for GDPR compliance analysis."
    )

    evaluation = load_evaluation()

    if evaluation:
        render_metrics(evaluation)

    st.divider()

    render_chat()

    st.divider()

    st.header("RAPTOR Index Hierarchy")
    st.caption(
        "Explore the complete hierarchical index built from "
        "the Google Privacy Policy."
    )

    render_raptor_tree(
        PROJECT_DIR / "data" / "processed" / "raptor_tree.json"
    )
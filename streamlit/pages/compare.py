"""Compare Flat RAG, RAPTOR, and GraphRAG on the same question."""

import requests
import streamlit as st

import utils


def run_comparison(query: str, top_k: int) -> dict:
    """Run all three pipelines and the three-way LLM judge."""
    response = requests.post(
        f"{utils.BASE_URL}/compare/query-all",
        json={"query": query, "top_k": top_k},
        timeout=300,
    )
    response.raise_for_status()
    return response.json()


def render_chunks(chunks: list) -> None:
    st.markdown("#### Retrieved Evidence")

    if not chunks:
        st.info("No retrieved chunks returned.")
        return

    for index, chunk in enumerate(chunks[:5], start=1):
        title = chunk.get("section_title") or "Untitled section"
        chunk_id = chunk.get("chunk_id", f"Chunk {index}")

        with st.expander(
            f"Chunk {index} — {title} ({chunk_id})",
            expanded=index == 1,
        ):
            if chunk.get("section_id"):
                st.caption(f"Section ID: {chunk['section_id']}")
            if chunk.get("page_number") is not None:
                st.caption(f"Page: {chunk['page_number']}")
            st.write(chunk.get("snippet") or "No content preview returned.")


def render_pipeline(title: str, response: dict) -> None:
    st.subheader(title)
    st.markdown(response.get("answer") or "No answer returned.")

    if response.get("model_used"):
        st.caption(f"Model: {response['model_used']}")

    diagram = response.get("diagram_md")
    if diagram:
        with st.expander("View retrieval flow / evidence path"):
            st.code(diagram, language="mermaid")

    render_chunks(response.get("retrieved_chunks", []))


def render_judge(judge: dict) -> None:
    st.subheader("Three-way LLM Evaluation")
    st.metric("Overall Verdict", judge.get("winner", "N/A"))
    st.write(judge.get("reasoning", "No judge reasoning returned."))

    st.markdown("#### Pipeline scores")

    pipelines = [
        ("Flat RAG", "flat"),
        ("RAPTOR", "raptor"),
        ("GraphRAG", "graph"),
    ]

    cols = st.columns(3)
    for col, (title, prefix) in zip(cols, pipelines):
        with col:
            st.markdown(f"**{title}**")
            for label, suffix in (
                ("Relevance", "relevance"),
                ("Evidence support", "evidence_support"),
                ("Completeness", "completeness"),
            ):
                value = judge.get(f"{prefix}_{suffix}", "N/A")
                st.metric(label, f"{value}/5")

    st.divider()
    st.markdown("#### Answer similarity")
    similarity_cols = st.columns(3)
    comparisons = [
        ("Flat RAG ↔ RAPTOR", "flat_raptor_similarity"),
        ("Flat RAG ↔ GraphRAG", "flat_graph_similarity"),
        ("RAPTOR ↔ GraphRAG", "raptor_graph_similarity"),
    ]

    for col, (label, key) in zip(similarity_cols, comparisons):
        with col:
            st.caption(label)
            st.write(judge.get(key, "N/A"))


def render_comparison(results: dict) -> None:
    pipeline_data = [
        ("Flat RAG", results.get("flat", {})),
        ("RAPTOR", results.get("raptor", {})),
        ("GraphRAG", results.get("graph", {})),
    ]

    cols = st.columns(3)
    for col, (title, response) in zip(cols, pipeline_data):
        with col:
            render_pipeline(title, response)

    st.divider()
    judge = results.get("judge")
    if judge:
        render_judge(judge)
    else:
        st.warning("The backend did not return a three-way judge verdict.")


def render() -> None:
    st.title("Pipeline Comparison")
    st.caption(
        "Run the same GDPR question through Flat RAG, RAPTOR, and GraphRAG. "
        "Compare their answers, retrieved evidence, and LLM-judged quality."
    )

    query = st.text_area(
        "Enter your GDPR compliance question",
        placeholder="Example: How does Google handle international transfers of personal data?",
        key="compare_query",
        height=100,
    )

    top_k = st.slider(
        "Number of retrieved chunks",
        min_value=1,
        max_value=10,
        value=5,
        key="compare_top_k",
    )

    if st.button("Run three-way comparison", type="primary", key="compare_submit"):
        if not query.strip():
            st.warning("Enter a question before submitting.")
            return

        try:
            with st.spinner(
                "Running Flat RAG, RAPTOR, GraphRAG, and the LLM evaluator..."
            ):
                results = run_comparison(query.strip(), top_k)

            required = {"flat", "raptor", "graph", "judge"}
            missing = required.difference(results)
            if missing:
                st.error(f"Backend response is missing: {', '.join(sorted(missing))}")
                return

            st.session_state["compare_response"] = results
            st.session_state["compare_query_used"] = query.strip()

        except requests.RequestException as exc:
            st.error(f"Comparison request failed: {exc}")
            return

    results = st.session_state.get("compare_response")
    if not results:
        return

    st.divider()
    st.caption(f"Query: {st.session_state.get('compare_query_used', '')}")
    render_comparison(results)

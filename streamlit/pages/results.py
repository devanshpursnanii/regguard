
"""Evaluation results and comparison for Flat RAG and RAPTOR."""

import json
import sys
from pathlib import Path

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns


PROJECT_DIR = Path(__file__).resolve().parents[2]

if str(PROJECT_DIR / "streamlit") not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR / "streamlit"))

import utils


LABELS = ["Absent", "Covered", "Partial"]

COLORS = {
    "Absent": "#ef4444",
    "Covered": "#22c55e",
    "Partial": "#f59e0b",
}

# --------------------------------------------------
# Data loading
# --------------------------------------------------

def load_evaluation(filename: str) -> dict:
    path = PROJECT_DIR / "data" / "results" / filename

    if not path.exists():
        st.warning(f"Evaluation file not found: {path}")
        return {}

    try:
        with open(path, "r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError) as exc:
        st.error(f"Unable to load {filename}: {exc}")
        return {}


def load_graph_evaluation() -> tuple[dict, dict]:
    """Load GraphRAG metrics and requirement-level predictions."""

    graph_dir = PROJECT_DIR / "data" / "graph_evaluation"

    def read_json(path: Path) -> dict:
        if not path.exists():
            st.warning(f"GraphRAG evaluation file not found: {path}")
            return {}
        try:
            with path.open("r", encoding="utf-8") as file:
                return json.load(file)
        except (json.JSONDecodeError, OSError) as exc:
            st.error(f"Unable to load {path.name}: {exc}")
            return {}

    return (
        read_json(graph_dir / "graph_metrics.json"),
        read_json(graph_dir / "graph_predictions.json"),
    )


def get_metrics(data: dict) -> dict:
    return data.get("metrics", data)


def get_confusion(data: dict) -> dict:
    """Normalize dictionary and list-based confusion matrices."""

    metrics = get_metrics(data)
    raw = metrics.get("confusion_matrix", data.get("confusion_matrix", {}))

    if isinstance(raw, dict):
        return {
            actual: {
                predicted: int(raw.get(actual, {}).get(predicted, 0))
                for predicted in LABELS
            }
            for actual in LABELS
        }

    if isinstance(raw, list):
        matrix_labels = metrics.get("labels", data.get("labels", LABELS))
        normalized = {
            actual: {predicted: 0 for predicted in LABELS}
            for actual in LABELS
        }
        for row_index, actual in enumerate(matrix_labels):
            if actual not in normalized or row_index >= len(raw):
                continue
            for col_index, predicted in enumerate(matrix_labels):
                if predicted in normalized and col_index < len(raw[row_index]):
                    normalized[actual][predicted] = int(raw[row_index][col_index])
        return normalized

    return {}


# --------------------------------------------------
# Metrics
# --------------------------------------------------

def calculate_metrics(data: dict) -> dict:
    metrics = get_metrics(data)
    matrix = get_confusion(data)

    total = metrics.get("total_requirements", 0)
    evaluated = metrics.get("successful_predictions", total)
    failed = metrics.get("failed_predictions", 0)

    correct = metrics.get("correct_predictions")

    if correct is None:
        correct = sum(
            matrix.get(label, {}).get(label, 0)
            for label in LABELS
        )

    accuracy = metrics.get("accuracy")

    if accuracy is None:
        accuracy = correct / evaluated if evaluated else 0

    if all(key in metrics for key in ("macro_precision", "macro_recall", "macro_f1")):
        evaluated = metrics.get("evaluated", metrics.get("successful_predictions", total))
        total = metrics.get("total_requirements", evaluated)
        return {
            "accuracy": accuracy,
            "evaluated": evaluated,
            "total": total,
            "failed": metrics.get("failed_predictions", max(total - evaluated, 0)),
            "correct": correct,
            "macro_precision": metrics["macro_precision"],
            "macro_recall": metrics["macro_recall"],
            "macro_f1": metrics["macro_f1"],
        }

    precision_scores = []
    recall_scores = []
    f1_scores = []

    for label in LABELS:
        tp = matrix.get(label, {}).get(label, 0)

        fp = sum(
            matrix.get(actual, {}).get(label, 0)
            for actual in LABELS
            if actual != label
        )

        fn = sum(
            matrix.get(label, {}).get(predicted, 0)
            for predicted in LABELS
            if predicted != label
        )

        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0

        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall
            else 0
        )

        precision_scores.append(precision)
        recall_scores.append(recall)
        f1_scores.append(f1)

    return {
        "accuracy": accuracy,
        "evaluated": evaluated,
        "total": total,
        "failed": failed,
        "correct": correct,
        "macro_precision": sum(precision_scores) / len(LABELS),
        "macro_recall": sum(recall_scores) / len(LABELS),
        "macro_f1": sum(f1_scores) / len(LABELS),
    }


# --------------------------------------------------
# Overview
# --------------------------------------------------

def render_overview(flat: dict, raptor: dict, graph: dict) -> None:
    st.subheader("Evaluation Overview")

    selected = st.segmented_control(
        "Pipeline",
        options=["Flat RAG", "RAPTOR", "GraphRAG"],
        default="Flat RAG",
        key="results_overview_pipeline",
    )

    selected_data = {
        "Flat RAG": flat,
        "RAPTOR": raptor,
        "GraphRAG": graph,
    }[selected]
    metrics = calculate_metrics(selected_data)

    st.caption(f"Metrics for {selected}")

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Accuracy",
        f"{metrics['accuracy']:.1%}",
        help="Correct predictions divided by evaluated requirements.",
    )

    col2.metric(
        "Macro F1",
        f"{metrics['macro_f1']:.1%}",
        help="Average F1 across Absent, Covered, and Partial.",
    )

    col3.metric(
        "Evaluated",
        f"{metrics['evaluated']}/{metrics['total']}",
    )

    col4.metric(
        "Failed",
        metrics["failed"],
    )


# --------------------------------------------------
# Comparison
# --------------------------------------------------

def render_comparison(flat: dict, raptor: dict, graph: dict) -> None:
    st.subheader("Pipeline Comparison")

    flat_metrics = calculate_metrics(flat)
    raptor_metrics = calculate_metrics(raptor)
    graph_metrics = calculate_metrics(graph)

    comparison = pd.DataFrame({
        "Metric": [
            "Accuracy",
            "Macro Precision",
            "Macro Recall",
            "Macro F1",
        ],
        "Flat RAG": [
            flat_metrics["accuracy"],
            flat_metrics["macro_precision"],
            flat_metrics["macro_recall"],
            flat_metrics["macro_f1"],
        ],
        "RAPTOR": [
            raptor_metrics["accuracy"],
            raptor_metrics["macro_precision"],
            raptor_metrics["macro_recall"],
            raptor_metrics["macro_f1"],
        ],
        "GraphRAG": [
            graph_metrics["accuracy"],
            graph_metrics["macro_precision"],
            graph_metrics["macro_recall"],
            graph_metrics["macro_f1"],
        ],
    })

    chart_data = comparison.set_index("Metric")

    st.bar_chart(
    chart_data,
    y=["Flat RAG", "RAPTOR", "GraphRAG"],
    height=320,
    )

    styled = (
        comparison.style
        .format({
            "Flat RAG": "{:.1%}",
            "RAPTOR": "{:.1%}",
            "GraphRAG": "{:.1%}",
        })
        .background_gradient(
            subset=["Flat RAG", "RAPTOR", "GraphRAG"],
            cmap="YlGn",
            vmin=0,
            vmax=1,
        )
    )

    st.dataframe(
        styled,
        use_container_width=True,
        hide_index=True,
    )


# --------------------------------------------------
# Confusion matrices
# --------------------------------------------------

def render_confusion_matrix(data: dict, title: str) -> None:
    matrix = get_confusion(data)

    if not matrix:
        st.info(f"No confusion matrix available for {title}.")
        return

    values = [
        [
            matrix.get(actual, {}).get(predicted, 0)
            for predicted in LABELS
        ]
        for actual in LABELS
    ]

    fig, ax = plt.subplots(figsize=(6, 4.5))

    sns.heatmap(
        values,
        annot=True,
        fmt="d",
        cmap="YlGnBu",
        xticklabels=LABELS,
        yticklabels=LABELS,
        linewidths=1,
        linecolor="white",
        square=True,
        cbar_kws={"label": "Requirements"},
        ax=ax,
    )

    ax.set_title(title, fontsize=14, fontweight="bold", pad=14)
    ax.set_xlabel("Predicted label")
    ax.set_ylabel("Actual label")

    fig.tight_layout()
    st.pyplot(fig, use_container_width=True)
    plt.close(fig)


def render_confusion_matrices(flat: dict, raptor: dict, graph: dict) -> None:
    st.subheader("Confusion Matrices")

    col1, col2, col3 = st.columns(3)

    with col1:
        render_confusion_matrix(flat, "Flat RAG")

    with col2:
        render_confusion_matrix(raptor, "RAPTOR")

    with col3:
        render_confusion_matrix(graph, "GraphRAG")


# --------------------------------------------------
# Requirement-level results
# --------------------------------------------------

def extract_predictions(data: dict) -> list:
    keys = [
        "predictions",
        "results",
        "requirement_results",
        "evaluations",
    ]

    for source in (data, get_metrics(data)):
        for key in keys:
            value = source.get(key)

            if isinstance(value, list):
                return value

            if isinstance(value, dict):
                nested = value.get("predictions")

                if isinstance(nested, list):
                    return nested

    return []


def first_value(item: dict, keys: list):
    for key in keys:
        value = item.get(key)

        if value is not None and value != "":
            return value

    return ""


def normalize_prediction(item: dict) -> dict:
    return {
        "Requirement": item.get("requirement_id", ""),
        "Actual": item.get("gold_label", ""),
        "Prediction": item.get("predicted_label", ""),
        "Reasoning": item.get("reasoning", item.get("reason", "")),
    }


def normalize_label(value) -> str:
    if value is None:
        return ""

    value = str(value).strip().lower()

    aliases = {
        "absent": "Absent",
        "not covered": "Absent",
        "uncovered": "Absent",
        "covered": "Covered",
        "compliant": "Covered",
        "partial": "Partial",
        "partially covered": "Partial",
        "partially compliant": "Partial",
    }

    return aliases.get(value, str(value).strip())


def style_label(value):
    color = COLORS.get(value)

    if color:
        return (
            f"background-color: {color};"
            "color: white;"
            "font-weight: bold;"
        )

    return ""


def style_correct(value):
    if value == "Correct":
        return "background-color: #dcfce7; color: #166534; font-weight: bold;"

    if value == "Incorrect":
        return "background-color: #fee2e2; color: #991b1b; font-weight: bold;"

    return ""



def render_requirement_results(
    flat: dict,
    raptor: dict,
    graph_predictions: dict,
) -> None:
    st.subheader("Requirement-Level Results")

    flat_predictions = extract_predictions(flat)
    raptor_predictions = extract_predictions(raptor)
    graph_rows_raw = extract_predictions(graph_predictions)

    if not flat_predictions or not raptor_predictions:
        st.warning("Requirement-level predictions are missing.")
        return

    # Normalize evaluation records.
    flat_rows = [normalize_prediction(item) for item in flat_predictions]
    raptor_rows = [normalize_prediction(item) for item in raptor_predictions]
    graph_rows = [normalize_prediction(item) for item in graph_rows_raw]

    flat_df = pd.DataFrame(flat_rows)
    raptor_df = pd.DataFrame(raptor_rows)
    graph_df = pd.DataFrame(graph_rows)

    # Guarantee required columns exist.
    required = ["Requirement", "Actual", "Prediction", "Reasoning"]

    for df in [flat_df, raptor_df, graph_df]:
        for column in required:
            if column not in df.columns:
                df[column] = ""

        df["Requirement"] = df["Requirement"].astype(str).str.strip()
        df["Actual"] = df["Actual"].apply(normalize_label)
        df["Prediction"] = df["Prediction"].apply(normalize_label)

    # Rename pipeline-specific columns.
    flat_df = flat_df.rename(columns={
        "Prediction": "Flat RAG",
        "Reasoning": "Flat Reasoning",
    })

    raptor_df = raptor_df.rename(columns={
        "Actual": "RAPTOR Actual",
        "Prediction": "RAPTOR",
        "Reasoning": "RAPTOR Reasoning",
    })

    graph_df = graph_df.rename(columns={
        "Actual": "GraphRAG Actual",
        "Prediction": "GraphRAG",
        "Reasoning": "GraphRAG Reasoning",
    })

    # Remove empty requirement IDs before merging.
    flat_df = flat_df[flat_df["Requirement"] != ""]
    raptor_df = raptor_df[raptor_df["Requirement"] != ""]
    graph_df = graph_df[graph_df["Requirement"] != ""]

    # Merge predictions by requirement ID.
    combined = flat_df[
        ["Requirement", "Actual", "Flat RAG", "Flat Reasoning"]
    ].merge(
        raptor_df[
            ["Requirement", "RAPTOR Actual", "RAPTOR", "RAPTOR Reasoning"]
        ],
        on="Requirement",
        how="outer",
    )

    if not graph_df.empty:
        combined = combined.merge(
            graph_df[
                ["Requirement", "GraphRAG Actual", "GraphRAG", "GraphRAG Reasoning"]
            ],
            on="Requirement",
            how="outer",
        )

    # Use any pipeline's ground truth.
    combined["Actual"] = (
        combined["Actual"]
        .replace("", pd.NA)
        .fillna(combined["RAPTOR Actual"])
    )
    if "GraphRAG Actual" in combined.columns:
        combined["Actual"] = combined["Actual"].fillna(combined["GraphRAG Actual"])
    combined["Actual"] = combined["Actual"].fillna("Unknown")

    combined.drop(
        columns=[
            column for column in ("RAPTOR Actual", "GraphRAG Actual")
            if column in combined.columns
        ],
        inplace=True,
    )

    # Calculate correctness.
    combined["Flat Correct"] = combined.apply(
        lambda row: (
            "Correct" if row["Flat RAG"] == row["Actual"] else "Incorrect"
        ) if row["Flat RAG"] else "N/A",
        axis=1,
    )

    combined["RAPTOR Correct"] = combined.apply(
        lambda row: (
            "Correct" if row["RAPTOR"] == row["Actual"] else "Incorrect"
        ) if row["RAPTOR"] else "N/A",
        axis=1,
    )

    if "GraphRAG" in combined.columns:
        combined["GraphRAG Correct"] = combined.apply(
            lambda row: (
                "Correct" if row["GraphRAG"] == row["Actual"] else "Incorrect"
            ) if row["GraphRAG"] else "N/A",
            axis=1,
        )

    combined = combined.sort_values("Requirement")

    # Filter.
    status_filter = st.multiselect(
        "Filter by actual label",
        options=["Absent", "Covered", "Partial"],
        default=["Absent", "Covered", "Partial"],
        key="results_actual_filter",
    )

    filtered = combined[combined["Actual"].isin(status_filter)]

    st.caption(
        f"Showing {len(filtered)} of {len(combined)} requirements"
    )

    # Color classifications.
    def label_style(value):
        colors = {
            "Absent": "#ef4444",
            "Covered": "#16a34a",
            "Partial": "#f59e0b",
        }

        color = colors.get(value)

        if color:
            return f"background-color: {color}; color: white; font-weight: bold;"

        return ""

    def correctness_style(value):
        if value == "Correct":
            return "background-color: #dcfce7; color: #166534; font-weight: bold;"
        if value == "Incorrect":
            return "background-color: #fee2e2; color: #991b1b; font-weight: bold;"
        return ""

    styled = filtered.style

    for column in ["Actual", "Flat RAG", "RAPTOR", "GraphRAG"]:
        if column in filtered.columns:
            styled = styled.map(label_style, subset=[column])

    for column in ["Flat Correct", "RAPTOR Correct", "GraphRAG Correct"]:
        if column in filtered.columns:
            styled = styled.map(correctness_style, subset=[column])

    st.dataframe(
    styled,
    use_container_width=True,
    hide_index=True,
    height=520,
    column_config={
        "Requirement": st.column_config.TextColumn(
            "Requirement", width="small"
        ),
        "Flat Reasoning": st.column_config.TextColumn(
            "Flat Reasoning", width="large"
        ),
        "RAPTOR Reasoning": st.column_config.TextColumn(
            "RAPTOR Reasoning", width="large"
        ),
        "GraphRAG Reasoning": st.column_config.TextColumn(
            "GraphRAG Reasoning", width="large"
        ),
    },
)


# --------------------------------------------------
# Error analysis
# --------------------------------------------------

def render_error_analysis(flat: dict, raptor: dict, graph: dict) -> None:
    st.subheader("Error Analysis")

    flat_matrix = get_confusion(flat)
    raptor_matrix = get_confusion(raptor)
    graph_matrix = get_confusion(graph)

    def get_errors(matrix):
        errors = []

        for actual in LABELS:
            for predicted in LABELS:
                if actual == predicted:
                    continue

                count = matrix.get(actual, {}).get(predicted, 0)

                if count:
                    errors.append({
                        "Actual": actual,
                        "Predicted": predicted,
                        "Count": count,
                    })

        return errors

    flat_errors = get_errors(flat_matrix)
    raptor_errors = get_errors(raptor_matrix)
    graph_errors = get_errors(graph_matrix)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("**Flat RAG**")

        if flat_errors:
            st.dataframe(
                pd.DataFrame(flat_errors),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.success("No classification errors.")

    with col2:
        st.markdown("**RAPTOR**")

        if raptor_errors:
            st.dataframe(
                pd.DataFrame(raptor_errors),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.success("No classification errors.")

    with col3:
        st.markdown("**GraphRAG**")

        if graph_errors:
            st.dataframe(
                pd.DataFrame(graph_errors),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.success("No classification errors.")


# --------------------------------------------------
# Page entry point
# --------------------------------------------------

def render() -> None:
    st.title("Evaluation Results")

    st.caption(
        "Quantitative evaluation of Flat RAG, RAPTOR, and GraphRAG "
        "for GDPR compliance classification."
    )

    flat = load_evaluation("flat_rag_evaluation.json")
    raptor = load_evaluation("raptor_evaluation.json")
    graph, graph_predictions = load_graph_evaluation()

    if not flat or not raptor:
        return

    if not graph:
        st.warning(
            "GraphRAG evaluation metrics are unavailable; "
            "showing Flat RAG and RAPTOR only."
        )
        graph = {}

    render_overview(flat, raptor, graph)

    st.divider()
    render_comparison(flat, raptor, graph)

    st.divider()
    render_confusion_matrices(flat, raptor, graph)

    st.divider()
    render_requirement_results(flat, raptor, graph_predictions)

    st.divider()
    render_error_analysis(flat, raptor, graph)


# IMPORTANT:
# Do not call render() here.
# app.py imports this module and calls render() itself.

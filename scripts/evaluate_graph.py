"""
Evaluate GraphRAG predictions using retrieved graph evidence and Groq.

Run from the project root:
    python scripts/evaluate_graph.py

Required .env variables:
    GROQ_API_KEY=...
    NEO4J_DATABASE=regguardgraph   # optional; not needed by this script

Optional:
    GROQ_MODEL=openai/gpt-oss-120b

Gold labels are loaded only for evaluation and are never included in the LLM prompt.
"""

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    precision_recall_fscore_support,
)


ROOT = Path(__file__).resolve().parents[1]
REQUIREMENTS_FILE = ROOT / "data" / "requirements" / "gdpr_requirements.json"
EVIDENCE_FILE = ROOT / "data" / "graph_retrieval" / "retrieved_evidence.json"
OUTPUT_DIR = ROOT / "data" / "graph_evaluation"
PREDICTIONS_FILE = OUTPUT_DIR / "graph_predictions.json"
METRICS_FILE = OUTPUT_DIR / "graph_metrics.json"

LABELS = ["Covered", "Partial", "Absent"]
DEFAULT_MODEL = "openai/gpt-oss-120b"


SYSTEM_PROMPT = """
You are a careful GDPR privacy-policy compliance evaluator.

Assess only the requirement and the supplied Google Privacy Policy evidence.
Do not use outside knowledge to fill gaps. Do not assume that a topic is covered
because it is mentioned vaguely.

Use these labels:
- Covered: the supplied policy evidence explicitly addresses all material
  elements of the stated requirement.
- Partial: the evidence addresses some, but not all, material elements; or
  the policy statement is too incomplete or ambiguous to establish full coverage.
- Absent: none of the supplied evidence provides meaningful support for the
  requirement.

A semantically similar passage is not automatically compliance evidence.
Explain which specific parts of the requirement are supported or missing.
If evidence is weak or unrelated, do not force a Covered or Partial label.

Return exactly one JSON object with these keys:
{
  "predicted_label": "Covered | Partial | Absent",
  "reasoning": "Concise evidence-grounded explanation",
  "supporting_chunk_ids": ["POLICY-CHUNK-..."],
  "missing_elements": ["..."]
}

Only cite chunk IDs that appear in the supplied evidence.
Do not return markdown fences or any text outside the JSON object.
""".strip()


def load_json(path: Path) -> Any:
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def extract_json(content: Any) -> dict:
    if isinstance(content, list):
        # Handle content-block responses from models that return structured parts.
        content = "".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        )

    if not isinstance(content, str):
        raise ValueError(f"Unexpected model response type: {type(content).__name__}")

    cleaned = content.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start < 0 or end <= start:
            raise ValueError(f"Model did not return valid JSON: {cleaned[:300]}")
        parsed = json.loads(cleaned[start : end + 1])

    if not isinstance(parsed, dict):
        raise ValueError("Model response JSON must be an object.")

    return parsed


def build_prompt(requirement: dict, result: dict) -> str:
    evidence = []
    for item in result.get("evidence", []):
        evidence.append(
            {
                "chunk_id": item.get("chunk_id"),
                "section_title": item.get("section_title"),
                "page_number": item.get("page_number"),
                "similarity": item.get("similarity"),
                "text": item.get("text"),
            }
        )

    # Deliberately exclude gold_label and any evaluation-only fields.
    payload = {
        "requirement_id": result.get("requirement_id"),
        "gdpr_article": result.get("article_number"),
        "requirement": result.get("requirement"),
        "policy_evidence": evidence,
    }
    return (
        "Evaluate this GDPR requirement against the supplied policy evidence.\n"
        "Return the required JSON object only.\n\n"
        + json.dumps(payload, ensure_ascii=False, indent=2)
    )


def normalize_prediction(parsed: dict, valid_chunk_ids: set[str]) -> dict:
    label = str(parsed.get("predicted_label", "")).strip().title()
    if label not in LABELS:
        raise ValueError(f"Invalid predicted_label: {label!r}")

    cited_ids = parsed.get("supporting_chunk_ids", [])
    if not isinstance(cited_ids, list):
        cited_ids = []

    # Reject citations that were not actually supplied to the model.
    cited_ids = [
        str(chunk_id)
        for chunk_id in cited_ids
        if str(chunk_id) in valid_chunk_ids
    ]

    missing = parsed.get("missing_elements", [])
    if not isinstance(missing, list):
        missing = [str(missing)] if missing else []

    return {
        "predicted_label": label,
        "reasoning": str(parsed.get("reasoning", "")).strip(),
        "supporting_chunk_ids": cited_ids,
        "missing_elements": [str(item) for item in missing],
    }


def evaluate_metrics(rows: list[dict]) -> dict:
    y_true = [row["gold_label"] for row in rows]
    y_pred = [row["predicted_label"] for row in rows]

    precision, recall, f1, _ = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=LABELS,
        average="macro",
        zero_division=0,
    )

    report = classification_report(
        y_true,
        y_pred,
        labels=LABELS,
        output_dict=True,
        zero_division=0,
    )

    matrix = confusion_matrix(y_true, y_pred, labels=LABELS)

    return {
        "pipeline": "GraphRAG",
        "evaluated": len(rows),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_precision": round(float(precision), 4),
        "macro_recall": round(float(recall), 4),
        "macro_f1": round(float(f1), 4),
        "labels": LABELS,
        "confusion_matrix": matrix.tolist(),
        "classification_report": report,
    }


def main() -> int:
    load_dotenv(ROOT / ".env", override=True)

    api_key = os.getenv("GROQ_API_KEY") or os.getenv("groq_api_key")
    model_name = os.getenv("GROQ_MODEL", DEFAULT_MODEL).strip()

    if not api_key:
        print("ERROR: GROQ_API_KEY is missing from the project .env file.")
        return 1

    try:
        requirements = load_json(REQUIREMENTS_FILE)
        evidence_payload = load_json(EVIDENCE_FILE)

        evidence_results = {
            item["requirement_id"]: item
            for item in evidence_payload.get("results", [])
        }

        # Gold labels are kept in this local evaluation mapping only.
        gold_labels = {
            item["requirement_id"]: str(item["gold_label"]).strip().title()
            for item in requirements
            if item.get("requirement_id") and item.get("gold_label")
        }

        requirement_ids = sorted(gold_labels.keys())
        missing_evidence = [
            requirement_id
            for requirement_id in requirement_ids
            if requirement_id not in evidence_results
        ]
        if missing_evidence:
            raise ValueError(
                "Missing retrieved evidence for: " + ", ".join(missing_evidence)
            )

        print(f"Requirements to evaluate: {len(requirement_ids)}")
        print(f"Groq model: {model_name}")
        print("Gold labels will not be sent to the LLM.")

        llm = ChatGroq(
            model=model_name,
            temperature=0,
            api_key=api_key,
        )

        rows = []
        for index, requirement_id in enumerate(requirement_ids, start=1):
            result = evidence_results[requirement_id]
            valid_chunk_ids = {
                str(item["chunk_id"])
                for item in result.get("evidence", [])
                if item.get("chunk_id")
            }

            print(
                f"[{index}/{len(requirement_ids)}] Evaluating {requirement_id}...",
                flush=True,
            )

            prompt = build_prompt(result, result)

            # Retry transient rate-limit/network/model errors twice.
            last_error = None
            parsed = None
            for attempt in range(3):
                try:
                    response = llm.invoke(
                        [
                            ("system", SYSTEM_PROMPT),
                            ("human", prompt),
                        ]
                    )
                    parsed = extract_json(response.content)
                    break
                except Exception as exc:
                    last_error = exc
                    if attempt < 2:
                        time.sleep(2 * (attempt + 1))

            if parsed is None:
                raise RuntimeError(
                    f"Failed to evaluate {requirement_id}: {last_error}"
                )

            normalized = normalize_prediction(parsed, valid_chunk_ids)
            rows.append(
                {
                    "requirement_id": requirement_id,
                    "gold_label": gold_labels[requirement_id],
                    **normalized,
                }
            )
            print(
                f"    Gold: {gold_labels[requirement_id]} | "
                f"Predicted: {normalized['predicted_label']}"
            )

        metrics = evaluate_metrics(rows)
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

        predictions_payload = {
            "pipeline": "GraphRAG",
            "model": model_name,
            "retrieval": "Top-3 semantic MATCHES relationships per requirement",
            "evaluated": len(rows),
            "predictions": rows,
        }

        PREDICTIONS_FILE.write_text(
            json.dumps(predictions_payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        METRICS_FILE.write_text(
            json.dumps(metrics, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        print("\nGraphRAG evaluation")
        print(f"  Accuracy:         {metrics['accuracy']:.4f}")
        print(f"  Macro precision:  {metrics['macro_precision']:.4f}")
        print(f"  Macro recall:     {metrics['macro_recall']:.4f}")
        print(f"  Macro F1:         {metrics['macro_f1']:.4f}")
        print("\nConfusion matrix (rows=gold, columns=predicted)")
        print("Labels:", LABELS)
        for label, row in zip(LABELS, metrics["confusion_matrix"]):
            print(f"  {label:<8} {row}")

        print(f"\nPredictions saved to: {PREDICTIONS_FILE.relative_to(ROOT)}")
        print(f"Metrics saved to:    {METRICS_FILE.relative_to(ROOT)}")
        print("\nSUCCESS: GraphRAG evaluation completed.")
        return 0

    except Exception as exc:
        print(f"\nERROR: {type(exc).__name__}: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())

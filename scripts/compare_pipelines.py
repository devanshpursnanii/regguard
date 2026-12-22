
import json
from pathlib import Path
from collections import Counter

FILES = {
    "Flat RAG": "data/results/flat_rag_evaluation.json",
    "RAPTOR": "data/results/raptor_evaluation.json",
    "GraphRAG": "data/results/graphrag_predictions.json",
}
GOLD = "data/processed/evaluation_dataset.json"
OUT = "data/results/pipeline_comparison.json"

def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

def rows(data):
    if isinstance(data, list):
        return data
    for key in ("requirements", "items", "results", "data", "predictions"):
        if isinstance(data.get(key), list):
            return data[key]
    raise ValueError(f"Unknown JSON structure: {list(data.keys())}")


def label(value):
    s = str(value).strip().lower()
    if s in ("covered", "supported", "met", "yes"):
        return "covered"
    if s in ("partial", "partially covered", "partially met"):
        return "partial"
    if s in ("absent", "not covered", "unmet", "no", "missing"):
        return "absent"
    return None

def get_id(row):
    return str(row.get("requirement_id", row.get("id", "")))

def get_gold_label(row):
    for key in ("gold_label", "label", "status", "coverage", "expected"):
        if key in row:
            return label(row[key])
    return None

def get_prediction(row):
    # GraphRAG stores the LLM response as text.
    response = row.get("judge_response", "")
    if response:
        for line in response.splitlines():
            if line.strip().upper().startswith("LABEL:"):
                return label(line.split(":", 1)[1])

    for key in ("predicted_label", "prediction", "label", "status", "coverage"):
        if key in row:
            value = row[key]
            if isinstance(value, dict):
                value = value.get("label", value.get("status"))
            result = label(value)
            if result:
                return result
    return None

gold_rows = rows(load(GOLD))
gold = {
    get_id(r): get_gold_label(r)
    for r in gold_rows
    if get_id(r) and get_gold_label(r)
}

print("Gold labels:", len(gold))

summary = {}

for name, path in FILES.items():
    try:
        pred_rows = rows(load(path))
    except FileNotFoundError:
        print(f"\n{name}: file missing ({path})")
        continue

    pairs = []
    missing = []

    for row in pred_rows:
        rid = get_id(row)
        pred = get_prediction(row)

        if rid not in gold or pred is None:
            missing.append(rid)
            continue

        pairs.append((gold[rid], pred))

    if not pairs:
        print(f"\n{name}: no usable predictions")
        print("Check the JSON fields in:", path)
        continue

    classes = ("covered", "partial", "absent")
    correct = sum(y == p for y, p in pairs)
    accuracy = correct / len(pairs)

    per_class = {}
    f1_values = []

    for cls in classes:
        tp = sum(y == cls and p == cls for y, p in pairs)
        fp = sum(y != cls and p == cls for y, p in pairs)
        fn = sum(y == cls and p != cls for y, p in pairs)

        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / (tp + fn) if tp + fn else 0
        f1 = (
            2 * precision * recall / (precision + recall)
            if precision + recall else 0
        )

        per_class[cls] = {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "support": sum(y == cls for y, p in pairs),
        }
        f1_values.append(f1)

    macro_f1 = sum(f1_values) / len(classes)

    result = {
        "evaluated": len(pairs),
        "missing_or_unparsed": missing,
        "accuracy": round(accuracy, 4),
        "macro_f1": round(macro_f1, 4),
        "per_class": per_class,
    }
    summary[name] = result

    print(f"\n{name}")
    print(f"Evaluated: {len(pairs)}/{len(gold)}")
    print(f"Accuracy: {accuracy:.4f}")
    print(f"Macro F1: {macro_f1:.4f}")
    for cls, metrics in per_class.items():
        print(
            f"  {cls}: P={metrics['precision']:.3f} "
            f"R={metrics['recall']:.3f} "
            f"F1={metrics['f1']:.3f} "
            f"N={metrics['support']}"
        )
    if missing:
        print("Missing/unparsed IDs:", missing)

Path(OUT).parent.mkdir(parents=True, exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(summary, f, indent=2)

print("\nSaved:", OUT)

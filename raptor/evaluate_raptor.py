import json
import os
import time
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from groq import Groq
from sentence_transformers import SentenceTransformer


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent

TREE_FILE = BASE_DIR / "data/processed/raptor_tree.json"
DATASET_FILE = BASE_DIR / "data/processed/evaluation_dataset.json"
RESULTS_DIR = BASE_DIR / "data/results"
RESULTS_FILE = RESULTS_DIR / "raptor_evaluation.json"

CHROMA_DIR = BASE_DIR / "data/vector_db/raptor"
COLLECTION_NAME = "google_policy_raptor"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
LLM_MODEL = "openai/gpt-oss-120b"

TOP_K = 5

# Limit requests and avoid sending them too quickly.
MIN_SECONDS_BETWEEN_REQUESTS = 3.0
MAX_RETRIES = 5
MAX_RETRY_DELAY = 60.0

load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------
# INITIALIZE MODELS AND DATABASE
# --------------------------------------------------

api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError("GROQ_API_KEY was not found in your .env file.")

if not TREE_FILE.exists():
    raise FileNotFoundError(f"RAPTOR tree not found: {TREE_FILE}")

if not DATASET_FILE.exists():
    raise FileNotFoundError(f"Evaluation dataset not found: {DATASET_FILE}")

print("Loading embedding model...")

embedder = SentenceTransformer(EMBEDDING_MODEL)
llm = Groq(api_key=api_key)

client = chromadb.PersistentClient(path=str(CHROMA_DIR))
collection = client.get_collection(name=COLLECTION_NAME)

RESULTS_DIR.mkdir(parents=True, exist_ok=True)

last_request_time = 0.0


# --------------------------------------------------
# RATE-LIMIT-PROTECTED GROQ REQUEST
# --------------------------------------------------

def call_groq_with_retry(messages):
    global last_request_time

    elapsed = time.monotonic() - last_request_time
    wait_time = MIN_SECONDS_BETWEEN_REQUESTS - elapsed

    if wait_time > 0:
        time.sleep(wait_time)

    last_request_time = time.monotonic()

    # Exactly one API attempt. No automatic retries.
    return llm.chat.completions.create(
        model=LLM_MODEL,
        temperature=0,
        messages=messages,
        timeout=90,
    )


# --------------------------------------------------
# RETRIEVE FROM ALL RAPTOR HIERARCHY LEVELS
# --------------------------------------------------

def retrieve_evidence(question, top_k=TOP_K):
    query_embedding = embedder.encode(
        [question],
        normalize_embeddings=True,
    )[0].tolist()

    # Fetch candidates from the whole collection so retrieval can
    # compare original chunks and summaries across hierarchy levels.
    result = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    evidence = []

    documents = result.get("documents", [[]])[0]
    metadatas = result.get("metadatas", [[]])[0]
    distances = result.get("distances", [[]])[0]
    ids = result.get("ids", [[]])[0]

    for node_id, document, metadata, distance in zip(
        ids, documents, metadatas, distances
    ):
        evidence.append({
            "node_id": node_id,
            "node_type": metadata.get("node_type", "unknown"),
            "level": metadata.get("level", -1),
            "section_title": metadata.get("section_title", "Unknown"),
            "distance": distance,
            "text": document,
        })

    return evidence


# --------------------------------------------------
# CLASSIFY GDPR DISCLOSURE COVERAGE
# --------------------------------------------------

def classify_requirement(requirement, evidence):
    # Limit the evidence sent to Groq.
    # Keep the full retrieved evidence in the saved results.
    MAX_EVIDENCE_CHARS = 6000
    MAX_CHARS_PER_NODE = 1500

    evidence_parts = []
    remaining_chars = MAX_EVIDENCE_CHARS

    for item in evidence:
        if remaining_chars <= 0:
            break

        text = item.get("text", "")[:MAX_CHARS_PER_NODE]
        text = text[:remaining_chars]

        if not text.strip():
            continue

        part = (
            f"Node type: {item['node_type']}; "
            f"level: {item['level']}; "
            f"section: {item['section_title']}\n"
            f"{text}"
        )

        part = part[:remaining_chars]
        evidence_parts.append(part)
        remaining_chars -= len(part)

    evidence_text = "\n\n".join(evidence_parts)

    if not evidence_text.strip():
        evidence_text = "No evidence was retrieved."

    prompt = f"""
Assess how well the Google Privacy Policy evidence addresses
the GDPR disclosure requirement below.

Requirement ID: {requirement.get("requirement_id", "Unknown")}
GDPR Article: {requirement.get("article", "Unknown")}
Requirement: {requirement.get("requirement", "")}

Retrieved evidence:
{evidence_text}

Choose exactly one label:
- Covered: The evidence clearly addresses the requirement.
- Partial: The evidence addresses only some of the requirement,
  or relevant details are incomplete or ambiguous.
- Absent: The retrieved evidence provides no meaningful support.

Important:
- Judge only the evidence provided.
- Do not invent or assume disclosures.
- A retrieval failure does not prove the full policy lacks disclosure.
- Return valid JSON only:
  {{"predicted_label": "Covered, Partial, or Absent",
    "reason": "brief explanation"}}
"""

    response = call_groq_with_retry(
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful GDPR disclosure evidence evaluator. "
                    "Do not invent evidence. Return valid JSON only."
                ),
            },
            {"role": "user", "content": prompt},
        ]
    )

    content = response.choices[0].message.content.strip()

    if content.startswith("```"):
        lines = content.splitlines()
        content = "\n".join(
            line for line in lines
            if not line.strip().startswith("```")
        ).strip()

    result = json.loads(content)
    label = result.get("predicted_label", "").strip().capitalize()

    if label not in {"Covered", "Partial", "Absent"}:
        raise ValueError(f"Unexpected classification label: {label}")

    return {
        "predicted_label": label,
        "reason": result.get("reason", ""),
    }


# --------------------------------------------------
# METRICS
# --------------------------------------------------

def calculate_metrics(results):
    labels = ["Covered", "Partial", "Absent"]

    successful = [
        item for item in results
        if item.get("predicted_label") in labels
        and item.get("gold_label") in labels
    ]

    confusion_matrix = {
        gold: {predicted: 0 for predicted in labels}
        for gold in labels
    }

    for item in successful:
        confusion_matrix[item["gold_label"]][
            item["predicted_label"]
        ] += 1

    correct = sum(
        item["gold_label"] == item["predicted_label"]
        for item in successful
    )

    accuracy = correct / len(successful) if successful else 0.0

    return {
        "total_requirements": len(results),
        "successful_predictions": len(successful),
        "correct_predictions": correct,
        "accuracy": round(accuracy, 4),
        "confusion_matrix": confusion_matrix,
    }


# --------------------------------------------------
# MAIN EVALUATION
# --------------------------------------------------

def main():
    with open(DATASET_FILE, "r", encoding="utf-8") as file:
        dataset = json.load(file)

    requirements = dataset["requirements"]

    print(f"Loaded {len(requirements)} GDPR requirements.")
    print(f"RAPTOR collection contains {collection.count()} nodes.")
    print(f"Results will be saved to: {RESULTS_FILE}")
    print("\nStarting evaluation...\n")

    # Load existing results so successful requirements are not rerun.
    if RESULTS_FILE.exists():
        with open(RESULTS_FILE, "r", encoding="utf-8") as file:
            previous_output = json.load(file)

        previous_results = previous_output.get("results", [])
    else:
        previous_results = []

    results_by_id = {
        item["requirement_id"]: item
        for item in previous_results
        if item.get("requirement_id")
    }

    results = []
    new_api_calls = 0
    MAX_NEW_API_CALLS = 4

    for index, requirement in enumerate(requirements, start=1):
        requirement_id = requirement.get(
            "requirement_id",
            requirement.get("id", f"requirement-{index}")
        )

        print(
            f"[{index}/{len(requirements)}] "
            f"Evaluating {requirement_id}..."
        )

        # Reuse previously successful results.
        previous = results_by_id.get(requirement_id)

        if previous and previous.get("predicted_label") in {
            "Covered", "Partial", "Absent"
        }:
            print("  Reusing existing successful result.")
            results.append(previous)
            continue

        # Hard limit: never make more than four new API calls.
        if new_api_calls >= MAX_NEW_API_CALLS:
            print("  API-call budget reached; preserving this result.")
            if previous:
                results.append(previous)
            else:
                results.append({
                    "requirement_id": requirement_id,
                    "gold_label": requirement.get("gold_label"),
                    "predicted_label": None,
                    "reason": "",
                    "retrieved_evidence": [],
                    "error": "Skipped: API-call budget reached.",
                })
            continue

        try:
            question = (
                f"GDPR Article: {requirement.get('article', '')}\n"
                f"Disclosure requirement: "
                f"{requirement.get('requirement', '')}\n"
                "Find relevant evidence in the Google Privacy Policy."
            )

            evidence = retrieve_evidence(question)

            new_api_calls += 1

            classification = classify_requirement(
                requirement,
                evidence,
            )

            item = {
                "requirement_id": requirement_id,
                "gold_label": requirement.get("gold_label"),
                "predicted_label": classification["predicted_label"],
                "reason": classification["reason"],
                "retrieved_evidence": evidence,
                "error": None,
            }

            print(
                f"  Gold: {item['gold_label']} | "
                f"Predicted: {item['predicted_label']}"
            )

        except Exception as exc:
            item = {
                "requirement_id": requirement_id,
                "gold_label": requirement.get("gold_label"),
                "predicted_label": None,
                "reason": "",
                "retrieved_evidence": [],
                "error": str(exc),
            }

            print(f"  ERROR: {exc}")

        results.append(item)

        # Save progress after each requirement so partial work is retained.
        output = {
            "method": "RAPTOR",
            "embedding_model": EMBEDDING_MODEL,
            "llm_model": LLM_MODEL,
            "top_k": TOP_K,
            "results": results,
            "metrics": calculate_metrics(results),
        }

        with open(RESULTS_FILE, "w", encoding="utf-8") as file:
            json.dump(output, file, indent=2, ensure_ascii=False)

    metrics = calculate_metrics(results)

    print("\n" + "=" * 55)
    print("RAPTOR EVALUATION COMPLETE")
    print("=" * 55)
    print(f"Total requirements:      {metrics['total_requirements']}")
    print(f"Successful predictions:  {metrics['successful_predictions']}")
    print(f"Correct predictions:     {metrics['correct_predictions']}")
    print(f"Accuracy:                {metrics['accuracy']:.2%}")
    print("\nConfusion matrix:")
    print(json.dumps(metrics["confusion_matrix"], indent=2))
    print(f"\nSaved results: {RESULTS_FILE}")


if __name__ == "__main__":
    main()
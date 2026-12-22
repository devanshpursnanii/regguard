import json
import os
import time
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from groq import Groq
from sentence_transformers import SentenceTransformer


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent 

DATASET_FILE = BASE_DIR / "data/processed/evaluation_dataset.json"
OUTPUT_DIR = BASE_DIR / "data/results"
OUTPUT_FILE = OUTPUT_DIR / "flat_rag_evaluation.json"

CHROMA_DIR = BASE_DIR / "data/vector_db/flat_rag"
COLLECTION_NAME = "google_policy_flat_rag"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
LLM_MODEL = "openai/gpt-oss-120b"

TOP_K = 5

VALID_LABELS = {"Covered", "Partial", "Absent"}

load_dotenv(BASE_DIR / ".env")


# --------------------------------------------------
# Load existing resources
# --------------------------------------------------

if not DATASET_FILE.exists():
    raise FileNotFoundError(f"Dataset not found: {DATASET_FILE}")

if not CHROMA_DIR.exists():
    raise FileNotFoundError(f"Flat RAG index not found: {CHROMA_DIR}")

if not os.getenv("GROQ_API_KEY"):
    raise EnvironmentError(
        "GROQ_API_KEY was not found. Check your existing .env file."
    )

with open(DATASET_FILE, "r", encoding="utf-8") as f:
    dataset = json.load(f)

requirements = dataset["requirements"]

if not requirements:
    raise ValueError("The evaluation dataset contains no requirements.")

for requirement in requirements:
    if requirement.get("gold_label") not in VALID_LABELS:
        raise ValueError(
            f"Invalid gold label for {requirement.get('requirement_id')}"
        )

print(f"Requirements loaded: {len(requirements)}")
print("Loading the existing embedding model...")

embedding_model = SentenceTransformer(EMBEDDING_MODEL)

chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))

collection = chroma_client.get_collection(name=COLLECTION_NAME)

if collection.count() == 0:
    raise ValueError("The Flat RAG collection is empty.")

llm_client = Groq(api_key=os.getenv("GROQ_API_KEY"))

print(f"Existing indexed chunks: {collection.count()}")
print(f"Retrieval setting: top {TOP_K}")
print(f"LLM: {LLM_MODEL}")


# --------------------------------------------------
# Retrieval and classification
# --------------------------------------------------

def retrieve_evidence(query):
    """Retrieve the top-k policy chunks from the existing index."""

    query_embedding = embedding_model.encode(
        query,
        normalize_embeddings=True
    ).tolist()

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(TOP_K, collection.count()),
        include=["documents", "metadatas", "distances"]
    )

    evidence = []

    for i, text in enumerate(results["documents"][0]):
        metadata = results["metadatas"][0][i] or {}
        distance = results["distances"][0][i]

        evidence.append({
            "text": text,
            "section_title": metadata.get("section_title", "Unknown"),
            "distance": distance
        })

    return evidence


def classify_requirement(requirement, evidence):
    """Classify a GDPR requirement using retrieved policy evidence."""

    evidence_text = "\n\n".join(
        f"[Evidence {i + 1}] Section: {item['section_title']}\n"
        f"{item['text']}"
        for i, item in enumerate(evidence)
    )

    if not evidence_text:
        evidence_text = "No evidence was retrieved."

    prompt = f"""
You are evaluating a privacy policy against a GDPR disclosure requirement.

GDPR requirement:
{requirement['requirement']}

Evaluation scope:
{requirement.get('evaluation_scope', '')}

Retrieved Google Privacy Policy evidence:
{evidence_text}

Choose exactly one classification:

Covered:
The retrieved evidence clearly satisfies the requirement.

Partial:
The evidence satisfies only part of the requirement, or relevant
information is present but incomplete or ambiguous.

Absent:
The retrieved evidence does not establish that the requirement is met.

Important rules:
- Judge only from the supplied evidence.
- Do not invent policy statements or facts.
- Missing evidence in the retrieved chunks does not prove that the
  information is absent from the full policy.
- Return Absent if the supplied evidence does not establish coverage.
- Return valid JSON only.
- Include a short explanation and refer to the evidence supporting
  your decision.

Return this JSON structure:
{{
  "predicted_label": "Covered, Partial, or Absent",
  "reasoning": "Brief explanation",
  "supporting_evidence_indices": [1]
}}
"""

    response = llm_client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful GDPR privacy-policy evaluator. "
                    "Follow the requested JSON format and do not invent "
                    "evidence."
                )
            },
            {"role": "user", "content": prompt}
        ],
        temperature=0,
        response_format={"type": "json_object"}
    )

    content = response.choices[0].message.content
    result = json.loads(content)

    predicted_label = result.get("predicted_label")

    if predicted_label not in VALID_LABELS:
        raise ValueError(
            f"Unexpected predicted label: {predicted_label!r}"
        )

    indices = result.get("supporting_evidence_indices", [])

    if not isinstance(indices, list):
        indices = []

    valid_indices = [
        i for i in indices
        if isinstance(i, int) and 1 <= i <= len(evidence)
    ]

    result["supporting_evidence_indices"] = valid_indices

    return result


# --------------------------------------------------
# Run evaluation
# --------------------------------------------------

results = []

for position, requirement in enumerate(requirements, start=1):
    requirement_id = requirement["requirement_id"]

    print(
        f"\n[{position}/{len(requirements)}] "
        f"Evaluating {requirement_id}: {requirement['requirement']}"
    )

    query = (
        f"GDPR Article {requirement['gdpr_article']} requirement: "
        f"{requirement['requirement']}. "
        f"{requirement.get('evaluation_scope', '')}"
    )

    try:
        evidence = retrieve_evidence(query)
        prediction = classify_requirement(requirement, evidence)

        record = {
            "requirement_id": requirement_id,
            "requirement": requirement["requirement"],
            "gold_label": requirement["gold_label"],
            "predicted_label": prediction["predicted_label"],
            "correct": (
                prediction["predicted_label"] == requirement["gold_label"]
            ),
            "reasoning": prediction.get("reasoning", ""),
            "supporting_evidence": [
                {
                    "section_title": evidence[i - 1]["section_title"],
                    "text": evidence[i - 1]["text"]
                }
                for i in prediction["supporting_evidence_indices"]
            ],
            "retrieved_chunks": [
                {
                    "section_title": item["section_title"],
                    "text": item["text"],
                    "distance": item["distance"]
                }
                for item in evidence
            ]
        }

        results.append(record)

        print(f"  Gold label:      {record['gold_label']}")
        print(f"  Predicted label: {record['predicted_label']}")
        print(f"  Correct:         {record['correct']}")

    except Exception as exc:
        print(f"  ERROR: {exc}")

        results.append({
            "requirement_id": requirement_id,
            "requirement": requirement["requirement"],
            "gold_label": requirement["gold_label"],
            "predicted_label": None,
            "correct": None,
            "error": str(exc),
            "retrieved_chunks": []
        })

    # Avoid sending requests too rapidly.
    if position < len(requirements):
        time.sleep(1)


# --------------------------------------------------
# Calculate evaluation metrics
# --------------------------------------------------

successful = [
    r for r in results
    if r.get("predicted_label") in VALID_LABELS
]

correct_count = sum(r["correct"] for r in successful)

accuracy = (
    correct_count / len(successful)
    if successful else 0.0
)

confusion_matrix = {
    gold: {
        predicted: 0
        for predicted in sorted(VALID_LABELS)
    }
    for gold in sorted(VALID_LABELS)
}

for record in successful:
    confusion_matrix[record["gold_label"]][
        record["predicted_label"]
    ] += 1

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

evaluation_output = {
    "method": "Flat RAG",
    "llm_model": LLM_MODEL,
    "embedding_model": EMBEDDING_MODEL,
    "top_k": TOP_K,
    "total_requirements": len(requirements),
    "successful_predictions": len(successful),
    "failed_predictions": len(requirements) - len(successful),
    "correct_predictions": correct_count,
    "accuracy": accuracy,
    "confusion_matrix": confusion_matrix,
    "results": results
}

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    json.dump(evaluation_output, f, indent=2, ensure_ascii=False)

print("\n" + "=" * 50)
print("FLAT RAG EVALUATION SUMMARY")
print("=" * 50)
print(f"Total requirements:       {len(requirements)}")
print(f"Successful predictions:   {len(successful)}")
print(f"Failed predictions:       {len(requirements) - len(successful)}")
print(f"Correct predictions:      {correct_count}")
print(f"Accuracy:                 {accuracy:.2%}")
print(f"Results saved to:         {OUTPUT_FILE}")
print("\nConfusion matrix (rows = gold, columns = predicted):")
print(json.dumps(confusion_matrix, indent=2))
import os
from pathlib import Path

import chromadb
from dotenv import load_dotenv
from groq import Groq
from sentence_transformers import SentenceTransformer

# Load environment variables from .env
PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env")

# Configuration
DB_DIR = PROJECT_ROOT / "data" / "vector_db" / "flat_rag"
COLLECTION_NAME = "google_policy_flat_rag"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
LLM_MODEL = "openai/gpt-oss-120b"
TOP_K = 5


def retrieve_evidence(query, collection, embedding_model):
    """Retrieve the most relevant policy chunks for a query."""
    query_embedding = embedding_model.encode(
        query,
        convert_to_numpy=True,
    ).tolist()

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=TOP_K,
        include=["documents", "metadatas", "distances"],
    )

    evidence = []
    for i, chunk_id in enumerate(results["ids"][0]):
        evidence.append(
            {
                "chunk_id": chunk_id,
                "section_title": results["metadatas"][0][i].get(
                    "section_title", "Unknown"
                ),
                "text": results["documents"][0][i],
                "distance": results["distances"][0][i],
            }
        )

    return evidence


def generate_answer(query, evidence, client):
    """Generate an answer based on retrieved evidence."""
    if not evidence:
        return "Insufficient retrieved evidence to answer this requirement."

    evidence_text = "\n\n".join(
        f"[{item['chunk_id']} | {item['section_title']}]\n{item['text']}"
        for item in evidence
    )

    prompt = f"""
You are assisting with a GDPR transparency assessment of Google's Privacy Policy.

Answer the user's requirement using ONLY the supplied policy evidence.
Do not assume that a topic is disclosed if the evidence does not establish it.
Clearly distinguish:
- Covered: the evidence explicitly addresses the requirement.
- Partial: the evidence addresses only some aspects.
- Absent from retrieved evidence: the supplied passages do not establish coverage.

Do not treat "absent from retrieved evidence" as proof that the full policy contains no such disclosure.

Return:
1. Assessment (Covered / Partial / Absent from retrieved evidence)
2. Explanation
3. Supporting evidence, with chunk IDs and section titles
4. Any information that remains undisclosed or uncertain

Requirement:
{query}

Retrieved policy evidence:
{evidence_text}
"""

    response = client.chat.completions.create(
        model=LLM_MODEL,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a careful privacy-policy analyst. "
                    "Ground every claim in the supplied evidence."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        max_completion_tokens=1200,
    )

    return response.choices[0].message.content


def main():
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY was not found. Check that it is set in your .env file."
        )

    client = Groq(api_key=api_key)

    db_client = chromadb.PersistentClient(path=str(DB_DIR))
    collection = db_client.get_collection(COLLECTION_NAME)

    print("Loading local embedding model...")
    embedding_model = SentenceTransformer(EMBEDDING_MODEL)

    print("\nFlat RAG — GDPR transparency assessment")
    print("Enter a requirement, or type 'exit' to quit.")

    while True:
        query = input("\nRequirement: ").strip()

        if query.lower() in {"exit", "quit"}:
            print("Exiting Flat RAG.")
            break

        if not query:
            continue

        evidence = retrieve_evidence(query, collection, embedding_model)

        print("\nGenerating evidence-grounded assessment...")
        answer = generate_answer(query, evidence, client)

        print("\n" + "=" * 70)
        print(answer)
        print("=" * 70)

        print("\nRetrieved chunks:")
        for item in evidence:
            print(
                f"- {item['chunk_id']} | {item['section_title']} "
                f"| distance={item['distance']:.4f}"
            )


if __name__ == "__main__":
    main()
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

PROJECT_ROOT = Path(__file__).resolve().parent
DB_DIR = PROJECT_ROOT / "data" / "vector_db" / "flat_rag"

COLLECTION_NAME = "google_policy_flat_rag"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def main():
    client = chromadb.PersistentClient(path=str(DB_DIR))
    collection = client.get_collection(COLLECTION_NAME)

    model = SentenceTransformer(EMBEDDING_MODEL)

    query = (
        "What information does Google disclose about the purposes "
        "for collecting personal data?"
    )

    query_embedding = model.encode(
        query,
        convert_to_numpy=True,
    ).tolist()

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=5,
        include=["documents", "metadatas", "distances"],
    )

    print(f"\nQuery: {query}")
    print(f"Results returned: {len(results['ids'][0])}")

    for rank, chunk_id in enumerate(results["ids"][0], start=1):
        metadata = results["metadatas"][0][rank - 1]
        text = results["documents"][0][rank - 1]
        distance = results["distances"][0][rank - 1]

        print(f"\n--- Result {rank} ---")
        print(f"Chunk ID: {chunk_id}")
        print(f"Section: {metadata.get('section_title', 'Unknown')}")
        print(f"Distance: {distance:.4f}")
        print(f"Evidence preview: {text[:350].replace(chr(10), ' ')}")


if __name__ == "__main__":
    main()
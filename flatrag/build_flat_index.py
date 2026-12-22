import json
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

# project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CHUNKS_FILE = PROJECT_ROOT / "data" / "processed" / "policy_chunks.json"
DB_DIR = PROJECT_ROOT / "data" / "vector_db" / "flat_rag"

COLLECTION_NAME = "google_policy_flat_rag"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
BATCH_SIZE = 32


def main():
    # Check that the chunk file exists
    if not CHUNKS_FILE.exists():
        raise FileNotFoundError(f"Chunk file not found: {CHUNKS_FILE}")

    with CHUNKS_FILE.open("r", encoding="utf-8") as file:
        chunks = json.load(file)

    if not isinstance(chunks, list) or not chunks:
        raise ValueError("policy_chunks.json must contain a non-empty JSON list.")

    # Validate chunk records before creating the index
    for index, chunk in enumerate(chunks):
        if not isinstance(chunk, dict):
            raise ValueError(f"Chunk {index} is not a JSON object.")

        if not isinstance(chunk.get("text"), str) or not chunk["text"].strip():
            raise ValueError(
                f"Chunk {index} is missing a non-empty 'text' field."
            )

    print(f"Loaded {len(chunks)} policy chunks.")
    print(f"Loading embedding model: {EMBEDDING_MODEL}")

    model = SentenceTransformer(EMBEDDING_MODEL)

    # Create a persistent local ChromaDB database
    DB_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(DB_DIR))

    # Use a fresh collection for a reproducible initial build
    existing = client.get_collection(COLLECTION_NAME) if any(
        c.name == COLLECTION_NAME for c in client.list_collections()
    ) else None

    if existing is not None:
        client.delete_collection(COLLECTION_NAME)

    collection = client.create_collection(
        name=COLLECTION_NAME,
        metadata={"description": "Flat RAG index of Google Privacy Policy chunks"},
    )

    # Embed and insert chunks in batches
    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start : start + BATCH_SIZE]

        texts = [chunk["text"] for chunk in batch]
        embeddings = model.encode(
            texts,
            convert_to_numpy=True,
            show_progress_bar=False,
        ).tolist()

        ids = [
            str(chunk.get("chunk_id", f"policy_chunk_{start + i:04d}"))
            for i, chunk in enumerate(batch)
        ]

        metadatas = []
        for i, chunk in enumerate(batch):
            metadata = {
                key: value
                for key, value in chunk.items()
                if key != "text"
                and isinstance(value, (str, int, float, bool))
            }
            metadata["source"] = "google_privacy_policy"
            metadatas.append(metadata)

        collection.add(
            ids=ids,
            documents=texts,
            embeddings=embeddings,
            metadatas=metadatas,
        )

        print(f"Indexed {min(start + len(batch), len(chunks))}/{len(chunks)} chunks.")

    print("\nFlat RAG index built successfully.")
    print(f"Database directory: {DB_DIR}")
    print(f"Collection: {COLLECTION_NAME}")
    print(f"Stored chunks: {collection.count()}")


if __name__ == "__main__":
    main()
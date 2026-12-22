import os
import json
from pathlib import Path
from typing import Dict
import chromadb

# Base directory of the project (where this file lives)
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Mapping pipeline name -> collection directory
COLLECTION_PATHS = {
    "flat": PROJECT_ROOT / "data" / "vector_db" / "flat_rag",
    "raptor": PROJECT_ROOT / "data" / "vector_db" / "raptor",
    "graph": PROJECT_ROOT / "data" / "vector_db" / "graphrag",
}

# Removed client caching – a fresh PersistentClient is created for each call to avoid stale state.


def get_collection(pipeline: str):
    """Return the Chromadb collection for the given pipeline.
    Creates a PersistentClient if not already cached.
    """
    if pipeline not in COLLECTION_PATHS:
        raise ValueError(f"Unknown pipeline '{pipeline}'. Expected one of {list(COLLECTION_PATHS)}")
    path = COLLECTION_PATHS[pipeline]
    # Ensure directory exists
    path.mkdir(parents=True, exist_ok=True)
    # Always instantiate a fresh PersistentClient for the pipeline directory.
    client = chromadb.PersistentClient(path=str(path))
    # Collection name is consistent with build scripts
    collection_name = {
        "flat": "google_policy_flat_rag",
        "raptor": "google_policy_raptor",
        "graph": "google_policy_graphrag",
    }[pipeline]
    # If collection does not exist, raise informative error
    try:
        collection = client.get_collection(collection_name)
    except Exception as e:
        if pipeline == "graph":
            # Fallback to flat collection using its own client
            fallback_name = "google_policy_flat_rag"
            flat_path = COLLECTION_PATHS["flat"]
            flat_client = chromadb.PersistentClient(path=str(flat_path))
            try:
                collection = flat_client.get_collection(fallback_name)
                print("⚠️ GraphRAG collection not found – falling back to Flat RAG collection.")
                return collection
            except Exception as fe:
                raise FileNotFoundError(
                    "GraphRAG collection not found and fallback to Flat RAG also failed. "
                    "Run the GraphRAG indexing script or ensure the Flat RAG index exists."
                ) from fe
        raise FileNotFoundError(
            f"Chromadb collection '{collection_name}' not found for pipeline '{pipeline}'. "
            "Run the corresponding index‑building script first."
        ) from e
    return collection

def load_json(file_path: Path):
    """Utility to load a JSON file and return the parsed object.
    Raises FileNotFoundError if the path does not exist.
    """
    if not file_path.is_file():
        raise FileNotFoundError(f"JSON file not found: {file_path}")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

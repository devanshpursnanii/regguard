#!/usr/bin/env python3
"""Verify policy chunks and corresponding ChromaDB collection.

Usage:
  python scripts/verify_chunks.py --sample 3 --pipeline flat

The script prints a summary of the JSON chunks and then checks that the
ChromaDB collection for the requested pipeline exists and reports the
number of documents it contains.
"""

import sys, os, json, pathlib, argparse
# Ensure the project root (which contains the 'api' package) is on the import path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Import the helper that returns a collection for a given pipeline
from api.utils import get_collection

CHUNKS_FILE = pathlib.Path(__file__).resolve().parents[1] / "data" / "processed" / "policy_chunks.json"

def check_collection(pipeline: str):
    """Attempt to load the ChromaDB collection for *pipeline* and report its size."""
    try:
        collection = get_collection(pipeline)
        # ``count`` returns the number of records in the collection
        stats = collection.count()
        print(f"✅ Collection for pipeline '{pipeline}' has {stats} documents.")
    except Exception as e:
        print(f"⚠️ Could not access collection for pipeline '{pipeline}': {e}")

def main(sample: int = 3, pipeline: str = "flat"):
    if not CHUNKS_FILE.exists():
        print(f"❌ Chunk file not found: {CHUNKS_FILE}")
        sys.exit(1)

    with CHUNKS_FILE.open("r", encoding="utf-8") as f:
        chunks = json.load(f)

    total = len(chunks)
    print(f"✅ Loaded {total} policy chunks.")
    print("--- Sample chunks (first few) ---")
    for i, chunk in enumerate(chunks[:sample], start=1):
        print(f"Chunk {i}/{total}:")
        print(f"  id: {chunk.get('chunk_id')}")
        print(f"  section: {chunk.get('section_title')}")
        print(f"  page: {chunk.get('page_number')}")
        print(f"  chars: {chunk.get('start_char')}-{chunk.get('end_char')}")
        txt = chunk.get("text", "").replace("\n", " ")
        print(f"  text snippet: {txt[:120]}...\n")

    # Verify the ChromaDB collection for the requested pipeline
    check_collection(pipeline)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify policy chunks and collection.")
    parser.add_argument("--sample", type=int, default=3, help="Number of sample chunks to display")
    parser.add_argument("--pipeline", type=str, default="flat", help="Pipeline name (flat, raptor, graph)")
    args = parser.parse_args()
    main(sample=args.sample, pipeline=args.pipeline)

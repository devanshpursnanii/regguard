import json
import os
import time
from pathlib import Path

import chromadb
import numpy as np
from dotenv import load_dotenv
from groq import Groq
from sentence_transformers import SentenceTransformer
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics.pairwise import cosine_similarity

import random
from groq import RateLimitError, APIConnectionError, APITimeoutError, InternalServerError

load_dotenv()


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_FILE = BASE_DIR / "data/processed/policy_chunks.json"
CHROMA_DIR = BASE_DIR / "data/vector_db/raptor"
TREE_FILE = BASE_DIR / "data/processed/raptor_tree.json"

COLLECTION_NAME = "google_policy_raptor"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
LLM_MODEL = "openai/gpt-oss-120b"

# A cluster must contain at least this many nodes before splitting.
MIN_CLUSTER_SIZE = 4

# Recursion safety limit. Actual depth depends on the tree structure.
MAX_TREE_DEPTH = 5

# Keep API input manageable.
MAX_SUMMARY_CHARS = 18000

BATCH_SIZE = 64

load_dotenv(BASE_DIR / ".env")

# API safety settings
MAX_RETRIES = 6
BASE_RETRY_DELAY = 2.0
MAX_RETRY_DELAY = 60.0

# Conservative pacing between successful summary requests.
# This is a safety measure, not a guarantee of staying under Groq limits.
MIN_SECONDS_BETWEEN_REQUESTS = 3.0

# Stop before making an excessive number of summary calls.
MAX_SUMMARY_REQUESTS = 100

summary_request_count = 0
last_request_time = 0.0


# ============================================================
# VALIDATION
# ============================================================

if not os.getenv("GROQ_API_KEY"):
    raise EnvironmentError(
        "GROQ_API_KEY is missing. Check your existing .env file."
    )

if not CHUNKS_FILE.exists():
    raise FileNotFoundError(f"Policy chunks not found: {CHUNKS_FILE}")

with open(CHUNKS_FILE, "r", encoding="utf-8") as f:
    source_chunks = json.load(f)

if not source_chunks:
    raise ValueError("The policy chunks file is empty.")

print(f"Loaded {len(source_chunks)} source chunks.")


# ============================================================
# MODELS
# ============================================================

print("Loading embedding model...")
embedder = SentenceTransformer(EMBEDDING_MODEL)

llm = Groq(api_key=os.getenv("GROQ_API_KEY"))

def call_groq_with_retry(messages):
    """
    Pace API requests and retry transient failures with exponential backoff.
    Never retries indefinitely.
    """
    global summary_request_count, last_request_time

    if summary_request_count >= MAX_SUMMARY_REQUESTS:
        raise RuntimeError(
            f"Safety limit reached: {MAX_SUMMARY_REQUESTS} "
            "summary requests. Stopping to avoid excessive API usage."
        )

    for attempt in range(MAX_RETRIES + 1):
        # Pace every attempt, including retries.
        elapsed = time.monotonic() - last_request_time
        wait_time = MIN_SECONDS_BETWEEN_REQUESTS - elapsed

        if wait_time > 0:
            time.sleep(wait_time)

        try:
            last_request_time = time.monotonic()
            summary_request_count += 1

            response = llm.chat.completions.create(
            model=LLM_MODEL,
            temperature=0,
            messages=messages,
            timeout=90,
            )

            return response

        except RateLimitError as exc:
            if attempt >= MAX_RETRIES:
                raise

            # Respect the server's Retry-After header when available.
            retry_after = None
            response = getattr(exc, "response", None)

            if response is not None:
                retry_after = response.headers.get("retry-after")

            try:
                delay = float(retry_after) if retry_after else (
                    BASE_RETRY_DELAY * (2 ** attempt)
                )
            except (ValueError, TypeError):
                delay = BASE_RETRY_DELAY * (2 ** attempt)

            delay = min(delay, MAX_RETRY_DELAY)
            delay += random.uniform(0, 1)

            print(
                f"Groq rate limit reached. "
                f"Retry {attempt + 1}/{MAX_RETRIES} in {delay:.1f}s."
            )
            time.sleep(delay)

        except (
            APIConnectionError,
            APITimeoutError,
            InternalServerError,
        ):
            if attempt >= MAX_RETRIES:
                raise

            delay = min(
                BASE_RETRY_DELAY * (2 ** attempt),
                MAX_RETRY_DELAY,
            ) + random.uniform(0, 1)

            print(
                f"Temporary Groq/API error. "
                f"Retry {attempt + 1}/{MAX_RETRIES} in {delay:.1f}s."
            )
            time.sleep(delay)

    raise RuntimeError("Groq request retries exhausted.")


def embed_texts(texts):
    """Create normalized embeddings using the shared embedding model."""
    vectors = embedder.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(vectors, dtype=np.float32)


def summarize_nodes(nodes, node_id):
    """Summarize child nodes with rate-limit protection."""

    parts = []

    for node in nodes:
        section = node.get("section_title", "Unknown")
        text = node.get("text", "")
        parts.append(f"Section: {section}\n{text}")

    combined_text = "\n\n".join(parts)
    combined_text = combined_text[:MAX_SUMMARY_CHARS]

    response = call_groq_with_retry(
        messages=[
            {
                "role": "system",
                "content": (
                    "You summarize source documents faithfully for a "
                    "hierarchical retrieval system. Preserve factual "
                    "details, named entities, purposes of processing, "
                    "categories of data, rights, sources, disclosures, "
                    "and qualifications. Do not infer or invent facts. "
                    "Clearly retain distinctions between different topics."
                ),
            },
            {
                "role": "user",
                "content": (
                    "Summarize the following Google Privacy Policy content "
                    "as a standalone retrieval node. Preserve details that "
                    "could help answer questions about GDPR Articles 13 "
                    "and 14. Do not claim that the policy complies with "
                    "GDPR unless the source explicitly establishes it.\n\n"
                    + combined_text
                ),
            },
        ]
    )

    summary = response.choices[0].message.content

    if not summary or not summary.strip():
        raise ValueError(f"Empty summary returned for {node_id}")

    return summary.strip()


# ============================================================
# RECURSIVE RAPTOR TREE
# ============================================================

tree_nodes = []
next_node_number = 0


def new_node_id(prefix):
    global next_node_number
    node_id = f"{prefix}_{next_node_number:05d}"
    next_node_number += 1
    return node_id


def make_leaf(chunk, index):
    """Create a leaf node from one original policy chunk."""

    node_id = new_node_id("leaf")

    node = {
        "node_id": node_id,
        "node_type": "leaf",
        "level": 0,
        "parent_id": None,
        "child_ids": [],
        "chunk_id": str(chunk.get("chunk_id", f"chunk_{index:04d}")),
        "section_title": str(chunk.get("section_title", "Unknown")),
        "text": chunk["text"],
    }

    tree_nodes.append(node)
    return node


def cluster_indices(vectors, n_clusters):
    """
    Group vectors by cosine similarity.

    Agglomerative clustering builds groups based on semantic proximity.
    """
    if len(vectors) < 2:
        return np.zeros(len(vectors), dtype=int)

    n_clusters = max(1, min(n_clusters, len(vectors) - 1))

    model = AgglomerativeClustering(
        n_clusters=n_clusters,
        metric="cosine",
        linkage="average",
    )

    return model.fit_predict(vectors)


def build_level(nodes, level=0):
    """
    Recursively cluster nodes and summarize each cluster.

    Level 0 contains original policy chunks.
    Level 1 summarizes clusters of original chunks.
    Higher levels summarize clusters of lower-level summaries.
    Recursion ends when a level has one node or the depth limit is reached.
    """

    if len(nodes) <= 1 or level >= MAX_TREE_DEPTH:
        return nodes

    # Avoid making summary nodes for tiny groups.
    if len(nodes) < MIN_CLUSTER_SIZE:
        return nodes

    vectors = embed_texts([node["text"] for node in nodes])

    # Aim for approximately sqrt(N) clusters, with at least two.
    target_clusters = max(2, int(np.ceil(np.sqrt(len(nodes)))))

    labels = cluster_indices(vectors, target_clusters)

    groups = {}

    for index, label in enumerate(labels):
        groups.setdefault(int(label), []).append(nodes[index])

    # If clustering fails to reduce the level, stop safely.
    if len(groups) >= len(nodes):
        return nodes

    parent_nodes = []

    for cluster_number, children in sorted(groups.items()):
        if not children:
            continue

        # Small clusters remain as children of the next level.
        # Each generated parent summarizes its cluster.
        node_id = new_node_id(f"summary_l{level + 1}")

        print(
            f"Summarizing level {level + 1}, cluster {cluster_number + 1}: "
            f"{len(children)} child nodes"
        )

        summary_text = summarize_nodes(children, node_id)

        section_titles = sorted({
            child.get("section_title", "Unknown")
            for child in children
        })

        parent = {
            "node_id": node_id,
            "node_type": "summary",
            "level": level + 1,
            "parent_id": None,
            "child_ids": [child["node_id"] for child in children],
            "chunk_id": None,
            "section_title": ", ".join(section_titles),
            "text": summary_text,
        }

        for child in children:
            child["parent_id"] = node_id

        tree_nodes.append(parent)
        parent_nodes.append(parent)

        # Short pause between summary requests.
        time.sleep(0.3)

    if not parent_nodes:
        return nodes

    # Recursively cluster the summary nodes to create higher levels.
    if len(parent_nodes) >= 2 and level + 1 < MAX_TREE_DEPTH:
        return build_level(parent_nodes, level + 1)

    return parent_nodes


# ============================================================
# BUILD TREE
# ============================================================

print("Creating leaf nodes...")

leaf_nodes = [
    make_leaf(chunk, index)
    for index, chunk in enumerate(source_chunks)
]

print(f"Created {len(leaf_nodes)} leaf nodes.")
print("Building recursive summary hierarchy...")

root_nodes = build_level(leaf_nodes, level=0)

# Persist the tree structure for inspection and reproducibility.
TREE_FILE.parent.mkdir(parents=True, exist_ok=True)

tree_output = {
    "method": "Recursive RAPTOR-style hierarchical retrieval",
    "embedding_model": EMBEDDING_MODEL,
    "llm_model": LLM_MODEL,
    "source_chunk_count": len(source_chunks),
    "max_tree_depth": MAX_TREE_DEPTH,
    "root_node_ids": [node["node_id"] for node in root_nodes],
    "nodes": tree_nodes,
}

with open(TREE_FILE, "w", encoding="utf-8") as f:
    json.dump(tree_output, f, indent=2, ensure_ascii=False)

print(f"Saved tree structure to: {TREE_FILE}")


# ============================================================
# CREATE SEPARATE CHROMADB INDEX
# ============================================================

print("Embedding all tree nodes...")

all_texts = [node["text"] for node in tree_nodes]
all_embeddings = embed_texts(all_texts)

client = chromadb.PersistentClient(path=str(CHROMA_DIR))

# Only the RAPTOR collection is replaced.
# The existing Flat RAG collection is never accessed or modified.
try:
    client.delete_collection(COLLECTION_NAME)
except Exception:
    pass

collection = client.create_collection(
    name=COLLECTION_NAME,
    metadata={
        "description": (
            "Recursive hierarchical retrieval over Google Privacy Policy"
        )
    },
)

print("Writing nodes to ChromaDB...")

for start in range(0, len(tree_nodes), BATCH_SIZE):
    end = min(start + BATCH_SIZE, len(tree_nodes))

    batch_nodes = tree_nodes[start:end]

    collection.add(
        ids=[node["node_id"] for node in batch_nodes],
        documents=[node["text"] for node in batch_nodes],
        metadatas=[
            {
                "node_type": node["node_type"],
                "level": node["level"],
                "parent_id": node["parent_id"] or "",
                "child_ids": json.dumps(node["child_ids"]),
                "chunk_id": node["chunk_id"] or "",
                "section_title": node["section_title"],
            }
            for node in batch_nodes
        ],
        embeddings=all_embeddings[start:end].tolist(),
    )

print("\n" + "=" * 55)
print("RECURSIVE RAPTOR INDEX BUILD COMPLETE")
print("=" * 55)
print(f"Original policy chunks: {len(leaf_nodes)}")
print(f"Total tree nodes:       {len(tree_nodes)}")
print(
    "Summary nodes:         "
    f"{sum(n['node_type'] == 'summary' for n in tree_nodes)}"
)
print(
    "Maximum level built:   "
    f"{max(node['level'] for node in tree_nodes)}"
)
print(f"Root nodes:             {len(root_nodes)}")
print(f"ChromaDB nodes:          {collection.count()}")
print(f"Index directory:        {CHROMA_DIR}")
print(f"Tree file:               {TREE_FILE}")
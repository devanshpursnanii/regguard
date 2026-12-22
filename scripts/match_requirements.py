"""
Create semantic MATCHES relationships between GDPR requirements and Google policy chunks.

Run from the project root:
    python scripts/match_requirements.py

Required .env variables:
    NEO4J_URI=bolt://127.0.0.1:7687
    NEO4J_USERNAME=neo4j
    NEO4J_PASSWORD=...
    NEO4J_DATABASE=regguardgraph
"""

import os
import sys
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from neo4j import GraphDatabase
from sentence_transformers import SentenceTransformer


ROOT = Path(__file__).resolve().parents[1]
TOP_K = 5
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def get_config():
    load_dotenv(ROOT / ".env", override=True)

    uri = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687").strip()
    username = os.getenv("NEO4J_USERNAME", "neo4j").strip()
    password = os.getenv("NEO4J_PASSWORD")
    database = os.getenv("NEO4J_DATABASE", "regguardgraph").strip()

    if not password:
        raise ValueError("NEO4J_PASSWORD is missing from the project .env file.")

    return uri, username, password, database


def fetch_graph_text(session):
    requirements = list(
        session.run(
            """
            MATCH (r:Requirement)
            RETURN r.requirement_id AS id, r.requirement AS text
            ORDER BY r.requirement_id
            """
        )
    )

    chunks = list(
        session.run(
            """
            MATCH (c:PolicyChunk)
            RETURN c.chunk_id AS id, c.text AS text,
                   c.section_id AS section_id,
                   c.section_title AS section_title,
                   c.page_number AS page_number
            ORDER BY c.chunk_id
            """
        )
    )

    requirements = [
        {"id": row["id"], "text": row["text"]}
        for row in requirements
        if row["id"] and row["text"]
    ]
    chunks = [
        {
            "id": row["id"],
            "text": row["text"],
            "section_id": row["section_id"],
            "section_title": row["section_title"],
            "page_number": row["page_number"],
        }
        for row in chunks
        if row["id"] and row["text"]
    ]

    if not requirements:
        raise ValueError("No Requirement nodes with text were found.")
    if not chunks:
        raise ValueError("No PolicyChunk nodes with text were found.")

    return requirements, chunks


def normalize_embeddings(embeddings):
    embeddings = np.asarray(embeddings, dtype=np.float32)
    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    norms = np.maximum(norms, 1e-12)
    return embeddings / norms


def calculate_matches(model, requirements, chunks):
    requirement_texts = [item["text"] for item in requirements]
    chunk_texts = [item["text"] for item in chunks]

    requirement_vectors = model.encode(
        requirement_texts,
        convert_to_numpy=True,
        show_progress_bar=True,
    )
    chunk_vectors = model.encode(
        chunk_texts,
        convert_to_numpy=True,
        show_progress_bar=True,
    )

    requirement_vectors = normalize_embeddings(requirement_vectors)
    chunk_vectors = normalize_embeddings(chunk_vectors)

    # Normalized vectors make the dot product equivalent to cosine similarity.
    similarity_matrix = requirement_vectors @ chunk_vectors.T

    matches = []
    for req_index, requirement in enumerate(requirements):
        ranked_indices = np.argsort(similarity_matrix[req_index])[::-1][:TOP_K]

        for rank, chunk_index in enumerate(ranked_indices, start=1):
            chunk = chunks[int(chunk_index)]
            matches.append(
                {
                    "requirement_id": requirement["id"],
                    "chunk_id": chunk["id"],
                    "similarity": float(similarity_matrix[req_index, chunk_index]),
                    "rank": rank,
                    "model": MODEL_NAME,
                }
            )

    return matches, similarity_matrix


def write_matches(session, matches):
    # Rebuild only semantic matching edges; structural graph relationships remain intact.
    session.run(
        """
        MATCH (:Requirement)-[m:MATCHES]->(:PolicyChunk)
        DELETE m
        """
    ).consume()

    session.run(
        """
        UNWIND $matches AS item
        MATCH (r:Requirement {requirement_id: item.requirement_id})
        MATCH (c:PolicyChunk {chunk_id: item.chunk_id})
        MERGE (r)-[m:MATCHES]->(c)
        SET m.similarity = item.similarity,
            m.rank = item.rank,
            m.embedding_model = item.model
        """,
        matches=matches,
    ).consume()

    # Gold labels are evaluation targets and must not be available to retrieval/prediction.
    session.run(
        """
        MATCH (r:Requirement)
        REMOVE r.gold_label
        """
    ).consume()


def print_match_summary(matches, similarity_matrix, requirements):
    print("\nSemantic matching summary")
    print(f"  Requirements matched: {len(requirements)}")
    print(f"  Policy chunks searched: {similarity_matrix.shape[1]}")
    print(f"  MATCHES relationships created: {len(matches)}")
    print(f"  Top-K per requirement: {TOP_K}")
    print(f"  Embedding model: {MODEL_NAME}")

    print("\nTop candidate per requirement:")
    best_matches = [item for item in matches if item["rank"] == 1]
    for item in best_matches:
        print(
            f"  {item['requirement_id']:<12} -> {item['chunk_id']:<20} "
            f"similarity={item['similarity']:.4f}"
        )


def main():
    driver = None
    try:
        uri, username, password, database = get_config()

        print(f"Connecting to Neo4j database: {database}")
        driver = GraphDatabase.driver(uri, auth=(username, password))
        driver.verify_connectivity(database=database)

        with driver.session(database=database) as session:
            requirements, chunks = fetch_graph_text(session)

        print(f"Loaded {len(requirements)} requirements and {len(chunks)} policy chunks.")
        print(f"Loading embedding model: {MODEL_NAME}")
        model = SentenceTransformer(MODEL_NAME)

        matches, similarity_matrix = calculate_matches(
            model, requirements, chunks
        )

        with driver.session(database=database) as session:
            write_matches(session, matches)

        print_match_summary(matches, similarity_matrix, requirements)
        print("\nSUCCESS: Semantic MATCHES relationships created.")
        return 0

    except Exception as exc:
        print(f"\nERROR: {type(exc).__name__}: {exc}")
        return 1

    finally:
        if driver is not None:
            driver.close()


if __name__ == "__main__":
    sys.exit(main())

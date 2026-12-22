"""
GraphRAG chat endpoint for RegGuard.

Retrieves the most relevant GDPR requirements, traverses their Neo4j MATCHES
relationships, and returns an evidence-grounded answer plus a Mermaid graph.
"""

import os
import re
from functools import lru_cache
from pathlib import Path
from typing import List

import numpy as np
from dotenv import load_dotenv
from fastapi import APIRouter, HTTPException
from neo4j import GraphDatabase
from pydantic import BaseModel, Field
from sentence_transformers import SentenceTransformer

from ..llm import generate_answer
from ..schemas import AnswerResponse, ChunkMetadata


ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", override=True)

router = APIRouter()


class GraphQueryRequest(BaseModel):
    query: str = Field(..., min_length=1)
    top_k: int = Field(5, ge=1, le=15)
    history: List[dict] = Field(default_factory=list)


@lru_cache(maxsize=1)
def get_embedding_model():
    return SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")


def get_neo4j_config():
    uri = os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687").strip()
    username = os.getenv("NEO4J_USERNAME", "neo4j").strip()
    password = os.getenv("NEO4J_PASSWORD")
    database = os.getenv("NEO4J_DATABASE", "regguardgraph").strip()

    if not password:
        raise RuntimeError("NEO4J_PASSWORD is missing from the project .env file.")

    return uri, username, password, database


def retrieve_graph_evidence(query: str, top_k: int):
    """Return retrieved chunks and the requirements that led to them."""

    uri, username, password, database = get_neo4j_config()
    driver = None

    try:
        driver = GraphDatabase.driver(uri, auth=(username, password))
        driver.verify_connectivity(database=database)

        with driver.session(database=database) as session:
            requirements = list(session.run(
                """
                MATCH (r:Requirement)
                RETURN r.requirement_id AS requirement_id,
                       r.requirement AS requirement
                ORDER BY r.requirement_id
                """
            ))

            if not requirements:
                raise RuntimeError("No GDPR Requirement nodes found in Neo4j.")

            model = get_embedding_model()
            query_vector = model.encode(
                query, convert_to_numpy=True, normalize_embeddings=True
            )
            requirement_vectors = model.encode(
                [row["requirement"] for row in requirements],
                convert_to_numpy=True,
                normalize_embeddings=True,
            )

            scores = requirement_vectors @ query_vector
            best_indices = np.argsort(scores)[::-1][:3]

            selected_requirements = [
                {
                    "requirement_id": requirements[int(index)]["requirement_id"],
                    "requirement": requirements[int(index)]["requirement"],
                    "similarity": float(scores[int(index)]),
                }
                for index in best_indices
            ]
            requirement_ids = [
                item["requirement_id"] for item in selected_requirements
            ]

            records = list(session.run(
                """
                UNWIND $requirement_ids AS requirement_id
                MATCH (r:Requirement {requirement_id: requirement_id})
                      -[m:MATCHES]->(c:PolicyChunk)
                OPTIONAL MATCH (s:PolicySection)-[:CONTAINS]->(c)
                RETURN r.requirement_id AS requirement_id,
                       c.chunk_id AS chunk_id,
                       c.text AS text,
                       c.document_id AS document_id,
                       c.section_id AS section_id,
                       c.section_title AS section_title,
                       c.page_number AS page_number,
                       c.start_char AS start_char,
                       c.end_char AS end_char,
                       m.similarity AS similarity,
                       m.rank AS rank
                ORDER BY m.rank ASC, m.similarity DESC
                """,
                requirement_ids=requirement_ids,
            ))

        unique_chunks = {}
        for row in records:
            chunk_id = row["chunk_id"]
            if not chunk_id:
                continue

            item = {
                "chunk_id": chunk_id,
                "document_id": row["document_id"],
                "section_id": row["section_id"],
                "section_title": row["section_title"],
                "page_number": row["page_number"],
                "start_char": row["start_char"],
                "end_char": row["end_char"],
                "text": row["text"] or "",
                "similarity": float(row["similarity"] or 0.0),
                "matched_requirement_id": row["requirement_id"],
            }

            if (
                chunk_id not in unique_chunks
                or item["similarity"] > unique_chunks[chunk_id]["similarity"]
            ):
                unique_chunks[chunk_id] = item

        chunks = sorted(
            unique_chunks.values(),
            key=lambda item: item["similarity"],
            reverse=True,
        )[:top_k]

        return chunks, selected_requirements

    finally:
        if driver is not None:
            driver.close()


def build_chat_query(query: str, history: List[dict]) -> str:
    """Add a short history window to support follow-up questions."""

    turns = []
    for turn in history[-6:]:
        role = turn.get("role")
        content = turn.get("content")
        if (
            role in {"user", "assistant"}
            and isinstance(content, str)
            and content.strip()
        ):
            turns.append(f"{role.upper()}: {content.strip()}")

    if not turns:
        return query

    return (
        "Conversation history (use only to resolve references in the latest question):\n"
        + "\n".join(turns)
        + f"\n\nLatest user question:\n{query}"
    )


def mermaid_safe(value: str) -> str:
    """Make a short label safe for a Mermaid node."""
    value = re.sub(r"\s+", " ", str(value or "")).strip()
    value = value.replace('"', "'")
    return value[:65]


def build_graph_diagram(query: str, requirements: list, chunks: list) -> str:
    """Build a diagram from the actual requirements and chunks retrieved."""

    lines = [
        "flowchart TD",
        f'Q(["User query: {mermaid_safe(query)}"])',
        'MATCH["Semantic matching against GDPR requirements"]',
        "Q --> MATCH",
    ]

    for index, requirement in enumerate(requirements, start=1):
        req_node = f"R{index}"
        req_id = mermaid_safe(requirement["requirement_id"])
        req_text = mermaid_safe(requirement["requirement"])
        lines.append(f'{req_node}["{req_id}: {req_text}"]')
        lines.append(f"MATCH --> {req_node}")

    # Draw each retrieved chunk and its parent policy section.
    section_nodes = {}
    for index, chunk in enumerate(chunks, start=1):
        section_key = chunk.get("section_id") or f"section_{index}"
        section_node = section_nodes.get(section_key)

        if section_node is None:
            section_node = f"S{len(section_nodes) + 1}"
            section_nodes[section_key] = section_node
            section_title = mermaid_safe(chunk.get("section_title") or "Policy section")
            lines.append(f'{section_node}["Policy section: {section_title}"]')

        chunk_node = f"C{index}"
        chunk_id = mermaid_safe(chunk.get("chunk_id") or f"Chunk {index}")
        lines.append(f'{chunk_node}["{chunk_id}"]')

        matched_id = chunk.get("matched_requirement_id")
        matched_index = next(
            (
                i for i, req in enumerate(requirements, start=1)
                if req["requirement_id"] == matched_id
            ),
            None,
        )
        if matched_index is not None:
            lines.append(f"R{matched_index} --> {section_node}")

        lines.append(f"{section_node} --> {chunk_node}")

    return "\n".join(lines)


@router.post("/query", response_model=AnswerResponse)
async def query_graph(request: GraphQueryRequest):
    try:
        chunks, matched_requirements = retrieve_graph_evidence(
            request.query, request.top_k
        )

        if not chunks:
            raise HTTPException(
                status_code=404,
                detail="No linked policy evidence found for this question.",
            )

        context = [
            {
                "text": item["text"],
                "section_title": item["section_title"],
            }
            for item in chunks
        ]

        answer = generate_answer(
            build_chat_query(request.query, request.history),
            context,
        )

        retrieved_chunks = [
            ChunkMetadata(
                chunk_id=item["chunk_id"],
                document_id=item["document_id"],
                section_id=item["section_id"],
                section_title=item["section_title"],
                page_number=item["page_number"],
                start_char=item["start_char"],
                end_char=item["end_char"],
                snippet=item["text"][:500]
                + ("..." if len(item["text"]) > 500 else ""),
            )
            for item in chunks
        ]

        citation_ids = [item.chunk_id for item in retrieved_chunks]
        answer_with_citations = (
            f"{answer}\n\nEvidence chunks: {', '.join(citation_ids)}"
        )

        diagram_md = build_graph_diagram(
            request.query,
            matched_requirements,
            chunks,
        )

        return AnswerResponse(
            answer=answer_with_citations,
            retrieved_chunks=retrieved_chunks,
            model_used="openai/gpt-oss-120b",
            pipeline="graph",
            diagram_md=diagram_md,
        )

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

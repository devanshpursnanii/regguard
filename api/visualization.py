# api/visualization.py
"""Utility to build a Mermaid diagram describing a RAG query flow.
Includes the user query, retrieved chunks (with snippet excerpts),
and the final LLM answer with citations.
"""
from typing import List
from .schemas import ChunkMetadata


def _escape_md(text: str) -> str:
    """Escape text for Mermaid node labels."""

    return (
        text.replace("\\", "\\\\")
        .replace('"', "'")
        .replace("\n", " ")
        .replace("\r", " ")
        .replace("[", "(")
        .replace("]", ")")
    )


def build_rag_diagram(
    query: str,
    pipeline: str,
    chunks: List[ChunkMetadata],
    answer: str,
) -> str:
    """Build a Mermaid flowchart for the RAG query."""

    lines = [
        "flowchart LR",
        f'    Q["{_escape_md(query)}"]',
        f'    Q --> R["Retrieve {len(chunks)} chunks ({pipeline})"]',
    ]

    for idx, chunk in enumerate(chunks, start=1):
        snippet = _escape_md(chunk.snippet[:120])

        lines.append(
            f'    R --> C{idx}["Chunk {idx}: {snippet}"]'
        )

    if chunks:
        lines.append("    R --> LLM[LLM generates answer]")
    else:
        lines.append("    R --> LLM[LLM generates answer]")

    lines.append(
        f'    LLM --> A["{_escape_md(answer[:300])}"]'
    )

    diagram = "\n".join(lines)

    return f"```mermaid\n{diagram}\n```"
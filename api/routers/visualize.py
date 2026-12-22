# api/routers/visualize.py

"""Visualization endpoints for Flat RAG and RAPTOR."""

from typing import List

from fastapi import APIRouter, HTTPException

from ..utils import get_collection
from ..llm import generate_answer
from ..schemas import QueryRequest, AnswerResponse, ChunkMetadata
from ..visualization import build_rag_diagram


router = APIRouter()


def _process(
    pipeline: str,
    request: QueryRequest,
) -> AnswerResponse:
    """Retrieve chunks, generate an answer, and build a diagram."""

    # 1. Get the vector collection
    try:
        collection = get_collection(pipeline)

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    # 2. Retrieve relevant chunks
    try:
        results = collection.query(
            query_texts=[request.query],
            n_results=request.top_k,
            include=["documents", "metadatas"],
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Retrieval failed: {exc}",
        ) from exc

    docs: List[str] = (
        results.get("documents", [[]])[0] or []
    )

    metas: List[dict] = (
        results.get("metadatas", [[]])[0] or []
    )

    # 3. Prepare context and metadata
    context_chunks = []
    retrieved_chunks: List[ChunkMetadata] = []

    for index, doc in enumerate(docs):

        meta = (
            metas[index]
            if index < len(metas)
            else {}
        )

        chunk_id = f"{pipeline}_chunk_{index}"

        context_chunks.append({
            "text": doc,
            **meta,
        })

        retrieved_chunks.append(
            ChunkMetadata(
                chunk_id=chunk_id,
                document_id=meta.get("document_id"),
                section_id=meta.get("section_id"),
                section_title=meta.get("section_title"),
                page_number=meta.get("page_number"),
                start_char=meta.get("start_char"),
                end_char=meta.get("end_char"),
                snippet=(
                    doc[:200] + "..."
                    if len(doc) > 200
                    else doc
                ),
            )
        )

    # 4. Generate answer
    try:
        answer = generate_answer(
            request.query,
            context_chunks,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Answer generation failed: {exc}",
        ) from exc

    # 5. Add citations
    citation_ids = [
        chunk.chunk_id
        for chunk in retrieved_chunks
    ]

    citations_str = ", ".join(citation_ids)

    answer_with_citations = (
        f"{answer}\n\nCitations: {citations_str}"
        if citations_str
        else answer
    )

    # 6. Generate Mermaid diagram
    diagram_md = build_rag_diagram(
        query=request.query,
        pipeline=pipeline,
        chunks=retrieved_chunks,
        answer=answer_with_citations,
    )

    # 7. Return response
    return AnswerResponse(
        answer=answer_with_citations,
        retrieved_chunks=retrieved_chunks,
        model_used="gpt-oss-120b",
        pipeline=pipeline,
        diagram_md=diagram_md,
    )


# IMPORTANT:
# main.py already registers this router with prefix="/visualize".
# Therefore, these decorators must only contain "/flat" and "/raptor".


@router.post(
    "/flat",
    response_model=AnswerResponse,
)
async def visualize_flat(
    request: QueryRequest,
):
    """Run Flat RAG and return its answer and diagram."""

    return _process("flat", request)


@router.post(
    "/raptor",
    response_model=AnswerResponse,
)
async def visualize_raptor(
    request: QueryRequest,
):
    """Run RAPTOR and return its answer and diagram."""

    return _process("raptor", request)
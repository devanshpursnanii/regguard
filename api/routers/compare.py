"""Compare Flat RAG, RAPTOR, and GraphRAG."""

from typing import List

from fastapi import APIRouter, HTTPException

from ..utils import get_collection
from ..llm import generate_answer, judge_answers, judge_three_answers
from ..schemas import QueryRequest, AnswerResponse, ChunkMetadata
from .graph import retrieve_graph_evidence, build_graph_diagram


router = APIRouter()


def _run_pipeline(
    pipeline: str,
    request: QueryRequest,
) -> AnswerResponse:
    """Retrieve evidence and generate one vector-based pipeline answer."""

    collection = get_collection(pipeline)

    results = collection.query(
        query_texts=[request.query],
        n_results=request.top_k,
        include=["documents", "metadatas"],
    )

    docs: List[str] = (
        results.get("documents", [[]])[0] or []
    )

    metas: List[dict] = (
        results.get("metadatas", [[]])[0] or []
    )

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

    answer = generate_answer(
        request.query,
        context_chunks,
    )

    return AnswerResponse(
        answer=answer,
        retrieved_chunks=retrieved_chunks,
        model_used="gpt-oss-120b",
        pipeline=pipeline,
    )


def _run_graph_pipeline(
    request: QueryRequest,
) -> AnswerResponse:
    """Reuse GraphRAG's Neo4j retrieval and answer-generation logic."""

    chunks, matched_requirements = retrieve_graph_evidence(
        request.query,
        request.top_k,
    )

    if not chunks:
        raise RuntimeError(
            "GraphRAG did not retrieve any linked policy evidence."
        )

    context_chunks = [
        {
            "text": item["text"],
            "section_title": item["section_title"],
        }
        for item in chunks
    ]

    answer = generate_answer(
        request.query,
        context_chunks,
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
    if citation_ids:
        answer = f"{answer}\n\nEvidence chunks: {', '.join(citation_ids)}"

    diagram_md = build_graph_diagram(
        request.query,
        matched_requirements,
        chunks,
    )

    return AnswerResponse(
        answer=answer,
        retrieved_chunks=retrieved_chunks,
        model_used="openai/gpt-oss-120b",
        pipeline="graph",
        diagram_md=diagram_md,
    )


def _prepare_judge_chunks(chunks: List[ChunkMetadata]) -> List[dict]:
    """Convert response chunk models into the judge's expected dictionaries."""

    return [
        chunk.model_dump() if hasattr(chunk, "model_dump") else chunk.dict()
        for chunk in chunks
    ]


@router.post("/query", summary="Compare Flat RAG and RAPTOR")
async def compare_all(request: QueryRequest):
    """Run the original two-pipeline comparison and judge."""

    try:

        # 1. Generate both original pipeline responses.
        flat_resp = _run_pipeline(
            "flat",
            request,
        )

        raptor_resp = _run_pipeline(
            "raptor",
            request,
        )

        # 2. Prepare evidence for the original two-way judge.
        flat_chunks = _prepare_judge_chunks(flat_resp.retrieved_chunks)
        raptor_chunks = _prepare_judge_chunks(raptor_resp.retrieved_chunks)

        # 3. Judge Flat RAG and RAPTOR.
        verdict = judge_answers(
            query=request.query,
            flat_answer=flat_resp.answer,
            raptor_answer=raptor_resp.answer,
            flat_chunks=flat_chunks,
            raptor_chunks=raptor_chunks,
        )

        return {
            "flat": flat_resp,
            "raptor": raptor_resp,
            "judge": verdict,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Comparison failed: {exc}",
        ) from exc


@router.post("/query-all", summary="Compare all three RAG pipelines")
async def compare_three(request: QueryRequest):
    """Run Flat RAG, RAPTOR, and GraphRAG, then judge all three."""

    try:

        # 1. Generate each pipeline response exactly once.
        flat_resp = _run_pipeline(
            "flat",
            request,
        )

        raptor_resp = _run_pipeline(
            "raptor",
            request,
        )

        graph_resp = _run_graph_pipeline(
            request,
        )

        # 2. Prepare each pipeline's retrieved evidence.
        flat_chunks = _prepare_judge_chunks(flat_resp.retrieved_chunks)
        raptor_chunks = _prepare_judge_chunks(raptor_resp.retrieved_chunks)
        graph_chunks = _prepare_judge_chunks(graph_resp.retrieved_chunks)

        # 3. Judge all three answers using the new three-way judge.
        verdict = judge_three_answers(
            query=request.query,
            flat_answer=flat_resp.answer,
            raptor_answer=raptor_resp.answer,
            graph_answer=graph_resp.answer,
            flat_chunks=flat_chunks,
            raptor_chunks=raptor_chunks,
            graph_chunks=graph_chunks,
        )

        # 4. Return all pipeline responses and the three-way verdict.
        return {
            "flat": flat_resp,
            "raptor": raptor_resp,
            "graph": graph_resp,
            "judge": verdict,
        }

    except Exception as exc:

        raise HTTPException(
            status_code=500,
            detail=f"Three-pipeline comparison failed: {exc}",
        ) from exc

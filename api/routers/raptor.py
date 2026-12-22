from fastapi import APIRouter, HTTPException
from typing import List

from ..utils import get_collection
from ..llm import generate_answer
from ..schemas import QueryRequest, AnswerResponse, ChunkMetadata

router = APIRouter()

@router.post("/query", response_model=AnswerResponse)
async def query_raptor(request: QueryRequest):
    try:
        collection = get_collection("raptor")
    except FileNotFoundError as e:
        raise HTTPException(status_code=500, detail=str(e))

    results = collection.query(
        query_texts=[request.query],
        n_results=request.top_k,
        include=["documents", "metadatas"],
    )
    docs: List[str] = results.get("documents", [[]])[0]
    metas: List[dict] = results.get("metadatas", [[]])[0]
    ids: List[str] = [f"raptor_chunk_{i}" for i in range(len(docs))]

    context_chunks = []
    retrieved_chunks: List[ChunkMetadata] = []
    for i, doc in enumerate(docs):
        meta = metas[i] if i < len(metas) else {}
        context_chunks.append({"text": doc, **meta})
        retrieved_chunks.append(
            ChunkMetadata(
                chunk_id=ids[i] if i < len(ids) else f"unknown_{i}",
                document_id=meta.get("document_id"),
                section_id=meta.get("section_id"),
                section_title=meta.get("section_title"),
                page_number=meta.get("page_number"),
                start_char=meta.get("start_char"),
                end_char=meta.get("end_char"),
                snippet=doc[:200] + ("..." if len(doc) > 200 else ""),
            )
        )

    # Generate answer using retrieved context
    answer = generate_answer(request.query, context_chunks)
    # Build citation string from retrieved chunk IDs
    citation_ids = [chunk.chunk_id for chunk in retrieved_chunks]
    citations_str = ", ".join(citation_ids)
    answer_with_citations = f"{answer}\n\nCitations: {citations_str}" if citations_str else answer

    return AnswerResponse(
        answer=answer_with_citations,
        retrieved_chunks=retrieved_chunks,
        model_used="gpt-oss-120b",
        pipeline="raptor",
    )

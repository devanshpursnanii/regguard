from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class QueryRequest(BaseModel):
    """Payload for a RAG query."""
    query: str = Field(..., description="User question to answer.")
    top_k: int = Field(5, ge=1, le=20, description="Number of most similar chunks to retrieve.")

class ChunkMetadata(BaseModel):
    """Metadata for a retrieved chunk that will be returned to the frontend."""
    chunk_id: str
    document_id: Optional[str] = None
    section_id: Optional[str] = None
    section_title: Optional[str] = None
    page_number: Optional[int] = None
    start_char: Optional[int] = None
    end_char: Optional[int] = None
    snippet: str = Field(..., description="The text of the chunk (or a trimmed excerpt).")

class AnswerResponse(BaseModel):
    """Response sent back to the client after a query."""
    answer: str = Field(..., description="LLM‑generated answer.")
    retrieved_chunks: List[ChunkMetadata] = Field(..., description="Metadata and snippets of the chunks used for the answer.")
    model_used: str = Field(..., description="Name of the LLM model used for generation.")
    pipeline: str = Field(..., description="Which RAG pipeline produced the answer (flat, raptor, graph).")
    diagram_md: Optional[str] = Field(None, description="Mermaid diagram (markdown) visualising the RAG flow for this query.")

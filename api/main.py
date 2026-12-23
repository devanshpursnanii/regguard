from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import os

from .routers import flat, raptor, graph, info, docs, compare, static, visualize

app = FastAPI(
    title="RegGuard RAG Q&A Service",
    description=(
        "FastAPI backend providing GDPR‑compliance Q&A over three RAG pipelines "
        "(Flat, RAPTOR, GraphRAG) using the gpt-oss-120b model via Groq."
    ),
    version="0.1.0",
)

allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "*").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials="*" not in allowed_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(flat.router, prefix="/flat", tags=["Flat RAG"])
app.include_router(raptor.router, prefix="/raptor", tags=["RAPTOR RAG"])
app.include_router(graph.router, prefix="/graph", tags=["GraphRAG"])
app.include_router(info.router, prefix="/info", tags=["Info"])
app.include_router(docs.router, prefix="/docs", tags=["Docs"])
app.include_router(compare.router, prefix="/compare", tags=["Compare"])
app.include_router(visualize.router, prefix="/visualize", tags=["Visualization"])
app.include_router(static.router, prefix="/static", tags=["Static"])

@app.get("/health", summary="Health check")
async def health_check():
    return {"status": "ok"}

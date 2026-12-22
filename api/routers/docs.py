from fastapi import APIRouter, HTTPException
from pathlib import Path
from ..utils import load_json

router = APIRouter()

@router.get("/", summary="Documentation files")
def list_docs():
    """List available documentation files (PDFs) in the data directory."""
    docs_dir = Path(__file__).resolve().parents[2] / "data"
    try:
        files = [p.name for p in docs_dir.iterdir() if p.is_file() and p.suffix.lower() == ".pdf"]
        return {"documents": files}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{filename}", summary="Get a documentation PDF")
def get_doc(filename: str):
    """Return the raw PDF file content for a given filename.
    FastAPI will serve it as a StreamingResponse.
    """
    docs_dir = Path(__file__).resolve().parents[3] / "data"
    file_path = docs_dir / filename
    if not file_path.is_file() or file_path.suffix.lower() != ".pdf":
        raise HTTPException(status_code=404, detail="Document not found")
    from fastapi.responses import FileResponse
    return FileResponse(str(file_path), media_type="application/pdf", filename=filename)

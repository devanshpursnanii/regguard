from fastapi import APIRouter, HTTPException
from pathlib import Path
from ..utils import load_json

router = APIRouter()

@router.get("/", summary="Static assets info")
def list_static():
    """List files in the static directory (e.g., images, CSS)."""
    static_dir = Path(__file__).resolve().parents[3] / "static"
    try:
        files = [p.name for p in static_dir.iterdir() if p.is_file()]
        return {"static_files": files}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/{filename}", summary="Get a static file")
def get_static(filename: str):
    """Return the raw content of a static file.
    FastAPI will serve it as a FileResponse.
    """
    static_dir = Path(__file__).resolve().parents[3] / "static"
    file_path = static_dir / filename
    if not file_path.is_file():
        raise HTTPException(status_code=404, detail="Static file not found")
    from fastapi.responses import FileResponse
    return FileResponse(str(file_path), filename=filename)

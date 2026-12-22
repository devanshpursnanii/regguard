from fastapi import APIRouter, HTTPException
from pathlib import Path
from ..utils import load_json, PROJECT_ROOT

router = APIRouter()

@router.get("/", summary="Dataset info")
def get_info():
    """Return high-level dataset statistics used in the dashboard header."""
    try:
        data_path = Path(__file__).resolve().parents[2] / "data" / "processed" / "policy_chunks.json"
        chunks = load_json(data_path)
        eval_path = Path(__file__).resolve().parents[2] / "data" / "processed" / "evaluation_dataset.json"
        eval_data = load_json(eval_path)
        return {
            "dataset": "Google Privacy Policy",
            "total_chunks": len(chunks),
            "total_requirements": len(eval_data.get("requirements", [])),
            "reference_document": eval_data.get("reference_document", "GDPR Articles 13 & 14"),
            "example_chunk": chunks[0] if chunks else None,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/evaluation", summary="Pipeline evaluation metrics")
def get_evaluation():
    """Return pipeline_comparison.json for the evaluation/results page."""
    try:
        path = Path(__file__).resolve().parents[2] / "data" / "results" / "pipeline_comparison.json"
        return load_json(path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

"""FastAPI backend for the Test Case Generator."""

import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from excel_exporter import export_summary_sheet
from pdf_parser import extract_text_from_bytes
from rag_service import RAGService
from test_generator import TestGenerator

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
REQUIREMENTS_DIR = DATA_DIR / "requirements"
GENERATED_DIR = DATA_DIR / "generated_tests"
KNOWLEDGE_DIR = DATA_DIR / "knowledge"

for d in (REQUIREMENTS_DIR, GENERATED_DIR, KNOWLEDGE_DIR):
    d.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Test Case Generator API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

rag = RAGService(KNOWLEDGE_DIR)
generator = TestGenerator()

# In-memory job store for generated results
_jobs: dict[str, dict] = {}


class GenerateFromTextRequest(BaseModel):
    requirement_text: str
    feature_name: Optional[str] = None
    categories: Optional[List[str]] = None


class GenerateResponse(BaseModel):
    job_id: str
    test_cases: List[dict]
    analysis: Optional[dict] = None
    excel_path: Optional[str] = None
    message: str


@app.get("/api/health")
def health():
    return {"status": "ok", "openai_configured": generator.client is not None}


@app.post("/api/upload", response_model=GenerateResponse)
async def upload_requirement(
    file: UploadFile = File(...),
    feature_name: Optional[str] = Form(None),
    categories: Optional[str] = Form("positive,negative,boundary,security"),
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    content = await file.read()
    ext = Path(file.filename).suffix.lower()

    if ext == ".pdf":
        requirement_text = extract_text_from_bytes(content)
    elif ext in (".txt", ".md"):
        requirement_text = content.decode("utf-8")
    else:
        raise HTTPException(
            status_code=400,
            detail="Supported formats: PDF, TXT, MD",
        )

    if not requirement_text.strip():
        raise HTTPException(status_code=400, detail="No text extracted from file")

    saved_name = f"{uuid.uuid4().hex}_{file.filename}"
    saved_path = REQUIREMENTS_DIR / saved_name
    saved_path.write_bytes(content)

    cat_list = [c.strip() for c in categories.split(",") if c.strip()]
    rag.index_requirement_file(saved_path, requirement_text)
    rag_context = rag.get_context_for_query(requirement_text)

    analysis = generator.analyze_requirement(requirement_text)
    feature = feature_name or analysis.get("feature", "feature")

    test_cases = generator.generate(
        requirement_text=requirement_text,
        feature_name=feature,
        categories=cat_list,
        rag_context=rag_context,
    )

    job_id = uuid.uuid4().hex
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_name = f"tests_{feature}_{timestamp}.xlsx"
    excel_path = GENERATED_DIR / excel_name

    export_summary_sheet(test_cases, excel_path, requirement_name=file.filename)

    json_path = GENERATED_DIR / f"tests_{feature}_{timestamp}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "job_id": job_id,
                "requirement_file": saved_name,
                "feature": feature,
                "analysis": analysis,
                "test_cases": test_cases,
            },
            f,
            indent=2,
        )

    _jobs[job_id] = {
        "test_cases": test_cases,
        "excel_path": str(excel_path),
        "json_path": str(json_path),
        "feature": feature,
    }

    return GenerateResponse(
        job_id=job_id,
        test_cases=test_cases,
        analysis=analysis,
        excel_path=excel_name,
        message=f"Generated {len(test_cases)} test cases",
    )


@app.post("/api/generate", response_model=GenerateResponse)
async def generate_from_text(body: GenerateFromTextRequest):
    if not body.requirement_text.strip():
        raise HTTPException(status_code=400, detail="Requirement text is empty")

    cat_list = body.categories or ["positive", "negative", "boundary", "security"]
    rag_context = rag.get_context_for_query(body.requirement_text)

    analysis = generator.analyze_requirement(body.requirement_text)
    feature = body.feature_name or analysis.get("feature", "feature")

    test_cases = generator.generate(
        requirement_text=body.requirement_text,
        feature_name=feature,
        categories=cat_list,
        rag_context=rag_context,
    )

    job_id = uuid.uuid4().hex
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_name = f"tests_{feature}_{timestamp}.xlsx"
    excel_path = GENERATED_DIR / excel_name

    export_summary_sheet(test_cases, excel_path, requirement_name=feature)

    json_path = GENERATED_DIR / f"tests_{feature}_{timestamp}.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(
            {
                "job_id": job_id,
                "feature": feature,
                "analysis": analysis,
                "test_cases": test_cases,
            },
            f,
            indent=2,
        )

    _jobs[job_id] = {
        "test_cases": test_cases,
        "excel_path": str(excel_path),
        "json_path": str(json_path),
        "feature": feature,
    }

    return GenerateResponse(
        job_id=job_id,
        test_cases=test_cases,
        analysis=analysis,
        excel_path=excel_name,
        message=f"Generated {len(test_cases)} test cases",
    )


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/api/download/{filename}")
def download_excel(filename: str):
    file_path = GENERATED_DIR / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(
        path=str(file_path),
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@app.get("/api/test-cases")
def list_generated_files():
    files = []
    for p in sorted(GENERATED_DIR.glob("*.xlsx"), key=lambda x: x.stat().st_mtime, reverse=True):
        files.append({"name": p.name, "size": p.stat().st_size})
    return {"files": files}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

"""FastAPI backend for the Test Case Generator."""
#import the necessary libraries
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import List, Optional

#import the necessary modules
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

from excel_exporter import export_summary_sheet
from pdf_parser import extract_text_from_bytes
from rag_service import RAGService
from test_generator import TestGenerator

#set the base directory
BASE_DIR = Path(__file__).resolve().parent.parent
#set the data directory
DATA_DIR = BASE_DIR / "data"
REQUIREMENTS_DIR = DATA_DIR / "requirements"
#set the generated directory
GENERATED_DIR = DATA_DIR / "generated_tests"
#set the knowledge directory
KNOWLEDGE_DIR = DATA_DIR / "knowledge"

#create the directories if they don't exist
for d in (REQUIREMENTS_DIR, GENERATED_DIR, KNOWLEDGE_DIR):
    #create the directory if it doesn't exist
    d.mkdir(parents=True, exist_ok=True)

#create the fastapi app
app = FastAPI(title="Test Case Generator API", version="1.0.0")
#add the cors middleware

app.add_middleware(
    #add the cors middleware
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

#create the rag service
rag = RAGService(KNOWLEDGE_DIR)
#create the test generator
generator = TestGenerator()

# In-memory job store for generated results
#create the in-memory job store
_jobs: dict[str, dict] = {}


#create the generate from text request model
class GenerateFromTextRequest(BaseModel):
    #create the requirement text field
    requirement_text: str
    #create the feature name field
    feature_name: Optional[str] = None
    #create the categories field
    categories: Optional[List[str]] = None


#create the generate response model
    class GenerateResponse(BaseModel):
    #create the job id field
    job_id: str
    #create the test cases field
    test_cases: List[dict]
    #create the analysis field
    analysis: Optional[dict] = None
    #create the excel path field
    excel_path: Optional[str] = None
    #create the message field
    message: str


@app.get("/api/health")
def health():
    #return the health status
    return {"status": "ok", "openai_configured": generator.client is not None}

#create the upload requirement endpoint
@app.post("/api/upload", response_model=GenerateResponse)
async def upload_requirement(
    file: UploadFile = File(...),
    feature_name: Optional[str] = Form(None),
    categories: Optional[str] = Form("positive,negative,boundary,security"),
):
    #if the file is not provided, then raise an error
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")
    #pdf to text conversion
    #read the file
    content = await file.read()
    #get the extension of the file
    ext = Path(file.filename).suffix.lower()
    #if the extension is pdf, then extract the text from the pdf   
    #if the extension is pdf, then extract the text from the pdf
    if ext == ".pdf":
        #extract the text from the pdf
        requirement_text = extract_text_from_bytes(content)
    #if the extension is txt or md, then extract the text from the text file
    elif ext in (".txt", ".md"):
        requirement_text = content.decode("utf-8")
    else:
        raise HTTPException(
            status_code=400,
            detail="Supported formats: PDF, TXT, MD",
        )
    #save the text to a file
    if not requirement_text.strip():
        raise HTTPException(status_code=400, detail="No text extracted from file")

    saved_name = f"{uuid.uuid4().hex}_{file.filename}"
    saved_path = REQUIREMENTS_DIR / saved_name
    saved_path.write_bytes(content)
    #index the requirement file
    cat_list = [c.strip() for c in categories.split(",") if c.strip()]
    #index the requirement file
    rag.index_requirement_file(saved_path, requirement_text)
    #get the context for the requirement
    rag_context = rag.get_context_for_query(requirement_text)
    #analyze the requirement
    analysis = generator.analyze_requirement(requirement_text)
    #get the feature name
    feature = feature_name or analysis.get("feature", "feature")
    #generate the test cases
    test_cases = generator.generate(
        requirement_text=requirement_text,
        feature_name=feature,
        categories=cat_list,
        rag_context=rag_context,
    )
    #save the test cases to a file
    job_id = uuid.uuid4().hex
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_name = f"tests_{feature}_{timestamp}.xlsx"
    excel_path = GENERATED_DIR / excel_name
    #export the test cases to an excel file
    export_summary_sheet(test_cases, excel_path, requirement_name=file.filename)
    #save the test cases to a json file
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

    #save the job to the in-memory job store
    _jobs[job_id] = {
        "test_cases": test_cases,
        "excel_path": str(excel_path),
        "json_path": str(json_path),
        "feature": feature,
    }

    #return the test cases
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
    #get the categories
    cat_list = body.categories or ["positive", "negative", "boundary", "security"]
    rag_context = rag.get_context_for_query(body.requirement_text)
    #get the context for the requirement
    analysis = generator.analyze_requirement(body.requirement_text)
    feature = body.feature_name or analysis.get("feature", "feature")
    #generate the test cases
    test_cases = generator.generate(
        requirement_text=body.requirement_text,
        feature_name=feature,
        categories=cat_list,
        rag_context=rag_context,
    )
    #save the test cases to a file      
    job_id = uuid.uuid4().hex
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    excel_name = f"tests_{feature}_{timestamp}.xlsx"
    excel_path = GENERATED_DIR / excel_name
    #export the test cases to an excel file
    export_summary_sheet(test_cases, excel_path, requirement_name=feature)
    #save the test cases to a json file 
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
    #save the job to the in-memory job store
    _jobs[job_id] = {
        "test_cases": test_cases,
        "excel_path": str(excel_path),
        "json_path": str(json_path),
        "feature": feature,
    }
    #return the test cases
    return GenerateResponse(
        job_id=job_id,
        test_cases=test_cases,
        analysis=analysis,
        excel_path=excel_name,
        message=f"Generated {len(test_cases)} test cases",
    )


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    #get the job from the in-memory job store
    job = _jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.get("/api/download/{filename}")
def download_excel(filename: str):
    #get the file path from the generated directory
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
    #get the list of generated files
    files = []
    for p in sorted(GENERATED_DIR.glob("*.xlsx"), key=lambda x: x.stat().st_mtime, reverse=True):
        files.append({"name": p.name, "size": p.stat().st_size})
    return {"files": files}


if __name__ == "__main__":
    #run the application
    import uvicorn #import the uvicorn library to run the application
    #run the application using the uvicorn library                         
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

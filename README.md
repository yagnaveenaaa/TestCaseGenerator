# Test Case Generator

Generate positive, negative, boundary, and security test cases from requirement text or PDF uploads.

## Project structure

```
frontend/
├── src/components/UploadPage.jsx
├── src/components/TestCaseTable.jsx
├── src/components/DownloadButton.jsx
backend/
├── main.py
├── pdf_parser.py
├── prompt_builder.py
├── test_generator.py
├── excel_exporter.py
├── rag_service.py
data/
├── requirements/
└── generated_tests/
```

## Setup

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
# Edit .env and set OPENAI_API_KEY (optional — fallback generator works without it)
python main.py
```

API runs at http://localhost:8000

### Frontend

```bash
cd frontend
npm install
npm run dev
```

UI runs at http://localhost:5173

## Usage

1. Open the UI and paste a requirement (e.g. login) or upload a PDF/TXT file.
2. Select test categories and click **Generate Test Cases**.
3. Review results in the table; expand rows for steps and expected results.
4. Click **Download Excel** to export.

## API endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check |
| POST | `/api/upload` | Upload PDF/TXT and generate |
| POST | `/api/generate` | Generate from text JSON body |
| GET | `/api/download/{filename}` | Download Excel file |
| GET | `/api/jobs/{job_id}` | Get job result |

## Without OpenAI

If `OPENAI_API_KEY` is not set, the backend uses a rule-based fallback that still produces positive, negative, boundary, and security cases.

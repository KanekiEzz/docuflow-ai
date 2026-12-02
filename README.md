# DocuFlow AI

DocuFlow AI processes invoice PDFs. Implemented components include PDF
validation and ingestion, OCR for pages without embedded text, invoice
extraction with Ollama, and deterministic invoice calculations and validation.
The HTTP API currently exposes health and ingestion endpoints; extraction and
workflow endpoints are not yet available.

## Requirements

- Python 3.12 or 3.13
- [uv](https://docs.astral.sh/uv/) for dependency management
- Ollama for live invoice extraction

PaddleOCR may download model files the first time OCR runs.

## Install

```bash
git clone https://github.com/KanekiEzz/docuflow-ai.git
cd docuflow-ai
uv sync --all-groups
cp .env.example .env
```

## Run the ingestion API

```bash
uv run python -m docuflow.main
```

The development server binds to `127.0.0.1:8000`. Check it with:

```bash
curl http://127.0.0.1:8000/health
```

Submit a PDF as the raw request body and provide its display filename:

```bash
curl --data-binary @./invoice.pdf \
  -H 'Content-Type: application/pdf' \
  'http://127.0.0.1:8000/documents/ingest?filename=invoice.pdf'
```

Uploads are streamed to a temporary file, subject to the 20 MiB file limit,
then removed after ingestion. The response includes extracted text, document
status, OCR page confidence, and structured ingestion errors. This is a local
development API without authentication or production deployment hardening.

## Configuration

Settings are loaded from `.env` and can also be supplied through environment
variables.

| Variable | Default | Purpose |
|---|---:|---|
| `MODEL_NAME` | `qwen3.5:9b` | Ollama model used by invoice extraction |
| `MODEL_BASE_URL` | `http://localhost:11434` | Ollama server URL |
| `OCR_REVIEW_CONFIDENCE_THRESHOLD` | `0.90` | OCR page confidence below which ingestion needs review |
| `MAX_PDF_PAGES` | `200` | Maximum accepted page count |
| `MAX_PDF_PAGE_DIMENSION_POINTS` | `14400` | Maximum width or height for each page, in PDF points |
| `MAX_PDF_RENDERED_PIXELS` | `100000000` | Total estimated pixels for selected OCR pages |
| `OLLAMA_CONNECT_TIMEOUT_SECONDS` | `5` | Ollama HTTP connection timeout |
| `OLLAMA_READ_TIMEOUT_SECONDS` | `120` | Ollama HTTP read and write timeout |
| `OLLAMA_MAX_RETRIES` | `2` | Retries after the first attempt for transient failures only |
| `OLLAMA_RETRY_BACKOFF_SECONDS` | `0.25` | Initial exponential retry delay |

OCR confidence below threshold or unavailable confidence routes the parsed
document to `NEEDS_REVIEW`; it does not reject the document. The file-size
limit is currently a fixed 20 MiB. OCR confidence is an operational signal,
not a calibrated measure of extraction accuracy.

## Implemented pipeline

```text
PDF validation and parsing
  → OCR for pages without embedded text
  → Invoice extraction (Ollama)
  → Deterministic invoice calculations and validation
```

Invoice extraction and validation are callable Python APIs. LangGraph
orchestration, extraction endpoints, persistent human review, and an
end-to-end model evaluation runner remain deferred. The synthetic evaluation
dataset and metric comparison API are deterministic and do not invoke Ollama.

## Monetary calculation policy

Monetary calculations use `Decimal` and round each line's net amount, tax, and
gross amount to two decimal places with `ROUND_HALF_UP` before summing rounded
line values. This fixed two-decimal policy applies regardless of currency;
currency-specific minor-unit precision is not currently supported. Invoice
validation uses an absolute default tolerance of `0.01`: a difference equal to
one cent is accepted, and a larger difference is reported as a mismatch.
Callers may explicitly override the validation tolerance.

## Development

```bash
make test       # Run the test suite
make lint       # Check Python style with Ruff
make format     # Format Python files with Ruff
make check      # Run lint and tests
```

The test suite uses generated temporary PDF fixtures; it does not require the
project's sample PDFs.

## Project layout and status

```text
src/docuflow/
├── agents/       # Invoice extraction and decision scaffolding
├── config/       # Prompts and validated settings
├── evaluation/   # Synthetic invoice ground truth and metric comparison
├── graph/        # LangGraph scaffolding (not implemented)
├── ingestion/    # PDF validation, parsing, and OCR
├── models/       # Document, invoice, line-item, and workflow models
├── nodes/        # Workflow node scaffolding
├── tools/        # Ollama client
└── validation/   # Decimal invoice calculations and validation

tests/            # Focused unit and API tests
```

The current FastAPI application provides health and PDF-ingestion endpoints.
Extraction endpoints, human-review persistence, LangGraph orchestration, and
an end-to-end model evaluation runner remain future work.


```
docuflow/
│
├── ingestion/
│   ├── loader.py
│   ├── pdf_parser.py
│   └── ocr.py
│
├── agents/
│   └── extraction_agent.py
│
├── validation/
│   ├── invoice_validator.py
│   └── calculations.py
│
├── pipeline/
│   ├── invoice_pipeline.py
│   ├── results.py
│   └── errors.py
│
└── models/
    ├── invoice.py
    └── document.py


             START
               |
        [Validate Document]
               |
        [Ingest PDF + OCR]
               |
        [Check Ingestion]
          /          \
       Failed      Continue
         |             |
       [END]    [Extract Invoice]
                       |
                [Validate Invoice]
                       |
                [Decision Agent]
                 /     |      \
              Valid  Review  Invalid
                |      |       |
               END [Human     END
                    Review]
                       |
                 [Apply Review]
                       |
                      END



```



Analyzed pyproject.toml:L1-42
Analyzed main.py:L1-264
Analyzed settings.py:L1-28
Ran list project root and package directory
Analyzed Makefile:L1-50
Analyzed README.md:L1-182
Analyzed .env.example:L1-10
Analyzed workflow.py:L1-37
Analyzed test_main.py:L1-376
Ran list sample invoice PDFs
Analyzed routing.py:L1-18
Analyzed .env:L1-10

Here is how to run **DocuFlow AI** and test its API based on [Makefile](file:///Users/kaneki/kaneki/docuflow-ai/Makefile), [main.py](file:///Users/kaneki/kaneki/docuflow-ai/src/docuflow/main.py), and [test_main.py](file:///Users/kaneki/kaneki/docuflow-ai/tests/test_main.py).

---

### 1. Run the Project

1. **Ensure dependencies are installed** (if you haven't already):
   ```bash
   make install
   ```
   *(Runs `uv sync --all-groups`.)*

2. **Ollama (required only for `/documents/process`)**:
   Your [.env](file:///Users/kaneki/kaneki/docuflow-ai/.env) is configured for `MODEL_BASE_URL=http://localhost:11434` and `MODEL_NAME=qwen3.5:9b`. Make sure Ollama is running and has that model pulled before calling the full processing endpoint (`/health` and `/documents/ingest` work without Ollama):
   ```bash
   ollama serve
   ollama pull qwen3.5:9b
   ```

3. **Start the FastAPI server** (binds to `127.0.0.1:8000`):
   ```bash
   make run
   ```
   *(Runs `uv run python -m docuflow.main`.)*

   For auto-reload during development, you can run uvicorn directly instead:
   ```bash
   uv run uvicorn docuflow.main:app --reload --host 127.0.0.1 --port 8000
   ```
   Once started, interactive Swagger docs are available at `http://127.0.0.1:8000/docs`.

---

### 2. Test the API

#### Option A: Run Automated Tests (No server or Ollama needed)

- **API endpoint tests only** ([test_main.py](file:///Users/kaneki/kaneki/docuflow-ai/tests/test_main.py)):
  ```bash
  uv run pytest tests/test_main.py -v
  ```
  This uses FastAPI's `TestClient` and mocks `process_invoice` for the workflow and review endpoints.
- **Full test suite / lint + tests**:
  ```bash
  make test    # uv run pytest -v
  make check   # ruff lint + pytest
  ```

#### Option B: Test Live Endpoints with `curl`

With `make run` running in another terminal:

1. **Health check** (`GET /health`):
   ```bash
   curl http://127.0.0.1:8000/health
   ```

2. **PDF ingestion only** (`POST /documents/ingest`):
   Note that `/documents/ingest` and `/documents/process` expect the **raw PDF binary body** (not `multipart/form-data`) and a `filename` query parameter ending in `.pdf`. You can test with one of the sample files in `data/invoices/`:
   ```bash
   curl --data-binary @data/invoices/invoice_51109302.pdf \
     -H "Content-Type: application/pdf" \
     "http://127.0.0.1:8000/documents/ingest?filename=invoice_51109302.pdf"
   ```

3. **Full invoice processing workflow** (`POST /documents/process`, requires Ollama):
   ```bash
   curl --data-binary @data/invoices/invoice_51109302.pdf \
     -H "Content-Type: application/pdf" \
     "http://127.0.0.1:8000/documents/process?filename=invoice_51109302.pdf"
   ```
   Check `review_required` and `thread_id` in the JSON response.

4. **Submit a human review** (`POST /documents/reviews/{thread_id}`), when `review_required` is `true`:
   ```bash
   curl -X POST "http://127.0.0.1:8000/documents/reviews/<thread_id>" \
     -H "Content-Type: application/json" \
     -d '{"decision": "approved", "feedback": "Verified totals"}'
   ```
   - `decision` must be `"approved"` or `"rejected"`.
 

 - Note: [workflow.py](file:///Users/kaneki/kaneki/docuflow-ai/src/docuflow/graph/workflow.py#L35-L37) uses `InMemorySaver()`, so paused `thread_id`s are lost if the server restarts.


1. PostgreSQL: where do we use it?
    PostgreSQL is the actual relational database.
    Feature	What PostgreSQL stores
    LangGraph	Checkpoints, workflow state, interrupts
    Users	User-related application records
    Invoices	Invoice number, vendor, totals
    Validation	Findings, status, evidence
    Reviews	Decisions and feedback
    Conversations	Chat history and thread ownership
    RAG	Embeddings through pgvector

2. Supabase: where do we use it?
    Supabase service	Where we'll use it
    Supabase Auth	Signup, login, JWT
    Supabase Database	Hosted PostgreSQL
    Supabase Storage	Store uploaded PDF files
    pgvector	Store and search document embeddings
    Row Level Security	Restrict database records by user




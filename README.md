# DocuFlow AI

DocuFlow AI is a Python application for extracting structured invoice data from PDF files. It combines PDF text extraction and OCR, Ollama-based semantic extraction, and deterministic invoice validation. A FastAPI service exposes ingestion, processing, and human-review endpoints.

This is an actively developed project, not a production-ready service. Authentication, durable PDF storage, and automatic persistence of HTTP processing results are not implemented.

## Current status

| Area | Status | What is present |
|---|---|---|
| PDF ingestion and OCR | Implemented | PDF validation, embedded text extraction, OCR for pages without text, page metadata and confidence, and resource limits |
| Invoice extraction | Implemented | Structured Pydantic output from the configured Ollama model; extraction preserves missing and ambiguous values |
| Calculations and validation | Implemented | Decimal calculations and deterministic validation findings |
| HTTP API | Implemented | Health, ingestion, processing, and review endpoints |
| LangGraph workflow | Implemented, limited routing | Processing and resumable review interrupt; only `NEEDS_REVIEW` results pause for review |
| PostgreSQL workflow checkpoints | Implemented | The API uses LangGraph's PostgreSQL checkpointer; checkpoints are set up at application startup |
| Relational invoice persistence | Partially implemented | SQLAlchemy models, an Alembic migration, repository, and atomic persistence helper exist, but the HTTP workflow does not call them |
| Evaluation | Partially implemented | Synthetic cases and deterministic metrics compare supplied outcomes; no runner calls the model and evaluates it end to end |
| Additional workflow nodes and decision agent | Scaffolded | Placeholder files exist but are empty; the active graph uses the process and review nodes |
| Authentication, user accounts, durable PDF storage, Supabase, RAG | Not implemented | These are not available features in the current repository |

The workflow currently ends for `INVALID` results instead of routing them to human review. A submitted review decision is stored in workflow state; it does not change the pipeline result's status or write a review record to the relational persistence layer.

No additional roadmap items are confirmed by the current source or configuration. The gaps listed below are follow-up areas, not committed roadmap features.

## Architecture

```mermaid
flowchart TD
    Client --> API[FastAPI]
    API -->|POST /documents/ingest| Ingest[PDF validation, text extraction, OCR]
    Ingest --> IngestResponse[Ingestion response]
    API -->|POST /documents/process| Graph[LangGraph workflow]
    Graph --> Pipeline[Python invoice pipeline]
    Pipeline --> Ingest
    Ingest --> Extract[Ollama structured extraction]
    Extract --> Validate[Decimal calculations and validation]
    Validate --> Route{Pipeline status}
    Route -->|needs_review| Interrupt[Human review interrupt]
    Route -->|valid, invalid, or failed| Result[Processing response]
    Interrupt <--> Checkpoint[(PostgreSQL checkpoints)]
    Client -->|POST /documents/reviews/{thread_id}| API
    API -->|resume decision and feedback| Interrupt
    Interrupt --> Result
```

`POST /documents/ingest` runs ingestion directly. `POST /documents/process` runs ingestion, extraction, and validation through the existing Python pipeline inside a small LangGraph workflow. The workflow checkpoints state in PostgreSQL so a paused review can resume after an application restart. The separate SQLAlchemy persistence helper requires a caller-provided durable `storage_key`; it is not connected to uploads or processing requests.

## Technology

- Python 3.12 or 3.13, managed with [uv](https://docs.astral.sh/uv/)
- FastAPI and Uvicorn for HTTP
- PyMuPDF and PaddleOCR for PDF text extraction and OCR
- LangChain and `langchain-ollama` for structured model output from Ollama
- Pydantic for settings, domain models, and API results
- LangGraph with `langgraph-checkpoint-postgres` for workflow state
- PostgreSQL through psycopg; SQLAlchemy and Alembic for the separate invoice persistence layer
- pytest and Ruff for development

PaddleOCR may download model files on its first use. Live invoice extraction requires a reachable Ollama server and the configured model.

## Repository layout

```text
src/docuflow/
├── agents/       # Ollama invoice extraction; decision agent file is empty
├── config/       # Settings and extraction prompt
├── database/     # PostgreSQL checkpoint setup and SQLAlchemy persistence
├── evaluation/   # Synthetic dataset and metric comparison
├── graph/        # Workflow state, routing, and graph definition
├── ingestion/    # PDF validation, parsing, OCR, and batch loading
├── models/       # Document, invoice, line item, party, and workflow models
├── nodes/        # Active process/review nodes and empty node placeholders
├── pipeline/     # Ingestion, extraction, and validation orchestration
├── tools/        # Configured Ollama chat client
└── validation/   # Decimal calculations and invoice rules
migrations/       # Alembic schema migration
tests/            # Unit, API, workflow, and opt-in PostgreSQL integration tests
data/invoices/    # Sample invoice PDFs
```

## Setup

Requirements: Python 3.12 or 3.13, uv, PostgreSQL, and (for processing) Ollama.

```bash
git clone https://github.com/KanekiEzz/docuflow-ai.git
cd docuflow-ai
uv sync --all-groups
cp .env.example .env
```

Edit `.env` and set `DATABASE_URL` to a valid PostgreSQL connection URL. The checked-in example contains placeholder credentials. The API opens a PostgreSQL connection pool and initializes LangGraph checkpoint tables during startup, so PostgreSQL must be available even for the health and ingestion endpoints.

The Makefile's database service targets assume macOS with Homebrew and PostgreSQL 17. Create the database named in `DATABASE_URL` if needed, then apply the relational invoice schema:

```bash
make db-start
make db-ready
createdb docuflow  # only if the database does not already exist
uv run alembic upgrade head
```

The Alembic migration creates the SQLAlchemy invoice and validation tables. LangGraph checkpoint tables are initialized separately by the API's PostgreSQL checkpointer at startup. The current API does not write invoice results to the Alembic-managed tables.

## Configuration

Settings are read from `.env` and environment variables. Values below are the defaults in `src/docuflow/config/settings.py`; `.env.example` includes the primary model, OCR, PDF, Ollama, and database variables. The SQLAlchemy pool and upload-size settings can also be set in `.env` even though they are not listed in the example.

| Variable | Default | Purpose |
|---|---:|---|
| `MODEL_NAME` | `qwen3.5:9b` | Ollama model |
| `MODEL_BASE_URL` | `http://localhost:11434` | Ollama server |
| `DATABASE_URL` | `postgresql://kaneki@localhost:5432/docuflow` in code; placeholder in `.env.example` | PostgreSQL URL used by checkpointing and SQLAlchemy |
| `POSTGRES_POOL_MIN_SIZE` / `POSTGRES_POOL_MAX_SIZE` | `1` / `10` | LangGraph psycopg pool bounds |
| `SQLALCHEMY_POOL_SIZE` / `SQLALCHEMY_MAX_OVERFLOW` | `5` / `5` | SQLAlchemy connection pool bounds |
| `SQLALCHEMY_POOL_TIMEOUT_SECONDS` | `30` | SQLAlchemy pool wait limit |
| `MAX_UPLOAD_SIZE_MB` | `20` | HTTP upload size limit |
| `OCR_REVIEW_CONFIDENCE_THRESHOLD` | `0.90` | OCR page confidence below which ingestion needs review |
| `MAX_PDF_PAGES` | `200` | PDF page-count limit |
| `MAX_PDF_PAGE_DIMENSION_POINTS` | `14400` | Maximum page width or height in PDF points |
| `MAX_PDF_RENDERED_PIXELS` | `100000000` | Pixel budget for pages selected for OCR |
| `OLLAMA_CONNECT_TIMEOUT_SECONDS` | `5` | Ollama connection timeout |
| `OLLAMA_READ_TIMEOUT_SECONDS` | `120` | Ollama read and write timeout |
| `OLLAMA_MAX_RETRIES` | `2` | Retries after the first attempt for transient errors |
| `OLLAMA_RETRY_BACKOFF_SECONDS` | `0.25` | Initial exponential retry delay |

Low or unavailable OCR confidence marks a successfully parsed document `NEEDS_REVIEW`; it does not reject it. OCR confidence is an operational signal, not a calibrated measure of extraction accuracy. The file upload limit is configurable; PDF page, dimension, and OCR render limits are also configurable.

## Run the application

Start Ollama and fetch the configured model when using invoice processing:

```bash
ollama serve
ollama pull qwen3.5:9b
```

Start the API with Uvicorn:

```bash
uv run uvicorn docuflow.main:app --host 127.0.0.1 --port 8000
```

Interactive OpenAPI documentation is available at `http://127.0.0.1:8000/docs`. The Makefile's `run` target currently executes `python -m docuflow.main`, but `main.py` has no module launcher; use the Uvicorn command above.

## HTTP API

All uploads use `multipart/form-data` with a `file` field. The filename must end in `.pdf`; the file is streamed to a temporary path and removed after processing.

| Method and path | Inputs | Behavior |
|---|---|---|
| `GET /health` | — | Returns `{"status":"ok"}`; this is not a database readiness check |
| `POST /documents/ingest` | Multipart `file` | Validates and parses the PDF; returns extracted text, status, page count, OCR details, metadata, and structured errors |
| `POST /documents/process?thread_id=...` | Multipart `file`; required `thread_id` query parameter | Runs the pipeline and returns its result; may pause when the result needs review |
| `POST /documents/reviews/{thread_id}` | JSON `{"decision":"approved"|"rejected","feedback":"..."}` | Resumes a workflow that is waiting for review |

Example ingestion request:

```bash
curl -F 'file=@invoice.pdf;type=application/pdf' \
  http://127.0.0.1:8000/documents/ingest
```

Example processing and review requests:

```bash
curl -F 'file=@invoice.pdf;type=application/pdf' \
  'http://127.0.0.1:8000/documents/process?thread_id=invoice-001'

curl -X POST http://127.0.0.1:8000/documents/reviews/invoice-001 \
  -H 'Content-Type: application/json' \
  -d '{"decision":"approved","feedback":"Reviewed invoice totals."}'
```

The API has no authentication or authorization. Processing calls Ollama. A review can be submitted only while a workflow is paused; valid, invalid, and failed pipeline results currently end without a review interrupt.

Ingestion failures are returned in the ingestion response's `is_success`, `error_code`, and `error_message` fields. Processing returns `thread_id`, `status`, `result`, and `review_pending`. Request-level errors include 422 for an invalid PDF filename or request, 413 for an oversized upload, 404 for an unknown review thread, and 409 when the thread is not waiting for review.

## Tests and code quality

```bash
make test
make test-ingestion
make test-models
make test-validation
make test-pipeline
uv run pytest tests/test_main.py -v
uv run ruff check .
uv run ruff format --check .
```

Most unit, API, and workflow tests use generated fixtures or mocks and do not call Ollama. PostgreSQL integration tests are opt-in and need a configured, migrated database:

```bash
DOCUFLOW_RUN_POSTGRES_INTEGRATION=1 uv run pytest tests/integration -v
```

`make lint` runs Ruff's check and then `ruff check --fix`; the latter can modify Python files. `make check` invokes that target before the test suite. The direct Ruff check shown above does not apply fixes.

## Limitations and follow-up work

- No authentication, authorization, user accounts, or tenant isolation.
- Uploaded PDFs are temporary; no object-storage integration retains source files.
- The relational persistence helper is not called by the HTTP processing flow and requires an external durable storage key.
- The workflow routes only `NEEDS_REVIEW` to a reviewer. Whether and how `INVALID` results should pause remains to be resolved in workflow policy.
- Review decisions and feedback are stored in workflow checkpoint state, but are not connected to the relational invoice persistence layer.
- The evaluation package scores supplied outcomes against a small synthetic dataset; it does not run extraction or provide an end-to-end evaluation command.
- `make run` does not currently start Uvicorn; use the direct Uvicorn command above.
- The local development API has no production deployment hardening or evidence here for production readiness or scalability.

The repository also contains older workflow diagrams under `public/`; use the implementation and this README for current behavior.

## Contributing

Read [AGENTS.md](AGENTS.md) before making changes. Keep the implemented and planned boundaries clear, preserve monetary precision and source-supported values, add or update tests for behavior changes, and avoid modifying unrelated files or sample PDFs.

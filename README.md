# DocuFlow AI

DocuFlow AI processes invoice and purchase-order PDFs. Implemented components
include PDF ingestion with OCR fallback, Pydantic-based invoice and purchase
order extraction, deterministic invoice validation, and explainable PO matching.
The HTTP API currently exposes ingestion only; extraction and workflow endpoints
are not yet available.

## Requirements

- Python 3.12 or 3.13
- [uv](https://docs.astral.sh/uv/) for dependency management
- Ollama for live invoice and PO extraction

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
| `MODEL_NAME` | `qwen3.5:9b` | Ollama model used by extraction functions |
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
  → Invoice or PO extraction (Ollama)
  → Deterministic invoice validation
  → Deterministic PO matching
```

The extraction functions are callable Python APIs but are not exposed through
HTTP yet. Invoice validation and PO matching remain separate outcomes. PO
matching requires an explicit invoice PO reference; no automatic PO lookup is
provided. LangGraph orchestration and production evaluation remain deferred.
A synthetic evaluation dataset and metric-comparison API are available; they
do not invoke Ollama or provide an end-to-end evaluation runner.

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
├── agents/       # Extraction, retrieval, and decision components
├── config/       # Prompts and validated settings
├── evaluation/   # Synthetic ground truth and deterministic metric comparison
├── graph/        # LangGraph scaffolding (not implemented)
├── ingestion/    # PDF validation, parsing, and OCR
├── models/       # Document, invoice, PO, and workflow models
├── nodes/        # Workflow node scaffolding
├── tools/        # Ollama and document search clients
└── validation/   # Decimal invoice validation and PO matching

tests/            # Focused unit and API tests
```

The evaluation API is programmatic: `build_evaluation_dataset()` provides
synthetic cases, and `evaluate_cases(cases, outcomes)` compares supplied
invoice/PO predictions, deterministic validation and matching statuses, and
review-routing decisions. It reports per-field exact-match accuracy and status
accuracy. It does not call an extraction model, measure latency, or represent a
production-quality benchmark; the dataset is intentionally small.

The current FastAPI application provides health and PDF-ingestion endpoints
only. Extraction endpoints, human-review persistence, LangGraph orchestration,
and an end-to-end model evaluation runner remain future work.

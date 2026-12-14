# AGENTS.md — DocuFlow AI

## Project purpose and status

DocuFlow AI extracts structured invoice data from PDF files. The implemented path validates a PDF, reads embedded text, runs PaddleOCR on pages without embedded text, uses an Ollama chat model for semantic extraction, and applies deterministic Python calculations and validation. FastAPI exposes ingestion, processing, and review endpoints.

The project is under active development. Treat the current source and tests as authoritative. Do not infer that a feature works because a module, model, migration, comment, or diagram exists.

| Area | Status | Evidence and boundaries |
|---|---|---|
| PDF ingestion and OCR | Implemented | `ingestion/` validates and parses PDFs, performs OCR on selected pages, returns metadata/confidence, and enforces file/page/render limits. |
| Invoice models and extraction | Implemented | Pydantic models and an Ollama structured-output extractor; tests mock model calls and do not establish live model quality. |
| Calculations and validation | Implemented | Deterministic Decimal arithmetic and validation findings; calculations do not overwrite extracted invoice fields. |
| Python invoice pipeline | Implemented | `pipeline/invoice_pipeline.py` coordinates ingestion, extraction, and validation and returns typed status/results. |
| HTTP API | Implemented | `/health`, `/documents/ingest`, `/documents/process`, and `/documents/reviews/{thread_id}` are defined and covered by API tests using an in-memory checkpointer and mocked processing. |
| LangGraph workflow and human-review interrupt | Implemented, limited routing | The graph calls the existing pipeline, checkpoints state, and can pause/resume review. Only `NEEDS_REVIEW` pauses; `INVALID` and `FAILED` end. |
| PostgreSQL workflow checkpoints | Implemented | The normal app lifespan creates a psycopg pool and `PostgresSaver`, then initializes checkpoint tables. PostgreSQL persistence integration tests are opt-in. |
| Relational invoice persistence | Partially implemented | SQLAlchemy records, Alembic migration, repository, atomic `persist_pipeline_result`, and opt-in integration tests exist. The HTTP workflow does not call this helper. The helper requires a caller-provided durable `storage_key`. |
| Evaluation | Partially implemented | A synthetic dataset and metric comparison for supplied outcomes exist. There is no model-running end-to-end evaluator. |
| Additional workflow nodes and decision agent | Scaffolded | `nodes/extract_invoice.py`, `nodes/validate_document.py`, `nodes/validate_invoice.py`, and `agents/decision_agent.py` are empty. The active graph is in `graph/workflow.py` and uses `nodes/process_invoice.py`, `nodes/review_pending.py`, and `nodes/human_review.py`. |
| Authentication, durable file storage, user records, Supabase, RAG | Not implemented | Do not describe these as available features. |

The business intent is to send invalid or ambiguous invoices to human review rather than automatically reject them. Current routing does not satisfy that intent for `INVALID` results: raise the gap in task summaries and do not silently redesign routing while doing unrelated work. A review's approval/rejection and feedback are recorded in workflow state; they do not change the pipeline result status or write a review record to the relational persistence layer.

No additional roadmap items are confirmed by the current source or configuration. Treat the gaps documented in README as follow-up areas, not committed roadmap features.

## Architecture and module responsibilities

The active processing path is:

1. `main.py` receives a multipart PDF upload, streams it to a temporary file, checks the `.pdf` filename and configured upload size, then removes the temporary file after the request.
2. `ingestion/loader.py` calls file validation and PyMuPDF parsing. Pages without embedded text are sent to PaddleOCR. Low or unavailable OCR confidence, or empty extracted text, sets document status to `NEEDS_REVIEW`.
3. `agents/extraction_agent.py` sends document text and the prompt in `config/prompts.py` to the configured Ollama chat model. It validates structured output with the invoice Pydantic model and clears line net/gross fields unless the source text has an explicit corresponding line-item column.
4. `pipeline/invoice_pipeline.py` coordinates the extraction and validation steps and returns `InvoicePipelineResult`.
5. `validation/calculations.py` computes deterministic derived values; `validation/invoice_validator.py` compares the extracted values to calculations and creates findings.
6. `graph/workflow.py` runs the pipeline node. `graph/routing.py` routes only `NEEDS_REVIEW` to the review interrupt. The API resumes it with a decision and feedback.

The graph checkpointer and invoice-record persistence are separate. The app uses psycopg and LangGraph's PostgreSQL saver for workflow state. SQLAlchemy models and the Alembic migration describe document, invoice, party, line-item, validation-run, finding, and evidence records. `database/persistence.py` can map a pipeline result into those records in one transaction, but nothing in the current HTTP flow invokes it or stores the PDF. Do not claim that processing requests persist invoice records or source documents.

| Package | Responsibility |
|---|---|
| `config/` | Pydantic settings and the extraction prompt |
| `ingestion/` | File validation, PDF resource limits, parsing, OCR, and batch loading |
| `models/` | Document, invoice, party, line-item, and workflow-related data models |
| `agents/` | Ollama invoice extraction and extraction errors; decision agent is empty |
| `pipeline/` | Python processing sequence and result/status schemas |
| `validation/` | Decimal calculations, invoice rules, findings, and evidence types |
| `graph/` | LangGraph state, status routing, and graph definition |
| `nodes/` | Active process/review nodes plus empty placeholders |
| `database/` | PostgreSQL checkpointer, SQLAlchemy models/session helpers, repository, and standalone persistence mapping |
| `evaluation/` | Synthetic expected cases and comparison of caller-provided outcomes; no Ollama invocation |
| `main.py` | FastAPI app factory, lifespan setup, API schemas, and routes |
| `migrations/` | Alembic environment and relational schema revisions |

## API and runtime boundaries

- Upload endpoints use `multipart/form-data` with a field named `file`; they do not accept a raw PDF request body.
- `POST /documents/ingest` runs ingestion without Ollama.
- `POST /documents/process` requires a `thread_id` query parameter and invokes the LangGraph workflow. It requires Ollama for extraction and PostgreSQL for the normal app checkpointer.
- `POST /documents/reviews/{thread_id}` accepts `decision` (`approved` or `rejected`) and optional `feedback`; it is valid only for a workflow waiting at the review interrupt.
- Ingestion failures are returned with `is_success`, `error_code`, and `error_message`; pipeline status is returned in the processing response. Request-level errors include 422 for invalid input/filename, 413 for an oversized upload, 404 for an unknown review thread, and 409 when a thread is not waiting for review.
- `GET /health` returns `{"status":"ok"}` but does not check database or Ollama readiness.
- FastAPI's `/docs` is available when the server is running.
- There is no authentication/authorization layer. Do not imply thread IDs authorize access to user-owned records.
- The main module defines `app = create_app()` but no `__main__` server launcher. `make run` executes `python -m docuflow.main`, which currently does not start a server. Use `uv run uvicorn docuflow.main:app --host 127.0.0.1 --port 8000` for local serving; do not change the application entry point unless it is in task scope.

## Business rules

- Use the LLM for semantic extraction, not calculations or authoritative business decisions.
- Perform financial calculations and validation with deterministic Python logic and `Decimal`; do not use binary floats for monetary values.
- The current calculation policy rounds each line's net, tax, and gross amounts to two decimal places with `ROUND_HALF_UP`, then sums rounded line values. It is not currency-specific.
- The validator uses an absolute default tolerance of `Decimal("0.01")`; callers can override it. A difference of exactly one cent is accepted by current tests.
- Extract only information supported by the document. Missing and ambiguous values remain `None`; do not guess or infer.
- Preserve invoice numbers, tax IDs, and other identifiers as strings. Use `date` for calendar dates.
- Do not confuse `net_amount` and `gross_amount`. A generic/ambiguous Amount column must not be assigned to either. Extraction clears those line-item fields unless the source text establishes an explicit net or gross column.
- Do not calculate missing line-item amounts or document totals during extraction. Deterministic validation may calculate comparison values separately; preserve the extracted invoice values.
- Negative amounts can be valid for credit notes or adjustments. Do not add blanket non-negative constraints.
- Do not automatically reject an invalid invoice. The intended policy is human review, but current graph routing only pauses `NEEDS_REVIEW`; surface this implementation gap rather than quietly changing route semantics.
- OCR confidence below `OCR_REVIEW_CONFIDENCE_THRESHOLD` or missing confidence signals review; it is not a calibrated probability of correctness.

## Coding conventions

- Keep the existing `src/docuflow/` package structure unless an approved change requires otherwise.
- Support Python `>=3.12,<3.14` and dependencies declared in `pyproject.toml`/`uv.lock`. Use uv for dependency management.
- Add type hints to functions and public interfaces. Follow established Pydantic model patterns for domain and result data; use `StrEnum` for string-valued enums where consistent with nearby code.
- Keep prompts in `config/prompts.py` and runtime settings in `config/settings.py`.
- Prefer small functions, existing errors/error codes, and explicit handling of integration failures. Do not silently swallow unexpected exceptions.
- Use `Decimal` for financial values and calculations. Avoid unnecessary dependencies, abstractions, renaming, or refactoring.
- Ruff configuration is in `pyproject.toml` and excludes `notebooks/`. `make lint` runs `ruff check` followed by `ruff check --fix`; the second command may edit source files. `make check` calls `make lint` before tests. Use `uv run ruff check .` for a non-fixing lint check.

## Database and workflow operations

- Copy `.env.example` to `.env` and set `DATABASE_URL` to a real PostgreSQL URL; do not commit `.env` or secrets. Defaults and other setting names are defined in `config/settings.py`.
- The Makefile's `db-start`, `db-stop`, `db-restart`, `db-status`, and `db-ready` targets assume macOS/Homebrew and a `postgresql@17` service.
- Apply the SQLAlchemy relational schema with `uv run alembic upgrade head`. The API checkpointer initializes its own LangGraph checkpoint schema at app startup.
- The standalone SQLAlchemy persistence helper needs an external durable storage reference for `storage_key`. There is no object-storage implementation in this repository.
- Do not replace PostgreSQL checkpoints with in-memory state in the normal app. Tests may inject `InMemorySaver` as the API and workflow tests do.
- Do not broaden graph routing, review semantics, relational persistence, or application lifespan as incidental cleanup. Confirm substantial architectural decisions with the user.

## Testing and quality

Available commands:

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

The integration tests are marked opt-in with `DOCUFLOW_RUN_POSTGRES_INTEGRATION=1` and require a configured PostgreSQL database. Apply the Alembic migration before the invoice-persistence integration tests:

```bash
DOCUFLOW_RUN_POSTGRES_INTEGRATION=1 uv run pytest tests/integration -v
```

Most extraction, API, and workflow tests use mocks or an in-memory checkpointer; passing them does not verify a live Ollama server or PostgreSQL setup. For behavior changes, add/update focused tests and run the relevant test module, then the full suite when the task permits it. Do not report tests as passing unless they were run. For documentation-only changes, check the changed Markdown and verify technical statements against source/configuration without changing application behavior.

## Agent safety and working rules

- Inspect `git status` before editing. Preserve existing staged, unstaged, and untracked work; do not stage unrelated changes.
- Read the relevant implementation and tests before changing behavior or documenting a component as implemented.
- Stay within the user's requested file scope. Do not modify unrelated source, tests, migrations, configuration, or data.
- Do not overwrite, delete, or replace user data or sample PDFs. Never modify `data/invoices/invoice_51109301.pdf`.
- Never expose or commit secrets. Avoid reading local secret files when an example/config source provides the needed information.
- Do not commit, push, or rewrite Git history unless explicitly requested.
- Do not implement features labeled scaffolded, partial, or planned unless requested. Ask before substantial architectural changes or unresolved business-policy choices.
- At completion, summarize changed files, actual behavior changes, relevant validation performed, and any important gaps or uncertainties. Do not claim behavior changed for documentation-only work.

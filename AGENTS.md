# AGENTS.md — DocuFlow AI

## Project purpose

DocuFlow AI processes invoices. It ingests PDF documents, extracts their text,
uses an LLM to extract structured invoice fields, and validates invoice data
with deterministic Python logic. The current HTTP API exposes health and PDF
ingestion endpoints; invoice extraction and validation are currently callable
as Python APIs.

The project is being developed incrementally. Before implementing a new
stage, inspect the existing code and tests. Do not assume planned or scaffolded
components are implemented.

## Current architecture

The intended processing flow is:

1. Ingestion
   - Validate the input PDF.
   - Extract embedded PDF text page by page.
   - Use OCR for pages without embedded text.
   - Return document metadata, extracted text, page count, OCR usage, and
     structured errors.
2. Invoice extraction
   - Use the configured Ollama chat model to extract invoice data.
   - Validate structured output with the invoice Pydantic model.
   - Extract only information supported by the source document.
3. Deterministic validation
   - Use Python for calculations and invoice rules.
   - Do not ask the LLM to calculate totals or taxes.
4. Decision and human review
   - Missing or ambiguous information should remain missing and be routed for
     review where appropriate.
   - Invalid invoices should be routed for human review rather than
     automatically rejected.
5. Workflow orchestration
   - LangGraph is planned to orchestrate the processing stages.
   - Graph state, routing, workflow, and node modules may be scaffolding.
     Inspect their current contents before relying on them.

## Important business and design decisions

- The LLM is used for semantic extraction, not arithmetic or authoritative
  business decisions.
- Calculations and invoice validation must use deterministic Python logic.
- Extract only information explicitly present in the document. Do not invent
  or infer missing values.
- Preserve monetary values with `Decimal`; do not use binary floating-point
  for financial calculations.
- Use `date` for calendar dates and preserve identifiers such as invoice
  numbers and tax IDs as strings.
- Missing or ambiguous information should remain missing (`None`) and be
  routed for review where appropriate.
- Do not confuse `net_amount` with `gross_amount`.
- A generic or ambiguous Amount column must not be assumed to be net or gross.
- Do not calculate missing line-item amounts or document totals during
  extraction.
- Credit notes and adjustments may legitimately contain negative values. Do
  not add blanket non-negative constraints without considering document type
  and business rules.

## Code conventions

- Follow the existing `src/docuflow/` package structure. Do not restructure
  directories without a clear need and explicit approval.
- Use Python 3.12-compatible syntax and dependencies declared in
  `pyproject.toml`.
- Add type hints to functions and public interfaces.
- Use Pydantic models for structured domain and result data where the existing
  project does so.
- Use `StrEnum` for string-valued enumerations when consistent with existing
  code.
- Use `Decimal` for quantities and monetary calculations where precision
  matters.
- Prefer small functions with one clear responsibility.
- Keep prompts in `src/docuflow/config/prompts.py` and configuration in
  `src/docuflow/config/settings.py`, unless an approved architectural change
  says otherwise.
- Use existing custom error types and error codes where appropriate. Do not
  silently swallow unexpected exceptions.
- Avoid unnecessary abstractions, dependencies, renaming, or refactoring.

## Testing and quality

- Add or update tests whenever behavior changes.
- Run the smallest relevant test module first, then run the full test suite
  before reporting a change as complete when the task permits it.
- Do not claim tests passed unless they were actually run.
- Preserve existing test coverage and fixtures unless there is a justified
  reason to change them.
- Include relevant edge cases such as missing fields, ambiguous amounts,
  negative credit-note values, malformed PDFs, and OCR failures.
- Follow the project's Ruff configuration and existing formatting style.

## Working rules for coding agents

- Start by inspecting relevant source files, tests, and current Git status.
- Explain the intended change before broad or architectural modifications.
- Do not modify files outside the requested scope.
- Do not overwrite, delete, or replace user data or PDF samples unless
  explicitly asked.
- Do not modify `data/invoices/invoice_51109301.pdf`; the project owner
  explicitly asked that this PDF be left untouched.
- Do not commit, push, or rewrite Git history unless explicitly requested.
- Do not implement LangGraph prematurely. First complete repository audits,
  resolve agreed findings, and confirm workflow design.
- Distinguish confirmed bugs from optional improvements and questions that
  require a business decision.
- When a requirement is unclear, ask one focused question instead of guessing.
- At the end of a task, summarize changed files, behavior changes, and test
  results.

## Current project status

Implemented areas include PDF ingestion and OCR, invoice models, LLM-based
invoice extraction, deterministic invoice calculations and validation, an
ingestion API, and synthetic invoice evaluation metrics. Graph orchestration,
workflow nodes, persistent human review, extraction endpoints, and an
end-to-end evaluation runner remain planned or scaffolded. Verify current
files before treating them as implemented.

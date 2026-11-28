AGENTS.md --- DocuFlow AI
Project purpose
DocuFlow AI is an intelligent document-processing project focused on
invoices and purchase orders (POs). It ingests PDF documents, extracts
their text, uses an LLM to extract structured fields, validates invoice
data deterministically, and matches invoices against purchase orders.

The project is being developed incrementally. Before implementing a new
stage, inspect the existing code and tests. Do not assume that planned
or scaffolded components are already implemented.
Current architecture
The intended processing flow is:
1. Ingestion
   - Validate the input PDF.
   - Extract embedded PDF text.
   - Use OCR when embedded text is unavailable.
   - Return document metadata, extracted text, page count, OCR usage,
     and structured errors.
2. Extraction
   - Use the configured Ollama chat model to extract invoice or PO
     data.
   - Validate structured output with the corresponding Pydantic
     model.
   - Extract only information supported by the source document.
3. Deterministic validation
   - Use Python for calculations and business rules.
   - Do not ask the LLM to calculate totals, taxes, or matching
     results.
4. Purchase-order matching
   - Match an invoice to a PO using an explicit PO reference.
   - Do not guess or automatically associate a PO when the invoice
     has no explicit PO reference.
   - Keep invoice validation status separate from PO matching status.
5. Workflow orchestration
   - LangGraph is planned to orchestrate the processing stages.
   - The graph state, routing, workflow, and node modules may still
     be scaffolding. Inspect their current contents before relying on
     them.
Important business and design decisions
- The LLM is used for semantic extraction, not arithmetic or
  authoritative business decisions.
- Calculations, invoice validation, and PO matching must be
  deterministic Python logic.
- Extract only information explicitly present in the document. Do not
  invent or infer missing values.
- Preserve monetary values with Decimal; do not use binary
  floating-point for financial calculations.
- Use date for calendar dates and preserve identifiers such as
  invoice numbers, PO numbers, and tax IDs as strings.
- Missing or ambiguous information should remain missing (None) and
  be routed for review where appropriate.
- Do not confuse net_amount with gross_amount.
- A generic or ambiguous Amount column must not be assumed to be net
  or gross.
- Do not calculate missing line-item amounts or document totals during
  extraction.
- Credit notes and adjustments may legitimately contain negative
  values. Do not add blanket non-negative constraints without
  considering document type and business rules.
- Invoice validation and PO matching are separate outcomes.
- Missing information required for a reliable match should result in
  NEEDS_REVIEW, not an invented mismatch.
- An invoice line that cannot be found on the PO is a mismatch under
  the current matching policy.
- An extra PO line should be treated as requiring review under the
  current matching policy.
- Ambiguous line matching should require review.
- Description-based matching may be used when the invoice SKU is
  absent.
- An invalid invoice should be routed to human review rather than
  automatically rejected.
- Do not implement total-level invoice/PO matching unless the project
  owner explicitly defines the policy.
- Keep decision-making and retrieval responsibilities separate from
  extraction and deterministic validation.
Code conventions
- Follow the existing src/docuflow/ package structure. Do not
  restructure directories without a clear need and explicit approval.
- Use Python 3.12-compatible syntax and the dependencies declared in
  pyproject.toml.
- Add type hints to functions and public interfaces.
- Use Pydantic models for structured domain and result data where the
  existing project does so.
- Use StrEnum for string-valued enumerations when consistent with
  existing code.
- Use Decimal for quantities and monetary calculations where
  precision matters.
- Prefer small functions with one clear responsibility.
- Keep prompts in src/docuflow/config/prompts.py and configuration
  in src/docuflow/config/settings.py, unless an approved
  architectural change says otherwise.
- Use the existing custom error types and error codes where
  appropriate. Do not silently swallow unexpected exceptions.
- Avoid unnecessary abstractions, dependencies, renaming, or
  refactoring.
Testing and quality
- Add or update tests whenever behavior changes.
- Run the smallest relevant test module first, then run the full test
  suite before reporting a change as complete.
- Do not claim tests passed unless they were actually run.
- Preserve existing test coverage and fixtures unless there is a
  justified reason to change them.
- Include edge cases for missing fields, ambiguous amounts, negative
  credit-note values, malformed PDFs, OCR failures, and ambiguous PO
  matching where relevant.
- Follow the project's Ruff configuration and existing formatting
  style.
Working rules for coding agents
- Start by inspecting the relevant source files, tests, and current
  Git status.
- Explain the intended change before making broad or architectural
  modifications.
- Do not modify files outside the requested scope.
- Do not overwrite, delete, or replace user data or PDF samples unless
  explicitly asked.
- Do not modify data/invoices/invoice_51109301.pdf; the project
  owner explicitly asked that this PDF be left untouched.
- Do not commit, push, or rewrite Git history unless explicitly
  requested.
- Do not implement LangGraph prematurely. First complete the
  repository audit, resolve agreed findings, and confirm the workflow
  design.
- Distinguish confirmed bugs from optional improvements and questions
  that require a business decision.
- When a requirement is unclear, ask one focused question instead of
  guessing.
- At the end of a task, summarize changed files, behavior changes, and
  test results.
Current project status
The repository is under active development. Existing implemented areas
include PDF ingestion, OCR fallback, Pydantic document/invoice/PO
models, LLM-based extraction, deterministic invoice validation, and PO
matching.

The repository audit is in progress. Some workflow-related modules
(including graph state/routing/workflow and node modules) have been
observed as empty scaffolding. main.py has also been observed without
a defined FastAPI app. Verify current files before treating these as
implemented.

Do not treat this status section as a substitute for inspecting the
current repository. Update this section when the audit is complete and
the implementation changes.
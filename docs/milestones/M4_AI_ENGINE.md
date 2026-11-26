# M4 — AI Categorization and Learning

## Objective

Categorize extracted expenses with transparent confidence and a human review loop that learns user-specific merchant corrections.

## Features

- Lookup order: per-user merchant override → global merchant dictionary → configured LLM provider.
- Replaceable OpenAI/Groq-compatible provider interface; structured JSON output validated against a fixed category schema.
- Record provider/model/version, normalized input references, category, confidence and decision path without logging sensitive raw text.
- Configurable confidence threshold; initial proposed value 0.70 must be validated against the corpus.
- Low-confidence results enter needs-review workflow; users can accept/correct categories.
- Store corrections and update per-user merchant overrides with explicit normalization and conflict rules.
- Admin monitoring for confidence distribution and correction rate, without exposing unnecessary receipt contents.

## Dependencies

M1 category ownership, audit and provider/test patterns; M3 OCR text and review/status flow.

## Relevant modules

backend/app/ai/, backend/app/services/, categories/merchant override/correction schemas and endpoints, workers; frontend review queue, correction controls and category management.

## Database changes

Categories, user/global merchant overrides, correction history, categorization result/provider metadata and review status. Global overrides require audited admin authorization. Avoid storing more OCR/LLM input than product policy requires.

## Testing requirements

- Lookup precedence and per-user override isolation.
- LLM schema parsing, invalid output, timeout, rate/cost guard and provider fallback.
- Confidence routing across threshold boundaries.
- User correction creates audit/correction records and updates only that user's override.
- Prompt regression corpus with expected category and confidence-quality measures.
- Worker idempotency and retry tests.

## Acceptance criteria

- Known merchants are categorized without an LLM call when a valid override/dictionary match exists.
- Every prediction has traceable confidence/provider metadata.
- Low-confidence predictions require review; failures never become silently accepted guesses.
- Corrections are visible, auditable and influence future categorization only within the intended scope.

## Completion checklist

- [x] Deterministic merchant normalization and bounded alias mapping implemented; false-positive validation corpus remains open.
- [x] User-scoped overrides and correction preference loop implemented.
- [x] OpenAI/Groq provider adapters and structured validation implemented; live credentials not verified.
- [ ] Confidence threshold is evidence-based/configurable. It is configurable; corpus calibration remains outstanding.
- [x] Receipt AI review and correction UI implemented; browser verification remains outstanding.
- [x] Aggregate AI quality/review metrics endpoint is admin-gated; admin UI remains open.
- [ ] Privacy, cost and rate-limit tests pass. Payload privacy tests pass; shared rate limits and cost budgets remain M6.

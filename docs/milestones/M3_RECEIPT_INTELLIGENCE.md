# M3 — Receipt Intelligence and OCR

## Objective

Provide secure receipt ingestion and local-capable OCR without blocking HTTP requests, then allow users to review extracted information before it becomes financial data.

## Features

- Image/PDF validation using content sniffing, size/page limits, safe names, and scanning hook.
- Local development storage adapter and private production object-storage adapter.
- Per-user idempotency key, content hash, duplicate warning, and retry-safe processing.
- Redis/Celery processing with upload returning promptly and a status endpoint/polling UI.
- OCR interface with PaddleOCR, Tesseract, and EasyOCR candidates. Benchmark all three on a shared receipt corpus before choosing a default.
- Extract merchant, line items, total, tax, date, currency evidence and field-level confidence.
- User review/correction for low-confidence extraction and suspected duplicates.
- MVP relationship: one receipt to one expense; preserve IDs and avoid accidental duplicate expense creation.

## Dependencies

M0 migration/test foundation; M1 auth, ownership and audit. Introduce minimal queue services in this milestone; M6 hardens operations.

## Relevant modules

backend/app/api/v1/endpoints/receipts.py; services/receipt_service.py, storage_service.py, services/ocr/; models/receipt.py and expense.py; schemas/receipt.py; new worker/tasks/provider modules. Frontend components/receipts/, receipt API client, status hook and review pages.

## Database changes

Receipt content hash, idempotency key, byte size/MIME metadata, OCR provider/version/text, extracted fields/confidence, status/attempt timestamps, duplicate reference, and optional unique expense link. Processing state must be recoverable. Any currency field is explicit; OCR may suggest but must not silently assign a currency to an existing expense.

## Testing requirements

- Reject spoofed MIME, unsupported formats, over-limit files and malformed PDFs.
- Test safe storage keys, private retrieval, idempotent retries and duplicate cases.
- OCR adapter contract tests and golden corpus measuring merchant/date/total/tax field accuracy.
- Benchmark accuracy, CPU latency, memory, startup, model/data footprint and install/deployment reliability for all three providers.
- Mock provider timeouts/errors; test worker retries, duplicate delivery and no duplicate expenses.
- Test per-user receipt isolation and audit events.
- Keep real OCR test corpus anonymized and out of Git unless properly licensed and approved.

## Acceptance criteria

- Upload returns before OCR completes.
- OCR works locally without Google credentials or internet access after approved model setup.
- OCR choice is based on measured project corpus results, not assumptions.
- Users can see status, verify extracted fields and recover from failures.
- Receipt files remain private and duplicate uploads do not silently double count.

## Completion checklist

- [ ] File validation and size controls complete.
- [ ] Storage interface and private access complete.
- [ ] Queue/status lifecycle complete.
- [ ] PaddleOCR/Tesseract/EasyOCR benchmark documented.
- [ ] Default provider selected and rationale recorded.
- [ ] Extraction confidence and review flow complete.
- [ ] Duplicate/idempotency tests pass.
- [ ] One-receipt-per-expense relation enforced and tested.

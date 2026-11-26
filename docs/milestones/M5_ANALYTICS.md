# M5 — Analytics and Reporting

## Objective

Provide reliable financial summaries, trends, recurring-expense insights, tax-oriented reports and exports based only on verified, user-scoped data.

## Features

- Dashboard cards: all-time/period totals, this month, tax deductible, receipts uploaded, pending review.
- Category distribution, monthly trend, top merchants, spending timeline, largest/recent expenses, review queue.
- Search, filters and date ranges with explicit timezone semantics.
- Recurring expense detection using explainable merchant/amount/cadence signals and user confirmation.
- Monthly and tax reports; CSV and PDF export.
- Redis cache only after measurements; invalidate on committed mutations and scope keys by user/currency/filters.
- Multi-currency reporting with no silent cross-currency aggregation.

## Dependencies

M1 audited expenses, currency policy, categories and ownership; M3 receipt and review state; M4 categorization and correction data.

## Relevant modules

New analytics/report API endpoints and services; frontend Dashboard, Reports, charts, tables and query hooks; Redis cache adapter if justified.

## Database changes

Likely indexes for owner/date/category queries based on explain plans. Optional report metadata/cache records only if needed. No materialized totals until consistency and invalidation behavior are proven.

## Testing requirements

- Hand-calculated fixtures for totals, periods, timezones, rounding and deleted records.
- Currency segregation and any explicitly approved conversion source/rate timestamp.
- Tax calculations tied to an agreed jurisdiction and reviewed rules.
- CSV/PDF data, formatting, access isolation and empty reports.
- Recurring detection precision/false positives on representative data.
- Cache invalidation, cache key tenant scoping and query plans.

## Acceptance criteria

- Dashboard totals reconcile with source expenses.
- Reports state period, currency and tax jurisdiction/scope.
- Exports match the API result and contain only authorized records.
- No chart or report silently presents mock or mixed-currency values.

## Completion checklist

- [ ] Summary/category/trend APIs complete.
- [ ] Dashboard components consume live data.
- [ ] Search and date filters are consistent.
- [ ] Monthly/tax reports complete for approved jurisdiction.
- [ ] CSV and PDF exports tested.
- [ ] Recurring expenses are surfaced with explanation.
- [ ] Performance measured; cache/index changes justified.

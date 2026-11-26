# M2 — Frontend Completion

## Objective

Turn the existing dashboard shell and form components into a complete authenticated, accessible, responsive core product.

## Features

- Login and registration forms wired to one agreed backend contract.
- Auth state/session restoration, protected routes, logout, expired-session recovery and 401 handling.
- Keep access token in memory; use the approved secure refresh-cookie flow.
- Complete expense list, search, filters, pagination, details, create/edit and soft-delete confirmation.
- Implement profile and settings pages.
- Add loading, validation, error and empty states, plus first-use onboarding.
- Replace hard-coded API host and display identity with configured/session data.
- Responsive navigation, keyboard operation, labels, focus, contrast, and dark mode.
- Provide a minimal owner-scoped dashboard summary for current expense totals, trends, categories, top merchants and recent records. Keep advanced analytics, tax reports and exports in M5.

## Dependencies

M1 auth, profile, expense, error and pagination contracts.

## Relevant modules

frontend/src/api/, routes/AppRouter.tsx, main.tsx, lib/queryClient.ts, hooks/, pages/Login/, Dashboard/, Expenses/, Profile/, Settings/, Reports/, components/layout/, components/forms/, components/dashboard/, schemas/, types/.

## Database changes

None planned. All user data comes through authenticated APIs.

## Testing requirements

- Unit/component tests for forms, validation, and state transitions.
- API contract tests for request/response/error types.
- Route tests for authenticated, anonymous, expired and logged-out users.
- Verify cache clearing/segregation on logout and account switch.
- E2E tests for register/login and expense CRUD.
- Keyboard, responsive viewport, contrast, accessible labels and focus checks.
- Run lint, TypeScript, and production build; report exact commands/results.

## Acceptance criteria

- No private screen is accessible without a valid authenticated session.
- The core expense workflow works without mock data and communicates errors clearly.
- UI is usable at mobile and desktop sizes and by keyboard.
- Placeholder pages are either implemented or explicitly removed from navigation with product approval.

## Completion checklist

- [ ] Register/login/session/logout complete.
- [ ] Protected routes and 401 handling complete.
- [ ] Expense list/search/filter/page/detail/create/edit/delete complete.
- [ ] Profile and settings functional.
- [ ] Loading/error/empty/onboarding states complete.
- [ ] Responsive, accessibility and dark-mode review complete.
- [ ] Lint/typecheck/build and frontend tests pass.

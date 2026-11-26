from __future__ import annotations

import re
import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.expense import Expense
from app.models.recurring_expense import RecurringExpense, RecurringExpenseEvidence
from app.models.user import User
from app.core.settings import settings
from app.schemas.recurring_expense import (
    RecurrenceCollection,
    RecurrenceCorrection,
    RecurrenceEvidenceItem,
    RecurringExpenseResponse,
)
from app.services.audit_service import record_audit, utcnow


MIN_MATCHES = 3
MAX_SCAN_ROWS = 5000
CADENCE_DAYS: dict[str, tuple[int, int]] = {
    "weekly": (5, 9),
    "monthly": (26, 35),
    "quarterly": (80, 100),
    "yearly": (350, 380),
}
SCAN_DAYS = 8 * 366


@dataclass(frozen=True)
class Candidate:
    merchant_key: str
    currency_code: str
    merchant: str
    interval: str
    expenses: tuple[Expense, ...]
    expected_amount: Decimal
    variation_percent: Decimal
    evidence_level: str


def merchant_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.casefold()).strip()


def _amount_stats(expenses: tuple[Expense, ...]) -> tuple[Decimal, Decimal] | None:
    amounts = [Decimal(row.amount) for row in expenses]
    if any(amount <= 0 for amount in amounts):
        return None
    median = Decimal(str(statistics.median(amounts)))
    tolerance = Decimal(str(settings.recurrence_amount_tolerance_percent)) / Decimal(100)
    if median <= 0 or max(amounts) - min(amounts) > median * tolerance:
        return None
    expected = median.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    variation = ((max(amounts) - min(amounts)) * Decimal(100) / median).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return expected, variation


def detect_candidates(expenses: list[Expense]) -> list[Candidate]:
    grouped: dict[str, list[Expense]] = defaultdict(list)
    for row in expenses:
        currency = getattr(row, "currency_code", None)
        if currency is None:
            continue
        key = merchant_key(row.merchant)
        if key and Decimal(row.amount) > 0:
            grouped[f"{currency}:{key}"].append(row)

    candidates: list[Candidate] = []
    for key, rows in grouped.items():
        rows.sort(key=lambda row: (row.expense_date, row.id))
        for interval, (minimum, maximum) in CADENCE_DAYS.items():
            best: tuple[Expense, ...] = ()
            best_stats: tuple[Decimal, Decimal] | None = None
            for start in range(max(0, len(rows) - MIN_MATCHES + 1)):
                matched = [rows[start]]
                for following in rows[start + 1 :]:
                    gap = (following.expense_date - matched[-1].expense_date).days
                    if gap < minimum:
                        continue
                    if gap > maximum:
                        break
                    proposed = tuple([*matched, following])
                    stats = _amount_stats(proposed)
                    if stats is None:
                        break
                    matched.append(following)
                if len(matched) < MIN_MATCHES:
                    continue
                current = tuple(matched)
                stats = _amount_stats(current)
                if stats and (len(current) > len(best) or (len(current) == len(best) and stats[1] < (best_stats or (Decimal(0), Decimal(100)))[1])):
                    best, best_stats = current, stats
            if best and best_stats:
                merchant = max((row.merchant.strip() for row in best), key=len)
                evidence_level = "strong" if len(best) >= 4 and best_stats[1] <= Decimal("5.00") else "moderate"
                candidates.append(Candidate(key.split(":", 1)[1], key.split(":", 1)[0], merchant, interval, best, *best_stats, evidence_level))
    return candidates


def _explanation(row: RecurringExpense, evidence: list[RecurrenceEvidenceItem]) -> str:
    cadence = row.interval.removesuffix("ly") if row.interval == "weekly" else row.interval
    return (
        f"{len(evidence)} transactions from {row.merchant} follow a {cadence} pattern. "
        f"Their amounts vary by {row.amount_variation_percent}% around the typical amount in {row.currency_code}. "
        "This is a suggestion based only on your recorded transactions and needs your confirmation."
    )


def _build_response(row: RecurringExpense, expenses: list[Expense]) -> RecurringExpenseResponse:
    evidence = [
        RecurrenceEvidenceItem(expense_id=item.id, expense_date=item.expense_date, amount=item.amount, currency_code=item.currency_code)
        for item in expenses
    ]
    return RecurringExpenseResponse(
        id=row.id, merchant=row.merchant, interval=row.interval, status=row.status,
        expected_amount=row.expected_amount, currency_code=row.currency_code, amount_variation_percent=row.amount_variation_percent,
        evidence_level=row.evidence_level, evidence_count=len(evidence),
        first_expense_date=evidence[0].expense_date if evidence else None,
        last_expense_date=evidence[-1].expense_date if evidence else None,
        confirmed_at=row.confirmed_at, explanation=_explanation(row, evidence), supporting_expenses=evidence,
    )


async def _responses(db: AsyncSession, rows: list[RecurringExpense], user_id: int) -> list[RecurringExpenseResponse]:
    evidence_ids = {item.expense_id for row in rows for item in row.evidence}
    expenses = list((await db.scalars(
        select(Expense).where(
            Expense.id.in_(evidence_ids), Expense.user_id == user_id, Expense.deleted_at.is_(None)
        ).order_by(Expense.expense_date, Expense.id)
    )).all()) if evidence_ids else []
    by_id = {expense.id: expense for expense in expenses}
    return [
        _build_response(row, [by_id[item.expense_id] for item in row.evidence if item.expense_id in by_id])
        for row in rows
    ]


async def list_recurring(db: AsyncSession, user: User) -> RecurrenceCollection:
    rows = (await db.scalars(
        select(RecurringExpense).options(selectinload(RecurringExpense.evidence))
        .where(RecurringExpense.user_id == user.id)
        .order_by(RecurringExpense.status, RecurringExpense.merchant_key, RecurringExpense.id)
    )).all()
    items = await _responses(db, list(rows), user.id)
    currencies = {row.currency_code for row in items}
    status = "empty" if not currencies else "configured" if len(currencies) == 1 else "mixed"
    note = "Suggestions are grouped by confirmed currency; unknown-currency expenses are excluded from detection."
    return RecurrenceCollection(items=items, currency_status=status, currency_note=note)


async def detect_recurring(db: AsyncSession, user: User, *, request_id: str | None) -> RecurrenceCollection:
    cutoff = date.today() - timedelta(days=SCAN_DAYS)
    expenses = list((await db.scalars(
        select(Expense).where(
            Expense.user_id == user.id,
            Expense.deleted_at.is_(None),
            Expense.currency_code.is_not(None),
            Expense.expense_date >= cutoff,
        ).order_by(Expense.expense_date, Expense.id).limit(MAX_SCAN_ROWS)
    )).all())
    candidates = detect_candidates(expenses)
    existing = {
        row.pattern_key: row for row in (await db.scalars(
            select(RecurringExpense).options(selectinload(RecurringExpense.evidence))
            .where(RecurringExpense.user_id == user.id)
        )).all()
    }
    detected_keys = {f"{candidate.currency_code}:{candidate.merchant_key}:{candidate.interval}" for candidate in candidates}
    now = utcnow()
    changed = False
    for candidate in candidates:
        key = f"{candidate.currency_code}:{candidate.merchant_key}:{candidate.interval}"
        row = existing.get(key)
        if row is None:
            row = RecurringExpense(
                user_id=user.id, pattern_key=key, merchant_key=candidate.merchant_key,
                merchant=candidate.merchant, interval=candidate.interval, status="suggested",
                currency_code=candidate.currency_code,
                expected_amount=candidate.expected_amount,
                amount_variation_percent=candidate.variation_percent,
                evidence_level=candidate.evidence_level, created_at=now, updated_at=now, evidence=[],
            )
            db.add(row)
            await db.flush()
            existing[key] = row
        elif row.status not in {"suggested", "confirmed"}:
            continue
        else:
            row.merchant = candidate.merchant
            row.amount_variation_percent = candidate.variation_percent
            row.evidence_level = candidate.evidence_level
            if row.status == "suggested":
                row.expected_amount = candidate.expected_amount
                row.interval = candidate.interval
            row.updated_at = now
        candidate_ids = [expense.id for expense in candidate.expenses]
        current_ids = [item.expense_id for item in row.evidence]
        if candidate_ids != current_ids:
            row.evidence.clear()
            row.evidence.extend(
                RecurringExpenseEvidence(expense_id=expense_id) for expense_id in candidate_ids
            )
            changed = True

    for key, row in existing.items():
        if row.status == "suggested" and key not in detected_keys:
            row.status = "inactive"
            row.updated_at = now
            changed = True
    if changed:
        record_audit(db, actor_id=user.id, action="recurrence.detect", resource_type="recurrence_collection",
                     resource_id=user.id, request_id=request_id,
                     metadata={"suggestion_count": len(candidates)})
    await db.commit()
    return await list_recurring(db, user)


async def _owned_record(db: AsyncSession, user: User, recurring_id: int) -> RecurringExpense | None:
    return await db.scalar(
        select(RecurringExpense).options(selectinload(RecurringExpense.evidence)).where(
            RecurringExpense.id == recurring_id, RecurringExpense.user_id == user.id
        )
    )


async def confirm_recurring(
    db: AsyncSession, user: User, recurring_id: int, correction: RecurrenceCorrection, *, request_id: str | None
) -> RecurringExpenseResponse | None:
    row = await _owned_record(db, user, recurring_id)
    if row is None:
        return None
    if row.status != "suggested":
        raise ValueError("Only a suggested recurring expense can be confirmed.")
    if correction.interval is not None:
        row.interval = correction.interval
    if correction.expected_amount is not None:
        row.expected_amount = correction.expected_amount
    row.status = "confirmed"
    row.confirmed_at = row.updated_at = utcnow()
    record_audit(db, actor_id=user.id, action="recurrence.confirm", resource_type="recurring_expense",
                 resource_id=row.id, request_id=request_id,
                 metadata={"interval": row.interval, "expected_amount": str(row.expected_amount)})
    await db.commit()
    row = await _owned_record(db, user, recurring_id)
    return (await _responses(db, [row], user.id))[0] if row else None


async def dismiss_recurring(db: AsyncSession, user: User, recurring_id: int, *, request_id: str | None) -> bool:
    row = await _owned_record(db, user, recurring_id)
    if row is None:
        return False
    if row.status != "suggested":
        raise ValueError("Only a suggested recurring expense can be dismissed.")
    row.status, row.updated_at = "dismissed", utcnow()
    record_audit(db, actor_id=user.id, action="recurrence.dismiss", resource_type="recurring_expense",
                 resource_id=row.id, request_id=request_id)
    await db.commit()
    return True


async def update_confirmed_recurring(
    db: AsyncSession, user: User, recurring_id: int, correction: RecurrenceCorrection, *, request_id: str | None
) -> RecurringExpenseResponse | None:
    row = await _owned_record(db, user, recurring_id)
    if row is None:
        return None
    if row.status != "confirmed":
        raise ValueError("Only a confirmed recurring expense can be corrected.")
    if correction.interval is not None:
        row.interval = correction.interval
    if correction.expected_amount is not None:
        row.expected_amount = correction.expected_amount
    if not correction.model_fields_set:
        raise ValueError("Provide an interval or expected_amount correction.")
    row.updated_at = utcnow()
    record_audit(db, actor_id=user.id, action="recurrence.correct", resource_type="recurring_expense",
                 resource_id=row.id, request_id=request_id,
                 metadata={"fields": sorted(correction.model_fields_set)})
    await db.commit()
    row = await _owned_record(db, user, recurring_id)
    return (await _responses(db, [row], user.id))[0] if row else None


async def deactivate_recurring(db: AsyncSession, user: User, recurring_id: int, *, request_id: str | None) -> bool:
    row = await _owned_record(db, user, recurring_id)
    if row is None:
        return False
    if row.status != "confirmed":
        raise ValueError("Only a confirmed recurring expense can be deactivated.")
    row.status, row.updated_at = "inactive", utcnow()
    record_audit(db, actor_id=user.id, action="recurrence.deactivate", resource_type="recurring_expense",
                 resource_id=row.id, request_id=request_id)
    await db.commit()
    return True

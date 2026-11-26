from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai import AIAnalysis
from app.models.expense import Expense
from app.models.receipt import Receipt
from app.models.user import User
from app.schemas.reports import (
    CategoryReport,
    CategoryReportRow,
    ExpenseReportPage,
    MerchantReport,
    MerchantReportRow,
    ReportExpense,
    ReportOverview,
    TaxSummary,
    TrendPoint,
    TrendReport,
    CurrencyTotal,
)

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


@dataclass(frozen=True)
class ReportQuery:
    period: str
    start_date: date
    end_date: date
    category: str | None = None
    merchant: str | None = None
    search: str | None = None
    page: int = 1
    page_size: int = 25
    sort_by: str = "expense_date"
    direction: str = "desc"


def _month_start(value: date) -> date:
    return value.replace(day=1)


def _shift_month(value: date, months: int) -> date:
    index = value.year * 12 + value.month - 1 + months
    year, month_index = divmod(index, 12)
    month = month_index + 1
    return date(year, month, min(value.day, calendar.monthrange(year, month)[1]))


def resolve_period(period: str, start: date | None, end: date | None, *, today: date | None = None) -> tuple[date, date]:
    current = today or date.today()
    month = _month_start(current)
    if period == "custom":
        if start is None or end is None:
            raise ValueError("Custom reports require both start_date and end_date.")
        low, high = start, end
    elif period == "this_month":
        low, high = month, current
    elif period == "last_month":
        high = month - timedelta(days=1)
        low = _month_start(high)
    elif period == "last_3_months":
        low, high = _shift_month(month, -2), current
    elif period == "last_6_months":
        low, high = _shift_month(month, -5), current
    elif period == "this_year":
        low, high = date(current.year, 1, 1), current
    elif period == "last_year":
        low, high = date(current.year - 1, 1, 1), date(current.year - 1, 12, 31)
    else:
        raise ValueError("Unsupported reporting period.")
    if low > high:
        raise ValueError("start_date must be on or before end_date.")
    try:
        ten_year_limit = low.replace(year=low.year + 10)
    except ValueError:
        ten_year_limit = low.replace(year=low.year + 10, day=28)
    if high > ten_year_limit:
        raise ValueError("Reporting ranges cannot exceed ten years.")
    return low, high


def _merchant_expression():
    corrected = Receipt.corrected_fields["merchant"].as_string()
    return func.coalesce(
        func.nullif(func.trim(corrected), ""),
        func.nullif(func.trim(AIAnalysis.normalized_merchant), ""),
        func.nullif(func.trim(Expense.merchant), ""),
        "Unknown merchant",
    )


def _joins():
    return Expense.__table__.outerjoin(Receipt, and_(Receipt.expense_id == Expense.id, Receipt.user_id == Expense.user_id)).outerjoin(
        AIAnalysis, and_(AIAnalysis.receipt_id == Receipt.id, AIAnalysis.user_id == Expense.user_id)
    )


def _conditions(user: User, query: ReportQuery, *, include_category: bool = True):
    conditions = [
        Expense.user_id == user.id,
        Expense.deleted_at.is_(None),
        Expense.expense_date >= query.start_date,
        Expense.expense_date <= query.end_date,
    ]
    if include_category and query.category:
        if query.category.lower() == "uncategorized":
            conditions.append(or_(Expense.category.is_(None), func.trim(Expense.category) == ""))
        else:
            conditions.append(Expense.category == query.category)
    if query.merchant:
        conditions.append(_merchant_expression().ilike(f"%{query.merchant.strip()}%"))
    if query.search:
        term = f"%{query.search.strip()}%"
        conditions.append(or_(Expense.merchant.ilike(term), Expense.category.ilike(term), Expense.notes.ilike(term), _merchant_expression().ilike(term)))
    return conditions


def _money(value) -> Decimal:
    if value is None:
        return ZERO
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def _percent(part: Decimal, total: Decimal) -> Decimal:
    if total == 0:
        return ZERO
    return (part * Decimal("100") / total).quantize(CENT, rounding=ROUND_HALF_UP)


def _previous_window(query: ReportQuery) -> tuple[date, date]:
    if query.period == "this_month":
        return _shift_month(query.start_date, -1), _shift_month(query.end_date, -1)
    if query.period == "last_month":
        end = query.start_date - timedelta(days=1)
        return _month_start(end), end
    if query.period in {"last_3_months", "last_6_months"}:
        months = 3 if query.period == "last_3_months" else 6
        return _shift_month(query.start_date, -months), query.start_date - timedelta(days=1)
    if query.period == "this_year":
        return date(query.start_date.year - 1, 1, 1), _shift_month(query.end_date, -12)
    if query.period == "last_year":
        return date(query.start_date.year - 1, 1, 1), date(query.start_date.year - 1, 12, 31)
    days = (query.end_date - query.start_date).days + 1
    previous_end = query.start_date - timedelta(days=1)
    return previous_end - timedelta(days=days - 1), previous_end


class ReportingService:
    @staticmethod
    async def _currency_totals(db: AsyncSession, user: User, query: ReportQuery, *, start: date | None = None, end: date | None = None) -> list[CurrencyTotal]:
        local = ReportQuery(**{**query.__dict__, "start_date": start or query.start_date, "end_date": end or query.end_date})
        rows = (await db.execute(select(Expense.currency_code, func.sum(Expense.amount), func.count(Expense.id))
            .select_from(_joins()).where(*_conditions(user, local)).group_by(Expense.currency_code).order_by(Expense.currency_code))).all()
        return [CurrencyTotal(currency_code=code, amount=_money(total) if code is not None else None, expense_count=int(count))
                for code, total, count in rows]

    @staticmethod
    def _currency_status(totals: list[CurrencyTotal]) -> str:
        if not totals:
            return "empty"
        if len(totals) == 1:
            return "configured" if totals[0].currency_code is not None else "unknown"
        return "mixed"

    @staticmethod
    async def _aggregate(db: AsyncSession, user: User, query: ReportQuery, *, start: date | None = None, end: date | None = None):
        local = ReportQuery(**{**query.__dict__, "start_date": start or query.start_date, "end_date": end or query.end_date})
        return (await db.execute(select(
            func.count(Expense.id), func.count(func.distinct(_merchant_expression())),
            func.count(func.distinct(func.nullif(func.trim(Expense.category), ""))),
        ).select_from(_joins()).where(*_conditions(user, local)))).one()

    @classmethod
    async def overview(cls, db: AsyncSession, user: User, query: ReportQuery) -> ReportOverview:
        totals = await cls._currency_totals(db, user, query)
        currency_status = cls._currency_status(totals)
        previous_start, previous_end = _previous_window(query)
        count = sum(item.expense_count for item in totals)
        _, merchants, categories = await cls._aggregate(db, user, query)
        current_total = totals[0].amount if currency_status == "configured" else None
        previous_totals = await cls._currency_totals(db, user, query, start=previous_start, end=previous_end)
        comparable = currency_status == "configured" and len(previous_totals) == 1 and previous_totals[0].currency_code == totals[0].currency_code
        previous_total = previous_totals[0].amount if comparable else None
        delta = current_total - previous_total if current_total is not None and previous_total is not None else None
        percent = (delta * Decimal("100") / previous_total).quantize(CENT, rounding=ROUND_HALF_UP) if delta is not None and previous_total else None
        if currency_status == "configured":
            _, _, average, highest, lowest, _, _ = await cls._aggregate_for_currency(db, user, query, totals[0].currency_code)
        else:
            average = highest = lowest = None
        return ReportOverview(
            period=query.period, start_date=query.start_date, end_date=query.end_date,
            total_amount=current_total, expense_count=int(count), average_amount=_money(average) if average is not None else None,
            highest_amount=_money(highest) if highest is not None else None, lowest_amount=_money(lowest) if lowest is not None else None,
            distinct_merchants=int(merchants), distinct_categories=int(categories), previous_total=previous_total,
            change_amount=delta, change_percent=percent,
            currency_code=totals[0].currency_code if currency_status == "configured" else None,
            currency_status=currency_status, totals_by_currency=totals,
            currency_note="Totals and comparisons are calculated only within one confirmed currency. Unknown-currency amounts are never summed; mixed-currency periods have no single total.",
        )

    @staticmethod
    async def _aggregate_for_currency(db: AsyncSession, user: User, query: ReportQuery, currency_code: str):
        return (await db.execute(select(
            func.coalesce(func.sum(Expense.amount), 0), func.count(Expense.id), func.avg(Expense.amount),
            func.max(Expense.amount), func.min(Expense.amount), func.count(func.distinct(_merchant_expression())),
            func.count(func.distinct(func.nullif(func.trim(Expense.category), ""))),
        ).select_from(_joins()).where(*_conditions(user, query), Expense.currency_code == currency_code))).one()

    @classmethod
    async def categories(cls, db: AsyncSession, user: User, query: ReportQuery) -> CategoryReport:
        category = func.coalesce(func.nullif(func.trim(Expense.category), ""), "Uncategorized")
        rows = (await db.execute(select(Expense.currency_code, category, func.sum(Expense.amount), func.count(Expense.id), func.avg(Expense.amount))
            .select_from(_joins()).where(*_conditions(user, query)).group_by(Expense.currency_code, category)
            .order_by(Expense.currency_code, category.asc()))).all()
        totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for code, _, amount, _, _ in rows:
            if code is not None:
                totals[code] += _money(amount)
        items = [CategoryReportRow(category=str(name), currency_code=code,
            total_amount=_money(amount) if code is not None else None, expense_count=int(count),
            average_amount=_money(average) if code is not None else None,
            percentage=_percent(_money(amount), totals[code]) if code is not None else None)
            for code, name, amount, count, average in rows]
        one_currency = len(totals) == 1 and not any(code is None for code, *_ in rows)
        comparable = [item for item in items if item.currency_code is not None] if one_currency else []
        return CategoryReport(period=query.period, start_date=query.start_date, end_date=query.end_date,
            currency_status=cls._currency_status(await cls._currency_totals(db, user, query)),
            categories=items, highest_spending_category=comparable[0].category if comparable else None,
            lowest_spending_category=comparable[-1].category if comparable else None)

    @classmethod
    async def merchants(cls, db: AsyncSession, user: User, query: ReportQuery, limit: int = 5) -> MerchantReport:
        merchant = _merchant_expression()
        rows = (await db.execute(select(Expense.currency_code, merchant, func.sum(Expense.amount), func.count(Expense.id),
            func.avg(Expense.amount), func.max(Expense.amount)).select_from(_joins())
            .where(*_conditions(user, query)).group_by(Expense.currency_code, merchant)
            .order_by(Expense.currency_code, func.sum(Expense.amount).desc(), merchant.asc()))).all()
        totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for code, _, amount, _, _, _ in rows:
            if code is not None:
                totals[code] += _money(amount)
        items = [MerchantReportRow(merchant=str(name), currency_code=code,
            total_amount=_money(amount) if code is not None else None, transaction_count=int(count),
            average_amount=_money(average) if code is not None else None,
            highest_transaction=_money(highest) if code is not None else None,
            percentage=_percent(_money(amount), totals[code]) if code is not None else None)
            for code, name, amount, count, average, highest in rows]
        return MerchantReport(period=query.period, start_date=query.start_date, end_date=query.end_date,
            currency_status=cls._currency_status(await cls._currency_totals(db, user, query)),
            merchants=items if limit == 0 else items[:limit], total_merchants=len(items))

    @classmethod
    async def trends(cls, db: AsyncSession, user: User, query: ReportQuery) -> TrendReport:
        duration = (query.end_date - query.start_date).days
        granularity: Literal["day", "week", "month"] = "day" if duration <= 31 else "week" if duration <= 180 else "month"
        rows = (await db.execute(select(Expense.currency_code, Expense.expense_date, func.sum(Expense.amount), func.count(Expense.id))
            .select_from(_joins()).where(*_conditions(user, query)).group_by(Expense.expense_date, Expense.currency_code)
            .order_by(Expense.currency_code, Expense.expense_date))).all()
        buckets: dict[tuple[str | None, date], tuple[Decimal | None, int]] = {}
        for code, day, amount, count in rows:
            if granularity == "day":
                bucket = day
            elif granularity == "week":
                bucket = day - timedelta(days=day.weekday())
            else:
                bucket = day.replace(day=1)
            key = (code, bucket)
            old_amount, old_count = buckets.get(key, (ZERO if code is not None else None, 0))
            buckets[key] = ((old_amount + _money(amount)) if code is not None and old_amount is not None else None, old_count + int(count))
        points = [TrendPoint(label=key[1].isoformat(), start_date=key[1], currency_code=key[0], total_amount=amount, expense_count=count)
            for key, (amount, count) in sorted(buckets.items(), key=lambda item: (item[0][0] or "", item[0][1]))]
        overview = await cls.overview(db, user, query)
        return TrendReport(period=query.period, start_date=query.start_date, end_date=query.end_date,
            granularity=granularity, points=points, previous_total=overview.previous_total,
            change_amount=overview.change_amount, change_percent=overview.change_percent,
            currency_code=overview.currency_code, currency_status=overview.currency_status)

    @classmethod
    async def expenses(cls, db: AsyncSession, user: User, query: ReportQuery) -> ExpenseReportPage:
        sortable = {"expense_date": Expense.expense_date, "merchant": _merchant_expression(), "category": Expense.category, "amount": Expense.amount}
        order_column = sortable[query.sort_by]
        if query.direction == "desc":
            order_column = order_column.desc()
        else:
            order_column = order_column.asc()
        where = _conditions(user, query)
        currency_totals = await cls._currency_totals(db, user, query)
        currency_status = cls._currency_status(currency_totals)
        count = sum(item.expense_count for item in currency_totals)
        total = currency_totals[0].amount if currency_status == "configured" else None
        rows = (await db.execute(select(Expense, _merchant_expression(), Receipt.id, Receipt.processing_status,
            AIAnalysis.status, AIAnalysis.review_recommended).select_from(_joins()).where(*where)
            .order_by(order_column, Expense.id.desc()).offset((query.page - 1) * query.page_size).limit(query.page_size))).all()
        items = [ReportExpense(expense_date=expense.expense_date, merchant=expense.merchant,
            normalized_merchant=str(normalized) if normalized and normalized != expense.merchant else None,
            description=expense.notes, category=expense.category or "Uncategorized", amount=_money(expense.amount),
            currency_code=expense.currency_code,
            receipt_available=receipt_id is not None, receipt_status=receipt_status, analysis_status=analysis_status,
            review_recommended=bool(review_recommended) or receipt_status == "review_required")
            for expense, normalized, receipt_id, receipt_status, analysis_status, review_recommended in rows]
        return ExpenseReportPage(period=query.period, start_date=query.start_date, end_date=query.end_date,
            page=query.page, page_size=query.page_size, total=int(count), total_amount=total, expenses=items,
            currency_status=currency_status, totals_by_currency=currency_totals)

    @classmethod
    async def tax_summary(cls, db: AsyncSession, user: User, query: ReportQuery) -> TaxSummary:
        overview = await cls.overview(db, user, query)
        categories = await cls.categories(db, user, query)
        merchants = await cls.merchants(db, user, query, 0)
        receipt_count, uncategorized, review_count, missing_info = (await db.execute(select(
            func.count(func.distinct(Receipt.id)),
            func.sum(case((or_(Expense.category.is_(None), func.trim(Expense.category) == ""), 1), else_=0)),
            func.sum(case((or_(AIAnalysis.review_recommended.is_(True), Receipt.processing_status == "review_required"), 1), else_=0)),
            func.sum(case((or_(Expense.merchant.is_(None), func.trim(Expense.merchant) == "", Expense.category.is_(None), func.trim(Expense.category) == "", Expense.amount.is_(None), Expense.expense_date.is_(None)), 1), else_=0)),
        ).select_from(_joins()).where(*_conditions(user, query)))).one()
        return TaxSummary(period=query.period, start_date=query.start_date, end_date=query.end_date,
            currency_status=overview.currency_status, total_amount=overview.total_amount,
            totals_by_currency=overview.totals_by_currency, expense_count=overview.expense_count,
            receipt_count=int(receipt_count or 0), expenses_without_receipt=overview.expense_count - int(receipt_count or 0),
            uncategorized_count=int(uncategorized or 0), manual_review_count=int(review_count or 0),
            missing_information_count=int(missing_info or 0),
            categories=categories.categories, merchants=merchants.merchants)

    @classmethod
    async def csv_rows(cls, db: AsyncSession, user: User, query: ReportQuery, kind: str):
        if kind == "categories":
            result = await cls.categories(db, user, query)
            yield ["Category", "Currency code (blank means unknown)", "Total amount", "Expense count", "Average amount", "Percent of currency total"]
            for item in result.categories:
                yield [item.category, item.currency_code or "", item.total_amount if item.total_amount is not None else "Unknown", item.expense_count, item.average_amount or "", item.percentage or ""]
            return
        if kind == "merchants":
            result = await cls.merchants(db, user, query, 0)
            yield ["Merchant", "Currency code (blank means unknown)", "Total amount", "Transactions", "Average amount", "Highest transaction", "Percent of currency total"]
            for item in result.merchants:
                yield [item.merchant, item.currency_code or "", item.total_amount if item.total_amount is not None else "Unknown", item.transaction_count, item.average_amount or "", item.highest_transaction or "", item.percentage or ""]
            return
        yield ["Date", "Merchant", "Normalized merchant", "Description", "Category", "Amount", "Currency code (blank means unknown)", "Receipt status", "Analysis status", "Manual review required"]
        query_no_page = ReportQuery(**{**query.__dict__, "page": 1, "page_size": 500})
        offset = 0
        while True:
            page_query = ReportQuery(**{**query_no_page.__dict__, "page": offset // 500 + 1})
            page = await cls.expenses(db, user, page_query)
            if not page.expenses:
                break
            for item in page.expenses:
                yield [item.expense_date.isoformat(), item.merchant, item.normalized_merchant or "", item.description or "", item.category,
                    item.amount, item.currency_code or "", item.receipt_status or "", item.analysis_status or "", "Yes" if item.review_recommended else "No"]
            offset += len(page.expenses)
            if offset >= page.total:
                break

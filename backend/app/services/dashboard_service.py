from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.expense import Expense
from app.models.user import User
from app.schemas.dashboard import DashboardSummary, SpendingPoint
from app.schemas.reports import CurrencyTotal


def _month_start(value: date) -> date:
    return value.replace(day=1)


def _previous_month(value: date) -> date:
    if value.month == 1:
        return value.replace(year=value.year - 1, month=12, day=1)
    return value.replace(month=value.month - 1, day=1)


def _next_month(value: date) -> date:
    if value.month == 12:
        return value.replace(year=value.year + 1, month=1, day=1)
    return value.replace(month=value.month + 1, day=1)


class DashboardService:
    @staticmethod
    async def summary(db: AsyncSession, user: User, *, today: date | None = None) -> DashboardSummary:
        current_date = today or date.today()
        month_start = _month_start(current_date)
        next_month = _next_month(month_start)
        active_expenses = (Expense.user_id == user.id, Expense.deleted_at.is_(None))

        # Use a single owner-scoped aggregate query for the summary cards.
        aggregate = await db.execute(
            select(Expense.currency_code, func.sum(Expense.amount), func.count(Expense.id))
            .where(*active_expenses).group_by(Expense.currency_code).order_by(Expense.currency_code)
        )
        all_totals = list(aggregate.all())
        current_aggregate = await db.execute(
            select(Expense.currency_code, func.sum(Expense.amount), func.count(Expense.id)).where(
                *active_expenses,
                Expense.expense_date >= month_start,
                Expense.expense_date < next_month,
            ).group_by(Expense.currency_code).order_by(Expense.currency_code)
        )
        current_totals = list(current_aggregate.all())
        count = sum(row[2] for row in all_totals)
        current_count = sum(row[2] for row in current_totals)
        totals_by_currency = [CurrencyTotal(currency_code=code, amount=amount if code is not None else None, expense_count=count_for_code) for code, amount, count_for_code in all_totals]
        current_month_totals = [CurrencyTotal(currency_code=code, amount=amount if code is not None else None, expense_count=count_for_code) for code, amount, count_for_code in current_totals]

        def single_known_amount(rows):
            return rows[0][1] if len(rows) == 1 and rows[0][0] is not None else None

        monthly_totals: list[SpendingPoint] = []
        cursor = _month_start(current_date)
        for _ in range(6):
            following = _next_month(cursor)
            month_rows = (await db.execute(
                select(Expense.currency_code, func.sum(Expense.amount))
                .where(
                    *active_expenses,
                    Expense.expense_date >= cursor,
                    Expense.expense_date < following,
                ).group_by(Expense.currency_code).order_by(Expense.currency_code)
            )).all()
            monthly_totals.extend(SpendingPoint(label=cursor.strftime("%Y-%m"), currency_code=code, amount=amount if code is not None else None) for code, amount in month_rows)
            cursor = _previous_month(cursor)
        monthly_totals.reverse()

        category_rows = await db.execute(
            select(Expense.currency_code, Expense.category, func.sum(Expense.amount))
            .where(*active_expenses)
            .group_by(Expense.currency_code, Expense.category)
            .order_by(Expense.currency_code, func.sum(Expense.amount).desc(), Expense.category.asc())
        )
        merchant_rows = await db.execute(
            select(Expense.currency_code, Expense.merchant, func.sum(Expense.amount))
            .where(*active_expenses)
            .group_by(Expense.currency_code, Expense.merchant)
            .order_by(Expense.currency_code, func.sum(Expense.amount).desc(), Expense.merchant.asc())
            .limit(100)
        )
        recent_rows = await db.scalars(
            select(Expense)
            .where(*active_expenses)
            .order_by(Expense.expense_date.desc(), Expense.created_at.desc(), Expense.id.desc())
            .limit(5)
        )

        return DashboardSummary(
            total_expenses=single_known_amount(all_totals),
            current_month_expenses=single_known_amount(current_totals),
            totals_by_currency=totals_by_currency,
            current_month_totals_by_currency=current_month_totals,
            expense_count=count,
            current_month_count=current_count,
            monthly_totals=monthly_totals,
            category_totals=[SpendingPoint(label=row[1], currency_code=row[0], amount=row[2] if row[0] is not None else None) for row in category_rows],
            top_merchants=[SpendingPoint(label=row[1], currency_code=row[0], amount=row[2] if row[0] is not None else None) for row in merchant_rows],
            recent_expenses=list(recent_rows),
        )

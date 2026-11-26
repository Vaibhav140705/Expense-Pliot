from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class RecurringExpense(Base):
    __tablename__ = "recurring_expenses"
    __table_args__ = (
        UniqueConstraint("user_id", "pattern_key", name="uq_recurring_expenses_user_pattern"),
        Index("ix_recurring_expenses_user_status", "user_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    pattern_key: Mapped[str] = mapped_column(String(512), nullable=False)
    merchant_key: Mapped[str] = mapped_column(String(255), nullable=False)
    merchant: Mapped[str] = mapped_column(String(255), nullable=False)
    interval: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="suggested", server_default="suggested")
    expected_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency_code: Mapped[str | None] = mapped_column(String(3), nullable=True)
    amount_variation_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    evidence_level: Mapped[str] = mapped_column(String(20), nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    evidence: Mapped[list["RecurringExpenseEvidence"]] = relationship(
        back_populates="recurring_expense", cascade="all, delete-orphan", lazy="selectin"
    )


class RecurringExpenseEvidence(Base):
    __tablename__ = "recurring_expense_evidence"
    __table_args__ = (
        UniqueConstraint("recurring_expense_id", "expense_id", name="uq_recurring_evidence_pair"),
        Index("ix_recurring_evidence_expense", "expense_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    recurring_expense_id: Mapped[int] = mapped_column(
        ForeignKey("recurring_expenses.id", ondelete="CASCADE"), nullable=False
    )
    expense_id: Mapped[int] = mapped_column(ForeignKey("expenses.id", ondelete="RESTRICT"), nullable=False)

    recurring_expense: Mapped[RecurringExpense] = relationship(back_populates="evidence")

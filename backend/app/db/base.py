from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Import models here so SQLAlchemy knows about them
from app.models.expense import Expense  # noqa: E402, F401
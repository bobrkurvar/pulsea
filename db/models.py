from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from .session import Base


class Plan(Base):
    __tablename__ = "plans"
    __table_args__ = (
        CheckConstraint("visits_limit IS NULL OR visits_limit > 0"),
        CheckConstraint("duration_days > 0"),
        CheckConstraint("price > 0"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    visits_limit: Mapped[int | None]
    duration_days: Mapped[int]
    price: Mapped[int]


class Client(Base):
    __tablename__ = "clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(16), unique=True)


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (
        CheckConstraint("remaining_visits IS NULL OR remaining_visits >= 0"),
        CheckConstraint("expires_on >= starts_on"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id"))
    starts_on: Mapped[date]
    expires_on: Mapped[date]
    remaining_visits: Mapped[int | None]


class Visit(Base):
    __tablename__ = "visits"

    id: Mapped[int] = mapped_column(primary_key=True)
    membership_id: Mapped[int] = mapped_column(
        ForeignKey("memberships.id")
    )
    visited_at: Mapped[datetime] = mapped_column(
        server_default=func.current_timestamp()
    )

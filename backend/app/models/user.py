from typing import TYPE_CHECKING

from datetime import datetime, timezone

from typing import List

from sqlalchemy import String, DateTime, Integer, ForeignKey, JSON, CheckConstraint, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models import Cart, Order


class User(Base):

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )

    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # One user has one profile
    profile: Mapped["UserProfile"] = relationship(
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan"
    )

    carts: Mapped[list["Cart"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan"
    )

    orders: Mapped[list["Order"]] = relationship(
        back_populates="user"
    )


class UserProfile(Base):

    __tablename__ = "user_profiles"

    __table_args__ = (
        CheckConstraint(
            "diet IN ('veg', 'nonveg', 'jain', 'eggetarian')",
            name="check_valid_diet"
        ),
        CheckConstraint(
            "default_budget >= 0",
            name="check_nonnegative_budget"
        ),
    )

    # Also acts as the primary key
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True
    )

    address: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    city: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    latitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    longitude: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    diet: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    allergens: Mapped[List[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )

    default_budget: Mapped[int] = mapped_column(
        Integer,
        default=500,
        nullable=False
    )

    # Relationship with User
    user: Mapped["User"] = relationship(
        back_populates="profile"
    )

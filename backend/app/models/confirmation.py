from typing import TYPE_CHECKING
from decimal import Decimal

from datetime import datetime, timezone, timedelta
import uuid

from sqlalchemy import (
    String,
    Integer,
    ForeignKey,
    DateTime,
    Numeric,
    CheckConstraint
)

from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models import Cart, User


class Confirmation(Base):

    __tablename__ = "confirmations"

    __table_args__ = (
        CheckConstraint(
            "total_amount >= 0",
            name="check_confirmation_total"
        ),
        CheckConstraint(
            "cart_version >= 1",
            name="check_confirmation_cart_version"
        ),
    )

    # Random, unguessable confirmation ID
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4())
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    cart_id: Mapped[int] = mapped_column(
        ForeignKey("carts.id", ondelete="RESTRICT"),
        nullable=False
    )

    # Version of the cart when preview was generated
    cart_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    # Total displayed in the preview
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False
    )
    delivery_fee: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False
    )

    distance_km: Mapped[Decimal] = mapped_column(
        Numeric(10, 2),
        nullable=False
    )

    preparation_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    travel_duration_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False
)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    # Confirmation expires after 5 minutes
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: (
            datetime.now(timezone.utc) + timedelta(minutes=5)
        ),
        nullable=False
    )

    # NULL means unused; non-NULL means consumed
    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True
    )

    # Relationships
    user: Mapped["User"] = relationship()

    cart: Mapped["Cart"] = relationship()

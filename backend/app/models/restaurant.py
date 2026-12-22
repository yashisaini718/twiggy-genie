from typing import TYPE_CHECKING
from sqlalchemy import String, Text, Boolean, Float, Integer, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models import Dish

class Restaurant(Base):

    __tablename__ = "restaurants"

    __table_args__ = (
        CheckConstraint(
            "rating >= 0 AND rating <= 5",
            name="check_restaurant_rating"
        ),
        CheckConstraint(
            "price_band >= 1 AND price_band <= 4",
            name="check_restaurant_price_band"
        ),
    )

    # Dataset IDs: R001 to R120
    id: Mapped[str] = mapped_column(
        String(8),
        primary_key=True
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True
    )

    city: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )

    cuisine: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True
    )

    description: Mapped[str] = mapped_column(
        Text,
        nullable=False
    )

    lat: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    lng: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    rating: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    open_hours: Mapped[str] = mapped_column(
        String(50),
        nullable=False
    )

    is_open: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
        index=True
    )

    price_band: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    dishes: Mapped[list["Dish"]] = relationship(
        back_populates="restaurant",
        cascade="save-update, merge"
    )


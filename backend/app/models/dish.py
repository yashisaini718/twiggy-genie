from typing import TYPE_CHECKING

from sqlalchemy import (
    String,
    Integer,
    Boolean,
    ForeignKey,
    JSON,
    Numeric,
    Float,
    CheckConstraint
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models import Dish, User, Restaurant


class Dish(Base):

    __tablename__ = "dishes"

    __table_args__ = (
        CheckConstraint(
            "veg_type IN ('veg', 'egg', 'nonveg')",
            name="check_dish_veg_type"
        ),
        CheckConstraint(
            "spice_level >= 1 AND spice_level <= 5",
            name="check_dish_spice_level"
        ),
        CheckConstraint(
            "price >= 0",
            name="check_dish_price"
        ),
        CheckConstraint(
            "prep_minutes >= 0",
            name="check_dish_prep_time"
        ),
        CheckConstraint(
            "rating >= 0 AND rating <= 5",
            name="check_dish_rating"
        ),
    )

    # Dataset ID: D0001 to D3000
    id: Mapped[str] = mapped_column(
        String(8),
        primary_key=True
    )

    # Foreign key to Restaurant
    restaurant_id: Mapped[str] = mapped_column(
        ForeignKey("restaurants.id", ondelete="RESTRICT"),
        nullable=False,
        index=True
    )

    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        index=True
    )

    veg_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        index=True
    )

    jain_friendly: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    spice_level: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    allergens: Mapped[list[str]] = mapped_column(
        JSON,
        default=list,
        nullable=False
    )

    price: Mapped[float] = mapped_column(
        Numeric(10, 2),
        nullable=False
    )

    prep_minutes: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    rating: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    # Relationships
    restaurant: Mapped["Restaurant"] = relationship(
        back_populates="dishes"
    )

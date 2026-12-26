from decimal import Decimal
from sqlalchemy import String, Integer, Numeric, Boolean, ForeignKey, CheckConstraint, JSON
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

class Dish(Base):
    __tablename__ = "dishes"
    __table_args__ = (CheckConstraint("price >= 0"), CheckConstraint("prep_minutes > 0"),
        CheckConstraint("spice_level BETWEEN 0 AND 5"), CheckConstraint("rating BETWEEN 0 AND 5"),
        CheckConstraint("veg_type IN ('veg','egg','nonveg')"))
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    restaurant_id: Mapped[str] = mapped_column(ForeignKey("restaurants.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    veg_type: Mapped[str] = mapped_column(String(20), index=True)
    jain_friendly: Mapped[bool] = mapped_column(Boolean)
    spice_level: Mapped[int] = mapped_column(Integer)
    allergens: Mapped[list[str]] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    prep_minutes: Mapped[int] = mapped_column(Integer)
    rating: Mapped[Decimal] = mapped_column(Numeric(3, 2))

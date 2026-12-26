from decimal import Decimal
from sqlalchemy import String, Numeric, Boolean, Integer, Float, Text, CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base

class Restaurant(Base):
    __tablename__ = "restaurants"
    __table_args__ = (CheckConstraint("rating BETWEEN 0 AND 5"), CheckConstraint("price_band BETWEEN 1 AND 4"))
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    city: Mapped[str] = mapped_column(String(100), index=True)
    cuisine: Mapped[str] = mapped_column(String(100), index=True)
    description: Mapped[str] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lng: Mapped[float] = mapped_column(Float)
    rating: Mapped[Decimal] = mapped_column(Numeric(3, 2))
    open_hours: Mapped[str] = mapped_column(String(100))
    is_open: Mapped[bool] = mapped_column(Boolean)
    price_band: Mapped[int] = mapped_column(Integer)

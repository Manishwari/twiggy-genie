from typing import Literal
from pydantic import BaseModel, Field
from app.schemas.dish import DishResponse
from app.schemas.user import DietType

class SearchFilters(BaseModel):
    cuisine: str | None = None
    query: str | None = None
    restaurant_name: str | None = None
    restaurant_id: str | None = None
    min_rating: float = Field(0, ge=0, le=5)
    price_band: int | None = Field(None, ge=1, le=4)
    max_price: float | None = Field(None, gt=0)
    max_eta: int | None = Field(None, gt=0)
    min_spice: int | None = Field(None, ge=0, le=5)
    max_spice: int | None = Field(None, ge=0, le=5)
    diet: DietType | None = None
    veg_type: Literal["veg","egg","nonveg"] | None = None
    avoid_allergens: list[str] = Field(default_factory=list)
    limit: int = Field(20,ge=1,le=30)

class RestaurantResponse(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: float
    estimated_delivery_minutes: int | None = None
    matching_dishes: list[DishResponse] = Field(default_factory=list)

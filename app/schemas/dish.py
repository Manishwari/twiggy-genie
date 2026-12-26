from decimal import Decimal
from pydantic import BaseModel, ConfigDict

class DishResponse(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    price: Decimal
    prep_minutes: int
    rating: float
    estimated_delivery_minutes: int
    model_config = ConfigDict(from_attributes=True)

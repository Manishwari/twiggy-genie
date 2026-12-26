import uuid
from decimal import Decimal
from pydantic import BaseModel, Field
from app.schemas.user import DietType

class RequestConstraints(BaseModel):
    max_total: float | None = Field(None,gt=0)
    max_eta: int | None = Field(None,gt=0)
    min_spice: int | None = Field(None,ge=0,le=5)
    max_spice: int | None = Field(None,ge=0,le=5)
    diet: DietType | None = None
    avoid_allergens: list[str] = Field(default_factory=list,max_length=30)

class AddToCartRequest(RequestConstraints):
    dish_id: str
    quantity: int = Field(1,ge=1,le=100)

class UpdateCartRequest(RequestConstraints):
    quantity: int = Field(ge=1,le=100)

class SwapCartRequest(RequestConstraints):
    old_dish_id: str
    new_dish_id: str

class CartItemResponse(BaseModel):
    dish_id: str
    dish_name: str
    restaurant_id: str
    quantity: int
    unit_price: Decimal
    subtotal: Decimal
    veg_type: str
    jain_friendly: bool
    allergens: list[str]
    spice_level: int
    estimated_delivery_minutes: int

class CartResponse(BaseModel):
    cart_id: uuid.UUID | None = None
    version: int | None = None
    items: list[CartItemResponse]
    total_items: int
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    budget: int
    remaining_budget: Decimal
    estimated_delivery_minutes: int | None = None
    constraints: RequestConstraints = Field(default_factory=RequestConstraints)

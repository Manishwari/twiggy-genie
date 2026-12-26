import uuid
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict
from app.schemas.cart import CartItemResponse

class OrderPreviewResponse(BaseModel):
    confirmation_id: uuid.UUID
    items: list[CartItemResponse]
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    delivery_address: str
    estimated_delivery_minutes: int
    expires_at: datetime
    requires_extra_confirmation: bool
    message: str

class PlaceOrderRequest(BaseModel):
    confirmation_id: uuid.UUID
    # A direct call with the ID is the external client's assertion of user approval.
    # Genie never exposes this operation to the model.
    confirmed: bool = True
    extra_confirmed: bool = False

class OrderItemResponse(BaseModel):
    dish_id: str
    dish_name: str
    quantity: int
    unit_price: Decimal
    model_config = ConfigDict(from_attributes=True)

class OrderResponse(BaseModel):
    id: uuid.UUID
    order_id: uuid.UUID
    status: str
    items: list[OrderItemResponse]
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    delivery_address: str
    estimated_delivery_minutes: int
    created_at: datetime

class ExtraConfirmationResponse(BaseModel):
    status: str = "AWAITING_EXTRA_CONFIRMATION"
    confirmation_id: uuid.UUID
    total_amount: Decimal
    message: str = "Total is above ₹2,000. Ask the user to confirm again before placing the order."

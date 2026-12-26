import hashlib
import json
from datetime import datetime,timedelta,timezone
from fastapi import HTTPException
from app.models.confirmation import Confirmation
from app.schemas.order import OrderPreviewResponse
from app.schemas.cart import RequestConstraints
from app.services.cart_service import user_lock,get_user_cart,get_cart_items,view_cart,validate_selection,merge_constraints
from app.guardrails.budget import requires_extra_confirmation

CONFIRMATION_EXPIRY_MINUTES=5

def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)

def fingerprint(user,summary):
    data={"user":str(user.id),"city":user.city,"address":user.address,"lat":user.latitude,"lng":user.longitude,
          "diet":user.diet,"allergens":sorted(user.allergens),"budget":user.budget,
          "cart":summary.model_dump(mode="json")}
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(",",":")).encode()).hexdigest()

async def preview_order(db,user,constraints: RequestConstraints | None=None):
    async with user_lock(db,user):
        cart=await get_user_cart(db,user.id)
        if not cart: raise HTTPException(400,"Cart is empty")
        rows=await get_cart_items(db,cart.id)
        c=merge_constraints(cart.constraints,constraints)
        eta=await validate_selection(db,user,[(d,i.quantity) for i,d in rows],c)
        if cart.constraints!=c.model_dump():
            cart.constraints=c.model_dump()
            cart.version+=1
            await db.flush()
        summary=await view_cart(db,user)
        expires=datetime.now(timezone.utc)+timedelta(minutes=CONFIRMATION_EXPIRY_MINUTES)
        confirmation=Confirmation(user_id=user.id,cart_id=cart.id,cart_version=cart.version,
            total_amount=summary.total_amount,fingerprint=fingerprint(user,summary),expires_at=expires)
        db.add(confirmation)
        await db.commit()
        return OrderPreviewResponse(confirmation_id=confirmation.id,items=summary.items,
            subtotal=summary.subtotal,delivery_fee=summary.delivery_fee,total_amount=summary.total_amount,
            delivery_address=user.address,estimated_delivery_minutes=eta,expires_at=expires,
            requires_extra_confirmation=requires_extra_confirmation(summary.total_amount),
            message="Review the cart. Explicit user confirmation is required before placing an order.")

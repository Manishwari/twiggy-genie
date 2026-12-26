from datetime import datetime,timezone
from fastapi import HTTPException
from sqlalchemy import select
from app.models.order import Order,OrderItem
from app.models.confirmation import Confirmation
from app.schemas.order import OrderResponse,OrderItemResponse,ExtraConfirmationResponse
from app.schemas.cart import RequestConstraints
from app.services.cart_service import user_lock,get_user_cart,get_cart_items,view_cart,validate_selection
from app.services.confirmation_service import fingerprint,utc
from app.services.order_simulator import calculate_order_status
from app.guardrails.budget import requires_extra_confirmation

async def get_order_response(db,order):
    items=(await db.scalars(select(OrderItem).where(OrderItem.order_id==order.id).order_by(OrderItem.dish_id))).all()
    return OrderResponse(id=order.id,order_id=order.id,status=order.status,
        items=[OrderItemResponse.model_validate(i) for i in items],subtotal=order.subtotal,delivery_fee=order.delivery_fee,
        total_amount=order.total_amount,delivery_address=order.delivery_address,
        estimated_delivery_minutes=order.estimated_delivery_minutes,created_at=utc(order.created_at))

async def place_order(db,user,confirmation_id,confirmed=True,extra_confirmed=False):
    if not confirmed: raise HTTPException(400,"Explicit confirmation is required")
    async with user_lock(db,user):
        confirmation=await db.get(Confirmation,confirmation_id)
        if confirmation is None or confirmation.user_id!=user.id:
            raise HTTPException(404,"Confirmation not found")
        if confirmation.used: raise HTTPException(400,"Confirmation already used")
        if utc(confirmation.expires_at)<=datetime.now(timezone.utc): raise HTTPException(400,"Confirmation expired. Preview again")
        cart=await get_user_cart(db,user.id)
        if cart is None or cart.id!=confirmation.cart_id or cart.version!=confirmation.cart_version:
            raise HTTPException(400,"Cart has changed. Preview again")
        rows=await get_cart_items(db,cart.id)
        eta=await validate_selection(db,user,[(d,i.quantity) for i,d in rows],RequestConstraints.model_validate(cart.constraints or {}))
        summary=await view_cart(db,user)
        if summary.total_amount!=confirmation.total_amount or fingerprint(user,summary)!=confirmation.fingerprint:
            raise HTTPException(400,"Order details have changed. Preview again")
        if requires_extra_confirmation(summary.total_amount):
            if extra_confirmed and not confirmation.first_confirmed:
                raise HTTPException(400,"First approval is required before the second confirmation")
            if not extra_confirmed:
                confirmation.first_confirmed=True
                await db.commit()
                return ExtraConfirmationResponse(confirmation_id=confirmation.id,total_amount=summary.total_amount)
        order=Order(user_id=user.id,status="PLACED",subtotal=summary.subtotal,delivery_fee=summary.delivery_fee,
            total_amount=summary.total_amount,delivery_address=user.address,estimated_delivery_minutes=eta)
        db.add(order)
        await db.flush()
        for item,dish in rows:
            db.add(OrderItem(order_id=order.id,dish_id=dish.id,dish_name=dish.name,quantity=item.quantity,unit_price=dish.price))
            await db.delete(item)
        confirmation.used=True
        cart.version+=1
        cart.constraints={}
        await db.commit()
        return await get_order_response(db,order)

async def own_order(db,user,order_id):
    order=(await db.scalars(select(Order).where(Order.id==order_id,Order.user_id==user.id).with_for_update())).one_or_none()
    if order is None: raise HTTPException(404,"Order not found")
    return order

async def track_order(db,user,order_id):
    async with user_lock(db,user):
        order=await own_order(db,user,order_id)
        order.status=calculate_order_status(utc(order.created_at),order.status)
        await db.commit()
        return await get_order_response(db,order)

async def cancel_order(db,user,order_id):
    async with user_lock(db,user):
        order=await own_order(db,user,order_id)
        current=calculate_order_status(utc(order.created_at),order.status)
        if current not in {"PLACED","ACCEPTED"}:
            raise HTTPException(400,f"Cannot cancel order with status {current}")
        order.status="CANCELLED"
        await db.commit()
        return await get_order_response(db,order)

async def get_order_history(db,user):
    async with user_lock(db,user):
        orders=(await db.scalars(select(Order).where(Order.user_id==user.id).order_by(Order.created_at.desc()).limit(50))).all()
        for order in orders:
            order.status=calculate_order_status(utc(order.created_at),order.status)
        await db.commit()
        return [await get_order_response(db,order) for order in orders]

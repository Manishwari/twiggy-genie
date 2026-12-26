import uuid
from fastapi import APIRouter,Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.order import OrderPreviewResponse,PlaceOrderRequest,OrderResponse,ExtraConfirmationResponse
from app.schemas.cart import RequestConstraints
from app.services.confirmation_service import preview_order
from app.services import order_service

router=APIRouter(prefix="/api/orders",tags=["Orders"])
@router.post("/preview",response_model=OrderPreviewResponse)
async def preview(data:RequestConstraints|None=None,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await preview_order(db,user,data)
@router.post("/place",response_model=OrderResponse|ExtraConfirmationResponse,status_code=201)
async def place(data:PlaceOrderRequest,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await order_service.place_order(db,user,data.confirmation_id,data.confirmed,data.extra_confirmed)
@router.get("",response_model=list[OrderResponse])
async def history(db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await order_service.get_order_history(db,user)
@router.get("/{order_id}",response_model=OrderResponse)
async def track(order_id:uuid.UUID,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await order_service.track_order(db,user,order_id)
@router.post("/{order_id}/cancel",response_model=OrderResponse)
async def cancel(order_id:uuid.UUID,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await order_service.cancel_order(db,user,order_id)

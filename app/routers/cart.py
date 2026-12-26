from fastapi import APIRouter,Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.cart import AddToCartRequest,UpdateCartRequest,SwapCartRequest,CartResponse
from app.services import cart_service as service

router=APIRouter(prefix="/api/cart",tags=["Cart"])
@router.get("",response_model=CartResponse)
async def view(db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await service.view_cart(db,user)
@router.post("/add",response_model=CartResponse)
async def add(data:AddToCartRequest,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await service.add_to_cart(db,user,data.dish_id,data.quantity,data)
@router.patch("/items/{dish_id}",response_model=CartResponse)
async def update(dish_id:str,data:UpdateCartRequest,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await service.update_cart_item(db,user,dish_id,data.quantity,data)
@router.post("/swap",response_model=CartResponse)
async def swap(data:SwapCartRequest,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await service.swap_cart_item(db,user,data.old_dish_id,data.new_dish_id,data)
@router.delete("/items/{dish_id}",response_model=CartResponse)
async def remove(dish_id:str,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await service.remove_cart_item(db,user,dish_id)
@router.delete("",response_model=CartResponse)
async def clear(db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await service.clear_cart(db,user)

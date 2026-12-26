from typing import Annotated
from fastapi import APIRouter,Depends,Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.restaurant import SearchFilters,RestaurantResponse
from app.schemas.dish import DishResponse
from app.services.restaurant_service import search_restaurants,get_menu

router=APIRouter(prefix="/api/restaurants",tags=["Restaurants"])
@router.get("",response_model=list[RestaurantResponse])
async def search(filters:Annotated[SearchFilters,Query()],db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await search_restaurants(db,user,filters)

@router.get("/{restaurant_id}/menu",response_model=list[DishResponse])
async def menu(restaurant_id:str,filters:Annotated[SearchFilters,Query()],db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await get_menu(db,user,restaurant_id,filters)

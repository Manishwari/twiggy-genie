from fastapi import APIRouter,Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.schemas.user import UserResponse,ProfileFields
from app.services.auth_service import update_profile

router=APIRouter(prefix="/api/profile",tags=["Profile"])
@router.get("/me",response_model=UserResponse)
async def me(user:User=Depends(get_current_user)):
    return user
@router.put("/me",response_model=UserResponse)
async def update(data:ProfileFields,db:AsyncSession=Depends(get_db),user:User=Depends(get_current_user)):
    return await update_profile(db,user,data)

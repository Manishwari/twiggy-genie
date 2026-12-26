from fastapi import APIRouter,Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.user import UserRegister,UserLogin,UserResponse,TokenResponse
from app.services.auth_service import register_user,login_user

router=APIRouter(prefix="/api/auth",tags=["Authentication"])
@router.post("/register",response_model=UserResponse,status_code=201)
async def register(data:UserRegister,db:AsyncSession=Depends(get_db)):
    return await register_user(db,data)
@router.post("/login",response_model=TokenResponse)
async def login(data:UserLogin,db:AsyncSession=Depends(get_db)):
    return TokenResponse(access_token=await login_user(db,data))

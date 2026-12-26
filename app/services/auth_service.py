import asyncio
import secrets
import uuid
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models.user import User
from app.models.cart import Cart
from app.schemas.user import ProfileFields, UserRegister, UserLogin, EvalTokenRequest
from app.utils.locations import CITY_COORDINATES
from app.utils.security import hash_password, verify_password, create_access_token
from app.guardrails.allergens import normalize_allergen

def profile_values(data):
    lat, lng = CITY_COORDINATES[data.city]
    return dict(city=data.city, address=(getattr(data,"address",None) or f"Simulated delivery address, {data.city}").strip(),
                latitude=getattr(data,"latitude",None) if getattr(data,"latitude",None) is not None else lat,
                longitude=getattr(data,"longitude",None) if getattr(data,"longitude",None) is not None else lng,
                diet=data.diet, allergens=sorted(set(normalize_allergen(x) for x in data.allergens if x.strip())),
                budget=data.budget)

async def register_user(db, data: UserRegister):
    user = User(name=data.name.strip(), email=str(data.email).lower(),
                hashed_password=await asyncio.to_thread(hash_password,data.password), **profile_values(data))
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409,"Email already registered")
    return user

async def login_user(db, data: UserLogin):
    result = await db.execute(select(User).where(User.email==str(data.email).lower()))
    user = result.scalar_one_or_none()
    if not user or not await asyncio.to_thread(verify_password,data.password,user.hashed_password):
        raise HTTPException(401,"Invalid email or password")
    return create_access_token(user.id)

async def new_eval_user(db, data: EvalTokenRequest):
    user = User(name="Evaluation User", email=f"eval-{uuid.uuid4().hex}@example.com",
                hashed_password=await asyncio.to_thread(hash_password,secrets.token_urlsafe(32)), **profile_values(data))
    db.add(user)
    await db.commit()
    return create_access_token(user.id)

async def update_profile(db, user, data: ProfileFields):
    from app.services.cart_service import user_lock, get_user_cart
    async with user_lock(db,user):
        for k,v in profile_values(data).items():
            setattr(user,k,v)
        cart = await get_user_cart(db,user.id)
        if cart:
            cart.version += 1
        await db.commit()
    return user

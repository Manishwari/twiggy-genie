from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.user import User
from app.utils.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)

async def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
                           db: AsyncSession = Depends(get_db)) -> User:
    uid = decode_access_token(credentials.credentials) if credentials else None
    user = await db.get(User, uid) if uid else None
    if user is None:
        raise HTTPException(401, "Invalid or expired bearer token", headers={"WWW-Authenticate":"Bearer"})
    return user

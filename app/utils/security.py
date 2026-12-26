import uuid
from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from app.config import settings

password_hash = PasswordHash.recommended()

def hash_password(password: str) -> str:
    return password_hash.hash(password)

def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except Exception:
        return False

def create_access_token(user_id: uuid.UUID) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
                       "iss":"twiggy-genie", "aud":"twiggy-commerce"}, settings.SECRET_KEY, algorithm="HS256")

def decode_access_token(token: str) -> uuid.UUID | None:
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"],
                             issuer="twiggy-genie", audience="twiggy-commerce",
                             options={"require":["sub","iat","exp","iss","aud"]})
        return uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return None

def bearer_user_id(header: str):
    scheme, _, token = header.partition(" ")
    return decode_access_token(token) if scheme.lower() == "bearer" and token else None

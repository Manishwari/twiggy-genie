from contextlib import asynccontextmanager
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse
from mcp.server.fastmcp import Context
from app.database import AsyncSessionLocal
from app.models.user import User
from app.utils.security import bearer_user_id

async def authenticate_http(request: Request,call_next):
    if request.url.path.rstrip("/") == "/mcp":
        uid=bearer_user_id(request.headers.get("authorization",""))
        if uid is None:
            return JSONResponse({"detail":"Invalid or expired Bearer token"},401,headers={"WWW-Authenticate":"Bearer"})
        async with AsyncSessionLocal() as db:
            if await db.get(User,uid) is None:
                return JSONResponse({"detail":"Unknown user"},401,headers={"WWW-Authenticate":"Bearer"})
    return await call_next(request)

@asynccontextmanager
async def authenticated(ctx:Context):
    request=ctx.request_context.request
    uid=bearer_user_id(request.headers.get("authorization","")) if request is not None else None
    if uid is None: raise ValueError("Invalid or expired bearer token")
    async with AsyncSessionLocal() as db:
        user=await db.get(User,uid)
        if user is None: raise ValueError("Unknown user")
        try:
            yield db,user
        except HTTPException as exc:
            await db.rollback()
            raise ValueError(str(exc.detail)) from exc
        finally:
            if db.in_transaction(): await db.rollback()

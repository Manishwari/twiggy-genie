from contextlib import asynccontextmanager
from fastapi import FastAPI,HTTPException
from sqlalchemy import text
from app.database import engine
from app.routers import auth,profile,evaluation,restaurants,cart,orders,chat
from mcp_server.server import mcp
from mcp_server.auth import authenticate_http

mcp_app=mcp.streamable_http_app()

@asynccontextmanager
async def lifespan(app):
    try:
        async with mcp.session_manager.run():
            yield
    finally:
        await engine.dispose()

app=FastAPI(title="Twiggy Genie",description="Safe food ordering using shared Commerce API and MCP tools",version="1.0.0",lifespan=lifespan)
for module in (auth,profile,evaluation,restaurants,cart,orders,chat):
    app.include_router(module.router)

@app.get("/")
async def root():
    return {"message":"Welcome to Twiggy Genie","status":"running","docs":"/docs","mcp":"/mcp"}

@app.get("/health")
async def health():
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        return {"status":"healthy","database":"connected"}
    except Exception:
        raise HTTPException(503,"Database unavailable")

app.middleware("http")(authenticate_http)
app.mount("/",mcp_app)

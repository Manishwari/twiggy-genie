from collections import OrderedDict
import asyncio
from fastapi import APIRouter,Depends,HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel,Field
from app.dependencies import get_current_user,bearer_scheme
from app.models.user import User
from app.config import settings
from agent.genie import run_turn
from agent.memory import Conversation
from agent.mcp_client import connect_mcp

router=APIRouter(prefix="/api/chat",tags=["Genie"])
_conversations=OrderedDict()
_locks={}

class ChatRequest(BaseModel):
    message:str=Field(min_length=1,max_length=2000)

@router.post("")
async def chat(data:ChatRequest,user:User=Depends(get_current_user),credentials:HTTPAuthorizationCredentials|None=Depends(bearer_scheme)):
    # Demo session-local conversation memory. No identity from the request body.
    key=str(user.id)
    if not credentials: raise HTTPException(401,"Token required")
    lock=_locks.setdefault(key,asyncio.Lock())
    async with lock:
        state=_conversations.setdefault(key,Conversation())
        _conversations.move_to_end(key)
        if len(_conversations)>2000:
            for old in list(_conversations)[:100]:
                if not _locks[old].locked():
                    _conversations.pop(old,None);_locks.pop(old,None)
        profile={"city":user.city,"diet":user.diet,"allergens":user.allergens,"budget":user.budget}
        async with connect_mcp(settings.MCP_SERVER_URL,credentials.credentials) as session:
            return (await run_turn(session,state,data.message,profile)).as_dict()

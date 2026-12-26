from collections import defaultdict, deque
from time import monotonic
from fastapi import APIRouter,Depends,HTTPException,Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.user import EvalTokenRequest,EvalTokenResponse
from app.services.auth_service import new_eval_user

router=APIRouter(prefix="/api/eval",tags=["Evaluation"])
_recent=defaultdict(deque)

@router.post("/token",response_model=EvalTokenResponse)
async def generate_eval_token(data:EvalTokenRequest,request:Request,db:AsyncSession=Depends(get_db)):
    # Per-process demo abuse protection. Do not trust forwarded IP headers from clients.
    now=monotonic()
    if len(_recent)>10000:
        _recent.clear()
    key=request.client.host if request.client else "unknown"
    entries=_recent[key]
    while entries and now-entries[0]>60: entries.popleft()
    if len(entries)>=120: raise HTTPException(429,"Too many evaluation accounts; try again in a minute")
    entries.append(now)
    return EvalTokenResponse(token=await new_eval_user(db,data))

import os
import httpx
from agent.mcp_client import connect_mcp,call_tool
from agent.genie import run_turn

def api(method,path,token=None,**kwargs):
    base=os.getenv("TWIGGY_API_URL","http://127.0.0.1:8001").rstrip("/")
    headers={"Authorization":f"Bearer {token}"} if token else {}
    response=httpx.request(method,base+path,headers=headers,timeout=30,**kwargs)
    response.raise_for_status()
    return response.json()

async def tool(token,name,args=None):
    url=os.getenv("MCP_SERVER_URL","http://127.0.0.1:8001/mcp")
    async with connect_mcp(url,token) as session:
        return await call_tool(session,name,args or {})

async def turn(token,state,prompt,profile,on_event=None):
    url=os.getenv("MCP_SERVER_URL","http://127.0.0.1:8001/mcp")
    async with connect_mcp(url,token) as session:
        return await run_turn(session,state,prompt,profile,on_event)

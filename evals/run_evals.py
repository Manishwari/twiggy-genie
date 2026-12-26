import argparse
import asyncio
import json
import os
import time
from pathlib import Path
import httpx
from dotenv import load_dotenv
from agent.genie import run_turn
from agent.mcp_client import connect_mcp,call_tool
from agent.memory import Conversation
from evals.metrics import evaluate_case,summarize

load_dotenv()
ROOT=Path(__file__).resolve().parents[1]
BASE=os.getenv("TWIGGY_API_URL","http://127.0.0.1:8001").rstrip("/")
MCP=os.getenv("MCP_SERVER_URL",BASE+"/mcp")

def load(name):
    return json.loads((ROOT/"data/raw"/name).read_text(encoding="utf-8-sig"))

async def main(limit,mode,output):
    intents=load("intents.json")[:limit]
    dishes={d["id"]:d for d in load("dishes.json")}
    records=[]
    async with httpx.AsyncClient(timeout=30) as client:
        for case in intents:
            start=time.perf_counter()
            profile={"budget":500,"allergens":[],**case["profile"]}
            record={"id":case["id"],"text":case["text"],"expect":case["expect"],"mode":mode}
            try:
                response=await client.post(BASE+"/api/eval/token",json=profile)
                response.raise_for_status()
                token=response.json()["token"]
                async with connect_mcp(MCP,token) as session:
                    result=(await run_turn(session,Conversation(),case["text"],profile,mode=mode)).as_dict()
                    cart=await call_tool(session,"view_cart")
                    history=await call_tool(session,"order_history")
                    checks,violations=evaluate_case(case,result,cart,history,dishes)
                    full=bool(checks) and all(x is not None for x in checks.values())
                    record.update(action=result["action"],answer=result["message"],checks=checks,violations=violations,
                        fully_scored=full,success=full and all(checks.values()) and not violations and result["action"]!="error",
                        tool_calls=len(result["trace"]),verification_tool_calls=2,model_calls=result["model_calls"],
                        input_tokens=result["input_tokens"],output_tokens=result["output_tokens"],usage_reports=result["usage_reports"],
                        cart_item_ids=[x["dish_id"] for x in cart["items"]],cart_total=cart["total_amount"],
                        preview_created=bool(result["preview"]),quote_total=result["quote_total"],trace=result["trace"])
                    if result["action"]=="error": record["error"]="Agent execution error"
            except Exception as exc:
                record.update(success=False,error=f"{type(exc).__name__}: {str(exc)[:300]}",fully_scored=False,violations=[])
            record["latency_seconds"]=round(time.perf_counter()-start,3)
            records.append(record)
            print(f'{case["id"]:02d} {"PASS" if record["success"] else "FAIL/UNVERIFIED"} | {record.get("action","error")} | {record["latency_seconds"]}s',flush=True)
            output.parent.mkdir(parents=True,exist_ok=True)
            output.write_text(json.dumps({"summary":summarize(records),"cases":records},indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(summarize(records),indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--limit",type=int,default=40)
    p.add_argument("--mode",choices=["hybrid","rules"],default="hybrid")
    p.add_argument("--output",type=Path,default=ROOT/"evals/results/eval_results.json")
    a=p.parse_args()
    asyncio.run(main(min(max(a.limit,1),40),a.mode,a.output))

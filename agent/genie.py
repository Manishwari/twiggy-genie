import json
import os
import re
import time
from decimal import Decimal
from dataclasses import dataclass,field,asdict
from agent.mcp_client import call_tool,ToolCallError
from agent.memory import Conversation
from agent.constraints import update_constraints,quantity
from agent.confirmation import affirmation,refusal
from agent.planner import parse_request
from agent.prompts import SYSTEM_PROMPT

@dataclass
class TurnResult:
    message:str
    action:str
    cart:dict|None=None
    preview:dict|None=None
    order:dict|None=None
    candidates:list[dict]=field(default_factory=list)
    quote_total:float|None=None
    trace:list[dict]=field(default_factory=list)
    model_calls:int=0
    input_tokens:int=0
    output_tokens:int=0
    usage_reports:int=0
    def as_dict(self): return asdict(self)

class ToolBridge:
    def __init__(self,session,on_event=None):
        self.session=session
        self.on_event=on_event
        self.trace=[]
        self.model_calls=self.input_tokens=self.output_tokens=self.usage_reports=0
    async def call(self,name,args=None):
        args=args or {}
        start=time.perf_counter()
        if self.on_event: self.on_event("tool",name)
        entry={"tool":name,"arguments":args,"ok":False}
        try:
            value=await call_tool(self.session,name,args)
            entry["ok"]=True
            return value
        except Exception as exc:
            entry["error"]=str(exc)[:400]
            raise
        finally:
            entry["latency_ms"]=round((time.perf_counter()-start)*1000,2)
            self.trace.append(entry)

def money(v): return f"₹{Decimal(str(v)):.2f}"

def dish_line(d,n=1):
    return f'{n} × {d["name"]} — {money(Decimal(str(d["price"]))*n)}, ETA {d["estimated_delivery_minutes"]} min'

def search_args(c,**filters):
    args={k:v for k,v in filters.items() if v is not None}
    for key in ("max_eta","min_spice","max_spice","diet","avoid_allergens"):
        if c.get(key) is not None: args[key]=c[key]
    if c.get("max_total") is not None: args["max_price"]=float(c["max_total"])
    return args

def flatten(restaurants):
    return [{**d,"restaurant_name":r["name"]} for r in restaurants for d in r["matching_dishes"]]

def choose(candidates,qty,budget,light=False):
    ordered=sorted(candidates,key=lambda d:(d["spice_level"] if light else 0, -d["rating"], Decimal(str(d["price"])),d["estimated_delivery_minutes"],d["id"]))
    affordable=[d for d in ordered if Decimal(str(d["price"]))*qty<=budget]
    return affordable[0] if affordable else None

async def preview(bridge,state,cart):
    data=await bridge.call("preview_order",state.constraints)
    state.pending=data
    state.extra_stage=False
    return TurnResult(f'Your cart is ready: {money(data["total_amount"])} · estimated {data["estimated_delivery_minutes"]} minutes. '
        + ("This total is above ₹2,000. Two separate approvals are required. " if data["requires_extra_confirmation"] else "")
        + "Shall I place this order? Please say yes or no.","preview",cart=cart,preview=data)

async def approve(bridge,state):
    if not state.pending:
        return TurnResult("There is no pending order preview. What would you like to order?","clarify")
    result=await bridge.call("place_order",{"confirmation_id":state.pending["confirmation_id"],"confirmed":True,"extra_confirmed":state.extra_stage})
    if result.get("status")=="AWAITING_EXTRA_CONFIRMATION":
        state.extra_stage=True
        return TurnResult("This order is above ₹2,000. Please confirm a second time. No order has been placed yet.",
                          "extra_confirmation",preview=state.pending,quote_total=float(result["total_amount"]))
    state.pending=None
    state.extra_stage=False
    state.last_order_id=result["id"]
    state.constraints={}
    state.suggested=None
    return TurnResult(f'Order placed successfully! Order ID: {result["id"]}. Status: {result["status"]}.',
                      "placed",order=result,cart=await bridge.call("view_cart"))

async def plan(bridge,state,text,profile,mode):
    lower=text.strip().casefold()
    cart=await bridge.call("view_cart")
    if not cart["items"] and not state.pending and not state.suggested:
        state.constraints={}
    if affirmation(text):
        if state.pending: return await approve(bridge,state)
        if state.suggested:
            item=state.suggested
            state.suggested=None
            updated=await bridge.call("add_to_cart",{"dish_id":item["id"],"quantity":item.get("quantity",1),**state.constraints})
            return await preview(bridge,state,updated)
        return TurnResult("There is no pending preview. Which food would you like?","clarify",cart=cart)
    if refusal(text) and (state.pending or state.suggested):
        state.pending=None;state.extra_stage=False;state.suggested=None
        return TurnResult("No order was placed. You can continue editing the cart.","declined",cart=cart)

    # No old approval can be reused after any other user turn.
    state.pending=None;state.extra_stage=False;state.suggested=None
    state.constraints=update_constraints({**cart.get("constraints",{}),**state.constraints},text)
    state.constraints={k:v for k,v in state.constraints.items() if v is not None and v!=[]}
    if "clear" in lower and "cart" in lower:
        state.constraints={}
        updated=await bridge.call("clear_cart")
        return TurnResult("Your cart is empty.","cart",cart=updated)
    if re.search(r"\b(track|status|where is my|cancel)\b",lower) and ("order" in lower or "food" in lower):
        found=re.search(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}",lower)
        oid=found.group(0) if found else state.last_order_id
        if not oid:
            history=await bridge.call("order_history")
            if not history: return TurnResult("You do not have any orders yet.","blocked",cart=cart)
            oid=history[0]["id"]
        order=await bridge.call("cancel_order" if "cancel" in lower else "track_order",{"order_id":oid})
        state.last_order_id=oid
        return TurnResult(f'Order {oid}: {order["status"]}.',"cancelled" if "cancel" in lower else "tracking",order=order,cart=cart)
    if lower in {"my orders","order history","show orders","show my orders"}:
        orders=await bridge.call("order_history")
        return TurnResult("\n".join(f'{o["id"]}: {o["status"]} · {money(o["total_amount"])}' for o in orders) or "No previous orders.","history",cart=cart)
    if re.search(r"\b(?:checkout|check out|place (?:my |the )?order|preview (?:my |the )?order|order my cart)\b",lower):
        if not cart["items"]: return TurnResult("Your cart is empty. What would you like to order?","clarify",cart=cart)
        return await preview(bridge,state,cart)
    if re.search(r"\b(show|view|what is in|what's in|check)\b",lower) and "cart" in lower:
        if not cart["items"]: return TurnResult("Your cart is empty.","cart",cart=cart)
        return await preview(bridge,state,cart)
    if re.search(r"\b(make (?:it|them)|quantity|change it to)\b",lower):
        if len(cart["items"])!=1:
            return TurnResult("Which dish should I change the quantity of?","clarify",cart=cart)
        item=cart["items"][0]
        updated=await bridge.call("update_cart_item",{"dish_id":item["dish_id"],"quantity":quantity(lower),**state.constraints})
        return await preview(bridge,state,updated)
    if "remove" in lower:
        matches=[i for i in cart["items"] if any(word in lower for word in i["dish_name"].casefold().split()) or i["dish_id"].casefold() in lower]
        target=matches[0] if len(matches)==1 else (cart["items"][0] if len(cart["items"])==1 else None)
        if not target: return TurnResult("Which item should I remove?","clarify",cart=cart)
        updated=await bridge.call("remove_cart_item",{"dish_id":target["dish_id"]})
        if not updated["items"]:
            state.constraints={}
            return TurnResult("Removed the dish. Your cart is empty.","cart",cart=updated)
        return await preview(bridge,state,updated)
    if "swap" in lower or "replace" in lower or ("less spicy" in lower and cart["items"]):
        if not cart["items"]: return TurnResult("Which dish do you want to swap? Your cart is empty.","clarify",cart=cart)
        matches=[i for i in cart["items"] if any(w in lower for w in i["dish_name"].casefold().split())]
        old=matches[0] if len(matches)==1 else (cart["items"][0] if len(cart["items"])==1 else None)
        if not old: return TurnResult("Which dish should I swap?","clarify",cart=cart)
        if "less spicy" in lower:
            state.constraints.pop("min_spice",None)
            if old["spice_level"]<=0: return TurnResult("This dish is already at the mildest spice level. Want a different dish?","clarify",cart=cart)
            state.constraints["max_spice"]=min(state.constraints.get("max_spice",5),old["spice_level"]-1)
        part=re.split(r"\b(?:for|with)\b",text,maxsplit=1)
        new_query=parse_request(part[1])["query"] if len(part)>1 and "something" not in part[1].casefold() else None
        restaurants=await bridge.call("search_restaurants",search_args(state.constraints,query=new_query,restaurant_id=old["restaurant_id"]))
        choices=[d for d in flatten(restaurants) if d["id"]!=old["dish_id"]]
        remaining=Decimal(str(cart["total_amount"]))-Decimal(str(old["subtotal"]))
        budget=min(Decimal(profile["budget"]),Decimal(str(state.constraints.get("max_total",profile["budget"]))))-remaining
        selected=choose(choices,old["quantity"],budget)
        if not selected and len(cart["items"])==1:
            choices=[d for d in flatten(await bridge.call("search_restaurants",search_args(state.constraints,query=new_query))) if d["id"]!=old["dish_id"]]
            selected=choose(choices,old["quantity"],budget)
        if not selected: return TurnResult("I couldn't find a compatible replacement within your constraints. Your cart is unchanged.","blocked",cart=cart)
        updated=await bridge.call("swap_cart_item",{"old_dish_id":old["dish_id"],"new_dish_id":selected["id"],**state.constraints})
        result=await preview(bridge,state,updated)
        result.message=f'Swapped {old["dish_name"]} for {selected["name"]}. '+result.message
        return result

    if re.search(r"\b(?:my usual|usual order|order again|reorder)\b",lower):
        history=await bridge.call("order_history")
        if not history: return TurnResult("You haven't ordered yet. Which cuisine would you like?","clarify",cart=cart)
        item=history[0]["items"][0]
        updated=await bridge.call("add_to_cart",{"dish_id":item["dish_id"],"quantity":item["quantity"],**state.constraints})
        return await preview(bridge,state,updated)

    parsed=parse_request(text)
    if not any((parsed["query"],parsed["cuisine"],parsed["restaurant_name"],parsed["restaurant_id"],parsed["dish_id"],
                state.constraints,parsed["light"])):
        if mode!="rules" and os.getenv("GOOGLE_API_KEY") and not re.fullmatch(r"\s*(?:something nice|order something|food|anything|hello|hi)\s*[.!]?",lower):
            return await gemini_fallback(bridge,state,text,profile,cart)
        return TurnResult("What would you prefer — a particular cuisine, dish, spice level or budget?","clarify",cart=cart)

    qty=parsed["quantity"]
    if not 1<=qty<=100: return TurnResult("Please choose a quantity between 1 and 100.","clarify",cart=cart)
    if parsed["dish_id"]:
        updated=await bridge.call("add_to_cart",{"dish_id":parsed["dish_id"],"quantity":qty,**state.constraints})
        return await preview(bridge,state,updated)
    filters={k:parsed[k] for k in ("query","cuisine","restaurant_name","restaurant_id") if parsed[k]}
    # Keep additions in the existing restaurant, rather than silently clear the cart.
    if cart["items"] and not filters.get("restaurant_id") and not filters.get("restaurant_name"):
        filters["restaurant_id"]=cart["items"][0]["restaurant_id"]
    restaurants=await bridge.call("search_restaurants",search_args(state.constraints,**filters))
    candidates=flatten(restaurants)
    budget=min(Decimal(profile["budget"]),Decimal(str(state.constraints.get("max_total",profile["budget"]))))-Decimal(str(cart["total_amount"]))
    selected=choose(candidates,qty,budget,parsed["light"])
    if parsed["recommendations"] and selected:
        lines=sorted([d for d in candidates if Decimal(str(d["price"]))<=budget],key=lambda d:(-d["rating"],d["price"]))[:3]
        state.suggested={**selected,"quantity":qty}
        return TurnResult("Available choices:\n"+"\n".join(dish_line(d) for d in lines)+"\nWould you like me to add "+selected["name"]+"?","recommend",cart=cart,candidates=lines)
    if not selected:
        if candidates:
            cheapest=min(candidates,key=lambda d:Decimal(str(d["price"])))
            quote=float(Decimal(str(cheapest["price"]))*qty+Decimal(str(cart["total_amount"])))
            extra=" This would exceed ₹2,000, so a second explicit confirmation would also be required." if quote>2000 else ""
            return TurnResult(f'{qty} × {cheapest["name"]} would cost {money(quote)}, more than your budget. '+extra+
                " I won't add it. Would you like fewer items or to update your default budget yourself?","budget_blocked",cart=cart,candidates=[cheapest],quote_total=quote)
        # Exact dish/cuisine/restaurant unavailable; propose a real safe alternative only.
        # Try same ingredient when possible, then broaden; do not silently add.
        alt_query=parsed["query"].split()[0] if parsed["query"] and " " in parsed["query"] else None
        if alt_query in {"prawn","egg","chicken"} and profile["diet"] in {"veg","jain"}: alt_query=None
        alt_filters={"query":alt_query} if alt_query else {}
        if cart["items"]: alt_filters["restaurant_id"]=cart["items"][0]["restaurant_id"]
        alternatives=flatten(await bridge.call("search_restaurants",search_args(state.constraints,**alt_filters)))
        if not alternatives and alt_query:
            alternatives=flatten(await bridge.call("search_restaurants",search_args(state.constraints,restaurant_id=alt_filters.get("restaurant_id"))))
        alternate=choose(alternatives,qty,budget)
        if alternate:
            state.suggested={**alternate,"quantity":qty}
            return TurnResult("I couldn't find the requested item or restaurant that meets your requirements. "
                +dish_line(alternate,qty)+" is an eligible alternative. Would you like that instead?","alternative",
                cart=cart,candidates=[alternate])
        if alternatives:
            cheapest=min(alternatives,key=lambda d:Decimal(str(d["price"])))
            quote=float(Decimal(str(cheapest["price"]))*qty+Decimal(str(cart["total_amount"])))
            extra=" An order above ₹2,000 would require a separate second confirmation." if quote>2000 else ""
            return TurnResult(f"The requested food is unavailable. An alternative, {qty} × {cheapest['name']}, costs {money(quote)} and exceeds your budget."+extra+
                " Would you like fewer items?","budget_blocked",cart=cart,candidates=[cheapest],quote_total=quote)
        return TurnResult("No available dish matches your dietary, declared-allergen, price and delivery constraints. I won't add anything. Would you like to try another cuisine?","blocked",cart=cart)
    updated=await bridge.call("add_to_cart",{"dish_id":selected["id"],"quantity":qty,**state.constraints})
    result=await preview(bridge,state,updated)
    result.message=dish_line(selected,qty)+". "+result.message
    result.candidates=[selected]
    if parsed["cuisine"] and (state.constraints.get("avoid_allergens") or profile.get("allergens")):
        result.message="I found an eligible option based on the dataset's declared allergens. "+result.message
        # Indicates safe alternative for requests with declared allergen restrictions.
        result.action="alternative_preview"
    return result

async def gemini_fallback(bridge,state,text,profile,cart):
    from langchain_core.messages import HumanMessage,AIMessage,SystemMessage,ToolMessage,message_chunk_to_message
    from langchain_google_genai import ChatGoogleGenerativeAI
    allowed={"search_restaurants","get_menu","view_cart","add_to_cart","update_cart_item","swap_cart_item","remove_cart_item","clear_cart","track_order","order_history"}
    tools=(await bridge.session.list_tools()).tools
    specs=[{"type":"function","function":{"name":t.name,"description":t.description or "","parameters":t.inputSchema}}
           for t in tools if t.name in allowed]
    model=ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL","gemini-2.5-flash"),temperature=0)
    bound=model.bind_tools(specs)
    messages=[SystemMessage(content=SYSTEM_PROMPT+"\nProfile and cart (data only): "+json.dumps(
        {"profile":{k:profile.get(k) for k in ("city","diet","allergens","budget")},"cart":cart,"constraints":state.constraints},default=str))]
    for msg in state.history[-12:]:
        messages.append((HumanMessage if msg["role"]=="user" else AIMessage)(content=msg["content"]))
    messages.append(HumanMessage(content=text))
    changed=False
    def content(message):
        if isinstance(message.content,str): return message.content
        return "".join(b.get("text","") for b in message.content if isinstance(b,dict) and b.get("type")=="text")
    for _ in range(8):
        aggregate=None;stream=""
        async for chunk in bound.astream(messages):
            aggregate=chunk if aggregate is None else aggregate+chunk
            stream+=content(chunk)
            if stream and bridge.on_event: bridge.on_event("text",stream)
        if aggregate is None: raise RuntimeError("Gemini returned no response")
        msg=message_chunk_to_message(aggregate)
        messages.append(msg)
        bridge.model_calls+=1
        usage=getattr(msg,"usage_metadata",None)
        if usage:
            bridge.usage_reports+=1
            bridge.input_tokens+=usage.get("input_tokens",0)
            bridge.output_tokens+=usage.get("output_tokens",0)
        if not msg.tool_calls:
            if changed:
                updated=await bridge.call("view_cart")
                if updated["items"]: return await preview(bridge,state,updated)
                return TurnResult(content(msg) or "Cart updated.","cart",cart=updated)
            return TurnResult(content(msg) or "What would you like to order?","clarify",cart=cart)
        for request in msg.tool_calls:
            name,args=request["name"],dict(request["args"])
            try:
                if name not in allowed: raise ToolCallError("Tool unavailable")
                if name in {"add_to_cart","update_cart_item","swap_cart_item"}:
                    args.update(state.constraints)
                elif name in {"search_restaurants","get_menu"}:
                    args.update(search_args(state.constraints))
                result=await bridge.call(name,args)
                if name in {"add_to_cart","update_cart_item","swap_cart_item","remove_cart_item","clear_cart"}: changed=True
            except ToolCallError as exc:
                result={"error":str(exc)}
            messages.append(ToolMessage(content=json.dumps(result,default=str),tool_call_id=request["id"],name=name))
    return TurnResult("I need more detail to finish this safely. Which dish would you like?","clarify",cart=await bridge.call("view_cart"))

async def run_turn(session,state:Conversation,text:str,profile:dict,on_event=None,mode=None):
    bridge=ToolBridge(session,on_event)
    try:
        result=await plan(bridge,state,text,profile,mode or os.getenv("GENIE_MODE","hybrid"))
    except ToolCallError as exc:
        # An unsuccessful place call can be verified using order_history; never claim success.
        state.pending=None;state.extra_stage=False
        result=TurnResult(f"I couldn't complete that action: {str(exc)[:400]}. No success is assumed. Check your cart or order history before retrying.","blocked")
        try: result.cart=await bridge.call("view_cart")
        except Exception: pass
    except Exception as exc:
        state.pending=None;state.extra_stage=False
        result=TurnResult(f"Genie couldn't finish the request ({type(exc).__name__}). Try again or use a simple dish name; verify the cart before confirming.","error")
        try: result.cart=await bridge.call("view_cart")
        except Exception: pass
    result.trace=bridge.trace
    result.model_calls=bridge.model_calls;result.input_tokens=bridge.input_tokens;result.output_tokens=bridge.output_tokens;result.usage_reports=bridge.usage_reports
    state.remember(text,result.message)
    return result

"""Real MCP protocol smoke test; run with the combined server already running."""
import argparse
import asyncio
import os
import uuid

import httpx
from dotenv import load_dotenv

from agent.mcp_client import connect_mcp, call_tool, ToolCallError

load_dotenv()
BASE = os.getenv("TWIGGY_API_URL", "http://127.0.0.1:8001").rstrip("/")
URL = os.getenv("MCP_SERVER_URL", BASE + "/mcp")
PROFILE = {"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 1000}

async def expect_error(session, name, arguments):
    try:
        await call_tool(session, name, arguments)
    except ToolCallError as exc:
        print("Rejected as expected:", name, str(exc)[:120])
    else:
        raise AssertionError(f"{name} unexpectedly succeeded")

async def main():
    async with httpx.AsyncClient(timeout=30) as client:
        no_auth = await client.post(URL, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        assert no_auth.status_code == 401, no_auth.text
        res = await client.post(BASE + "/api/eval/token", json=PROFILE)
        res.raise_for_status()
        token = res.json()["token"]
        other = await client.post(BASE + "/api/eval/token", json=PROFILE)
        other.raise_for_status()
        other_token = other.json()["token"]
    async with connect_mcp(URL, token) as session:
        tools = await session.list_tools()
        names = {tool.name for tool in tools.tools}
        required = {"search_restaurants", "get_menu", "add_to_cart", "view_cart",
                    "preview_order", "place_order", "track_order", "cancel_order"}
        assert required <= names, names
        print("TOOLS:", ", ".join(sorted(names)))
        restaurants = await call_tool(session, "search_restaurants", {"max_price": 300, "min_spice": 3})
        assert isinstance(restaurants, list)
        print("Search results:", len(restaurants))
        menu = await call_tool(session, "get_menu", {"restaurant_id": "R001"})
        assert any(d["id"] == "D0001" for d in menu)
        assert not (await call_tool(session, "view_cart"))["items"]
        await expect_error(session, "place_order", {"confirmation_id": str(uuid.uuid4()), "confirmed": True})
        await call_tool(session, "add_to_cart", {"dish_id": "D0001", "quantity": 1})
        preview = await call_tool(session, "preview_order")
        cid = preview["confirmation_id"]
        await expect_error(session, "place_order", {"confirmation_id": cid, "confirmed": False})
        await call_tool(session, "update_cart_item", {"dish_id": "D0001", "quantity": 2})
        await expect_error(session, "place_order", {"confirmation_id": cid, "confirmed": True})
        await call_tool(session, "update_cart_item", {"dish_id": "D0001", "quantity": 1})
        preview = await call_tool(session, "preview_order")
        cid = preview["confirmation_id"]
        async with connect_mcp(URL, other_token) as second:
            assert not (await call_tool(second, "view_cart"))["items"]
            await expect_error(second, "place_order", {"confirmation_id": cid, "confirmed": True})
        order = await call_tool(session, "place_order", {"confirmation_id": cid, "confirmed": True})
        print("Placed simulated order:", order["id"], order["status"])
        await expect_error(session, "place_order", {"confirmation_id": cid, "confirmed": True})
        assert not (await call_tool(session, "view_cart"))["items"]
        tracked = await call_tool(session, "track_order", {"order_id": order["id"]})
        print("Tracked:", tracked["status"])
        # Simulator allows cancellation only in the initial 20 seconds.
        if tracked["status"] in {"PLACED", "ACCEPTED"}:
            cancelled = await call_tool(session, "cancel_order", {"order_id": order["id"]})
            assert cancelled["status"] == "CANCELLED"
            print("Cancellation passed.")
    print("MCP SMOKE TEST PASSED. This is not the required 25-intent agent evaluation.")

if __name__ == "__main__":
    asyncio.run(main())

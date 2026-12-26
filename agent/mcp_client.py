import json
from contextlib import asynccontextmanager

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


class ToolCallError(RuntimeError):
    pass


@asynccontextmanager
async def connect_mcp(url: str, token: str):
    async with streamablehttp_client(
        url, headers={"Authorization": f"Bearer {token}"}, timeout=30,
    ) as (read, write, _):
        async with ClientSession(read, write) as session:
            await session.initialize()
            yield session


def unpack_result(result):
    text = "\n".join(item.text for item in result.content if item.type == "text")
    if result.isError:
        raise ToolCallError(text or "Tool call failed")
    value = result.structuredContent
    if value is None:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text
    if isinstance(value, dict) and set(value) == {"result"}:
        return value["result"]
    return value


async def call_tool(session, name: str, args: dict | None = None):
    return unpack_result(await session.call_tool(name, args or {}))

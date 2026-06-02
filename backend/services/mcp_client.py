"""MCP client bridge.

Connects CareIQ's backend to local MCP servers over stdio: discovers their tools
(so they can be offered to Claude) and routes tool calls through the MCP protocol.
Best-effort — if the SDK or a server is unavailable, MCP tools are simply not offered
and the agent falls back to its in-process tools.

The async MCP SDK is bridged to our synchronous tool phase via asyncio.run(); this is
safe because the /query and /query/stream paths run off the event loop (sync endpoint
+ threadpool-iterated streaming generator).
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from typing import Dict, List, Optional, Set

logger = logging.getLogger(__name__)

_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Each entry is an MCP server we connect to: a label + how to launch it (stdio).
_SERVERS = [{"label": "careiq-fda", "module": "mcp_servers.fda_server"}]

_tools_cache: Optional[List[Dict]] = None
_tool_to_server: Dict[str, str] = {}


def _server_params(module: str):
    from mcp import StdioServerParameters

    return StdioServerParameters(command=sys.executable, args=["-m", module], cwd=_BACKEND_DIR)


async def _alist(module: str) -> List:
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client

    async with stdio_client(_server_params(module)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()
            return list(result.tools)


async def _acall(module: str, name: str, args: Dict) -> str:
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client

    async with stdio_client(_server_params(module)) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(name, args)
            return "".join(getattr(block, "text", "") for block in result.content).strip()


def list_mcp_tools() -> List[Dict]:
    """Discover MCP tools (cached) as Anthropic tool specs."""
    global _tools_cache
    if _tools_cache is not None:
        return _tools_cache
    specs: List[Dict] = []
    for server in _SERVERS:
        try:
            for tool in asyncio.run(_alist(server["module"])):
                specs.append(
                    {
                        "name": tool.name,
                        "description": tool.description or "",
                        "input_schema": tool.inputSchema,
                    }
                )
                _tool_to_server[tool.name] = server["module"]
        except Exception as exc:  # pragma: no cover - best effort
            logger.warning("mcp_discovery_skipped %s: %s", server["label"], exc)
    _tools_cache = specs
    return specs


def mcp_tool_names() -> Set[str]:
    return {spec["name"] for spec in list_mcp_tools()}


def call_mcp_tool(name: str, args: Dict) -> str:
    module = _tool_to_server.get(name)
    if not module:
        return f"MCP tool '{name}' is not registered."
    try:
        return asyncio.run(_acall(module, name, args))
    except Exception as exc:  # pragma: no cover - best effort
        logger.warning("mcp_call_failed %s: %s", name, exc)
        return f"MCP tool '{name}' error: {exc}"

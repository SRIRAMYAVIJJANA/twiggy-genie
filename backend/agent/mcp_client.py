
cat > backend/agent/mcp_client.py <<'PY'
"""Authenticated MCP client for the Twiggy Genie agent.

Discovers tools from the existing MCP server and executes them using
the authenticated user's bearer token. No business logic is duplicated here.
"""

import json
import os
from copy import deepcopy
from typing import Any

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


DEFAULT_MCP_URL = (
    "https://twiggy-genie-mcp-5xph.onrender.com/mcp"
)

# These tools must never be autonomously invoked by the language model.
# Checkout continues through the existing explicit frontend approval flow.
BLOCKED_AGENT_TOOLS = {"place_order", "ping"}


def _mcp_url() -> str:
    return (
        os.getenv("MCP_SERVER_URL")
        or os.getenv("MCP_URL")
        or DEFAULT_MCP_URL
    ).strip()


def _openai_tool_definition(tool: Any) -> dict:
    """Convert an MCP tool schema into Groq/OpenAI function-tool format."""
    return {
        "type": "function",
        "function": {
            "name": tool.name,
            "description": tool.description or "",
            "parameters": deepcopy(tool.input_schema),
        },
    }


async def _connected_session(access_token: str):
    """Open an authenticated MCP session for one request."""
    if not access_token or not access_token.strip():
        raise ValueError("An authenticated access token is required.")

    http_client = httpx2.AsyncClient(
        headers={
            "Authorization": f"Bearer {access_token}",
        },
        timeout=httpx2.Timeout(30.0, read=300.0),
    )

    return http_client


async def discover_agent_tools(access_token: str) -> list[dict]:
    """Discover current MCP tools and expose safe tools to the agent."""
    http_client = await _connected_session(access_token)

    try:
        async with http_client:
            async with streamable_http_client(
                _mcp_url(),
                http_client=http_client,
            ) as (read_stream, write_stream):
                async with ClientSession(
                    read_stream,
                    write_stream,
                ) as session:
                    await session.initialize()

                    discovered = []
                    cursor = None

                    while True:
                        if cursor is None:
                            page = await session.list_tools()
                        else:
                            from mcp.types import PaginatedRequestParams

                            page = await session.list_tools(
                                params=PaginatedRequestParams(cursor=cursor)
                            )

                        for tool in page.tools:
                            if tool.name in BLOCKED_AGENT_TOOLS:
                                continue

                            discovered.append(
                                _openai_tool_definition(tool)
                            )

                        cursor = page.next_cursor
                        if not cursor:
                            break

                    return discovered
    except Exception as exc:
        raise RuntimeError(
            f"Could not discover Twiggy MCP tools: {exc}"
        ) from exc


def _tool_result_data(result: Any) -> Any:
    """Extract structured or textual content from an MCP result."""
    if result.is_error:
        messages = [
            item.text
            for item in (result.content or [])
            if getattr(item, "text", None)
        ]
        raise RuntimeError(
            "\n".join(messages) or "The MCP tool returned an error."
        )

    if result.structured_content is not None:
        return result.structured_content

    text_blocks = [
        item.text
        for item in (result.content or [])
        if getattr(item, "text", None)
    ]

    if not text_blocks:
        return {"message": "MCP tool completed without textual output."}

    combined = "\n".join(text_blocks)

    try:
        return json.loads(combined)
    except (TypeError, ValueError):
        return {"message": combined}


async def execute_agent_tool(
    access_token: str,
    tool_name: str,
    arguments: dict | None = None,
) -> Any:
    """Execute a discovered MCP tool for the authenticated user."""
    if tool_name in BLOCKED_AGENT_TOOLS:
        raise PermissionError(
            f"{tool_name} is not available for autonomous agent execution."
        )

    if not isinstance(arguments, dict):
        raise ValueError("Tool arguments must be a JSON object.")

    http_client = await _connected_session(access_token)

    try:
        async with http_client:
            async with streamable_http_client(
                _mcp_url(),
                http_client=http_client,
            ) as (read_stream, write_stream):
                async with ClientSession(
                    read_stream,
                    write_stream,
                ) as session:
                    await session.initialize()

                    result = await session.call_tool(
                        tool_name,
                        arguments,
                    )

                    return _tool_result_data(result)

    except (PermissionError, ValueError):
        raise
    except Exception as exc:
        raise RuntimeError(
            f"MCP execution failed for {tool_name}: {exc}"
        ) from exc
PY

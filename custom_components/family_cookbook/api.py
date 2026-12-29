"""Async client for The Family Cookbook MCP endpoint."""

from __future__ import annotations

import json
from typing import Any

import aiohttp


class FamilyCookbookAuthError(Exception):
    """Raised when the MCP bearer token is rejected."""


class FamilyCookbookConnectionError(Exception):
    """Raised when The Family Cookbook server cannot be reached."""


class FamilyCookbookClient:
    """Calls The Family Cookbook Streamable HTTP MCP endpoint."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        base_url: str,
        mcp_token: str,
    ) -> None:
        self._session = session
        self._base_url = base_url.rstrip("/")
        self._mcp_token = mcp_token.strip()
        self._req_id = 0

    @property
    def mcp_url(self) -> str:
        if self._base_url.endswith("/api/mcp"):
            return self._base_url
        if self._base_url.endswith("/api"):
            return f"{self._base_url}/mcp"
        return f"{self._base_url}/api/mcp"

    async def call_tool(
        self,
        name: str,
        arguments: dict[str, Any] | None = None,
    ) -> Any:
        """Invoke an MCP tool over Streamable HTTP JSON-RPC 2.0."""
        self._req_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self._req_id,
            "method": "tools/call",
            "params": {
                "name": name,
                "arguments": arguments or {},
            },
        }
        headers = {
            "Authorization": f"Bearer {self._mcp_token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }

        try:
            async with self._session.post(
                self.mcp_url,
                json=payload,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=30),
            ) as resp:
                if resp.status in (401, 403):
                    raise FamilyCookbookAuthError("Invalid or expired MCP token")
                text = await resp.text()
                if resp.status >= 400:
                    raise FamilyCookbookConnectionError(
                        f"MCP HTTP {resp.status}: {text[:200]}"
                    )
                rpc_message = _parse_mcp_response(
                    text, resp.headers.get("Content-Type", "")
                )
        except (FamilyCookbookAuthError, FamilyCookbookConnectionError):
            raise
        except aiohttp.ClientError as err:
            raise FamilyCookbookConnectionError(str(err)) from err

        if "error" in rpc_message:
            err = rpc_message["error"]
            msg = err.get("message", "Unknown MCP error") if isinstance(err, dict) else str(err)
            raise FamilyCookbookConnectionError(msg)

        result = rpc_message.get("result", {})
        if isinstance(result, dict) and result.get("isError"):
            content = result.get("content", [])
            err_text = content[0].get("text", "Tool error") if content else "Tool error"
            raise FamilyCookbookConnectionError(err_text)

        content = result.get("content", []) if isinstance(result, dict) else []
        for item in content:
            if isinstance(item, dict) and item.get("type") == "text":
                raw = item.get("text", "")
                try:
                    return json.loads(raw)
                except json.JSONDecodeError:
                    return raw
        return result

    async def list_recipes(
        self,
        query: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        args: dict[str, Any] = {"limit": limit}
        if query:
            args["query"] = query
        data = await self.call_tool("list_recipes", args)
        return data if isinstance(data, dict) else {"recipes": [], "total": 0}

    async def get_recipe(self, recipe_id: str) -> dict[str, Any]:
        data = await self.call_tool("get_recipe", {"id": recipe_id})
        if not isinstance(data, dict):
            raise FamilyCookbookConnectionError("Unexpected recipe payload")
        return data

    async def list_meal_plans(
        self,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> list[dict[str, Any]]:
        args: dict[str, Any] = {}
        if from_date:
            args["from"] = from_date
        if to_date:
            args["to"] = to_date
        data = await self.call_tool("list_meal_plans", args)
        return data if isinstance(data, list) else []

    async def get_grocery_list(
        self,
        from_date: str,
        to_date: str,
    ) -> list[dict[str, Any]]:
        data = await self.call_tool(
            "get_grocery_list",
            {"from": from_date, "to": to_date},
        )
        return data if isinstance(data, list) else []


def _parse_mcp_response(body: str, content_type: str) -> dict[str, Any]:
    """Parse either application/json or text/event-stream MCP responses."""
    if "text/event-stream" in content_type.lower():
        for line in body.splitlines():
            line = line.strip()
            if line.startswith("data:"):
                data_str = line[5:].strip()
                if not data_str:
                    continue
                try:
                    parsed = json.loads(data_str)
                    if isinstance(parsed, dict) and ("result" in parsed or "error" in parsed):
                        return parsed
                except json.JSONDecodeError:
                    continue
        raise FamilyCookbookConnectionError("No JSON-RPC response in SSE stream")

    try:
        parsed = json.loads(body)
    except json.JSONDecodeError as err:
        raise FamilyCookbookConnectionError(f"Invalid JSON response: {err}") from err
    if not isinstance(parsed, dict):
        raise FamilyCookbookConnectionError("Unexpected non-object JSON response")
    return parsed

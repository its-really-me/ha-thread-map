"""Minimal client for the OpenThread Border Router REST API (JSON:API, /api/...)."""

from __future__ import annotations

import asyncio
from contextlib import suppress
import json
import logging
from typing import Any

import aiohttp

from .topology import merge_live_node

_LOGGER = logging.getLogger(__name__)

JSONAPI = "application/vnd.api+json"


class OtbrError(Exception):
    """OTBR REST API not reachable or returned an error.

    `code` and `params` let the card show a translated message (I18N key "err_<code>");
    the English message stays for logs and bug reports.
    """

    def __init__(self, message: str, code: str = "otbr", **params: Any) -> None:
        super().__init__(message)
        self.code = code
        self.params = params


class OtbrRestClient:
    """Talks to the OTBR REST API (ot-br-posix, /api/node, /api/actions, /api/diagnostics)."""

    def __init__(self, session: aiohttp.ClientSession, url: str) -> None:
        self._session = session
        self._url = url.rstrip("/")

    async def _request(
        self, method: str, path: str, body: dict | None = None, timeout: float = 10, accept: str = JSONAPI
    ) -> Any:
        headers = {"Accept": accept}
        data = None
        if body is not None:
            headers["Content-Type"] = JSONAPI
            data = json.dumps(body)
        try:
            async with self._session.request(
                method,
                self._url + path,
                data=data,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                if resp.status == 204:
                    return None
                if resp.status >= 400:
                    raise OtbrError(f"{method} {path}: HTTP {resp.status}", "http", status=resp.status)
                return await resp.json(content_type=None)
        except ValueError as err:  # answer is not JSON
            raise OtbrError(f"{method} {path}: {err!r}", "bad_answer") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise OtbrError(f"{method} {path}: {err!r}", "unreachable") from err

    async def get_node(self) -> dict[str, Any]:
        """Return the border router's own node info (rloc16, extAddress, networkName, leaderData, ...).

        /api/node can be a snapshot from otbr-agent's start that is never refreshed (seen with
        ot-br-posix in Nov 2026: "state": "disabled", "rloc16": "0x0000" while the agent was a router
        for days). The legacy /node endpoint is read live, so its values take precedence.
        """
        resp = await self._request("GET", "/api/node")
        try:
            node = resp["data"]["attributes"]
        except (KeyError, TypeError) as err:
            raise OtbrError("/api/node: unexpected answer (REST API too old?)", "bad_answer") from err
        try:
            legacy = await self._request("GET", "/node", accept="application/json")
        except OtbrError as err:
            _LOGGER.debug("Legacy /node not available, using /api/node only: %s", err)
            return node
        return merge_live_node(node, legacy)

    async def diagnose(self, destination: str, types: list[str], timeout: int = 8) -> dict[str, Any] | None:
        """Run a network diagnostic query against one node (RLOC16 like "0x8400" or extended address).

        Returns the diagnostic attributes, or None if the node did not answer in time.
        The action and its result are deleted again so the collections on the OTBR do not grow.
        """
        body = {
            "data": [
                {
                    "type": "getNetworkDiagnosticTask",
                    "attributes": {"destination": destination, "types": types, "timeout": timeout},
                }
            ]
        }
        resp = await self._request("POST", "/api/actions", body)
        try:
            action_id = resp["data"][0]["id"]
        except (KeyError, IndexError, TypeError) as err:
            raise OtbrError("/api/actions: unexpected answer", "bad_answer") from err

        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout + 5
        try:
            await asyncio.sleep(0.05)
            while True:
                action = (await self._request("GET", f"/api/actions/{action_id}"))["data"]
                status = action["attributes"].get("status")
                if status == "completed":
                    result_id = (
                        action.get("relationships", {}).get("result", {}).get("data", {}).get("id")
                    )
                    if not result_id:
                        return None
                    result = (await self._request("GET", f"/api/diagnostics/{result_id}"))["data"]["attributes"]
                    with suppress(OtbrError):
                        await self._request("DELETE", f"/api/diagnostics/{result_id}")
                    return result
                if status in ("failed", "stopped"):
                    return None
                if loop.time() > deadline:
                    _LOGGER.debug("Diagnostic action %s for %s still %s, giving up", action_id, destination, status)
                    return None
                await asyncio.sleep(0.25)
        finally:
            with suppress(OtbrError):
                await self._request("DELETE", f"/api/actions/{action_id}")

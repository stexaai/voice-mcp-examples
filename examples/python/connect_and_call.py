"""
Stexa Voice MCP — Python client example.

Requires: pip install httpx

Usage:
    client = StexaMCPClient(api_key="stx_live_YOUR_KEY")

    # Fire-and-forget: returns call_id immediately
    result = client.call_outbound("+79991234567")
    call_id = result["call_id"]

    # Wait for completion: blocks up to 90s, returns full transcript
    result = client.call_outbound("+79991234567", wait=True)
    for turn in result["transcript"]:
        print(f"[{turn['role']}] {turn['text']}")

    # Poll status manually
    status = client.get_call_status(call_id)
    print(status["status"])  # queued / ringing / talking / completed / failed

    # Get transcript of a completed call
    transcript = client.get_transcript(call_id)

    # List recent calls
    calls = client.list_recent_calls(limit=10, origin="mcp")
"""

from __future__ import annotations

import time
from typing import Any

import httpx

MCP_URL = "https://stexa.ru/mcp/v1/jsonrpc"


class StexaMCPClient:
    """Minimal synchronous MCP client for Stexa Voice API."""

    def __init__(self, api_key: str, timeout: int = 95) -> None:
        self._headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        self._timeout = timeout
        self._request_id = 0

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def call_outbound(
        self,
        phone: str,
        *,
        scenario_id: str | None = None,
        vars: dict[str, str] | None = None,
        wait: bool = False,
        max_duration_s: int = 300,
    ) -> dict[str, Any]:
        """Make an outbound voice call.

        Args:
            phone: E.164 phone number, e.g. "+79991234567"
            scenario_id: custom scenario (default: tenant default)
            vars: template variables like {"name": "Ivan", "date": "Tuesday"}
            wait: if True, blocks up to 90s and returns full transcript
            max_duration_s: max call length in seconds (30–600)

        Returns:
            When wait=False: {"call_id": "oc:42", "status": "queued", ...}
            When wait=True:  {"call_id": "oc:42", "status": "completed",
                              "transcript": [...], "summary": "..."}
        """
        args: dict[str, Any] = {
            "phone": phone,
            "wait_for_completion": wait,
            "max_duration_s": max_duration_s,
        }
        if scenario_id:
            args["scenario_id"] = scenario_id
        if vars:
            args["vars"] = vars

        return self._tool_call("stexa_call_outbound", args)

    def get_call_status(self, call_id: str) -> dict[str, Any]:
        """Get current status of a call.

        Returns:
            {"call_id": "oc:42", "status": "talking", "duration_s": 34, ...}
            status: queued | ringing | talking | completed | failed
        """
        return self._tool_call("stexa_get_call_status", {"call_id": call_id})

    def get_transcript(
        self, call_id: str, *, include_summary: bool = True
    ) -> dict[str, Any]:
        """Get conversation transcript of a completed call.

        Returns:
            {"status": "completed", "transcript": [...], "summary": "..."}
        """
        return self._tool_call(
            "stexa_get_transcript",
            {"call_id": call_id, "include_summary": include_summary},
        )

    def list_recent_calls(
        self,
        *,
        phone: str | None = None,
        since: str | None = None,
        limit: int = 20,
        origin: str = "all",
    ) -> dict[str, Any]:
        """List recent calls with optional filters.

        Args:
            phone: filter by E.164 number
            since: ISO-8601 timestamp (default: 7 days ago)
            limit: max results, 1–100
            origin: "all" | "mcp" | "manual" | "scheduled"

        Returns:
            {"calls": [...], "total_returned": N, "has_more": bool}
        """
        args: dict[str, Any] = {"limit": limit, "origin": origin}
        if phone:
            args["phone"] = phone
        if since:
            args["since"] = since
        return self._tool_call("stexa_list_recent_calls", args)

    def poll_until_complete(
        self,
        call_id: str,
        *,
        poll_interval: float = 3.0,
        timeout: float = 120.0,
    ) -> dict[str, Any]:
        """Poll call status until completed/failed or timeout.

        Alternative to wait_for_completion=True when you need
        intermediate status updates.

        Returns final status dict from get_call_status.
        """
        deadline = time.monotonic() + timeout
        while True:
            status = self.get_call_status(call_id)
            state = status.get("status", "")
            if state in ("completed", "failed"):
                return status
            if time.monotonic() >= deadline:
                return {**status, "_timeout": True}
            time.sleep(poll_interval)

    # ------------------------------------------------------------------
    # Low-level JSON-RPC
    # ------------------------------------------------------------------

    def _tool_call(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Send tools/call JSON-RPC request. Returns the tool result dict."""
        self._request_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": self._request_id,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
        resp = httpx.post(
            MCP_URL,
            json=payload,
            headers=self._headers,
            timeout=self._timeout,
        )
        resp.raise_for_status()
        data = resp.json()

        if "error" in data:
            err = data["error"]
            raise StexaMCPError(err.get("message", "unknown"), err.get("code", -1), err.get("data"))

        result = data.get("result", {})
        # Unwrap MCP content envelope: result.content[0].text is JSON
        content = result.get("content", [])
        if content and isinstance(content[0], dict):
            import json
            try:
                return json.loads(content[0]["text"])
            except (KeyError, ValueError):
                pass
        return result


class StexaMCPError(Exception):
    """Raised when the MCP server returns a JSON-RPC error."""

    def __init__(self, message: str, code: int, data: Any = None) -> None:
        super().__init__(f"[{code}] {message}")
        self.code = code
        self.data = data


# ------------------------------------------------------------------
# Demo: run as script
# ------------------------------------------------------------------
if __name__ == "__main__":
    import os
    import json

    api_key = os.environ.get("STEXA_API_KEY")
    if not api_key:
        print("Set STEXA_API_KEY environment variable first.")
        print("  export STEXA_API_KEY=stx_live_YOUR_KEY")
        raise SystemExit(1)

    phone = os.environ.get("STEXA_TEST_PHONE", "+79991234567")

    client = StexaMCPClient(api_key=api_key)

    print("=== Recent calls (last 7 days) ===")
    calls = client.list_recent_calls(limit=5, origin="mcp")
    for c in calls.get("calls", []):
        print(f"  {c['call_id']}  {c['status']:12s}  {c['phone']}  {c.get('summary', '')[:60]}")

    print(f"\n=== Making a call to {phone} (wait_for_completion=True) ===")
    result = client.call_outbound(phone, wait=True)
    print(json.dumps(result, ensure_ascii=False, indent=2))

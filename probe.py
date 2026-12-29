"""Preuve executable : compare REST vs MCP sur la meme application FastAPI.

Lance les deux serveurs (open :8000, secure :8001) puis envoie de vraies
requetes HTTP / JSON-RPC MCP. Aucune moquerie, tout passe par le reseau local.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

HERE = Path(__file__).parent
PY = sys.executable
REST_API_KEY = "rest-api-key-demo"
MCP_BEARER = "mcp-bearer-demo"


def start_server(port: int, secure: bool):
    env = os.environ.copy()
    if secure:
        env["MCP_SECURE"] = "1"
    proc = subprocess.Popen(
        [PY, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=HERE,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(60):
        try:
            if httpx.get(f"http://127.0.0.1:{port}/openapi.json", timeout=0.5).status_code == 200:
                return proc
        except Exception:
            time.sleep(0.25)
    proc.terminate()
    raise RuntimeError(f"server on port {port} did not start")


def parse_body(text: str, content_type: str) -> dict | None:
    if "text/event-stream" in content_type:
        for line in text.splitlines():
            if line.startswith("data: "):
                return json.loads(line[6:])
        return None
    return json.loads(text) if text.strip() else None


def mcp_rpc(url: str, method: str, params: dict | None = None, bearer: str | None = None,
            session_id: str | None = None) -> tuple[int, dict | None]:
    headers = {
        "Accept": "application/json, text/event-stream",
        "Content-Type": "application/json",
    }
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    payload = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        payload["params"] = params
    r = httpx.post(url, json=payload, headers=headers, timeout=10.0)
    return r.status_code, parse_body(r.text, r.headers.get("content-type", ""))


def init(url: str, bearer: str | None = None) -> tuple[int, str | None]:
    status, body = mcp_rpc(
        url,
        "initialize",
        {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "probe", "version": "1.0"}},
        bearer=bearer,
    )
    return status, None


def show(label: str, value):
    print(f"{label}: {value}")


def main():
    procs = [start_server(8000, False), start_server(8001, True)]
    try:
        base_open = "http://127.0.0.1:8000"
        base_secure = "http://127.0.0.1:8001"

        print("=== 1. REST : Depends(require_api_key) fonctionne ===")
        r = httpx.get(f"{base_open}/admin/revenue")
        show("GET /admin/revenue sans cle", f"{r.status_code} {r.text}")
        r = httpx.get(f"{base_open}/admin/revenue", headers={"X-API-Key": REST_API_KEY})
        show("GET /admin/revenue avec X-API-Key", f"{r.status_code} {r.text}")
        r = httpx.get(f"{base_open}/items/plumbus/stock")
        show("GET /items/plumbus/stock (public)", f"{r.status_code} {r.text}")

        print("\n=== 2. MCP ouvert : Depends() NE protege PAS les tools ===")
        status, _ = init(f"{base_open}/assistant")
        show("initialize /assistant sans token", status)
        status, body = mcp_rpc(f"{base_open}/assistant", "tools/list")
        tools = (body or {}).get("result", {}).get("tools", [])
        show("tools/list sans token", f"{status} -> {[t['name'] for t in tools]}")
        for t in tools:
            if t["name"] == "admin_revenue_tool":
                show("schema admin_revenue_tool (arguments_client)", json.dumps(t["inputSchema"], ensure_ascii=False))
        status, body = mcp_rpc(
            f"{base_open}/assistant",
            "tools/call",
            {"name": "get_stock", "arguments": {"item": "plumbus"}},
        )
        show("tools/call get_stock sans auth", f"{status} -> {body}")
        status, body = mcp_rpc(
            f"{base_open}/assistant",
            "tools/call",
            {"name": "admin_revenue_tool", "arguments": {"api_key": "nimportequoi"}},
        )
        show("tools/call admin_revenue_tool avec api_key fourni par le client", f"{status} -> {body}")

        print("\n=== 3. MCP protege : app.mcp(auth=...) ===")
        status, _ = init(f"{base_secure}/assistant")
        show("initialize /assistant sans token", status)
        status, _ = init(f"{base_secure}/assistant", bearer=MCP_BEARER)
        show("initialize /assistant avec Bearer valide", status)
        status, body = mcp_rpc(f"{base_secure}/assistant", "tools/list", bearer=MCP_BEARER)
        tools = (body or {}).get("result", {}).get("tools", [])
        show("tools/list avec Bearer valide", f"{status} -> {[t['name'] for t in tools]}")
    finally:
        for p in procs:
            p.terminate()
            p.wait(timeout=5)


if __name__ == "__main__":
    main()

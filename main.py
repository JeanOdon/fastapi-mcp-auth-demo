"""FastAPI + MCP (Dec 28, 2026): une fonction, deux surfaces, deux models d'auth.

Lance le serveur "ouvert" (par defaut, comme dans la doc officielle) :
    uvicorn main:app --port 8000

Lance le serveur "protege" (auth MCP explicite) :
    MCP_SECURE=1 uvicorn main:app --port 8001

Demo du test de selection AI-Driven Dev :
"FastAPI now supports MCP" -> bruit ou shift ? (spoiler : shift, mais avec un
piege d'authentification majeur : Depends() ne protege pas les tools MCP).
"""

import os
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastmcp.dependencies import Depends as MCPDepends

REST_API_KEY = "rest-api-key-demo"
MCP_BEARER = "mcp-bearer-demo"


def get_inventory() -> dict[str, int]:
    """Source de verite partagee entre l'API REST et le serveur MCP."""
    return {"plumbus": 5, "portal-gun": 2}


def require_api_key(x_api_key: str = Header(default="")) -> str:
    """Protection REST classique : attend l'en-tete X-API-Key."""
    if x_api_key != REST_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing X-API-Key")
    return x_api_key


Inventory = Annotated[
    dict[str, int],
    Depends(get_inventory),
    MCPDepends(get_inventory),
]


def build_app() -> FastAPI:
    app = FastAPI(title="FastAPI MCP Auth Demo")

    mcp_kwargs = {}
    if os.getenv("MCP_SECURE") == "1":
        # protection au niveau du transport MCP (Bearer token), pas de Depends()
        from fastmcp.server.auth import AccessToken, TokenVerifier

        class DemoTokenVerifier(TokenVerifier):
            async def verify_token(self, token: str) -> AccessToken | None:
                if token != MCP_BEARER:
                    return None
                return AccessToken(token=token, client_id="demo-client", scopes=["read"])

        mcp_kwargs["auth"] = DemoTokenVerifier()

    mcp = app.mcp("/assistant", **mcp_kwargs)

    # 1) Meme fonction : endpoint REST + tool MCP, dependance partagee via Annotated
    @mcp.tool
    @app.get("/items/{item}/stock")
    def get_stock(item: str, stock: Inventory) -> int:
        """Get the number of units of an item in stock."""
        return stock.get(item, 0)

    # 2) Endpoint REST protege par Depends(require_api_key)
    @app.get("/admin/revenue")
    def admin_revenue(api_key: Annotated[str, Depends(require_api_key)]) -> dict[str, int]:
        return {"revenue_eur": 42000}

    # 3) Piege : le meme Depends() sur un tool MCP devient un ARGUMENT du client
    @mcp.tool
    def admin_revenue_tool(
        api_key: Annotated[str, Depends(require_api_key)],
    ) -> dict[str, int]:
        """Return internal revenue (intended to require authentication)."""
        return {"revenue_eur": 42000}

    return app


app = build_app()

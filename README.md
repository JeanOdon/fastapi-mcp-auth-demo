# FastAPI + MCP : `Depends()` protège REST, pas les tools MCP

Démo reproducible avec **FastAPI 0.169.1** et **FastMCP 4.2.11** (`app.mcp()`) : une même fonction est exposée en endpoint REST et en tool MCP. Les `Depends()` FastAPI protègent l'API REST mais ne s'appliquent pas aux tools MCP — `app.mcp(auth=...)` est nécessaire pour protéger le transport MCP.

> `REST_API_KEY` (`rest-api-key-demo`, dans `main.py`) et `MCP_BEARER` (`mcp-bearer-demo`) sont des **tokens de démo locaux uniquement** : codés en dur pour la reproduction, sans secret ni usage en production.

## Résultats (`probe_output.txt`)

`probe.py` lance deux vrais serveurs (`127.0.0.1:8000` ouvert, `127.0.0.1:8001` avec `MCP_SECURE=1`) et envoie des requêtes HTTP / JSON-RPC MCP.

| Appel | Résultat | Lecture |
|---|---|---|
| `GET /admin/revenue` sans `X-API-Key` | `401` | `Depends(require_api_key)` protège REST ✅ |
| `GET /admin/revenue` avec `X-API-Key` | `200` | REST authentifié ✅ |
| `tools/call get_stock` sans auth | `200` | tool MCP exposé sans clé |
| `tools/call admin_revenue_tool` avec `api_key: "nimportequoi"` | `200` | `Depends()` devient un argument client : auth contournée ❌ |
| `app.mcp(auth=...)` + `initialize` sans Bearer / avec Bearer | `401` / `200` | correction au niveau du transport MCP ✅ |

## Reproduire

Le script démarre et arrête les deux serveurs automatiquement.

**Windows (PowerShell)**

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe probe.py
```

**Linux / macOS**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python probe.py
```

**Serveurs manuels (deux terminaux)**

```powershell
# Windows — terminal 1 / terminal 2
uvicorn main:app --port 8000
$env:MCP_SECURE="1"; uvicorn main:app --port 8001
```

```bash
# Linux / macOS — terminal 1 / terminal 2
uvicorn main:app --port 8000
MCP_SECURE=1 uvicorn main:app --port 8001
```

## Fichiers

- `main.py` : application FastAPI + MCP (`MCP_SECURE=1` active `app.mcp(auth=...)`)
- `probe.py` : script de preuve réseau (REST + MCP)
- `probe_output.txt` : sortie réelle enregistrée
- `requirements.txt` : dépendances figées (`fastmcp-slim[server]` requis pour `app.mcp()`)

Sources : https://fastapi.tiangolo.com/tutorial/mcp/ · https://gofastmcp.com/docs/servers/auth/authentication

import time
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import token_store as token_store_mod
from .ip_allowlist import ClientIpAllowlistMiddleware, reload_allowed_ips
from .routers import admin, auth, data, meta
from .settings import settings
from .token_store import TokenStore

_docs = None if settings.disable_openapi_docs else "/docs"
_redoc = None if settings.disable_openapi_docs else "/redoc"
_openapi = None if settings.disable_openapi_docs else "/openapi.json"

app = FastAPI(
    title=settings.api_title,
    version="0.1.0",
    docs_url=_docs,
    redoc_url=_redoc,
    openapi_url=_openapi,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(ClientIpAllowlistMiddleware)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(meta.router, prefix="/api/v1")
app.include_router(data.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")


@app.on_event("startup")
def _startup() -> None:
    ttl = int(settings.jwt_expire_minutes * 60 * 1.5)
    token_store_mod.store = TokenStore(ttl_seconds=ttl)
    if settings.api_ip_whitelist_enabled:
        try:
            n = reload_allowed_ips()
            print(f"[startup] API IP 白名单已加载 {n} 条（tenant_client_bind）")
        except Exception as e:
            print(f"[startup] 警告: 无法加载 IP 白名单（请检查 GATEWAY_* 与 tenant_client_bind 表）: {e}")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "ts": str(int(time.time()))}


_web_dist = Path(__file__).resolve().parents[2] / "web" / "dist"
if _web_dist.is_dir():
    app.mount("/", StaticFiles(directory=str(_web_dist), html=True), name="web")

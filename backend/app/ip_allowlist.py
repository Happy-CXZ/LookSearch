from __future__ import annotations

import threading

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from .gateway_db import list_client_bind_ips
from .request_util import get_client_ip
from .settings import settings

_lock = threading.Lock()
_allowed_ips: frozenset[str] = frozenset()


def reload_allowed_ips() -> int:
    global _allowed_ips
    ips = frozenset(list_client_bind_ips())
    with _lock:
        _allowed_ips = ips
    return len(ips)


def is_allowed(client_ip: str) -> bool:
    with _lock:
        allowed = _allowed_ips
    return client_ip in allowed


class ClientIpAllowlistMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not settings.api_ip_whitelist_enabled:
            return await call_next(request)

        path = request.url.path
        if path == "/health" and settings.allow_health_without_allowlist:
            return await call_next(request)

        client_ip = get_client_ip(request)
        if settings.allow_localhost_api and client_ip in ("127.0.0.1", "::1"):
            return await call_next(request)

        if not is_allowed(client_ip):
            return JSONResponse(
                status_code=403,
                content={"detail": "客户端 IP 不在 API 访问白名单中，请联系管理员。"},
            )
        return await call_next(request)

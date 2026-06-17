from __future__ import annotations

import json

from .gateway_db import resolve_tenant_id_by_ip
from .settings import settings


def resolve_tenant_id_for_client(client_ip: str) -> int | None:
    if settings.dev_default_tenant_id > 0 and client_ip in ("127.0.0.1", "::1"):
        return settings.dev_default_tenant_id
    raw = settings.client_ip_tenant_map_json.strip()
    if raw:
        try:
            m: dict[str, object] = json.loads(raw)
            v = m.get(client_ip)
            if v is not None:
                return int(v)
        except (json.JSONDecodeError, TypeError, ValueError):
            pass
    return resolve_tenant_id_by_ip(client_ip)

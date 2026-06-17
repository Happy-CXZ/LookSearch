from __future__ import annotations

import secrets
import threading
import time
from dataclasses import dataclass
from typing import Any


@dataclass
class SessionPayload:
    mysql_host: str
    mysql_port: int
    schema: str
    db_user: str
    db_password: str
    tenant_id: int
    user_id: int
    username: str
    role: str
    hospital_short_name: str
    created_at: float
    can_switch_tenant: bool = False


class TokenStore:
    """In-memory session store keyed by opaque token id (stored in JWT)."""

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = ttl_seconds
        self._lock = threading.Lock()
        self._data: dict[str, SessionPayload] = {}

    def issue(self, payload: SessionPayload) -> str:
        jti = secrets.token_urlsafe(32)
        with self._lock:
            self._purge_locked()
            self._data[jti] = payload
        return jti

    def get(self, jti: str) -> SessionPayload | None:
        with self._lock:
            self._purge_locked()
            p = self._data.get(jti)
            if p is None:
                return None
            if time.time() - p.created_at > self._ttl:
                del self._data[jti]
                return None
            return p

    def update(self, jti: str, payload: SessionPayload) -> bool:
        with self._lock:
            self._purge_locked()
            if jti not in self._data:
                return False
            self._data[jti] = payload
            return True

    def revoke(self, jti: str) -> None:
        with self._lock:
            self._data.pop(jti, None)

    def _purge_locked(self) -> None:
        now = time.time()
        dead = [k for k, v in self._data.items() if now - v.created_at > self._ttl]
        for k in dead:
            del self._data[k]


store: TokenStore | None = None


def get_store() -> TokenStore:
    global store
    if store is None:
        raise RuntimeError("TokenStore not initialized")
    return store

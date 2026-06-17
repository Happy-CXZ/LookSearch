from __future__ import annotations

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError

from .security import decode_token, get_jti_from_payload
from .token_store import SessionPayload, get_store

_bearer = HTTPBearer(auto_error=False)


def get_session(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> SessionPayload:
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        data = decode_token(creds.credentials)
        jti = get_jti_from_payload(data)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token") from None
    store = get_store()
    payload = store.get(jti)
    if payload is None:
        raise HTTPException(status_code=401, detail="Session expired or logged out")
    return payload


def require_admin(session: SessionPayload = Depends(get_session)) -> SessionPayload:
    if session.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return session

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt

from .settings import settings


def create_access_token(
    *,
    jti: str,
    subject: str,
    schema: str,
    tenant_id: int,
    user_id: int,
    role: str,
) -> str:
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=settings.jwt_expire_minutes)
    payload: dict[str, Any] = {
        "sub": subject,
        "schema": schema,
        "jti": jti,
        "tenant_id": tenant_id,
        "user_id": user_id,
        "role": role,
        "exp": expire,
        "iat": now,
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


def get_jti_from_payload(data: dict[str, Any]) -> str:
    jti = data.get("jti")
    if not jti or not isinstance(jti, str):
        raise JWTError("missing jti")
    return jti

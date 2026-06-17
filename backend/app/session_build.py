from __future__ import annotations

import time
from typing import Any

from fastapi import HTTPException

from .mysql_util import ping_session
from .tenant_connect import mysql_params_from_tenant_row
from .token_store import SessionPayload


def session_from_tenant_user(
    trow: dict[str, Any],
    urow: dict[str, Any],
) -> SessionPayload:
    db_user = str(trow.get("db_user") or "").strip()
    db_password = str(trow.get("db_password") or "")
    if not db_user or not db_password:
        raise HTTPException(
            status_code=500,
            detail="院区 MySQL 账号未配置，请在 schema_link 中填写 db_user / db_password",
        )
    host, port, schema, db_user, db_password = mysql_params_from_tenant_row(trow)
    tid = int(trow["tenant_id"])
    return SessionPayload(
        mysql_host=host,
        mysql_port=port,
        schema=schema,
        db_user=db_user,
        db_password=db_password,
        tenant_id=tid,
        user_id=int(urow["id"]),
        username=str(urow["username"]),
        role=str(urow["role"]),
        hospital_short_name=str(trow["hospital_short_name"]),
        created_at=time.time(),
    )


def connect_session(payload: SessionPayload) -> None:
    try:
        ping_session(payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"连接院区库失败: {e}") from e

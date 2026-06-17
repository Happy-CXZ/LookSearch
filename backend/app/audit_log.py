from __future__ import annotations

import json
import logging
from typing import Any

from .gateway_db import gateway_connection

logger = logging.getLogger(__name__)


def write_audit(
    *,
    tenant_id: int,
    user_id: int,
    username: str,
    action: str,
    resource: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    payload = json.dumps(detail, ensure_ascii=False) if detail else None
    try:
        with gateway_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO audit_log
                    (tenant_id, user_id, username, action, resource, detail_json)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
                    (tenant_id, user_id, username, action, resource, payload),
                )
            conn.commit()
    except Exception as exc:
        # 审计失败不阻断主流程，但须写日志便于排查（表缺失、字段不匹配等）
        logger.warning(
            "audit_log 写入失败 action=%s tenant_id=%s user=%s: %s",
            action,
            tenant_id,
            username,
            exc,
            exc_info=True,
        )

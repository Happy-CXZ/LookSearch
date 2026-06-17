from __future__ import annotations

from typing import Any

from .settings import settings


def mysql_params_from_tenant_row(trow: dict[str, Any]) -> tuple[str, int, str, str, str]:
    """
    解析院区 MySQL 连接：host, port, database, user, password。

    中心服务器 221 本机多库：host/port 来自 .env；database 为 schema_link.schema_name（即 MySQL 库名）。
    每家医院可配置独立 db_user / db_password。
    """
    host = trow.get("db_host") or settings.mysql_host
    raw_port = trow.get("db_port")
    port = int(raw_port) if raw_port is not None else settings.mysql_port
    return (
        str(host),
        port,
        str(trow["schema_name"]),
        str(trow["db_user"]),
        str(trow["db_password"]),
    )

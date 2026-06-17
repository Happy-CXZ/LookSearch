from __future__ import annotations

from contextlib import contextmanager
from typing import Any, Generator

import pymysql

from .constants import BUREAU_TENANT_ID
from .settings import settings


def _policy_table(kind: str) -> str:
    if kind == "search":
        return settings.policy_search_table
    if kind == "copy":
        return settings.policy_copy_table
    raise ValueError("policy kind")


@contextmanager
def gateway_connection() -> Generator[pymysql.connections.Connection, None, None]:
    conn = pymysql.connect(
        host=settings.gateway_host,
        port=settings.gateway_port,
        user=settings.gateway_user,
        password=settings.gateway_password,
        database=settings.gateway_database,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=settings.connect_timeout,
    )
    try:
        yield conn
    finally:
        conn.close()


def resolve_tenant_id_by_ip(client_ip: str) -> int | None:
    bt = settings.tenant_bind_table
    with gateway_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"SELECT tenant_id FROM `{bt}` WHERE bind_ip = %s LIMIT 1",
                (client_ip,),
            )
            row = cur.fetchone()
            if row:
                return int(row["tenant_id"])
    return None


def list_client_bind_ips() -> list[str]:
    bt = settings.tenant_bind_table
    with gateway_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT bind_ip FROM `{bt}` ORDER BY bind_ip")
            return [str(r["bind_ip"]) for r in cur.fetchall()]


def is_bureau_bind(tenant_id: int | None) -> bool:
    return tenant_id == BUREAU_TENANT_ID


def list_tenant_rows() -> list[dict[str, Any]]:
    """在运医院列表（schema_link），供公卫科切换院区。"""
    sl = settings.schema_link_table
    with gateway_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT tenant_id, tenant_code, hospital_name, hospital_short_name,
                       schema_name, db_user, db_password
                FROM `{sl}` ORDER BY tenant_id
                """
            )
            return list(cur.fetchall())


def fetch_tenant_row(tenant_id: int) -> dict[str, Any] | None:
    sl = settings.schema_link_table
    with gateway_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT tenant_id, tenant_code, hospital_name, hospital_short_name,
                       schema_name, db_user, db_password
                FROM `{sl}` WHERE tenant_id = %s LIMIT 1
                """,
                (tenant_id,),
            )
            return cur.fetchone()


def fetch_app_user(tenant_id: int, username: str) -> dict[str, Any] | None:
    with gateway_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, tenant_id, username, password_hash, role, is_active
                FROM app_user
                WHERE tenant_id = %s AND username = %s LIMIT 1
                """,
                (tenant_id, username),
            )
            return cur.fetchone()


def list_policy_columns_for_table(tenant_id: int, table: str, kind: str) -> list[str]:
    pt = _policy_table(kind)
    with gateway_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"""
                SELECT column_name FROM `{pt}`
                WHERE tenant_id = %s AND table_name = %s
                ORDER BY column_name
                """,
                (tenant_id, table),
            )
            return [r["column_name"] for r in cur.fetchall()]


def replace_policy_columns_for_table(tenant_id: int, table: str, kind: str, columns: list[str]) -> None:
    pt = _policy_table(kind)
    with gateway_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                f"DELETE FROM `{pt}` WHERE tenant_id = %s AND table_name = %s",
                (tenant_id, table),
            )
            for c in columns:
                cur.execute(
                    f"""
                    INSERT INTO `{pt}` (tenant_id, table_name, column_name)
                    VALUES (%s, %s, %s)
                    """,
                    (tenant_id, table, c),
                )
        conn.commit()

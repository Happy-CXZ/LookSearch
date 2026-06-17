"""医院业务库 MySQL 访问：表/列元数据、分页查询。

展示名约定（与网关白名单区分）：
- 表/列中文名来自 information_schema 的 TABLE_COMMENT / COLUMN_COMMENT
- 查询、白名单、WHERE 条件一律使用英文字段名（COLUMN_NAME）
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from typing import Any, Generator

import pymysql

from .settings import batch_filter_column_name, hidden_column_set, settings

_IDENTIFIER = re.compile(r"^[A-Za-z0-9_]+$")


def assert_safe_identifier(name: str, kind: str) -> str:
    if not name or not _IDENTIFIER.match(name):
        raise ValueError(f"Invalid {kind}")
    return name


def validate_mysql_database_name(name: str) -> str:
    if not name or not str(name).strip():
        raise ValueError("empty database name")
    n = str(name).strip()
    if any(x in n for x in (";", "`", "'", '"', "\x00", "\r", "\n")):
        raise ValueError("invalid database name")
    return n


def quote_ident(name: str) -> str:
    if not name:
        raise ValueError("empty identifier")
    return "`" + str(name).replace("`", "``") + "`"


@contextmanager
def connection(
    host: str,
    port: int,
    user: str,
    password: str,
    database: str,
) -> Generator[pymysql.connections.Connection, None, None]:
    validate_mysql_database_name(database)
    conn = pymysql.connect(
        host=host,
        port=port,
        user=user,
        password=password,
        database=database,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        connect_timeout=settings.connect_timeout,
        read_timeout=60,
        write_timeout=60,
    )
    try:
        yield conn
    finally:
        conn.close()


def ping_session(payload: Any) -> None:
    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        conn.ping(reconnect=False)


def list_table_meta(payload: Any) -> list[dict[str, str]]:
    """返回表英文名与 TABLE_COMMENT（建表备注，常用于中文展示名）。"""
    sql = (
        "SELECT TABLE_NAME AS name, TABLE_COMMENT AS comment "
        "FROM information_schema.TABLES "
        "WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME"
    )
    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (payload.schema,))
            rows = cur.fetchall()
    out: list[dict[str, str]] = []
    for r in rows:
        name = str(r["name"])
        comment = str(r.get("comment") or "").strip()
        out.append({"name": name, "comment": comment})
    return out


def list_tables(payload: Any) -> list[str]:
    return [t["name"] for t in list_table_meta(payload)]


def list_columns(payload: Any, table: str) -> list[dict[str, Any]]:
    """返回列元数据，供客户端表头与列条件映射。

    每项字段：name（英文列名）、data_type、nullable、column_key、comment（COLUMN_COMMENT）。
    hidden_columns 中的系统字段不会返回。
    """
    _ = quote_ident(table)  # 校验表名，防 SQL 注入
    hidden = hidden_column_set()
    sql = (
        "SELECT COLUMN_NAME AS name, DATA_TYPE AS data_type, "
        "IS_NULLABLE AS nullable, COLUMN_KEY AS column_key, "
        "COLUMN_COMMENT AS comment "
        "FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION"
    )
    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (payload.schema, table))
            rows = list(cur.fetchall())
    for r in rows:
        # MySQL 无备注时 comment 可能为 NULL，统一成空字符串
        r["comment"] = str(r.get("comment") or "").strip()
    if hidden:
        rows = [r for r in rows if r["name"] not in hidden]
    return rows


def strip_hidden_fields(row: dict[str, Any]) -> dict[str, Any]:
    hidden = hidden_column_set()
    if not hidden:
        return row
    return {k: v for k, v in row.items() if k not in hidden}


ROW_KEY_FIELD = "__row_key__"


def _normalize_row_key_value(value: Any) -> str:
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return str(value.isoformat())
    return str(value).strip()


def build_row_key(row: dict[str, Any], pk_columns: list[str]) -> str:
    if not pk_columns:
        return ""
    parts = [_normalize_row_key_value(row.get(col)) for col in pk_columns]
    if any(not p for p in parts):
        return ""
    return "\x1f".join(parts)


def list_pk_columns(payload: Any, table: str) -> list[str]:
    """含隐藏列在内的主键字段名；无主键声明时回退到 id。"""
    _ = quote_ident(table)
    sql = (
        "SELECT COLUMN_NAME AS name FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s AND COLUMN_KEY = 'PRI' "
        "ORDER BY ORDINAL_POSITION"
    )
    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (payload.schema, table))
            pk = [str(r["name"]) for r in cur.fetchall() if str(r.get("name") or "").strip()]
    if pk:
        return pk
    all_cols = _list_all_column_names(payload, table)
    if "id" in all_cols:
        return ["id"]
    return []


def prepare_client_row(row: dict[str, Any], pk_columns: list[str]) -> dict[str, Any]:
    row_key = build_row_key(row, pk_columns)
    out = strip_hidden_fields(row)
    if row_key:
        out[ROW_KEY_FIELD] = row_key
    return out


def validate_row_keys(payload: Any, table: str, row_keys: list[str]) -> set[str]:
    """返回数据库中仍存在的行键集合。"""
    pk_cols = list_pk_columns(payload, table)
    if not pk_cols or not row_keys:
        return set()
    unique = list(dict.fromkeys(str(k) for k in row_keys if str(k).strip()))
    tq = quote_ident(table)
    existing: set[str] = set()

    if len(pk_cols) == 1:
        col = pk_cols[0]
        cq = quote_ident(col)
        for i in range(0, len(unique), 200):
            chunk = unique[i : i + 200]
            placeholders = ", ".join(["%s"] * len(chunk))
            sql = f"SELECT {cq} AS v FROM {tq} WHERE {cq} IN ({placeholders})"
            with connection(
                payload.mysql_host,
                payload.mysql_port,
                payload.db_user,
                payload.db_password,
                payload.schema,
            ) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql, chunk)
                    found = {_normalize_row_key_value(r.get("v")) for r in cur.fetchall()}
            existing.update(rk for rk in chunk if rk in found)
        return existing

    parsed: list[list[str]] = []
    for rk in unique:
        parts = rk.split("\x1f")
        if len(parts) == len(pk_cols):
            parsed.append(parts)
    if not parsed:
        return set()

    cols_sql = ", ".join(quote_ident(c) for c in pk_cols)
    for i in range(0, len(parsed), 100):
        chunk = parsed[i : i + 100]
        tuple_sql = ", ".join(["(" + ", ".join(["%s"] * len(pk_cols)) + ")"] * len(chunk))
        sql = f"SELECT {cols_sql} FROM {tq} WHERE ({cols_sql}) IN ({tuple_sql})"
        params = [p for row in chunk for p in row]
        with connection(
            payload.mysql_host,
            payload.mysql_port,
            payload.db_user,
            payload.db_password,
            payload.schema,
        ) as conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                for r in cur.fetchall():
                    existing.add(build_row_key(r, pk_cols))
    return existing


def _list_all_column_names(payload: Any, table: str) -> list[str]:
    """含 hidden 列在内的全部字段名（内部用）。"""
    _ = quote_ident(table)
    sql = (
        "SELECT COLUMN_NAME AS name FROM information_schema.COLUMNS "
        "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s ORDER BY ORDINAL_POSITION"
    )
    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (payload.schema, table))
            return [str(r["name"]) for r in cur.fetchall()]


def table_has_column(payload: Any, table: str, column: str) -> bool:
    return column in _list_all_column_names(payload, table)


def _column_value_search_where(column: str, q: str | None) -> tuple[str, list[Any]]:
    """非空列条件；q 为空格分隔多关键字时 OR 模糊匹配。"""
    cq = quote_ident(column)
    clause = f"{cq} IS NOT NULL AND TRIM({cq}) != ''"
    params: list[Any] = []
    if not q or not q.strip():
        return clause, params
    tokens = [t.strip() for t in q.strip().split() if t.strip()]
    if not tokens:
        return clause, params
    ors = [f"{cq} LIKE %s ESCAPE '\\\\'" for _ in tokens]
    params.extend(f"%{_escape_like(t)}%" for t in tokens)
    return clause + " AND (" + " OR ".join(ors) + ")", params


def list_column_filter_value_stats(
    payload: Any,
    table: str,
    column: str,
    *,
    q: str | None = None,
    limit: int = 300,
) -> dict[str, Any]:
    """表头筛选弹窗：去重值 + 计数 + 占非空行百分比。"""
    if not table_has_column(payload, table, column):
        return {"total": 0, "items": []}
    cq = quote_ident(column)
    tq = quote_ident(table)
    where_clause, params = _column_value_search_where(column, q)
    total_sql = (
        f"SELECT COUNT(*) AS c FROM {tq} "
        f"WHERE {cq} IS NOT NULL AND TRIM({cq}) != ''"
    )
    stats_sql = (
        f"SELECT {cq} AS v, COUNT(*) AS cnt FROM {tq} "
        f"WHERE {where_clause} GROUP BY {cq} ORDER BY {cq} ASC LIMIT %s"
    )
    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(total_sql)
            total = int(cur.fetchone()["c"])
            cur.execute(stats_sql, [*params, limit])
            items: list[dict[str, Any]] = []
            for r in cur.fetchall():
                v = r.get("v")
                if v is None:
                    continue
                s = str(v).strip()
                if not s:
                    continue
                cnt = int(r.get("cnt") or 0)
                pct = round(cnt * 100.0 / total, 1) if total > 0 else 0.0
                items.append({"value": s, "count": cnt, "percent": pct})
            return {"total": total, "items": items}


def list_column_filter_values(
    payload: Any,
    table: str,
    column: str,
    *,
    q: str | None = None,
    limit: int = 300,
) -> list[str]:
    stats = list_column_filter_value_stats(payload, table, column, q=q, limit=limit)
    return [str(i["value"]) for i in stats.get("items") or []]


def list_batch_options(payload: Any, table: str, *, limit: int = 500) -> list[str]:
    """运行批次下拉：取 batch_filter_column 的去重非空值，新批次在前。"""
    col = batch_filter_column_name()
    if not table_has_column(payload, table, col):
        return []
    cq = quote_ident(col)
    tq = quote_ident(table)
    sql = (
        f"SELECT DISTINCT {cq} AS v FROM {tq} "
        f"WHERE {cq} IS NOT NULL AND TRIM({cq}) != '' "
        f"ORDER BY {cq} DESC LIMIT %s"
    )
    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (limit,))
            out: list[str] = []
            for r in cur.fetchall():
                v = r.get("v")
                if v is None:
                    continue
                s = str(v).strip()
                if s:
                    out.append(s)
            return out


def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def query_table(
    payload: Any,
    table: str,
    *,
    page: int,
    page_size: int,
    global_q: str | None,
    column_q: dict[str, str] | None,
    searchable_columns: list[str],
    batch_filter: str | None = None,
    column_filters: list[dict[str, Any]] | None = None,
    sort_column: str | None = None,
    sort_direction: str | None = None,
) -> tuple[list[dict[str, Any]], int]:
    """分页查询；可检索白名单仅约束全局模糊；列模糊与表头筛选可用任意可见列。"""
    _ = quote_ident(table)
    column_q = column_q or {}
    column_filters = column_filters or []
    allowed_search = set(searchable_columns)

    cols = list_columns(payload, table)
    col_names = [c["name"] for c in cols]
    # column_q 的键必须是英文列名（客户端在提交前把中文备注映射为 name）
    for k in column_q:
        if k not in col_names:
            raise ValueError(f"Unknown column: {k}")

    where_parts: list[str] = []
    params: list[Any] = []

    if global_q and global_q.strip():
        term = f"%{_escape_like(global_q.strip())}%"
        search_cols = [n for n in col_names if n in allowed_search]
        if not search_cols:
            raise ValueError("未配置可检索列，无法使用全局模糊搜索")
        ors = [f"{quote_ident(n)} LIKE %s ESCAPE '\\\\'" for n in search_cols]
        where_parts.append("(" + " OR ".join(ors) + ")")
        params.extend([term] * len(search_cols))

    for col, val in column_q.items():
        if not val.strip():
            continue
        if col not in col_names:
            raise ValueError(f"Unknown column: {col}")
        term = f"%{_escape_like(val.strip())}%"
        where_parts.append(f"{quote_ident(col)} LIKE %s ESCAPE '\\\\'")
        params.append(term)

    for spec in column_filters:
        col = str(spec.get("column") or "").strip()
        if not col:
            continue
        if col not in col_names:
            raise ValueError(f"Unknown column: {col}")
        mode = str(spec.get("mode") or "in").strip().lower()
        if mode == "in":
            raw_vals = spec.get("values") or []
            vals = [str(v).strip() for v in raw_vals if str(v).strip()]
            if not vals:
                continue
            placeholders = ", ".join(["%s"] * len(vals))
            where_parts.append(f"{quote_ident(col)} IN ({placeholders})")
            params.extend(vals)
        elif mode == "contains":
            val = str(spec.get("value") or "").strip()
            if not val:
                continue
            term = f"%{_escape_like(val)}%"
            where_parts.append(f"{quote_ident(col)} LIKE %s ESCAPE '\\\\'")
            params.append(term)
        elif mode == "equals":
            val = str(spec.get("value") or "").strip()
            if not val:
                continue
            where_parts.append(f"{quote_ident(col)} = %s")
            params.append(val)
        else:
            raise ValueError(f"不支持的筛选模式: {mode}")

    batch_col = batch_filter_column_name()
    if batch_filter and batch_filter.strip():
        if not table_has_column(payload, table, batch_col):
            raise ValueError("该表不支持运行批次筛选")
        where_parts.append(f"{quote_ident(batch_col)} = %s")
        params.append(batch_filter.strip())

    where_sql = (" WHERE " + " AND ".join(where_parts)) if where_parts else ""

    order_sql = ""
    if sort_column and str(sort_column).strip() in col_names:
        direction = str(sort_direction or "asc").strip().lower()
        if direction not in ("asc", "desc"):
            raise ValueError("sort_direction 须为 asc 或 desc")
        order_sql = f" ORDER BY {quote_ident(sort_column)} {direction.upper()}"

    tq = quote_ident(table)
    count_sql = f"SELECT COUNT(*) AS c FROM {tq}{where_sql}"
    data_sql = f"SELECT * FROM {tq}{where_sql}{order_sql} LIMIT %s OFFSET %s"
    offset = (page - 1) * page_size

    pk_cols = list_pk_columns(payload, table)

    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(count_sql, params)
            total = int(cur.fetchone()["c"])
            cur.execute(data_sql, [*params, page_size, offset])
            rows = [prepare_client_row(r, pk_cols) for r in cur.fetchall()]
    return rows, total


def column_histogram(payload: Any, table: str, column: str, limit: int = 20) -> list[dict[str, Any]]:
    cq = quote_ident(column)
    tq = quote_ident(table)
    sql = (
        f"SELECT {cq} AS bucket, COUNT(*) AS cnt FROM {tq} "
        f"GROUP BY {cq} ORDER BY cnt DESC LIMIT %s"
    )
    with connection(
        payload.mysql_host,
        payload.mysql_port,
        payload.db_user,
        payload.db_password,
        payload.schema,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (limit,))
            return list(cur.fetchall())

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..audit_log import write_audit
from ..deps import get_session
from ..gateway_db import list_policy_columns_for_table
from ..mysql_util import (
    column_histogram,
    list_batch_options,
    list_column_filter_value_stats,
    list_columns,
    list_tables,
    query_table,
    table_has_column,
    validate_row_keys,
)
from ..settings import batch_filter_column_name
from ..settings import settings
from ..token_store import SessionPayload

router = APIRouter(prefix="/data", tags=["data"])


def _json_safe(v: Any) -> Any:
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, datetime):
        return v.isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, bytes):
        return v.decode("utf-8", errors="replace")
    return v


def _json_safe_row(row: dict[str, Any]) -> dict[str, Any]:
    return {k: _json_safe(v) for k, v in row.items()}


class ColumnFilterSpec(BaseModel):
    column: str
    mode: str = "in"
    values: list[str] | None = None
    value: str | None = None


class MarkKeysValidateBody(BaseModel):
    row_keys: list[str] = Field(default_factory=list)


class TableQueryBody(BaseModel):
    page: int = Field(1, ge=1)
    page_size: int = Field(settings.default_page_size, ge=1, le=settings.max_page_size)
    global_search: str | None = None
    column_search: dict[str, str] | None = None
    column_filters: list[ColumnFilterSpec] | None = None
    batch_filter: str | None = None
    sort_column: str | None = None
    sort_direction: str | None = None


def _ensure_table_allowed(session: SessionPayload, table: str) -> None:
    try:
        allowed = set(list_tables(session))
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    if table not in allowed:
        raise HTTPException(status_code=404, detail="表不存在或无权访问")


@router.post("/tables/{table}/query")
def query(
    table: str,
    body: TableQueryBody,
    session: SessionPayload = Depends(get_session),
) -> dict[str, Any]:
    _ensure_table_allowed(session, table)
    searchable = list_policy_columns_for_table(session.tenant_id, table, "search")
    try:
        rows, total = query_table(
            session,
            table,
            page=body.page,
            page_size=body.page_size,
            global_q=body.global_search,
            column_q=body.column_search,
            searchable_columns=searchable,
            batch_filter=body.batch_filter,
            column_filters=[f.model_dump() for f in (body.column_filters or [])],
            sort_column=body.sort_column,
            sort_direction=body.sort_direction,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    write_audit(
        tenant_id=session.tenant_id,
        user_id=session.user_id,
        username=session.username,
        action="data_query",
        resource=table,
        detail={
            "page": body.page,
            "page_size": body.page_size,
            "has_global": bool(body.global_search),
            "column_keys": list((body.column_search or {}).keys()),
            "column_filters": [f.column for f in (body.column_filters or [])],
            "batch_filter": body.batch_filter or None,
        },
    )
    return {
        "rows": [_json_safe_row(r) for r in rows],
        "total": total,
        "page": body.page,
        "page_size": body.page_size,
    }


@router.post("/tables/{table}/mark_keys/validate")
def validate_mark_keys(
    table: str,
    body: MarkKeysValidateBody,
    session: SessionPayload = Depends(get_session),
) -> dict[str, Any]:
    """校验颜色标记行键是否仍存在于业务库（用于清理已删行）。"""
    _ensure_table_allowed(session, table)
    keys = [str(k).strip() for k in (body.row_keys or []) if str(k).strip()]
    if not keys:
        return {"existing": []}
    if len(keys) > 2000:
        raise HTTPException(status_code=400, detail="单次最多校验 2000 个行键")
    try:
        existing = validate_row_keys(session, table, keys)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"existing": sorted(existing)}


@router.get("/tables/{table}/column_values")
def column_values(
    table: str,
    column: str,
    q: str | None = None,
    limit: int = 300,
    session: SessionPayload = Depends(get_session),
) -> dict[str, Any]:
    _ensure_table_allowed(session, table)
    cols = [c["name"] for c in list_columns(session, table)]
    if column not in cols:
        raise HTTPException(status_code=400, detail="列不存在")
    if limit < 1 or limit > 500:
        raise HTTPException(status_code=400, detail="limit 应在 1-500")
    try:
        stats = list_column_filter_value_stats(session, table, column, q=q, limit=limit)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    items = list(stats.get("items") or [])
    return {
        "column": column,
        "total": int(stats.get("total") or 0),
        "items": items,
        "values": [str(i.get("value", "")) for i in items],
    }


@router.get("/tables/{table}/batch_options")
def batch_options(
    table: str,
    session: SessionPayload = Depends(get_session),
) -> dict[str, Any]:
    """运行批次下拉：表含 title（或 batch_filter_column）时 enabled=true。"""
    _ensure_table_allowed(session, table)
    col = batch_filter_column_name()
    try:
        enabled = table_has_column(session, table, col)
        values = list_batch_options(session, table) if enabled else []
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"enabled": enabled, "column": col, "values": values}


@router.get("/tables/{table}/chart/top_values")
def chart_top_values(
    table: str,
    column: str,
    limit: int = 20,
    session: SessionPayload = Depends(get_session),
) -> dict[str, Any]:
    _ensure_table_allowed(session, table)
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=400, detail="limit 应在 1-100")
    cols = [c["name"] for c in list_columns(session, table)]
    if column not in cols:
        raise HTTPException(status_code=400, detail="列不存在")
    try:
        items = column_histogram(session, table, column, limit=limit)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    safe_items = [{"bucket": _json_safe(it.get("bucket")), "cnt": int(it.get("cnt", 0))} for it in items]
    return {"column": column, "items": safe_items}

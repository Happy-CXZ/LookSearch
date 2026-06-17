from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from ..deps import get_session
from ..gateway_db import list_policy_columns_for_table
from ..mysql_util import list_columns, list_pk_columns, list_table_meta
from ..token_store import SessionPayload

router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/tables")
def tables(session: SessionPayload = Depends(get_session)) -> dict[str, Any]:
    """tables[]: { name: 英文表名, comment: TABLE_COMMENT }"""
    try:
        items = list_table_meta(session)
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"tables": items}


@router.get("/tables/{table}/columns")
def columns(table: str, session: SessionPayload = Depends(get_session)) -> dict[str, Any]:
    """columns[]: { name, data_type, nullable, column_key, comment }；comment 即 COLUMN_COMMENT"""
    try:
        cols = list_columns(session, table)
        pk_cols = list_pk_columns(session, table)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    return {"columns": cols, "pk_columns": pk_cols}


@router.get("/tables/{table}/policies")
def table_policies(table: str, session: SessionPayload = Depends(get_session)) -> dict[str, Any]:
    search = list_policy_columns_for_table(session.tenant_id, table, "search")
    copy = list_policy_columns_for_table(session.tenant_id, table, "copy")
    return {
        "searchable_columns": search,
        "copyable_columns": copy,
        "is_admin": session.role == "admin",
    }

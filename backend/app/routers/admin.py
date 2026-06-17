from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from ..audit_log import write_audit
from ..deps import get_session, require_admin
from ..gateway_db import replace_policy_columns_for_table
from ..mysql_util import list_columns
from ..settings import hidden_column_set
from ..token_store import SessionPayload

router = APIRouter(prefix="/admin", tags=["admin"])


class ColumnsBody(BaseModel):
    columns: list[str] = Field(default_factory=list)


def _validate_columns_exist(session: SessionPayload, table: str, names: list[str]) -> None:
    hidden = hidden_column_set()
    for n in names:
        if n in hidden:
            raise HTTPException(status_code=400, detail=f"列「{n}」为系统字段，不可加入白名单")
    try:
        have = {c["name"] for c in list_columns(session, table)}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    for n in names:
        if n not in have:
            raise HTTPException(status_code=400, detail=f"列不存在: {n}")


@router.put("/tables/{table}/policies/searchable")
def put_searchable(
    table: str,
    body: ColumnsBody,
    session: SessionPayload = Depends(require_admin),
) -> dict[str, list[str]]:
    _validate_columns_exist(session, table, body.columns)
    replace_policy_columns_for_table(session.tenant_id, table, "search", body.columns)
    write_audit(
        tenant_id=session.tenant_id,
        user_id=session.user_id,
        username=session.username,
        action="admin_set_searchable",
        resource=table,
        detail={"columns": body.columns},
    )
    return {"searchable_columns": body.columns}


@router.put("/tables/{table}/policies/copyable")
def put_copyable(
    table: str,
    body: ColumnsBody,
    session: SessionPayload = Depends(require_admin),
) -> dict[str, list[str]]:
    _validate_columns_exist(session, table, body.columns)
    replace_policy_columns_for_table(session.tenant_id, table, "copy", body.columns)
    write_audit(
        tenant_id=session.tenant_id,
        user_id=session.user_id,
        username=session.username,
        action="admin_set_copyable",
        resource=table,
        detail={"columns": body.columns},
    )
    return {"copyable_columns": body.columns}

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from pydantic import BaseModel, Field
from pymysql.err import OperationalError

from ..audit_log import write_audit
from ..constants import BUREAU_ROLE, BUREAU_TENANT_ID
from ..deps import get_session
from ..gateway_db import (
    fetch_app_user,
    fetch_tenant_row,
    is_bureau_bind,
    list_tenant_rows,
)
from ..passwords import verify_password
from ..request_util import get_client_ip
from ..security import create_access_token, decode_token, get_jti_from_payload
from ..session_build import connect_session, session_from_tenant_user
from ..settings import settings
from ..tenant_resolve import resolve_tenant_id_for_client
from ..token_store import SessionPayload, get_store

router = APIRouter(prefix="/auth", tags=["auth"])
_bearer = HTTPBearer()

BUREAU_BIND_LABEL = "东阳市卫生健康局 · 公卫科"


class BootstrapTenant(BaseModel):
    tenant_id: int
    tenant_code: str
    hospital_name: str
    hospital_short_name: str
    schema_name: str


class BootstrapResponse(BaseModel):
    ok: bool
    client_ip: str
    bind_type: Literal["hospital", "bureau"] = "hospital"
    bind_label: str | None = None
    tenant: BootstrapTenant | None = None
    tenants: list[BootstrapTenant] | None = None
    message: str | None = None


class LoginRequest(BaseModel):
    username: str = Field(..., examples=["zhangsan"])
    password: str = Field(..., examples=["***"])


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    tenant_id: int
    schema_name: str
    hospital_name: str
    hospital_short_name: str
    username: str
    role: str
    is_bureau: bool = False


class MeResponse(BaseModel):
    tenant_id: int
    schema_name: str
    hospital_name: str
    hospital_short_name: str
    username: str
    role: str
    is_bureau: bool = False


class SwitchTenantRequest(BaseModel):
    tenant_id: int = Field(..., ge=1, description="要切换到的院区 tenant_id")


class SwitchTenantResponse(BaseModel):
    ok: bool = True
    tenant_id: int
    schema_name: str
    hospital_name: str
    hospital_short_name: str


def _tenant_bootstrap_model(row: dict[str, Any]) -> BootstrapTenant:
    return BootstrapTenant(
        tenant_id=int(row["tenant_id"]),
        tenant_code=str(row["tenant_code"]),
        hospital_name=str(row["hospital_name"]),
        hospital_short_name=str(row["hospital_short_name"]),
        schema_name=str(row["schema_name"]),
    )


def _login_response(
    token: str,
    payload: SessionPayload,
    trow: dict[str, Any],
) -> LoginResponse:
    return LoginResponse(
        access_token=token,
        expires_in_minutes=settings.jwt_expire_minutes,
        tenant_id=payload.tenant_id,
        schema_name=payload.schema,
        hospital_name=str(trow["hospital_name"]),
        hospital_short_name=payload.hospital_short_name,
        username=payload.username,
        role=payload.role,
        is_bureau=payload.can_switch_tenant,
    )


@router.get("/bootstrap", response_model=BootstrapResponse)
def bootstrap(request: Request) -> BootstrapResponse:
    ip = get_client_ip(request)
    tid = resolve_tenant_id_for_client(ip)
    if tid is None:
        return BootstrapResponse(
            ok=False,
            client_ip=ip,
            message="未找到与本机 IP 绑定的单位，请联系管理员在 tenant_client_bind 中配置。",
        )

    if is_bureau_bind(tid):
        try:
            rows = list_tenant_rows()
        except OperationalError as e:
            return BootstrapResponse(
                ok=False,
                client_ip=ip,
                bind_type="bureau",
                message=f"无法读取医院列表: {e.args[0] if e.args else e}",
            )
        if not rows:
            return BootstrapResponse(
                ok=False,
                client_ip=ip,
                bind_type="bureau",
                message="未配置在运医院（schema_link 为空）。",
            )
        tenants = [_tenant_bootstrap_model(r) for r in rows]
        return BootstrapResponse(
            ok=True,
            client_ip=ip,
            bind_type="bureau",
            bind_label=BUREAU_BIND_LABEL,
            tenant=None,
            tenants=tenants,
        )

    try:
        row = fetch_tenant_row(tid)
    except OperationalError as e:
        return BootstrapResponse(
            ok=False,
            client_ip=ip,
            message=(
                "无法读取 schema_link（可能缺少 db_user/db_password 字段）。"
                "请在 db_gateway 执行 deploy/sql/dongyang_gateway_init.sql。"
                f" 详情: {e.args[0] if e.args else e}"
            ),
        )
    if not row:
        return BootstrapResponse(
            ok=False,
            client_ip=ip,
            message=f"tenant_id={tid} 在 {settings.schema_link_table} 中不存在。",
        )
    t = _tenant_bootstrap_model(row)
    label = f'{t.hospital_short_name} — {t.hospital_name}'
    return BootstrapResponse(
        ok=True,
        client_ip=ip,
        bind_type="hospital",
        bind_label=label,
        tenant=t,
    )


def _authenticate_user(tid: int, username: str, password: str) -> dict[str, Any]:
    urow = fetch_app_user(tid, username.strip())
    if not urow or int(urow.get("is_active", 0)) != 1:
        write_audit(
            tenant_id=tid,
            user_id=0,
            username=username.strip(),
            action="login_failed",
            resource="auth",
            detail={"reason": "用户不存在或已禁用"},
        )
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    if not verify_password(password, str(urow["password_hash"])):
        write_audit(
            tenant_id=tid,
            user_id=int(urow["id"]),
            username=str(urow["username"]),
            action="login_failed",
            resource="auth",
            detail={"reason": "密码错误"},
        )
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    return urow


@router.post("/login", response_model=LoginResponse)
def login(request: Request, body: LoginRequest) -> LoginResponse:
    ip = get_client_ip(request)
    bind_tid = resolve_tenant_id_for_client(ip)
    if bind_tid is None:
        raise HTTPException(status_code=403, detail="客户端 IP 未绑定单位，无法登录")

    if is_bureau_bind(bind_tid):
        urow = _authenticate_user(BUREAU_TENANT_ID, body.username, body.password)
        role = str(urow.get("role"))
        if role not in (BUREAU_ROLE, "admin"):
            raise HTTPException(status_code=403, detail="该 IP 仅允许公卫局查看或局级测试管理员账号")
        try:
            hospitals = list_tenant_rows()
        except OperationalError as e:
            raise HTTPException(status_code=500, detail=f"无法读取医院列表: {e}") from e
        if not hospitals:
            raise HTTPException(status_code=500, detail="未配置在运医院")
        trow = hospitals[0]
        payload = session_from_tenant_user(trow, urow)
        payload.can_switch_tenant = True
        connect_session(payload)
        jti = get_store().issue(payload)
        token = create_access_token(
            jti=jti,
            subject=payload.username,
            schema=payload.schema,
            tenant_id=payload.tenant_id,
            user_id=payload.user_id,
            role=payload.role,
        )
        write_audit(
            tenant_id=payload.tenant_id,
            user_id=payload.user_id,
            username=payload.username,
            action="login",
            resource="auth",
            detail={"schema": payload.schema, "bind": "bureau"},
        )
        return _login_response(token, payload, trow)

    try:
        trow = fetch_tenant_row(bind_tid)
    except OperationalError as e:
        raise HTTPException(
            status_code=500,
            detail=(
                "无法读取 schema_link（可能缺少 db_user/db_password）。"
                "请执行 deploy/sql/dongyang_gateway_init.sql。"
                f" {e.args[0] if e.args else e}"
            ),
        ) from e
    if not trow:
        raise HTTPException(status_code=500, detail="院区数据库配置缺失")

    urow = _authenticate_user(bind_tid, body.username, body.password)
    payload = session_from_tenant_user(trow, urow)
    connect_session(payload)
    jti = get_store().issue(payload)
    token = create_access_token(
        jti=jti,
        subject=payload.username,
        schema=payload.schema,
        tenant_id=payload.tenant_id,
        user_id=payload.user_id,
        role=payload.role,
    )
    write_audit(
        tenant_id=bind_tid,
        user_id=payload.user_id,
        username=payload.username,
        action="login",
        resource="auth",
        detail={"schema": payload.schema},
    )
    return _login_response(token, payload, trow)


@router.post("/switch-tenant", response_model=SwitchTenantResponse)
def switch_tenant(
    body: SwitchTenantRequest,
    creds: HTTPAuthorizationCredentials = Depends(_bearer),
) -> SwitchTenantResponse:
    if creds is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        data = decode_token(creds.credentials)
        jti = get_jti_from_payload(data)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token") from None

    store = get_store()
    sess = store.get(jti)
    if sess is None:
        raise HTTPException(status_code=401, detail="Session expired or logged out")
    if not sess.can_switch_tenant:
        raise HTTPException(status_code=403, detail="当前账号不可切换医院")

    if body.tenant_id == sess.tenant_id:
        row = fetch_tenant_row(body.tenant_id)
        if not row:
            raise HTTPException(status_code=500, detail="院区配置缺失")
        return SwitchTenantResponse(
            tenant_id=body.tenant_id,
            schema_name=str(row["schema_name"]),
            hospital_name=str(row["hospital_name"]),
            hospital_short_name=str(row["hospital_short_name"]),
        )

    trow = fetch_tenant_row(body.tenant_id)
    if not trow:
        raise HTTPException(status_code=404, detail="院区不存在")

    urow = {
        "id": sess.user_id,
        "username": sess.username,
        "role": sess.role,
    }
    new_payload = session_from_tenant_user(trow, urow)
    new_payload.created_at = sess.created_at
    new_payload.can_switch_tenant = sess.can_switch_tenant
    connect_session(new_payload)
    if not store.update(jti, new_payload):
        raise HTTPException(status_code=401, detail="Session expired")

    write_audit(
        tenant_id=body.tenant_id,
        user_id=sess.user_id,
        username=sess.username,
        action="switch_tenant",
        resource="auth",
        detail={"from_tenant_id": sess.tenant_id, "to_tenant_id": body.tenant_id},
    )
    return SwitchTenantResponse(
        tenant_id=body.tenant_id,
        schema_name=new_payload.schema,
        hospital_name=str(trow["hospital_name"]),
        hospital_short_name=new_payload.hospital_short_name,
    )


@router.post("/logout")
def logout(creds: HTTPAuthorizationCredentials = Depends(_bearer)) -> dict[str, bool]:
    try:
        data = decode_token(creds.credentials)
        jti = get_jti_from_payload(data)
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token") from None
    store = get_store()
    sess = store.get(jti)
    if sess:
        write_audit(
            tenant_id=sess.tenant_id,
            user_id=sess.user_id,
            username=sess.username,
            action="logout",
            resource="auth",
            detail=None,
        )
    store.revoke(jti)
    return {"ok": True}


@router.get("/me", response_model=MeResponse)
def me(session: SessionPayload = Depends(get_session)) -> MeResponse:
    row = fetch_tenant_row(session.tenant_id)
    if not row:
        raise HTTPException(status_code=500, detail="院区配置缺失")
    return MeResponse(
        tenant_id=session.tenant_id,
        schema_name=session.schema,
        hospital_name=str(row["hospital_name"]),
        hospital_short_name=str(row["hospital_short_name"]),
        username=session.username,
        role=session.role,
        is_bureau=session.can_switch_tenant,
    )

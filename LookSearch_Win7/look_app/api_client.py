from __future__ import annotations

from typing import Any

import requests

from .paths import resolve_api_base

DEFAULT_BASE = resolve_api_base()


class ApiError(Exception):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class ApiClient:
    is_demo_mode: bool = False

    def __init__(self, base_url: str = DEFAULT_BASE) -> None:
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None
        self._s = requests.Session()
        self._s.headers.update({"Accept": "application/json"})
        self.last_hospital_short: str = ""
        self.last_hospital_name: str = ""
        self.last_username: str = ""
        self.last_role: str = ""
        self.last_schema_name: str = ""
        self.is_bureau: bool = False
        self.bind_type: str = "hospital"
        self.bind_label: str = ""
        self.tenants: list[dict[str, Any]] = []
        self.active_tenant_id: int = 0
        self._switching_tenant: bool = False

    def _url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {}
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def _req(self, method: str, path: str, **kw: Any) -> Any:
        try:
            r = self._s.request(method, self._url(path), headers=self._headers(), timeout=60, **kw)
        except requests.exceptions.ConnectionError as e:
            raise ApiError(
                f"连不上 API 服务（当前地址: {self.base_url}）。"
                "请确认 221 上 API 已启动、网络可达；"
                "通过 client_launcher.bat 设置 LOOK_API_BASE，"
                "或在 LookSearch 同级目录创建 api_base.txt（一行 API 地址，如 http://192.168.100.221:8000）。"
                f" 原始错误: {e}"
            ) from e
        except requests.exceptions.Timeout as e:
            raise ApiError(f"请求超时: {e}") from e
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail", r.text)
            except Exception:
                detail = r.text
            raise ApiError(str(detail), status=r.status_code)
        if r.status_code == 204 or not r.content:
            return None
        return r.json()

    def bootstrap(self) -> dict[str, Any]:
        data = self._req("GET", "/api/v1/auth/bootstrap")
        self.bind_type = str(data.get("bind_type") or "hospital")
        self.bind_label = str(data.get("bind_label") or "")
        raw = data.get("tenants")
        self.tenants = list(raw) if isinstance(raw, list) else []
        if self.bind_type != "bureau":
            t = data.get("tenant")
            if isinstance(t, dict):
                self.tenants = [t]
        return data

    def login(self, username: str, password: str) -> dict[str, Any]:
        body = {"username": username.strip(), "password": password}
        data = self._req("POST", "/api/v1/auth/login", json=body)
        self._apply_login_data(data)
        return data

    def _apply_login_data(self, data: dict[str, Any]) -> None:
        self.token = data["access_token"]
        self.last_hospital_short = str(data.get("hospital_short_name", ""))
        self.last_hospital_name = str(data.get("hospital_name", ""))
        self.last_username = str(data.get("username", ""))
        self.last_role = str(data.get("role", ""))
        self.last_schema_name = str(data.get("schema_name", ""))
        self.is_bureau = bool(data.get("is_bureau")) or self.last_role == "bureau"
        self.active_tenant_id = int(data.get("tenant_id", 0))

    def switch_tenant(self, tenant_id: int) -> dict[str, Any]:
        if not self.is_bureau:
            raise ApiError("当前账号不能切换医院")
        self._switching_tenant = True
        try:
            data = self._req(
                "POST",
                "/api/v1/auth/switch-tenant",
                json={"tenant_id": int(tenant_id)},
            )
            self.last_hospital_short = str(data.get("hospital_short_name", ""))
            self.last_hospital_name = str(data.get("hospital_name", ""))
            self.last_schema_name = str(data.get("schema_name", ""))
            self.active_tenant_id = int(data.get("tenant_id", 0))
            return data
        finally:
            self._switching_tenant = False

    def logout(self) -> None:
        if self.token:
            try:
                self._req("POST", "/api/v1/auth/logout")
            except ApiError:
                pass
        self.token = None

    def me(self) -> dict[str, Any]:
        return self._req("GET", "/api/v1/auth/me")

    def tables(self) -> list[dict[str, Any]]:
        """每项: name=英文表名, comment=MySQL TABLE_COMMENT（中文备注，可为空）。"""
        return self._req("GET", "/api/v1/meta/tables")["tables"]

    def columns(self, table: str) -> list[dict[str, Any]]:
        """每项: name=英文字段名, comment=MySQL COLUMN_COMMENT（表头/列搜索别名用）。"""
        return self._req("GET", f"/api/v1/meta/tables/{table}/columns")["columns"]

    def table_pk_columns(self, table: str) -> list[str]:
        data = self._req("GET", f"/api/v1/meta/tables/{table}/columns")
        pk = data.get("pk_columns") or []
        return [str(x) for x in pk if str(x).strip()]

    def validate_mark_keys(self, table: str, row_keys: list[str]) -> list[str]:
        body = {"row_keys": list(row_keys)}
        data = self._req("POST", f"/api/v1/data/tables/{table}/mark_keys/validate", json=body)
        existing = data.get("existing") or []
        return [str(x) for x in existing]

    def table_policies(self, table: str) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/meta/tables/{table}/policies")

    def batch_options(self, table: str) -> dict[str, Any]:
        return self._req("GET", f"/api/v1/data/tables/{table}/batch_options")

    def column_values(
        self,
        table: str,
        column: str,
        *,
        q: str | None = None,
        limit: int = 300,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"column": column, "limit": limit}
        if q:
            params["q"] = q
        data = self._req("GET", f"/api/v1/data/tables/{table}/column_values", params=params)
        return dict(data) if isinstance(data, dict) else {"items": [], "total": 0, "values": []}

    def query(
        self,
        table: str,
        *,
        page: int,
        page_size: int,
        global_search: str | None = None,
        column_search: dict[str, str] | None = None,
        column_filters: list[dict[str, Any]] | None = None,
        batch_filter: str | None = None,
        sort_column: str | None = None,
        sort_direction: str | None = None,
    ) -> dict[str, Any]:
        # column_search 的键须为英文字段名（MainController 已做中文备注映射）
        body: dict[str, Any] = {
            "page": page,
            "page_size": page_size,
            "global_search": global_search or None,
            "column_search": column_search,
            "column_filters": column_filters or None,
            "batch_filter": batch_filter or None,
            "sort_column": sort_column or None,
            "sort_direction": sort_direction or None,
        }
        return self._req("POST", f"/api/v1/data/tables/{table}/query", json=body)

    def admin_set_searchable(self, table: str, columns: list[str]) -> dict[str, Any]:
        return self._req(
            "PUT",
            f"/api/v1/admin/tables/{table}/policies/searchable",
            json={"columns": columns},
        )

    def admin_set_copyable(self, table: str, columns: list[str]) -> dict[str, Any]:
        return self._req(
            "PUT",
            f"/api/v1/admin/tables/{table}/policies/copyable",
            json={"columns": columns},
        )

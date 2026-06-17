"""
离线演示用 API 替身：与 ApiClient 方法签名一致，无网络、无数据库。
"""
from __future__ import annotations

from typing import Any

from .api_client import ApiError
from .demo_fixtures import (
    demo_admin_set_copyable,
    demo_column_values,
    demo_admin_set_searchable,
    demo_batch_options,
    demo_columns,
    demo_policies,
    demo_query,
    demo_table_names,
)


class DemoApiClient:
    """静态演示客户端，不连接后端。"""

    is_demo_mode: bool = True
    base_url: str = "demo://local"
    token: str | None = None
    last_hospital_short: str = ""
    last_hospital_name: str = ""
    last_username: str = ""
    last_role: str = ""
    last_schema_name: str = ""

    def bootstrap(self) -> dict[str, Any]:
        return {
            "ok": True,
            "client_ip": "127.0.0.1（演示）",
            "tenant": {
                "tenant_id": 0,
                "tenant_code": "DEMO",
                "hospital_name": "演示卫生院（静态数据）",
                "hospital_short_name": "演示",
                "schema_name": "demo_schema",
            },
            "message": None,
        }

    def login(self, username: str, password: str) -> dict[str, Any]:
        if not username.strip() or not password:
            raise ApiError("演示模式：请输入任意非空用户名和密码。")
        self.token = "demo-token"
        self.last_hospital_short = "演示"
        self.last_hospital_name = "演示卫生院（静态数据）"
        self.last_username = username.strip()
        self.last_role = "admin"
        self.last_schema_name = "demo_schema"
        return {
            "access_token": self.token,
            "token_type": "bearer",
            "expires_in_minutes": 9999,
            "tenant_id": 0,
            "schema_name": "demo_schema",
            "hospital_name": self.last_hospital_name,
            "hospital_short_name": self.last_hospital_short,
            "username": self.last_username,
            "role": self.last_role,
        }

    def logout(self) -> None:
        self.token = None

    def me(self) -> dict[str, Any]:
        if not self.token:
            raise ApiError("未登录")
        return {
            "tenant_id": 0,
            "schema_name": "demo_schema",
            "hospital_name": self.last_hospital_name,
            "hospital_short_name": self.last_hospital_short,
            "username": self.last_username,
            "role": self.last_role,
        }

    def tables(self) -> list[dict[str, Any]]:
        if not self.token:
            raise ApiError("未登录")
        from .demo_fixtures import demo_table_meta

        return demo_table_meta()

    def columns(self, table: str) -> list[dict[str, Any]]:
        if not self.token:
            raise ApiError("未登录")
        try:
            return demo_columns(table)
        except KeyError as e:
            raise ApiError(str(e)) from e

    def table_pk_columns(self, table: str) -> list[str]:
        if not self.token:
            raise ApiError("未登录")
        try:
            from .demo_fixtures import demo_pk_columns

            return demo_pk_columns(table)
        except KeyError as e:
            raise ApiError(str(e)) from e

    def validate_mark_keys(self, table: str, row_keys: list[str]) -> list[str]:
        if not self.token:
            raise ApiError("未登录")
        try:
            from .demo_fixtures import demo_validate_mark_keys

            return demo_validate_mark_keys(table, row_keys)
        except KeyError as e:
            raise ApiError(str(e)) from e

    def table_policies(self, table: str) -> dict[str, Any]:
        if not self.token:
            raise ApiError("未登录")
        try:
            return demo_policies(table)
        except KeyError as e:
            raise ApiError(str(e)) from e

    def batch_options(self, table: str) -> dict[str, Any]:
        if not self.token:
            raise ApiError("未登录")
        try:
            return demo_batch_options(table)
        except KeyError as e:
            raise ApiError(str(e)) from e

    def column_values(
        self,
        table: str,
        column: str,
        *,
        q: str | None = None,
        limit: int = 300,
    ) -> dict[str, Any]:
        if not self.token:
            raise ApiError("未登录")
        try:
            return demo_column_values(table, column, q=q, limit=limit)
        except KeyError as e:
            raise ApiError(str(e)) from e
        except ValueError as e:
            raise ApiError(str(e)) from e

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
        if not self.token:
            raise ApiError("未登录")
        try:
            return demo_query(
                table,
                page=page,
                page_size=page_size,
                global_search=global_search,
                column_search=column_search,
                column_filters=column_filters,
                batch_filter=batch_filter,
                sort_column=sort_column,
                sort_direction=sort_direction,
            )
        except ValueError as e:
            raise ApiError(str(e)) from e
        except KeyError as e:
            raise ApiError(str(e)) from e

    def admin_set_searchable(self, table: str, columns: list[str]) -> dict[str, Any]:
        if not self.token:
            raise ApiError("未登录")
        try:
            return demo_admin_set_searchable(table, columns)
        except KeyError as e:
            raise ApiError(f"表不存在: {e}") from e
        except ValueError as e:
            raise ApiError(str(e)) from e

    def admin_set_copyable(self, table: str, columns: list[str]) -> dict[str, Any]:
        if not self.token:
            raise ApiError("未登录")
        try:
            return demo_admin_set_copyable(table, columns)
        except KeyError as e:
            raise ApiError(f"表不存在: {e}") from e
        except ValueError as e:
            raise ApiError(str(e)) from e

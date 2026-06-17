from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    api_title: str = "医智互通数据 API"
    jwt_secret: str = "change-me-in-production-use-long-random"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    connect_timeout: int = 10
    max_page_size: int = 1000
    default_page_size: int = 100

    gateway_host: str = "127.0.0.1"
    gateway_port: int = 3306
    gateway_user: str = "root"
    gateway_password: str = ""
    gateway_database: str = "db_gateway"
    schema_link_table: str = "schema_link"
    tenant_bind_table: str = "tenant_client_bind"
    policy_search_table: str = "table_searchable_columns"
    policy_copy_table: str = "table_copy_whitelist"

    # 所有表统一不在前端展示、不可配白名单（英文列名，逗号分隔）
    hidden_columns: str = "id,operator_name,operate_time,title"
    # 运行批次筛选字段（存在该列的表显示下拉框，精确匹配；默认 title）
    batch_filter_column: str = "title"

    dev_default_tenant_id: int = 0
    client_ip_tenant_map_json: str = ""

    # 生产：仅 tenant_client_bind 中的 IP 可访问 API（/health 可单独放行）
    api_ip_whitelist_enabled: bool = False
    allow_localhost_api: bool = True
    allow_health_without_allowlist: bool = True
    disable_openapi_docs: bool = False


settings = Settings()


def hidden_column_set() -> frozenset[str]:
    raw = settings.hidden_columns.strip()
    if not raw:
        return frozenset()
    return frozenset(c.strip() for c in raw.split(",") if c.strip())


def batch_filter_column_name() -> str:
    return (settings.batch_filter_column or "title").strip() or "title"

"""
静态演示用假数据（不落库、不请求网络）。
表头使用中文列名，与真实库「字段名即 JSON 键」的约定一致（见 README）。
"""
from __future__ import annotations

from typing import Any

_SCHEMA: dict[str, dict[str, Any]] = {}


def _init_schema() -> None:
    global _SCHEMA
    if _SCHEMA:
        return

    tables: dict[str, dict[str, Any]] = {}

    rows_patient: list[dict[str, Any]] = []
    for i in range(1, 263):
        rows_patient.append(
            {
                "编号": i,
                "姓名": f"演示患者{i:03d}",
                "身份证": f"3307241990{i % 900 + 100:03d}{i % 10000:04d}",
                "电话": f"138{i % 100000000:08d}",
                "性别": "男" if i % 2 else "女",
                "年龄": 20 + (i % 60),
                "地址": f"演示街道{i % 50}号",
                "备注": "演示环境数据，非真实",
            }
        )
    tables["demo_患者信息"] = {
        "columns_meta": [
            {"name": "编号", "data_type": "bigint", "nullable": "NO", "column_key": "PRI"},
            {"name": "姓名", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "身份证", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "电话", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "性别", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "年龄", "data_type": "int", "nullable": "YES", "column_key": ""},
            {"name": "地址", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "备注", "data_type": "varchar", "nullable": "YES", "column_key": ""},
        ],
        "searchable": ["姓名", "身份证", "电话", "地址"],
        "copyable": ["姓名", "电话", "年龄"],
        "rows": rows_patient,
    }

    rows_visit: list[dict[str, Any]] = []
    for i in range(1, 188):
        rows_visit.append(
            {
                "就诊号": i,
                "患者编号": 1 + (i % 80),
                "科室": ["内科", "外科", "儿科", "全科"][i % 4],
                "就诊日期": f"2025-{((i % 12) + 1):02d}-{(i % 28) + 1:02d}",
                "主诉": f"演示主诉症状{i % 20}",
                "医师": f"演示医生{chr(65 + (i % 10))}",
            }
        )
    tables["demo_就诊记录"] = {
        "columns_meta": [
            {"name": "就诊号", "data_type": "bigint", "nullable": "NO", "column_key": "PRI"},
            {"name": "患者编号", "data_type": "bigint", "nullable": "NO", "column_key": ""},
            {"name": "科室", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "就诊日期", "data_type": "date", "nullable": "YES", "column_key": ""},
            {"name": "主诉", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "医师", "data_type": "varchar", "nullable": "YES", "column_key": ""},
        ],
        "searchable": ["科室", "主诉", "医师", "就诊日期"],
        "copyable": ["科室", "就诊日期", "医师"],
        "rows": rows_visit,
    }

    rows_drug: list[dict[str, Any]] = []
    drugs = ["阿莫西林胶囊", "布洛芬缓释片", "氯化钠注射液", "葡萄糖注射液"]
    for i in range(1, 95):
        rows_drug.append(
            {
                "编码": f"D{i:05d}",
                "通用名": drugs[i % len(drugs)],
                "规格": ["0.25g*24", "100ml", "250ml"][i % 3],
                "单价": round(5 + (i % 50) * 1.2, 2),
                "库存": (i * 13) % 500,
            }
        )
    tables["demo_药品目录"] = {
        "columns_meta": [
            {"name": "编码", "data_type": "varchar", "nullable": "NO", "column_key": "PRI"},
            {"name": "通用名", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "规格", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "单价", "data_type": "decimal", "nullable": "YES", "column_key": ""},
            {"name": "库存", "data_type": "int", "nullable": "YES", "column_key": ""},
        ],
        "searchable": ["通用名", "编码", "规格"],
        "copyable": ["通用名", "规格"],
        "rows": rows_drug,
    }

    rows_lab: list[dict[str, Any]] = []
    items = ["血常规", "肝功能", "肾功能", "血糖"]
    for i in range(1, 122):
        rows_lab.append(
            {
                "报告号": f"L2026{i:06d}",
                "检验项目": items[i % len(items)],
                "结果": f"{(i % 200) / 10:.1f}",
                "单位": ["10^9/L", "U/L", "mmol/L"][i % 3],
                "参考范围": "见化验单说明",
                "状态": ["已出", "审核中"][i % 2],
            }
        )
    tables["demo_检验结果"] = {
        "columns_meta": [
            {"name": "报告号", "data_type": "varchar", "nullable": "NO", "column_key": "PRI"},
            {"name": "检验项目", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "结果", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "单位", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "参考范围", "data_type": "varchar", "nullable": "YES", "column_key": ""},
            {"name": "状态", "data_type": "varchar", "nullable": "YES", "column_key": ""},
        ],
        "searchable": ["检验项目", "报告号", "状态"],
        "copyable": ["检验项目", "结果", "状态"],
        "rows": rows_lab,
    }

    _SCHEMA = tables


def demo_table_names() -> list[str]:
    _init_schema()
    return sorted(_SCHEMA.keys())


def demo_table_meta() -> list[dict[str, str]]:
    """演示：表键名即中文展示名，comment 与 name 相同。"""
    _init_schema()
    return [{"name": k, "comment": k} for k in sorted(_SCHEMA.keys())]


def demo_columns(table: str) -> list[dict[str, Any]]:
    _init_schema()
    if table not in _SCHEMA:
        raise KeyError(table)
    return list(_SCHEMA[table]["columns_meta"])


def demo_pk_columns(table: str) -> list[str]:
    return [
        str(c["name"])
        for c in demo_columns(table)
        if str(c.get("column_key") or "").upper() == "PRI"
    ]


def _demo_row_key(row: dict[str, Any], table: str) -> str:
    pk = demo_pk_columns(table)
    if not pk:
        return ""
    parts = [str(row.get(col, "")).strip() for col in pk]
    if any(not p for p in parts):
        return ""
    return "\x1f".join(parts)


def demo_validate_mark_keys(table: str, row_keys: list[str]) -> list[str]:
    _init_schema()
    if table not in _SCHEMA:
        raise KeyError(table)
    existing = {_demo_row_key(r, table) for r in _SCHEMA[table]["rows"]}
    return [k for k in row_keys if k in existing]


def demo_policies(table: str) -> dict[str, Any]:
    _init_schema()
    if table not in _SCHEMA:
        raise KeyError(table)
    t = _SCHEMA[table]
    return {
        "searchable_columns": list(t["searchable"]),
        "copyable_columns": list(t["copyable"]),
        "is_admin": True,
    }


def _column_names_for_table(table: str) -> set[str]:
    _init_schema()
    if table not in _SCHEMA:
        raise KeyError(table)
    return {c["name"] for c in _SCHEMA[table]["columns_meta"]}


def demo_admin_set_searchable(table: str, columns: list[str]) -> dict[str, Any]:
    allowed = _column_names_for_table(table)
    bad = [c for c in columns if c not in allowed]
    if bad:
        raise ValueError(f"下列列不属于该表: {', '.join(bad)}")
    _SCHEMA[table]["searchable"] = list(dict.fromkeys(columns))
    return {"ok": True, "searchable_columns": list(columns)}


def demo_admin_set_copyable(table: str, columns: list[str]) -> dict[str, Any]:
    allowed = _column_names_for_table(table)
    bad = [c for c in columns if c not in allowed]
    if bad:
        raise ValueError(f"下列列不属于该表: {', '.join(bad)}")
    _SCHEMA[table]["copyable"] = list(dict.fromkeys(columns))
    return {"ok": True, "copyable_columns": list(columns)}


def _row_matches_global(row: dict[str, Any], q: str, cols: list[str]) -> bool:
    q = q.strip().lower()
    for c in cols:
        v = row.get(c)
        if v is not None and q in str(v).lower():
            return True
    return False


def _row_matches_cols(row: dict[str, Any], col_q: dict[str, str]) -> bool:
    for k, v in col_q.items():
        if not v.strip():
            continue
        val = row.get(k)
        if val is None or v.strip().lower() not in str(val).lower():
            return False
    return True


def demo_batch_options(table: str) -> dict[str, Any]:
    _init_schema()
    if table not in _SCHEMA:
        raise KeyError(table)
    return {"enabled": False, "column": "title", "values": []}


def _demo_table_columns(table: str) -> list[str]:
    _init_schema()
    return [str(c["name"]) for c in _SCHEMA[table]["columns_meta"]]


def _demo_value_matches_q(value: str, q: str | None) -> bool:
    if not q or not q.strip():
        return True
    tokens = [t.strip().lower() for t in q.strip().split() if t.strip()]
    if not tokens:
        return True
    low = value.lower()
    return any(tok in low for tok in tokens)


def demo_column_values(table: str, column: str, *, q: str | None = None, limit: int = 300) -> dict[str, Any]:
    _init_schema()
    if table not in _SCHEMA:
        raise KeyError(table)
    t = _SCHEMA[table]
    if column not in _demo_table_columns(table):
        raise ValueError(f"列「{column}」不存在（演示）")
    counts: dict[str, int] = {}
    total = 0
    for row in t["rows"]:
        v = row.get(column)
        if v is None:
            continue
        s = str(v).strip()
        if not s:
            continue
        total += 1
        if not _demo_value_matches_q(s, q):
            continue
        counts[s] = counts.get(s, 0) + 1
    items: list[dict[str, Any]] = []
    for val in sorted(counts.keys()):
        cnt = counts[val]
        pct = round(cnt * 100.0 / total, 1) if total > 0 else 0.0
        items.append({"value": val, "count": cnt, "percent": pct})
        if len(items) >= limit:
            break
    return {"column": column, "total": total, "items": items, "values": [i["value"] for i in items]}


def _row_matches_filters(row: dict[str, Any], filters: list[dict[str, Any]]) -> bool:
    for spec in filters:
        col = str(spec.get("column") or "")
        mode = str(spec.get("mode") or "in")
        if mode == "in":
            vals = {str(v).strip() for v in (spec.get("values") or []) if str(v).strip()}
            if vals and str(row.get(col, "")).strip() not in vals:
                return False
        elif mode == "contains":
            val = str(spec.get("value") or "").strip().lower()
            if val and val not in str(row.get(col, "")).lower():
                return False
        elif mode == "equals":
            val = str(spec.get("value") or "").strip()
            if val and str(row.get(col, "")).strip() != val:
                return False
    return True


def demo_query(
    table: str,
    *,
    page: int,
    page_size: int,
    global_search: str | None,
    column_search: dict[str, str] | None,
    column_filters: list[dict[str, Any]] | None = None,
    batch_filter: str | None = None,
    sort_column: str | None = None,
    sort_direction: str | None = None,
) -> dict[str, Any]:
    _init_schema()
    if table not in _SCHEMA:
        raise KeyError(table)
    t = _SCHEMA[table]
    rows = list(t["rows"])
    searchable = list(t["searchable"])

    if global_search and global_search.strip():
        if not searchable:
            rows = []
        else:
            rows = [r for r in rows if _row_matches_global(r, global_search, searchable)]

    all_cols = set(_demo_table_columns(table))
    col_q = column_search or {}
    if col_q:
        for k in col_q:
            if k not in all_cols:
                raise ValueError(f"列「{k}」不存在（演示）")
        rows = [r for r in rows if _row_matches_cols(r, col_q)]

    filters = column_filters or []
    if filters:
        for spec in filters:
            col = str(spec.get("column") or "")
            if col not in all_cols:
                raise ValueError(f"列「{col}」不存在（演示）")
        rows = [r for r in rows if _row_matches_filters(r, filters)]

    if batch_filter and batch_filter.strip():
        raise ValueError("演示表不支持运行批次筛选")

    if sort_column and str(sort_column).strip() in all_cols:
        reverse = str(sort_direction or "asc").strip().lower() == "desc"

        def _sort_key(r: dict[str, Any]) -> Any:
            return str(r.get(sort_column, ""))

        rows.sort(key=_sort_key, reverse=reverse)

    total = len(rows)
    start = (page - 1) * page_size
    chunk = rows[start : start + page_size]
    out_rows = []
    for r in chunk:
        row = {k: v for k, v in r.items()}
        row_key = _demo_row_key(r, table)
        if row_key:
            row["__row_key__"] = row_key
        out_rows.append(row)
    return {
        "rows": out_rows,
        "total": total,
        "page": page,
        "page_size": page_size,
    }

"""单元格/行颜色标记（含持久化行键）。"""
from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from typing import Any

from PySide6.QtGui import QAction, QColor, QIcon, QPixmap
from PySide6.QtWidgets import QMenu

ROW_KEY_FIELD = "__row_key__"

MARK_COLORS: list[tuple[str, str]] = [
    ("明绿", "#9eccab"),
    ("月灰", "#b7ae8f"),
    ("螺甸紫", "#74759b"),
    ("玫瑰红", "#d2357d"),
    ("佛手黄", "#fed71a"),
]

_VALID_COLORS = {hex_color.lower() for _, hex_color in MARK_COLORS}
_CELL_SEP = "\x1e"


def _color_icon(hex_color: str, size: int = 18) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(QColor(hex_color))
    return QIcon(pix)


def add_mark_menu(
    menu: QMenu,
    *,
    on_color: Callable[[str], None],
    on_clear: Callable[[], None],
) -> None:
    sub = menu.addMenu("标记")
    for label, hex_color in MARK_COLORS:
        act = QAction(label, menu)
        act.setIcon(_color_icon(hex_color))
        act.triggered.connect(lambda _checked=False, c=hex_color: on_color(c))
        sub.addAction(act)
    menu.addSeparator()
    clear_act = QAction("取消标记", menu)
    clear_act.triggered.connect(lambda: on_clear())
    menu.addAction(clear_act)


def is_internal_row_field(name: str) -> bool:
    return name == ROW_KEY_FIELD or str(name).startswith("__")


def normalize_cell_value(value: Any) -> str:
    if value is None:
        return ""
    if hasattr(value, "isoformat"):
        return str(value.isoformat())
    return str(value).strip()


def row_key_from_dict(
    row: dict[str, Any],
    *,
    pk_columns: list[str],
    all_columns: list[str],
) -> str:
    if ROW_KEY_FIELD in row:
        key = normalize_cell_value(row.get(ROW_KEY_FIELD))
        if key:
            return key
    keys = pk_columns if pk_columns else all_columns
    parts = [normalize_cell_value(row.get(col)) for col in keys]
    if not parts or any(not p for p in parts):
        return ""
    return "\x1f".join(parts)


def collect_persisted_row_keys(
    *,
    row_marks: dict[str, str],
    cell_marks: dict[str, str],
) -> set[str]:
    keys = set(row_marks.keys())
    for persist_key in cell_marks:
        parsed = split_cell_persist_key(persist_key)
        if parsed is not None:
            keys.add(parsed[0])
    return keys


def prune_stale_persisted_marks(
    stale_keys: set[str],
    *,
    row_marks: dict[str, str],
    cell_marks: dict[str, str],
) -> bool:
    if not stale_keys:
        return False
    changed = False
    for key in stale_keys:
        if row_marks.pop(key, None) is not None:
            changed = True
    prefixes = {key + _CELL_SEP for key in stale_keys}
    for persist_key in list(cell_marks):
        for prefix in prefixes:
            if persist_key.startswith(prefix):
                cell_marks.pop(persist_key, None)
                changed = True
                break
    return changed


def cell_persist_key(row_key: str, field: str) -> str:
    return f"{row_key}{_CELL_SEP}{field}"


def split_cell_persist_key(key: str) -> tuple[str, str] | None:
    if _CELL_SEP not in key:
        return None
    row_key, field = key.split(_CELL_SEP, 1)
    if not row_key or not field:
        return None
    return row_key, field


def mark_color_for_cell(
    row: int,
    col: int,
    *,
    row_marks: dict[int, str],
    cell_marks: dict[tuple[int, int], str],
) -> str | None:
    key = (row, col)
    if key in cell_marks:
        return cell_marks[key]
    if row in row_marks:
        return row_marks[row]
    return None


def apply_row_mark(
    rows: Iterable[int],
    color: str,
    *,
    row_marks: dict[int, str],
    cell_marks: dict[tuple[int, int], str],
) -> None:
    for row in rows:
        row_marks[row] = color
        for key in [k for k in cell_marks if k[0] == row]:
            cell_marks.pop(key, None)


def apply_cell_mark(
    cells: Iterable[tuple[int, int]],
    color: str,
    *,
    cell_marks: dict[tuple[int, int], str],
) -> None:
    for key in cells:
        cell_marks[key] = color


def clear_row_marks(
    rows: Iterable[int],
    *,
    row_marks: dict[int, str],
    cell_marks: dict[tuple[int, int], str],
) -> None:
    for row in rows:
        row_marks.pop(row, None)
        for key in [k for k in cell_marks if k[0] == row]:
            cell_marks.pop(key, None)


def clear_cell_marks(
    cells: Iterable[tuple[int, int]],
    *,
    cell_marks: dict[tuple[int, int], str],
) -> None:
    for key in cells:
        cell_marks.pop(key, None)


def apply_row_mark_persisted(
    row_keys: Iterable[str],
    color: str,
    *,
    row_marks: dict[str, str],
    cell_marks: dict[str, str],
) -> None:
    for row_key in row_keys:
        if not row_key:
            continue
        row_marks[row_key] = color
        prefix = row_key + _CELL_SEP
        for key in [k for k in cell_marks if k.startswith(prefix)]:
            cell_marks.pop(key, None)


def apply_cell_mark_persisted(
    cells: Iterable[tuple[str, str]],
    color: str,
    *,
    cell_marks: dict[str, str],
) -> None:
    for row_key, field in cells:
        if not row_key or not field:
            continue
        cell_marks[cell_persist_key(row_key, field)] = color


def clear_row_marks_persisted(
    row_keys: Iterable[str],
    *,
    row_marks: dict[str, str],
    cell_marks: dict[str, str],
) -> None:
    for row_key in row_keys:
        if not row_key:
            continue
        row_marks.pop(row_key, None)
        prefix = row_key + _CELL_SEP
        for key in [k for k in cell_marks if k.startswith(prefix)]:
            cell_marks.pop(key, None)


def clear_cell_marks_persisted(
    cells: Iterable[tuple[str, str]],
    *,
    cell_marks: dict[str, str],
) -> None:
    for row_key, field in cells:
        if not row_key or not field:
            continue
        cell_marks.pop(cell_persist_key(row_key, field), None)


def serialize_marks(
    *,
    row_marks: dict[str, str],
    cell_marks: dict[str, str],
) -> str:
    valid_rows = {k: v for k, v in row_marks.items() if v.lower() in _VALID_COLORS}
    valid_cells = {k: v for k, v in cell_marks.items() if v.lower() in _VALID_COLORS}
    return json.dumps(
        {"row_marks": valid_rows, "cell_marks": valid_cells},
        ensure_ascii=False,
        separators=(",", ":"),
    )


def deserialize_marks(raw: str | None) -> tuple[dict[str, str], dict[str, str]]:
    if not raw:
        return {}, {}
    try:
        data = json.loads(str(raw))
    except (json.JSONDecodeError, TypeError):
        return {}, {}
    row_marks = data.get("row_marks") or {}
    cell_marks = data.get("cell_marks") or {}
    if not isinstance(row_marks, dict) or not isinstance(cell_marks, dict):
        return {}, {}
    out_rows: dict[str, str] = {}
    out_cells: dict[str, str] = {}
    for k, v in row_marks.items():
        if str(k) and str(v).lower() in _VALID_COLORS:
            out_rows[str(k)] = str(v)
    for k, v in cell_marks.items():
        if str(k) and str(v).lower() in _VALID_COLORS:
            out_cells[str(k)] = str(v)
    return out_rows, out_cells

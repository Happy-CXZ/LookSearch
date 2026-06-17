"""Win7 display tuning: fonts and DPI (PySide2 / Qt5 on Windows 7)."""
from __future__ import annotations

from PySide2.QtCore import Qt
from PySide2.QtGui import QFont, QFontInfo
from PySide2.QtWidgets import (
    QApplication,
    QComboBox,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableView,
    QTableWidget,
    QTreeWidget,
    QWidget,
)

WIN7_BASE_POINT_SIZE = 12
WIN7_TABLE_POINT_SIZE = 13
WIN7_LOGIN_TITLE_POINT_SIZE = 26
WIN7_SMALL_POINT_SIZE = 11


def _win7_font_strategy() -> QFont.StyleStrategy:
    """PySide2 须返回 QFont.StyleStrategy；Win7 启用抗锯齿，勿用 NoSubpixelAntialias（字体会发细）。"""
    value = 0
    if hasattr(QFont, "PreferAntialias"):
        value |= int(QFont.PreferAntialias)
    if hasattr(QFont, "PreferQuality"):
        value |= int(QFont.PreferQuality)
    if value == 0 and hasattr(QFont, "PreferDefault"):
        value = int(QFont.PreferDefault)
    return QFont.StyleStrategy(value)


def win7_base_font(*, point_size: int | None = None) -> QFont:
    pt = point_size if point_size is not None else WIN7_BASE_POINT_SIZE
    font = QFont("Microsoft YaHei UI", pt)
    info = QFontInfo(font)
    if "YaHei" not in info.family():
        font = QFont("Microsoft YaHei", pt)
        info = QFontInfo(font)
    if "YaHei" not in info.family():
        font = QFont("SimSun", pt)
    font.setBold(False)
    font.setStyleStrategy(_win7_font_strategy())
    if hasattr(QFont, "PreferFullHinting"):
        try:
            font.setHintingPreference(QFont.PreferFullHinting)
        except TypeError:
            pass
    return font


def configure_win7_display(app: QApplication) -> None:
    try:
        app.setStyle("Windows")
    except Exception:
        pass
    app.setFont(win7_base_font())


def apply_win7_login_title(label: QLabel) -> None:
    """登录页主标题：QSS #label_title 设字号；此处再设 font 作双保险。"""
    font = win7_base_font(point_size=WIN7_LOGIN_TITLE_POINT_SIZE)
    font.setBold(True)
    label.setFont(font)
    label.setStyleSheet(
        "color: #0f172a; font-size: 26pt; font-weight: bold; font-family: "
        '"Microsoft YaHei UI", "Microsoft YaHei", "SimSun";'
    )
    label.setWordWrap(True)


def tune_data_table(table: QTableView) -> None:
    font = win7_base_font(point_size=WIN7_TABLE_POINT_SIZE)
    table.setFont(font)
    table.setStyleSheet(
        "font-size: 13pt; color: #0f172a; "
        'font-family: "Microsoft YaHei UI", "Microsoft YaHei", "SimSun";'
    )
    vh = table.verticalHeader()
    if vh is not None:
        vh.setSectionResizeMode(QHeaderView.Fixed)
        vh.setDefaultSectionSize(32)
        vh.setMinimumSectionSize(28)
        vh.setFont(font)
    hh = table.horizontalHeader()
    if hh is not None:
        header_font = win7_base_font(point_size=WIN7_TABLE_POINT_SIZE)
        header_font.setBold(True)
        hh.setFont(header_font)
        hh.setMinimumHeight(34)
        hh.setStyleSheet(
            "font-size: 13pt; font-weight: bold; color: #0f172a; "
            'font-family: "Microsoft YaHei UI", "Microsoft YaHei", "SimSun";'
        )
        if hasattr(QHeaderView, "Interactive"):
            hh.setSectionResizeMode(QHeaderView.Interactive)


def tune_main_window(root: QWidget) -> None:
    font = win7_base_font()
    small = win7_base_font(point_size=WIN7_SMALL_POINT_SIZE)

    for name in (
        "treeTables",
        "edtGlobalSearch",
        "edtColumnSearch",
        "cmbBatchFilter",
        "cmbHospitalMain",
        "cbPageSize",
        "tblWhitelist",
        "cmbUsernameHistory",
    ):
        w = getattr(root, name, None)
        if w is not None:
            w.setFont(font)

    for name in ("label_global", "label_col", "label_batch", "label_hospital_main", "label_page_size"):
        w = getattr(root, name, None)
        if w is not None:
            w.setFont(font)

    for name in ("lblPageInfo", "lblWhitelistHint", "lblBootstrap"):
        w = getattr(root, name, None)
        if w is not None:
            w.setFont(small)

    tw = getattr(root, "treeTables", None)
    if isinstance(tw, QTreeWidget):
        tw.setIndentation(20)
        tw.setStyleSheet(
            "QTreeWidget#treeTables { font-size: 12pt; color: #0f172a; "
            'font-family: "Microsoft YaHei UI", "Microsoft YaHei", "SimSun"; }'
            "QTreeWidget#treeTables::item { height: 28px; padding: 3px 2px; }"
        )

    tbl = getattr(root, "tblWhitelist", None)
    if isinstance(tbl, QTableWidget):
        tbl.setFont(font)
        tbl.verticalHeader().setDefaultSectionSize(26)

    gb = getattr(root, "groupSearch", None)
    if gb is not None:
        gb.setFont(font)


def apply_win7_login_fonts(ui: QWidget) -> None:
    apply_win7_login_title(ui.label_title)
    body = win7_base_font()
    label_font = win7_base_font()
    label_font.setBold(True)
    for name in ("label_hospital", "label_username", "label_pwd"):
        w = getattr(ui, name, None)
        if w is not None:
            w.setFont(label_font)
            w.setStyleSheet(
                "font-size: 12pt; font-weight: bold; color: #0f172a; "
                'font-family: "Microsoft YaHei UI", "Microsoft YaHei", "SimSun";'
            )
    lbl = getattr(ui, "lblBootstrap", None)
    if lbl is not None:
        hint = win7_base_font(point_size=WIN7_SMALL_POINT_SIZE)
        lbl.setFont(hint)
        lbl.setStyleSheet(
            "font-size: 11pt; color: #334155; "
            'font-family: "Microsoft YaHei UI", "Microsoft YaHei", "SimSun";'
        )
    for name in ("edt_username", "edt_pwd", "cmbHospital", "cmbUsernameHistory"):
        w = getattr(ui, name, None)
        if w is not None:
            w.setFont(body)
            if isinstance(w, QComboBox):
                le = w.lineEdit()
                if le is not None:
                    le.setFont(body)
    btn = getattr(ui, "btn_login", None)
    if btn is not None:
        btn.setFont(body)

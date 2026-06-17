from __future__ import annotations

import re
from typing import Any

from PySide2.QtCore import QObject, QSettings, QTimer, Qt, Signal
from PySide2.QtGui import QGuiApplication
from PySide2.QtUiTools import QUiLoader
from PySide2.QtWidgets import (
    QLabel,
    QMessageBox,
    QTableWidgetItem,
    QTreeWidgetItem,
)

from .api_client import ApiClient, ApiError
from .demo_client import DemoApiClient
from .login_dialog import open_profile
from .main_view_controls import MainViewControls
from .paths import ui_path
from .table_model import DictTableModel
from .ui_text import set_label_full_text, tune_combo_full_text
from .cell_marks import is_internal_row_field
from .data_table_pane import DataTablePane


# 树节点 UserRole 存英文表名；界面文字可能是 TABLE_COMMENT 中文名
_ROLE_TABLE_NAME = Qt.ItemDataRole.UserRole



def _table_tree_label(name: str, comment: str) -> str:
    """左侧树展示：优先 MySQL 表备注（中文），无备注则用英文表名。"""
    c = (comment or "").strip()
    if c:
        return c
    return name


def _column_header_label(col: dict[str, Any]) -> str:
    """表头展示：优先 COLUMN_COMMENT，无备注则用字段名。"""
    name = str(col.get("name", ""))
    c = str(col.get("comment") or "").strip()
    return c if c else name


def _display_columns_from_row(row: dict[str, Any], fallback: list[str]) -> list[str]:
    if not row:
        return list(fallback)
    return [str(k) for k in row.keys() if not is_internal_row_field(str(k))]


def _resolve_column_search(
    column_q: dict[str, str] | None,
    column_meta: list[dict[str, Any]],
) -> dict[str, str] | None:
    """列条件支持中文备注或英文字段名，提交 API 时统一为英文字段名。"""
    if not column_q:
        return None
    by_comment: dict[str, str] = {}
    names = set()
    for c in column_meta:
        n = str(c.get("name", ""))
        if n:
            names.add(n)
        com = str(c.get("comment") or "").strip()
        if com:
            by_comment[com] = n
    out: dict[str, str] = {}
    for k, v in column_q.items():
        if k in names:
            out[k] = v
        elif k in by_comment:
            out[by_comment[k]] = v
        else:
            out[k] = v
    return out or None


def _parse_column_search(text: str) -> dict[str, str] | None:
    """解析「列条件」输入框：姓名=张三;身份证=3307…（分号分隔，等号分隔键值）。"""
    text = text.strip()
    if not text:
        return None
    out: dict[str, str] = {}
    for part in text.split(";"):
        part = part.strip()
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        k, v = k.strip(), v.strip()
        if k and v:
            out[k] = v
    return out or None


class MainController(QObject):
    logout_requested = Signal()

    def __init__(self, api: ApiClient | DemoApiClient) -> None:
        super().__init__()
        self.api = api
        loader = QUiLoader()
        self.ui = loader.load(ui_path("main.ui"))
        if self.ui is None:
            raise RuntimeError("无法加载 ui/main.ui")
        if getattr(api, "is_demo_mode", False):
            self.ui.setWindowTitle("医智互通数据查询工具 · 离线演示")
        self.ui.treeTables.setHeaderLabels(["导航"])
        self._data_pane = self._swap_data_pane()
        self._model = DictTableModel([], [])
        self._data_pane.set_source_model(self._model)
        self._data_pane.hook_section_resized(self._schedule_row_resize)
        self._data_pane.layout_changed.connect(self._update_hidden_hint)
        self._data_pane.filters_changed.connect(self.reload_from_start)
        self._data_pane.sort_changed.connect(self.reload_from_start)
        self._setup_hidden_hint_label()
        self._view_controls = MainViewControls(self.ui, self._data_pane)
        self._view_controls.setup()
        self.ui._lbl_hidden_ref = self._lbl_hidden
        self._row_timer = QTimer()
        self._row_timer.setSingleShot(True)
        self._row_timer.timeout.connect(self._resize_table_rows)
        self._settings = QSettings("LookSearchAPP", "HospitalQuery")
        self._policies_cache: dict[str, dict[str, Any]] = {}
        self._layout_busy = False

        self._current_table: str | None = None  # 当前选中表的英文表名
        self._table_labels: dict[str, str] = {}  # 英文表名 -> 树/状态栏展示名（备注或表名）
        self._column_meta: list[dict[str, Any]] = []  # API columns：含 name、comment 等
        self._pk_columns: list[str] = []
        self._columns: list[str] = []  # 仅英文字段名，与白名单、查询键一致
        self._page = 1
        self._total = 0
        self._page_size = 100

        self.ui.cbPageSize.setCurrentIndex(0)
        self.ui.stackRight.setCurrentIndex(0)
        self.ui.actionRefreshTables.triggered.connect(self.refresh_tables)
        self.ui.actionProfile.triggered.connect(self._on_profile)
        self.ui.actionLogout.triggered.connect(self._on_logout)
        self.ui.actionWhitelistSettings.toggled.connect(self._on_whitelist_mode_toggled)
        self._configure_whitelist_menu()
        self._setup_hospital_selector()
        self.ui.btnWhitelistSave.clicked.connect(self._save_whitelist)
        self.ui.btnWhitelistCancel.clicked.connect(self._reload_whitelist_editor)
        self.ui.treeTables.itemSelectionChanged.connect(self._on_tree_selection)
        self.ui.btnSearch.clicked.connect(self.reload_from_start)
        self.ui.btnClearSearch.clicked.connect(self._clear_search)
        self.ui.cmbBatchFilter.currentIndexChanged.connect(self._on_batch_changed)
        self.ui.btnPrevPage.clicked.connect(self._prev_page)
        self.ui.btnNextPage.clicked.connect(self._next_page)
        self.ui.cbPageSize.currentTextChanged.connect(self._on_page_size_changed)
        self.ui.closeEvent = self._handle_close  # type: ignore[method-assign]
        self._logout_signal_sent = False

        self.refresh_tables()

    def _configure_whitelist_menu(self) -> None:
        """admin 可改白名单；user / bureau 仅只读查看。"""
        is_admin = getattr(self.api, "last_role", "") == "admin"
        act = self.ui.actionWhitelistSettings
        act.setVisible(True)
        act.setText("设置各表白名单" if is_admin else "查看列白名单")
        self.ui.btnWhitelistSave.setVisible(is_admin)
        self.ui.btnWhitelistCancel.setText("重新载入" if is_admin else "返回查询")

    def _fill_hospital_combo(self, cmb, tenants: list) -> int:
        """填充医院下拉，返回当前选中索引。"""
        cmb.clear()
        active = int(getattr(self.api, "active_tenant_id", 0))
        idx = 0
        n = 0
        for t in tenants:
            if not isinstance(t, dict):
                continue
            tid = int(t.get("tenant_id", 0))
            if tid <= 0:
                continue
            label = f'{t.get("hospital_short_name", "")} — {t.get("hospital_name", "")}'
            cmb.addItem(label.strip(" —"), tid)
            if tid == active:
                idx = n
            n += 1
        tune_combo_full_text(cmb)
        return idx

    def _setup_hidden_hint_label(self) -> None:
        self._lbl_hidden = QLabel("")
        self._lbl_hidden.setStyleSheet("color: #dc2626;")
        self.ui.horizontalLayout_hospital.insertWidget(2, self._lbl_hidden)

    def _update_hidden_hint(self) -> None:
        text = self._data_pane.hidden_hint_text()
        self._lbl_hidden.setText(text)
        self._lbl_hidden.setVisible(bool(text))

    def _layout_settings_key(self) -> str:
        tbl = self._current_table or ""
        return f"table_layout/{self._schema_storage_key()}/{tbl}"

    def _marks_settings_key(self) -> str:
        tbl = self._current_table or ""
        return f"table_marks/{self._schema_storage_key()}/{tbl}"

    def _fetch_column_values(self, column: str, q: str | None) -> dict[str, Any]:
        if not self._current_table:
            return {"items": [], "total": 0, "values": []}
        return self.api.column_values(self._current_table, column, q=q)

    def _validate_mark_keys(self, row_keys: list[str]) -> list[str]:
        if not self._current_table or not row_keys:
            return []
        return self.api.validate_mark_keys(self._current_table, row_keys)

    def _setup_hospital_selector(self) -> None:
        """主界面医院行：本院用户仅展示 IP 锁定的一家（不可切换）；公卫科可切换全部医院。"""
        cmb = self.ui.cmbHospitalMain
        is_bureau = getattr(self.api, "is_bureau", False)
        tenants = list(getattr(self.api, "tenants", []) or [])

        self.ui.label_hospital_main.setVisible(True)
        cmb.setVisible(True)

        if is_bureau:
            idx = self._fill_hospital_combo(cmb, tenants)
            cmb.setEnabled(True)
            cmb.blockSignals(True)
            cmb.setCurrentIndex(idx)
            cmb.blockSignals(False)
            cmb.currentIndexChanged.connect(self._on_hospital_changed)
        else:
            # 仅 IP 绑定的本院（bootstrap 已写入 api.tenants 单项）
            idx = self._fill_hospital_combo(cmb, tenants)
            cmb.setEnabled(False)
            cmb.blockSignals(True)
            cmb.setCurrentIndex(idx if cmb.count() else 0)
            cmb.blockSignals(False)

    def _on_hospital_changed(self, _index: int) -> None:
        if not getattr(self.api, "is_bureau", False):
            return
        if getattr(self.api, "_switching_tenant", False):
            return
        cmb = self.ui.cmbHospitalMain
        tid = cmb.currentData()
        if tid is None:
            return
        tid = int(tid)
        try:
            self.api.switch_tenant(tid)
        except ApiError as e:
            QMessageBox.warning(self.ui, "切换医院失败", str(e))
            return
        self._current_table = None
        self._column_meta = []
        self._columns = []
        self._policies_cache.clear()
        self._model.set_data([], [])
        self._page = 1
        self.refresh_tables()
        self._load_batch_options()

    def _emit_logout_once(self) -> None:
        if self._logout_signal_sent:
            return
        self._logout_signal_sent = True
        try:
            self.api.logout()
        finally:
            self.logout_requested.emit()

    def _handle_close(self, event) -> None:
        self._data_pane.persist_layout()
        self._data_pane.persist_marks()
        self._emit_logout_once()
        event.accept()

    def _schema_storage_key(self) -> str:
        return getattr(self.api, "last_schema_name", None) or "default"

    def _schedule_row_resize(self, *args) -> None:
        if self._layout_busy or not self._current_table:
            return
        self._row_timer.start(350)

    def _resize_table_rows(self) -> None:
        if self._model.rowCount() > 0:
            self._data_pane.resize_all_rows()

    def _fetch_table_policies(self, table: str, *, force: bool = False) -> dict[str, Any]:
        if not force and table in self._policies_cache:
            return self._policies_cache[table]
        pol = self.api.table_policies(table)
        self._policies_cache[table] = pol
        return pol

    def _finalize_table_layout(self) -> None:
        """加载/翻页后一次性恢复列宽并重算行高，避免多次重绘与重复测量。"""
        self._layout_busy = True
        self._row_timer.stop()
        self._data_pane.setUpdatesEnabled(False)
        try:
            self._data_pane.finalize_layout()
            self._resize_table_rows()
        finally:
            self._data_pane.setUpdatesEnabled(True)
            self._layout_busy = False

    def _swap_data_pane(self) -> DataTablePane:
        tw = self.ui.tableView
        parent = tw.parent()
        lay = parent.layout()
        idx = lay.indexOf(tw)
        lay.removeWidget(tw)
        tw.deleteLater()
        pane = DataTablePane(parent)
        lay.insertWidget(idx, pane)
        return pane

    def show(self) -> None:
        self.ui.show()

    def _on_logout(self) -> None:
        self._data_pane.persist_layout()
        self._emit_logout_once()
        self.ui.close()

    def _on_profile(self) -> None:
        open_profile(self.ui, self.api)

    def refresh_tables(self) -> None:
        try:
            tables = self.api.tables()
        except ApiError as e:
            QMessageBox.warning(self.ui, "错误", str(e))
            return
        self.ui.treeTables.clear()
        self._table_labels.clear()
        title = self.api.last_hospital_short or "本院"
        root = QTreeWidgetItem([f"{title} — 数据表"])
        root.setFlags(root.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        for t in tables:
            if isinstance(t, dict):
                name = str(t.get("name", ""))
                comment = str(t.get("comment") or "")
            else:
                name = str(t)
                comment = ""
            if not name:
                continue
            label = _table_tree_label(name, comment)
            self._table_labels[name] = label
            child = QTreeWidgetItem(root, [label])
            child.setData(0, _ROLE_TABLE_NAME, name)  # 查询 API 仍用英文表名
            # 有中文备注时悬停显示英文表名，便于 DBA 对照
            child.setToolTip(0, name if comment.strip() else "")
        self.ui.treeTables.addTopLevelItem(root)
        self.ui.treeTables.expandAll()
        self.ui.statusbar.showMessage(f"已加载 {len(self._table_labels)} 张表", 5000)

    def _on_tree_selection(self) -> None:
        items = self.ui.treeTables.selectedItems()
        if not items:
            return
        it = items[0]
        if it.parent() is None:
            self._current_table = None
            self._column_meta = []
            self._columns = []
            self._pk_columns = []
            self._model.set_data([], [])
            self._data_pane.set_mark_keys_validator(None)
            self._data_pane.set_copyable_fields(set())
            self._data_pane.clear_header_filters()
            self._update_hidden_hint()
            self._load_batch_options()
            self._update_page_label()
            if self.ui.actionWhitelistSettings.isChecked():
                self._clear_whitelist_editor()
            return
        name = it.data(0, _ROLE_TABLE_NAME)
        if not name:
            name = it.text(0).strip()
        else:
            name = str(name)
        self._current_table = name
        self._page = 1
        self._view_controls.reset_for_table()
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            cols = self.api.columns(name)
        except ApiError as e:
            QMessageBox.warning(self.ui, "错误", str(e))
            return
        finally:
            QGuiApplication.restoreOverrideCursor()
        self._column_meta = cols
        self._columns = [str(c["name"]) for c in cols]
        self._pk_columns = self.api.table_pk_columns(name)
        self._data_pane.bind_settings(self._settings, self._layout_settings_key())
        self._data_pane.bind_marks_settings(self._settings, self._marks_settings_key())
        self._data_pane.set_row_key_columns(self._pk_columns)
        self._data_pane.set_mark_keys_validator(self._validate_mark_keys)
        self._data_pane.load_layout()
        self._data_pane.clear_header_filters()
        self._data_pane.set_values_fetcher(self._fetch_column_values)
        if self.ui.actionWhitelistSettings.isChecked():
            self._load_whitelist_editor()
            return
        self._load_batch_options()
        self.reload_from_start()

    def _on_whitelist_mode_toggled(self, on: bool) -> None:
        self.ui.stackRight.setCurrentIndex(1 if on else 0)
        if on:
            if self._current_table:
                self._load_whitelist_editor()
            else:
                self._clear_whitelist_editor()
        elif self._current_table:
            self._load_batch_options()
            self.reload_from_start()

    def _on_batch_changed(self, _index: int) -> None:
        if not self._current_table or not self.ui.cmbBatchFilter.isVisible():
            return
        if self.ui.actionWhitelistSettings.isChecked():
            return
        self.reload_from_start()

    def _default_batch_combo_index(self) -> int:
        """index 0=全部；index 1 为 API 返回的最新批次。"""
        cmb = self.ui.cmbBatchFilter
        return 1 if cmb.count() > 1 else 0

    def _load_batch_options(self) -> None:
        cmb = self.ui.cmbBatchFilter
        cmb.blockSignals(True)
        cmb.clear()
        cmb.addItem("全部", "")
        if not self._current_table:
            self.ui.label_batch.setVisible(False)
            cmb.setVisible(False)
            cmb.blockSignals(False)
            return
        try:
            opts = self.api.batch_options(self._current_table)
        except ApiError:
            self.ui.label_batch.setVisible(False)
            cmb.setVisible(False)
            cmb.blockSignals(False)
            return
        enabled = bool(opts.get("enabled"))
        self.ui.label_batch.setVisible(enabled)
        cmb.setVisible(enabled)
        if enabled:
            for v in opts.get("values") or []:
                s = str(v).strip()
                if s:
                    cmb.addItem(s, s)
        cmb.setCurrentIndex(self._default_batch_combo_index())
        cmb.blockSignals(False)
        tune_combo_full_text(cmb)

    def _clear_whitelist_editor(self) -> None:
        tw = self.ui.tblWhitelist
        tw.clearContents()
        tw.setRowCount(0)
        tw.setColumnCount(0)
        self.ui.lblWhitelistHint.setText(
            "在左侧树中选择一张表。勾选「全局模糊」「可复制」后保存（需管理员权限）。"
        )

    def _reload_whitelist_editor(self) -> None:
        is_admin = getattr(self.api, "last_role", "") == "admin"
        if not is_admin:
            if self.ui.actionWhitelistSettings.isChecked():
                self.ui.actionWhitelistSettings.setChecked(False)
            return
        if self._current_table and self.ui.actionWhitelistSettings.isChecked():
            self._load_whitelist_editor()

    def _load_whitelist_editor(self) -> None:
        tbl = self._current_table
        if not tbl:
            self._clear_whitelist_editor()
            return
        try:
            pol = self._fetch_table_policies(tbl)
        except ApiError as e:
            QMessageBox.warning(self.ui, "错误", str(e))
            return
        search_set = set(pol.get("searchable_columns") or [])
        copy_set = set(pol.get("copyable_columns") or [])
        is_admin = bool(pol.get("is_admin"))
        tw = self.ui.tblWhitelist
        tw.clearContents()
        tw.setColumnCount(3)
        tw.setHorizontalHeaderLabels(["列", "全局模糊白名单", "可复制白名单"])
        tw.setRowCount(len(self._column_meta))
        tw.horizontalHeader().setStretchLastSection(True)
        chk_flags = (
            Qt.ItemFlag.ItemIsUserCheckable
            | Qt.ItemFlag.ItemIsEnabled
            | Qt.ItemFlag.ItemIsSelectable
        )
        ro_flags = Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled
        for row, col in enumerate(self._column_meta):
            col_name = str(col["name"])  # 网关白名单存库用英文列名
            label = _column_header_label(col)  # 界面显示中文备注
            nm = QTableWidgetItem(label)
            nm.setToolTip(col_name)
            nm.setFlags(
                (nm.flags() | Qt.ItemFlag.ItemIsSelectable)
                & ~Qt.ItemFlag.ItemIsEditable
            )
            tw.setItem(row, 0, nm)
            if is_admin:
                si = QTableWidgetItem()
                si.setFlags(chk_flags)
                si.setCheckState(
                    Qt.CheckState.Checked
                    if col_name in search_set
                    else Qt.CheckState.Unchecked
                )
                tw.setItem(row, 1, si)
                ci = QTableWidgetItem()
                ci.setFlags(chk_flags)
                ci.setCheckState(
                    Qt.CheckState.Checked
                    if col_name in copy_set
                    else Qt.CheckState.Unchecked
                )
                tw.setItem(row, 2, ci)
            else:
                si = QTableWidgetItem("是" if col_name in search_set else "否")
                si.setFlags(ro_flags & ~Qt.ItemFlag.ItemIsEditable)
                tw.setItem(row, 1, si)
                ci = QTableWidgetItem("是" if col_name in copy_set else "否")
                ci.setFlags(ro_flags & ~Qt.ItemFlag.ItemIsEditable)
                tw.setItem(row, 2, ci)
        hint = f"当前表：{tbl}。"
        if is_admin:
            hint += " 修改勾选后点击「保存白名单」写入网关；「重新载入」从服务端刷新并放弃未保存的修改。"
        else:
            hint += " 当前为只读查看（全局模糊 / 可复制范围），如需调整请联系管理员。"
        self.ui.lblWhitelistHint.setText(hint)
        self.ui.btnWhitelistSave.setEnabled(is_admin)

    def _save_whitelist(self) -> None:
        if not self._current_table:
            return
        tw = self.ui.tblWhitelist
        search_cols: list[str] = []
        copy_cols: list[str] = []
        for row in range(tw.rowCount()):
            if row >= len(self._column_meta):
                continue
            # 不从表格单元格 text() 取列名（单元格可能是中文备注）
            col_name = str(self._column_meta[row]["name"])
            s_it = tw.item(row, 1)
            c_it = tw.item(row, 2)
            if s_it and s_it.checkState() == Qt.CheckState.Checked:
                search_cols.append(col_name)
            if c_it and c_it.checkState() == Qt.CheckState.Checked:
                copy_cols.append(col_name)
        try:
            self.api.admin_set_searchable(self._current_table, search_cols)
            self.api.admin_set_copyable(self._current_table, copy_cols)
        except ApiError as e:
            QMessageBox.warning(self.ui, "保存失败", str(e))
            return
        QMessageBox.information(self.ui, "已保存", "白名单已更新。")
        if self._current_table:
            self._policies_cache.pop(self._current_table, None)
        self._load_whitelist_editor()

    def _apply_copy_policy(self) -> None:
        if not self._current_table:
            self._data_pane.set_copyable_fields(set())
            return
        try:
            pol = self._fetch_table_policies(self._current_table)
        except ApiError:
            self._data_pane.set_copyable_fields(set())
            return
        allow_names = set(pol.get("copyable_columns") or [])
        self._data_pane.set_copyable_fields(allow_names)

    def _clear_search(self) -> None:
        self.ui.edtGlobalSearch.clear()
        self.ui.edtColumnSearch.clear()
        self._data_pane.clear_header_filters()
        self.ui.cmbBatchFilter.blockSignals(True)
        self.ui.cmbBatchFilter.setCurrentIndex(self._default_batch_combo_index())
        self.ui.cmbBatchFilter.blockSignals(False)
        self.reload_from_start()

    def _on_page_size_changed(self, text: str) -> None:
        m = re.match(r"^(\d+)$", text.strip())
        if not m:
            return
        self._page_size = int(m.group(1))
        self._page = 1
        self._load_page()

    def _prev_page(self) -> None:
        if self._page > 1:
            self._page -= 1
            self._load_page()

    def _next_page(self) -> None:
        max_page = max(1, (self._total + self._page_size - 1) // self._page_size)
        if self._page < max_page:
            self._page += 1
            self._load_page()

    def reload_from_start(self) -> None:
        self._page = 1
        self._load_page()

    def _load_page(self) -> None:
        if not self._current_table:
            return
        g = self.ui.edtGlobalSearch.text().strip() or None
        raw_col = _parse_column_search(self.ui.edtColumnSearch.text())
        col = _resolve_column_search(raw_col, self._column_meta)  # 中文键 -> 英文字段名
        batch_raw = self.ui.cmbBatchFilter.currentData()
        batch = str(batch_raw).strip() if batch_raw else None
        if not batch:
            batch = None
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            sort_col, sort_dir = self._data_pane.sort_for_api()
            res = self.api.query(
                self._current_table,
                page=self._page,
                page_size=self._page_size,
                global_search=g,
                column_search=col,
                column_filters=self._data_pane.column_filters_for_api(),
                batch_filter=batch,
                sort_column=sort_col,
                sort_direction=sort_dir,
            )
        except ApiError as e:
            QMessageBox.warning(self.ui, "查询失败", str(e))
            return
        finally:
            QGuiApplication.restoreOverrideCursor()
        rows: list[dict[str, Any]] = res.get("rows", [])
        self._total = int(res.get("total", 0))
        display_keys = _display_columns_from_row(rows[0], self._columns) if rows else self._columns
        norm_rows = [{k: self._json_val(r.get(k)) for k in r.keys()} for r in rows]
        meta_by_name = {str(c["name"]): c for c in self._column_meta}
        headers = [_column_header_label(meta_by_name.get(k, {"name": k})) for k in display_keys]
        label_map = {k: headers[i] for i, k in enumerate(display_keys)}
        self._data_pane.setUpdatesEnabled(False)
        try:
            self._model.set_data(display_keys, norm_rows, header_labels=headers)
            self._data_pane.set_field_labels(display_keys, label_map)
            self._data_pane.sync_runtime_marks()
            self._apply_copy_policy()
            self._update_page_label()
            self._update_hidden_hint()
            self._finalize_table_layout()
        finally:
            self._data_pane.setUpdatesEnabled(True)

    def _json_val(self, v: Any) -> Any:
        if v is None:
            return ""
        if hasattr(v, "isoformat"):
            return v.isoformat()
        return v

    def _update_page_label(self) -> None:
        if not self._current_table:
            self.ui.lblPageInfo.setText("未选择表")
            return
        max_page = max(1, (self._total + self._page_size - 1) // self._page_size)
        shown = self._table_labels.get(self._current_table, self._current_table)
        info = f"第 {self._page} / {max_page} 页，共 {self._total} 条 · {shown}"
        set_label_full_text(self.ui.lblPageInfo, info, wrap=False)


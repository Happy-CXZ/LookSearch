"""主界面：导航/查询折叠、全屏、缩放、表格显示模式。"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QTimer
from PySide6.QtGui import QFont, QKeyEvent
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QStyle,
    QVBoxLayout,
    QWidget,
)

ZOOM_MIN = 50
ZOOM_MAX = 200
ZOOM_STEP = 10
ICON_BTN_SIZE = 22
NAV_COLLAPSED_W = ICON_BTN_SIZE
NAV_DEFAULT_W = 200
NAV_MAX_W = 280

_ICON_BTN_STYLE = (
    "QPushButton { border: none; background: transparent; padding: 0; margin: 0; }"
    "QPushButton:hover { background: #e2e8f0; border-radius: 3px; }"
    "QPushButton:pressed { background: #cbd5e1; }"
)
_GROUP_SEARCH_STYLE = (
    "QGroupBox { font-weight: 600; color: #334155; margin-top: 6px; padding-top: 8px; }"
    "QGroupBox::title { subcontrol-origin: margin; subcontrol-position: top left; padding: 0 4px; }"
)
_TOOLBAR_BTN_STYLE = (
    "QPushButton { min-height: 26px; min-width: 36px; padding: 2px 10px; "
    "border: 1px solid #94a3b8; border-radius: 4px; background: #f8fafc; color: #1e293b; }"
    "QPushButton:hover { background: #e2e8f0; color: #0f172a; }"
    "QPushButton:pressed { background: #cbd5e1; }"
)
_TOOLBAR_ZOOM_STYLE = (
    "QPushButton { min-height: 26px; min-width: 26px; max-width: 26px; padding: 0; "
    "border: 1px solid #94a3b8; border-radius: 4px; background: #f8fafc; color: #1e293b; "
    "font-size: 14px; font-weight: 600; }"
    "QPushButton:hover { background: #e2e8f0; }"
)


class _SearchGroupResizeFilter(QObject):
    def __init__(self, controls: "MainViewControls") -> None:
        super().__init__(controls.ui.groupSearch)
        self._controls = controls

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize:
            self._controls._position_search_toggle_btn()
        return False


class MainViewControls(QObject):
    def __init__(self, ui, data_pane) -> None:
        super().__init__(ui)
        self.ui = ui
        self._pane = data_pane
        self._nav_collapsed = False
        self._search_collapsed = False
        self._fullscreen = False
        self._zoom_percent = 100
        self._compact_display = True
        self._nav_saved_width = NAV_DEFAULT_W
        self._nav_wrap: QWidget | None = None
        self._nav_chrome: QWidget | None = None
        self._nav_head_layout: QHBoxLayout | None = None
        self._nav_spacer_item = None
        self._search_body: QWidget | None = None
        self._btn_nav: QPushButton | None = None
        self._btn_search: QPushButton | None = None
        self._label_nav_head: QLabel | None = None
        self._search_resize_filter: _SearchGroupResizeFilter | None = None
        self._base_table_font: QFont | None = None
        self._top_chrome: QWidget | None = None
        self._right_layout_saved: tuple | None = None
        self._central_margins_saved: tuple | None = None

    def setup(self) -> None:
        self._setup_nav_bar()
        self._setup_search_bar()
        self._bundle_data_top_chrome()
        self._setup_table_toolbar()
        self._capture_base_font()
        self.ui.installEventFilter(self)
        self._pane.installEventFilter(self)
        zoom_view = getattr(self._pane, "_view", None)
        if zoom_view is not None:
            zoom_view.installEventFilter(self)
            vp = zoom_view.viewport()
            if vp is not None:
                vp.installEventFilter(self)
        self._apply_display_mode()
        self._apply_zoom()
        QTimer.singleShot(0, self._apply_nav_splitter_defaults)

    def reset_for_table(self) -> None:
        self._zoom_percent = 100
        self._apply_zoom()

    def _capture_base_font(self) -> None:
        self._base_table_font = self._pane.sample_font()

    @staticmethod
    def _style_icon_button(btn: QPushButton, icon, *, tooltip: str) -> None:
        btn.setFlat(True)
        btn.setFixedSize(ICON_BTN_SIZE, ICON_BTN_SIZE)
        btn.setIconSize(QSize(14, 14))
        btn.setIcon(icon)
        btn.setText("")
        btn.setStyleSheet(_ICON_BTN_STYLE)
        btn.setToolTip(tooltip)

    def _setup_nav_bar(self) -> None:
        tree = self.ui.treeTables
        nav_wrap = getattr(self.ui, "navWrap", None)
        btn = getattr(self.ui, "btnToggleNav", None)
        if nav_wrap is not None and btn is not None:
            self._nav_wrap = nav_wrap
            self._btn_nav = btn
            self._nav_chrome = getattr(self.ui, "navChrome", None)
            self._label_nav_head = getattr(self.ui, "label_nav_head", None)
            head_layout = getattr(self.ui, "horizontalLayout_nav_head", None)
            if isinstance(head_layout, QHBoxLayout):
                self._nav_head_layout = head_layout
                for i in range(head_layout.count()):
                    item = head_layout.itemAt(i)
                    if item is not None and item.spacerItem() is not None:
                        self._nav_spacer_item = item.spacerItem()
                        break
            tree.setHeaderHidden(True)
            nav_wrap.setMinimumWidth(0)
            self._style_icon_button(
                btn,
                QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ArrowLeft),
                tooltip="隐藏导航栏",
            )
            btn.clicked.connect(self._toggle_nav)
            tree.setMaximumWidth(NAV_MAX_W)
            tree.setMinimumWidth(140)
            if self._nav_wrap is not None:
                self._nav_wrap.setMaximumWidth(NAV_MAX_W)
            return

        splitter = self.ui.splitter
        idx = splitter.indexOf(tree)
        self._nav_wrap = QWidget()
        lay = QVBoxLayout(self._nav_wrap)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self._nav_chrome = QWidget()
        bar = QHBoxLayout(self._nav_chrome)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.setSpacing(2)
        self._nav_head_layout = bar
        self._label_nav_head = QLabel("导航")
        self._label_nav_head.setFixedHeight(ICON_BTN_SIZE)
        bar.addWidget(self._label_nav_head)
        bar.addStretch(1)
        self._nav_spacer_item = None
        self._btn_nav = QPushButton()
        self._style_icon_button(
            self._btn_nav,
            QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ArrowLeft),
            tooltip="隐藏导航栏",
        )
        self._btn_nav.clicked.connect(self._toggle_nav)
        bar.addWidget(self._btn_nav)
        lay.addWidget(self._nav_chrome)
        tree.setHeaderHidden(True)
        tree.setParent(None)
        lay.addWidget(tree, 1)
        splitter.insertWidget(idx, self._nav_wrap)

    def _setup_search_bar(self) -> None:
        gb = self.ui.groupSearch
        body = getattr(self.ui, "searchBody", None)
        btn = getattr(self.ui, "btnToggleSearch", None)
        if btn is None:
            btn = QPushButton(gb)
            self.ui.btnToggleSearch = btn

        if body is not None:
            gb.setTitle("查询")
            gb.setFlat(False)
            gb.setStyleSheet(_GROUP_SEARCH_STYLE)
            self._search_body = body
            self._btn_search = btn
            btn.setParent(gb)
            self._style_icon_button(
                btn,
                QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ArrowUp),
                tooltip="隐藏查询区域",
            )
            btn.clicked.connect(self._toggle_search)
            self._search_resize_filter = _SearchGroupResizeFilter(self)
            gb.installEventFilter(self._search_resize_filter)
            self._position_search_toggle_btn()
            return

        grid = gb.layout()
        if not isinstance(grid, QGridLayout):
            return
        gb.setTitle("查询")
        gb.setFlat(False)
        gb.setStyleSheet(_GROUP_SEARCH_STYLE)
        margins = grid.contentsMargins()
        holder = QWidget()
        holder.setLayout(grid)
        outer = QVBoxLayout(gb)
        outer.setContentsMargins(margins.left(), 10, margins.right(), margins.bottom())
        outer.setSpacing(4)
        self._search_body = holder
        outer.addWidget(holder)
        self._btn_search = btn
        btn.setParent(gb)
        self._style_icon_button(
            btn,
            QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ArrowUp),
            tooltip="隐藏查询区域",
        )
        btn.clicked.connect(self._toggle_search)
        self._search_resize_filter = _SearchGroupResizeFilter(self)
        gb.installEventFilter(self._search_resize_filter)
        self._position_search_toggle_btn()

    def _position_search_toggle_btn(self) -> None:
        gb = self.ui.groupSearch
        btn = self._btn_search
        if btn is None:
            return
        btn.setFixedSize(ICON_BTN_SIZE, ICON_BTN_SIZE)
        x = max(4, gb.width() - btn.width() - 4)
        btn.move(x, 0)
        btn.raise_()

    def _bundle_data_top_chrome(self) -> None:
        vlay = getattr(self.ui, "verticalLayout_right", None)
        gs = getattr(self.ui, "groupSearch", None)
        if vlay is None or gs is None or self._top_chrome is not None:
            return
        hosp_lay = getattr(self.ui, "horizontalLayout_hospital", None)
        if not isinstance(hosp_lay, QHBoxLayout):
            return
        if vlay.itemAt(0) is not None and vlay.itemAt(0).layout() is hosp_lay:
            vlay.takeAt(0)
        gs.setParent(None)
        vlay.removeWidget(gs)
        self._top_chrome = QWidget()
        top_lay = QVBoxLayout(self._top_chrome)
        top_lay.setContentsMargins(0, 0, 0, 0)
        top_lay.setSpacing(6)
        hosp_wrap = QWidget()
        hosp_outer = QHBoxLayout(hosp_wrap)
        hosp_outer.setContentsMargins(0, 0, 0, 0)
        hosp_outer.setSpacing(6)
        while hosp_lay.count():
            item = hosp_lay.takeAt(0)
            if item is None:
                continue
            if item.widget() is not None:
                hosp_outer.addWidget(item.widget())
            elif item.spacerItem() is not None:
                hosp_outer.addItem(item.spacerItem())
        top_lay.addWidget(hosp_wrap)
        top_lay.addWidget(gs)
        vlay.insertWidget(0, self._top_chrome)

    def _setup_table_toolbar(self) -> None:
        lay = self.ui.horizontalLayout_page
        lay.setSpacing(8)
        if hasattr(self.ui, "btnChart"):
            self.ui.btnChart.hide()
            self.ui.btnChart.deleteLater()
        style = QApplication.style()
        self._btn_display = QPushButton("全显示")
        self._btn_display.setStyleSheet(_TOOLBAR_BTN_STYLE)
        self._btn_display.setToolTip("切换为全部换行显示")
        self._btn_display.clicked.connect(self._toggle_display_mode)
        self._btn_fullscreen = QPushButton()
        self._style_icon_button(
            self._btn_fullscreen,
            style.standardIcon(QStyle.StandardPixmap.SP_TitleBarMaxButton),
            tooltip="全屏显示表格",
        )
        self._btn_fullscreen.clicked.connect(self._toggle_fullscreen)
        self._btn_zoom_out = QPushButton("−")
        self._btn_zoom_out.setStyleSheet(_TOOLBAR_ZOOM_STYLE)
        self._btn_zoom_out.setToolTip("缩小表格")
        self._btn_zoom_out.clicked.connect(self._zoom_out)
        self._lbl_zoom = QLabel("100%")
        self._lbl_zoom.setMinimumWidth(48)
        self._lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._lbl_zoom.setStyleSheet("color: #1e293b; padding: 0 4px;")
        self._btn_zoom_in = QPushButton("+")
        self._btn_zoom_in.setStyleSheet(_TOOLBAR_ZOOM_STYLE)
        self._btn_zoom_in.setToolTip("放大表格")
        self._btn_zoom_in.clicked.connect(self._zoom_in)
        lay.addWidget(self._btn_display)
        lay.addWidget(self._btn_fullscreen)
        lay.addWidget(self._btn_zoom_out)
        lay.addWidget(self._lbl_zoom)
        lay.addWidget(self._btn_zoom_in)

    def _apply_nav_splitter_defaults(self) -> None:
        splitter = getattr(self.ui, "splitter", None)
        if splitter is None or splitter.count() < 2:
            return
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        if self._nav_wrap is not None:
            self._nav_wrap.setMaximumWidth(NAV_MAX_W)
        tree = getattr(self.ui, "treeTables", None)
        if tree is not None:
            tree.setMaximumWidth(NAV_MAX_W)
            tree.setMinimumWidth(140)
        if self._nav_collapsed:
            return
        total = splitter.size().width()
        if total <= 0:
            total = max(self.ui.width(), 900)
        nav_w = NAV_DEFAULT_W
        splitter.setSizes([nav_w, max(100, total - nav_w)])

    def _apply_nav_spacer(self, *, collapsed: bool) -> None:
        if self._nav_spacer_item is None:
            return
        if collapsed:
            self._nav_spacer_item.changeSize(0, 0, QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        else:
            self._nav_spacer_item.changeSize(0, 0, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        if self._nav_head_layout is not None:
            self._nav_head_layout.invalidate()

    def _set_nav_collapsed_ui(self, collapsed: bool) -> None:
        if self._btn_nav is None or self._nav_wrap is None:
            return
        tree = self.ui.treeTables
        style = QApplication.style()
        icon = (
            style.standardIcon(QStyle.StandardPixmap.SP_ArrowRight)
            if collapsed
            else style.standardIcon(QStyle.StandardPixmap.SP_ArrowLeft)
        )
        self._btn_nav.setIcon(icon)
        self._btn_nav.setToolTip("展开导航栏" if collapsed else "隐藏导航栏")
        if self._label_nav_head is not None:
            self._label_nav_head.setVisible(not collapsed)
        self._apply_nav_spacer(collapsed=collapsed)
        if collapsed:
            tree.hide()
            tree.setMinimumWidth(0)
            if self._nav_chrome is not None:
                self._nav_chrome.setFixedHeight(ICON_BTN_SIZE)
            self._nav_wrap.setFixedWidth(NAV_COLLAPSED_W)
        else:
            tree.show()
            tree.setMinimumWidth(200)
            if self._nav_chrome is not None:
                self._nav_chrome.setFixedHeight(ICON_BTN_SIZE)
                self._nav_chrome.setMaximumHeight(ICON_BTN_SIZE)
            self._nav_wrap.setMinimumWidth(0)
            self._nav_wrap.setMaximumWidth(16777215)

    def _search_collapsed_height(self) -> int:
        gb = self.ui.groupSearch
        return max(ICON_BTN_SIZE, gb.fontMetrics().height() + 8)

    def _set_search_collapsed_ui(self, collapsed: bool) -> None:
        if self._btn_search is None:
            return
        style = QApplication.style()
        icon = (
            style.standardIcon(QStyle.StandardPixmap.SP_ArrowDown)
            if collapsed
            else style.standardIcon(QStyle.StandardPixmap.SP_ArrowUp)
        )
        self._btn_search.setIcon(icon)
        self._btn_search.setToolTip("展开查询区域" if collapsed else "隐藏查询区域")
        gb = self.ui.groupSearch
        if collapsed:
            gb.setMaximumHeight(self._search_collapsed_height())
        else:
            gb.setMaximumHeight(16777215)
        self._position_search_toggle_btn()

    def _toggle_nav(self) -> None:
        if self._nav_wrap is None or self._btn_nav is None:
            return
        splitter = self.ui.splitter
        sizes = splitter.sizes()
        if not self._nav_collapsed:
            if sizes and sizes[0] > NAV_COLLAPSED_W:
                self._nav_saved_width = sizes[0]
            total = sum(sizes) if sizes else 800
            self._set_nav_collapsed_ui(True)
            splitter.setSizes([NAV_COLLAPSED_W, max(100, total - NAV_COLLAPSED_W)])
        else:
            right = sizes[1] if len(sizes) > 1 else 800
            self._set_nav_collapsed_ui(False)
            splitter.setSizes(
                [self._nav_saved_width, max(100, right + sizes[0] - self._nav_saved_width)]
            )
        self._nav_collapsed = not self._nav_collapsed

    def _toggle_search(self) -> None:
        if self._search_body is None or self._btn_search is None:
            return
        self._search_collapsed = not self._search_collapsed
        self._search_body.setVisible(not self._search_collapsed)
        self._set_search_collapsed_ui(self._search_collapsed)

    def _toggle_display_mode(self) -> None:
        self._compact_display = not self._compact_display
        self._apply_display_mode()

    def _apply_display_mode(self) -> None:
        if self._compact_display:
            self._btn_display.setText("全显示")
            self._btn_display.setToolTip("切换为全部换行显示")
        else:
            self._btn_display.setText("折叠")
            self._btn_display.setToolTip("切换为单行省略显示")
        self._pane.set_display_mode(self._compact_display)
        self._pane.resize_all_rows()

    def _toggle_fullscreen(self) -> None:
        self._set_fullscreen(not self._fullscreen)

    def _set_fullscreen(self, on: bool) -> None:
        self._fullscreen = on
        if self._nav_wrap is not None:
            self._nav_wrap.setVisible(not on)
        if self._top_chrome is not None:
            self._top_chrome.setVisible(not on)
        else:
            self.ui.label_hospital_main.setVisible(not on)
            self.ui.cmbHospitalMain.setVisible(not on)
            if hasattr(self.ui, "_lbl_hidden_ref"):
                self.ui._lbl_hidden_ref.setVisible(
                    not on and bool(self.ui._lbl_hidden_ref.text())
                )
            self.ui.groupSearch.setVisible(not on)
        vlay = getattr(self.ui, "verticalLayout_right", None)
        if vlay is not None:
            if on and self._right_layout_saved is None:
                m = vlay.contentsMargins()
                self._right_layout_saved = (m.left(), m.top(), m.right(), m.bottom(), vlay.spacing())
                vlay.setContentsMargins(0, 0, 0, 0)
                vlay.setSpacing(4)
            elif not on and self._right_layout_saved is not None:
                l, t, r, b, sp = self._right_layout_saved
                vlay.setContentsMargins(l, t, r, b)
                vlay.setSpacing(sp)
                self._right_layout_saved = None
        cw = self.ui.centralWidget()
        if cw is not None and cw.layout() is not None:
            outer = cw.layout()
            if on and self._central_margins_saved is None:
                m = outer.contentsMargins()
                self._central_margins_saved = (m.left(), m.top(), m.right(), m.bottom(), outer.spacing())
                outer.setContentsMargins(0, 0, 0, 0)
                outer.setSpacing(0)
            elif not on and self._central_margins_saved is not None:
                l, t, r, b, sp = self._central_margins_saved
                outer.setContentsMargins(l, t, r, b)
                outer.setSpacing(sp)
                self._central_margins_saved = None
        mb = self.ui.menuBar()
        if mb is not None:
            if on:
                mb.hide()
                mb.setMaximumHeight(0)
            else:
                mb.setMaximumHeight(16777215)
                mb.show()
        self.ui.statusbar.setVisible(not on)
        style = QApplication.style()
        if on:
            self._btn_fullscreen.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_TitleBarCloseButton))
            self._btn_fullscreen.setToolTip("退出全屏")
        else:
            self._btn_fullscreen.setIcon(style.standardIcon(QStyle.StandardPixmap.SP_TitleBarMaxButton))
            self._btn_fullscreen.setToolTip("全屏显示表格")
        if on and self._search_collapsed and self._search_body is not None:
            self._search_body.setVisible(True)
            self._search_collapsed = False
            self._set_search_collapsed_ui(False)

    def _zoom_out(self) -> None:
        self._zoom_percent = max(ZOOM_MIN, self._zoom_percent - ZOOM_STEP)
        self._apply_zoom()

    def _zoom_in(self) -> None:
        self._zoom_percent = min(ZOOM_MAX, self._zoom_percent + ZOOM_STEP)
        self._apply_zoom()

    def _apply_zoom(self) -> None:
        self._lbl_zoom.setText(f"{self._zoom_percent}%")
        base = self._base_table_font or self._pane.sample_font()
        self._base_table_font = QFont(base)
        self._pane.set_zoom_percent(self._zoom_percent, self._base_table_font)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.KeyPress and isinstance(event, QKeyEvent):
            if event.key() == Qt.Key.Key_Escape and self._fullscreen:
                self._set_fullscreen(False)
                return True
        if event.type() == QEvent.Type.Wheel and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = event.angleDelta().y()
            if delta > 0:
                self._zoom_in()
            elif delta < 0:
                self._zoom_out()
            return True
        return super().eventFilter(watched, event)

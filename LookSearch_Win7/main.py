"""
医智互通数据查询 — Windows 7 桌面端入口（PySide2 / Qt5）。

API 根地址由环境变量 LOOK_API_BASE 配置（默认 http://127.0.0.1:8000）。
离线静态演示：设置 LOOK_DEMO=1 或运行 start_demo.bat。
"""
from __future__ import annotations

import os
import sys

from PySide2.QtCore import QTimer, Qt
from PySide2.QtWidgets import QApplication, QDialog

from look_app.api_client import ApiClient
from look_app.demo_client import DemoApiClient
from look_app.login_dialog import LoginDialog
from look_app.main_controller import MainController
from look_app.paths import login_icon, qss_path
from look_app.win7_display import configure_win7_display

_USE_DEMO = os.environ.get("LOOK_DEMO", "").strip().lower() in ("1", "true", "yes", "on")


def _configure_qt_before_app() -> None:
    QApplication.setAttribute(Qt.AA_DisableHighDpiScaling, True)
    if hasattr(Qt, "AA_Use96Dpi"):
        QApplication.setAttribute(Qt.AA_Use96Dpi, True)


def _make_api() -> ApiClient | DemoApiClient:
    if _USE_DEMO:
        return DemoApiClient()
    return ApiClient()


def _set_app_icon(app: QApplication) -> None:
    icon = login_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)


def _load_qss(app: QApplication) -> None:
    for name in ("style_win7.qss", "style.qss"):
        path = qss_path(name)
        try:
            with open(path, encoding="utf-8") as f:
                app.setStyleSheet(f.read())
            return
        except OSError:
            continue


def main() -> None:
    _configure_qt_before_app()
    app = QApplication(sys.argv)
    configure_win7_display(app)
    _set_app_icon(app)
    _load_qss(app)
    api = _make_api()

    def show_login() -> bool:
        dlg = LoginDialog(api)
        return dlg.exec_() == QDialog.Accepted

    holder: dict[str, MainController | None] = {"ctrl": None}

    def open_main() -> None:
        c = MainController(api)
        c.logout_requested.connect(on_logged_out)
        c.show()
        holder["ctrl"] = c

    def on_logged_out() -> None:
        holder["ctrl"] = None

        def _after_close() -> None:
            if show_login():
                open_main()
            else:
                app.quit()

        QTimer.singleShot(0, _after_close)

    if not show_login():
        sys.exit(0)
    open_main()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()

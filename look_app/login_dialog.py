from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QDialog, QLineEdit, QMessageBox, QVBoxLayout

from .api_client import ApiClient, ApiError
from .demo_client import DemoApiClient
from .paths import login_icon, login_page_pixmap, ui_path
from .login_history import remember_username, upgrade_username_with_history, username_text
from .ui_text import (
    configure_form_dialog_labels,
    fit_form_dialog_content,
    set_label_full_text,
    tune_combo_full_text,
)


class LoginDialog(QDialog):
    def __init__(self, api: ApiClient | DemoApiClient, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(
            "登录（演示模式）— 医智互通数据查询工具"
            if getattr(api, "is_demo_mode", False)
            else "登录 — 医智互通数据查询工具"
        )
        self._api = api
        lay = QVBoxLayout(self)
        loader = QUiLoader()
        self.ui = loader.load(ui_path("login.ui"), self)
        if self.ui is None:
            raise RuntimeError("无法加载 ui/login.ui")
        lay.addWidget(self.ui)
        self.ui.edt_pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.ui.edt_pwd.returnPressed.connect(self._do_login)
        self.ui.btn_login.clicked.connect(self._do_login)

        upgrade_username_with_history(self.ui)

        title_font = QFont()
        title_font.setPointSize(20)
        self.ui.label_title.setFont(title_font)
        self.ui.label_title.setText("医智互通数据查询工具")
        self.ui.label_title.setStyleSheet("font-size: 20pt; color: #1a2a3a;")

        icon = login_icon()
        self.setWindowIcon(icon)
        self.ui.label_icon.setFixedSize(72, 72)
        self.ui.label_icon.setScaledContents(False)
        dpr = self.ui.label_icon.devicePixelRatioF() or 1.0
        pix = login_page_pixmap(72, dpr)
        if not pix.isNull():
            self.ui.label_icon.setPixmap(pix)
        else:
            self.ui.label_icon.setText("无图标\n检查 images/login.png")

        self._apply_bootstrap()

    def _apply_bootstrap(self) -> None:
        self.ui.btn_login.setEnabled(False)
        self.ui.cmbHospital.clear()
        demo = getattr(self._api, "is_demo_mode", False)
        self.ui.lblBootstrap.setText("正在根据本机 IP 识别单位…" if not demo else "演示模式：使用内置静态数据…")
        try:
            b = self._api.bootstrap()
        except ApiError as e:
            self.ui.lblBootstrap.setText(f"无法连接 API：{e}")
            return
        if not b.get("ok"):
            self.ui.lblBootstrap.setText(b.get("message") or "单位未绑定")
            return

        ip = b.get("client_ip", "")
        bind_type = str(b.get("bind_type") or "hospital")

        if bind_type == "bureau":
            self.ui.label_hospital.setText("单位")
            label = str(b.get("bind_label") or "卫生健康局 · 公卫科")
            self.ui.cmbHospital.addItem(label, 0)
            tune_combo_full_text(self.ui.cmbHospital)
            self.ui.lblBootstrap.setText(
                f"已根据访问 IP（{ip}）识别为：{label}。"
                "登录后请在主界面选择要查看的医院。"
            )
        else:
            self.ui.label_hospital.setText("医院")
            t = b.get("tenant") or {}
            label = f'{t.get("hospital_short_name", "")} — {t.get("hospital_name", "")}'
            self.ui.cmbHospital.addItem(label, int(t.get("tenant_id", 0)))
            tune_combo_full_text(self.ui.cmbHospital)
            self.ui.lblBootstrap.setText(
                f"已根据访问 IP（{ip}）锁定本院区，请输入业务用户与密码。"
            )

        self.ui.btn_login.setEnabled(True)

    def _do_login(self) -> None:
        user = username_text(self.ui)
        pwd = self.ui.edt_pwd.text()
        if not user:
            QMessageBox.warning(self, "提示", "请填写用户名。")
            return
        if self.ui.cmbHospital.count() == 0:
            QMessageBox.warning(self, "提示", "单位未正确绑定，无法登录。")
            self._apply_bootstrap()
            return
        try:
            self._api.login(user, pwd)
        except ApiError as e:
            QMessageBox.critical(self, "登录失败", str(e))
            return
        remember_username(user)
        self.accept()


def open_profile(parent, api: ApiClient | DemoApiClient) -> None:
    loader = QUiLoader()
    dlg = loader.load(ui_path("profile.ui"), parent)
    if dlg is None:
        return
    configure_form_dialog_labels(
        dlg, ("lblHospital", "lblSchema", "lblUser", "lblRole")
    )
    try:
        me = api.me()
    except ApiError as e:
        QMessageBox.warning(parent, "提示", str(e))
        return
    set_label_full_text(dlg.lblHospital, str(me.get("hospital_name", "-")))
    set_label_full_text(dlg.lblSchema, str(me.get("schema_name", "-")))
    set_label_full_text(dlg.lblUser, str(me.get("username", "-")))
    role = str(me.get("role", "-"))
    if me.get("is_bureau"):
        role = f"{role}（公卫科查看，只读）"
    set_label_full_text(dlg.lblRole, role)
    fit_form_dialog_content(
        dlg, ("lblHospital", "lblSchema", "lblUser", "lblRole")
    )
    dlg.exec()

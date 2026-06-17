"""登录页用户名历史（本机 QSettings，不含密码）。"""
from __future__ import annotations

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QComboBox, QFormLayout, QLineEdit, QWidget

_SETTINGS = QSettings("LookSearchAPP", "HospitalQuery")
_KEY = "login_username_history"
_MAX = 15


def load_username_history() -> list[str]:
    raw = _SETTINGS.value(_KEY, [])
    if isinstance(raw, str):
        items = [raw]
    elif isinstance(raw, (list, tuple)):
        items = [str(x) for x in raw]
    else:
        items = []
    out: list[str] = []
    seen: set[str] = set()
    for x in items:
        s = str(x).strip()
        if s and s not in seen:
            seen.add(s)
            out.append(s)
    return out[:_MAX]


def remember_username(username: str) -> None:
    user = str(username).strip()
    if not user:
        return
    hist = [user] + [h for h in load_username_history() if h != user]
    _SETTINGS.setValue(_KEY, hist[:_MAX])


def upgrade_username_with_history(ui: QWidget, attr: str = "edt_username") -> QComboBox:
    """将 login.ui 中的用户名 QLineEdit 换成可下拉历史记录的可编辑 QComboBox。"""
    edt = getattr(ui, attr, None)
    if edt is None or not isinstance(edt, QLineEdit):
        raise RuntimeError(f"未找到用户名输入框: {attr}")

    parent = edt.parentWidget()
    form = parent.findChild(QFormLayout, "formLayout") if parent else None
    if form is None:
        raise RuntimeError("login.ui 缺少 formLayout")

    idx = form.indexOf(edt)
    if idx < 0:
        raise RuntimeError("无法在表单中定位用户名输入框")

    row, role = form.getItemPosition(idx)
    form.removeWidget(edt)
    edt.deleteLater()

    combo = QComboBox(parent)
    combo.setObjectName("cmbUsernameHistory")
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
    combo.setMaxVisibleItems(12)
    le = combo.lineEdit()
    if le is not None:
        le.setPlaceholderText("业务用户登录名")

    for name in load_username_history():
        combo.addItem(name)

    form.setWidget(row, role, combo)
    setattr(ui, attr, combo)
    return combo


def username_text(ui: QWidget, attr: str = "edt_username") -> str:
    w = getattr(ui, attr, None)
    if isinstance(w, QComboBox):
        return w.currentText().strip()
    if isinstance(w, QLineEdit):
        return w.text().strip()
    return ""

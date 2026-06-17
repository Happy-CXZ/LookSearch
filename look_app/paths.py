"""项目根目录：开发时为仓库根；PyInstaller 打包后为 _MEIPASS 解压目录。"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _project_root() -> Path:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
    return Path(__file__).resolve().parent.parent


ROOT = _project_root()


def resolve_api_base() -> str:
    """LOOK_API_BASE 环境变量 > api_base.txt（与 bat 同级或 LookSearch 目录内）> 127.0.0.1。"""
    env = os.environ.get("LOOK_API_BASE", "").strip()
    if env:
        return env.rstrip("/")

    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        candidates.append(exe_dir.parent / "api_base.txt")
        candidates.append(exe_dir / "api_base.txt")
    else:
        candidates.append(_project_root() / "api_base.txt")

    for path in candidates:
        try:
            if not path.is_file():
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#"):
                    return line.rstrip("/")
        except OSError:
            continue
    return "http://127.0.0.1:8000"


def ui_path(name: str) -> str:
    return str(ROOT / "ui" / name)


def image_path(name: str) -> str:
    return str(ROOT / "images" / name)


def qss_path(name: str) -> str:
    return str(ROOT / "resources" / name)


def login_icon():
    from PySide6.QtGui import QIcon

    for name in ("login.ico", "app.ico"):
        icon = QIcon(image_path(name))
        if not icon.isNull():
            return icon
    return QIcon()


def login_page_pixmap(logical_size: int = 72, device_pixel_ratio: float = 1.0):
    """Login page logo: prefer login.png (sharp); fallback login.ico. Avoid QLabel scaledContents blur."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QIcon, QPixmap

    dpr = device_pixel_ratio if device_pixel_ratio > 0 else 1.0
    px = max(int(round(logical_size * dpr)), logical_size)
    png = Path(image_path("login.png"))
    if png.is_file():
        pix = QPixmap(str(png))
        if not pix.isNull():
            if pix.width() != px or pix.height() != px:
                pix = pix.scaled(
                    px,
                    px,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            if dpr > 1.0:
                pix.setDevicePixelRatio(dpr)
            return pix
    icon = login_icon()
    if icon.isNull():
        return QPixmap()
    pix = icon.pixmap(px, px, QIcon.Mode.Normal, QIcon.State.Off)
    if dpr > 1.0 and not pix.isNull():
        pix.setDevicePixelRatio(dpr)
    return pix

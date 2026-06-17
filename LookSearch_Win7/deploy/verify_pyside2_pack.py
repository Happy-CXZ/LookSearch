"""Verify PySide2 + Win7 font/display helpers before PyInstaller runs."""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _add_qt_dll_dirs() -> None:
    if not hasattr(os, "add_dll_directory"):
        return
    try:
        import site
    except ImportError:
        return
    roots: list[Path] = []
    for p in site.getsitepackages():
        roots.append(Path(p))
    me = getattr(sys, "_MEIPASS", None)
    if me:
        roots.append(Path(me))
    for root in roots:
        for name in ("shiboken2", "PySide2"):
            pkg = root / name
            if pkg.is_dir():
                os.add_dll_directory(str(pkg))
            qt_bin = pkg / "Qt" / "bin"
            if not qt_bin.is_dir():
                qt_bin = pkg / "Qt5" / "bin"
            if qt_bin.is_dir():
                os.add_dll_directory(str(qt_bin))


def main() -> int:
    _add_qt_dll_dirs()
    win7_root = Path(__file__).resolve().parent.parent
    if str(win7_root) not in sys.path:
        sys.path.insert(0, str(win7_root))
    try:
        from PySide2.QtCore import QTimer  # noqa: F401
    except ImportError as exc:
        print(f"PySide2 QtCore import failed: {exc}", file=sys.stderr)
        return 1
    print("PySide2 QtCore import OK")
    try:
        from look_app.win7_display import win7_base_font

        win7_base_font()
    except Exception as exc:
        print(f"win7_display.win7_base_font failed: {exc}", file=sys.stderr)
        return 1
    print("win7_display.win7_base_font OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

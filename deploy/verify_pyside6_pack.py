"""Verify PySide6 loads in the pack venv before PyInstaller runs."""
from __future__ import annotations

import sys


def main() -> int:
    try:
        from PySide6.QtCore import QTimer  # noqa: F401
    except ImportError as exc:
        print(f"PySide6 QtCore import failed: {exc}", file=sys.stderr)
        return 1
    print("PySide6 QtCore import OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

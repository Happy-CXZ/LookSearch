# 桌面客户端 PyInstaller 规格（221 办公电脑，无需安装 Python）
# 在有网打包机：deploy/prepare_offline_client.bat

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

root = Path(SPECPATH).parent

_EXCLUDES = [
    "PyQt5",
    "PyQt6",
    "PySide2",
    "IPython",
    "jupyter",
    "matplotlib",
    "sphinx",
    "pytest",
    "tkinter",
]

_qt_datas = collect_data_files("PySide6", includes=["plugins/**", "translations/**"])
_qt_binaries = collect_dynamic_libs("PySide6")

a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    binaries=_qt_binaries,
    datas=[
        (str(root / "ui"), "ui"),
        (str(root / "resources"), "resources"),
        (str(root / "images"), "images"),
    ]
    + _qt_datas,
    hiddenimports=[
        "PySide6.QtUiTools",
        "PySide6.support.deprecated",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=_EXCLUDES,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

_icon = root / "images" / "app.ico"
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="LookSearch",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(_icon) if _icon.is_file() else None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="LookSearch",
)

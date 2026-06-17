# Windows 7 客户端 PyInstaller 规格（PySide2 / Qt5，与 Win10 版分离）
# 在有网打包机：LookSearch_Win7\deploy\prepare_offline_client.bat

from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

# SPECPATH = .../LookSearch_Win7/deploy（与 Win10 的 deploy/look_app_client.spec 一致）
win7_root = Path(SPECPATH).parent
repo_root = win7_root.parent

_EXCLUDES = [
    "PyQt5",
    "PyQt6",
    "PySide6",
    "IPython",
    "jupyter",
    "matplotlib",
    "sphinx",
    "pytest",
    "tkinter",
]

_qt_datas = collect_data_files("PySide2", includes=["plugins/**", "translations/**"])
_qt_binaries = collect_dynamic_libs("PySide2")

a = Analysis(
    [str(win7_root / "main.py")],
    pathex=[str(win7_root)],
    binaries=_qt_binaries,
    datas=[
        (str(repo_root / "ui"), "ui"),
        (str(repo_root / "resources"), "resources"),
        (str(repo_root / "images"), "images"),
    ]
    + _qt_datas,
    hiddenimports=[
        "PySide2.QtUiTools",
        "PySide2.QtXml",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=_EXCLUDES,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

_icon = repo_root / "images" / "app.ico"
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
    name="LookSearch_Win7",
)

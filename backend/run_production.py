"""221 生产启动入口（供 PyInstaller 打包；开发机也可 python run_production.py）。"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _setup_runtime() -> None:
    if getattr(sys, "frozen", False):
        bundle = Path(sys.executable).resolve().parent
        if str(bundle) not in sys.path:
            sys.path.insert(0, str(bundle))
        # console=False 的 exe：stdout/stderr 可能为 None
        devnull = open(os.devnull, "w", encoding="utf-8")
        if sys.stdout is None:
            sys.stdout = devnull
        if sys.stderr is None:
            sys.stderr = devnull
        if (Path.cwd() / ".env").is_file():
            return
        if (bundle / ".env").is_file():
            os.chdir(bundle)
        return

    backend = Path(__file__).resolve().parent
    os.chdir(backend)
    if str(backend) not in sys.path:
        sys.path.insert(0, str(backend))


def _log_file_path() -> Path:
    log_dir = Path.cwd() / "logs"
    log_dir.mkdir(exist_ok=True)
    return log_dir / "api.log"


def _frozen_log_config(log_file: Path) -> dict:
    """PyInstaller 无控制台专用：禁止 uvicorn DefaultFormatter（会 isatty 崩溃）。"""
    path = str(log_file)
    fmt = "%(asctime)s %(levelname)s [%(name)s] %(message)s"
    return {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "default": {"format": fmt},
            "access": {"format": fmt},
        },
        "handlers": {
            "default": {
                "formatter": "default",
                "class": "logging.FileHandler",
                "filename": path,
                "encoding": "utf-8",
            },
            "access": {
                "formatter": "access",
                "class": "logging.FileHandler",
                "filename": path,
                "encoding": "utf-8",
            },
        },
        "loggers": {
            "uvicorn": {"handlers": ["default"], "level": "INFO", "propagate": False},
            "uvicorn.error": {"level": "INFO"},
            "uvicorn.access": {"handlers": ["access"], "level": "INFO", "propagate": False},
        },
    }


def main() -> None:
    _setup_runtime()
    import uvicorn

    frozen = getattr(sys, "frozen", False)
    log_file = _log_file_path()

    try:
        if frozen:
            uvicorn.run(
                "app.main:app",
                host="0.0.0.0",
                port=8000,
                log_config=_frozen_log_config(log_file),
            )
        else:
            uvicorn.run("app.main:app", host="0.0.0.0", port=8000)
    except Exception:
        if frozen:
            with log_file.open("a", encoding="utf-8") as f:
                import traceback

                f.write("\n--- startup failed ---\n")
                traceback.print_exc(file=f)
        raise


if __name__ == "__main__":
    main()

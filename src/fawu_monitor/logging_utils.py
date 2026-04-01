from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class ContextFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "run_id"):
            record.run_id = "-"
        if not hasattr(record, "site"):
            record.site = "-"
        return True


def setup_logging(log_dir: Path) -> None:
    formatter = logging.Formatter(
        fmt="%(asctime)s %(levelname)s [%(name)s] [run_id=%(run_id)s] [site=%(site)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    context_filter = ContextFilter()

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.handlers.clear()

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.addFilter(context_filter)

    file_handler = RotatingFileHandler(
        log_dir / "service.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(context_filter)

    error_handler = RotatingFileHandler(
        log_dir / "error.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    error_handler.setFormatter(formatter)
    error_handler.setLevel(logging.ERROR)
    error_handler.addFilter(context_filter)

    root.addHandler(console)
    root.addHandler(file_handler)
    root.addHandler(error_handler)


def get_logger(name: str, run_id: str = "-", site: str = "-") -> logging.LoggerAdapter:
    return logging.LoggerAdapter(logging.getLogger(name), {"run_id": run_id, "site": site})

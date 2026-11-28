"""Logging setup for the CLI entrypoint: stderr plus an append-only run file."""

import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARN": logging.WARNING,
    "ERROR": logging.ERROR,
}
STATE_HOME = Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local" / "state")
LOG_DIR = Path(os.getenv("VPL_LOG_DIR") or STATE_HOME / "vpl" / "logs")
FORMAT = "%(asctime)s [%(levelname)s] %(name)s (%(filename)s:%(lineno)d): %(message)s"


def setup_logging() -> Path:
    """Configure root logging from ``LOG_LEVEL`` and return the run's log file path.

    Raises:
        ValueError: ``LOG_LEVEL`` is not DEBUG, INFO, WARN or ERROR.

    """
    selected = os.getenv("LOG_LEVEL", "INFO").upper()
    if selected not in LEVELS:
        message = f"Invalid LOG_LEVEL={selected!r}; expected one of {', '.join(LEVELS)}"
        raise ValueError(message)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    log_file = LOG_DIR / f"run_{timestamp}.log"
    formatter = logging.Formatter(FORMAT)
    handlers: list[logging.Handler] = [
        logging.FileHandler(log_file, encoding="utf-8"),
        logging.StreamHandler(sys.stderr),
    ]
    root = logging.getLogger()
    for old in root.handlers[:]:
        root.removeHandler(old)
        old.close()
    root.setLevel(LEVELS[selected])
    for handler in handlers:
        handler.setFormatter(formatter)
        root.addHandler(handler)
    return log_file

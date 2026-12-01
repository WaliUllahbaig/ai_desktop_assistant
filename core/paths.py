"""
Where the app finds its model and keeps its data.

Running from source: everything lives in the project folder
(models/ and data/), as before.

Running as the installed .exe: the model sits next to the .exe
(read-only is fine), but the chat database goes in
%APPDATA%\\AI Desktop Assistant, because Program Files is not
writable by normal users.
"""

import os
import shutil
import sys
from pathlib import Path

from core.config import APP_NAME, MODEL_FILENAME

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATABASE_FILENAME = "chat_history.db"


def is_frozen() -> bool:
    """True when running as a PyInstaller-built .exe."""
    return bool(getattr(sys, "frozen", False))


def install_dir() -> Path:
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return PROJECT_ROOT


def models_dir() -> Path:
    return install_dir() / "models"


def model_path() -> Path:
    return models_dir() / MODEL_FILENAME


def data_dir() -> Path:
    if not is_frozen():
        return PROJECT_ROOT / "data"

    appdata = os.environ.get("APPDATA")
    base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
    return base / APP_NAME


def database_path() -> Path:
    path = data_dir() / DATABASE_FILENAME
    migrate_old_database(path)
    return path


def migrate_old_database(new_path: Path) -> None:
    """
    Earlier packaged builds kept the database in <install dir>/data.
    Copy it to the new location once, so no history is lost.
    """

    if not is_frozen():
        return

    old_path = install_dir() / "data" / DATABASE_FILENAME

    if old_path.exists() and not new_path.exists():
        new_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(old_path, new_path)
        except OSError:
            # Not fatal: the app starts with an empty history.
            pass

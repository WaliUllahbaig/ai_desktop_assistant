import sys

import pytest

from core import paths
from core.config import APP_NAME, MODEL_FILENAME


@pytest.fixture
def frozen(monkeypatch, tmp_path):
    """Pretend we're the installed .exe in tmp/install, APPDATA in tmp/roaming."""
    install = tmp_path / "install"
    install.mkdir()
    appdata = tmp_path / "roaming"

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(install / "AI_Desktop_Assistant.exe"))
    monkeypatch.setenv("APPDATA", str(appdata))
    return install, appdata


def test_source_run_uses_project_folders():
    assert not paths.is_frozen()
    assert paths.model_path() == paths.PROJECT_ROOT / "models" / MODEL_FILENAME
    assert paths.data_dir() == paths.PROJECT_ROOT / "data"


def test_frozen_model_next_to_exe_and_data_in_appdata(frozen):
    install, appdata = frozen

    assert paths.model_path() == install / "models" / MODEL_FILENAME
    assert paths.database_path() == appdata / APP_NAME / "chat_history.db"


def test_frozen_without_appdata_env_falls_back_to_home(frozen, monkeypatch, tmp_path):
    monkeypatch.delenv("APPDATA")
    monkeypatch.setattr(paths.Path, "home", lambda: tmp_path / "home")

    assert paths.data_dir() == tmp_path / "home" / "AppData" / "Roaming" / APP_NAME


def test_old_database_is_copied_once(frozen):
    install, appdata = frozen
    old = install / "data" / "chat_history.db"
    old.parent.mkdir()
    old.write_bytes(b"old history")

    new = paths.database_path()
    assert new.read_bytes() == b"old history"

    # Later runs never overwrite the new database.
    new.write_bytes(b"newer history")
    paths.database_path()
    assert new.read_bytes() == b"newer history"


def test_no_old_database_nothing_copied(frozen):
    assert not paths.database_path().exists()

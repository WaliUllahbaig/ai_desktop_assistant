"""
Build the Windows app and its installer in one step.

    python build.py              # exe + installer
    python build.py --exe-only   # just the PyInstaller folder

1. PyInstaller builds dist/AI_Desktop_Assistant/ from the .spec file.
2. Inno Setup compiles installer/installer.iss into
   installer/Output/AI_Desktop_Assistant_Setup.exe, with the version
   and model file name taken from core/config.py.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from core.config import APP_VERSION, MODEL_FILENAME

ROOT = Path(__file__).resolve().parent

ISCC_LOCATIONS = [
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))
    / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
]


def run(command):
    print(">", " ".join(str(part) for part in command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True)


def find_iscc() -> Path:
    found = shutil.which("iscc")
    if found:
        return Path(found)
    for path in ISCC_LOCATIONS:
        if path.exists():
            return path
    sys.exit("Inno Setup 6 (ISCC.exe) not found. Install it from https://jrsoftware.org/")


def main():
    exe_only = "--exe-only" in sys.argv

    model = ROOT / "models" / MODEL_FILENAME
    if not exe_only and not model.exists():
        sys.exit(f"{model} is missing. Run: python download_and_test_model.py")

    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "ai_desktop_assistant.spec"])

    if exe_only:
        return

    run([
        find_iscc(),
        f"/DMyAppVersion={APP_VERSION}",
        f"/DModelFile={MODEL_FILENAME}",
        ROOT / "installer" / "installer.iss",
    ])

    print("\nDone:", ROOT / "installer" / "Output" / "AI_Desktop_Assistant_Setup.exe")


if __name__ == "__main__":
    main()

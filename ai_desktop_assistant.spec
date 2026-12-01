# -*- mode: python ; coding: utf-8 -*-
#
# Build with:  python build.py --exe-only
#         (or: pyinstaller ai_desktop_assistant.spec)
#
# Produces dist/AI_Desktop_Assistant/  (a "onedir" build).
# We deliberately do NOT use --onefile: llama-cpp-python's
# compiled backend and the multi-GB GGUF model must NOT be
# re-extracted to a temp folder on every launch, which is what
# onefile mode would do. onedir + an installer (Inno Setup) is
# the correct approach for an app this size.

from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = []

# llama-cpp-python ships a compiled shared library (llama.dll /
# ggml*.dll on Windows) that PyInstaller's import scanner cannot
# discover on its own. collect_all grabs the .dll files, Python
# submodules, and any data files it needs.
#
# markdown loads its extensions ("extra", "tables", ...) by name at
# runtime, so the scanner can't see those imports either.
#
# PySide6 is deliberately NOT listed: PyInstaller's own PySide6 hooks
# bundle just the Qt modules the app imports (QtCore, QtGui,
# QtWidgets) plus the plugins they need. collect_all("PySide6") would
# copy every Qt module (QML, Quick, WebEngine, ...), which made the
# build ~760 MB instead of ~205 MB.
for pkg in ("llama_cpp", "markdown"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

a = Analysis(
    ["app.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

# Leave these DLLs to Windows instead of bundling the copies that
# PyInstaller finds in the conda environment. Bundled copies are
# found BEFORE the Windows ones at runtime, and both were wrong:
#
# - icuuc.dll / icudt*.dll / icuin.dll: Qt6Core imports Windows' own
#   ICU (System32\icuuc.dll, exports like "ucnv_open"). Conda's ICU 73
#   has the same file name but exports "ucnv_open_73", so importing
#   PySide6.QtCore failed with "DLL load failed ... The specified
#   procedure could not be found" and the app exited at startup.
# - ucrtbase.dll / api-ms-win-*.dll (the Universal C Runtime): part of
#   Windows 10/11 and kept current by Windows Update; the conda copy
#   (10.0.22621) is older than what Qt 6.11 needs.
#
# Qt 6 requires Windows 10 or later, which always has both.
def _provided_by_windows(entry):
    name = entry[0].replace("\\", "/").rsplit("/", 1)[-1].lower()
    return (
        name == "ucrtbase.dll"
        or name.startswith("api-ms-win-")
        or (name.startswith("icu") and name.endswith(".dll"))
    )


a.binaries = [entry for entry in a.binaries if not _provided_by_windows(entry)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AI_Desktop_Assistant",
    debug=False,
    strip=False,
    upx=False,
    console=False,   # no console window; set True temporarily if you need to see errors
    icon=None,       # put an .ico path here if you have one, e.g. "assets/app.ico"
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AI_Desktop_Assistant",
)

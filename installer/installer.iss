; Inno Setup script for AI Desktop Assistant.
;
; Build everything with:   python build.py
; (it runs PyInstaller first, then compiles this file and passes
;  the version and model file name from core/config.py)
;
; Output: installer\Output\AI_Desktop_Assistant_Setup.exe
; The model is stored inside setup.exe, so it works offline.

#define MyAppName "AI Desktop Assistant"
#define MyAppExeName "AI_Desktop_Assistant.exe"

; build.py passes these with /D; the defaults are only fallbacks.
#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#ifndef ModelFile
  #define ModelFile "Qwen3-4B-Q4_K_M.gguf"
#endif

[Setup]
; AppId identifies the app for upgrades and uninstall; never change it.
AppId={{B6C9E5B4-7B2E-4C4A-9B23-AI-DESKTOP-01}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppName}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=Output
OutputBaseFilename=AI_Desktop_Assistant_Setup
Compression=lzma2
SolidCompression=yes
LZMAUseSeparateProcess=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Files]
; Everything PyInstaller produced (the .exe and its _internal folder).
Source: "..\dist\AI_Desktop_Assistant\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

; The model, stored inside setup.exe. GGUF weights barely compress,
; so skip compression to save a lot of build time.
Source: "..\models\{#ModelFile}"; DestDir: "{app}\models"; Flags: ignoreversion nocompression

; Chat history is NOT installed here: the app keeps it in
; %APPDATA%\AI Desktop Assistant, which uninstalling leaves alone.

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

; OnlyMage Windows Installer (Inno Setup 6)
; Per-user install (no Admin / UAC required), silent System Tray + Browser auto-startup!

#define MyAppName "OnlyMage"
#ifndef MyAppVersion
  #define MyAppVersion "1.2.0"
#endif
#ifndef Variant
  #define Variant "Lite"
#endif
#define MyAppPublisher "RORYROCKINLAND (Rory Prayana)"
#define MyAppURL "https://github.com/Roryrockinland/OnlyMage"

[Setup]
AppId={{7E8E6E4C-5C41-4A4E-8F7E-9A5D1E4B0C11}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=OnlyMage-Setup-{#MyAppVersion}-{#Variant}-win64
SetupIconFile=..\assets\onlymage.ico
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\assets\onlymage.ico

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut for OnlyMage"; GroupDescription: "Additional icons:"; Flags: checkedonce
Name: "autostart"; Description: "Auto-start OnlyMage on Windows login (lightweight System Tray + Browser idle mode)"; GroupDescription: "Startup:"; Flags: checkedonce

[Files]
Source: "..\dist\OnlyMage\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "wscript.exe"; Parameters: "//B //NoLogo ""{app}\scripts\start_tray.vbs"" --open-browser"; WorkingDir: "{app}"; IconFilename: "{app}\assets\onlymage.ico"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "wscript.exe"; Parameters: "//B //NoLogo ""{app}\scripts\start_tray.vbs"" --open-browser"; WorkingDir: "{app}"; IconFilename: "{app}\assets\onlymage.ico"; Tasks: desktopicon

[Registry]
; Per-user auto-startup (no Admin required, synced with Tray & Doctor UI)
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "OnlyMage"; ValueData: "wscript.exe //B //NoLogo ""{app}\scripts\start_tray.vbs"" --port 8000 --open-browser"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "wscript.exe"; Parameters: "//B //NoLogo ""{app}\scripts\start_tray.vbs"" --port 8000 --open-browser"; Description: "Launch OnlyMage now (System Tray + Browser)"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\workspace\temp"
Type: filesandordirs; Name: "{app}\backend\app\__pycache__"

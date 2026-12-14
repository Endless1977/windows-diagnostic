; Inno Setup-script voor Sierra Diagnostics.
; Bouwen:  ISCC.exe /DAppVersion=2.0.0 packaging\sierra.iss     (na packaging\build.py)
#ifndef AppVersion
  #define AppVersion "2.0.0"
#endif

[Setup]
AppId={{6F1D2B8E-5C0A-4F43-9B52-7A1E3C9D8A21}
AppName=Sierra Diagnostics
AppVersion={#AppVersion}
AppPublisher=Endless1977
AppPublisherURL=https://github.com/Endless1977/windows-diagnostic
AppSupportURL=https://github.com/Endless1977/windows-diagnostic/issues
DefaultDirName={autopf}\Sierra Diagnostics
DefaultGroupName=Sierra Diagnostics
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=SierraDiagnostics-Setup-{#AppVersion}
SetupIconFile=..\build\sierra.ico
UninstallDisplayIcon={app}\SierraDiagnostics.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
CloseApplications=yes

[Languages]
Name: "dutch"; MessagesFile: "compiler:Languages\Dutch.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\SierraDiagnostics.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Sierra Diagnostics"; Filename: "{app}\SierraDiagnostics.exe"
Name: "{autodesktop}\Sierra Diagnostics"; Filename: "{app}\SierraDiagnostics.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\SierraDiagnostics.exe"; Description: "{cm:LaunchProgram,Sierra Diagnostics}"; Flags: nowait postinstall skipifsilent

; Gebruikersgegevens (undo-logboek, back-ups in %LOCALAPPDATA%\SierraDiagnostics) blijven bij verwijderen bewust bestaan.

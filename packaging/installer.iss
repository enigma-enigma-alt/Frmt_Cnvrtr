; Inno Setup script for Frmt Cnvrtr. Built by build.ps1, which passes the version:
;   ISCC.exe /DAppVersion=1.0.0 packaging\installer.iss
; Installs for the current user only (no administrator rights needed) unless the
; person chooses "Install for all users" in the first dialog.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Frmt Cnvrtr"
#define AppExe "FrmtCnvrtr.exe"
#define RepoUrl "https://github.com/enigma-enigma-alt/Frmt_Cnvrtr"

[Setup]
AppId={{6B0E5C1F-8F3B-4F5A-9C77-3D2A5E7F1B42}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppName}
AppPublisherURL={#RepoUrl}
AppSupportURL={#RepoUrl}/issues
AppUpdatesURL={#RepoUrl}/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=FrmtCnvrtr-{#AppVersion}-setup
SetupIconFile=..\src\frmt_cnvrtr\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes
CloseApplications=yes
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "contextmenu"; Description: "Add ""Convert with {#AppName}…"" to the right-click menu for supported files"; GroupDescription: "Explorer:"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\FrmtCnvrtr\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; One right-click entry per supported file type (generated from the app's format list).
#include "..\build\extensions.isi"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

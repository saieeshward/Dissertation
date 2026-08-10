; Inno Setup 6 script for seanc-has.
; Compile:  iscc /DMyAppVersion=1.0.0 installer\seanc-has.iss

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#define MyAppName    "seanc-has"
#define MyAppExeName "seanc-has.exe"

[Setup]
AppId={{7B4A1E62-5C3D-4A9F-9E21-3D8C6F0A4B77}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=Trinity College Dublin, School of Computer Science and Statistics
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=seanc-has-{#MyAppVersion}-windows-x64-setup
SetupIconFile=..\frontend\assets\seanc-has.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Files]
; PyInstaller --onedir output
Source: "..\dist\seanc-has\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; WebView2 Evergreen Bootstrapper, only staged when the runtime is missing
Source: "..\build\MicrosoftEdgeWebview2Setup.exe"; DestDir: "{tmp}"; \
    Flags: deleteafterinstall; Check: not WebView2Installed

[Icons]
Name: "{group}\{#MyAppName}";              Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}";    Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}";        Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{tmp}\MicrosoftEdgeWebview2Setup.exe"; Parameters: "/silent /install"; \
    StatusMsg: "Installing the Microsoft WebView2 runtime (one-off)..."; \
    Check: not WebView2Installed; Flags: waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; \
    Flags: nowait postinstall skipifsilent

[Code]
const
  WV2_CLIENT = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';

function VersionPresent(RootKey: Integer; SubKey: String): Boolean;
var
  Value: String;
begin
  Result := False;
  if RegQueryStringValue(RootKey, SubKey, 'pv', Value) then
    Result := (Value <> '') and (Value <> '0.0.0.0');
end;

function WebView2Installed: Boolean;
begin
  { HKLM32 view of SOFTWARE\Microsoft is the physical WOW6432Node path Microsoft documents. }
  Result := VersionPresent(HKLM32, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + WV2_CLIENT)
         or VersionPresent(HKLM64, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + WV2_CLIENT)
         or VersionPresent(HKCU,   'Software\Microsoft\EdgeUpdate\Clients\' + WV2_CLIENT);
end;

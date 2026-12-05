; Inno Setup 6.3+ script. Run build_windows.bat first (it creates dist\CircuitBridgeMediaConverter).
#define MyAppName "CircuitBridge Media Converter"
#ifndef MyAppVersion
  #define MyAppVersion "7.8.2"
#endif
#define MyAppExe "CircuitBridgeMediaConverter.exe"

[Setup]
AppId={{B7E1C2A4-5D3F-4C8E-9A61-2F0D8E4B7C13}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=CircuitBridge Technologies
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=release
OutputBaseFilename=CircuitBridge_Media_Converter_Setup_v{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
; --- upgrades: same AppId as every earlier build, so a new Setup upgrades in place (settings live in %APPDATA% and are kept)
UsePreviousAppDir=yes
UsePreviousTasks=yes
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#MyAppVersion}
UninstallDisplayIcon={app}\{#MyAppExe}
#ifexist "app.ico"
SetupIconFile=app.ico
#endif

[InstallDelete]
; clear libraries left by the previous build so old and new files never mix
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\CircuitBridgeMediaConverter\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: desktopicon
Name: "{userappdata}\Microsoft\Windows\SendTo\{#MyAppName}"; Filename: "{app}\{#MyAppExe}"; Tasks: sendto

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional icons:"; Flags: unchecked
Name: "sendto"; Description: "Add to the right-click ""Send to"" menu"; GroupDescription: "Additional icons:"
Name: "contextmenu"; Description: "Add ""Convert with CircuitBridge"" to the right-click menu of audio and video files"; GroupDescription: "Additional icons:"; Flags: unchecked

[Run]
Filename: "{app}\{#MyAppExe}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Registry]
; Right-click > Convert with CircuitBridge (one window per file; use Send to for many files at once)
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aif\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aif\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aif\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aiff\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aiff\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aiff\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.amr\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.amr\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.amr\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flv\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flv\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flv\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mts\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mts\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mts\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ts\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ts\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ts\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wmv\shell\CircuitBridgeConvert"; ValueType: string; ValueName: ""; ValueData: "Convert with CircuitBridge"; Tasks: contextmenu; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wmv\shell\CircuitBridgeConvert"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\{#MyAppExe}"; Tasks: contextmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wmv\shell\CircuitBridgeConvert\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExe}"" ""%1"""; Tasks: contextmenu

[Code]
const
  NewKey    = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{B7E1C2A4-5D3F-4C8E-9A61-2F0D8E4B7C13}_is1';
  LegacyKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\CircuitBridge Media Converter_is1';

function QueryAny(const Key, Name: String; var Value: String): Boolean;
begin
  Result := RegQueryStringValue(HKLM64, Key, Name, Value) or RegQueryStringValue(HKCU64, Key, Name, Value)
         or RegQueryStringValue(HKLM32, Key, Name, Value) or RegQueryStringValue(HKCU32, Key, Name, Value);
end;

{ Warn before replacing a newer version with an older one. }
function InitializeSetup(): Boolean;
var
  Old: String;
  OldV, NewV: Int64;
begin
  Result := True;
  if QueryAny(NewKey, 'DisplayVersion', Old) then
    if StrToVersion(Old, OldV) and StrToVersion('{#MyAppVersion}', NewV) then
      if ComparePackedVersion(OldV, NewV) > 0 then
        Result := SuppressibleMsgBox('A newer version (' + Old + ') is already installed.' + #13#10 +
                    'Install the older version {#MyAppVersion} over it?', mbConfirmation, MB_YESNO, IDNO) = IDYES;
end;

{ Builds before 7.1 had no fixed AppId and would otherwise be installed next to this one: remove them first. }
procedure RemoveLegacyInstall;
var
  S: String;
  Code: Integer;
begin
  if QueryAny(LegacyKey, 'UninstallString', S) then
  begin
    S := RemoveQuotes(S);
    if FileExists(S) then
      Exec(S, '/VERYSILENT /NORESTART /SUPPRESSMSGBOXES', '', SW_HIDE, ewWaitUntilTerminated, Code);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then RemoveLegacyInstall;
end;

; Inno Setup script for Clipscript.
; Build:  iscc /DAppVersion=1.0.0 installer\clipscript.iss      (run after PyInstaller, from the project root)
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

[Setup]
; Never change AppId: it is how Windows knows a new setup is an upgrade of the same app.
AppId={{6E2B6A9C-3D41-4B52-9C5E-5A7D1F0B2C84}
AppName=Clipscript
AppVersion={#AppVersion}
AppPublisher=Clipscript
DefaultDirName={autopf}\Clipscript
DefaultGroupName=Clipscript
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=Clipscript-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\Clipscript.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
UsePreviousAppDir=yes
LicenseFile=..\LICENSE

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked
Name: "shellmenu"; Description: "Add ""Transcribe with Clipscript"" to the right-click menu of audio and video files"; GroupDescription: "Explorer:"

[Files]
Source: "..\dist\Clipscript\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Clipscript"; Filename: "{app}\Clipscript.exe"
Name: "{autodesktop}\Clipscript"; Filename: "{app}\Clipscript.exe"; Tasks: desktopicon

[Registry]
; Right-click any audio or video file > Transcribe with Clipscript (Windows 11: under 'Show more options'). Removed again on uninstall.
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.3gp\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.aac\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.avi\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.flac\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4a\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.m4v\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mkv\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mov\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp3\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mp4\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpeg\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.mpg\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.ogg\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.opus\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wav\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.webm\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\Clipscript"; ValueType: string; ValueName: ""; ValueData: "Transcribe with Clipscript"; Flags: uninsdeletekey; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\Clipscript"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Clipscript.exe"""; Tasks: shellmenu
Root: HKA; Subkey: "Software\Classes\SystemFileAssociations\.wma\shell\Clipscript\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Clipscript.exe"" ""%1"""; Tasks: shellmenu

[Run]
; Normal install: offer to start the app.
Filename: "{app}\Clipscript.exe"; Description: "Start Clipscript"; Flags: nowait postinstall skipifsilent
; In-app update (silent): start it again automatically.
Filename: "{app}\Clipscript.exe"; Parameters: "--restarted"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C taskkill /IM Clipscript.exe /F"; Flags: runhidden; RunOnceId: "StopClipscript"

[Code]
// Your transcripts live in Documents and are never touched. Settings and the downloaded speech models are removed only if you say so.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\Clipscript');
    if DirExists(DataDir) and (not UninstallSilent) then
      if MsgBox('Also delete Clipscript settings and the downloaded speech models?' + #13#10 +
                '(Your saved transcripts are kept.)', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
  end;
end;

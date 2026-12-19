; EasyFiles Windows Installer (Inno Setup 6)
; Compile via: python tools\build_installer.py

#ifndef AppVersion
  #define AppVersion "1.6.0"
#endif

[Setup]
AppId={{8F6D5A92-4F5C-4D7E-A7C2-1F9A5C7E8B10}
AppName=EasyFiles
AppVersion={#AppVersion}
AppVerName=EasyFiles {#AppVersion}
AppPublisher=EasyFiles
AppSupportURL=https://github.com/MrArthurP/EasyFiles
DefaultDirName={autopf}\EasyFiles
DefaultGroupName=EasyFiles
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=EasyFiles-Setup-{#AppVersion}
SetupIconFile=..\assets\EF.ico
UninstallDisplayIcon={app}\easyfiles.exe
UninstallDisplayName=EasyFiles {#AppVersion}
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "Iniciar o EasyFiles automaticamente na bandeja do Windows"; GroupDescription: "Inicialização:"; Flags: unchecked

[Files]
Source: "..\dist\easyfiles.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\EasyFiles"; Filename: "{app}\easyfiles.exe"; Parameters: "--show"; WorkingDir: "{app}"; IconFilename: "{app}\easyfiles.exe"
Name: "{group}\{cm:UninstallProgram,EasyFiles}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\EasyFiles"; Filename: "{app}\easyfiles.exe"; Parameters: "--show"; WorkingDir: "{app}"; IconFilename: "{app}\easyfiles.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "EasyFiles"; ValueData: """{app}\easyfiles.exe"" --tray"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\easyfiles.exe"; Parameters: "--show"; WorkingDir: "{app}"; Description: "Abrir o EasyFiles agora"; Flags: nowait postinstall skipifsilent

[Code]
procedure StopRunningEasyFiles();
var
  ResultCode: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM easyfiles.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

function HasWebView2Runtime(): Boolean;
var
  Version: String;
begin
  Result :=
    RegQueryStringValue(HKEY_LOCAL_MACHINE, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) or
    RegQueryStringValue(HKEY_LOCAL_MACHINE, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) or
    RegQueryStringValue(HKEY_CURRENT_USER, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version);
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if (not WizardSilent) and (not HasWebView2Runtime()) then
  begin
    SuppressibleMsgBox(
      'Aviso: o Microsoft Edge WebView2 Runtime não foi detectado neste computador.' + #13#10 +
      'A instalação continuará normalmente, mas o EasyFiles precisa do WebView2 Runtime para abrir a interface.',
      mbInformation,
      MB_OK,
      IDOK
    );
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopRunningEasyFiles();
  Result := '';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    StopRunningEasyFiles();
  end;
end;

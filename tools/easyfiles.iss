; Poppings Windows Installer (Inno Setup 6)
; Compile via: python tools\build_installer.py

#ifndef AppVersion
  #define AppVersion "1.6.5"
#endif

[Setup]
AppId={{8F6D5A92-4F5C-4D7E-A7C2-1F9A5C7E8B10}
AppName=Poppings
AppVersion={#AppVersion}
AppVerName=Poppings {#AppVersion}
AppPublisher=Poppings
AppSupportURL=https://github.com/MrArthurP/Poppings
DefaultDirName={autopf}\Poppings
DefaultGroupName=Poppings
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=Poppings-Setup-{#AppVersion}
SetupIconFile=..\assets\poppings.ico
UninstallDisplayIcon={app}\easyfiles.exe
UninstallDisplayName=Poppings {#AppVersion}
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
Name: "autostart"; Description: "Iniciar o Poppings automaticamente na bandeja do Windows"; GroupDescription: "Inicialização:"; Flags: unchecked

[InstallDelete]
Type: files; Name: "{autodesktop}\EasyFiles.lnk"
Type: files; Name: "{group}\EasyFiles.lnk"
Type: files; Name: "{group}\{cm:UninstallProgram,EasyFiles}.lnk"
Type: files; Name: "{autostartup}\EasyFiles.lnk"

[Files]
Source: "..\dist\easyfiles.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Poppings"; Filename: "{app}\easyfiles.exe"; Parameters: "--show"; WorkingDir: "{app}"; IconFilename: "{app}\easyfiles.exe"
Name: "{group}\{cm:UninstallProgram,Poppings}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Poppings"; Filename: "{app}\easyfiles.exe"; Parameters: "--show"; WorkingDir: "{app}"; IconFilename: "{app}\easyfiles.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "EasyFiles"; Flags: deletevalue
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Poppings"; ValueData: """{app}\easyfiles.exe"" --tray"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\easyfiles.exe"; Parameters: "--show"; WorkingDir: "{app}"; Description: "Abrir o Poppings agora"; Flags: nowait postinstall skipifsilent

[Code]
procedure StopRunningPoppings();
var
  ResultCode: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /T /IM easyfiles.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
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
      'A instalação continuará normalmente, mas o Poppings precisa do WebView2 Runtime para abrir a interface.',
      mbInformation,
      MB_OK,
      IDOK
    );
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopRunningPoppings();
  Result := '';
end;

procedure RefreshIconCache();
var
  ResultCode: Integer;
begin
  Exec(ExpandConstant('{sys}\ie4uinit.exe'), '-show', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    RefreshIconCache();
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    StopRunningPoppings();
  end;
end;

; JarvisXD by Breakfast Studio
#define MyAppName "JarvisXD"
#define MyAppPublisher "Breakfast Studio"
#define MyAppVersion "1.0.0"
#define MyAppExeName "JarvisXD.exe"

[Setup]
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\Breakfast Studio\JarvisXD
DefaultGroupName=JarvisXD
OutputDir=dist_setup
OutputBaseFilename=JarvisXDSetup
SetupIconFile=jarvisxd.ico
PrivilegesRequired=admin
Compression=lzma
SolidCompression=yes

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut"; Flags: unchecked
Name: "installwebview2"; Description: "Verify & Install Microsoft Edge WebView2 Runtime (Skipped automatically if already installed)"; Flags: checkedonce
Name: "installchrome"; Description: "Verify & Install Google Chrome if not found on this PC"; Flags: checkedonce

[Files]
Source: "dist\JarvisXD.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "logo.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "jarvisxd.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\JarvisXD"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall JarvisXD"; Filename: "{uninstallexe}"
Name: "{autodesktop}\JarvisXD"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch JarvisXD"; Flags: nowait postinstall skipifsilent

[Code]
const
  WebView2MachineKey = 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  WebView2UserKey = 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  WebView2InstallerUrl = 'https://go.microsoft.com/fwlink/p/?LinkId=2124703';

function WebView2Installed: Boolean;
var
  Version: String;
begin
  Result := False;
  if RegQueryStringValue(HKLM, WebView2MachineKey, 'pv', Version) and (Version <> '') then
    Result := True;
  if not Result then
    Result := RegQueryStringValue(HKCU, WebView2UserKey, 'pv', Version) and (Version <> '');
end;

function ChromeInstalled: Boolean;
begin
  Result := FileExists(ExpandConstant('{pf32}\Google\Chrome\Application\chrome.exe')) or
            FileExists(ExpandConstant('{pf64}\Google\Chrome\Application\chrome.exe'));
end;

procedure InstallWebView2;
var
  InstallerPath: String;
  ResultCode: Integer;
begin
  if WebView2Installed then Exit;
  InstallerPath := ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe');
  if DownloadTemporaryFile(WebView2InstallerUrl, InstallerPath, 'Downloading Microsoft Edge WebView2 Runtime...', nil) then
    Exec(InstallerPath, '/silent /install', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure InstallChrome;
var
  ResultCode: Integer;
begin
  if ChromeInstalled then Exit;
  Exec(ExpandConstant('{sys}\cmd.exe'),
       '/C winget install --id Google.Chrome -e --silent --accept-source-agreements --accept-package-agreements',
       '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    if WizardIsTaskSelected('installwebview2') then InstallWebView2;
    if WizardIsTaskSelected('installchrome') then InstallChrome;
  end;
end;

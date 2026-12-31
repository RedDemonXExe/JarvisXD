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
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""if (-not (Test-Path 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}')) { Invoke-WebRequest 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $env:TEMP\wv2.exe; Start-Process $env:TEMP\wv2.exe -ArgumentList '/silent /install' -Wait }"""; Tasks: installwebview2; Flags: runhidden waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""if (-not (Get-Command chrome -ErrorAction SilentlyContinue) -and -not (Test-Path 'C:\Program Files\Google\Chrome\Application\chrome.exe')) { winget install --id Google.Chrome -e --silent --accept-source-agreements --accept-package-agreements }"""; Tasks: installchrome; Flags: runhidden waituntilterminated

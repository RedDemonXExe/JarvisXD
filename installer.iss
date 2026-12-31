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

[Files]
Source: "dist\JarvisXD.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "logo.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "jarvisxd.ico"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\JarvisXD"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\JarvisXD"; Filename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch JarvisXD"; Flags: nowait postinstall skipifsilent

[Setup]
AppId={{80E6FB33-A80D-4CED-8817-20E74E8AB682}
AppName=DataScope
AppVersion={#AppVersion}
AppPublisher=DataScope contributors
AppPublisherURL=https://github.com/Anomerus/DataScope
AppSupportURL=https://github.com/Anomerus/DataScope/issues
AppUpdatesURL=https://github.com/Anomerus/DataScope/releases
VersionInfoVersion={#AppVersion}.0
DefaultDirName={localappdata}\Programs\DataScope
DefaultGroupName=DataScope
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.22000
AppMutex=Local\DataScopeStudio
SetupIconFile=..\build\DataScope.ico
UninstallDisplayIcon={app}\DataScope.exe
WizardStyle=modern
Compression=lzma2/fast
SolidCompression=yes
CloseApplications=no
RestartApplications=no
ChangesEnvironment=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\DataScope"; Filename: "{app}\DataScope.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\DataScope"; Filename: "{app}\DataScope.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\DataScope.exe"; Description: "Open DataScope"; Flags: nowait postinstall skipifsilent

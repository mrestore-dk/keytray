; Installationsprogram til KeyTray (Inno Setup 6). Bygges af GitHub Actions:
;   iscc /DMyAppVersion=1.9.0 installer\KeyTray.iss
; Installerer for den aktuelle bruger uden administratorrettigheder.

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif

[Setup]
; AppId må aldrig ændres, ellers kan Windows ikke se, at det er samme program
AppId={{943DBAF2-5C6D-4168-961F-351DF62A0669}
AppName=KeyTray
AppVersion={#MyAppVersion}
AppVerName=KeyTray {#MyAppVersion}
AppPublisher=mrestore
AppPublisherURL=https://github.com/mrestore-dk/keytray
AppSupportURL=https://github.com/mrestore-dk/keytray/issues
AppUpdatesURL=https://github.com/mrestore-dk/keytray/releases
AppComments=Battery, profiles and polling rate for the Keychron G6 HE. Not affiliated with Keychron.
DefaultDirName={localappdata}\Programs\KeyTray
DisableDirPage=auto
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=KeyTray-Setup
SetupIconFile=..\assets\keytray.ico
UninstallDisplayIcon={app}\KeyTray.exe
UninstallDisplayName=KeyTray
LicenseFile=..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
RestartApplications=no
VersionInfoVersion={#MyAppVersion}
VersionInfoCompany=mrestore
VersionInfoDescription=KeyTray installer
ShowLanguageDialog=auto

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "danish"; MessagesFile: "compiler:Languages\Danish.isl"

[CustomMessages]
english.AutoStart=Start KeyTray with Windows
danish.AutoStart=Start KeyTray med Windows

[Tasks]
Name: "autostart"; Description: "{cm:AutoStart}"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\KeyTray\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion

[InstallDelete]
; fjern gamle filer fra en tidligere version, før de nye lægges ind
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\KeyTray"; Filename: "{app}\KeyTray.exe"
Name: "{autodesktop}\KeyTray"; Filename: "{app}\KeyTray.exe"; Tasks: desktopicon

[Registry]
; samme værdi, som KeyTray selv bruger til "Start med Windows". Røres ikke ved opdateringer i baggrunden,
; så et valg, du har ændret i KeyTray, bliver ved med at gælde.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "KeyTray"; ValueData: """{app}\KeyTray.exe"""; Tasks: autostart; Flags: uninsdeletevalue; Check: not WizardSilent

[Run]
; startes også efter en opdatering i baggrunden (/VERYSILENT), så KeyTray kører igen bagefter
Filename: "{app}\KeyTray.exe"; Description: "{cm:LaunchProgram,KeyTray}"; Flags: nowait postinstall

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM KeyTray.exe /F"; Flags: runhidden; RunOnceId: "StopKeyTray"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  { Indstillinger og statistik i %APPDATA%\KeyTray bliver liggende, så de er der, hvis du installerer igen }
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'KeyTray');
end;

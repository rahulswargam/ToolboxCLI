#define AppName "Rahul's Toolbox"
#define AppVersion "3.4.5"
; A per-version icon filename makes Windows load the new logo instead of a cached one.
#define IconName "toolbox-brand-" + AppVersion + ".ico"

[Setup]
#ifdef VerificationBuild
AppId={{89FD19D0-5CEF-4FEA-936C-6C9558B178D1}
#else
AppId={{FF4C995E-C2D7-40D8-AEEA-3E239EBB2F71}
#endif
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} - {#AppVersion}
UninstallDisplayName={#AppName} - {#AppVersion}
AppPublisher=Rahul Swargam
DefaultDirName={localappdata}\Programs\RahulsToolbox
#ifdef VerificationBuild
DefaultGroupName=RahulsToolbox Verification
#else
DefaultGroupName={#AppName}
#endif
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
WizardStyle=modern
WizardImageFile=..\assets\wizard.bmp
WizardSmallImageFile=..\assets\wizard-small.bmp
WizardImageStretch=yes
SetupIconFile=..\assets\toolbox.ico
UninstallDisplayIcon={app}\{#IconName}
#ifdef VerificationBuild
OutputDir=..\artifacts\installer-verification-3.4.5
#else
OutputDir=..\release
#endif
OutputBaseFilename=RahulsToolbox-3.4.5-Setup
Compression=lzma2/fast
SolidCompression=yes
LicenseFile=..\THIRD_PARTY_NOTICES.md
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[InstallDelete]
Type: files; Name: "{app}\toolbox-brand*.ico"

[Files]
Source: "..\dist\RahulsToolbox\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\toolbox.ico"; DestDir: "{app}"; DestName: "{#IconName}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\RahulsToolbox.exe"; IconFilename: "{app}\{#IconName}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\RahulsToolbox.exe"; IconFilename: "{app}\{#IconName}"; Tasks: desktopicon

[Run]
; Refresh the Windows icon cache so shortcuts show the current logo.
Filename: "{sys}\ie4uinit.exe"; Parameters: "-show"; Flags: runhidden nowait skipifdoesntexist
Filename: "{app}\RahulsToolbox.exe"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent

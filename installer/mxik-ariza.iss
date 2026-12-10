; Inno Setup script: builds MXIK-ariza-setup.exe from the PyInstaller folder.
; Installs for the current user only, so no administrator rights are needed.
#define AppName "MXIK ariza"
#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif

[Setup]
AppId={{6B0E3B52-7C1D-4E1B-9A55-2C1E0F5B7A11}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=BAYAN MEDICAL
DefaultDirName={localappdata}\Programs\MXIK ariza
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=MXIK-ariza-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=mxik-ariza.ico
UninstallDisplayIcon={app}\MXIK-ariza.exe
UninstallDisplayName={#AppName}
CloseApplications=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Ish stolida yorliq yaratish"; GroupDescription: "Qo'shimcha:"

[Files]
Source: "..\dist\MXIK-ariza\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\MXIK-ariza.exe"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\MXIK-ariza.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MXIK-ariza.exe"; Description: "{#AppName} dasturini ishga tushirish"; Flags: nowait postinstall skipifsilent

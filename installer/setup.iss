#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif

[Setup]
AppId={{6D20A1E4-7A11-4F31-9B18-2468ACE13579}
AppName=GeoLab
AppVersion={#AppVersion}
AppPublisher=Benchline Software
AppPublisherURL=https://benchlinelabs.github.io/
DefaultDirName={localappdata}\Programs\GeoLab
DefaultGroupName=GeoLab
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=GeoLab-Setup-{#AppVersion}
SetupIconFile=..\geolab\static\assets\geolab_app.ico
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el Escritorio"; GroupDescription: "Accesos directos:"

[Files]
Source: "..\dist\GeoLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\GeoLab"; Filename: "{app}\GeoLab.exe"; IconFilename: "{app}\GeoLab.exe"
Name: "{autodesktop}\GeoLab"; Filename: "{app}\GeoLab.exe"; IconFilename: "{app}\GeoLab.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\GeoLab.exe"; Description: "Ejecutar GeoLab v{#AppVersion}"; Flags: nowait postinstall skipifsilent

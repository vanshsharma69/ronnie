[Setup]
AppName=Ronnie
AppVersion=0.3.0
DefaultDirName={localappdata}\Programs\Ronnie
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=RonnieSetup
SetupIconFile=..\assets\character\ronnie.ico
Compression=lzma2
[Files]
Source: "..\dist\Ronnie\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
[Icons]
Name: "{userdesktop}\Ronnie"; Filename: "{app}\Ronnie.exe"
Name: "{userprograms}\Ronnie"; Filename: "{app}\Ronnie.exe"

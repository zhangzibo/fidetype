; Inno Setup script for the Fidetype Windows installer (per user, no admin rights).
;
; Do not compile this file by hand. Run tools\installer\build_windows.ps1: it builds the payload folder
; (embeddable Python + Fidetype + numpy) and calls ISCC with the defines below.
;
;   /DAppVersion=0.1.0          package version (from src\fidetype\__init__.py)
;   /DPayloadDir=<folder>       the payload: bin\, runtime\, LICENSE.txt, THIRD-PARTY-NOTICES.txt
;   /DOutputDir=<folder>        where the setup .exe goes
;   /DRepoDir=<folder>          the repository root (for LICENSE)
;
; Inno Setup is free software (Inno Setup License, https://jrsoftware.org/files/is/license.txt).

#ifndef AppVersion
  #error AppVersion is not defined. Run tools\installer\build_windows.ps1.
#endif

[Setup]
; The AppId identifies the installation for upgrades and the uninstaller. Never change it.
AppId={{7C87686E-2A8A-42BE-B564-D77AAAC8B825}
AppName=Fidetype
AppVersion={#AppVersion}
AppVerName=Fidetype {#AppVersion} (beta, unsigned)
AppPublisher=Fidetype contributors
AppPublisherURL=https://github.com/zhangzibo/fidetype
AppSupportURL=https://github.com/zhangzibo/fidetype/issues
AppUpdatesURL=https://github.com/zhangzibo/fidetype/blob/main/docs/install-windows.md
; Per user: {autopf} is %LOCALAPPDATA%\Programs when the installer runs without admin rights.
PrivilegesRequired=lowest
DefaultDirName={autopf}\Fidetype
DefaultGroupName=Fidetype
DisableProgramGroupPage=yes
LicenseFile={#RepoDir}\LICENSE
OutputDir={#OutputDir}
OutputBaseFilename=fidetype-{#AppVersion}-windows-x64-setup
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; The installer adds bin\ to the user PATH and removes it again at uninstall.
ChangesEnvironment=yes
UninstallDisplayName=Fidetype {#AppVersion}
WizardStyle=modern
; Fixed file times in the installer, so that two builds of the same payload differ less.
TimeStampsInUTC=yes
TouchDate=2026-01-01
TouchTime=00:00:00

[Tasks]
Name: "addtopath"; Description: "Add the fidetype command to PATH (for your user account only)"

[InstallDelete]
; An install over an older version: remove the old runtime and launchers first, so that no stale package files stay.
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\bin"

[Files]
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion touch

[Icons]
Name: "{group}\Fidetype typing page (demo)"; Filename: "{app}\runtime\python.exe"; Parameters: "-m fidetype ui"; \
  WorkingDir: "{userdocs}"; Comment: "Opens the Fidetype typing page in your browser with made-up decoder output. Close this window to stop it."
Name: "{group}\Fidetype command prompt"; Filename: "{cmd}"; Parameters: "/k ""{app}\bin\fidetype-prompt.cmd"""; \
  WorkingDir: "{userdocs}"; Comment: "A command prompt where the fidetype command works."
Name: "{group}\Fidetype on Windows (help)"; Filename: "https://github.com/zhangzibo/fidetype/blob/main/docs/install-windows.md"
Name: "{group}\Uninstall Fidetype"; Filename: "{uninstallexe}"

[UninstallDelete]
; Files that Python writes at run time (for example __pycache__) in the folders that the installer owns.
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\bin"
Type: dirifempty; Name: "{app}"

[Code]
const
  EnvKey = 'Environment';

function BinDir(): String;
begin
  Result := ExpandConstant('{app}\bin');
end;

{ True if Dir is one entry of the ';'-separated list Path (not case-sensitive). }
function PathHasEntry(Path, Dir: String): Boolean;
begin
  Result := Pos(';' + Uppercase(Dir) + ';', ';' + Uppercase(Path) + ';') > 0;
end;

procedure AddBinToUserPath();
var
  Path: String;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', Path) then
    Path := '';
  if PathHasEntry(Path, BinDir()) then
    exit;
  if Path = '' then
    Path := BinDir()
  else if Copy(Path, Length(Path), 1) = ';' then
    Path := Path + BinDir() + ';'
  else
    Path := Path + ';' + BinDir();
  RegWriteExpandStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', Path);
end;

{ Removes every entry that is exactly BinDir (not case-sensitive). Keeps all other entries (also empty ones)
  and their order, so the rest of the user PATH does not change. }
procedure RemoveBinFromUserPath();
var
  Path, Rest, Entry, NewPath: String;
  P: Integer;
  First: Boolean;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', Path) then
    exit;
  if not PathHasEntry(Path, BinDir()) then
    exit;
  NewPath := '';
  First := True;
  Rest := Path + ';';
  while Length(Rest) > 0 do
  begin
    P := Pos(';', Rest);
    Entry := Copy(Rest, 1, P - 1);
    Rest := Copy(Rest, P + 1, Length(Rest));
    if CompareText(Entry, BinDir()) <> 0 then
    begin
      if First then
        NewPath := Entry
      else
        NewPath := NewPath + ';' + Entry;
      First := False;
    end;
  end;
  if NewPath = '' then
    RegDeleteValue(HKEY_CURRENT_USER, EnvKey, 'Path')
  else
    RegWriteExpandStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', NewPath);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('addtopath') then
    AddBinToUserPath();
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    RemoveBinFromUserPath();
end;

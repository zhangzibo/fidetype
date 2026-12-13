; Inno Setup script for the Fidetype Windows installer (per user, no admin rights).
;
; Do not compile this file by hand. Run tools\installer\build_windows.ps1: it builds the payload folder
; (embeddable Python + Fidetype + numpy) and calls ISCC with the defines below.
;
;   /DAppVersion=0.1.0          package version (from src\fidetype\__init__.py)
;   /DFileVersion=0.1.0.0       the same version as four numbers, for the .exe version resource
;   /DPayloadDir=<folder>       the payload: bin\, runtime\, LICENSE.txt, THIRD-PARTY-NOTICES.txt
;   /DOutputDir=<folder>        where the setup .exe goes
;   /DRepoDir=<folder>          the clean source export (for LICENSE)
;   /DMarkerName=<name>         the install marker file in the payload root (default fidetype-install.marker)
;
; Inno Setup is free software (Inno Setup License, https://jrsoftware.org/files/is/license.txt).

#ifndef AppVersion
  #error AppVersion is not defined. Run tools\installer\build_windows.ps1.
#endif
#ifndef FileVersion
  #error FileVersion is not defined. Run tools\installer\build_windows.ps1.
#endif
#ifndef MarkerName
  #define MarkerName "fidetype-install.marker"
#endif
; The installer records the state of the user PATH before it adds bin\ in this file (see [Code]).
#define PathStateFile "fidetype-path-state.txt"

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
; The version resource of the setup .exe (Windows file properties, Details tab). Code signing services check
; that these fields name the product and its version. All versions come from src\fidetype\__init__.py.
VersionInfoProductName=Fidetype
VersionInfoCompany=Fidetype contributors
VersionInfoDescription=Fidetype {#AppVersion} setup (Windows x64, per user)
VersionInfoCopyright=Copyright (c) Fidetype contributors. Licensed under Apache-2.0
VersionInfoVersion={#FileVersion}
VersionInfoProductVersion={#FileVersion}
VersionInfoTextVersion={#AppVersion}
VersionInfoProductTextVersion={#AppVersion}
; Per user: {autopf} is %LOCALAPPDATA%\Programs when the installer runs without admin rights.
PrivilegesRequired=lowest
DefaultDirName={autopf}\Fidetype
; An install over an earlier install uses the same folder and does not show the folder page.
UsePreviousAppDir=yes
DisableDirPage=auto
DefaultGroupName=Fidetype
DisableProgramGroupPage=yes
AllowNoIcons=yes
LicenseFile={#RepoDir}\LICENSE
SourceDir={#RepoDir}\tools\installer
OutputDir={#OutputDir}
#ifdef PrivateModelDir
OutputBaseFilename=fidetype-{#AppVersion}-windows-x64-setup-local-kt-semg-lda
UsePreviousSetupType=no
#else
OutputBaseFilename=fidetype-{#AppVersion}-windows-x64-setup
#endif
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

[Types]
Name: "base"; Description: "Base installation"
Name: "custom"; Description: "Custom installation"; Flags: iscustom

[Components]
#ifdef PrivateModelDir
Name: "ktsemg"; Description: "KT-sEMG forearm typing model and guard (one typist, requires key onset times)"
#endif
Name: "base"; Description: "Fidetype runtime and demos"; Types: base custom; Flags: fixed
Name: "lsl"; Description: "Lab Streaming Layer device connection"
Name: "websocket"; Description: "WebSocket device connection (NeuralTextStream)"
Name: "signal"; Description: "Accelerated EEG and EMG signal filters (SciPy)"

[Tasks]
Name: "addtopath"; Description: "Add the fidetype command to PATH (for your user account only)"

[InstallDelete]
; An install over an earlier Fidetype install: remove the old runtime and launchers first, so that no stale package
; files stay. IsEarlierFidetypeInstall is True only if the folder has the marker file (or is the folder of the
; registered earlier install). PrepareToInstall refuses any other folder that is not empty.
Type: filesandordirs; Name: "{app}\runtime"; Check: IsEarlierFidetypeInstall
Type: files; Name: "{app}\bin\fidetype.cmd"; Check: IsEarlierFidetypeInstall
Type: files; Name: "{app}\bin\fidetype-collector.cmd"; Check: IsEarlierFidetypeInstall
Type: files; Name: "{app}\bin\nts-conform.cmd"; Check: IsEarlierFidetypeInstall
Type: files; Name: "{app}\bin\fidetype-prompt.cmd"; Check: IsEarlierFidetypeInstall
Type: files; Name: "{app}\models\kt-semg-lda\kt-semg-lda.model.json"; Check: WithdrawKt
Type: files; Name: "{app}\models\kt-semg-lda\kt-semg-lda.weights.json"; Check: WithdrawKt
Type: files; Name: "{app}\models\kt-semg-lda\kt-semg-lda.guard.json"; Check: WithdrawKt
Type: files; Name: "{app}\models\kt-semg-lda\NOTICE.txt"; Check: WithdrawKt
Type: files; Name: "{app}\models\kt-semg-lda\Local model guide.txt"; Check: WithdrawKt
Type: files; Name: "{app}\check_local_model.py"; Check: WithdrawKt
Type: files; Name: "{code:PreviousKtGroup}\Fidetype local model check.lnk"; Check: WithdrawKtShortcut
Type: dirifempty; Name: "{app}\models\kt-semg-lda"; Check: WithdrawKt
Type: dirifempty; Name: "{app}\models"; Check: WithdrawKt

[Files]
#if defined(PrivateModelDir)
Source: "check_local_model.py"; DestDir: "{app}"; Components: ktsemg; Flags: ignoreversion touch
Source: "local-model.md"; DestDir: "{app}\models\kt-semg-lda"; DestName: "Local model guide.txt"; Components: ktsemg; Flags: ignoreversion touch
#endif
#ifdef PrivateModelDir
Source: "{#PrivateModelDir}\kt-semg-lda.model.json"; DestDir: "{app}\models\kt-semg-lda"; Components: ktsemg; Flags: ignoreversion touch
Source: "{#PrivateModelDir}\kt-semg-lda.weights.json"; DestDir: "{app}\models\kt-semg-lda"; Components: ktsemg; Flags: ignoreversion touch
Source: "{#PrivateModelDir}\kt-semg-lda.guard.json"; DestDir: "{app}\models\kt-semg-lda"; Components: ktsemg; Flags: ignoreversion touch
Source: "{#PrivateModelDir}\NOTICE.txt"; DestDir: "{app}\models\kt-semg-lda"; Components: ktsemg; Flags: ignoreversion touch
#endif
Source: "{#WheelDir}\lsl\*"; DestDir: "{app}\runtime\Lib\site-packages"; Components: lsl; Flags: recursesubdirs ignoreversion touch
Source: "{#WheelDir}\websocket\websockets\*"; DestDir: "{app}\runtime\Lib\site-packages\websockets"; Components: websocket; Flags: recursesubdirs ignoreversion touch
Source: "{#WheelDir}\websocket\websockets-17.4.dist-info\*"; DestDir: "{app}\runtime\Lib\site-packages\websockets-17.4.dist-info"; Components: websocket; Flags: recursesubdirs ignoreversion touch
Source: "{#WheelDir}\signal\scipy\*"; DestDir: "{app}\runtime\Lib\site-packages\scipy"; Components: signal; Flags: recursesubdirs ignoreversion touch
Source: "{#WheelDir}\signal\scipy.libs\*"; DestDir: "{app}\runtime\Lib\site-packages\scipy.libs"; Components: signal; Flags: recursesubdirs ignoreversion touch
Source: "{#WheelDir}\signal\scipy-1.18.1.dist-info\*"; DestDir: "{app}\runtime\Lib\site-packages\scipy-1.18.1.dist-info"; Components: signal; Flags: recursesubdirs ignoreversion touch
Source: "{#PayloadDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion touch
Source: "{#RepoDir}\tools\installer\collector_demo.py"; DestDir: "{app}\collector-demo"; Flags: ignoreversion touch
Source: "{#RepoDir}\examples\collector\collector.toml"; DestDir: "{app}\collector-demo\examples\collector"; Flags: ignoreversion touch
Source: "{#RepoDir}\examples\collector\trust-example.json"; DestDir: "{app}\collector-demo\examples\collector"; Flags: ignoreversion touch
Source: "{#RepoDir}\spec\conformance\fep-0001\f01-segments.jsonl"; DestDir: "{app}\collector-demo\spec\conformance\fep-0001"; Flags: ignoreversion touch

[Icons]
#ifdef PrivateModelDir
Name: "{group}\Fidetype local model check"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-I -B ""{app}\check_local_model.py"""; WorkingDir: "{app}"; Components: ktsemg; Comment: "Check the installed KT-sEMG model and guard."
#endif
; -I (isolated mode): Python ignores PYTHONPATH, PYTHONHOME and the user site folder.
Name: "{group}\Fidetype typing page (demo)"; Filename: "{app}\runtime\python.exe"; Parameters: "-I -m fidetype ui"; \
  WorkingDir: "{userdocs}"; Comment: "Opens the Fidetype typing page in your browser with made-up decoder output. Close this window to stop it."
Name: "{group}\Fidetype collector (demo)"; Filename: "{app}\runtime\python.exe"; Parameters: "-I ""{app}\collector-demo\collector_demo.py"""; \
  WorkingDir: "{userdocs}"; Comment: "Reads one synthetic stream, saves its decisions and stops."
Name: "{group}\Fidetype command prompt"; Filename: "{cmd}"; Parameters: "/k ""{app}\bin\fidetype-prompt.cmd"""; \
  WorkingDir: "{userdocs}"; Comment: "A command prompt where the fidetype command works."
Name: "{group}\Fidetype on Windows (help)"; Filename: "https://github.com/zhangzibo/fidetype/blob/main/docs/install-windows.md"
Name: "{group}\Uninstall Fidetype"; Filename: "{uninstallexe}"

[UninstallDelete]
; Files that Python writes at run time (for example __pycache__) in runtime\. The installer installs only into a
; new or empty folder or into an earlier Fidetype install (see PrepareToInstall), so runtime\ belongs to Fidetype.
; The launchers in bin\ are [Files] entries: the uninstaller removes exactly these files, and bin\ only if it is empty.
Type: filesandordirs; Name: "{app}\runtime"
Type: files; Name: "{app}\{#PathStateFile}"
Type: dirifempty; Name: "{app}\bin"
Type: dirifempty; Name: "{app}"

[Code]
const
  EnvKey = 'Environment';
  UninstKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{7C87686E-2A8A-42BE-B564-D77AAAC8B825}_is1';

var
  EarlierInstall: Boolean;
  RemoveKt: Boolean;
  HadKt: Boolean;
  OldKtGroup: String;

function WithdrawKt(): Boolean;
begin
  Result := RemoveKt;
end;

function PreviousKtGroup(Param: String): String;
begin
  Result := OldKtGroup;
end;

function SelectedKtGroup(): String;
begin
  Result := '';
#if defined(PrivateModelDir)
  if WizardIsComponentSelected('ktsemg') and not WizardNoIcons then
    Result := ExpandConstant('{group}');
#endif
end;

function WithdrawKtShortcut(): Boolean;
var
  Link: String;
  Shell, Shortcut: Variant;
begin
  Result := False;
  if not HadKt or (OldKtGroup = '') or (CompareText(OldKtGroup, SelectedKtGroup()) = 0) then exit;
  Link := AddBackslash(OldKtGroup) + 'Fidetype local model check.lnk';
  if not FileExists(Link) then exit;
  Shell := CreateOleObject('WScript.Shell');
  Shortcut := Shell.CreateShortcut(Link);
  Result := (CompareText(Shortcut.TargetPath, ExpandConstant('{app}\runtime\pythonw.exe')) = 0) and
    (CompareText(Shortcut.Arguments, ExpandConstant('-I -B "{app}\check_local_model.py"')) = 0);
end;

procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'KtShortcutGroup', SelectedKtGroup());
end;

function IsReparseDir(Dir: String): Boolean;
var
  Rec: TFindRec;
begin
  Result := FindFirst(Dir, Rec);
  if Result then
  begin
    Result := (Rec.Attributes and $400) <> 0;
    FindClose(Rec);
  end;
end;

function BinDir(): String;
begin
  Result := ExpandConstant('{app}\bin');
end;

function PathStateFile(): String;
begin
  Result := ExpandConstant('{app}\{#PathStateFile}');
end;

{ The install folder of the registered earlier install of Fidetype for this user, or '' if there is none. }
function EarlierAppDir(): String;
begin
  if not RegQueryStringValue(HKEY_CURRENT_USER, UninstKey, 'Inno Setup: App Path', Result) then
    Result := '';
end;

function SameDir(A, B: String): Boolean;
begin
  Result := CompareText(RemoveBackslashUnlessRoot(ExpandFileName(A)), RemoveBackslashUnlessRoot(ExpandFileName(B))) = 0;
end;

{ True if Dir is a Fidetype install: it has the marker file, or it is the folder of the registered earlier
  install and has bin\fidetype.cmd (the first beta had no marker file). }
function IsFidetypeFolder(Dir: String): Boolean;
var
  Earlier: String;
begin
  Result := FileExists(AddBackslash(Dir) + '{#MarkerName}');
  if not Result then
  begin
    Earlier := EarlierAppDir();
    Result := (Earlier <> '') and SameDir(Earlier, Dir) and FileExists(AddBackslash(Dir) + 'bin\fidetype.cmd');
  end;
end;

function DirIsEmpty(Dir: String): Boolean;
var
  FindRec: TFindRec;
begin
  Result := True;
  if FindFirst(AddBackslash(Dir) + '*', FindRec) then
  try
    repeat
      if (FindRec.Name <> '.') and (FindRec.Name <> '..') then
      begin
        Result := False;
        break;
      end;
    until not FindNext(FindRec);
  finally
    FindClose(FindRec);
  end;
end;

{ '' if Setup can install into Dir, else the reason why not. }
function FolderProblem(Dir: String): String;
var
  Earlier: String;
begin
  Result := '';
  Earlier := EarlierAppDir();
  if (Earlier <> '') and (not SameDir(Earlier, Dir)) and DirExists(Earlier) then
  begin
    Result := 'Fidetype is already installed in ' + Earlier + '. Install it into the same folder, or uninstall Fidetype first.';
    exit;
  end;
  if DirExists(Dir) and (not IsFidetypeFolder(Dir)) and (not DirIsEmpty(Dir)) then
    Result := 'The folder ' + Dir + ' is not empty and is not a Fidetype install. Select a new or empty folder, for example ' + AddBackslash(Dir) + 'Fidetype.';
end;

function IsEarlierFidetypeInstall(): Boolean;
begin
  Result := EarlierInstall;
end;

{ True if Dir is one entry of the ';'-separated list Path (not case-sensitive). }
function PathHasEntry(Path, Dir: String): Boolean;
begin
  Result := Pos(';' + Uppercase(Dir) + ';', ';' + Uppercase(Path) + ';') > 0;
end;

{ Reads the user PATH. Exists is False if there is no value. Returns False if the value exists but is not a string
  (REG_SZ or REG_EXPAND_SZ): then Setup does not change it. }
function ReadUserPath(var Path: String; var Exists: Boolean): Boolean;
begin
  Path := '';
  Exists := RegValueExists(HKEY_CURRENT_USER, EnvKey, 'Path');
  Result := (not Exists) or RegQueryStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', Path);
  if not Result then
    Log('The user PATH is not of type REG_SZ or REG_EXPAND_SZ. Setup does not change it.');
end;

{ Writes an existing user PATH. RegWriteStringValue keeps the type of an existing value (REG_SZ stays REG_SZ,
  REG_EXPAND_SZ stays REG_EXPAND_SZ). }
procedure WriteExistingUserPath(Path: String);
begin
  RegWriteStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', Path);
end;

procedure AddBinToUserPath();
var
  Path, State: String;
  Previous: AnsiString;
  Exists: Boolean;
begin
  if not ReadUserPath(Path, Exists) then
    exit;
  if PathHasEntry(Path, BinDir()) then
  begin
    { Setup did not add this entry. Preserve an existing ownership record on upgrade. }
    if not FileExists(PathStateFile()) then
      if not SaveStringToFile(PathStateFile(), 'off', False) then
        RaiseException('Cannot record that the existing PATH entry is unmanaged.');
    exit;
  end;
  { Record the state before the first change, for the uninstaller. An install over an earlier install keeps it. }
  if (not LoadStringFromFile(PathStateFile(), Previous)) or (Previous = 'off') then
  begin
    if not Exists then
      State := 'missing'
    else if Path = '' then
      State := 'empty'
    else
      State := 'set';
    if not SaveStringToFile(PathStateFile(), State, False) then
      RaiseException('Cannot record the original user PATH state.');
  end;
  if not Exists then
  begin
    { No user PATH yet: create it with the type that Windows uses for it. }
    RegWriteExpandStringValue(HKEY_CURRENT_USER, EnvKey, 'Path', BinDir());
    exit;
  end;
  if Path = '' then
    Path := BinDir()
  else if Copy(Path, Length(Path), 1) = ';' then
    Path := Path + BinDir() + ';'
  else
    Path := Path + ';' + BinDir();
  WriteExistingUserPath(Path);
end;

{ Removes every entry that is exactly Dir (not case-sensitive). Keeps all other entries (also empty ones), their
  order and the value type, so the rest of the user PATH does not change. If no entry stays: deletes the value if
  DeleteIfEmpty is True, else writes an empty value. }
procedure RemoveDirFromUserPath(Dir: String; DeleteIfEmpty: Boolean);
var
  Path, Rest, Entry, NewPath: String;
  P: Integer;
  First, Exists: Boolean;
begin
  if not ReadUserPath(Path, Exists) then
    exit;
  if (not Exists) or (not PathHasEntry(Path, Dir)) then
    exit;
  NewPath := '';
  First := True;
  Rest := Path + ';';
  while Length(Rest) > 0 do
  begin
    P := Pos(';', Rest);
    Entry := Copy(Rest, 1, P - 1);
    Rest := Copy(Rest, P + 1, Length(Rest));
    if CompareText(Entry, Dir) <> 0 then
    begin
      if First then
        NewPath := Entry
      else
        NewPath := NewPath + ';' + Entry;
      First := False;
    end;
  end;
  if (NewPath = '') and DeleteIfEmpty then
    RegDeleteValue(HKEY_CURRENT_USER, EnvKey, 'Path')
  else
    WriteExistingUserPath(NewPath);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Problem: String;
begin
  Result := True;
  { A silent install gets the same check in PrepareToInstall (exit code 7). }
  if (CurPageID = wpSelectDir) and (not WizardSilent()) then
  begin
    Problem := FolderProblem(WizardDirValue());
    if Problem <> '' then
    begin
      MsgBox(Problem, mbError, MB_OK);
      Result := False;
    end;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  App, Earlier, Components: String;
  PreviousRedirection: Boolean;
begin
  App := ExpandConstant('{app}');
  Result := FolderProblem(App);
  if Result <> '' then
    exit;
  if WizardIsComponentSelected('lsl') then
  begin
    { The embedded interpreter supplies the two VCRUNTIME DLLs. The pinned lsl.dll
      also imports MSVCP140.dll by name. Check the native system directory before
      changing an earlier install or the user's PATH. }
    PreviousRedirection := EnableFsRedirection(False);
    try
      if not FileExists(ExpandConstant('{sys}\MSVCP140.dll')) then
        Result := 'Lab Streaming Layer needs the Microsoft Visual C++ v14 Redistributable (x64). ' +
          'Install or repair it from https://aka.ms/vc14/vc_redist.x64.exe and retry, ' +
          'or clear the Lab Streaming Layer component.';
    finally
      EnableFsRedirection(PreviousRedirection);
    end;
    if Result <> '' then
    begin
      Log(Result);
      exit;
    end;
  end;
  EarlierInstall := DirExists(App) and IsFidetypeFolder(App);
  { The registered earlier install folder no longer exists (deleted by hand): remove its stale PATH entry. }
  Earlier := EarlierAppDir();
  HadKt := EarlierInstall and (Earlier <> '') and SameDir(Earlier, App) and
    RegQueryStringValue(HKEY_CURRENT_USER, UninstKey, 'Inno Setup: Selected Components', Components) and
    (Pos(',ktsemg,', ',' + Lowercase(Components) + ',') > 0);
  OldKtGroup := GetPreviousData('KtShortcutGroup', ExpandConstant('{group}'));
  RemoveKt := HadKt;
#if defined(PrivateModelDir)
  RemoveKt := RemoveKt and not WizardIsComponentSelected('ktsemg');
#endif
  if RemoveKt and (IsReparseDir(App) or IsReparseDir(AddBackslash(App) + 'models') or
      IsReparseDir(AddBackslash(App) + 'models\kt-semg-lda')) then
  begin
    Result := 'Cannot remove an installed KT component through a redirected model folder.';
    exit;
  end;
  if (Earlier <> '') and (not SameDir(Earlier, App)) then
    RemoveDirFromUserPath(AddBackslash(Earlier) + 'bin', False);
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  State: AnsiString;
  Path: String;
  Exists: Boolean;
begin
  if CurStep <> ssPostInstall then
    exit;
  if WizardIsTaskSelected('addtopath') then
  begin
    AddBinToUserPath();
    exit;
  end;
  { Only the setup that added this entry knows the original PATH state. }
  if LoadStringFromFile(PathStateFile(), State) then
  begin
    if State = 'off' then
      exit;
    if (State = 'set') or (State = 'empty') or (State = 'missing') then
    begin
      RemoveDirFromUserPath(BinDir(), State = 'missing');
      if not ReadUserPath(Path, Exists) then
        exit;
      if Exists and PathHasEntry(Path, BinDir()) then
        RaiseException('Cannot remove the Fidetype entry from the user PATH.');
    end;
  end;
  { A later uninstall must preserve entries the user adds while the task is off. }
  if not SaveStringToFile(PathStateFile(), 'off', False) then
    RaiseException('Cannot record that the PATH task is off.');
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  State: AnsiString;
begin
  if CurUninstallStep = usUninstall then
  begin
    { An originally empty value keeps its type. If the user removed the other entries after installation,
      removing the last setup-owned entry should leave no user PATH value. }
    if not LoadStringFromFile(PathStateFile(), State) then
      State := '';
    if State <> 'off' then
      RemoveDirFromUserPath(BinDir(), (Trim(String(State)) = 'missing') or (Trim(String(State)) = 'set'));
  end;
end;

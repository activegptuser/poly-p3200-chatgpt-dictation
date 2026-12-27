#ifndef RuntimeDirectory
  #error Supply RuntimeDirectory using Build-Installer.ps1.
#endif

[Setup]
AppId={{8CF46FC7-6BDC-4684-997C-12B345F548E8}
AppName=Poly P3200 ChatGPT Dictation
AppVersion=1.1.0
AppPublisher=activegptuser and contributors
AppPublisherURL=https://github.com/activegptuser/poly-p3200-chatgpt-dictation
DefaultDirName={localappdata}\PolyP3200
UsePreviousAppDir=no
DisableDirPage=yes
DisableProgramGroupPage=yes
CreateUninstallRegKey=IsDefaultInstallation
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
MinVersion=10.0.22000
SetupMutex=Local\PolyP3200Setup
CloseApplications=no
OutputBaseFilename=poly-p3200-chatgpt-dictation-v1.1.0-windows-x64-setup
Compression=lzma2
SolidCompression=yes

[Files]
Source: "probe.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "startup.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "toggle.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#RuntimeDirectory}\*"; DestDir: "{app}\runtime"; Flags: ignoreversion

[Icons]
Name: "{userstartup}\Poly P3200 ChatGPT"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-E -S -B ""{app}\startup.py"""; WorkingDir: "{app}"; Check: IsDefaultInstallation

[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: "-E -S -B ""{app}\startup.py"""; WorkingDir: "{app}"; Flags: nowait runhidden; Check: IsDefaultInstallation

[Code]
const
  WatcherMutex = 'Local\PolyP3200Startup';
  ListenerMutex = 'Local\PolyP3200ChatGPTDictation';
  StopEvent = 'Local\PolyP3200StartupStop';
  EventModifyState = 2;

function OpenEvent(Access: Cardinal; InheritHandle: Boolean; Name: String): THandle;
  external 'OpenEventW@kernel32.dll stdcall';
function SetEvent(Handle: THandle): Boolean;
  external 'SetEvent@kernel32.dll stdcall';
function CloseHandle(Handle: THandle): Boolean;
  external 'CloseHandle@kernel32.dll stdcall';

function IsDefaultInstallation: Boolean;
begin
  Result := CompareText(ExpandConstant('{app}'), ExpandConstant('{localappdata}\PolyP3200')) = 0;
end;

function StopWatcher: Boolean;
var
  EventHandle: THandle;
  Attempt: Integer;
begin
  for Attempt := 1 to 80 do
  begin
    if not CheckForMutexes(WatcherMutex) then
      Break;
    EventHandle := OpenEvent(EventModifyState, False, StopEvent);
    if EventHandle <> 0 then
    begin
      SetEvent(EventHandle);
      CloseHandle(EventHandle);
    end;
    Sleep(100);
  end;
  Result := not CheckForMutexes(WatcherMutex + ',' + ListenerMutex);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if IsDefaultInstallation and not StopWatcher then
    Result := 'Close the running Poly P3200 helper and try again.';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usUninstall) and IsDefaultInstallation and not StopWatcher then
    RaiseException('Close the running Poly P3200 helper and try again.');
end;

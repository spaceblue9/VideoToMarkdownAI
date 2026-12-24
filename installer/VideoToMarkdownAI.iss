; Per-user installers. All payloads are pre-built and verified by installer_package.py.
#if Flavor == "manager"
  #define ProductName "VideoToMarkdownAI License Manager"
  #define ProductId "VideoToMarkdownAI-LicenseManager"
  #define ProductExe "VideoToMarkdownAI-LicenseManager.exe"
  #define ProductDirectory "VideoToMarkdownAI-LicenseManager"
#elif Flavor == "owner"
  #define ProductName "Video to Markdown AI (Owner)"
  #define ProductId "VideoToMarkdownAI-Owner"
  #define ProductExe "VideoToMarkdownAI.exe"
  #define ProductDirectory "VideoToMarkdownAI"
#else
  #define ProductName "Video to Markdown AI"
  #define ProductId "VideoToMarkdownAI"
  #define ProductExe "VideoToMarkdownAI.exe"
  #define ProductDirectory "VideoToMarkdownAI"
#endif

[Setup]
AppId={#ProductId}
AppName={#ProductName}
AppVersion={#PackageVersion}
AppPublisher=VideoToMarkdownAI
DefaultDirName={localappdata}\Programs\{#ProductDirectory}
DefaultGroupName={#ProductName}
DisableProgramGroupPage=yes
DisableDirPage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
WizardStyle=modern
OutputDir={#InstallerOutput}
OutputBaseFilename={#InstallerName}
Compression=lzma2/fast
SolidCompression=yes
UninstallDisplayIcon={app}\{#ProductExe}
CloseApplications=yes
RestartApplications=no
CreateUninstallRegKey=not IsQA
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "thai"; MessagesFile: "compiler:Languages\Thai.isl"

[Tasks]
Name: "startmenu"; Description: "Create a Start Menu shortcut"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked
#if Flavor != "manager"
Name: "protocol"; Description: "Register videomd:// video links"
#endif

[Files]
Source: "{#PackageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#PackageInfo}"; DestDir: "{app}"; DestName: "package-info.json"; Flags: ignoreversion
Source: "{#ManualFile}"; DestDir: "{app}"; DestName: "LICENSING.md"; Flags: ignoreversion

[Icons]
Name: "{group}\{#ProductName}"; Filename: "{app}\{#ProductExe}"; WorkingDir: "{app}"; Tasks: startmenu; Check: not IsQA
Name: "{userdesktop}\{#ProductName}"; Filename: "{app}\{#ProductExe}"; WorkingDir: "{app}"; Tasks: desktopicon; Check: not IsQA

[Run]
#if Flavor != "manager"
Filename: "{app}\{#ProductExe}"; Parameters: "--register-protocol"; Flags: runhidden waituntilterminated; Tasks: protocol; Check: not IsQA
#endif
Filename: "{app}\{#ProductExe}"; Description: "Launch {#ProductName}"; Flags: nowait postinstall skipifsilent; Check: not IsQA

[Code]
function IsQA: Boolean;
begin
  Result := ExpandConstant('{param:QA|0}') = '1';
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ExistingInfo: AnsiString;
begin
  Result := '';
  if LoadStringFromFile(ExpandConstant('{app}\package-info.json'), ExistingInfo) then
    if Pos('"edition": "{#Flavor}"', String(ExistingInfo)) = 0 then
      Result := 'This folder contains another edition. Uninstall that edition first or select another folder. Your documents and models are kept.';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
#if Flavor != "manager"
var
  RegisteredCommand, ExpectedCommand, RegisteredOwner: String;
#endif
begin
#if Flavor != "manager"
  if (CurUninstallStep = usUninstall) and not IsQA then begin
    ExpectedCommand := '"' + ExpandConstant('{app}\{#ProductExe}') + '" --open-url "%1"';
    if RegQueryStringValue(HKCU, 'Software\Classes\videomd\shell\open\command', '', RegisteredCommand)
      and RegQueryStringValue(HKCU, 'Software\Classes\videomd', 'VideoToMarkdownAI-Owner', RegisteredOwner) then
      if (CompareText(RegisteredCommand, ExpectedCommand) = 0) and (RegisteredOwner = 'VideoToMarkdownAI') then
        RegDeleteKeyIncludingSubkeys(HKCU, 'Software\Classes\videomd');
  end;
#endif
end;

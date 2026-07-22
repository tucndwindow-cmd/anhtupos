#define MyAppName "AN TU POS"
#define MyAppVersion "3.1.6"
#define MyAppPublisher "TONG KHO ANH TU"
#define MyAppExeName "AN TU POS.exe"
#define MyAppMutex "ANTUPOS_Professional_V2_Mutex"
#define MyAppId "{{C85F4444-8B8F-4A86-9B80-A17A50F05286}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://www.facebook.com/profile.php?id=100016915698305
AppSupportURL=https://www.facebook.com/profile.php?id=100016915698305
AppUpdatesURL=https://drive.google.com/drive/u/4/folders/1W2yfRNcUnrnAlNg0ksiKGb80_o4sLYuw
DefaultDirName={autopf}\AN TU POS
DefaultGroupName=AN TU POS
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=ANTU_POS_Setup_v3.1.6
SetupIconFile=..\assets\app_icon.ico
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
UninstallDisplayIcon={app}\{#MyAppExeName},0
UninstallDisplayName=AN TU POS Professional V2
VersionInfoVersion=3.1.6
VersionInfoCompany=TONG KHO ANH TU
VersionInfoDescription=AN TU POS Professional V2 Installer
VersionInfoProductName=AN TU POS Professional V2
CloseApplications=yes
RestartApplications=no
SetupMutex={#MyAppMutex}_Setup
Uninstallable=yes
CreateUninstallRegKey=yes
UsePreviousAppDir=yes
UsePreviousGroup=yes
UsePreviousTasks=yes
ChangesAssociations=no
ChangesEnvironment=no
AllowNoIcons=no
DiskSpanning=no
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Tạo biểu tượng ngoài Desktop"; GroupDescription: "Biểu tượng:"; Flags: checkedonce
Name: "quicklaunch"; Description: "Tạo lối tắt trong Start Menu"; GroupDescription: "Biểu tượng:"; Flags: checkedonce


[Files]
Source: "..\dist\AN TU POS\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\assets\app_icon.ico"; DestDir: "{app}\assets"; DestName: "app_icon.ico"; Flags: ignoreversion
Source: "..\HUONG_DAN_SU_DUNG_NHANH.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\THONG_TIN_PHAT_HANH.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\MODULE86_WINDOWS_INSTALLER_RC.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\AN TU POS"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\assets\app_icon.ico"
Name: "{group}\Hướng dẫn sử dụng nhanh"; Filename: "{app}\HUONG_DAN_SU_DUNG_NHANH.txt"
Name: "{group}\Gỡ cài đặt AN TU POS"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AN TU POS"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\assets\app_icon.ico"; Tasks: desktopicon

[InstallDelete]
Type: files; Name: "{autodesktop}\AN TU POS.lnk"
Type: files; Name: "{group}\AN TU POS.lnk"

[Registry]
Root: HKLM; Subkey: "Software\AN TU POS"; ValueType: string; ValueName: "InstallDir"; ValueData: "{app}"; Flags: uninsdeletekeyifempty
Root: HKLM; Subkey: "Software\AN TU POS"; ValueType: string; ValueName: "Version"; ValueData: "{#MyAppVersion}"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Mở AN TU POS"; Flags: nowait postinstall skipifsilent
Filename: "{app}\HUONG_DAN_SU_DUNG_NHANH.txt"; Description: "Xem hướng dẫn sử dụng nhanh"; Flags: postinstall shellexec skipifsilent unchecked

[Code]
const
  MinimumFreeBytes = 524288000; { 500 MiB }

function IsAppRunning(): Boolean;
begin
  Result := CheckForMutexes('{#MyAppMutex}');
end;

function GetFreeBytes(const Path: String): Int64;
var
  FreeBytesAvailable, TotalBytes: Int64;
begin
  Result := -1;
  if GetSpaceOnDisk64(Path, FreeBytesAvailable, TotalBytes) then
    Result := FreeBytesAvailable;
end;

function InitializeSetup(): Boolean;
var
  FreeBytes: Int64;
begin
  Result := True;
  FreeBytes := GetFreeBytes(ExpandConstant('{tmp}'));
  if (FreeBytes >= 0) and (FreeBytes < MinimumFreeBytes) then
  begin
    MsgBox('Ổ đĩa hệ thống còn dưới 500 MB. Hãy giải phóng dung lượng trước khi cài đặt AN TU POS.', mbError, MB_OK);
    Result := False;
  end;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if IsAppRunning() then
    Result := 'AN TU POS đang chạy. Hãy đóng phần mềm rồi nhấn Thử lại để tiếp tục cài đặt.';
end;

function InitializeUninstall(): Boolean;
begin
  Result := True;
  if IsAppRunning() then
  begin
    MsgBox('AN TU POS đang chạy. Hãy đóng phần mềm trước khi gỡ cài đặt.', mbError, MB_OK);
    Result := False;
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
var
  DataPath: String;
begin
  if CurPageID = wpReady then
  begin
    DataPath := ExpandConstant('{localappdata}\AN TU POS');
    WizardForm.ReadyMemo.Lines.Add('');
    if DirExists(ExpandConstant('{app}')) then
      WizardForm.ReadyMemo.Lines.Add('Chế độ: Nâng cấp tại chỗ (giữ nguyên dữ liệu)')
    else
      WizardForm.ReadyMemo.Lines.Add('Chế độ: Cài mới');
    WizardForm.ReadyMemo.Lines.Add('Bộ cài không truy cập thư mục dữ liệu: ' + DataPath);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
    MsgBox('Dữ liệu bán hàng trong AppData sẽ được giữ nguyên. Muốn xóa toàn bộ dữ liệu, hãy sao lưu rồi xóa thủ công thư mục %LOCALAPPDATA%\AN TU POS.', mbInformation, MB_OK);
end;

[UninstallDelete]
; Không xóa dữ liệu bán hàng trong %LOCALAPPDATA%\AN TU POS.
; Dữ liệu được tách khỏi thư mục chương trình để cài lại/nâng cấp an toàn.

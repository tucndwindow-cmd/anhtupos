param(
    [Parameter(Mandatory=$true)]
    [string]$Installer,
    [string]$DataDir = "$env:LOCALAPPDATA\AN TU POS",
    [switch]$SkipUninstall
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()
$OutputEncoding = [System.Text.UTF8Encoding]::new()

$Installer = (Resolve-Path $Installer).Path
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$OutDir = Join-Path $Root "release\installer_rc_test"
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

function Assert-True([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw "FAIL: $Message" }
    Write-Host "PASS: $Message" -ForegroundColor Green
}

function Get-DataSnapshot([string]$Path) {
    if (-not (Test-Path $Path)) { return @{} }
    $map = @{}
    Get-ChildItem -LiteralPath $Path -File -Recurse -Force | ForEach-Object {
        $relative = $_.FullName.Substring($Path.Length).TrimStart('\')
        $map[$relative] = @{
            Length = $_.Length
            Hash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
        }
    }
    return $map
}

function Compare-Snapshot($Before, $After, [string]$Stage) {
    foreach ($key in $Before.Keys) {
        Assert-True ($After.ContainsKey($key)) "$Stage giữ lại file dữ liệu: $key"
        Assert-True ($After[$key].Length -eq $Before[$key].Length) "$Stage giữ nguyên dung lượng: $key"
        Assert-True ($After[$key].Hash -eq $Before[$key].Hash) "$Stage giữ nguyên nội dung: $key"
    }
}

function Get-AppRegistryEntry {
    $paths = @(
      'HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*',
      'HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )
    Get-ItemProperty $paths -ErrorAction SilentlyContinue |
      Where-Object { $_.DisplayName -like 'AN TU POS*' } |
      Sort-Object DisplayVersion -Descending |
      Select-Object -First 1
}

$hash = (Get-FileHash -Algorithm SHA256 $Installer).Hash
Assert-True ($hash.Length -eq 64) "SHA256 của bộ cài hợp lệ"

New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
Assert-True (Test-Path $DataDir) "Thư mục dữ liệu tồn tại"

$sentinel = Join-Path $DataDir "module93_data_preservation_test.txt"
Set-Content -Encoding UTF8 -LiteralPath $sentinel -Value "DO_NOT_DELETE_MODULE93"
Assert-True (Test-Path $sentinel) "Đã tạo file kiểm tra bảo toàn dữ liệu"

$before = Get-DataSnapshot $DataDir
$installLog = Join-Path $OutDir "install.log"

# Không truyền /DIR để tránh tách sai đường dẫn có dấu cách.
$proc = Start-Process -FilePath $Installer `
    -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/LOG=$installLog") `
    -Wait -PassThru
Assert-True ($proc.ExitCode -eq 0) "Cài mới/nâng cấp kết thúc với exit code 0"
Assert-True (Test-Path $installLog) "Installer đã tạo log"

$entry = Get-AppRegistryEntry
Assert-True ($null -ne $entry) "Tìm thấy thông tin uninstall trong Registry"
Assert-True ($entry.DisplayVersion -eq '3.1.2') "Version trong Registry là 3.1.2"

$InstallDir = ([string]$entry.InstallLocation).TrimEnd('\')
Assert-True (-not [string]::IsNullOrWhiteSpace($InstallDir)) "Registry có InstallLocation"

$unsafe = @('C:\','C:\Program','C:\Program Files','C:\Program Files (x86)')
Assert-True (-not ($unsafe -contains $InstallDir)) "InstallLocation không nguy hiểm: $InstallDir"
Assert-True ($InstallDir -match 'AN TU POS') "InstallLocation có thư mục riêng AN TU POS"

$exe = Join-Path $InstallDir 'AN TU POS.exe'
Assert-True (Test-Path $exe) "File chương trình tồn tại: $exe"

$afterInstall = Get-DataSnapshot $DataDir
Compare-Snapshot $before $afterInstall "Sau cài đặt"

if (-not $SkipUninstall) {
    $uninstall = ([string]$entry.UninstallString).Trim('"')
    Assert-True (Test-Path $uninstall) "Tìm thấy uninstaller"
    $uninstallLog = Join-Path $OutDir "uninstall.log"
    $uproc = Start-Process -FilePath $uninstall `
        -ArgumentList @('/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART',"/LOG=$uninstallLog") `
        -Wait -PassThru
    Assert-True ($uproc.ExitCode -eq 0) "Gỡ cài đặt kết thúc với exit code 0"
    Assert-True (Test-Path $uninstallLog) "Uninstaller đã tạo log"

    $afterUninstall = Get-DataSnapshot $DataDir
    Compare-Snapshot $before $afterUninstall "Sau gỡ cài đặt"
}

Write-Host "=== WINDOWS INSTALLER PATH & DATA PROTECTION TEST PASS ===" -ForegroundColor Cyan

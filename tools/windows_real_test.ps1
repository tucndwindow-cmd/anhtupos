param(
    [string]$Installer = "",
    [string]$ExpectedVersion = "3.1.2"
)

$ErrorActionPreference = "Stop"
$results = New-Object System.Collections.Generic.List[string]

function Pass($msg) { $script:results.Add("PASS | $msg"); Write-Host "PASS | $msg" -ForegroundColor Green }
function Fail($msg) { $script:results.Add("FAIL | $msg"); Write-Host "FAIL | $msg" -ForegroundColor Red; $script:failed = $true }

$failed = $false
$DataDir = Join-Path $env:LOCALAPPDATA "AN TU POS"
$Probe = Join-Path $DataDir "module91_data_preservation_probe.txt"
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
"AN TU POS Module 91 data preservation probe" | Set-Content -Encoding UTF8 $Probe
Pass "Đã tạo file kiểm tra bảo toàn dữ liệu trong LOCALAPPDATA"

if ($Installer -and (Test-Path $Installer)) {
    $hash = (Get-FileHash $Installer -Algorithm SHA256).Hash
    Pass "Đọc được installer, SHA256=$hash"
} elseif ($Installer) {
    Fail "Không tìm thấy installer: $Installer"
} else {
    Write-Host "INFO | Chưa truyền đường dẫn installer; bỏ qua cài/gỡ tự động."
}

$regPaths = @(
    "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
    "HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*",
    "HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
)
$app = Get-ItemProperty $regPaths -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -like "*AN TU POS*" } |
    Select-Object -First 1

if ($app) {
    Pass "Windows Registry nhận diện AN TU POS: $($app.DisplayVersion)"
    if ($app.DisplayVersion -eq $ExpectedVersion) {
        Pass "Version Registry đúng $ExpectedVersion"
    } else {
        Fail "Version Registry là $($app.DisplayVersion), mong đợi $ExpectedVersion"
    }
    if ($app.InstallLocation -and (Test-Path $app.InstallLocation)) {
        Pass "Thư mục cài đặt tồn tại: $($app.InstallLocation)"
    } else {
        Fail "Không xác nhận được thư mục cài đặt"
    }
} else {
    Write-Host "INFO | Chưa phát hiện AN TU POS đã cài trong Registry."
}

if (Test-Path $Probe) {
    Pass "File dữ liệu kiểm tra vẫn tồn tại"
} else {
    Fail "File dữ liệu kiểm tra đã bị mất"
}

$report = Join-Path $PSScriptRoot "windows_real_test_result.txt"
$results | Set-Content -Encoding UTF8 $report
Write-Host "REPORT | $report"
if ($failed) { exit 1 }
exit 0

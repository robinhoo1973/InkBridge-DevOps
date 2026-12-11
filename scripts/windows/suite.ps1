# Windows E2E suite. Runs on a GitHub-hosted Windows runner with an
# interactive console session. Prints E2E_STEP lines, writes cases.tsv and a
# screenshot after every case, and never stops at the first failure.
$ErrorActionPreference = "Continue"

$AppBin = $env:APP_BIN
$InstallArchive = $env:INSTALL_ARCHIVE
$SourceDir = $env:SOURCE_DIR
$KindleRoot = $env:KINDLE_ROOT
$ReportDir = $env:REPORT_DIR
$Online = ($env:ONLINE -eq "true")
$State = "C:\ib-e2e-state"
$Log = "C:\ib-e2e-app.log"
$ErrLog = "C:\ib-e2e-app.err.log"
$script:Fail = 0
$script:CaseResult = $false
$script:CaseDetail = ""
$script:App = $null

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class IbWin32 {
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hWnd);
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hWnd, int nCmdShow);
}
'@

New-Item -ItemType Directory -Force -Path "$ReportDir\logs", "$ReportDir\screenshots" | Out-Null
$CasesFile = Join-Path $ReportDir "cases.tsv"
$PhasesFile = Join-Path $ReportDir "phases.tsv"
"windows-smoke" | Set-Content -LiteralPath (Join-Path $ReportDir "suite.txt") -Encoding ascii

function Emit($name, $status, $detail = "") {
    $ts = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    Add-Content -LiteralPath $CasesFile -Value ("{0}`t{1}`t{2}`t{3}" -f $ts, $name, $status, $detail) -Encoding utf8
    Write-Output ("E2E_STEP {0} {1} {2}" -f $name, $status, $detail)
}

function Phase($name, $status, $detail = "") {
    $ts = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    Add-Content -LiteralPath $PhasesFile -Value ("{0}`t{1}`t{2}`t{3}" -f $ts, $name, $status, $detail) -Encoding utf8
}

function Save-Shot($name) {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        Add-Type -AssemblyName System.Drawing
        $app = Get-Process inkbridge -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -and $_.Path -ieq $AppBin -and $_.MainWindowHandle -ne 0 } |
            Select-Object -First 1
        if ($app) {
            [void][IbWin32]::ShowWindow($app.MainWindowHandle, 9)
            [void][IbWin32]::SetForegroundWindow($app.MainWindowHandle)
            Start-Sleep -Milliseconds 700
        }
        $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
        $bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
        $g = [System.Drawing.Graphics]::FromImage($bmp)
        $g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
        $label = "InkBridge E2E  $name"
        $font = New-Object System.Drawing.Font("Segoe UI", 18, [System.Drawing.FontStyle]::Bold)
        $textSize = $g.MeasureString($label, $font)
        $brush = New-Object System.Drawing.SolidBrush ([System.Drawing.Color]::FromArgb(210, 0, 0, 0))
        $g.FillRectangle($brush, 12, 12, $textSize.Width + 24, $textSize.Height + 16)
        $g.DrawString($label, $font, [System.Drawing.Brushes]::White, 24, 20)
        $brush.Dispose()
        $font.Dispose()
        $path = Join-Path $ReportDir ("screenshots/{0}.png" -f $name)
        $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png)
        $g.Dispose(); $bmp.Dispose()
        return $true
    } catch {
        return $false
    }
}

function Run-Case($name, [scriptblock]$block) {
    $script:CaseResult = $false
    $script:CaseDetail = ""
    try { & $block } catch { $script:CaseDetail = $_.Exception.Message }
    $isSkip = ($script:CaseResult -is [int] -and $script:CaseResult -eq 2)
    if ($isSkip) {
        Emit $name "SKIP" $script:CaseDetail
    } elseif ($script:CaseResult -eq $true) {
        Emit $name "PASS" $script:CaseDetail
    } else {
        if (-not $script:CaseDetail) { $script:CaseDetail = "see $Log" }
        Emit $name "FAIL" $script:CaseDetail
        $script:Fail = 1
    }
    $status = if ($isSkip) { "SKIP" } elseif ($script:CaseResult -eq $true) { "PASS" } else { "FAIL" }
    [void](Save-Shot ("{0}-{1}" -f $name, $status))
}

function Get-AppProcess {
    Get-Process inkbridge -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -and $_.Path -ieq $AppBin } |
        Select-Object -First 1
}

function Stop-App {
    Get-Process inkbridge -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -and $_.Path -ieq $AppBin } |
        Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 500
}

function Start-App([bool]$withSession = $false, [bool]$keepState = $false) {
    Stop-App
    if (-not $keepState) { Remove-Item -Recurse -Force $State -ErrorAction SilentlyContinue }
    Remove-Item -Force $Log, $ErrLog -ErrorAction SilentlyContinue
    $env:GALLIUM_DRIVER = "llvmpipe"
    $env:LIBGL_ALWAYS_SOFTWARE = "true"
    $appArgs = @("-state-dir", $State)
    if (-not $withSession) { $appArgs = @("-local-only") + $appArgs }
    $script:App = Start-Process -FilePath $AppBin -ArgumentList $appArgs `
        -RedirectStandardOutput $Log -RedirectStandardError $ErrLog -PassThru
    if (-not $script:App) { return $false }
    return (Wait-App)
}

function Wait-App([int]$seconds = 45) {
    for ($i = 0; $i -lt $seconds; $i++) {
        $p = Get-AppProcess
        if ($p -and $p.MainWindowHandle -ne 0) { return $true }
        Start-Sleep -Seconds 1
    }
    return $false
}

function No-Panic {
    if (-not (Test-Path $Log)) { return $false }
    return -not (Select-String -Path $Log -Pattern "panic|fatal error|SIGSEGV" -Quiet)
}

function Case-Install {
    # Exercise the exact command from the InkBridge README, not a local
    # archive. LOCALAPPDATA is isolated so the runner's own profile is clean.
    $onlineRoot = "C:\ib-online-localappdata"
    Remove-Item -Recurse -Force $onlineRoot -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path $onlineRoot | Out-Null
    $env:LOCALAPPDATA = $onlineRoot
    $onlineBin = Join-Path $onlineRoot "Programs\InkBridge\inkbridge.exe"
    $ok = $false
    for ($attempt = 1; $attempt -le 3; $attempt++) {
        Remove-Item -Recurse -Force $onlineRoot -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Force -Path $onlineRoot | Out-Null
        try {
            Invoke-Expression "irm https://robinhoo1973.github.io/InkBridge/install.ps1 | iex" *> "C:\ib-e2e-install.log"
        } catch {
            $script:CaseDetail = "official installer failed: $($_.Exception.Message)"
        }
        if (Test-Path $onlineBin) { $ok = $true; break }
        Start-Sleep -Seconds ($attempt * 5)
    }
    if (Test-Path "C:\ib-e2e-install.log") {
        Copy-Item -LiteralPath "C:\ib-e2e-install.log" -Destination (Join-Path $ReportDir "logs\windows-install.log") -Force -ErrorAction SilentlyContinue
    }
    if (-not $ok) {
        if (-not $script:CaseDetail) { $script:CaseDetail = "official installer did not create $onlineBin" }
        return
    }
    $script:AppBin = $onlineBin
    $script:CaseDetail = ""
    if ($env:MESA_DIR -and (Test-Path $env:MESA_DIR)) {
        Copy-Item -Path (Join-Path $env:MESA_DIR "*.dll") -Destination (Split-Path $onlineBin) -Force
    }
    $info = Join-Path (Split-Path $onlineBin) "build-info.json"
    if (Test-Path $info) {
        try {
            $v = Get-Content -Raw -LiteralPath $info | ConvertFrom-Json
            $script:CaseDetail = "installed $($v.version)"
        } catch {}
    }
    if (-not $script:CaseDetail) { $script:CaseDetail = "installed inkbridge" }
    $script:CaseResult = $true
}

function Case-Desktop {
    $sessions = (query session 2>&1 | Out-String)
    if ($sessions -notmatch "console\s+\S+\s+\d+\s+Active") {
        $script:CaseDetail = "no active console session"
        return
    }
    if (-not [Environment]::UserInteractive) {
        $script:CaseDetail = "runner is not interactive"
        return
    }
    if (-not (Save-Shot "desktop-probe")) {
        $script:CaseDetail = "CopyFromScreen failed"
        return
    }
    Remove-Item -LiteralPath (Join-Path $ReportDir "screenshots\desktop-probe.png") -Force -ErrorAction SilentlyContinue
    $script:CaseDetail = "desktop interactive"
    $script:CaseResult = $true
}

function Case-Registration {
    # The README one-liner installs a portable exe and adds PATH; it does not
    # create a Start Menu .lnk. Test the installer package for that behavior.
    $script:CaseResult = 2
    $script:CaseDetail = "N/A: one-liner portable install has no Start Menu registration"
}

function Case-Launch {
    $script:CaseResult = ((Start-App $false) -and (No-Panic))
    if ($script:CaseResult) {
        $script:CaseDetail = "window visible"
    } else {
        $script:CaseDetail = "window did not appear; see $ErrLog"
    }
}

function Get-KindleVolume {
    Get-Volume -ErrorAction SilentlyContinue |
        Where-Object { $_.FileSystemLabel -like "*Kindle*" -and $_.DriveLetter } |
        Select-Object -First 1
}

function Case-Kindle {
    if ($env:KINDLE -ne "true") { $script:CaseResult = 2; $script:CaseDetail = "kindle=false"; return }
    $v = Get-KindleVolume
    if (-not $v) { $script:CaseDetail = "no Kindle volume label"; return }
    $root = "{0}:\" -f $v.DriveLetter
    $script:CaseDetail = "root=$root label=$($v.FileSystemLabel)"
    if (-not (Test-Path "$root\documents")) { return }
    if (-not (Test-Path "$root\documents\My Clippings.txt")) { return }
    if (-not (Test-Path "$root\documents\测试书_B012345678.azw3")) { return }
    if (-not (Test-Path "$root\documents\测试书_B012345678.sdr\测试书_B012345678.azw3f")) { return }
    $p = Get-AppProcess
    if (-not $p) { $script:CaseDetail = "app is not running"; return }
    $script:CaseDetail = "Kindle mounted at $root"
    $script:CaseResult = $true
}

function Case-Fixture {
    if ($env:KINDLE -ne "true") { $script:CaseResult = 2; $script:CaseDetail = "kindle=false"; return }
    $v = Get-KindleVolume
    if (-not $v) { $script:CaseDetail = "no Kindle volume label"; return }
    $root = "{0}:\" -f $v.DriveLetter
    $clip = Get-Content -LiteralPath "$root\documents\My Clippings.txt" -Raw -ErrorAction SilentlyContinue
    $sdr = Get-Item -LiteralPath "$root\documents\测试书_B012345678.sdr" -ErrorAction SilentlyContinue
    $pos = Get-Item -LiteralPath "$root\documents\测试书_B012345678.sdr\测试书_B012345678.azw3f" -ErrorAction SilentlyContinue
    $script:CaseDetail = "clippings=$($clip.Length) sdr=$([bool]$sdr) krds=$($pos.Length)"
    if ($clip -notmatch "自动化测试" ) { return }
    if (-not $sdr -or -not $pos -or $pos.Length -le 0) { return }
    $script:CaseResult = $true
}

function Case-Write {
    if ($env:KINDLE -ne "true") { $script:CaseResult = 2; $script:CaseDetail = "kindle=false"; return }
    $v = Get-KindleVolume
    if (-not $v) { $script:CaseDetail = "no Kindle volume label"; return }
    $root = "{0}:\" -f $v.DriveLetter
    $probe = Join-Path "$root\documents" "inkbridge-write-probe.txt"
    try {
        "write-probe" | Set-Content -LiteralPath $probe -Encoding ascii -ErrorAction Stop
        $read = Get-Content -LiteralPath $probe -Raw -ErrorAction Stop
        Remove-Item -LiteralPath $probe -Force -ErrorAction Stop
        $script:CaseResult = ($read.Trim() -eq "write-probe")
        if ($script:CaseResult) { $script:CaseDetail = "write-probe verified" }
    } catch {
        $script:CaseDetail = $_.Exception.Message
    }
}

function Case-Restart {
    $hasState = [bool](Get-ChildItem -LiteralPath $State -Recurse -File -ErrorAction SilentlyContinue | Select-Object -First 1)
    $script:CaseResult = ((Start-App $false $true) -and (No-Panic) -and $hasState)
    if ($script:CaseResult) {
        $script:CaseDetail = "restart state preserved"
    } else {
        $script:CaseDetail = "restart or state persistence failed"
    }
}

function Case-Session {
    if (-not $Online) { $script:CaseResult = 2; $script:CaseDetail = "online=false"; return }
    if (-not $env:WEREAD_CONFIG_DIR -or -not (Test-Path "$env:WEREAD_CONFIG_DIR\credentials.json")) {
        $script:CaseResult = 2; $script:CaseDetail = "WEREAD_CREDENTIALS_B64 not configured"; return
    }
    $script:CaseResult = ((Start-App $true) -and (No-Panic))
    if ($script:CaseResult) {
        $script:CaseDetail = "session launch ok"
    } else {
        $script:CaseDetail = "session launch failed"
    }
}

Phase "desktop" "START"
Run-Case "desktop" { Case-Desktop }
Run-Case "install" { Case-Install }
Run-Case "registration" { Case-Registration }
Run-Case "launch" { Case-Launch }
Run-Case "kindle" { Case-Kindle }
Run-Case "fixture" { Case-Fixture }
Run-Case "write" { Case-Write }
Run-Case "restart" { Case-Restart }
Run-Case "session" { Case-Session }

if (Test-Path $Log) {
    Copy-Item -LiteralPath $Log -Destination (Join-Path $ReportDir "logs\windows-app.log") -Force
}
if (Test-Path $ErrLog) {
    Copy-Item -LiteralPath $ErrLog -Destination (Join-Path $ReportDir "logs\windows-app.err.log") -Force
}
Stop-App
if ($script:Fail -eq 0) { Phase "suite" "PASS" "all cases completed" }
else { Phase "suite" "FAIL" "one or more cases failed" }
exit $script:Fail

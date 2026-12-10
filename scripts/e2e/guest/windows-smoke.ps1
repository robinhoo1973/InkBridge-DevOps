# Guest-side Windows smoke suite. Prints E2E_STEP lines and continues after failures.
$ErrorActionPreference = "Continue"
$AppBin = $env:APP_BIN
$InstallArchive = $env:INSTALL_ARCHIVE
$Online = ($env:ONLINE -eq "true")
$State = "C:\ib-e2e-state"
$Log = "C:\ib-e2e-app.log"
$TaskName = "InkBridgeE2E"
$script:Fail = 0
$script:CaseResult = $false

function Emit($name, $status, $detail = "") {
    Write-Output ("E2E_STEP {0} {1} {2}" -f $name, $status, $detail)
}

function Run-Case($name, [scriptblock]$block) {
    $script:CaseResult = $false
    & $block
    if ($script:CaseResult -eq 2) {
        Emit $name "SKIP" "not applicable"
    } elseif ($script:CaseResult -eq $true) {
        Emit $name "PASS"
    } else {
        Emit $name "FAIL" "see $Log"
        $script:Fail = 1
    }
}

function Stop-App {
    Get-Process inkbridge -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like "C:\ib-e2e*" } |
        Stop-Process -Force -ErrorAction SilentlyContinue
    Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
}

function Start-App([bool]$withSession) {
    Stop-App
    $appArgs = "-state-dir `"$State`""
    if (-not $withSession) { $appArgs = "-local-only $appArgs" }
    $cmdPath = "C:\ib-e2e\start-app.cmd"
    $lines = @("@echo off")
    if ($withSession) { $lines += "set WEREAD_CONFIG_DIR=C:\ib-weread" }
    $lines += ('"' + $AppBin + '" ' + $appArgs + ' > "' + $Log + '" 2>&1')
    Set-Content -Path $cmdPath -Value $lines -Encoding ascii
    $action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c $cmdPath"
    $principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive
    Register-ScheduledTask -TaskName $TaskName -Action $action -Principal $principal -Force | Out-Null
    Start-ScheduledTask -TaskName $TaskName
}

function Wait-App([int]$seconds = 40) {
    for ($i = 0; $i -lt $seconds; $i++) {
        $p = Get-Process inkbridge -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -like "C:\ib-e2e*" } |
            Select-Object -First 1
        if ($p -and $p.MainWindowTitle) { return $true }
        Start-Sleep -Seconds 1
    }
    return $false
}

function No-Panic {
    if (-not (Test-Path $Log)) { return $false }
    return -not (Select-String -Path $Log -Pattern "panic|fatal error|SIGSEGV" -Quiet)
}

function Case-Install {
    Remove-Item -Recurse -Force C:\ib-install, C:\ib-bin, C:\ib-home, C:\ib-localappdata -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force -Path C:\ib-home, C:\ib-localappdata | Out-Null
    $env:INKBRIDGE_ARCHIVE = $InstallArchive
    $env:INKBRIDGE_HOME = "C:\ib-install"
    $env:INKBRIDGE_BIN = "C:\ib-bin"
    $env:LOCALAPPDATA = "C:\ib-localappdata"
    & "C:\ib-e2e\install.ps1" *> "C:\ib-e2e-install.log"
    $script:CaseResult = (Test-Path "C:\ib-install\inkbridge.exe")
}

function Case-Launch {
    Start-App $false
    $script:CaseResult = ((Wait-App) -and (No-Panic))
}

function Case-Kindle {
    if ($env:KINDLE -ne "true") { $script:CaseResult = 2; return }
    $v = Get-Volume | Where-Object { $_.FileSystemLabel -like "*Kindle*" } | Select-Object -First 1
    if (-not $v) { $script:CaseResult = $false; return }
    $docs = "{0}:\documents" -f $v.DriveLetter
    $script:CaseResult = (
        (Test-Path "$docs\My Clippings.txt") -and
        (Test-Path "$docs\测试书_B012345678.azw3") -and
        (Test-Path "$docs\测试书_B012345678.sdr\测试书_B012345678.azw3f")
    )
}

function Case-Restart {
    Start-App $false
    $script:CaseResult = (Wait-App)
}

function Case-Session {
    if (-not $Online) { $script:CaseResult = 2; return }
    Start-App $true
    Start-Sleep -Seconds 10
    $p = Get-Process inkbridge -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -like "C:\ib-e2e*" } |
        Select-Object -First 1
    $script:CaseResult = ([bool]$p -and (No-Panic))
}

Run-Case "install" { Case-Install }
Run-Case "launch" { Case-Launch }
Run-Case "kindle" { Case-Kindle }
Run-Case "restart" { Case-Restart }
Run-Case "session" { Case-Session }

Stop-App
exit $script:Fail

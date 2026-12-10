# Validate that the GitHub-hosted Windows runner has an interactive desktop,
# admin rights for VHD mounting, and the tools used by the E2E suite.
$ErrorActionPreference = "Continue"
$Out = Join-Path $env:RUNNER_TEMP "preflight"
New-Item -ItemType Directory -Force -Path $Out | Out-Null
$Report = Join-Path $Out "preflight.txt"

function Line($text) { $text | Tee-Object -FilePath $Report -Append }

Line ("whoami=" + (whoami))
Line ("user_interactive=" + [Environment]::UserInteractive)
Line ("pid_session=" + (Get-Process -Id $PID).SessionId)
Line ("sessions:")
(query session 2>&1) | Tee-Object -FilePath $Report -Append
$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($id)
Line ("admin=" + $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))
Line ("mount_diskimage=" + [bool](Get-Command Mount-DiskImage -ErrorAction SilentlyContinue))
Line ("tar=" + [bool](Get-Command tar -ErrorAction SilentlyContinue))
Line ("free_gb=" + [math]::Round((Get-PSDrive C).Free / 1GB, 1))
Get-CimInstance Win32_VideoController | ForEach-Object {
    Line ("video=" + $_.Name + " " + $_.VideoModeDescription)
}
Get-Process explorer -ErrorAction SilentlyContinue | ForEach-Object {
    Line ("explorer_session=" + $_.SessionId)
}

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
try {
    $bounds = [System.Windows.Forms.Screen]::PrimaryScreen.Bounds
    $bmp = New-Object System.Drawing.Bitmap $bounds.Width, $bounds.Height
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.CopyFromScreen($bounds.Location, [System.Drawing.Point]::Empty, $bounds.Size)
    $bmp.Save((Join-Path $Out "desktop.png"), [System.Drawing.Imaging.ImageFormat]::Png)
    $g.Dispose(); $bmp.Dispose()
    Line "screenshot=ok"
} catch {
    Line ("screenshot=failed " + $_.Exception.Message)
    exit 1
}
exit 0

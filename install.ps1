<#
.SYNOPSIS
    Installs Blurt for the current user.
.DESCRIPTION
    Creates a private Python environment in %LOCALAPPDATA%\Programs\Blurt, adds a Start menu
    shortcut, starts Blurt with Windows (optional) and launches it. No admin rights needed.

    From a clone:   .\install.ps1
    Without a clone: irm https://raw.githubusercontent.com/Albertustico/Blurt/main/install.ps1 | iex
#>
param(
    [switch]$NoAutostart
)
$ErrorActionPreference = 'Stop'
$Repo = 'Albertustico/Blurt'
$Target = Join-Path $env:LOCALAPPDATA 'Programs\Blurt'
$StartMenu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'

function Find-Python {
    # Prefer versions numpy/sounddevice publish wheels for, then whatever is newest.
    $candidates = @(@('py', '-3.13'), @('py', '-3.12'), @('py', '-3.11'), @('py', '-3.10'), @('py', '-3'), @('python'))
    foreach ($candidate in $candidates) {
        $exe = Get-Command $candidate[0] -ErrorAction SilentlyContinue
        if (-not $exe) { continue }
        $pyArgs = @($candidate | Select-Object -Skip 1) + @('-c', 'import sys; print(sys.version_info >= (3, 10))')
        $ErrorActionPreference = 'Continue'  # py.exe writes to stderr for missing versions
        $ok = try { & $exe.Source @pyArgs 2>$null } catch { $null }
        if ($ok -eq 'True') { return @($exe.Source) + @($candidate | Select-Object -Skip 1) }
    }
    return $null
}

$python = Find-Python
if (-not $python) {
    Write-Host 'Python 3.10 or newer is required. Install it with:' -ForegroundColor Yellow
    Write-Host '    winget install Python.Python.3.12'
    exit 1
}

# Use the source next to this script, or download the latest version.
$source = $PSScriptRoot
if (-not $source -or -not (Test-Path (Join-Path $source 'pyproject.toml'))) {
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("blurt-" + [Guid]::NewGuid())
    New-Item -ItemType Directory $tmp | Out-Null
    Write-Host "Downloading $Repo..."
    Invoke-WebRequest "https://github.com/$Repo/archive/refs/heads/main.zip" -OutFile "$tmp\blurt.zip" -UseBasicParsing
    Expand-Archive "$tmp\blurt.zip" $tmp
    $source = (Get-ChildItem $tmp -Directory | Select-Object -First 1).FullName
}

# Stop a running copy so its files can be replaced.
Get-CimInstance Win32_Process -Filter "Name='blurt.exe' OR Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*Programs\Blurt*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

$venv = Join-Path $Target 'venv'
if (-not (Test-Path (Join-Path $venv 'Scripts\python.exe'))) {
    Write-Host 'Creating environment...'
    New-Item -ItemType Directory -Force $Target | Out-Null
    $exe = $python[0]
    $rest = @($python | Select-Object -Skip 1)
    & $exe @rest -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Python environment.' }
}
Write-Host 'Installing...'
& (Join-Path $venv 'Scripts\python.exe') -m pip install --quiet --disable-pip-version-check --upgrade $source
if ($LASTEXITCODE -ne 0) { throw 'pip install failed.' }

$exePath = Join-Path $venv 'Scripts\blurt.exe'
$icon = Join-Path $Target 'blurt.ico'
& (Join-Path $venv 'Scripts\python.exe') -c "from pathlib import Path; from blurt.icons import ensure_ico; ensure_ico(Path(r'$icon'))"

$shell = New-Object -ComObject WScript.Shell
function New-Shortcut([string]$Path, [string]$Arguments = '') {
    $link = $shell.CreateShortcut($Path)
    $link.TargetPath = $exePath
    $link.Arguments = $Arguments
    $link.WorkingDirectory = $Target
    $link.IconLocation = $icon
    $link.Description = 'Hotkey-driven voice notes'
    $link.Save()
}
New-Shortcut (Join-Path $StartMenu 'Blurt.lnk')
$autostart = Join-Path $StartMenu 'Startup\Blurt.lnk'
if ($NoAutostart) { Remove-Item $autostart -ErrorAction SilentlyContinue }
else { New-Shortcut $autostart '--hidden' }

Start-Process $exePath -WorkingDirectory $Target
Write-Host ''
Write-Host 'Blurt is installed and running in the system tray.' -ForegroundColor Green
Write-Host 'Press Ctrl+Shift+Space anywhere to record a note, Enter to save.'

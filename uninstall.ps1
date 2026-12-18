<#
.SYNOPSIS
    Removes Blurt. Your notes in %USERPROFILE%\Blurt are kept unless you pass -RemoveNotes.
#>
param([switch]$RemoveNotes)
$ErrorActionPreference = 'Stop'
$Target = Join-Path $env:LOCALAPPDATA 'Programs\Blurt'
$StartMenu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs'

Get-CimInstance Win32_Process -Filter "Name='blurt.exe' OR Name='pythonw.exe'" |
    Where-Object { $_.CommandLine -like '*Programs\Blurt*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 500

Remove-Item (Join-Path $StartMenu 'Blurt.lnk'), (Join-Path $StartMenu 'Startup\Blurt.lnk') -ErrorAction SilentlyContinue
Remove-Item $Target -Recurse -Force -ErrorAction SilentlyContinue

if ($RemoveNotes) {
    Remove-Item (Join-Path $env:USERPROFILE 'Blurt') -Recurse -Force -ErrorAction SilentlyContinue
    Write-Host 'Blurt and all notes removed.'
} else {
    Write-Host "Blurt removed. Your notes are still in $env:USERPROFILE\Blurt."
}

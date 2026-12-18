<#
  Transcribes a 16 kHz mono WAV file with the Windows desktop speech recogniser
  (System.Speech) and writes the text to stdout as UTF-8. Runs fully offline.

  Usage: stt.ps1 <wav> [culture] [durationSeconds]
  Exit code 2: no speech recogniser is installed.
#>
param(
    [Parameter(Mandatory)][string]$Wav,
    [string]$Culture = 'en-US',
    [double]$Duration = 60
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech

$installed = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
$info = $installed | Where-Object { $_.Culture.Name -eq $Culture } | Select-Object -First 1
if (-not $info) {
    $lang = $Culture.Split('-')[0]
    $info = $installed | Where-Object { $_.Culture.TwoLetterISOLanguageName -eq $lang } | Select-Object -First 1
}
if (-not $info) { $info = $installed | Select-Object -First 1 }
if (-not $info) { exit 2 }

$engine = New-Object System.Speech.Recognition.SpeechRecognitionEngine($info.Id)
try {
    $engine.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
    $engine.SetInputToWaveFile($Wav)
    $engine.InitialSilenceTimeout = [TimeSpan]::FromSeconds(5)
    $engine.BabbleTimeout = [TimeSpan]::Zero
    $engine.EndSilenceTimeout = [TimeSpan]::FromMilliseconds(400)

    # Recognize() returns one phrase at a time; stop once the file is consumed or nothing advances.
    $phrases = New-Object System.Collections.Generic.List[string]
    $last = -1.0
    for ($i = 0; $i -lt 500; $i++) {
        $result = $engine.Recognize()
        if ($result) { $phrases.Add($result.Text) }
        $position = $engine.AudioPosition.TotalSeconds
        if ($position -ge $Duration -or $position -le $last) { break }
        $last = $position
    }
    Write-Output ($phrases -join ' ')
}
finally {
    $engine.Dispose()
}

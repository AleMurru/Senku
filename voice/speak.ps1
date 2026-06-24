<#
  speak.ps1 — TTS di Jarvis via ElevenLabs.
  Legge ELEVENLABS_API_KEY (e opzionale ELEVENLABS_VOICE_ID) dal .env del progetto.

  Uso:
    .\voice\speak.ps1 -Text "Ciao, sono Jarvis"                 # usa ELEVENLABS_VOICE_ID dal .env
    .\voice\speak.ps1 -Text "..." -VoiceId <id>                 # voce specifica
    .\voice\speak.ps1 -Text "..." -VoiceId <id> -OutFile out.mp3 -NoPlay
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Text,
    [string]$VoiceId,
    [string]$Model = "eleven_multilingual_v2",
    [string]$OutFile,
    [switch]$NoPlay
)
$ErrorActionPreference = "Stop"
$Root    = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $Root ".env"

function Get-EnvVal($name) {
    $line = Get-Content $envPath | Where-Object { $_ -match "^$name=" } | Select-Object -First 1
    if ($line) { return ($line -replace "^$name=","").Trim() }
    return $null
}

$key = Get-EnvVal "ELEVENLABS_API_KEY"
if (-not $key) { throw "ELEVENLABS_API_KEY mancante nel .env" }
if (-not $VoiceId) { $VoiceId = Get-EnvVal "ELEVENLABS_VOICE_ID" }
if (-not $VoiceId) { throw "VoiceId non fornito e ELEVENLABS_VOICE_ID vuoto nel .env" }
if (-not $OutFile) { $OutFile = Join-Path $env:TEMP ("jarvis_tts_{0}.mp3" -f (Get-Date -Format 'HHmmssfff')) }

$uri  = "https://api.elevenlabs.io/v1/text-to-speech/$VoiceId" + "?output_format=mp3_44100_128"
$bodyObj = @{ text = $Text; model_id = $Model }
$bodyJson = $bodyObj | ConvertTo-Json -Compress
# encode UTF-8 per preservare gli accenti
$bodyBytes = [System.Text.Encoding]::UTF8.GetBytes($bodyJson)

Invoke-WebRequest -Uri $uri -Method Post -Headers @{ "xi-api-key" = $key } `
    -ContentType "application/json; charset=utf-8" -Body $bodyBytes -OutFile $OutFile | Out-Null
Write-Output "Audio salvato: $OutFile"

if (-not $NoPlay) {
    Add-Type -AssemblyName PresentationCore
    $mp = New-Object System.Windows.Media.MediaPlayer
    $mp.Open([uri]$OutFile)
    $t = 0
    while (-not $mp.NaturalDuration.HasTimeSpan -and $t -lt 50) { Start-Sleep -Milliseconds 100; $t++ }
    $mp.Play()
    $durMs = if ($mp.NaturalDuration.HasTimeSpan) { $mp.NaturalDuration.TimeSpan.TotalMilliseconds } else { 4000 }
    Start-Sleep -Milliseconds ([int]$durMs + 600)
    $mp.Stop(); $mp.Close()
    Write-Output "Riprodotto."
}

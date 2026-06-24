<#
  jarvis-voice.ps1 — LOOP VOCALE completo di Jarvis (voce -> voce).

  Pipeline: microfono --(whisper.cpp)--> testo --(corsia veloce, Cerebras)--> risposta --(ElevenLabs)--> voce.
  Una singola interazione per invocazione (premi invio / lancia -> parla -> Jarvis risponde a voce).

  Uso:
    .\bin\jarvis-voice.ps1                 # ascolta 5s dal mic, risponde a voce
    .\bin\jarvis-voice.ps1 -Seconds 7
    .\bin\jarvis-voice.ps1 -Backend ollama # usa il fallback locale invece di Cerebras
    .\bin\jarvis-voice.ps1 -FromWav x.mp3  # test: usa un file audio invece del microfono

  Componenti: stt\listen.ps1 (STT) + bin\jarvis-chat.ps1 (cervello veloce + voce).
#>
[CmdletBinding()]
param(
    [int]$Seconds = 5,
    [ValidateSet("ollama","cerebras")][string]$Backend = "cerebras",
    [string]$FromWav,
    [switch]$NoSpeak
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

# 1) ASCOLTA
if (-not $FromWav) { Write-Output "[Jarvis in ascolto per $Seconds secondi... parla ora]" }
$listenArgs = @{}
if ($FromWav) { $listenArgs.FromWav = $FromWav } else { $listenArgs.Seconds = $Seconds }
$heard = & (Join-Path $Root 'stt\listen.ps1') @listenArgs

if (-not $heard) {
    Write-Output "Non ho sentito nulla."
    return
}
Write-Output "Tu: $heard"

# 2) PENSA + 3) PARLA (corsia veloce, con voce)
$chatArgs = @{ Backend = $Backend; Ask = $heard }
if ($NoSpeak) { $chatArgs.NoSpeak = $true }
& (Join-Path $Root 'bin\jarvis-chat.ps1') @chatArgs

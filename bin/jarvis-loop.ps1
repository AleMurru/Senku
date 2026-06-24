<#
  jarvis-loop.ps1 — CONVERSAZIONE VOCALE CONTINUA con Jarvis.

  Ciclo: ascolta (VAD, si ferma quando taci) -> Jarvis risponde a voce -> riascolta.
  Mantiene la MEMORIA dei turni nella sessione (multi-turno).
  Per uscire: di' "esci" / "ferma" / "stop" / "basta" / "arrivederci", oppure premi Ctrl+C.

  Uso:
    .\bin\jarvis-loop.ps1                 # conversazione continua (Cerebras + VAD + voce)
    .\bin\jarvis-loop.ps1 -Backend ollama # fallback locale
    .\bin\jarvis-loop.ps1 -NoVad -Seconds 6   # ascolto a durata fissa invece del VAD

  Componenti: stt\listen.ps1 (STT/VAD) + bin\jarvis-router.ps1 (instrada chat vs lettura-Codex)
              -> bin\jarvis-chat.ps1 (cervello veloce) oppure bin\jarvis.ps1 -Ask (Codex read-only).
#>
[CmdletBinding()]
param(
    [ValidateSet("ollama","cerebras")][string]$Backend = "cerebras",
    [switch]$NoVad,
    [int]$Seconds = 6,
    [int]$MaxSeconds = 12
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

# Console in UTF-8: evita il mojibake nel display della trascrizione (es. "├¿" al posto di "è").
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8; chcp 65001 | Out-Null } catch {}

# File di storia per QUESTA sessione (memoria multi-turno); ripartito a ogni avvio.
$hist = Join-Path $env:TEMP ("jarvis_session_{0}.json" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
$exitPattern = '^\s*(esci|stop|ferma(ti)?|chiudi|basta|arrivederci|stai zitto)\b'

Write-Output "=== Jarvis in ascolto (conversazione continua). Di' 'esci' per terminare. ==="

while ($true) {
    Write-Output ""
    Write-Output "[parla...]"
    $listenArgs = @{ MaxSeconds = $MaxSeconds }
    if ($NoVad) { $listenArgs = @{ NoVad = $true; Seconds = $Seconds } }
    $heard = & (Join-Path $Root 'stt\listen.ps1') @listenArgs

    if (-not $heard) { Write-Output "(non ho sentito nulla)"; continue }
    Write-Output "Tu: $heard"

    if ($heard -match $exitPattern) {
        & (Join-Path $Root 'bin\jarvis-chat.ps1') -Backend $Backend -Ask "L'utente sta chiudendo la conversazione. Salutalo brevemente." -HistoryFile $hist
        Write-Output "=== Conversazione terminata. ==="
        break
    }

    & (Join-Path $Root 'bin\jarvis-router.ps1') -Backend $Backend -Text $heard -HistoryFile $hist
}

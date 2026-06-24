<#
  listen.ps1 — STT di Jarvis (input vocale) via whisper.cpp locale.

  Registra dal microfono e trascrive con whisper.cpp (modello multilingue, italiano).
  Stampa SOLO il testo trascritto su stdout. Niente Python, niente cloud.

  Modalita' di ascolto:
    - VAD (default): registra finche' smetti di parlare (silenzio prolungato) -> ascolto naturale.
    - Durata fissa (-NoVad): registra esattamente -Seconds secondi.

  Uso:
    .\stt\listen.ps1                      # ascolto con VAD (si ferma quando taci)
    .\stt\listen.ps1 -NoVad -Seconds 5    # ascolto a durata fissa
    .\stt\listen.ps1 -FromWav x.mp3       # trascrive un file invece del mic (test)
    .\stt\listen.ps1 -Keep                # non cancella il WAV (debug)

  Dipendenze: ffmpeg su PATH, stt\bin\Release\whisper-cli.exe, stt\models\ggml-base.bin.
#>
[CmdletBinding()]
param(
    [int]$Seconds = 5,                 # usato solo con -NoVad
    [switch]$NoVad,                    # disattiva il VAD -> durata fissa
    [int]$MaxSeconds = 12,             # tetto massimo di registrazione (rete di sicurezza)
    [double]$SilenceDur = 1.0,         # secondi di silenzio che chiudono la frase
    [int]$SilenceDb = -35,             # soglia di silenzio in dB (piu' negativo = piu' sensibile)
    [string]$Device = '@device_cm_{33D9A762-90C8-11D0-BD43-00A0C911CE86}\wave_{2B744C9D-BCD4-4088-AD6F-0AEE64E11701}',
    [string]$Model,
    [string]$FromWav,
    [switch]$Keep
)
$ErrorActionPreference = "Stop"
$SttRoot = $PSScriptRoot
$cli = Join-Path $SttRoot "bin\Release\whisper-cli.exe"
if (-not $Model) { $Model = Join-Path $SttRoot "models\ggml-base.bin" }
if (-not (Test-Path $cli))   { throw "whisper-cli non trovato: $cli" }
if (-not (Test-Path $Model)) { throw "modello non trovato: $Model" }

$wav = Join-Path $env:TEMP ("jarvis_in_{0}.wav" -f (Get-Date -Format 'HHmmssfff'))

if ($FromWav) {
    # Sorgente da file: converti qualsiasi audio in WAV 16kHz mono.
    if (-not (Test-Path $FromWav)) { throw "File audio non trovato: $FromWav" }
    cmd /c "ffmpeg -hide_banner -loglevel error -y -i `"$FromWav`" -ar 16000 -ac 1 `"$wav`"" 2>$null
}
elseif ($NoVad) {
    # Durata fissa.
    cmd /c "ffmpeg -hide_banner -loglevel error -y -f dshow -t $Seconds -i audio=`"$Device`" -ar 16000 -ac 1 `"$wav`"" 2>$null
}
else {
    # VAD: registrazione continua (cap a MaxSeconds) che si ferma al primo silenzio DOPO il parlato.
    # ffmpeg logga silence_start/silence_end su stderr; mando 'q' allo stdin per chiudere il file in modo pulito.
    $args = "-hide_banner -f dshow -t $MaxSeconds -i audio=`"$Device`" " +
            "-af silencedetect=noise=${SilenceDb}dB:d=$SilenceDur -ar 16000 -ac 1 -y `"$wav`""
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = "ffmpeg"
    $psi.Arguments = $args
    $psi.RedirectStandardError = $true
    $psi.RedirectStandardInput = $true
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $proc = [System.Diagnostics.Process]::Start($psi)

    $spoke = $false
    while (-not $proc.HasExited) {
        $line = $proc.StandardError.ReadLine()
        if ($null -eq $line) { break }                       # stream chiuso = ffmpeg terminato (cap raggiunto)
        if ($line -match 'silence_end')   { $spoke = $true }  # ha smesso un silenzio -> stai parlando
        elseif ($line -match 'silence_start' -and $spoke) {   # silenzio dopo il parlato -> frase finita
            try { $proc.StandardInput.WriteLine('q') } catch {}
            break
        }
    }
    if (-not $proc.HasExited) {
        try { $proc.StandardInput.WriteLine('q') } catch {}
        if (-not $proc.WaitForExit(5000)) { $proc.Kill() }
    }
}

if (-not (Test-Path $wav)) { throw "Audio non prodotto (microfono/Device o file sorgente corretto?)." }

# Trascrivi (no timestamps). whisper.cpp scrive il testo su stdout.
$raw = cmd /c "`"$cli`" -m `"$Model`" -l it -nt -f `"$wav`" 2>nul"

# Pulisci: unisci righe, rimuovi marker tipo [BLANK_AUDIO]/(silenzio), normalizza spazi.
$text = ($raw -join ' ') -replace '\[[^\]]*\]','' -replace '\([^\)]*\)',''
$text = ($text -replace '\s+',' ').Trim()

if (-not $Keep) { Remove-Item $wav -ErrorAction SilentlyContinue }
Write-Output $text

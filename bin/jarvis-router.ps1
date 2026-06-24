<#
  jarvis-router.ps1 — ROUTER tra corsia VELOCE (chiacchiera), corsia PESANTE (Codex, lettura)
                       e AZIONI OS locali (apri app).

  Per ogni frase dell'utente:
    1. CLASSIFICA l'intent con una mini-chiamata a Cerebras: 'chat' | 'read' | 'action'.
    2. INSTRADA:
       - chat   -> bin\jarvis-chat.ps1 (cervello veloce + memoria + voce). Comportamento attuale.
       - read   -> filler vocale + bin\jarvis.ps1 -Ask (Codex READ-ONLY) -> pronuncia il risultato.
       - action -> apre un'APP della whitelist config\apps.json via Start-Process (processo STACCATO,
                   sopravvive: NON e' figlio di Codex). Conferma vocale solo se l'app ha "confirm":true.

  SICUREZZA:
    - Niente comandi arbitrari: l'LLM/router sceglie SOLO una chiave del registro config\apps.json.
    - Azioni reversibili (apri app) partono dirette; il gate di conferma VOCALE (Confirm-Action) e' una
      funzione riutilizzabile, attiva su app con "confirm":true e (in futuro) sulle azioni irreversibili.
    - Le azioni verso il mondo via connettore (invio mail) NON sono ancora qui: cadono in 'chat'.

  Uso:
    .\bin\jarvis-router.ps1 -Text "ciao come va"            # -> chat
    .\bin\jarvis-router.ps1 -Text "leggi le ultime mail"    # -> read (Codex)
    .\bin\jarvis-router.ps1 -Text "apri chrome"             # -> action (Start-Process)
    .\bin\jarvis-router.ps1 -Text "..." -HistoryFile <json> # memoria multi-turno condivisa
    .\bin\jarvis-router.ps1 -Text "..." -DryRun             # stampa la decisione (e l'app risolta), non agisce
    .\bin\jarvis-router.ps1 -Text "..." -AutoConfirm        # salta il gate vocale (per test non interattivi)
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Text,
    [ValidateSet("ollama","cerebras")][string]$Backend = "cerebras",
    [string]$HistoryFile,
    [int]$MaxTurns = 8,
    [switch]$NoSpeak,
    [switch]$DryRun,
    [switch]$AutoConfirm
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $Root ".env"

function Get-EnvVal($name) {
    if (-not (Test-Path $envPath)) { return $null }
    $line = Get-Content $envPath | Where-Object { $_ -match "^$name=" } | Select-Object -First 1
    if ($line) { return ($line -replace "^$name=","").Trim() }
    return $null
}

# POST JSON con risposta forzata UTF-8 (come in jarvis-chat.ps1: PS 5.1 altrimenti -> mojibake).
function Invoke-JsonUtf8($uri, $bytes, $headers) {
    $r = Invoke-WebRequest -Uri $uri -Method Post -Body $bytes `
        -ContentType "application/json; charset=utf-8" -Headers $headers -TimeoutSec 120 -UseBasicParsing
    $txt = [System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray())
    return ($txt | ConvertFrom-Json)
}

function Say($t) { if (-not $NoSpeak) { & (Join-Path $Root 'voice\speak.ps1') -Text $t | Out-Null } }

# ---------- 1. CLASSIFICAZIONE INTENT ----------
# Default SICURO: in caso di dubbio o errore -> 'chat' (mai dispatchare Codex/azioni per sbaglio).
function Get-Intent($utterance) {
    # Prompt CONCISO senza few-shot: con gpt-oss-120b basta e avanza (testato), meno token e meno latenza.
    $sys = @"
Classifica il messaggio dell'utente in UNA parola: chat, read o action.
- action = aprire/avviare/lanciare un'app o programma sul computer (es. apri Chrome, lancia Spotify, avvia il blocco note).
- read   = leggere/consultare fonti o dati freschi: email, triage della posta, note del vault Obsidian, ricerca web, calendario reale, riassumere un file.
- chat   = tutto il resto (chiacchiera, opinioni, domande sui suoi impegni). Anche inviare mail o creare eventi via connettore: per ora chat.
Rispondi SOLO con: chat, read o action. Nessun'altra parola.
"@
    $msgs = @(
        @{ role = "system"; content = $sys },
        @{ role = "user"; content = $utterance }
    )
    try {
        if ($Backend -eq "ollama") {
            $payload = @{ model = "qwen2.5:7b-instruct"; stream = $false; keep_alive = -1
                messages = $msgs; options = @{ num_predict = 8; temperature = 0 } } | ConvertTo-Json -Depth 6
            $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
            $resp = Invoke-JsonUtf8 "http://127.0.0.1:11434/api/chat" $bytes @{}
            $out = "$($resp.message.content)"
        } else {
            $key = Get-EnvVal "CEREBRAS_API_KEY"
            if (-not $key) { return "chat" }
            $baseUrl = Get-EnvVal "CEREBRAS_BASE_URL"; if (-not $baseUrl) { $baseUrl = "https://api.cerebras.ai/v1" }
            $m = Get-EnvVal "CEREBRAS_MODEL"; if (-not $m) { $m = "gpt-oss-120b" }
            # gpt-oss-120b e' un reasoning model: con pochi max_tokens il content resta VUOTO
            # (tutto in 'reasoning', finish_reason=length). reasoning_effort=low + ~30 token bastano.
            $payload = @{ model = $m; stream = $false; messages = $msgs
                max_tokens = 30; temperature = 0; reasoning_effort = "low" } | ConvertTo-Json -Depth 6
            $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
            $resp = Invoke-JsonUtf8 "$baseUrl/chat/completions" $bytes @{ Authorization = "Bearer $key" }
            $out = "$($resp.choices[0].message.content)"
        }
    } catch {
        # Default SICURO su 'chat', ma NON in silenzio: un 429/timeout non deve sembrare una decisione del modello.
        Write-Warning ("[router] classificazione fallita ({0}) -> fallback 'chat'" -f $_.Exception.Message)
        return "chat"
    }
    $out = "$out".ToLower()
    if ($out -match "action") { return "action" }
    if ($out -match "read")   { return "read" }
    return "chat"
}

# ---------- multi-turno condiviso: append manuale alla stessa storia usata da jarvis-chat ----------
function Add-Turn($userText, $assistantText) {
    if (-not $HistoryFile) { return }
    $hist = @()
    if (Test-Path $HistoryFile) {
        try {
            $loaded = Get-Content -Raw -Encoding UTF8 $HistoryFile | ConvertFrom-Json
            foreach ($t in @($loaded)) { if ($t.role -and $t.content) { $hist += @{ role = "$($t.role)"; content = "$($t.content)" } } }
        } catch { $hist = @() }
    }
    $hist += @{ role = "user"; content = $userText }
    $hist += @{ role = "assistant"; content = $assistantText }
    $maxMsgs = $MaxTurns * 2
    if ($hist.Count -gt $maxMsgs) { $hist = $hist[($hist.Count - $maxMsgs)..($hist.Count - 1)] }
    ($hist | ConvertTo-Json -Depth 5) | Out-File -FilePath $HistoryFile -Encoding UTF8
}

# ---------- gate di conferma VOCALE (riutilizzabile: app sensibili ora, azioni irreversibili in futuro) ----------
# Ritorna $true se l'utente conferma. In DryRun/-AutoConfirm/-NoSpeak ritorna in base ai flag.
function Confirm-Action($descrizione) {
    if ($AutoConfirm) { return $true }
    Say "$descrizione. Confermo?"
    Write-Output "[router] in attesa di conferma vocale: '$descrizione. Confermo?'"
    $reply = & (Join-Path $Root 'stt\listen.ps1') -MaxSeconds 6
    Write-Output "[router] risposta: $reply"
    return ($reply -match '(?i)^\s*(s[iì]\b|ok\b|certo|conferm|vai|procedi|esatto|d''accordo|fallo)')
}

# ---------- risoluzione app dalla whitelist ----------
function Resolve-App($utterance) {
    $cfgPath = Join-Path $Root 'config\apps.json'
    if (-not (Test-Path $cfgPath)) { return $null }
    $cfg = Get-Content -Raw -Encoding UTF8 $cfgPath | ConvertFrom-Json
    $u = $utterance.ToLower()
    $best = $null; $bestLen = 0
    foreach ($key in $cfg.apps.PSObject.Properties.Name) {
        $app = $cfg.apps.$key
        foreach ($al in @($app.aliases)) {
            $a = "$al".ToLower()
            if ($a -and $u.Contains($a) -and $a.Length -gt $bestLen) {
                $best = $app | Add-Member -NotePropertyName key -NotePropertyValue $key -PassThru -Force
                $bestLen = $a.Length
            }
        }
    }
    return $best
}

function Get-AppList() {
    $cfgPath = Join-Path $Root 'config\apps.json'
    if (-not (Test-Path $cfgPath)) { return "" }
    $cfg = Get-Content -Raw -Encoding UTF8 $cfgPath | ConvertFrom-Json
    return (($cfg.apps.PSObject.Properties.Name | ForEach-Object { $cfg.apps.$_.label }) -join ", ")
}

# ============================================================
$intent = Get-Intent $Text
Write-Output ("[router] intent = {0}" -f $intent)

if ($intent -eq "action") {
    $app = Resolve-App $Text
    if (-not $app) {
        $msg = "Non ho un'app registrata per questa richiesta. Conosco: " + (Get-AppList) + "."
        Write-Output "[router] app non risolta"
        if (-not $DryRun) { Write-Output "Jarvis: $msg"; Say $msg; Add-Turn $Text $msg }
        return
    }
    Write-Output ("[router] app risolta = {0} (target {1}, confirm {2})" -f $app.label, $app.target, $app.confirm)
    if ($DryRun) { return }

    if ($app.confirm -and -not (Confirm-Action ("Sto per aprire " + $app.label))) {
        $msg = "Ok, ho annullato."; Write-Output "Jarvis: $msg"; Say $msg; Add-Turn $Text $msg; return
    }
    try {
        Start-Process -FilePath $app.target -ErrorAction Stop
        $msg = "Fatto, ho aperto " + $app.label + "."
    } catch {
        $msg = "Non sono riuscito ad aprire " + $app.label + ": l'eseguibile non e' stato trovato."
    }
    Write-Output "Jarvis: $msg"; Say $msg; Add-Turn $Text $msg
    return
}

if ($DryRun) { return }

if ($intent -eq "read") {
    # Codex ha cold-start ~11-16s: copri l'attesa con un filler vocale immediato.
    $filler = "Ok, ci penso un attimo."
    Write-Output "Jarvis: $filler"; Say $filler

    # Codex READ-ONLY (sola lettura, nessuna scrittura). -NoSpeak: la voce la diamo noi.
    $raw = & (Join-Path $Root 'bin\jarvis.ps1') -Ask $Text -NoSpeak
    $answer = (@($raw) -join "`n").Trim()
    $answer = $answer -replace '(?s)^.*?Jarvis:\s*',''   # togli il prefisso "Jarvis: " di jarvis.ps1
    if (-not $answer) { $answer = "Non sono riuscito a recuperare la risposta." }

    Write-Output "Jarvis: $answer"
    if (-not $NoSpeak) {
        $spoken = $answer -replace '\*\*','' -replace '(?m)^\s*#{1,6}\s*','' -replace '`','' -replace '(?m)^\s*[-*]\s+','' -replace '\*',''
        Say $spoken
    }
    Add-Turn $Text $answer
}
else {
    # chat: delega al cervello veloce (gestisce persona, stato, memoria e voce da solo).
    $chatArgs = @{ Backend = $Backend; Ask = $Text }
    if ($HistoryFile) { $chatArgs.HistoryFile = $HistoryFile; $chatArgs.MaxTurns = $MaxTurns }
    if ($NoSpeak)     { $chatArgs.NoSpeak = $true }
    & (Join-Path $Root 'bin\jarvis-chat.ps1') @chatArgs
}

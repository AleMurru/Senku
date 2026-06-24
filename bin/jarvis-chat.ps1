<#
  jarvis-chat.ps1 â€” CORSIA VELOCE di Jarvis (conversazione).

  Cervello veloce: due backend intercambiabili (parametro -Backend):
    - ollama   : modello locale (qwen2.5:7b-instruct) via Ollama. Gratis, ~0.6s a caldo. Default.
    - cerebras : inferenza cloud OpenAI-compatibile (es. gpt-oss-120b). Free tier 1M token/giorno,
                 velocissima (1800+ tok/s) e molto piu' intelligente del 7B locale.
  NON usa Codex: questa corsia serve a chiacchierare e leggere lo stato (commissioni/tasks).
  I task pesanti (mail, triage, azioni) restano su Codex via bin\jarvis.ps1 -Ask / -Agent.

  Uso:
    .\bin\jarvis-chat.ps1 -Warm                              # (solo ollama) preload modello in VRAM
    .\bin\jarvis-chat.ps1 -Ask "che devo fare oggi?"        # backend di default (ollama)
    .\bin\jarvis-chat.ps1 -Backend cerebras -Ask "..."      # backend cloud Cerebras
    .\bin\jarvis-chat.ps1 -Ask "..." -NoSpeak               # solo testo

  Config .env (per il backend cerebras):
    CEREBRAS_API_KEY=...                 # da https://cloud.cerebras.ai (free, no carta)
    CEREBRAS_MODEL=gpt-oss-120b          # opzionale (default gpt-oss-120b); verifica l'ID in console
    CEREBRAS_BASE_URL=https://api.cerebras.ai/v1   # opzionale
#>
[CmdletBinding()]
param(
    [string]$Ask,
    [switch]$Warm,
    [ValidateSet("ollama","cerebras")][string]$Backend = "cerebras",
    [string]$Model,                                   # override del modello (qualsiasi backend)
    [string]$OllamaUrl = "http://127.0.0.1:11434",
    [string]$HistoryFile,             # se fornito: conversazione multi-turno (carica turni precedenti, salva i nuovi)
    [int]$MaxTurns = 8,               # quanti turni passati tenere nel contesto
    [switch]$NoSpeak,
    [int]$MaxTokens = 220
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

# POST JSON con decodifica della risposta forzata a UTF-8 (PS 5.1 altrimenti usa Latin-1 -> mojibake)
function Invoke-JsonUtf8($uri, $bytes, $headers) {
    $r = Invoke-WebRequest -Uri $uri -Method Post -Body $bytes `
        -ContentType "application/json; charset=utf-8" -Headers $headers -TimeoutSec 120 -UseBasicParsing
    $txt = [System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray())
    return ($txt | ConvertFrom-Json)
}

# ---------- WARM (solo ollama): carica il modello in VRAM e lo tiene residente ----------
if ($Warm) {
    if ($Backend -ne "ollama") { Write-Output "-Warm ha senso solo con -Backend ollama (il cloud non ha cold-load)."; return }
    $m = if ($Model) { $Model } else { "qwen2.5:7b-instruct" }
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $body = @{ model = $m; prompt = "ok"; stream = $false; keep_alive = -1; options = @{ num_predict = 1 } } | ConvertTo-Json
    Invoke-RestMethod -Uri "$OllamaUrl/api/generate" -Method Post -Body $body -ContentType "application/json" -TimeoutSec 120 | Out-Null
    $sw.Stop()
    Write-Output ("Modello '{0}' caldo e residente in VRAM ({1}s)." -f $m, [math]::Round($sw.Elapsed.TotalSeconds,1))
    return
}

if (-not $Ask) { throw "Niente da fare: usa -Ask `"...`" oppure -Warm." }

# ---------- Contesto di stato: inietta i file state\*.md (commissioni, tasks) ----------
$stateDir = Join-Path $Root "state"
$stateBlock = ""
if (Test-Path $stateDir) {
    Get-ChildItem -Path $stateDir -Filter *.md -ErrorAction SilentlyContinue | ForEach-Object {
        $stateBlock += "`n--- $($_.Name) ---`n" + (Get-Content -Raw -Encoding UTF8 $_.FullName)
    }
}
$oggi = Get-Date -Format "dddd d MMMM yyyy"

$system = @"
Sei Jarvis, l'assistente personale di Alessandro. Parli SEMPRE in italiano.
Sei conciso e diretto: rispondi come se parlassi ad alta voce, frasi brevi, niente markdown,
niente elenchi numerati lunghi, niente emoji. Massimo 2-3 frasi salvo richiesta esplicita.
Oggi e' $oggi.
Questa e' una conversazione veloce: se la richiesta e' un compito pesante (leggere/inviare email,
fare il triage, agire verso l'esterno) NON inventare risultati: di' che lo passi alla modalita' Codex.
NON sei una fonte di conoscenza generale: se non sai un fatto, o non e' presente nello stato qui sotto,
dillo apertamente e di' che lo verifichi con Codex/web. NON inventare MAI date, nomi, numeri, eventi o link.
Meglio dire "non lo so" che dare una risposta inventata.
Conosci lo stato corrente di Alessandro qui sotto (impegni e task). Usalo come unica verita' sui suoi impegni.
=== STATO ===$stateBlock
=== FINE STATO ===
"@

# Storia conversazione (multi-turno): carica i turni precedenti se -HistoryFile.
$history = @()
if ($HistoryFile -and (Test-Path $HistoryFile)) {
    try {
        $loaded = Get-Content -Raw -Encoding UTF8 $HistoryFile | ConvertFrom-Json
        foreach ($t in @($loaded)) { if ($t.role -and $t.content) { $history += @{ role = "$($t.role)"; content = "$($t.content)" } } }
    } catch { $history = @() }
}

$messages = @(@{ role = "system"; content = $system }) + $history + @(@{ role = "user"; content = $Ask })

# ---------- Chiamata al backend ----------
$sw = [System.Diagnostics.Stopwatch]::StartNew()

if ($Backend -eq "ollama") {
    $m = if ($Model) { $Model } else { "qwen2.5:7b-instruct" }
    $payload = @{
        model = $m; stream = $false; keep_alive = -1
        messages = $messages
        options = @{ num_predict = $MaxTokens; temperature = 0.15 }
    } | ConvertTo-Json -Depth 6
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
    $resp = Invoke-JsonUtf8 "$OllamaUrl/api/chat" $bytes @{}
    $answer = $resp.message.content
    $usedModel = $m
}
else {  # cerebras (OpenAI-compatibile)
    $key = Get-EnvVal "CEREBRAS_API_KEY"
    if (-not $key) { throw "CEREBRAS_API_KEY mancante nel .env. Prendi una key gratis su https://cloud.cerebras.ai" }
    $baseUrl = Get-EnvVal "CEREBRAS_BASE_URL"; if (-not $baseUrl) { $baseUrl = "https://api.cerebras.ai/v1" }
    $m = if ($Model) { $Model } else { $cm = Get-EnvVal "CEREBRAS_MODEL"; if ($cm) { $cm } else { "gpt-oss-120b" } }
    $payload = @{
        model = $m; stream = $false
        messages = $messages
        max_tokens = $MaxTokens; temperature = 0.15
    } | ConvertTo-Json -Depth 6
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($payload)
    $resp = Invoke-JsonUtf8 "$baseUrl/chat/completions" $bytes @{ Authorization = "Bearer $key" }
    $answer = $resp.choices[0].message.content
    $usedModel = $m
}

$sw.Stop()
if ($answer) {
    # normalizza spazi unicode (nbsp, narrow no-break, thin, figure space) -> spazio normale.
    # In PS 5.1 le doppie virgolette NON interpretano \u: la sequenza arriva testuale al motore regex .NET, che la risolve.
    $sp = @([char]0x00A0,[char]0x202F,[char]0x2009,[char]0x2007); foreach($x in $sp){ $answer = $answer.Replace([string]$x, ' ') }; $answer = $answer.Trim()
}
if (-not $answer) { $answer = "Non ho prodotto una risposta." }

# Salva la storia aggiornata (multi-turno), tenendo solo gli ultimi MaxTurns scambi.
if ($HistoryFile) {
    $history += @{ role = "user"; content = $Ask }
    $history += @{ role = "assistant"; content = $answer }
    $maxMsgs = $MaxTurns * 2
    if ($history.Count -gt $maxMsgs) { $history = $history[($history.Count - $maxMsgs)..($history.Count - 1)] }
    ($history | ConvertTo-Json -Depth 5) | Out-File -FilePath $HistoryFile -Encoding UTF8
}

Write-Output ("Jarvis [{0}/{1}] ({2}s): {3}" -f $Backend, $usedModel, [math]::Round($sw.Elapsed.TotalSeconds,2), $answer)

if (-not $NoSpeak) {
    # Pulisci il markdown: il TTS leggerebbe '*', '#', '`' ad alta voce.
    $spoken = $answer -replace '\*\*','' -replace '(?m)^\s*#{1,6}\s*','' -replace '`','' -replace '(?m)^\s*[-*]\s+','' -replace '\*',''
    & (Join-Path $Root 'voice\speak.ps1') -Text $spoken | Out-Null
}



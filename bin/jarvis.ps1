<#
  jarvis.ps1 — launcher del motore Jarvis (Codex headless / interattivo)

  Uso:
    .\bin\jarvis.ps1                      # sessione INTERATTIVA (azioni in uscita previa conferma)
    .\bin\jarvis.ps1 -Task "..."         # task HEADLESS sola lettura (think/leggi, nessuna scrittura)
    .\bin\jarvis.ps1 -Agent daily-triage # esegue un SUBAGENT da agents\<nome>.md (può scrivere nel progetto)
    .\bin\jarvis.ps1 -Ask "..."          # CONVERSAZIONE: Jarvis risponde e PRONUNCIA la risposta (voce)
                                          #   -NoSpeak per solo testo; -Reasoning low|medium|high|xhigh

  Sicurezza:
    - Task  -> sandbox read-only: legge e ragiona, non scrive su disco.
    - Agent -> sandbox workspace-write: può scrivere SOLO dentro la cartella di progetto (es. briefing.md).
               Il divieto di azioni verso il mondo (invio mail, eventi calendar) è COMPORTAMENTALE,
               imposto dal file-ruolo + AGENTS.md (il sandbox non blocca i tool dei plugin).
    - Interattivo -> workspace-write, approval 'on-request' (ti chiede l'OK prima di agire).
#>
[CmdletBinding()]
param(
    [string]$Task,
    [string]$Agent,
    [string]$Ask,
    [string]$Reasoning = "low",
    [switch]$NoSpeak
)
$ErrorActionPreference = "Stop"

$Codex = 'C:\Users\aless\AppData\Local\OpenAI\Codex\bin\codex.exe'
$Root  = Split-Path -Parent $PSScriptRoot   # cartella di progetto (parent di bin\)

if (-not (Test-Path $Codex)) { throw "codex.exe non trovato in: $Codex" }

if ($Ask) {
    # CONVERSAZIONE: risposta headless sola lettura + voce. Corsia "veloce" (reasoning basso).
    # -o cattura SOLO il messaggio finale dell'agente, senza rumore di teardown.
    $ansFile = Join-Path $env:TEMP ("jarvis_ans_{0}.txt" -f (Get-Date -Format 'HHmmssfff'))
    $prompt = "Rispondi in italiano, conciso e adatto a essere letto ad alta voce (niente elenchi lunghi, niente markdown). Domanda: $Ask"
    $prompt | & $Codex exec -C $Root -s read-only --skip-git-repo-check -c model_reasoning_effort="$Reasoning" -o $ansFile | Out-Null
    # -Encoding UTF8: il file di Codex e' UTF-8; senza, PS 5.1 lo legge come ANSI -> mojibake sugli accenti (poi nel TTS).
    $answer = (Get-Content -Raw -Encoding UTF8 $ansFile -ErrorAction SilentlyContinue)
    if ($answer) { $answer = $answer.Trim() }
    if (-not $answer) { $answer = "Non ho prodotto una risposta." }
    Write-Output "Jarvis: $answer"
    if (-not $NoSpeak) { & (Join-Path $Root 'voice\speak.ps1') -Text $answer }
} elseif ($Agent) {
    # SUBAGENT: carica il file-ruolo agents\<nome>.md e lo esegue. Può scrivere nel progetto.
    $roleFile = Join-Path $Root "agents\$Agent.md"
    if (-not (Test-Path $roleFile)) { throw "Ruolo non trovato: $roleFile" }
    Get-Content -Raw $roleFile | & $Codex exec -C $Root -s workspace-write --skip-git-repo-check
} elseif ($Task) {
    # HEADLESS: non-interattivo, sola lettura, nessuna scrittura su disco.
    # Il prompt va passato via stdin: come argomento, exec resta in attesa e si appende.
    $Task | & $Codex exec -C $Root -s read-only --skip-git-repo-check
} else {
    # INTERATTIVO: scrittura nel workspace, azioni in uscita solo previa approvazione
    & $Codex -C $Root -s workspace-write -a on-request
}

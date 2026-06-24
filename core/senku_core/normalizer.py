"""Normalizzazione post-STT per Senku.

Questo modulo non prova a "capire" tutto: corregge errori frequenti e prepara
un testo piu' stabile per intent routing e tool matching.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
import unicodedata


@dataclass(frozen=True)
class NormalizedInput:
    raw_text: str
    text: str
    corrections: list[str] = field(default_factory=list)


_PHRASE_REPLACEMENTS: list[tuple[str, str, str]] = [
    (r"\byou\s*tube\b", "youtube", "you tube->youtube"),
    (r"\biutub\b", "youtube", "iutub->youtube"),
    (r"\byutub\b", "youtube", "yutub->youtube"),
    (r"\byu\s*tub\b", "youtube", "yu tub->youtube"),
    (r"\bcrommo\b", "chrome", "crommo->chrome"),
    (r"\bcrome\b", "chrome", "crome->chrome"),
    (r"\bcrhome\b", "chrome", "crhome->chrome"),
    (r"\ba\s+pre\b", "apri", "a pre->apri"),
    (r"\bapre\b", "apri", "apre->apri"),
    (r"\bblocco\s*notte\b", "blocco note", "blocco notte->blocco note"),
    (r"\bduemila\s*ventisei\b", "2026", "duemilaventisei->2026"),
    (r"\bduemilaventisei\b", "2026", "duemilaventisei->2026"),
    (r"\btwenty\s*twenty\s*six\b", "2026", "twenty twenty six->2026"),
    (r"\btwo\s*thousand\s*twenty\s*six\b", "2026", "two thousand twenty six->2026"),
]


def _strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_text(raw_text: str) -> NormalizedInput:
    """Restituisce testo normalizzato e lista correzioni applicate.

    Scelte intenzionali:
    - output lowercase per facilitare matching deterministico;
    - accenti rimossi per evitare divergenze STT;
    - correzioni limitate a comandi/app/tool noti.
    """

    corrections: list[str] = []
    text = raw_text.strip()
    text = text.replace("’", "'").replace("`", "'")
    text = _strip_accents(text).lower()

    for pattern, replacement, label in _PHRASE_REPLACEMENTS:
        new_text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        if new_text != text:
            corrections.append(label)
            text = new_text

    text = re.sub(r"[^\w\s'\-:/\.]+", " ", text, flags=re.UNICODE)
    text = re.sub(r"\s+", " ", text).strip()

    return NormalizedInput(raw_text=raw_text, text=text, corrections=corrections)

"""Kontrola vlastního textu značky: sdílí ji Přehled i Laboratoř značek.

Pravidla vycházejí z dat, ne z vyhlášky: v celém registru není jediné
písmeno G, O, Q ani W, každá značka obsahuje aspoň jednu číslici a délka
je 8 znaků (osobní auta) nebo 7 znaků (motocykly). Výsledek je proto
orientační, o povolení značky rozhoduje registr vozidel.
"""
from __future__ import annotations

import html
import re
import unicodedata
from dataclasses import dataclass, field

import pandas as pd

from . import semantics as sem
from .theme import SERIES, STATUS

MAX_LEN = 8

# Výsledek kontroly; hodnoty se posílají i do GA4, proto bez diakritiky.
FREE, TAKEN, INVALID = "volna", "obsazena", "neplatna"


def normalize(raw: str | None) -> str:
    """Velká písmena bez diakritiky, jen A-Z a 0-9, nejvýš 8 znaků."""
    text = unicodedata.normalize("NFKD", str(raw or ""))
    text = "".join(c for c in text if not unicodedata.combining(c)).upper()
    return re.sub(r"[^A-Z0-9]", "", text)[:MAX_LEN]


@dataclass
class PlateCheck:
    candidate: str
    result: str
    checks: list[tuple[str, str, str]] = field(default_factory=list)  # (barva, ikona, text)
    existing: dict | None = None
    decoded: str = ""
    words: list[str] = field(default_factory=list)

    @property
    def headline(self) -> str:
        if self.result == FREE:
            return "Volná: v registru taková značka zatím není."
        if self.result == TAKEN:
            return "Obsazená: tahle značka už v registru je."
        return "Takhle to neprojde: text porušuje pravidla značek na přání."


def check_plate(candidate: str, registry: pd.DataFrame) -> PlateCheck:
    """Ověří text proti pravidlům a proti registru (Gold vrstva, celý registr)."""
    cand = normalize(candidate)
    checks: list[tuple[str, str, str]] = []
    invalid = False

    banned = sorted({c for c in cand if c in sem.BANNED_LETTERS})
    if banned:
        invalid = True
        checks.append((STATUS["critical"], "✕",
                       f"obsahuje zakázaná písmena: {', '.join(banned)} "
                       "(nahrazují se nulou a šestkou, třeba B0SS)"))
    else:
        checks.append((STATUS["good"], "✓", "všechny znaky jsou povolené"))

    if len(cand) == MAX_LEN:
        checks.append((STATUS["good"], "✓", "má přesně 8 znaků"))
    elif len(cand) == MAX_LEN - 1:
        checks.append((STATUS["warning"], "!", "7 znaků má jen motocyklová značka, auto potřebuje 8"))
    else:
        invalid = True
        checks.append((STATUS["critical"], "✕",
                       f"značka na přání má 8 znaků (motocykl 7), zadáno {len(cand)}"))

    if not re.search(r"[0-9]", cand):
        invalid = True
        checks.append((STATUS["critical"], "✕",
                       "chybí číslice: v celém registru není jediná značka bez číslice"))

    existing = None
    hit = registry.loc[registry["plate_id"] == cand]
    if len(hit):
        r = hit.iloc[0]
        existing = {
            "status": str(r.get("status", "")),
            "brand": str(r.get("brand_clean", "")),
            "model": "" if pd.isna(r.get("vehicle_model")) else str(r.get("vehicle_model")),
            "registry": "" if pd.isna(r.get("registry_name")) else str(r.get("registry_name")),
            "reserved": r.get("reserved_at"),
        }
        checks.append((STATUS["critical"], "✕", f"v registru už existuje ({existing['status'].lower()})"))
    elif not invalid:
        checks.append((STATUS["good"], "✓", "v registru zatím není"))

    decoded = sem.decode_loose(cand)
    words = sem.detect_words((sem.decode_strict(cand), decoded))
    if words:
        theme = sem.WORD_TO_THEME.get(words[0], "")
        checks.append((SERIES[0], "•", "slovník rozpoznal: " + ", ".join(words)
                       + (f" → {theme}" if theme else "")))

    result = INVALID if invalid else (TAKEN if existing else FREE)
    return PlateCheck(candidate=cand, result=result, checks=checks,
                      existing=existing, decoded=decoded, words=words)


def checks_html(pc: PlateCheck, text_color: str) -> str:
    """Seznam dílčích kontrol s ikonou; identita nikdy nestojí jen na barvě."""
    return "".join(
        f"<div style='display:flex;gap:0.5rem;align-items:flex-start;"
        f"margin-bottom:0.35rem;font-size:0.88rem;color:{text_color}'>"
        f"<span style='color:{c};font-weight:700'>{i}</span>"
        f"<span>{html.escape(t)}</span></div>"
        for c, i, t in pc.checks
    )

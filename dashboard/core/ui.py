"""Znovupoužitelné UI komponenty: KPI dlaždice, hlavičky sekcí, SPZ, žebříčky."""
from __future__ import annotations

import html
import math
import re
from contextlib import contextmanager
from typing import Iterable, Sequence

import pandas as pd
import streamlit as st

from .theme import C, SERIES, STATUS

NBSP = "\u202f"  # úzká nezlomitelná mezera pro oddělování tisíců

MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
SANS = "system-ui, -apple-system, sans-serif"


# =============================================================================
# Formátování čísel (české konvence)
# =============================================================================
def fmt_int(v) -> str:
    if v is None or pd.isna(v):
        return "-"
    return f"{int(round(float(v))):,}".replace(",", NBSP)


def fmt_num(v, dec: int = 1) -> str:
    if v is None or pd.isna(v):
        return "-"
    s = f"{float(v):,.{dec}f}"          # "1,234.5" -> "1 234,5"
    return s.replace(",", "\x00").replace(".", ",").replace("\x00", NBSP)


def fmt_pct(v, dec: int = 1, signed: bool = False) -> str:
    if v is None or pd.isna(v):
        return "-"
    sign = "+" if (signed and v > 0) else ""
    return f"{sign}{fmt_num(v * 100, dec)}{NBSP}%"


def plural(n: int, one: str, few: str, many: str) -> str:
    """České skloňování podle počtu: 1 den · 2 až 4 dny · 5+ dní."""
    n = abs(int(n))
    if n == 1:
        return one
    if 2 <= n <= 4:
        return few
    return many


def fmt_date(v) -> str:
    if v is None or pd.isna(v):
        return "-"
    ts = pd.Timestamp(v)
    return f"{ts.day}. {ts.month}. {ts.year}"


# =============================================================================
# Hlavička sekce
# =============================================================================
def section(title: str, subtitle: str = "") -> None:
    """Nadpis sekce: název a jednořádkové vysvětlení, co se tu ukazuje."""
    sub = f'<span class="sec-s">{html.escape(subtitle)}</span>' if subtitle else ""
    st.markdown(
        f'<div class="sec"><span class="sec-t">{html.escape(title)}</span>{sub}</div>',
        unsafe_allow_html=True,
    )


def lede(text: str) -> None:
    """Vyprávěcí odstavec: nese pointu sekce, ne popis grafu."""
    st.markdown(f'<p class="lede">{text}</p>', unsafe_allow_html=True)


@contextmanager
def panel(title: str, subtitle: str = ""):
    """Ohraničený panel s nadpisem, do kterého se vloží graf nebo tabulka."""
    with st.container(border=True):
        sub = f'<span class="panel-s">{html.escape(subtitle)}</span>' if subtitle else ""
        st.markdown(
            f'<div class="panel-h"><span class="panel-t">{html.escape(title)}</span>{sub}</div>',
            unsafe_allow_html=True,
        )
        yield


def hero(eyebrow: str, title: str, lead: str, meta: Sequence[tuple[str, str]] = (),
         badge: str = "") -> None:
    """Úvodní blok listu: jasně říká, o čem report je.

    `badge` je hotové HTML (např. štítek s aktuálností dat) nad nadpisem.
    """
    meta_html = ""
    if meta:
        items = "".join(
            f'<div><span class="m-k">{html.escape(k)}</span>'
            f'<span class="m-v">{v}</span></div>' for k, v in meta
        )
        meta_html = f'<div class="h-meta">{items}</div>'
    st.markdown(
        f'<div class="hero"><span class="h-eyebrow">{html.escape(eyebrow)}</span>{badge}'
        f"<h1>{html.escape(title)}</h1>"
        f'<p class="h-lead">{lead}</p>{meta_html}</div>',
        unsafe_allow_html=True,
    )


def note(text: str, kind: str = "info") -> None:
    cls = "note warn" if kind == "warn" else "note"
    st.markdown(f'<div class="{cls}">{text}</div>', unsafe_allow_html=True)


def pills(items: Iterable[tuple[str, str]]) -> None:
    body = "".join(
        f'<span class="pill">{html.escape(label)}<b>{value}</b></span>' for label, value in items
    )
    st.markdown(f"<div>{body}</div>", unsafe_allow_html=True)


# =============================================================================
# KPI dlaždice
# =============================================================================
def kpi(
    label: str,
    value: str,
    unit: str = "",
    delta: float | None = None,
    delta_label: str = "r/r",
    note_text: str = "",
    accent: str = "",
    higher_is_better: bool = True,
    delta_unit: str = "%",
) -> None:
    """KPI bublina: tučný název, velké číslo, dole změna a krátká poznámka.

    Všechno je na středu a patička drží dole, takže bubliny v jedné řadě
    mají stejnou výšku a čísla leží v jedné linii.
    """
    delta_html = ""
    if delta is not None and not pd.isna(delta):
        good = (delta >= 0) if higher_is_better else (delta <= 0)
        cls = "k-flat" if abs(delta) < 0.0005 else ("k-up" if good else "k-down")
        arrow = "↑" if delta > 0 else ("↓" if delta < 0 else "→")
        magnitude = (fmt_pct(abs(delta), 1) if delta_unit == "%"
                     else f"{fmt_num(abs(delta) * 100, 1)}{NBSP}{delta_unit}")
        suffix = f" {html.escape(delta_label)}" if delta_label else ""
        delta_html = f'<span class="k-delta {cls}">{arrow} {magnitude}{suffix}</span>'
    note_html = f'<span class="k-note">{note_text}</span>' if note_text else ""
    unit_html = f'<span class="k-unit">{html.escape(unit)}</span>' if unit else ""
    foot = f'<div class="k-foot">{delta_html}{note_html}</div>' if (delta_html or note_html) else ""
    # Dlouhý text místo čísla (výrobce, slovo) dostane menší písmo, ať se nezalomí.
    plain = re.sub(r"<[^>]+>", "", str(value))
    v_cls = "k-value k-text" if len(plain) > 9 and re.search(r"[^\d\s\u202f,.%+-]", plain) else "k-value"
    style = f' style="--k-accent:{accent}"' if accent else ""
    st.markdown(
        f'<div class="kpi"{style}><span class="k-label">{html.escape(label)}</span>'
        f'<span class="{v_cls}">{value}{unit_html}</span>{foot}</div>',
        unsafe_allow_html=True,
    )


def kpi_row(items: Sequence[dict]) -> None:
    cols = st.columns(len(items), gap="medium")
    for col, item in zip(cols, items):
        with col:
            kpi(**item)


# =============================================================================
# Vykreslení české registrační značky
# =============================================================================
_EU_STARS = "".join(
    f'<circle cx="{22 + 10 * math.cos(math.radians(-90 + i * 30)):.2f}" '
    f'cy="{40 + 10 * math.sin(math.radians(-90 + i * 30)):.2f}" r="1.5" fill="#ffcc00"/>'
    for i in range(12)
)


def plate_svg(text: str, width: int = 210) -> str:
    """SVG české tabulky RZ na přání (poměr 520 x 110 mm)."""
    t = html.escape(str(text or "").strip())
    n = max(len(t), 1)
    # Velikost písma se přizpůsobí počtu znaků, aby text vždy sedl do rámečku.
    font_size = 66 if n <= 6 else 60 if n == 7 else 54 if n == 8 else 46
    spacing = 4 if n <= 6 else 3 if n == 7 else 2
    height = round(width * 110 / 520)
    return (
        f'<svg viewBox="0 0 520 110" width="{width}" height="{height}" role="img" '
        f'aria-label="Registrační značka {t}" style="display:block">'
        '<defs><linearGradient id="plg" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#ffffff"/><stop offset="100%" stop-color="#e7e7e1"/>'
        "</linearGradient></defs>"
        '<rect x="1.8" y="1.8" width="516.4" height="106.4" rx="10" fill="url(#plg)" '
        'stroke="#0b0b0b" stroke-width="3.6"/>'
        '<rect x="5.5" y="5.5" width="39" height="99" rx="7" fill="#003399"/>'
        f"{_EU_STARS}"
        f'<text x="25" y="92" font-family="{SANS}" font-size="20" font-weight="700" '
        'fill="#ffffff" text-anchor="middle">CZ</text>'
        f'<text x="288" y="79" font-family="{MONO}" font-size="{font_size}" font-weight="700" '
        f'fill="#111111" text-anchor="middle" letter-spacing="{spacing}">{t}</text>'
        "</svg>"
    )


def plate_gallery(
    plates: Sequence[str],
    captions: Sequence[str] | None = None,
    width: int = 190,
) -> None:
    caps = list(captions) if captions is not None else [""] * len(plates)
    cells = []
    for p, c in zip(plates, caps):
        cap = f'<div class="plate-cap">{html.escape(str(c))}</div>' if c else ""
        cells.append(f"<div>{plate_svg(p, width=width)}{cap}</div>")
    st.markdown(f'<div class="plate-grid">{"".join(cells)}</div>', unsafe_allow_html=True)


# =============================================================================
# Žebříček s vestavěnými proužky
# =============================================================================
def rank_table(
    df: pd.DataFrame,
    name_col: str,
    value_col: str,
    headers: tuple[str, str] = ("Položka", "Počet"),
    extra: dict[str, str] | None = None,
    color: str = SERIES[0],
    limit: int = 15,
) -> None:
    d = df.head(limit)
    if d.empty:
        st.caption("Žádná data pro zvolený filtr.")
        return
    vmax = float(d[value_col].max()) or 1.0
    extra = extra or {}
    head = "".join(f"<th style='text-align:right'>{html.escape(h)}</th>" for h in extra.values())
    rows = []
    for i, (_, r) in enumerate(d.iterrows(), start=1):
        pct = 100 * float(r[value_col]) / vmax
        ex = "".join(f"<td class='num'>{r[k]}</td>" for k in extra)
        rows.append(
            f"<tr><td style='color:{C["ink_muted"]};width:2rem'>{i}</td>"
            f"<td class='name'>{html.escape(str(r[name_col]))}</td>"
            f"<td class='num' style='width:5rem'>{fmt_int(r[value_col])}</td>"
            f"<td style='width:32%'><span class='bar-track'>"
            f"<span class='bar' style='width:{pct:.1f}%;background:{color}'></span></span></td>"
            f"{ex}</tr>"
        )
    st.markdown(
        f"<table class='rank'><thead><tr><th></th><th>{html.escape(headers[0])}</th>"
        f"<th style='text-align:right'>{html.escape(headers[1])}</th><th></th>{head}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>",
        unsafe_allow_html=True,
    )


# =============================================================================
# Ostatní
# =============================================================================
def spacer(h: int = 12) -> None:
    st.markdown(f"<div style='height:{h}px'></div>", unsafe_allow_html=True)


def status_chip(text: str, kind: str = "good") -> str:
    color = STATUS.get(kind, SERIES[0])
    icon = {"good": "✓", "warning": "!", "serious": "!", "critical": "✕"}.get(kind, "•")
    return (
        f'<span class="pill" style="border-color:{color}55">'
        f'<span style="color:{color};font-weight:700">{icon}</span>{html.escape(text)}</span>'
    )


def freshness_badge(as_of, source: str, today=None, fetched_at: str | None = None) -> str:
    """Štítek „Poslední záznam z …“ se semaforem podle stáří dat ze zdroje."""
    today = pd.Timestamp(today or pd.Timestamp.now()).normalize()
    age = (today - pd.Timestamp(as_of).normalize()).days
    kind = "good" if age <= 3 else "warning"
    if source == "bigquery":
        how = (
            f"načteno z BigQuery {fmt_date(fetched_at[:10])}"
            if fetched_at
            else "obnovuje se každý den"
        )
    else:
        how = "uložený snímek dat"
    return (
        f'<span class="h-badge"><span class="h-dot" style="background:{STATUS[kind]}"></span>'
        f"Poslední záznam z <b>{fmt_date(as_of)}</b>"
        f'<span class="h-badge-how">{html.escape(how)}</span></span>'
    )

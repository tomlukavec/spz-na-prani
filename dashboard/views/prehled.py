"""Příběh 01 — Přehled: o čem report je a co z dat plyne na první pohled."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from core import charts as ch
from core import metrics as mx
from core.context import ctx
from core.data import ts_counts
from core.render import show
from core.theme import SERIES
from core.ui import (fmt_int, fmt_num, fmt_pct, hero, kpi, lede, panel, plate_gallery,
                     section, spacer)

ds, scope = ctx()
g = scope.gold
e = scope.episodes
as_of = pd.Timestamp(ds.gold["reserved_at"].max()).tz_localize(None)

# =============================================================================
# Hero
# =============================================================================
hero(
    "Registr značek na přání · otevřená data Ministerstva dopravy ČR",
    "Co si Češi píšou na auta",
    "Od ledna 2016 si může řidič koupit vlastní text na registrační značku. "
    "Za deset let jich vzniklo přes padesát tisíc — jména dětí, reklama na firmu, "
    "hlášky na ostatní řidiče. Tenhle report je celá ta databáze: "
    "kolik jich je, kde vznikají, na čem jezdí a co na nich stojí.",
    meta=[
        ("Značek v registru", fmt_int(len(ds.gold))),
        ("Období", f"leden 2016 – {as_of:%-m}/{as_of.year}"),
        ("Registračních míst", fmt_int(ds.gold['registry_name'].nunique())),
        ("Poslední záznam", f"{as_of:%-d. %-m. %Y}"),
    ],
)

if scope.is_filtered:
    chips = " ".join(f'<span class="pill">{k}: <b>{v}</b></span>'
                     for k, v in scope.active.items())
    st.markdown(f"<div style='margin:-0.8rem 0 1rem'>{chips}</div>", unsafe_allow_html=True)

# =============================================================================
# 1 · Poptávka
# =============================================================================
section("Poptávka roste každý rok",
        "měsíční počet nových rezervací od spuštění registru")

res_cur, res_prev = mx.window_counts(g["reserved_at"], as_of, 12)
active = int(g["is_currently_active"].sum())
conv = float(g["issued_at"].notna().mean())
med_wait = g["wait_days_clean"].median()

first_y, last_y = int(g["res_year"].min()), int(as_of.year - 1)
n_first = int((g["res_year"] == first_y).sum())
n_last = int((g["res_year"] == last_y).sum())
cagr = (n_last / n_first) ** (1 / max(last_y - first_y, 1)) - 1 if n_first else np.nan

cols = st.columns(4, gap="large")
for col, k in zip(cols, [
    dict(label="Značek v registru", value=fmt_int(len(g)),
         note_text=f"od ledna 2016 do {as_of:%-d. %-m. %Y}"),
    dict(label="Nových rezervací za posledních 12 měsíců", value=fmt_int(res_cur),
         delta=mx.growth(res_cur, res_prev), delta_label="r/r",
         note_text=f"o rok dříve {fmt_int(res_prev)}"),
    dict(label="Aktivních na vozidle", value=fmt_pct(active / max(len(g), 1)),
         note_text=f"{fmt_int(active)} značek právě jezdí"),
    dict(label="Medián čekání na vydání", value=fmt_num(med_wait, 0), unit="dní",
         note_text=f"{fmt_pct(conv)} rezervací skončí vydáním"),
]):
    with col:
        kpi(**k)

spacer(18)
ts = ts_counts(g, "reserved_at", "M")
ts = ts[ts["period"] < as_of.to_period("M").to_timestamp()]
with panel("Nové rezervace po měsících",
           "tečkovaně klouzavý průměr za 12 měsíců · poslední neúplný měsíc vynechán"):
    show(ch.line_ts(ts, "period", "n", color=SERIES[0], rolling=12,
                    y_title="rezervací za měsíc", height=330))

lede(
    f"Mezi roky <b>{first_y}</b> a <b>{last_y}</b> vzrostl počet nových rezervací "
    f"z {fmt_int(n_first)} na {fmt_int(n_last)} ročně — složený roční růst "
    f"<b>{fmt_pct(cagr)}</b>. Ani jeden rok nepřinesl pokles a poslední tři roky "
    "byly zatím nejsilnější. Značka na přání není módní vlna, která by odezněla."
)

# =============================================================================
# 2 · Kolik jich reálně jezdí
# =============================================================================
section("Ne každá rezervace skončí na autě",
        "cesta značky od rezervace přes přidělení k vozidlu až po vydání")

c1, c2 = st.columns([1, 1.25], gap="large")
with c1:
    with panel("Trychtýř evidenčních kroků", f"{fmt_int(len(e))} epizod ve zdroji"):
        fc = mx.funnel_counts(e)
        show(ch.funnel(fc["stage"].tolist(), fc["n"].tolist(), height=300))
with c2:
    fleet = ds.fleet[ds.fleet["ym"] <= as_of.to_period("M").to_timestamp()]
    with panel("Kolik značek je právě na silnici",
               "stav ke konci měsíce: +1 při vydání, −1 při ukončení"):
        show(ch.line_ts(fleet, "ym", "active_fleet", color=SERIES[2],
                        y_title="aktivních značek", height=300, rolling=None))

drop = 1 - fc.loc[fc["stage"] == "Vydání na vozidlo", "n"].iat[0] / len(e)
lede(
    f"Zhruba <b>{fmt_pct(drop, 0)}</b> rezervací nikdy nedojde na vozidlo — "
    "buď propadnou, nebo si je majitel rozmyslí a značka se vrátí do fondu. "
    "Křivka vpravo proto neroste tak strmě jako počet rezervací: ukazuje skutečný "
    "stav parku, ne kumulovanou poptávku."
)

# =============================================================================
# 3 · Tři věci, které z dat vyplynou
# =============================================================================
section("Tři věci, které v datech nejdou přehlédnout",
        "detailní rozbor každé z nich je na listech v sekci Detailní analýza")

zero_share = float(g["uses_banned_subst"].mean())
top_reg = g["registry_name"].value_counts()
prague_area = float(top_reg.head(2).sum() / max(len(g), 1))
moto_share = float((g["vehicle_type"] == "Motocykl").mean())

c1, c2, c3 = st.columns(3, gap="large")
FACTS = [
    (c1, "Nula je nejčastější znak registru",
     f"{fmt_pct(zero_share)} značek",
     "Písmena G, O, Q a W se na značku použít nesmí. Kdo chce napsat BOSS nebo "
     "MOTOR, musí sáhnout po nule — a tak je nula častější než kterékoli písmeno."),
    (c2, "Dva úřady vydají skoro pětinu značek",
     fmt_pct(prague_area),
     f"Praha a Černošice z {fmt_int(top_reg.shape[0])} registračních míst. "
     "Registr se přitom nevybírá podle bydliště, takže část poptávky odchází "
     "za rychlejším pracovištěm."),
    (c3, "Každá jedenáctá jede na motorce",
     fmt_pct(moto_share),
     "Motocyklová tabulka má o znak méně než automobilová — sedm místo osmi. "
     "V datech to vypadá jako anomálie, ve skutečnosti je to druhý platný formát."),
]
for col, title, value, text in FACTS:
    with col:
        st.markdown(
            f"<div class='card'><div class='card-label'>{title}</div>"
            f"<div class='card-value'>{value}</div>"
            f"<div class='card-sub'>{text}</div></div>",
            unsafe_allow_html=True,
        )

spacer(22)

# =============================================================================
# 4 · Ochutnávka
# =============================================================================
section("Ochutnávka z registru", "co všechno se do osmi znaků vejde")

picks = []
for theme in ["Ego a status", "Rychlost a tuning", "Humor a provokace",
              "Jídlo a pití", "Temná strana", "Láska a emoce"]:
    sub = g[(g["primary_theme"] == theme) & (g["plate_len"] == 8)]
    if len(sub):
        row = sub.sort_values("n_words", ascending=False).iloc[0]
        picks.append((row["plate_id"], theme.lower()))
if picks:
    plate_gallery([p for p, _ in picks], [c for _, c in picks], width=200)
st.caption(
    "Kompletní galerie kuriozit, souboje slov a sbírky značek jsou na listu **Síň slávy**."
)

"""Příběh 03 (Co na nich stojí): text značky jako datový problém."""
from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import charts as ch
from core import semantics as sem
from core.context import ctx, page_header
from core.render import show
from core.theme import C, SERIES, STATUS
from core.ui import (fmt_int, fmt_pct, kpi, lede, panel, plate_gallery, section,
                     spacer)

ds, scope = ctx()
g = scope.gold

page_header(
    "Příběh 03 · Text značky",
    "Co na nich stojí",
    "Osm znaků, bez diakritiky a bez písmen G, O, Q a W: zajímavé je hlavně to, "
    "jak si s tím lidé poradí.",
    scope,
)

plates = g["plate_id"].astype(str)
freq = Counter("".join(plates))
words = sem.word_frequency(g)

# =============================================================================
# KPI
# =============================================================================
cols = st.columns(4, gap="large")
for col, k in zip(cols, [
    dict(label="Značek se slovem", value=fmt_pct(g["has_theme"].mean()),
         note_text=f"{fmt_int(int(g['has_theme'].sum()))} značek"),
    dict(label="Číslice místo písmene",
         value=fmt_pct(g["uses_banned_subst"].mean()),
         note_text="nula místo O, šestka místo G"),
    dict(label="Průměrný podíl číslic",
         value=fmt_pct(g["digit_share"].mean()),
         note_text="zbytek tvoří písmena"),
    dict(label="Nejčastější slovo",
         value=words.iloc[0]["word"].title() if len(words) else "-",
         note_text=(f"{fmt_int(words.iloc[0]['n'])}× · druhé {words.iloc[1]['word'].title()}"
                    if len(words) > 1 else
                    f"{fmt_int(words.iloc[0]['n'])}×" if len(words) else "žádné slovo")),
]):
    with col:
        kpi(**k)

# =============================================================================
# 1 · Zakázaná písmena
# =============================================================================
section("Čtyři písmena, která na značce nenajdete", "G, O, Q a W jsou zakázaná")

alphabet = list("0123456789") + list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
fdf = pd.DataFrame({"znak": alphabet, "n": [freq.get(c, 0) for c in alphabet]})

with panel("Kolikrát se který znak objeví", "červená písmena se nevyskytují vůbec"):
    fig = go.Figure(go.Bar(
        x=fdf["znak"], y=fdf["n"],
        marker=dict(color=np.where(fdf["znak"].isin(sem.BANNED_LETTERS),
                                   STATUS["critical"], SERIES[0]), cornerradius=3),
        hovertemplate="<b>%{x}</b><br>%{y:,.0f} výskytů<extra></extra>",
    ))
    for ltr in sem.BANNED_LETTERS:
        fig.add_annotation(x=ltr, y=0, text="✕", showarrow=False, yshift=13,
                           font=dict(color=STATUS["critical"], size=12))
    fig.add_annotation(x="R", y=max(fdf["n"]) * 0.9,
                       text="✕ zakázaná písmena G · O · Q · W", showarrow=False,
                       xanchor="left", font=dict(color=STATUS["critical"], size=12))
    fig.update_layout(height=320, bargap=0.25, yaxis=dict(title="výskytů"),
                      xaxis=dict(type="category"))
    show(fig)

zero = freq.get("0", 0)
best_letter = max((c for c in alphabet if c.isalpha()), key=lambda c: freq.get(c, 0))
lede(
    f"Nula se objeví <b>{fmt_int(zero)}×</b>, častěji než nejčastější písmeno {best_letter}. "
    "Kdo chce napsat BOSS nebo MOTOR, musí O nahradit nulou, podobně jako G šestkou."
)

# =============================================================================
# 2 · Většina značek nic neříká
# =============================================================================
section("Většina značek žádné slovo neobsahuje", "hlavně iniciály, čísla a opakované znaky")

c1, c2 = st.columns([1, 1.3], gap="large")
with c1:
    themed = int(g["has_theme"].sum())
    patterns = int((~g["has_theme"] & (g["has_triple"] | g["is_palindrome"]
                                       | g["is_sequential"])).sum())
    rest = len(g) - themed - patterns
    with panel("Z čeho se registr skládá", "podíl značek podle čitelnosti"):
        show(ch.donut(
            ["Obsahuje slovo", "Opakování nebo řada", "Bez rozpoznatelného vzoru"],
            [themed, patterns, rest],
            colors=[SERIES[1], SERIES[4], C["neutral"]],
            center_text=fmt_pct(themed / max(len(g), 1), 0),
            center_sub="něco říká", height=320))
with c2:
    with panel("Nejsilnější témata", "hlavní téma značky podle slovníku"):
        th = g.loc[g["has_theme"], "primary_theme"].value_counts().head(10).reset_index()
        th.columns = ["theme", "n"]
        show(ch.bar_h(th, "theme", "n", color=SERIES[1], height=320))

lede(
    f"Slovníkovou shodu má jen <b>{fmt_pct(g['has_theme'].mean())}</b> značek. "
    "Zbytek tvoří hlavně iniciály, data narození a jména firem, které slovník nepozná."
)

# =============================================================================
# 3 · Ukázky
# =============================================================================
section("Jak to vypadá v praxi", "po jedné značce z každého tématu")

picks = []
for theme in g.loc[g["has_theme"], "primary_theme"].value_counts().head(8).index:
    sub = g[(g["primary_theme"] == theme) & (g["plate_len"] == 8)]
    if len(sub):
        row = sub.sort_values("n_words", ascending=False).iloc[0]
        picks.append((row["plate_id"], theme.lower()))
if picks:
    plate_gallery([p for p, _ in picks], [c for _, c in picks], width=186)

spacer(14)
st.caption("Dekodér vlastního textu je na listu **Laboratoř značek**, "
           "kuriozity na listu **Síň slávy**.")

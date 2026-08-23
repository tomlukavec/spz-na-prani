"""Příběh 02 — Kdo a kde: odkud poptávka přichází a na čem značky jezdí."""
from __future__ import annotations

import streamlit as st

from core import charts as ch
from core import metrics as mx
from core.config import OBLAST_ORDER
from core.context import ctx, page_header
from core.render import show
from core.theme import C, SERIES
from core.ui import fmt_int, fmt_num, fmt_pct, kpi, lede, panel, section, spacer

ds, scope = ctx()
g = scope.gold

page_header(
    "Příběh 02 · Místa a vozidla",
    "Kdo si značku pořizuje",
    "Značku na přání nevydává úřad podle bydliště — řidič si registrační místo "
    "vybírá. V datech se proto potkává dvojí příběh: kde lidé bydlí a které "
    "pracoviště si získalo pověst rychlého. A k tomu druhá otázka: na jakém autě "
    "taková značka nakonec skončí.",
    scope,
)

known = g[g["brand_clean"] != "Neuvedeno"]
reg_counts = g.loc[g["registry_name"] != "Neuvedeno", "registry_name"].value_counts()
conc = mx.concentration(reg_counts)
med_all = float(g["wait_days_clean"].median())

# =============================================================================
# KPI
# =============================================================================
cols = st.columns(4, gap="large")
for col, k in zip(cols, [
    dict(label="Registračních míst v registru", value=fmt_int(conc.get("n", 0)),
         note_text="obcí s rozšířenou působností"),
    dict(label="Podíl deseti největších úřadů",
         value=fmt_pct(conc.get("top10", float("nan"))),
         note_text=f"polovinu registru pokryje {fmt_int(conc.get('n_for_half', 0))} úřadů"),
    dict(label="Nejčastější značka vozidla",
         value=known["brand_clean"].value_counts().index[0].title() if len(known) else "–",
         note_text=(f"{fmt_int(known['brand_clean'].value_counts().iloc[0])} vozů · "
                    "Škoda je až třetí") if len(known) else ""),
    dict(label="Prémiový segment", value=fmt_pct(known["is_premium"].mean()),
         note_text="Mercedes, BMW, Audi, Porsche, Volvo a spol."),
]):
    with col:
        kpi(**k)

# =============================================================================
# 1 · Kde
# =============================================================================
section("Poptávka se drží kolem Prahy",
        "rozdělení podle oblasti a nejvytíženější registrační místa")

ob = g["oblast"].value_counts()
ob = ob[[o for o in OBLAST_ORDER if o in ob.index]]

c1, c2 = st.columns([1.15, 1], gap="large")
with c1:
    with panel("Podíl oblastí na registru",
               "oblast je odvozena z kódu registračního místa"):
        labels = ["Česká republika"] + ob.index.tolist()
        parents = [""] + ["Česká republika"] * len(ob)
        values = [int(ob.sum())] + ob.astype(int).tolist()
        colors = [C["surface"]] + ch.seq_colors(ob.values)
        show(ch.treemap(labels, parents, values, colors=colors, height=340))
with c2:
    with panel("Deset nejvytíženějších úřadů", "počet vydaných značek na přání"):
        top = reg_counts.head(10).reset_index()
        top.columns = ["registry_name", "n"]
        top["registry_name"] = top["registry_name"].str.title()
        show(ch.bar_h(top, "registry_name", "n", color=SERIES[0], height=340))

top2 = float(reg_counts.head(2).sum() / max(len(g), 1))
lede(
    f"Praha a Černošice spolu vydají <b>{fmt_pct(top2)}</b> všech značek, přestože "
    f"úřadů je {fmt_int(conc.get('n', 0))}. Černošice v žebříčku předbíhají Brno "
    "i Ostravu — na tak malé město je to nepoměr, který dává smysl jen tehdy, "
    "když si tam pro značku jezdí i lidé odjinud. "
    f"Giniho koeficient rozdělení je <b>{fmt_num(conc.get('gini', float('nan')), 2)}</b>."
)

# =============================================================================
# 2 · Na čem
# =============================================================================
section("Značka na přání není auto pro každého",
        "typ vozidla a nejčastější výrobci")

c1, c2 = st.columns([1, 1.4], gap="large")
with c1:
    vt = g["vehicle_type"].value_counts()
    order = [t for t in ["Osobní automobil", "Motocykl", "Nákladní / užitkové",
                         "Obytný vůz / karavan", "Neuvedeno"] if t in vt.index]
    with panel("Typ vozidla", "„neuvedeno“ jsou rezervace bez přiděleného vozu"):
        show(ch.donut(order, [int(vt[t]) for t in order],
                      colors=[SERIES[0], SERIES[1], SERIES[2], SERIES[3], C["neutral"]][:len(order)],
                      center_text=fmt_pct(vt.get("Motocykl", 0) / max(len(g), 1), 0),
                      center_sub="motocykly", height=320))
with c2:
    with panel("Patnáct nejčastějších výrobců",
               "pořadí neodpovídá zastoupení značek na českých silnicích"):
        tb = known["brand_clean"].value_counts().head(15).reset_index()
        tb.columns = ["brand_clean", "n"]
        tb["brand_clean"] = tb["brand_clean"].str.title()
        show(ch.bar_h(tb, "brand_clean", "n", color=SERIES[1], height=320))

prem = float(known["is_premium"].mean())
lede(
    f"Nejprodávanější domácí Škoda je až třetí — před ní jsou Mercedes-Benz a BMW. "
    f"Prémiový segment drží <b>{fmt_pct(prem)}</b> registru, zatímco na českých "
    "silnicích tvoří zlomek téhle hodnoty. Značka na přání se kupuje k autu, "
    "na které chce být majitel vidět."
)

# =============================================================================
# 3 · Rychlost
# =============================================================================
section("Kde se vyřídí rychle a kde ne",
        "medián počtu dní mezi rezervací a vydáním značky")

speed = (g[g["registry_name"] != "Neuvedeno"]
         .groupby("registry_name")
         .agg(n=("plate_id", "size"), med=("wait_days_clean", "median"))
         .reset_index())
speed = speed[(speed["n"] >= 200)].dropna(subset=["med"])
speed["registry_name"] = speed["registry_name"].str.title()

c1, c2 = st.columns(2, gap="large")
with c1:
    with panel("Nejrychlejší úřady", "minimálně 200 vydaných značek"):
        fast = speed.nsmallest(10, "med")
        show(ch.bar_h(fast, "registry_name", "med", color=SERIES[2], height=300,
                      x_title="dní"))
with c2:
    with panel("Nejpomalejší úřady", "minimálně 200 vydaných značek"):
        slow = speed.nlargest(10, "med").sort_values("med")
        show(ch.bar_h(slow, "registry_name", "med", color=SERIES[3], height=300,
                      x_title="dní"))

spread = speed["med"].max() - speed["med"].min()
lede(
    f"Celorepublikový medián je <b>{fmt_num(med_all, 0)} dní</b>, ale mezi "
    f"nejrychlejším a nejpomalejším úřadem je rozdíl <b>{fmt_num(spread, 0)} dní</b>. "
    "Není to jen o vytíženosti — velká pracoviště bývají rychlá stejně jako malá. "
    "Podrobné srovnání objemu a rychlosti najdete na listu *Regiony a úřady*."
)

spacer(10)
st.caption(
    "Kompletní žebříček všech úřadů, koncentrace a tematické profily regionů jsou "
    "na listu **Regiony a úřady**; rozbor výrobců, modelů a vazby vůz ↔ téma značky "
    "na listu **Vozidla**."
)

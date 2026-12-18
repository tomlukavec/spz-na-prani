"""Příběh 02 (Kdo a kde): odkud poptávka přichází a na čem značky jezdí."""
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
    "Úřad si řidič vybírá sám: kde poptávka vzniká, kde se vyřídí nejrychleji "
    "a na jakých autech značky jezdí.",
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
    dict(label="Registračních míst", value=fmt_int(conc.get("n", 0)),
         note_text="obcí s rozšířenou působností"),
    dict(label="Podíl 10 největších úřadů",
         value=fmt_pct(conc.get("top10", float("nan"))),
         note_text=f"polovinu značek vydá {fmt_int(conc.get('n_for_half', 0))} úřadů"),
    # Jen první část jména (Mercedes-Benz -> Mercedes), aby se vešlo na jeden řádek.
    dict(label="Nejčastější výrobce",
         value=(known["brand_clean"].value_counts().index[0].title().split("-")[0]
                if len(known) else "-"),
         note_text=(f"{fmt_int(known['brand_clean'].value_counts().iloc[0])} vozů · "
                    "Škoda je až třetí") if len(known) else "bez údajů o vozech"),
    dict(label="Prémiový segment", value=fmt_pct(known["is_premium"].mean()),
         note_text="Mercedes, BMW, Audi a spol."),
]):
    with col:
        kpi(**k)

# =============================================================================
# 1 · Kde
# =============================================================================
section("Poptávka se drží kolem Prahy", "oblasti a nejvytíženější úřady")

ob = g["oblast"].value_counts()
ob = ob[[o for o in OBLAST_ORDER if o in ob.index]]

c1, c2 = st.columns([1.15, 1], gap="large")
with c1:
    with panel("Podíl oblastí na registru", "podle kódu registračního místa"):
        labels = ["Česká republika"] + ob.index.tolist()
        parents = [""] + ["Česká republika"] * len(ob)
        values = [int(ob.sum())] + ob.astype(int).tolist()
        colors = [C["surface"]] + ch.seq_colors(ob.values)
        show(ch.treemap(labels, parents, values, colors=colors, height=340))
with c2:
    with panel("Deset nejvytíženějších úřadů", "počet značek na přání"):
        top = reg_counts.head(10).reset_index()
        top.columns = ["registry_name", "n"]
        top["registry_name"] = top["registry_name"].str.title()
        show(ch.bar_h(top, "registry_name", "n", color=SERIES[0], height=340))

top2 = float(reg_counts.head(2).sum() / max(len(g), 1))
lede(
    f"Praha a Černošice spolu vydají <b>{fmt_pct(top2)}</b> všech značek a Černošice "
    "předbíhají i Brno a Ostravu. Pro značku si tam zjevně jezdí i lidé odjinud."
)

# =============================================================================
# 2 · Na čem
# =============================================================================
section("Značka na přání není pro každé auto", "typ vozidla a nejčastější výrobci")

c1, c2 = st.columns([1, 1.4], gap="large")
with c1:
    vt = g["vehicle_type"].value_counts()
    order = [t for t in ["Osobní automobil", "Motocykl", "Nákladní / užitkové",
                         "Obytný vůz / karavan", "Neuvedeno"] if t in vt.index]
    with panel("Typ vozidla", "„neuvedeno“ jsou rezervace bez vozu"):
        show(ch.donut(order, [int(vt[t]) for t in order],
                      colors=[SERIES[0], SERIES[1], SERIES[2], SERIES[3], C["neutral"]][:len(order)],
                      center_text=fmt_pct(vt.get("Motocykl", 0) / max(len(g), 1), 0),
                      center_sub="motocykly", height=320))
with c2:
    with panel("Patnáct nejčastějších výrobců", "jiné pořadí než na českých silnicích"):
        tb = known["brand_clean"].value_counts().head(15).reset_index()
        tb.columns = ["brand_clean", "n"]
        tb["brand_clean"] = tb["brand_clean"].str.title()
        show(ch.bar_h(tb, "brand_clean", "n", color=SERIES[1], height=320))

prem = float(known["is_premium"].mean())
lede(
    f"Prémiové vozy tvoří <b>{fmt_pct(prem)}</b> registru a Škoda je až za Mercedesem "
    "a BMW. Značka na přání se kupuje k autu, se kterým se chce majitel ukázat."
)

# =============================================================================
# 3 · Rychlost
# =============================================================================
section("Kde se vyřídí rychle a kde ne", "medián dní od rezervace po vydání")

speed = (g[g["registry_name"] != "Neuvedeno"]
         .groupby("registry_name")
         .agg(n=("plate_id", "size"), med=("wait_days_clean", "median"))
         .reset_index())
speed = speed[(speed["n"] >= 200)].dropna(subset=["med"])
speed["registry_name"] = speed["registry_name"].str.title()

c1, c2 = st.columns(2, gap="large")
with c1:
    with panel("Nejrychlejší úřady", "úřady s aspoň 200 značkami"):
        fast = speed.nsmallest(10, "med")
        show(ch.bar_h(fast, "registry_name", "med", color=SERIES[2], height=300,
                      x_title="dní"))
with c2:
    with panel("Nejpomalejší úřady", "úřady s aspoň 200 značkami"):
        slow = speed.nlargest(10, "med").sort_values("med")
        show(ch.bar_h(slow, "registry_name", "med", color=SERIES[3], height=300,
                      x_title="dní"))

spread = speed["med"].max() - speed["med"].min()
lede(
    f"Mezi nejrychlejším a nejpomalejším úřadem je rozdíl <b>{fmt_num(spread, 0)} dní</b> "
    f"při celostátním mediánu {fmt_num(med_all, 0)} dní. O rychlosti nerozhoduje velikost úřadu."
)

spacer(10)
st.caption("Všechny úřady jsou na listu **Regiony a úřady**, "
           "výrobci a modely na listu **Vozidla**.")

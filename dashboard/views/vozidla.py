"""List 4: Vozidla. Na čem značky na přání jezdí."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import charts as ch
from core import metrics as mx
from core.context import ctx, page_header
from core.render import show, table_view
from core.semantics import PREMIUM_BRANDS
from core.theme import SERIES
from core.ui import fmt_int, fmt_num, fmt_pct, kpi, note, rank_table, section, spacer

ds, scope = ctx()
g = scope.gold
e = scope.episodes
as_of = pd.Timestamp(ds.gold["reserved_at"].max()).tz_localize(None)

page_header(
    "Detailní analýza · Vozový park",
    "Vozidla",
    "Nejprodávanější Škoda je mezi značkami na přání až třetí, před ní jsou "
    "Mercedes-Benz a BMW.",
    scope,
)

known = g[g["brand_clean"] != "Neuvedeno"].copy()

# =============================================================================
# KPI
# =============================================================================
top_brand = known["brand_clean"].value_counts()
moto = g[g["vehicle_type"] == "Motocykl"]
cars = g[g["vehicle_type"] == "Osobní automobil"]
premium_share = known["is_premium"].mean()
# Poslední uzavřený rok vůči prvním třem ročníkům registru.
prem_trend_now = known.loc[known["res_year"] == as_of.year - 1, "is_premium"].mean()
prem_trend_old = known.loc[known["res_year"] <= 2018, "is_premium"].mean()

kpis = [
    dict(label="Vozů se známou značkou", value=fmt_int(len(known)),
         note_text=f"{fmt_pct(1 - len(known) / max(len(g), 1))} záznamů zatím bez vozu"),
    dict(label="Nejčastější značka", value=top_brand.index[0].title() if len(top_brand) else "-",
         note_text=(f"{fmt_int(top_brand.iloc[0])} vozů · "
                    f"{fmt_pct(top_brand.iloc[0] / len(known))} známých")
         if len(top_brand) else "bez dat", accent=SERIES[1]),
    dict(label="Prémiový segment", value=fmt_pct(premium_share),
         delta=(prem_trend_now - prem_trend_old) if pd.notna(prem_trend_old) else None,
         delta_label="vs. 2016-2018", delta_unit="p. b.", accent=SERIES[1],
         note_text="Mercedes, BMW, Audi a další"),
    dict(label="Motocykly", value=fmt_int(len(moto)),
         note_text=f"{fmt_pct(len(moto) / max(len(g), 1))} registru", accent=SERIES[4]),
    dict(label="Různých značek vozidel", value=fmt_int(known["brand_clean"].nunique()),
         note_text="vč. přívěsů, strojů a překlepů", accent=SERIES[6]),
    dict(label="Průměr čekání moto/auto",
         value=f"{fmt_num(moto['wait_days_clean'].mean(), 0)} / "
               f"{fmt_num(cars['wait_days_clean'].mean(), 0)}", unit="dní",
         note_text=f"medián u obou {fmt_num(cars['wait_days_clean'].median(), 0)} dní",
         accent=SERIES[2]),
]
for row in (kpis[:3], kpis[3:]):
    for col, k in zip(st.columns(3, gap="small"), row):
        with col:
            kpi(**k)

# =============================================================================
# 01 Žebříček značek
# =============================================================================
section("Které vozy nosí značku na přání", "podle výrobce a typu vozidla")

c1, c2 = st.columns([1.25, 1], gap="medium")
with c1:
    tb = top_brand.head(22).reset_index()
    tb.columns = ["brand_clean", "n"]
    tb["brand_clean"] = tb["brand_clean"].str.title()
    tb["is_prem"] = tb["brand_clean"].str.upper().isin(PREMIUM_BRANDS)
    show(ch.bar_h(tb, "brand_clean", "n", title="Top 22 značek vozidel",
                  color=SERIES[0], height=560))
with c2:
    vt = g["vehicle_type"].value_counts()
    order = [t for t in ["Osobní automobil", "Motocykl", "Nákladní / užitkové",
                         "Obytný vůz / karavan", "Neuvedeno"] if t in vt.index]
    show(ch.donut(order, [int(vt[t]) for t in order], title="Typ vozidla",
                  colors=[SERIES[0], SERIES[1], SERIES[2], SERIES[3], "#4a4c53"][: len(order)],
                  center_text=fmt_pct(vt.get("Motocykl", 0) / max(len(g), 1), 0),
                  center_sub="motocykly", height=270))
    spacer(6)
    mb = moto["brand_clean"].value_counts().head(10).reset_index()
    mb.columns = ["brand_clean", "n"]
    mb["brand_clean"] = mb["brand_clean"].str.title()
    show(ch.bar_h(mb, "brand_clean", "n", title="Nejčastější značky motocyklů",
                  color=SERIES[1], height=280))

# =============================================================================
# 02 Značka × téma
# =============================================================================
section("Které auto ke které značce", "index nadreprezentace, 1,0 = průměr ČR")

themed = g[g["has_theme"] & (g["brand_clean"] != "Neuvedeno")]
if len(themed) > 300:
    top_for_lift = themed["brand_clean"].value_counts().head(14).index
    sub = themed[themed["brand_clean"].isin(top_for_lift)]
    lift = mx.lift_matrix(sub, "brand_clean", "primary_theme", min_row=25, min_cell=8)
    lift.index = [i.title() for i in lift.index]
    order = sub["primary_theme"].value_counts().index.tolist()
    lift = lift[[c for c in order if c in lift.columns]]
    show(ch.heatmap(lift, title="Témata značek podle výrobce vozu",
                    colorscale=ch.scale_div(), zmid=1.0, height=470,
                    text_fmt="%{text:.1f}", hover_label="index nadreprezentace",
                    colorbar_title="index"))
    top3 = lift.stack().sort_values(ascending=False).head(3)
    st.caption(
        "Nejsilnější dvojice: "
        + " · ".join(f"**{b}** + „{t}“ ({fmt_num(v, 1)}×)" for (b, t), v in top3.items())
        + ". Prázdná buňka znamená méně než 8 značek."
    )
    table_view(
        lift.round(2).reset_index().rename(columns={"index": "Značka vozidla"}),
        "Zobrazit indexy v tabulce",
    )
else:
    st.info("Pro zvolený výběr není dost tematicky zařazených značek.")

# =============================================================================
# 03 Modely
# =============================================================================
section("Nejčastější modely", "obchodní označení podle registru")

models = (g.dropna(subset=["vehicle_model"])
            .assign(model=lambda d: d["brand_clean"].str.title() + " " + d["vehicle_model"])
            .groupby("model")
            .agg(n=("plate_id", "size"), akt=("is_currently_active", "mean"),
                 med=("wait_days_clean", "median"))
            .reset_index().sort_values("n", ascending=False))
top_m = models.head(18).copy()
top_m["_akt"] = top_m["akt"].map(lambda v: fmt_pct(v, 0))
st.markdown("**Top 18 modelů**")
rank_table(top_m, "model", "n", ("Model", "Značek"),
           extra={"_akt": "Aktivních"}, limit=18, color=SERIES[0])
spacer(8)
note(
    f"<b>{fmt_pct((models['n'] == 1).mean())}</b> z {fmt_int(len(models))} modelů má "
    "jedinou značku na přání, typicky jde o individuální poptávku."
)

st.download_button(
    "Stáhnout přehled modelů (CSV)",
    models.rename(columns={"model": "Model", "n": "Značek",
                           "akt": "Podíl aktivních", "med": "Medián čekání (dní)"})
          .to_csv(index=False).encode("utf-8-sig"),
    file_name="spz_modely.csv", mime="text/csv",
)

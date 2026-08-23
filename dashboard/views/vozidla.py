"""List 4 — Vozidla: na čem značky na přání jezdí."""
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
    "Značka na přání není rovnoměrně rozprostřená po vozovém parku. Nejprodávanější "
    "domácí Škoda je v registru až třetí — před ní jsou Mercedes-Benz a BMW. "
    "Tato stránka porovnává výrobce, modely a typy vozidel a hledá, které kombinace "
    "vozu a tématu značky jdou spolu.",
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

cols = st.columns(6, gap="small")
for col, k in zip(cols, [
    dict(label="Vozidel se známou značkou", value=fmt_int(len(known)),
         note_text=f"{fmt_pct(1 - len(known) / max(len(g), 1))} záznamů čeká na přidělení"),
    dict(label="Nejčastější značka", value=top_brand.index[0].title() if len(top_brand) else "–",
         note_text=(f"{fmt_int(top_brand.iloc[0])} vozů · "
                    f"{fmt_pct(top_brand.iloc[0] / len(known))} známých značek")
         if len(top_brand) else "", accent=SERIES[1]),
    dict(label="Prémiový segment", value=fmt_pct(premium_share),
         delta=(prem_trend_now - prem_trend_old) if pd.notna(prem_trend_old) else None,
         delta_label="vs. ročníky 2016–2018", delta_unit="p. b.", accent=SERIES[1],
         note_text="Mercedes, BMW, Audi, Porsche, Volvo a další"),
    dict(label="Motocykly", value=fmt_int(len(moto)),
         note_text=f"{fmt_pct(len(moto) / max(len(g), 1))} registru", accent=SERIES[4]),
    dict(label="Různých značek vozidel", value=fmt_int(known["brand_clean"].nunique()),
         note_text="včetně přívěsů, strojů a překlepů ve zdroji", accent=SERIES[6]),
    dict(label="Průměrné čekání: moto vs. auto",
         value=f"{fmt_num(moto['wait_days_clean'].mean(), 0)} / "
               f"{fmt_num(cars['wait_days_clean'].mean(), 0)}", unit="dní",
         note_text="medián je u obou shodně "
                   f"{fmt_num(cars['wait_days_clean'].median(), 0)} dní",
         accent=SERIES[2]),
]):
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
# 02 Vývoj skladby
# =============================================================================
section("Jak se skladba vozového parku mění", "podíl kategorií podle roku rezervace")

c1, c2 = st.columns([1.3, 1], gap="medium")
with c1:
    bc = (g.groupby(["res_year", "brand_category"]).size().reset_index(name="n"))
    bc = bc[bc["res_year"] <= as_of.year]
    order = ["Skoda", "Volkswagen", "BMW", "Mercedes-Benz", "Audi", "Porsche",
             "Ostatni", "Nezadano"]
    labels = {"Skoda": "Škoda", "Ostatni": "Ostatní", "Nezadano": "Nezadáno"}
    bc["kategorie"] = bc["brand_category"].map(lambda v: labels.get(v, v))
    order_lbl = [labels.get(o, o) for o in order if o in set(bc["brand_category"])]
    cmap = dict(zip(order_lbl, SERIES[:6] + [SERIES[6], "#4a4c53"]))
    show(ch.stacked_area(bc, "res_year", "n", "kategorie", normalize=True,
                         title="Podíl kategorií značek v čase (%)",
                         order=order_lbl, color_map=cmap, height=380))
with c2:
    prem = (known.groupby("res_year")
                 .agg(prem=("is_premium", "mean"), n=("plate_id", "size")).reset_index())
    prem = prem[prem["n"] >= 100]
    fig = ch.line_ts(prem, "res_year", "prem", color=SERIES[1], fill=True,
                     title="Podíl prémiových vozů v čase", y_title="podíl",
                     height=380, hover_fmt="%{y:.1%}", end_label=False)
    fig.update_yaxes(tickformat=".0%")
    fig.update_xaxes(showspikes=False)
    show(fig)

prem_min, prem_max = prem["prem"].min(), prem["prem"].max()
note(
    f"<b>Prémiový segment je pozoruhodně stabilní.</b> Za deset let se jeho podíl drží "
    f"v pásmu {fmt_pct(prem_min)} – {fmt_pct(prem_max)}, přestože celkový objem rezervací "
    "vzrostl více než trojnásobně. Značka na přání se tedy nedemokratizovala ani "
    "neposunula výš — noví zájemci přicházejí ze všech segmentů rovnoměrně."
)
note(
    "Kategorie <i>brand_category</i> pochází přímo z Gold vrstvy (dbt model "
    "<code>spz_overview</code>), která sjednocuje varianty zápisu výrobce "
    "(např. „MB“, „MERCEDES BENZ“ a „MERCEDES-BENZ“). Zbytek je vidět jako „Ostatní“ — "
    "právě proto je vedle toho užitečný i syrový sloupec <code>vehicle_brand</code>."
)

# =============================================================================
# 03 Značka × téma
# =============================================================================
section("Které auto ke které značce",
        "index nadreprezentace tématu u dané značky vozidla · 1,0 = celorepublikový průměr")

themed = g[g["has_theme"] & (g["brand_clean"] != "Neuvedeno")]
if len(themed) > 300:
    top_for_lift = themed["brand_clean"].value_counts().head(14).index
    sub = themed[themed["brand_clean"].isin(top_for_lift)]
    lift = mx.lift_matrix(sub, "brand_clean", "primary_theme", min_row=25, min_cell=8)
    lift.index = [i.title() for i in lift.index]
    order = sub["primary_theme"].value_counts().index.tolist()
    lift = lift[[c for c in order if c in lift.columns]]
    show(ch.heatmap(lift, title="Nadreprezentace tématu značky podle výrobce vozu",
                    colorscale=ch.scale_div(), zmid=1.0, height=470,
                    text_fmt="%{text:.1f}", hover_label="index nadreprezentace",
                    colorbar_title="index"))
    top3 = lift.stack().sort_values(ascending=False).head(3)
    st.caption(
        "Nejsilnější kombinace ve výběru: "
        + " · ".join(f"**{b}** + „{t}“ ({v:.1f}×)" for (b, t), v in top3.items())
        + ". Index nad 1 znamená, že je dvojice častější, než by odpovídalo nezávislému "
          "rozdělení. Prázdná buňka znamená méně než 8 značek — tam by byl index jen šum."
    )
    table_view(
        lift.round(2).reset_index().rename(columns={"index": "Značka vozidla"}),
        "Zobrazit matici indexů v tabulce",
    )
else:
    st.info("Pro zvolený výběr není dost tematicky zařazených značek.")

# =============================================================================
# 04 Rychlost podle značky
# =============================================================================
section("Kde se na značku čeká nejdéle",
        "medián doby mezi rezervací a vydáním · svislá ryska = celorepublikový medián")

speed = (known.groupby("brand_clean")
              .agg(n=("plate_id", "size"), med=("wait_days_clean", "median"),
                   akt=("is_currently_active", "mean"))
              .reset_index())
speed = speed[speed["n"] >= 150].dropna(subset=["med"])
speed["brand_clean"] = speed["brand_clean"].str.title()
speed["ref"] = float(g["wait_days_clean"].median())

c1, c2 = st.columns(2, gap="medium")
with c1:
    slow = speed.nlargest(12, "med")
    show(ch.bullet_row(slow, "brand_clean", "med", "ref",
                       title="Nejdelší čekání (min. 150 vozů)", height=380))
with c2:
    fast = speed.nsmallest(12, "med").sort_values("med", ascending=False)
    show(ch.bullet_row(fast, "brand_clean", "med", "ref",
                       title="Nejkratší čekání (min. 150 vozů)", height=380))

# =============================================================================
# 05 Modely
# =============================================================================
section("Nejčastější modely", "obchodní označení tak, jak je vedeno v registru")

models = (g.dropna(subset=["vehicle_model"])
            .assign(model=lambda d: d["brand_clean"].str.title() + " " + d["vehicle_model"])
            .groupby("model")
            .agg(n=("plate_id", "size"), akt=("is_currently_active", "mean"),
                 med=("wait_days_clean", "median"))
            .reset_index().sort_values("n", ascending=False))
c1, c2 = st.columns([1, 1], gap="medium")
with c1:
    top_m = models.head(18).copy()
    top_m["_akt"] = top_m["akt"].map(lambda v: fmt_pct(v, 0))
    st.markdown("**Top 18 modelů**")
    rank_table(top_m, "model", "n", ("Model", "Značek"),
               extra={"_akt": "Aktivních"}, limit=18, color=SERIES[0])
with c2:
    st.markdown("**Rozložení počtu značek na jeden model**")
    dist = models["n"].value_counts().sort_index().reset_index()
    dist.columns = ["pocet_znacek", "modelu"]
    dist["pocet_znacek"] = dist["pocet_znacek"].astype(str)
    show(ch.bar_v(dist.head(20), "pocet_znacek", "modelu",
                  title="Kolik modelů má kolik značek na přání",
                  y_title="počet modelů", height=300, color=SERIES[6]))
    st.caption(
        f"Celkem {fmt_int(len(models))} různých modelů. "
        f"{fmt_pct((models['n'] == 1).mean())} z nich má v registru jedinou značku na přání — "
        "dlouhý ocas rozdělení je typický pro individuální, nikoli firemní poptávku."
    )

st.download_button(
    "Stáhnout přehled modelů (CSV)",
    models.rename(columns={"model": "Model", "n": "Značek",
                           "akt": "Podíl aktivních", "med": "Medián čekání (dní)"})
          .to_csv(index=False).encode("utf-8-sig"),
    file_name="spz_modely.csv", mime="text/csv",
)

"""List 3 — Regiony a úřady: kde značky na přání vznikají."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import charts as ch
from core import metrics as mx
from core.config import OBLAST_ORDER
from core.context import ctx, page_header
from core.render import show
from core.theme import C, SERIES
from core.ui import fmt_int, fmt_num, fmt_pct, kpi, note, rank_table, section

ds, scope = ctx()
g = scope.gold
as_of = pd.Timestamp(ds.gold["reserved_at"].max()).tz_localize(None)

page_header(
    "Detailní analýza · Geografie",
    "Regiony a úřady",
    "Značku na přání vydává registr vozidel v obci s rozšířenou působností — a nemusí to být "
    "obec bydliště. Data proto ukazují nejen kde lidé žijí, ale i které úřady si získaly "
    "pověst rychlých. Oblast je odvozena z kódu registračního místa, který dodnes kopíruje "
    "krajské uspořádání z let 1960–2000.",
    scope,
)

reg = (g.groupby(["registry_name", "oblast"], as_index=False)
         .agg(n=("plate_id", "size"),
              aktivni=("is_currently_active", "sum"),
              med_wait=("wait_days_clean", "median"),
              konverze=("issued_at", lambda s: s.notna().mean()),
              premium=("is_premium", "mean"),
              temata=("has_theme", "mean"))
         .sort_values("n", ascending=False))
reg = reg[reg["registry_name"] != "Neuvedeno"]

conc = mx.concentration(reg.set_index("registry_name")["n"])
med_all = float(g["wait_days_clean"].median())

# =============================================================================
# KPI
# =============================================================================
cols = st.columns(6, gap="small")
kpis = [
    dict(label="Registračních míst", value=fmt_int(conc.get("n", 0)),
         note_text="s alespoň jednou značkou ve výběru"),
    dict(label="Podíl 10 největších", value=fmt_pct(conc.get("top10", np.nan)),
         note_text="z celkového počtu značek", accent=SERIES[1]),
    dict(label="Úřadů na polovinu registru", value=fmt_int(conc.get("n_for_half", 0)),
         note_text=f"z {fmt_int(conc.get('n', 0))} úřadů celkem", accent=SERIES[1]),
    dict(label="Giniho koeficient", value=fmt_num(conc.get("gini", np.nan), 2),
         note_text="0 = rovnoměrně, 1 = vše u jednoho úřadu", accent=SERIES[3]),
    dict(label="Nejrychlejší úřad (min. 200 zn.)",
         value=(reg[reg["n"] >= 200].nsmallest(1, "med_wait")["registry_name"].iat[0].title()
                if (reg["n"] >= 200).any() else "–"),
         note_text=(f"medián {fmt_num(reg[reg['n'] >= 200]['med_wait'].min(), 0)} dní"
                    if (reg["n"] >= 200).any() else ""), accent=SERIES[2]),
    dict(label="Medián čekání v ČR", value=fmt_num(med_all, 0), unit="dní",
         note_text="referenční hodnota pro srovnání úřadů", accent=SERIES[2]),
]
for col, k in zip(cols, kpis):
    with col:
        kpi(**k)

# =============================================================================
# 01 Oblasti
# =============================================================================
section("Rozložení podle oblasti", "kód registračního místa → historický kraj")

ob = (g.groupby("oblast", as_index=False)
        .agg(n=("plate_id", "size"), med_wait=("wait_days_clean", "median"),
             aktivni=("is_currently_active", "mean"), moto=("vehicle_type",
             lambda s: (s == "Motocykl").mean())))
ob = ob.set_index("oblast").reindex([o for o in OBLAST_ORDER if o in set(ob["oblast"])]).reset_index()
ob = ob.dropna(subset=["n"]).sort_values("n", ascending=False)

c1, c2 = st.columns([1.15, 1], gap="medium")
with c1:
    labels = ["Česká republika"] + ob["oblast"].tolist()
    parents = [""] + ["Česká republika"] * len(ob)
    values = [int(ob["n"].sum())] + ob["n"].astype(int).tolist()
    colors = [C["surface"]] + ch.seq_colors(ob["n"].values)
    show(ch.treemap(labels, parents, values, title="Podíl oblastí na registru",
                    colors=colors, height=360))
with c2:
    # Oblasti s hrstkou záznamů (Ministerstvo dopravy, neznámé RM) by medián zkreslily.
    obb = ob[ob["n"] >= 100].sort_values("med_wait", ascending=False)
    fig = ch.bar_h(obb, "oblast", "med_wait", title="Medián čekání podle oblasti (dní)",
                   color=SERIES[3], height=360, show_values=True, x_title="dní")
    fig.add_vline(x=med_all, line=dict(color=C["ink_2"], width=2, dash="dot"),
                  annotation_text=f"ČR {fmt_num(med_all, 0)}", annotation_position="top",
                  annotation_font=dict(color=C["ink_2"], size=11))
    show(fig)

# Oblasti s hrstkou záznamů (Ministerstvo dopravy, neznámé RM) by ve stoprocentním
# grafu působily jako plnohodnotné regiony — proto stejná hranice jako u mediánu.
big = set(ob.loc[ob["n"] >= 100, "oblast"])
mix = pd.crosstab(g.loc[g["oblast"].isin(big), "oblast"], g["vehicle_type"])
mix = mix.reindex([o for o in OBLAST_ORDER if o in mix.index]).dropna(how="all")
mix_cols = [c for c in ["Osobní automobil", "Motocykl", "Nákladní / užitkové",
                        "Obytný vůz / karavan", "Neuvedeno"] if c in mix.columns]
show(ch.stacked_bar(mix.reset_index(), "oblast", mix_cols, normalize=True, horizontal=True,
                    title="Skladba typů vozidel podle oblasti (podíl v %)", height=340))

# =============================================================================
# 02 Žebříček úřadů
# =============================================================================
section("Žebříček registračních míst", f"{fmt_int(len(reg))} úřadů ve výběru")

c1, c2 = st.columns([1, 1], gap="medium")
with c1:
    top = reg.head(20).copy()
    top["registry_name"] = top["registry_name"].str.title()
    top["_wait"] = top["med_wait"].map(lambda v: fmt_num(v, 0))
    top["_akt"] = (top["aktivni"] / top["n"]).map(lambda v: fmt_pct(v, 0))
    st.markdown("**Top 20 podle počtu značek**")
    rank_table(top, "registry_name", "n", ("Registrační místo", "Značek"),
               extra={"_wait": "Medián dní", "_akt": "Aktivních"}, limit=20)
with c2:
    growth = (g.assign(era=np.where(g["res_year"] <= 2020, "2016–2020", "2021–2026"))
                .pivot_table(index="registry_name", columns="era", values="plate_id",
                             aggfunc="size", fill_value=0))
    growth = growth[(growth.sum(axis=1) >= 150) & (growth.get("2016–2020", 0) >= 30)]
    growth["růst"] = growth["2021–2026"] / growth["2016–2020"].replace(0, np.nan) - 1
    growth = growth.dropna(subset=["růst"]).sort_values("růst", ascending=False)
    gtop = growth.head(15).reset_index()
    gtop["registry_name"] = gtop["registry_name"].str.title()
    fig = ch.bar_h(gtop, "registry_name", "růst",
                   title="Nejrychleji rostoucí úřady (2021–2026 vs. 2016–2020)",
                   color=SERIES[2], height=430, show_values=True,
                   value_fmt=".0%", x_title="změna počtu značek")
    fig.update_xaxes(tickformat=".0%")
    show(fig)
    st.caption("Zahrnuty úřady s alespoň 150 značkami celkem a 30 v prvním období.")

# =============================================================================
# 03 Objem vs. rychlost
# =============================================================================
section("Objem versus rychlost vyřízení",
        "velikost bubliny = počet značek · barva = podíl aktivních")

sc = reg[reg["n"] >= 100].copy()
sc["registry_label"] = sc["registry_name"].str.title()
sc["akt_share"] = sc["aktivni"] / sc["n"]
fig = ch.scatter_quadrant(
    sc, x="n", y="med_wait", size="n", label="registry_label",
    x_title="počet značek", y_title="medián čekání (dní)",
    color_values=sc["akt_share"], colorbar_title="podíl aktivních",
    height=480, annotate_top=10, log_x=True,
)
fig.update_xaxes(title="počet značek (logaritmická osa)")
show(fig)
note(
    "Přerušované čáry označují medián obou os. Úřady vlevo dole vyřizují málo žádostí, "
    "ale rychle; vpravo nahoře jsou velká, ale pomalejší pracoviště. "
    f"Celorepublikový medián čekání je <b>{fmt_num(med_all, 0)} dní</b>."
)

# =============================================================================
# 04 Koncentrace
# =============================================================================
section("Jak nerovnoměrně jsou značky rozloženy", "Lorenzova křivka registračních míst")

lz = mx.lorenz(reg.set_index("registry_name")["n"])
c1, c2 = st.columns([1.2, 1], gap="medium")
with c1:
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=lz["x"], y=lz["y"], mode="lines", name="skutečné rozdělení",
        line=dict(color=SERIES[0], width=2), fill="tozeroy",
        fillcolor="rgba(57,135,229,0.13)",
        hovertemplate="%{x:.0%} úřadů drží %{y:.0%} značek<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=[0, 1], y=[0, 1], mode="lines", name="rovnoměrné rozdělení",
        line=dict(color=C["ink_2"], width=2, dash="dot"), hoverinfo="skip"))
    fig.update_layout(
        title="Lorenzova křivka koncentrace úřadů", height=380,
        xaxis=dict(title="podíl úřadů (od největšího)", tickformat=".0%"),
        yaxis=dict(title="kumulovaný podíl značek", tickformat=".0%"))
    show(fig)
with c2:
    st.markdown("**Co čísla znamenají**")
    for label, value, desc in [
        ("Giniho koeficient", fmt_num(conc.get("gini", np.nan), 3),
         "Míra nerovnoměrnosti. 0 = všechny úřady stejně, 1 = vše u jednoho."),
        ("HHI", fmt_num(conc.get("hhi", np.nan) * 10000, 0),
         "Herfindahlův index (0–10 000). Pod 1 500 se trh považuje za nekoncentrovaný."),
        ("Podíl největšího úřadu", fmt_pct(conc.get("top1", np.nan)),
         "Praha jako jediné registrační místo pro celé hlavní město."),
        ("Úřadů na polovinu registru", fmt_int(conc.get("n_for_half", 0)),
         f"Zbývajících {fmt_int(conc.get('n', 0) - conc.get('n_for_half', 0))} úřadů "
         "si dělí druhou polovinu."),
    ]:
        st.markdown(
            f"<div class='card' style='margin-bottom:0.5rem'>"
            f"<div style='font-size:0.7rem;text-transform:uppercase;letter-spacing:0.09em;"
            f"color:#8b8a84;font-weight:600'>{label}</div>"
            f"<div style='font-size:1.25rem;font-weight:650;color:#fff'>{value}</div>"
            f"<div style='font-size:0.76rem;color:#8b8a84;line-height:1.4'>{desc}</div></div>",
            unsafe_allow_html=True)

# =============================================================================
# 05 Tematický profil regionů
# =============================================================================
section("Tematický profil oblastí",
        "index nadreprezentace — hodnota 1,0 znamená celorepublikový průměr")

themed = g[g["has_theme"]]
if len(themed) > 200:
    lift = mx.lift_matrix(themed, "oblast", "primary_theme", min_row=50, min_cell=10)
    lift = lift.reindex([o for o in OBLAST_ORDER if o in lift.index]).dropna(how="all")
    order = themed["primary_theme"].value_counts().index.tolist()
    lift = lift[[c for c in order if c in lift.columns]]
    show(ch.heatmap(lift, title="Které téma je v které oblasti nadprůměrné",
                    colorscale=ch.scale_div(), zmid=1.0, height=380,
                    text_fmt="%{text:.1f}", hover_label="index",
                    colorbar_title="index"))
    st.caption(
        "Index = pozorovaný podíl tématu v oblasti dělený jeho podílem v celé ČR. "
        "Modrá znamená podprůměr, červená nadprůměr. Zahrnuty jen oblasti s alespoň "
        "50 tematicky zařazenými značkami."
    )
else:
    st.info("Pro zvolený výběr není dost tematicky zařazených značek.")

# =============================================================================
# 06 Kompletní tabulka
# =============================================================================
section("Kompletní přehled registračních míst", "řaditelné, s exportem")

full = reg.copy()
full["registry_name"] = full["registry_name"].str.title()
# Podíly se do tabulky ukládají už v procentech, aby je printf formát zobrazil správně.
full["podil"] = 100 * full["n"] / full["n"].sum()
full["akt_pct"] = 100 * full["aktivni"] / full["n"]
for c in ("konverze", "premium", "temata"):
    full[c] = 100 * full[c]
out = full[["registry_name", "oblast", "n", "podil", "aktivni", "akt_pct",
            "med_wait", "konverze", "premium", "temata"]].rename(columns={
    "registry_name": "Registrační místo", "oblast": "Oblast", "n": "Značek",
    "podil": "Podíl registru", "aktivni": "Aktivních", "akt_pct": "Podíl aktivních",
    "med_wait": "Medián čekání (dní)", "konverze": "Konverze na vydání",
    "premium": "Podíl prémiových vozů", "temata": "Podíl „mluvících“ značek"})
pct = st.column_config.NumberColumn(format="%.1f %%")
st.dataframe(
    out, width="stretch", hide_index=True, height=420,
    column_config={
        "Značek": st.column_config.NumberColumn(format="%d"),
        "Podíl registru": st.column_config.ProgressColumn(
            format="%.2f %%", min_value=0.0, max_value=float(out["Podíl registru"].max())),
        "Aktivních": st.column_config.NumberColumn(format="%d"),
        "Podíl aktivních": pct,
        "Medián čekání (dní)": st.column_config.NumberColumn(format="%.0f"),
        "Konverze na vydání": pct,
        "Podíl prémiových vozů": pct,
        "Podíl „mluvících“ značek": pct,
    },
)
st.download_button(
    "Stáhnout jako CSV", out.to_csv(index=False).encode("utf-8-sig"),
    file_name="spz_registracni_mista.csv", mime="text/csv",
)

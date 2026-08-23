"""List 2 — Vývoj v čase: trend, sezónnost, kohorty."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from core import charts as ch
from core import metrics as mx
from core.context import ctx, page_header
from core.data import CZ_DOW, CZ_MONTHS, ts_counts
from core.render import show, table_view
from core.theme import SERIES
from core.ui import fmt_int, fmt_num, fmt_pct, note, section

ds, scope = ctx()
g = scope.gold
e = scope.episodes
as_of = pd.Timestamp(ds.gold["reserved_at"].max()).tz_localize(None)
cur_month = as_of.to_period("M").to_timestamp()

page_header(
    "Detailní analýza · Časová řada",
    "Vývoj v čase",
    "Poptávka po značkách na přání roste nepřetržitě od roku 2016. Tato stránka rozkládá "
    "růst na trend, sezónnost a chování jednotlivých ročníků — a odděluje tok "
    "(kolik značek přibylo) od stavu (kolik jich reálně jezdí).",
    scope,
)

# =============================================================================
# 01 Trend
# =============================================================================
section("Trend podle zvolené události", "poslední neúplný měsíc je z grafů vyloučen")

c = st.columns([1, 1, 2.4], gap="medium")
with c[0]:
    metric = st.selectbox(
        "Sledovaná událost",
        ["Rezervace", "Vydání na vozidlo", "Ukončení platnosti"],
        key="t_metric",
    )
with c[1]:
    gran = st.selectbox("Granularita", ["Měsíc", "Čtvrtletí", "Rok"], key="t_gran")

COL = {"Rezervace": "reserved_at", "Vydání na vozidlo": "issued_at",
       "Ukončení platnosti": "terminated_at"}[metric]
FREQ = {"Měsíc": "M", "Čtvrtletí": "Q", "Rok": "Y"}[gran]
ROLL = {"Měsíc": 12, "Čtvrtletí": 4, "Rok": None}[gran]
ROLL_LBL = {"Měsíc": "klouzavý průměr 12 M", "Čtvrtletí": "klouzavý průměr 4 Q", "Rok": ""}[gran]

ts = ts_counts(g, COL, FREQ)
ts = ts[ts["period"] < cur_month] if FREQ == "M" else ts[ts["period"].dt.year < as_of.year]

show(ch.line_ts(ts, "period", "n", color=SERIES[0], rolling=ROLL,
                rolling_label=ROLL_LBL or "klouzavý průměr",
                title=f"{metric} — {gran.lower()}ní řada",
                y_title=f"{metric.lower()} / {gran.lower()}", height=360))

c1, c2, c3 = st.columns(3, gap="medium")
peak = ts.loc[ts["n"].idxmax()] if len(ts) else None
with c1:
    st.markdown(
        f"<div class='card'><b style='color:#fff'>Vrchol řady</b><br>"
        f"<span style='font-size:1.4rem;color:#fff;font-weight:650'>{fmt_int(peak['n'])}</span> "
        f"<span style='color:#8b8a84'>· {peak['period']:%m/%Y}</span></div>"
        if peak is not None else "", unsafe_allow_html=True)
with c2:
    avg_recent = ts.tail(12)["n"].mean() if len(ts) >= 12 else np.nan
    avg_first = ts.head(12)["n"].mean() if len(ts) >= 12 else np.nan
    st.markdown(
        f"<div class='card'><b style='color:#fff'>Průměr posledních 12 období</b><br>"
        f"<span style='font-size:1.4rem;color:#fff;font-weight:650'>{fmt_num(avg_recent, 0)}</span> "
        f"<span style='color:#8b8a84'>· na začátku řady {fmt_num(avg_first, 0)}</span></div>",
        unsafe_allow_html=True)
with c3:
    tot = int(ts["n"].sum())
    st.markdown(
        f"<div class='card'><b style='color:#fff'>Celkem v řadě</b><br>"
        f"<span style='font-size:1.4rem;color:#fff;font-weight:650'>{fmt_int(tot)}</span> "
        f"<span style='color:#8b8a84'>událostí</span></div>", unsafe_allow_html=True)

# =============================================================================
# 02 Tok vs. stav
# =============================================================================
section("Tok versus stav", "kolik značek přibývá a kolik jich reálně jezdí")

fleet = ds.fleet[ds.fleet["ym"] < cur_month].copy()
c1, c2 = st.columns([1.35, 1], gap="medium")
with c1:
    long = pd.concat([
        fleet[["ym", "issued"]].rename(columns={"issued": "n"}).assign(typ="Vydání"),
        fleet[["ym", "terminated"]].rename(columns={"terminated": "n"}).assign(typ="Ukončení"),
    ])
    show(ch.multi_line(long, "ym", "n", "typ",
                       title="Přírůstky a úbytky značek v čase",
                       y_title="epizod za měsíc", height=340,
                       color_map={"Vydání": SERIES[2], "Ukončení": SERIES[7]}))
with c2:
    show(ch.line_ts(fleet, "ym", "active_fleet", color=SERIES[0],
                    title="Aktivní park (kumulovaný stav)",
                    y_title="značek na silnici", height=340, rolling=None))

net_12 = int(fleet.tail(12)["delta"].sum())
churn = fleet.tail(12)["terminated"].sum() / max(fleet.tail(12)["issued"].sum(), 1)
note(
    f"Za posledních 12 uzavřených měsíců přibylo čistě <b>{fmt_int(net_12)}</b> aktivních značek. "
    f"Na každých 100 vydaných značek připadá <b>{fmt_num(churn * 100, 0)}</b> ukončených — "
    "registr tedy zdaleka není nasycený a odliv zůstává výrazně pod přílivem."
)

# =============================================================================
# 03 Sezónnost
# =============================================================================
section("Sezónnost a rytmus úředních hodin",
        "časová razítka zdroje jsou v místním čase, hodina rezervace je proto vypovídající")

s = mx.seasonality(g, "res_month", "res_dow", "res_hour")
c1, c2, c3 = st.columns(3, gap="medium")
with c1:
    dm = pd.DataFrame({"m": [CZ_MONTHS[i - 1] for i in s["month"].index], "n": s["month"].values})
    idx = dm["n"] / dm["n"].mean()
    show(ch.bar_v(dm, "m", "n", title="Podle měsíce v roce", height=300,
                  color_values=pd.Series(idx.values), y_title="rezervací"))
with c2:
    dd = pd.DataFrame({"d": [CZ_DOW[i] for i in s["dow"].index], "n": s["dow"].values})
    show(ch.bar_v(dd, "d", "n", title="Podle dne v týdnu", height=300,
                  color_values=pd.Series((dd["n"] / dd["n"].mean()).values), y_title="rezervací"))
with c3:
    dh = pd.DataFrame({"h": [f"{i}" for i in s["hour"].index], "n": s["hour"].values})
    show(ch.bar_v(dh, "h", "n", title="Podle hodiny dne", height=300,
                  color_values=pd.Series((dh["n"] / dh["n"].mean()).values),
                  y_title="rezervací"))

work_hours = int(g.loc[g["res_hour"].between(7, 17), "res_hour"].count())
weekend = int(g.loc[g["res_dow"] >= 5, "res_dow"].count())
dow_counts = g["res_dow"].value_counts()
mon_wed = int(dow_counts.get(0, 0) + dow_counts.get(2, 0))
note(
    f"<b>Data nejsou o poptávce, ale o úřednících.</b> "
    f"{fmt_pct(work_hours / max(g['res_hour'].notna().sum(), 1))} rezervací nese časové "
    f"razítko mezi 7. a 18. hodinou a o víkendu vzniklo za deset let jen "
    f"{fmt_int(weekend)} záznamů. Nejsilnější jsou pondělí a středa — klasické úřední dny "
    f"českých registrů vozidel — které dohromady drží {fmt_pct(mon_wed / max(len(g), 1))} "
    "všech rezervací. V poledne je v datech zřetelná pauza na oběd."
)

# =============================================================================
# 04 Heatmapa rok × měsíc
# =============================================================================
section("Intenzita poptávky rok po roce", "počet rezervací v jednotlivých měsících")

hm = (g.dropna(subset=["res_year", "res_month"])
        .groupby(["res_year", "res_month"]).size().unstack(fill_value=0))
hm.index = [str(int(i)) for i in hm.index]
hm.columns = [CZ_MONTHS[int(c) - 1] for c in hm.columns]
c1, c2 = st.columns([1.5, 1], gap="medium")
with c1:
    show(ch.heatmap(hm, title="Rezervace: rok × měsíc", height=380,
                    hover_label="rezervací", colorbar_title="rezervací"))
with c2:
    yearly = g.groupby("res_year").size().reset_index(name="n")
    yearly = yearly[yearly["res_year"] < as_of.year]
    yearly["yoy"] = yearly["n"].pct_change()
    show(ch.bar_diverging(yearly.dropna(subset=["yoy"]), "res_year", "yoy",
                          title="Meziroční změna (uzavřené roky)", height=380))
table_view(
    hm.reset_index().rename(columns={"index": "rok"}),
    "Zobrazit matici rok × měsíc v tabulce",
)

# =============================================================================
# 05 Kohorty
# =============================================================================
section("Přežití ročníků vydání",
        "jaký podíl značek z daného ročníku je po N letech stále na původním vozidle")

co = mx.cohort_survival(g)
if len(co):
    piv = co.pivot(index="cohort", columns="year", values="rate")
    piv.index = [str(int(i)) for i in piv.index]
    piv.columns = [f"+{c} r." for c in piv.columns]
    c1, c2 = st.columns([1.4, 1], gap="medium")
    with c1:
        show(ch.heatmap(piv * 100, title="Retenční matice kohort (%)", height=400,
                        text_fmt="%{text:.0f}", hover_label="podíl aktivních (%)",
                        colorbar_title="% aktivních"))
    with c2:
        sv = mx.survival_curve(e)
        sv = sv[sv["days"] <= 3650]
        med_idx = (sv["survival"] - 0.5).abs().idxmin()
        med_days = int(sv.loc[med_idx, "days"])
        show(ch.step_curve(sv, "days", "survival",
                           title="Křivka přežití značky na jednom vozidle",
                           x_title="dní od vydání", y_title="podíl stále aktivních",
                           height=400, color=SERIES[2],
                           reference={f"medián ≈ {med_days // 365} r. {med_days % 365} dní":
                                      (med_days, 0.5)}))
    note(
        f"Polovina značek zůstane na jednom vozidle přibližně <b>{med_days / 365.25:.1f} roku</b> "
        "(Kaplanův–Meierův odhad nad epizodami Staging vrstvy, cenzorované epizody se počítají "
        "jako dosud běžící). Značka ale nekončí — po prodeji vozu se ve většině případů "
        "přenáší na další auto, což je vidět na listu <i>Životní cyklus</i>."
    )
    table_view(
        co.assign(rate=co["rate"].map(lambda v: fmt_pct(v)))
          .rename(columns={"cohort": "ročník vydání", "year": "let od vydání",
                           "alive": "stále aktivních", "base": "základna",
                           "rate": "míra přežití"}),
        "Zobrazit kohortní data v tabulce",
    )
else:
    st.info("Pro zvolený výběr není dost dat na kohortní analýzu.")

# =============================================================================
# 06 Rychlost vyřízení v čase
# =============================================================================
section("Zrychluje se vyřízení žádosti?", "medián a horní decil doby mezi rezervací a vydáním")

wt = (g.dropna(subset=["wait_days_clean", "res_year"])
        .groupby("res_year")["wait_days_clean"]
        .agg(median="median", p90=lambda x: x.quantile(0.9), n="size")
        .reset_index())
wt = wt[wt["n"] >= 50]
c1, c2 = st.columns([1.3, 1], gap="medium")
with c1:
    long = pd.concat([
        wt[["res_year", "median"]].rename(columns={"median": "n"}).assign(typ="medián"),
        wt[["res_year", "p90"]].rename(columns={"p90": "n"}).assign(typ="90. percentil"),
    ])
    show(ch.multi_line(long, "res_year", "n", "typ",
                       title="Doba od rezervace k vydání podle ročníku",
                       y_title="dní", height=340,
                       color_map={"medián": SERIES[0], "90. percentil": SERIES[3]}))
with c2:
    wb = g["wait_bucket"].value_counts().reindex(g["wait_bucket"].cat.categories).reset_index()
    wb.columns = ["bucket", "n"]
    show(ch.bar_h(wb.dropna(), "bucket", "n", title="Rozložení doby čekání",
                  color=SERIES[0], height=340))
st.caption(
    "Doba čekání je počítána jako rozdíl kalendářních dnů mezi rezervací a vydáním. "
    "Záporné hodnoty a hodnoty nad dva roky (dohromady méně než 0,1 % záznamů) "
    "jsou z výpočtu vyloučeny jako chyby pořadí událostí ve zdroji."
)

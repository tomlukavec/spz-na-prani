"""List 2: Vývoj v čase. Trend, tok proti stavu, sezónnost."""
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
from core.ui import fmt_int, fmt_num, fmt_pct, kpi, note, section

ds, scope = ctx()
g = scope.gold
as_of = pd.Timestamp(ds.gold["reserved_at"].max()).tz_localize(None)
cur_month = as_of.to_period("M").to_timestamp()

page_header(
    "Detailní analýza · Časová řada",
    "Vývoj v čase",
    "Poptávka po značkách na přání roste od roku 2016: trend, sezónnost, meziroční "
    "změny a přírůstky proti aktivnímu parku.",
    scope,
)

# =============================================================================
# 01 Trend
# =============================================================================
section("Trend podle zvolené události", "bez posledního neúplného měsíce")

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
GRAN_ADJ = {"Měsíc": "měsíční", "Čtvrtletí": "čtvrtletní", "Rok": "roční"}[gran]

ts = ts_counts(g, COL, FREQ)
ts = ts[ts["period"] < cur_month] if FREQ == "M" else ts[ts["period"].dt.year < as_of.year]

show(ch.line_ts(ts, "period", "n", color=SERIES[0], rolling=ROLL,
                rolling_label=ROLL_LBL or "klouzavý průměr",
                title=f"{metric} · {GRAN_ADJ} řada",
                y_title=f"{metric.lower()} / {gran.lower()}", height=360))

c1, c2, c3 = st.columns(3, gap="medium")
peak = ts.loc[ts["n"].idxmax()] if len(ts) else None
with c1:
    kpi(label="Vrchol řady",
        value=fmt_int(peak["n"]) if peak is not None else "-",
        note_text=f"v období {peak['period']:%m/%Y}" if peak is not None else "bez dat")
with c2:
    avg_recent = ts.tail(12)["n"].mean() if len(ts) >= 12 else np.nan
    avg_first = ts.head(12)["n"].mean() if len(ts) >= 12 else np.nan
    kpi(label="Průměr za 12 období", value=fmt_num(avg_recent, 0),
        note_text=f"na začátku řady {fmt_num(avg_first, 0)}")
with c3:
    tot = int(ts["n"].sum())
    kpi(label="Celkem v řadě", value=fmt_int(tot), note_text="součet uzavřených období")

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
note(
    f"Za posledních 12 měsíců přibylo čistě <b>{fmt_int(net_12)}</b> aktivních značek. "
    "Odliv zůstává hluboko pod přílivem, registr zdaleka není nasycený."
)

# =============================================================================
# 03 Sezónnost
# =============================================================================
section("Sezónnost a rytmus úředních hodin", "časová razítka jsou v místním čase")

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
note(
    "Data vypovídají spíš o úřednících než o poptávce: "
    f"<b>{fmt_pct(work_hours / max(g['res_hour'].notna().sum(), 1))}</b> rezervací vzniká "
    "mezi 7. a 18. hodinou. Nejsilnější jsou úřední dny, pondělí a středa."
)

# =============================================================================
# 04 Heatmapa rok × měsíc
# =============================================================================
section("Intenzita poptávky rok po roce", "počet rezervací po měsících")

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
    "Zobrazit tabulku rok × měsíc",
)

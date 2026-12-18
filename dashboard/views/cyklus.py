"""List 6: Životní cyklus, od rezervace přes vozidla až do depozitu."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import charts as ch
from core import metrics as mx
from core.context import ctx, page_header
from core.render import show, table_view
from core.theme import C, SERIES
from core.ui import (fmt_int, fmt_num, fmt_pct, kpi, note, plate_svg, rank_table,
                     section, spacer)

ds, scope = ctx()
g = scope.gold
e = scope.episodes.copy()

page_header(
    "Detailní analýza · Životní cyklus",
    "Životní cyklus značky",
    "Značka na přání často přežije auto, na kterém začala: její cesta od rezervace "
    "přes další vozy až do depozitu.",
    scope,
)

per_plate = e.groupby("plate_id").agg(
    epizod=("plate_id", "size"),
    znacek_vozu=("vehicle_brand", "nunique"),
    prvni=("reserved_at", "min"),
    posledni=("reserved_at", "max"),
)
multi = per_plate[per_plate["epizod"] > 1]

# =============================================================================
# KPI
# =============================================================================
KPIS = [
    dict(label="Epizod ve Staging vrstvě", value=fmt_int(len(e)),
         note_text=f"{fmt_int(len(per_plate))} unikátních značek", accent=SERIES[0]),
    dict(label="Značek s více epizodami", value=fmt_pct(len(multi) / max(len(per_plate), 1)),
         note_text=f"{fmt_int(len(multi))} značek na více vozech", accent=SERIES[1]),
    dict(label="Medián čekání na vydání",
         value=fmt_num(e["wait_days"].where(e["wait_days"].between(0, 730)).median(), 0),
         unit="dní", note_text="od rezervace k vydání", accent=SERIES[0]),
    dict(label="Medián držení na voze",
         value=fmt_num(e["holding_days_clean"].median() / 365.25, 1), unit="roku",
         note_text="jen ukončené epizody", accent=SERIES[2]),
    dict(label="Aktuálně v depozitu",
         value=fmt_int((e["stored_at"].notna() & e["terminated_at"].isna()).sum()),
         note_text="uloženo bez zápisu ukončení", accent=SERIES[3]),
    dict(label="Rekord v počtu vozidel", value=fmt_int(per_plate["epizod"].max()),
         note_text="epizod na jedné značce", accent=SERIES[4]),
]
for row in (KPIS[:3], KPIS[3:]):
    for col, k in zip(st.columns(3, gap="small"), row):
        with col:
            kpi(**k)

# =============================================================================
# 01 Trychtýř
# =============================================================================
section("Trychtýř evidenčních kroků", "podíl epizod, které dosáhnou daného stavu")

fc = mx.funnel_counts(e)
c1, c2 = st.columns([1.2, 1], gap="medium")
with c1:
    show(ch.funnel(fc["stage"].tolist(), fc["n"].tolist(), height=330))
with c2:
    st.markdown("**Konverze mezi kroky**")
    rows = []
    for i, r in fc.iterrows():
        conv = "-" if pd.isna(r["step_conv"]) else fmt_pct(r["step_conv"])
        rows.append(
            f"<tr><td class='name'>{r['stage']}</td>"
            f"<td class='num'>{fmt_int(r['n'])}</td>"
            f"<td class='num'>{fmt_pct(r['share'])}</td>"
            f"<td class='num'>{conv}</td></tr>"
        )
    st.markdown(
        "<table class='rank'><thead><tr><th>Krok</th>"
        "<th style='text-align:right'>Epizod</th>"
        "<th style='text-align:right'>Z rezervací</th>"
        "<th style='text-align:right'>Z předchozího</th></tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>",
        unsafe_allow_html=True,
    )
    spacer(10)
    term = mx.termination_summary(e)
    note(
        f"Ukončení není krok trychtýře, ale konec epizody: skončilo už "
        f"<b>{fmt_pct(term['share'])}</b> vydaných epizod, typicky při výměně vozu."
    )
    stored_open = int((e["stored_at"].notna() & e["terminated_at"].isna()).sum())
    note(
        f"Depozit také stojí mimo trychtýř: <b>{fmt_int(stored_open)}</b> epizod je "
        "uloženo na registru bez zapsaného ukončení."
    )

# =============================================================================
# 02 Doba čekání
# =============================================================================
section("Jak dlouho se čeká na vydání", "od rezervace po fyzické vydání")

w = e["wait_days"].where(e["wait_days"] >= 0)
w90 = w.where(w <= 90)
over90 = float((w > 90).mean()) if w.notna().any() else float("nan")
c1, c2 = st.columns([1.25, 1], gap="medium")
with c1:
    show(ch.histogram(w90, title="Doba čekání (0-90 dní)", nbins=45,
                      color=SERIES[0], height=340, x_title="dní od rezervace k vydání"))
    st.caption(
        f"Do 90 dní spadá {fmt_pct(1 - over90)} epizod, zbytek má chvost "
        "až několik let."
    )
with c2:
    wt = (g.dropna(subset=["wait_days_clean", "res_year"])
            .groupby("res_year")["wait_days_clean"]
            .agg(median="median", p90=lambda x: x.quantile(0.9), n="size")
            .reset_index())
    wt = wt[(wt["n"] >= 50) & (wt["res_year"] < ds.as_of.year)]   # bez neúplného roku
    long = pd.concat([
        wt[["res_year", "median"]].rename(columns={"median": "n"}).assign(typ="medián"),
        wt[["res_year", "p90"]].rename(columns={"p90": "n"}).assign(typ="90. percentil"),
    ])
    show(ch.multi_line(long, "res_year", "n", "typ",
                       title="Doba od rezervace k vydání podle ročníku",
                       y_title="dní", height=340,
                       color_map={"medián": SERIES[0], "90. percentil": SERIES[3]}))
    st.caption("Podle roku rezervace, jen uzavřené ročníky s 50+ značkami. Čekání nad "
               "dva roky je vyřazené jako chyba zdroje.")

q = w.quantile([0.25, 0.5, 0.75, 0.9, 0.99]).round(0)
st.caption(
    f"Čtvrtina epizod je vydána do **{int(q.loc[0.25])}** dní, polovina do "
    f"**{int(q.loc[0.5])}**, 90 % do **{int(q.loc[0.9])}** a 99 % do "
    f"**{int(q.loc[0.99])}** dní. Týž den je vyřízeno {fmt_pct((w == 0).mean())} epizod."
)

# =============================================================================
# 03 Přežití
# =============================================================================
section("Jak dlouho značka vydrží na jednom voze",
        "Kaplanův-Meierův odhad, běžící epizody jsou cenzorované")

sv = mx.survival_curve(e)
sv = sv[sv["days"] <= 3650]
if len(sv) > 2:
    med_idx = (sv["survival"] - 0.5).abs().idxmin()
    med_days = int(sv.loc[med_idx, "days"])

    marks = {}
    for target in (0.75, 0.5, 0.25):
        i = (sv["survival"] - target).abs().idxmin()
        yrs = int(sv.loc[i, "days"]) // 365
        unit = "roce" if yrs == 1 else "letech"
        marks[f"{int(target * 100)} % po {yrs} {unit}"] = (
            int(sv.loc[i, "days"]), float(sv.loc[i, "survival"]))
    c1, c2 = st.columns([1.4, 1], gap="medium")
    with c1:
        show(ch.step_curve(sv, "days", "survival", height=380, color=SERIES[2],
                           title="Podíl epizod, které ještě trvají",
                           x_title="dní od vydání značky", y_title="podíl trvajících",
                           reference=marks))
    with c2:
        reuse = per_plate["epizod"].clip(upper=8).value_counts().sort_index().reset_index()
        reuse.columns = ["epizod", "n"]
        reuse["epizod"] = reuse["epizod"].astype(int).astype(str).replace({"8": "8+"})
        show(ch.bar_v(reuse, "epizod", "n", title="Kolik vozidel jedna značka vystřídá",
                      y_title="značek", height=380, color=SERIES[6], show_values=True))
    note(
        f"Polovina značek zůstane na jednom voze zhruba "
        f"<b>{med_days / 365.25:.1f} roku</b>, tedy běžnou dobu držení auta. "
        "Značka se nemění proto, že by se omrzela, ale proto, že se mění vůz."
    )

# =============================================================================
# 04 Kam značka putuje
# =============================================================================
section("Kam se značka stěhuje", "přechody mezi značkami aut u opakovaně použitých RZ")

tr = mx.brand_transitions(e, top_brands=7)
if len(tr):
    named = sorted(n for n in set(tr["src"]) | set(tr["dst"]) if n != "Ostatní")
    nodes = named + ["Ostatní"]
    labels = [f"{n} →" for n in nodes] + [f"→ {n}" for n in nodes]
    idx_src = {n: i for i, n in enumerate(nodes)}
    idx_dst = {n: i + len(nodes) for i, n in enumerate(nodes)}
    palette = [SERIES[i] for i in range(len(named))] + [C["neutral"]]
    node_colors = palette + palette
    c1, c2 = st.columns([1.5, 1], gap="medium")
    with c1:
        show(ch.sankey(
            labels,
            [idx_src[s] for s in tr["src"]],
            [idx_dst[d] for d in tr["dst"]],
            tr["n"].tolist(),
            node_colors=node_colors,
            title="Předchozí vůz → následující vůz", height=470,
        ))
    with c2:
        same = tr[tr["src"] == tr["dst"]]["n"].sum() / max(tr["n"].sum(), 1)
        st.markdown("**Nejčastější přechody**")
        top_tr = tr.head(12).copy()
        top_tr["prechod"] = (top_tr["src"].str.title() + " → " + top_tr["dst"].str.title())
        rank_table(top_tr, "prechod", "n", ("Přechod", "Případů"), limit=12,
                   color=SERIES[2])
        spacer(8)
        note(
            f"V <b>{fmt_pct(same)}</b> případů zůstává majitel u stejné značky auta, "
            "RZ na přání tak ukazuje i věrnost výrobci."
        )
    table_view(
        tr.rename(columns={"src": "Z vozidla", "dst": "Na vozidlo", "n": "Případů"}),
        "Zobrazit všechny přechody",
    )
else:
    st.info("Ve zvoleném výběru nejsou žádné opakovaně použité značky se známým vozidlem.")

# =============================================================================
# 05 Cestovatelé
# =============================================================================
section("Největší cestovatelé", "značky, které vystřídaly nejvíc vozidel")

travellers = (per_plate.sort_values(["epizod", "znacek_vozu"], ascending=False)
                        .head(30).reset_index())
if len(travellers):
    c1, c2 = st.columns([1, 1.5], gap="medium")
    with c1:
        tw = travellers.head(15).copy()
        tw["_roku"] = ((tw["posledni"] - tw["prvni"]).dt.days / 365.25).map(
            lambda v: fmt_num(v, 1))
        rank_table(tw, "plate_id", "epizod", ("Značka", "Epizod"),
                   extra={"_roku": "Rozpětí (let)"}, limit=15, color=SERIES[4])
    with c2:
        pick = st.selectbox("Prohlédnout historii značky",
                            travellers["plate_id"].tolist(), key="lc_plate")
        hist = (e[e["plate_id"] == pick]
                .sort_values("reserved_at")
                .reset_index(drop=True))
        st.markdown(plate_svg(pick, width=250), unsafe_allow_html=True)
        spacer(8)

        # Časová osa epizod
        fig = go.Figure()
        for i, r in hist.iterrows():
            start = r["issued_at"] if pd.notna(r["issued_at"]) else r["reserved_at"]
            end = (r["terminated_at"] if pd.notna(r["terminated_at"])
                   else pd.Timestamp(e["reserved_at"].max()))
            brand = r["vehicle_brand"] if pd.notna(r["vehicle_brand"]) and r["vehicle_brand"] else "neuvedeno"
            model = r["vehicle_model"] if pd.notna(r["vehicle_model"]) else ""
            office = r["registry_name"] if pd.notna(r["registry_name"]) else ""
            label = f"{i + 1}. {str(brand).title()}"
            # Na datové ose je délka pruhu v milisekundách, ne ve dnech.
            fig.add_trace(go.Bar(
                y=[label], x=[(end - start).total_seconds() * 1000], base=[start], orientation="h",
                marker=dict(color=SERIES[i % len(SERIES)], cornerradius=4,
                            line=dict(color=C["surface"], width=1)),
                hovertemplate=(f"<b>{str(brand).title()}</b> "
                               f"{model}<br>"
                               f"{start:%-d. %-m. %Y} až "
                               f"{'dosud' if pd.isna(r['terminated_at']) else f'{end:%-d. %-m. %Y}'}"
                               f"<br>{office}<extra></extra>"),
                showlegend=False,
            ))
        fig.update_layout(
            title=f"Historie značky {pick}", height=max(220, min(26 * len(hist) + 90, 640)),
            bargap=0.3, xaxis=dict(type="date", showgrid=True),
            yaxis=dict(showgrid=False, autorange="reversed"),
            margin=dict(l=8, r=8, t=56, b=8),
        )
        show(fig)
        st.caption(
            "Každý pruh je jedna epizoda od vydání po ukončení. "
            "Pruh bez konce znamená, že značka jezdí dodnes."
        )

# =============================================================================
# 06 Depozit
# =============================================================================
section("Pauza mezi vozy", "jak dlouho značka čeká na další auto")

gap = e["gap_days_clean"]
c1, c2 = st.columns([1.3, 1], gap="medium")
with c1:
    buckets = pd.cut(gap, bins=[-0.1, 0, 7, 30, 90, 365, 1825],
                     labels=["týž den", "do týdne", "8-30 dní", "1-3 měsíce",
                             "3-12 měsíců", "1-5 let"])
    bb = buckets.value_counts().reindex(buckets.cat.categories).reset_index()
    bb.columns = ["doba", "n"]
    show(ch.bar_h(bb, "doba", "n", title="Délka pauzy podle pásma",
                  color=SERIES[3], height=330))
with c2:
    spacer(30)
    same_day = float((gap == 0).mean()) if gap.notna().any() else float("nan")
    note(
        f"Týž den proběhne <b>{fmt_pct(same_day)}</b> přesunů: značka jde z prodávaného "
        "auta rovnou na nové. Delší pauza znamená, že nový vůz přišel až po měsících.",
    )
    st.caption(
        "Pauza se počítá od ukončení na jednom voze po vydání na dalším. Pole "
        "`datum_ulozeni_na_rm` značí konec platnosti záznamu, ne depozit "
        "(viz Datový model a kvalita)."
    )

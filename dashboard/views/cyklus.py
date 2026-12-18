"""List 6 — Životní cyklus: od rezervace přes vozidla až do depozitu."""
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
    "Značka na přání přežije vozidlo, na kterém začala. Staging vrstva drží celou historii: "
    "jedna značka může projít pěti auty za deset let, mezitím čekat v depozitu registru "
    "a znovu se vynořit na jiném voze. Tato stránka sleduje celý ten oběh.",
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
cols = st.columns(6, gap="small")
for col, k in zip(cols, [
    dict(label="Epizod ve Staging vrstvě", value=fmt_int(len(e)),
         note_text=f"nad {fmt_int(len(per_plate))} unikátními značkami"),
    dict(label="Značek s více epizodami", value=fmt_pct(len(multi) / max(len(per_plate), 1)),
         note_text=f"{fmt_int(len(multi))} značek prošlo více vozidly", accent=SERIES[1]),
    dict(label="Medián čekání na vydání",
         value=fmt_num(e["wait_days"].where(e["wait_days"].between(0, 730)).median(), 0),
         unit="dní", accent=SERIES[0]),
    dict(label="Medián života na jednom voze",
         value=fmt_num(e["holding_days_clean"].median() / 365.25, 1), unit="roku",
         note_text="jen ukončené epizody", accent=SERIES[2]),
    dict(label="Aktuálně v depozitu",
         value=fmt_int((e["stored_at"].notna() & e["terminated_at"].isna()).sum()),
         note_text="uloženo na registru bez zápisu ukončení", accent=SERIES[3]),
    dict(label="Rekord v počtu vozidel", value=fmt_int(per_plate["epizod"].max()),
         note_text="epizod na jedné značce", accent=SERIES[4]),
]):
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
        conv = "–" if pd.isna(r["step_conv"]) else fmt_pct(r["step_conv"])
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
        f"Ukončení stojí mimo trychtýř: není to krok k cíli, ale konec epizody. "
        f"Z {fmt_int(term['issued'])} vydaných epizod už {fmt_int(term['ended'])} "
        f"({fmt_pct(term['share'])}) na vozidle skončilo, typicky při výměně vozu."
    )
    stored_open = int((e["stored_at"].notna() & e["terminated_at"].isna()).sum())
    note(
        f"Depozit stojí mimo trychtýř: {fmt_int(int(e['stored_at'].notna().sum()))} epizod má "
        f"datum uložení na registru, z toho {fmt_int(stored_open)} bez zaevidovaného ukončení. "
        "Značka může být fyzicky odložena dřív, než úřad uzavře záznam na vozidle."
    )

# =============================================================================
# 02 Doba čekání
# =============================================================================
section("Jak dlouho se čeká na vydání", "rozdíl mezi rezervací a fyzickým vydáním")

w = e["wait_days"].where(e["wait_days"] >= 0)
w90 = w.where(w <= 90)
over90 = float((w > 90).mean()) if w.notna().any() else float("nan")
c1, c2 = st.columns([1.25, 1], gap="medium")
with c1:
    show(ch.histogram(w90, title="Rozložení doby čekání (0–90 dní)", nbins=45,
                      color=SERIES[0], height=340, x_title="dní od rezervace k vydání"))
    st.caption(
        f"Graf zobrazuje prvních 90 dní, do kterých spadá "
        f"{fmt_pct(1 - over90)} všech epizod. Zbylých {fmt_pct(over90)} má delší chvost "
        "až do několika let a rozložení by opticky zploštilo."
    )
with c2:
    by_year = e.dropna(subset=["res_year"]).copy()
    by_year["w"] = by_year["wait_days"].where(by_year["wait_days"].between(0, 120))
    by_year = by_year.dropna(subset=["w"])
    by_year["rok"] = by_year["res_year"].astype(int).astype(str)
    show(ch.box_by(by_year, "rok", "w", title="Doba čekání podle ročníku (0–120 dní)",
                   height=340, color=SERIES[0], y_title="dní"))

q = w.quantile([0.25, 0.5, 0.75, 0.9, 0.99]).round(0)
st.caption(
    "Kvantily doby čekání: "
    + " · ".join(f"**{int(k * 100)}. percentil** {int(v)} dní" for k, v in q.items())
    + f". Tentýž den je vyřízeno {fmt_pct((w == 0).mean())} epizod."
)

# =============================================================================
# 03 Přežití
# =============================================================================
section("Jak dlouho značka vydrží na jednom voze",
        "Kaplanův–Meierův odhad · běžící epizody vstupují jako cenzorované")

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
                           title="Podíl epizod, které v daný den ještě trvají",
                           x_title="dní od vydání značky", y_title="podíl trvajících",
                           reference=marks))
    with c2:
        reuse = per_plate["epizod"].clip(upper=8).value_counts().sort_index().reset_index()
        reuse.columns = ["epizod", "n"]
        reuse["epizod"] = reuse["epizod"].astype(int).astype(str).replace({"8": "8+"})
        show(ch.bar_v(reuse, "epizod", "n", title="Kolik vozidel jedna značka vystřídá",
                      y_title="značek", height=380, color=SERIES[6], show_values=True))
    note(
        f"Polovina značek zůstane na jednom vozidle přibližně "
        f"<b>{med_days / 365.25:.1f} roku</b>. To odpovídá běžné době držení auta v ČR — "
        "značka se tedy nemění proto, že by se omrzela, ale protože se mění vůz. "
        f"A při té příležitosti si ji {fmt_pct(len(multi) / max(len(per_plate), 1))} majitelů "
        "přenese na nový."
    )

# =============================================================================
# 04 Kam značka putuje
# =============================================================================
section("Kam se značka stěhuje", "přechod mezi značkami vozidel u opakovaně použitých RZ")

tr = mx.brand_transitions(e, top_brands=7)
if len(tr):
    named = sorted(n for n in set(tr["src"]) | set(tr["dst"]) if n != "Ostatní")
    nodes = named + ["Ostatní"]
    labels = [f"{n} →" for n in nodes] + [f"→ {n}" for n in nodes]
    idx_src = {n: i for i, n in enumerate(nodes)}
    idx_dst = {n: i + len(nodes) for i, n in enumerate(nodes)}
    palette = [SERIES[i] for i in range(len(named))] + ["#4a4c53"]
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
            f"V <b>{fmt_pct(same)}</b> případů zůstává majitel u téže značky vozu — "
            "značka na přání je tedy i dobrým ukazatelem loajality ke značce automobilu."
        )
    table_view(
        tr.rename(columns={"src": "Z vozidla", "dst": "Na vozidlo", "n": "Případů"}),
        "Zobrazit všechny přechody v tabulce",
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
            brand = r["vehicle_brand"] or "neuvedeno"
            label = f"{i + 1}. {str(brand).title()}"
            fig.add_trace(go.Bar(
                y=[label], x=[(end - start).days], base=[start], orientation="h",
                marker=dict(color=SERIES[i % len(SERIES)], cornerradius=4,
                            line=dict(color=C["surface"], width=1)),
                hovertemplate=(f"<b>{str(brand).title()}</b> "
                               f"{str(r['vehicle_model'] or '')}<br>"
                               f"{start:%-d. %-m. %Y} – "
                               f"{'dosud' if pd.isna(r['terminated_at']) else f'{end:%-d. %-m. %Y}'}"
                               f"<br>{r['registry_name'] or ''}<extra></extra>"),
                showlegend=False,
            ))
        fig.update_layout(
            title=f"Historie značky {pick}", height=max(220, 42 * len(hist) + 90),
            bargap=0.35, xaxis=dict(type="date", showgrid=True),
            yaxis=dict(showgrid=False, autorange="reversed"),
            margin=dict(l=8, r=8, t=56, b=8),
        )
        show(fig)
        st.caption(
            "Každý pruh je jedna epizoda — od vydání značky na vozidlo po její ukončení. "
            "Poslední pruh bez data ukončení znamená, že značka na voze jezdí dodnes."
        )

# =============================================================================
# 06 Depozit
# =============================================================================
section("Pauza mezi vozy", "jak dlouho značka nejezdí, než ji majitel přendá na další auto")

gap = e["gap_days_clean"]
c1, c2 = st.columns([1.3, 1], gap="medium")
with c1:
    show(ch.histogram(gap.where(gap <= 365), title="Pauza mezi vozidly (0–365 dní)",
                      nbins=60, color=SERIES[3], height=330,
                      x_title="dní mezi ukončením a dalším vydáním"))
with c2:
    buckets = pd.cut(gap, bins=[-0.1, 0, 7, 30, 90, 365, 1825],
                     labels=["týž den", "do týdne", "8–30 dní", "1–3 měsíce",
                             "3–12 měsíců", "1–5 let"])
    bb = buckets.value_counts().reindex(buckets.cat.categories).reset_index()
    bb.columns = ["doba", "n"]
    show(ch.bar_h(bb, "doba", "n", title="Délka pauzy podle pásma",
                  color=SERIES[3], height=330))

same_day = float((gap == 0).mean()) if gap.notna().any() else float("nan")
note(
    f"Medián pauzy je <b>{fmt_num(gap.median(), 0)} dní</b> a "
    f"{fmt_pct(same_day)} přesunů proběhne ještě týž den — značka se z prodávaného "
    "auta přendá rovnou na nové. Delší pauzy odpovídají situacím, kdy majitel "
    "auto prodal a nové si pořídil až po měsících.",
)
st.caption(
    "Pauza se počítá jako rozdíl mezi ukončením značky na jednom voze a jejím vydáním "
    "na dalším. Pole `datum_ulozeni_na_rm` k tomu použít nelze — funguje jako konec "
    "platnosti záznamu, nikoli jako fyzický depozit (viz list Datový model a kvalita)."
)

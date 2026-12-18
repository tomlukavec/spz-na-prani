"""List 7: Datový model a kvalita, medailonová architektura pod dashboardem."""
from __future__ import annotations

import html

import pandas as pd
import streamlit as st
import yaml

from core import charts as ch
from core import metrics as mx
from core.config import BQ_PROJECT, REPO_ROOT
from core.context import ctx, page_header
from core.render import show, table_view
from core.theme import C, SERIES, STATUS
from core.ui import (fmt_date, fmt_int, fmt_pct, kpi, note, plural, section,
                     spacer)

ds, scope = ctx()

page_header(
    "Data · Datová vrstva",
    "Datový model a kvalita",
    "Mage.ai plní RAW, dbt nad ním staví Staging a Gold: co se mezi vrstvami děje "
    "a kde má zdroj slabá místa.",
)

L = ds.layers
raw, stg, gold = L["raw"], L["staging"], L["marts"]
as_of = pd.Timestamp(ds.gold["reserved_at"].max()).tz_localize(None)
today = pd.Timestamp.now().normalize()

# =============================================================================
# KPI
# =============================================================================
dedup = 1 - gold.rows / max(stg.rows, 1)
parse_ok = ds.parse_ok
freshness = (today - as_of).days

KPIS = [
    dict(label="RAW · spz_raw", value=fmt_int(raw.rows),
         note_text="řádků, vše jako STRING", accent=SERIES[3]),
    dict(label="Staging · spz_stg", value=fmt_int(stg.rows),
         note_text="řádků, typované timestampy", accent=SERIES[0]),
    dict(label="Gold · spz_overview", value=fmt_int(gold.rows),
         note_text="unikátních značek, bez historie", accent=SERIES[2]),
    dict(label="Úspěšnost parsování data", value=fmt_pct(parse_ok),
         note_text="datum rezervace ze zdroje", accent=SERIES[2]),
    dict(label="Stáří dat", value=fmt_int(freshness),
         unit=plural(freshness, "den", "dny", "dní"),
         note_text=f"poslední záznam {fmt_date(as_of)}", accent=SERIES[1],
         higher_is_better=False),
    dict(label="Sloupců v Gold vrstvě", value=fmt_int(gold.n_columns),
         note_text=f"+ {fmt_int(ds.n_derived_columns)} odvozených v dashboardu",
         accent=SERIES[6]),
]
for row in (KPIS[:3], KPIS[3:]):
    for col, k in zip(st.columns(3, gap="small"), row):
        with col:
            kpi(**k)

# =============================================================================
# 01 Lineage
# =============================================================================
section("Tok dat od zdroje k dashboardu", "medailonová architektura")

STEPS = [
    ("Portál dopravy", "dataovozidlech.cz", "CSV ≈ 10 MB · cp1250",
     "Zdroj", "var(--ink-muted)"),
    ("RAW · spz_00", "spz_raw", f"{fmt_int(raw.rows)} řádků · {raw.n_columns} sloupců",
     "Mage.ai · extract_spz + load_spz", SERIES[3]),
    ("Staging · spz_10", "spz_stg", f"{fmt_int(stg.rows)} řádků · {stg.n_columns} sloupců",
     "dbt · transform_spz.sql", SERIES[0]),
    ("Marts · spz_20", "spz_overview", f"{fmt_int(gold.rows)} řádků · {gold.n_columns} sloupců",
     "dbt · spz_overview.sql", SERIES[2]),
    ("Sémantická vrstva", "pandas", f"{len(ds.gold.columns)} sloupců · slovník + geografie",
     "dashboard/core", SERIES[6]),
]
cards = []
for i, (title, sub, meta, owner, color) in enumerate(STEPS):
    arrow = ("<div style='display:flex;align-items:center;color:var(--ink-muted);"
             "font-size:1.4rem;padding:0 0.15rem'>›</div>") if i else ""
    cards.append(
        f"{arrow}<div style='flex:1;min-width:0;background:var(--surface);"
        f"border:1px solid var(--hairline);border-radius:12px;padding:0.85rem 0.9rem;"
        f"border-top:3px solid {color}'>"
        f"<div style='font-size:0.9rem;font-weight:650;color:var(--ink);line-height:1.2'>"
        f"{html.escape(title)}</div>"
        f"<div style='font-family:ui-monospace,Menlo,monospace;font-size:0.74rem;"
        f"color:{color};margin:0.25rem 0 0.4rem'>{html.escape(sub)}</div>"
        f"<div style='font-size:0.75rem;color:var(--ink-2);line-height:1.4'>"
        f"{html.escape(meta)}</div>"
        f"<div style='font-size:0.7rem;color:var(--ink-muted);margin-top:0.35rem'>"
        f"{html.escape(owner)}</div></div>"
    )
st.markdown(f"<div style='display:flex;gap:0.35rem;align-items:stretch'>{''.join(cards)}</div>",
            unsafe_allow_html=True)
spacer(16)

c1, c2 = st.columns([1.2, 1], gap="medium")
with c1:
    steps = pd.DataFrame({
        "vrstva": ["RAW (spz_raw)", "Staging (spz_stg)", "Gold (spz_overview)"],
        "n": [raw.rows, stg.rows, gold.rows],
    })
    fig = ch.bar_h(steps, "vrstva", "n", title="Počet řádků po vrstvách",
                   color=SERIES[0], height=250)
    show(fig)
    st.caption(
        f"RAW i Staging mají jeden řádek na epizodu. Gold přes `QUALIFY ROW_NUMBER()` "
        f"drží jen poslední stav značky a ubere {fmt_pct(dedup)} řádků."
    )
with c2:
    ep = ds.episodes.groupby("plate_id").size()
    dist = ep.clip(upper=6).value_counts().sort_index().reset_index()
    dist.columns = ["epizod", "n"]
    dist["epizod"] = dist["epizod"].astype(int).astype(str).replace({"6": "6+"})
    show(ch.bar_v(dist, "epizod", "n",
                  title="Řádků Staging vrstvy na značku",
                  y_title="značek", height=250, color=SERIES[6], show_values=True))

note(
    "Gold odpovídá na otázku <i>„kolik je značek“</i>, historii ale nevidí. "
    "Doby držení a přesuny mezi vozy proto list Životní cyklus počítá ze Staging vrstvy."
)

# =============================================================================
# 02 Úplnost
# =============================================================================
section("Úplnost sloupců", "podíl vyplněných hodnot ve vrstvách")

t1, t2, t3 = st.tabs(["RAW", "Staging", "Gold"])
for tab, layer, label in ((t1, raw, "RAW"), (t2, stg, "Staging"), (t3, gold, "Gold")):
    with tab:
        comp = layer.completeness.sort_values("podíl")
        comp["_pct"] = comp["podíl"] * 100
        fig = ch.bar_h(comp, "sloupec", "_pct",
                       title=f"{label}: vyplněnost sloupců (%)",
                       color=SERIES[0], height=max(240, 26 * len(comp) + 70),
                       show_values=False)
        fig.update_xaxes(range=[0, 100], ticksuffix=" %")
        show(fig)
        table_view(
            comp.assign(podíl=comp["podíl"].map(lambda v: fmt_pct(v)))[
                ["sloupec", "vyplněno", "chybí", "podíl"]],
            f"Zobrazit tabulku úplnosti ({label})",
        )

st.caption(
    "RAW ukládá prázdné hodnoty jako `''`, Staging je přes `NULLIF` mění na `NULL`. "
    "Pokles vyplněnosti tedy není ztráta dat, ale správné otypování."
)

# =============================================================================
# 03 Ověřené kontroly kvality
# =============================================================================
section("Kontroly kvality", "každý nález ověřený proti datům")

an = mx.anomaly_report(ds.gold, ds.episodes)
an = an.sort_values(["závažnost", "počet"],
                    key=lambda col: col.map(mx.SEVERITY_ORDER) if col.name == "závažnost" else -col)

sev_color = {"critical": STATUS["critical"], "warning": STATUS["warning"], "ok": STATUS["good"]}
sev_icon = {"critical": "✕", "warning": "!", "ok": "✓"}

n_ok = int((an["závažnost"] == "ok").sum())
n_warn = int((an["závažnost"] == "warning").sum())
n_crit = int((an["závažnost"] == "critical").sum())
crit_rows = int(an.loc[an["závažnost"] == "critical", "počet"].sum())

k1, k2, k3, k4 = st.columns(4, gap="small")
for col, k in zip((k1, k2, k3, k4), [
    dict(label="Provedených kontrol", value=fmt_int(len(an)), accent=SERIES[0],
         note_text="nad Gold i Staging vrstvou"),
    dict(label="Vysvětleno jako záměr", value=fmt_int(n_ok), accent=STATUS["good"],
         note_text="chování zdroje, ne chyba"),
    dict(label="K prověření", value=fmt_int(n_warn), accent=STATUS["warning"],
         note_text="bez dopadu na závěry"),
    dict(label="Skutečných chyb zdroje", value=fmt_int(crit_rows),
         unit=plural(crit_rows, "řádek", "řádky", "řádků"),
         accent=STATUS["critical"], higher_is_better=False,
         note_text=f"{fmt_int(n_crit)} {plural(n_crit, 'kontrola', 'kontroly', 'kontrol')}, "
                   f"{fmt_pct(crit_rows / len(ds.episodes), 4)} epizod"),
]):
    with col:
        kpi(**k)

spacer(14)

rows = []
for _, r in an.iterrows():
    c = sev_color[r["závažnost"]]
    rows.append(
        f"<tr>"
        f"<td style='width:1.4rem;color:{c};font-weight:700;vertical-align:top'>"
        f"{sev_icon[r['závažnost']]}</td>"
        f"<td class='name' style='vertical-align:top;width:15rem'>{html.escape(r['kontrola'])}"
        f"<div style='font-weight:500;color:{c};font-size:0.72rem;margin-top:0.15rem'>"
        f"{html.escape(r['verdikt'])}</div></td>"
        f"<td class='num' style='width:5.5rem;vertical-align:top'>{fmt_int(r['počet'])}</td>"
        f"<td class='num' style='width:5rem;vertical-align:top'>{fmt_pct(r['podíl'], 3)}</td>"
        f"<td style='font-size:0.8rem;vertical-align:top'>{html.escape(r['zjištění'])}</td>"
        f"<td style='font-size:0.78rem;color:{C['ink_muted']};vertical-align:top;width:24%'>"
        f"{html.escape(r['dopad'])}</td>"
        f"</tr>"
    )
st.markdown(
    "<table class='rank'><thead><tr><th></th><th>Kontrola a verdikt</th>"
    "<th style='text-align:right'>Záznamů</th><th style='text-align:right'>Podíl</th>"
    "<th>Co ověření ukázalo</th><th>Jak to dashboard řeší</th></tr></thead>"
    f"<tbody>{''.join(rows)}</tbody></table>",
    unsafe_allow_html=True,
)
spacer(16)

note(
    "Dvě kontroly odhalily nepochopení zdroje, ne chyby: sedm znaků mají motocykly a "
    "<code>datum_ulozeni_na_rm</code> je konec platnosti řádku. Skutečné chyby tvoří jen "
    f"<b>{fmt_pct(crit_rows / len(ds.episodes), 4)}</b> epizod."
)

# --- Důkazy k oběma přehodnoceným nálezům -----------------------------------
with st.expander("Důkazy: proč sedmiznakové značky nejsou anomálie"):
    ct = pd.crosstab(ds.gold["vehicle_type"], ds.gold["plate_len"])
    ct.columns = [f"{c} znaků" for c in ct.columns]
    share = (ct.div(ct.sum(axis=1), axis=0) * 100).round(1)
    c1, c2 = st.columns([1, 1], gap="medium")
    with c1:
        st.markdown("**Počet značek podle typu vozidla a délky**")
        st.dataframe(ct.reset_index().rename(columns={"vehicle_type": "Typ vozidla"}),
                     width="stretch", hide_index=True)
    with c2:
        st.markdown("**Podíl délek v rámci typu vozidla (%)**")
        st.dataframe(share.reset_index().rename(columns={"vehicle_type": "Typ vozidla"}),
                     width="stretch", hide_index=True)
    st.caption(
        "Sedm znaků má 99 % motocyklů a jen 0,1 % ostatních vozidel. Sedmiznakové "
        "„osobní automobily“ jsou z velké části čtyřkolky a mopedy, které klasifikátor nepozná."
    )

with st.expander("Důkazy: proč „depozit“ není depozit"):
    ep = ds.episodes.sort_values(["plate_id", "reserved_at"]).copy()
    ep["reserved_next"] = ep.groupby("plate_id")["reserved_at"].shift(-1)
    with_next = ep[ep["reserved_next"].notna() & ep["stored_at"].notna()]
    match = float((with_next["stored_at"] == with_next["reserved_next"]).mean())
    last_with_stored = int(ep[ep["reserved_next"].isna() & ep["stored_at"].notna()].shape[0])
    c1, c2, c3 = st.columns(3, gap="small")
    for col, (lab, val, sub) in zip((c1, c2, c3), [
        ("Shoda s další rezervací", fmt_pct(match),
         f"z {fmt_int(len(with_next))} epizod s pokračováním"),
        ("Aktuální řádky s polem", fmt_int(last_with_stored),
         f"z {fmt_int(len(ds.gold))} posledních epizod"),
        ("Nevydáno, přesto uloženo",
         fmt_int(int((ds.episodes['issued_at'].isna() & ds.episodes['stored_at'].notna()).sum())),
         "propadlé rezervace zpět ve fondu"),
    ]):
        with col:
            kpi(label=lab, value=val, note_text=sub)
    st.caption(
        "Pole se chová jako `valid_to` pomalu se měnící dimenze. Pauzu mezi vozy "
        "proto dashboard počítá od ukončení po další vydání."
    )

with st.expander("Důkazy: rozdílná granularita časových polí"):
    gran = []
    for c in ["reserved_at", "assigned_at", "issued_at", "terminated_at", "stored_at"]:
        col = ds.episodes[c].dropna()
        midnight = float(((col.dt.hour == 0) & (col.dt.minute == 0)
                          & (col.dt.second == 0)).mean()) if len(col) else float("nan")
        gran.append({"Pole": c, "Vyplněno": len(col),
                     "Jen datum (00:00:00)": round(100 * midnight, 1)})
    gdf = pd.DataFrame(gran)
    c1, c2 = st.columns([1, 1.2], gap="medium")
    with c1:
        st.dataframe(gdf, width="stretch", hide_index=True,
                     column_config={"Jen datum (00:00:00)":
                                    st.column_config.NumberColumn(format="%.1f %%")})
    with c2:
        fig = ch.bar_h(gdf.rename(columns={"Pole": "pole",
                                           "Jen datum (00:00:00)": "podil"}),
                       "pole", "podil", title="Podíl hodnot bez času (%)",
                       color=SERIES[3], height=250, show_values=True)
        fig.update_xaxes(range=[0, 105], ticksuffix=" %")
        show(fig)
    st.caption(
        "Ukončení má zdroj jen jako datum, vydání a rezervaci i s časem. Doby se proto "
        "počítají v kalendářních dnech, jinak by týž den vycházel jako minus jeden den."
    )

# =============================================================================
# 04 Datový slovník z dbt
# =============================================================================
section("Datový slovník", "popisy sloupců přímo z dbt YAML")


@st.cache_data(show_spinner=False)
def load_dbt_docs() -> pd.DataFrame:
    rows = []
    for path, layer in (
        (REPO_ROOT / "dbt" / "models" / "staging" / "transform_spz.yml", "Staging"),
        (REPO_ROOT / "dbt" / "models" / "marts" / "spz_overview.yml", "Gold"),
    ):
        if not path.exists():
            continue
        try:
            doc = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except yaml.YAMLError:
            continue
        for model in doc.get("models", []):
            for c in model.get("columns", []):
                rows.append({
                    "Vrstva": layer,
                    "dbt model": model.get("name", ""),
                    "Sloupec": c.get("name", ""),
                    "Popis": " ".join(str(c.get("description", "")).split()),
                })
    return pd.DataFrame(rows)


docs = load_dbt_docs()
if len(docs):
    st.dataframe(docs, width="stretch", hide_index=True, height=430,
                 column_config={"Popis": st.column_config.TextColumn(width="large")})
    st.caption(
        f"Načteno z `dbt/models/**/*.yml`. Projekt `{BQ_PROJECT or 'GCP'}` má zapnuté "
        "`persist_docs`, takže stejné popisy ukazuje i BigQuery."
    )
else:
    st.info("dbt YAML soubory se nepodařilo najít, dashboard běží mimo repozitář.")

with st.expander("Odvozené sloupce sémantické vrstvy dashboardu"):
    derived = pd.DataFrame([
        ("oblast", "Historický kraj odvozený z prefixu kódu registračního místa (31-39, 90)."),
        ("vehicle_type", "Osobní / motocykl / nákladní / obytný podle výrobce a modelu."),
        ("is_premium", "Prémiová značka vozu podle kurátorovaného seznamu výrobců."),
        ("decoded_strict", "Značka s nahrazením 0→O a 6→G (zastoupení zakázaných písmen)."),
        ("decoded_loose", "Značka s nahrazením všech vizuálně podobných číslic."),
        ("words / themes", "Slova nalezená tématickým slovníkem a jejich kategorie (multi-label)."),
        ("primary_theme", "Hlavní téma značky; strukturální vzory spadají pod „Vzory a čísla“."),
        ("digit_share, n_unique_chars, max_run", "Morfologie textu značky."),
        ("is_palindrome, is_sequential, is_date_like, contains_year", "Strukturální příznaky."),
        ("wait_days_clean", "Doba do vydání očištěná o hodnoty mimo interval 0-730 dní."),
        ("episode_no, episodes_total, holding_days", "Atributy epizody ve Staging vrstvě."),
    ], columns=["Sloupec", "Popis"])
    st.dataframe(derived, width="stretch", hide_index=True,
                 column_config={"Popis": st.column_config.TextColumn(width="large")})

# =============================================================================
# 05 Aktuálnost
# =============================================================================
section("Aktuálnost a zdroj", "kdy naposledy pipeline běžela")

c1, c2 = st.columns([1, 1.4], gap="medium")
with c1:
    meta = ds.meta or {}
    # Vnořený kontejner drží bublinu v přirozené výšce, ať se neroztáhne podle grafu vedle.
    with st.container():
        kpi(label="Poslední záznam v datech", value=fmt_date(as_of),
            note_text=f"před {fmt_int(freshness)} {plural(freshness, 'dnem', 'dny', 'dny')}")
    st.markdown(
        f"<div style='font-size:0.8rem;color:var(--ink-2);line-height:1.6;"
        f"margin-top:0.75rem'>"
        f"<b style='color:var(--ink)'>Projekt:</b> "
        f"{html.escape(BQ_PROJECT or 'neuveden (běží z lokální cache)')}<br>"
        f"<b style='color:var(--ink)'>"
        f"{'Načteno z BigQuery' if meta.get('source') == 'bigquery' else 'Snímek dat'}:</b> "
        f"{html.escape(str(meta.get('fetched_at', 'nepořízen')).replace('T', ' '))}<br>"
        f"<b style='color:var(--ink)'>Zdroj:</b> download.dataovozidlech.cz/seznamrzp"
        f"</div>",
        unsafe_allow_html=True,
    )
with c2:
    monthly = (ds.gold.dropna(subset=["res_ym"]).groupby("res_ym").size()
                 .reset_index(name="n").tail(24))
    show(ch.bar_v(monthly.assign(m=monthly["res_ym"].dt.strftime("%m/%y")), "m", "n",
                  title="Přírůstek záznamů za 24 měsíců",
                  y_title="nových rezervací", height=280, color=SERIES[0]))
    st.caption(
        "Nižší poslední sloupec je běžný, měsíc ještě neskončil. "
        "Propad dva měsíce po sobě by značil problém pipeline, ne poptávky."
    )

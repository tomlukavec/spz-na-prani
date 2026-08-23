"""List 8 — Průzkumník: filtrovatelný pohled na jednotlivé značky."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
import streamlit as st

from core import charts as ch
from core import semantics as sem
from core.context import ctx, page_header
from core.render import show
from core.theme import SERIES
from core.ui import fmt_int, fmt_num, fmt_pct, plate_gallery, section

ds, scope = ctx()
g = scope.gold

page_header(
    "Data · Řádková data",
    "Průzkumník",
    "Řádková data za všemi grafy. Filtry z postranního panelu už jsou aplikované; "
    "tady je můžete zpřesnit textovým hledáním, obdobím a vlastnostmi textu značky "
    "a výsledek stáhnout jako CSV.",
    scope,
)

# =============================================================================
# Filtry listu
# =============================================================================
section("Zpřesnění výběru", "filtry platí navíc k postrannímu panelu")

r1 = st.columns([1.4, 1, 1, 1], gap="medium")
with r1[0]:
    query = st.text_input("Hledat v textu značky", value="", key="ex_q",
                          placeholder="např. BOSS, 7777, PIVO — hledá i v dekódované podobě")
with r1[1]:
    length = st.multiselect("Délka značky",
                            sorted(g["plate_len"].unique().tolist()),
                            default=[], key="ex_len", placeholder="vše")
with r1[2]:
    words_only = st.selectbox("Slovníková shoda",
                              ["vše", "jen se slovem", "jen bez slova"], key="ex_words")
with r1[3]:
    sort_by = st.selectbox("Řadit podle",
                           ["Nejnovější rezervace", "Nejstarší rezervace",
                            "Nejdelší čekání", "Nejkratší čekání",
                            "Nejvíc rozpoznaných slov", "Abecedně"],
                           key="ex_sort")

r2 = st.columns([1, 1, 1, 1], gap="medium")
with r2[0]:
    pat = st.multiselect(
        "Strukturální vzor",
        ["Palindrom", "4+ stejných znaků", "Číselná řada", "Vypadá jako datum",
         "Obsahuje letopočet", "Jen číslice", "Používá 0 nebo 6 za písmeno"],
        default=[], key="ex_pat", placeholder="vše",
    )
with r2[1]:
    digits = st.slider("Počet číslic", 0, 8, (0, 8), key="ex_digits")
with r2[2]:
    years = sorted(int(y) for y in g["res_year"].dropna().unique())
    yr = st.select_slider("Rok rezervace", options=years,
                          value=(years[0], years[-1]), key="ex_year") if len(years) > 1 \
        else (years[0], years[0])
with r2[3]:
    limit = st.select_slider("Maximum řádků v tabulce",
                             options=[100, 500, 1000, 5000, 20000], value=1000, key="ex_limit")

# --- aplikace ---
d = g.copy()
if query:
    q = re.sub(r"[^A-Z0-9]", "", query.upper())
    if q:
        d = d[d["plate_id"].str.contains(q, na=False)
              | d["decoded_strict"].str.contains(q, na=False)
              | d["decoded_loose"].str.contains(q, na=False)]
if length:
    d = d[d["plate_len"].isin(length)]
if words_only == "jen se slovem":
    d = d[d["has_theme"]]
elif words_only == "jen bez slova":
    d = d[~d["has_theme"]]

PAT_MAP = {
    "Palindrom": "is_palindrome",
    "4+ stejných znaků": "has_quad",
    "Číselná řada": "is_sequential",
    "Vypadá jako datum": "is_date_like",
    "Obsahuje letopočet": "contains_year",
    "Jen číslice": "is_all_digits",
    "Používá 0 nebo 6 za písmeno": "uses_banned_subst",
}
for p in pat:
    d = d[d[PAT_MAP[p]]]

d = d[d["n_digits"].between(digits[0], digits[1])]
d = d[d["res_year"].between(yr[0], yr[1])]

SORTS = {
    "Nejnovější rezervace": ("reserved_at", False),
    "Nejstarší rezervace": ("reserved_at", True),
    "Nejdelší čekání": ("wait_days_clean", False),
    "Nejkratší čekání": ("wait_days_clean", True),
    "Nejvíc rozpoznaných slov": ("n_words", False),
    "Abecedně": ("plate_id", True),
}
col, asc = SORTS[sort_by]
d = d.sort_values(col, ascending=asc, na_position="last")

# =============================================================================
# Souhrn výběru
# =============================================================================
c = st.columns(6, gap="small")
summary = [
    ("Značek ve výběru", fmt_int(len(d)), f"{fmt_pct(len(d) / max(len(g), 1))} filtru z panelu"),
    ("Aktivních", fmt_int(int(d["is_currently_active"].sum())),
     fmt_pct(d["is_currently_active"].mean()) if len(d) else "–"),
    ("Medián čekání", f"{fmt_num(d['wait_days_clean'].median(), 0)} dní", ""),
    ("Různých úřadů", fmt_int(d["registry_name"].nunique()), ""),
    ("Různých vozidel", fmt_int(d.loc[d['brand_clean'] != 'Neuvedeno', 'brand_clean'].nunique()),
     "značek výrobců"),
    ("Se slovníkovou shodou", fmt_pct(d["has_theme"].mean()) if len(d) else "–", ""),
]
for cc, (label, value, sub) in zip(c, summary):
    with cc:
        st.markdown(
            f"<div class='card'><div style='font-size:0.68rem;text-transform:uppercase;"
            f"letter-spacing:0.09em;color:#8b8a84;font-weight:600'>{label}</div>"
            f"<div style='font-size:1.25rem;font-weight:650;color:#fff;margin-top:0.2rem'>"
            f"{value}</div>"
            f"<div style='font-size:0.72rem;color:#8b8a84'>{sub}</div></div>",
            unsafe_allow_html=True)

if d.empty:
    st.warning("Zvolené kombinaci filtrů neodpovídá žádná značka. Zkuste některý filtr uvolnit.")
    st.stop()

# =============================================================================
# Náhled
# =============================================================================
section("Náhled", "prvních devět značek podle zvoleného řazení")

head = d.head(9)
plate_gallery(
    head["plate_id"].tolist(),
    [f"{r.registry_name.title()} · {pd.Timestamp(r.reserved_at):%Y} · "
     f"{r.brand_clean.title() if r.brand_clean != 'Neuvedeno' else '—'}"
     for r in head.itertuples()],
    width=178,
)

# =============================================================================
# Tabulka
# =============================================================================
section("Tabulka", f"zobrazeno {fmt_int(min(len(d), limit))} z {fmt_int(len(d))} řádků")

view = d.head(limit).copy()
view["Rezervováno"] = pd.to_datetime(view["reserved_at"]).dt.tz_localize(None).dt.date
view["Vydáno"] = pd.to_datetime(view["issued_at"]).dt.tz_localize(None).dt.date
view["Ukončeno"] = pd.to_datetime(view["terminated_at"]).dt.tz_localize(None).dt.date
view["Slova"] = view["words"].map(lambda v: ", ".join(sem.split_words(v)))
view["Vozidlo"] = np.where(view["brand_clean"] == "Neuvedeno", "",
                           view["brand_clean"].str.title())

table = view[[
    "plate_id", "decoded_loose", "Vozidlo", "vehicle_model", "vehicle_type",
    "registry_name", "oblast", "status", "Rezervováno", "Vydáno", "Ukončeno",
    "wait_days", "primary_theme", "Slova", "n_digits", "plate_len",
]].rename(columns={
    "plate_id": "Značka", "decoded_loose": "Dekódováno", "vehicle_model": "Model",
    "vehicle_type": "Typ vozidla", "registry_name": "Registrační místo",
    "oblast": "Oblast", "status": "Stav", "wait_days": "Čekání (dní)",
    "primary_theme": "Téma", "n_digits": "Číslic", "plate_len": "Znaků",
})
table["Registrační místo"] = table["Registrační místo"].str.title()

st.dataframe(
    table, width="stretch", hide_index=True, height=560,
    column_config={
        "Značka": st.column_config.TextColumn(width="small", pinned=True),
        "Dekódováno": st.column_config.TextColumn(width="small"),
        "Čekání (dní)": st.column_config.NumberColumn(format="%d"),
        "Slova": st.column_config.TextColumn(width="medium"),
    },
)

c1, c2 = st.columns([1, 3])
with c1:
    st.download_button(
        "Stáhnout výběr jako CSV",
        table.to_csv(index=False).encode("utf-8-sig"),
        file_name="spz_vyber.csv", mime="text/csv", width="stretch",
    )
with c2:
    st.caption(
        "CSV je v kódování UTF-8 s BOM, takže se korektně otevře i v českém Excelu. "
        "Stahuje se právě zobrazený výřez včetně limitu řádků."
    )

# =============================================================================
# Profil výběru
# =============================================================================
section("Profil výběru", "jak se filtrovaná množina liší od celého registru")

if len(d) == len(g):
    st.info(
        "Zatím nejsou aplikované žádné filtry tohoto listu, takže se výběr rovná celému "
        "výřezu z postranního panelu a odchylky jsou nulové. Zkuste zadat text značky, "
        "vzor nebo zúžit období — porovnání se dopočítá."
    )
    st.stop()

c1, c2, c3 = st.columns(3, gap="medium")
DIMS = [
    ("oblast", "Oblast", SERIES[0]),
    ("vehicle_type", "Typ vozidla", SERIES[1]),
    ("primary_theme", "Hlavní téma", SERIES[6]),
]
for col, (dim, label, color) in zip((c1, c2, c3), DIMS):
    with col:
        sel = d[dim].value_counts(normalize=True)
        base = g[dim].value_counts(normalize=True)
        cmp = pd.DataFrame({"výběr": sel, "registr": base}).fillna(0)
        cmp["rozdíl"] = cmp["výběr"] - cmp["registr"]
        cmp = cmp.reindex(cmp["rozdíl"].abs().sort_values(ascending=False).index).head(8)
        cmp = cmp.sort_values("rozdíl")
        fig = ch.bar_h(cmp.reset_index().rename(columns={"index": dim}),
                       dim, "rozdíl", title=f"{label} — odchylka od registru",
                       color=color, height=290, show_values=False)
        fig.update_xaxes(tickformat="+.0%", title="rozdíl v podílu")
        fig.update_traces(marker_color=[SERIES[2] if v >= 0 else SERIES[7]
                                        for v in cmp["rozdíl"]],
                          hovertemplate="<b>%{y}</b><br>%{x:+.1%} oproti registru<extra></extra>")
        show(fig)

st.caption(
    "Kladná hodnota znamená, že je daná kategorie ve výběru zastoupena silněji než "
    "v celém registru. Porovnává se vždy proti množině po filtrech z postranního panelu."
)

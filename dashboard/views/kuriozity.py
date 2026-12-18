"""List — Síň slávy: co je v registru k vidění, k zasmání a k zamyšlení."""
from __future__ import annotations

from collections import Counter

import numpy as np
import pandas as pd
import streamlit as st

from core import charts as ch
from core import semantics as sem
from core.context import ctx, page_header
from core.render import show
from core.theme import C, SERIES
from core.ui import (NBSP, fmt_int, fmt_pct, kpi, lede, note, panel, plate_gallery,
                     plate_svg, rank_table, section, spacer)

ds, scope = ctx()
g = scope.gold

page_header(
    "Příběh 04 · Kuriozity",
    "Síň slávy",
    "Osm znaků, zákaz písmen G, O, Q a W a zákaz hanlivého významu. V takhle úzkém "
    "prostoru se za deset let objevilo přes padesát tisíc nápadů — od vyznání lásky "
    "přes reklamu na vlastní firmu až po vzkazy ostatním řidičům. "
    "Tahle stránka je výběr toho nejlepšího, co registr nabízí.",
    scope,
)


def gallery_for(mask: pd.Series, n: int = 8, width: int = 178,
                caption: str = "brand_year") -> None:
    """Vykreslí galerii značek podle masky, seřazenou od nejvýřečnějších."""
    sub = g[mask]
    if sub.empty:
        st.caption("Ve zvoleném výběru nic takového není.")
        return
    pick = sub.sort_values(["n_words", "reserved_at"], ascending=[False, False]).head(n)
    if caption == "brand_year":
        caps = [
            (f"{r.brand_clean.title()} · {pd.Timestamp(r.reserved_at):%Y}"
             if r.brand_clean != "Neuvedeno" else f"nepřiděleno · {pd.Timestamp(r.reserved_at):%Y}")
            for r in pick.itertuples()
        ]
    else:
        caps = [f"{r.registry_name.title()}" for r in pick.itertuples()]
    plate_gallery(pick["plate_id"].tolist(), caps, width=width)
    st.caption(f"Celkem {fmt_int(len(sub))} značek v této kategorii.")


# =============================================================================
# KPI
# =============================================================================
words = sem.word_frequency(g)
top_word = words.iloc[0] if len(words) else None
all_words = [w for v in g["words"] for w in sem.split_words(v)]
longest_word = max(all_words, key=len) if all_words else None
longest_plate = None
if longest_word is not None:
    hit = g[g["words"].map(lambda v: longest_word in sem.split_words(v))]
    longest_plate = hit.iloc[0]["plate_id"] if len(hit) else None

cols = st.columns(6, gap="small")
for col, k in zip(cols, [
    dict(label="Značek se čitelným vzkazem", value=fmt_int(int(g["has_theme"].sum())),
         note_text=f"{fmt_pct(g['has_theme'].mean())} registru obsahuje slovo ze slovníku"),
    dict(label="Nejčastější slovo",
         value=top_word["word"].title() if top_word is not None else "–",
         note_text=(f"{fmt_int(top_word['n'])}× · {top_word['theme'].lower()}"
                    if top_word is not None else ""), accent=SERIES[1]),
    dict(label="Nejdelší slovo na značce",
         value=longest_word.title() if longest_word else "–",
         note_text=(f"{len(longest_word)} znaků · např. {longest_plate}"
                    if longest_word and longest_plate else
                    "rozpoznané slovníkem v dekódované podobě"), accent=SERIES[1]),
    dict(label="Palindromů", value=fmt_int(int(g["is_palindrome"].sum())),
         note_text="čtou se stejně zepředu i zezadu", accent=SERIES[4]),
    dict(label="Značek na supersportech",
         value=fmt_int(int(g["brand_clean"].str.upper().isin(
             {"FERRARI", "LAMBORGHINI", "MCLAREN", "BUGATTI", "ASTON MARTIN",
              "MASERATI", "BENTLEY", "ROLLS-ROYCE", "PORSCHE"}).sum())),
         note_text="Ferrari, Lamborghini, Porsche a spol.", accent=SERIES[4]),
    dict(label="Různých rozpoznaných slov", value=fmt_int(len(words)),
         note_text=f"ze slovníku o {fmt_int(len(sem.ALL_WORDS))} heslech", accent=SERIES[6]),
]):
    with col:
        kpi(**k)

# =============================================================================
# 01 Síň slávy
# =============================================================================
section("Síň slávy", "výběr napříč registrem")

HALL = [
    ("Ego a status", "Kdo si věří"),
    ("Rychlost a tuning", "Jde jim o rychlost"),
    ("Humor a provokace", "Vzkaz ostatním"),
    ("Temná strana", "Temnější poloha"),
    ("Jídlo a pití", "Česká klasika"),
    ("Hudba, film a pop", "Fanoušci"),
]
rows = [HALL[:3], HALL[3:]]
for row in rows:
    cs = st.columns(3, gap="medium")
    for col, (tema, nadpis) in zip(cs, row):
        with col:
            st.markdown(f"**{nadpis}** · {tema.lower()}")
            gallery_for(g["primary_theme"] == tema, n=4, width=168)

# =============================================================================
# 02 Podle témat
# =============================================================================
section("Prohlídka podle témat",
        f"slovník rozpozná {len(sem.ALL_THEMES)} kategorií")

theme_counts = g.loc[g["has_theme"], "primary_theme"].value_counts()
tabs = st.tabs([f"{t} ({fmt_int(n)})" for t, n in theme_counts.items()])
for tab, tema in zip(tabs, theme_counts.index):
    with tab:
        sub = g[g["primary_theme"] == tema]
        c1, c2 = st.columns([1.6, 1], gap="medium")
        with c1:
            gallery_for(g["primary_theme"] == tema, n=9, width=172)
        with c2:
            cnt = Counter(w for v in sub["words"] for w in sem.split_words(v))
            wdf = pd.DataFrame({"slovo": list(cnt), "n": list(cnt.values())})
            wdf = wdf.sort_values("n", ascending=False).head(12)
            wdf["slovo"] = wdf["slovo"].str.title()
            rank_table(wdf, "slovo", "n", ("Slovo", "Značek"), limit=12, color=SERIES[1])

# =============================================================================
# 03 Souboje
# =============================================================================
section("Souboje", "co si Češi na značku dávají raději")

DUELS = [
    ("Sparta", "SPARTA", "Slavia", "SLAVIA"),
    ("Pivo", "PIVO", "Víno", "VINO"),
    ("Pes", "DOG", "Kočka", "KOCKA"),
    ("Láska", "LOVE", "Peklo", "HELL"),
    ("Praha", "PRAHA", "Brno", "BRNO"),
    ("Boss", "BOSS", "King", "KING"),
    ("Speed", "SPEED", "Turbo", "TURBO"),
    ("Anděl", "ANGEL", "Ďábel", "DEVIL"),
]


def word_hits(word: str) -> int:
    """Kolik značek slovo obsahuje — v původním i dekódovaném zápisu."""
    return int((g["decoded_strict"].str.contains(word, na=False)
                | g["decoded_loose"].str.contains(word, na=False)).sum())


duel = pd.DataFrame([
    {"souboj": f"{a} vs. {b}", "a_label": a, "b_label": b,
     "a": word_hits(aw), "b": word_hits(bw)}
    for a, aw, b, bw in DUELS
])
duel["celkem"] = duel["a"] + duel["b"]
duel = duel[duel["celkem"] > 0].sort_values("celkem", ascending=False)

# Jedna vizualizace: tabulka s poměrovým pruhem nese obě čísla i vítěze,
# sloupcový graf by ukazoval stejná data podruhé.
c1, c2 = st.columns([1.5, 1], gap="large")
with c1:
    st.caption("Kolik značek obsahuje které slovo. Hledá se v původním i dekódovaném "
               "zápisu, takže projde i „PIV0“.")
    rows_html = []
    for _, r in duel.iterrows():
        tot = max(r["celkem"], 1)
        pa = 100 * r["a"] / tot
        winner = r["a_label"] if r["a"] >= r["b"] else r["b_label"]
        rows_html.append(
            f"<tr><td class='name' style='width:9rem'>{r['a_label']} vs. {r['b_label']}"
            f"<div style='font-weight:500;color:{C['ink_muted']};font-size:0.72rem'>"
            f"vede {winner}</div></td>"
            f"<td class='num' style='width:3.4rem'>{fmt_int(r['a'])}</td>"
            f"<td style='width:45%'><span class='bar-track' style='display:flex'>"
            f"<span style='width:{pa:.1f}%;height:6px;border-radius:3px 0 0 3px;"
            f"background:{SERIES[0]}'></span>"
            f"<span style='flex:1;height:6px;border-radius:0 3px 3px 0;"
            f"background:{SERIES[1]}'></span></span></td>"
            f"<td class='num' style='width:3.4rem'>{fmt_int(r['b'])}</td></tr>"
        )
    st.markdown(
        "<table class='rank'><thead><tr><th>Souboj</th>"
        "<th style='text-align:right'>Vlevo</th><th></th>"
        "<th style='text-align:right'>Vpravo</th></tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody></table>",
        unsafe_allow_html=True,
    )
with c2:
    if len(duel):
        d2 = duel.assign(ratio=duel[["a", "b"]].max(axis=1) / duel[["a", "b"]].min(axis=1).clip(lower=1))
        lop, tight = d2.loc[d2["ratio"].idxmax()], d2.loc[d2["ratio"].idxmin()]

        def _score(r) -> str:
            win, lose = (r["a_label"], r["b_label"]) if r["a"] >= r["b"] else (r["b_label"], r["a_label"])
            hi, lo = max(r["a"], r["b"]), min(r["a"], r["b"])
            return f"<b>{win}</b> nad {lose} {fmt_int(hi)}{NBSP}:{NBSP}{fmt_int(lo)}"

        lede(f"Nejjednoznačněji to dopadlo u souboje {_score(lop)}. "
             f"Nejtěsnější je {_score(tight)}.")



# =============================================================================
# 04 Sbírky a série
# =============================================================================
section("Sbírky", "značky, které někdo objednal v sérii")


@st.cache_data(show_spinner=False)
def find_series(plates: tuple[str, ...], regs: tuple[str, ...]) -> pd.DataFrame:
    """Najde skupiny značek lišící se jedinou číslicí na téže pozici."""
    buckets: dict[tuple[int, str], list[str]] = {}
    for p, r in zip(plates, regs):
        for i, chx in enumerate(p):
            if chx.isdigit():
                key = (i, p[:i] + "#" + p[i + 1:] + "|" + r)
                buckets.setdefault(key, []).append(p)
    rows = []
    seen: set[frozenset] = set()
    for (_, key), members in buckets.items():
        if len(members) < 3:
            continue
        fs = frozenset(members)
        if fs in seen:
            continue
        seen.add(fs)
        pattern, reg = key.split("|")
        rows.append({"vzor": pattern, "úřad": reg, "kusů": len(members),
                     "značky": sorted(members)})
    return pd.DataFrame(rows).sort_values("kusů", ascending=False) if rows else pd.DataFrame()


ser = find_series(tuple(g["plate_id"]), tuple(g["registry_name"]))
if len(ser):
    c1, c2 = st.columns([1, 1.5], gap="medium")
    with c1:
        top_ser = ser.head(14).copy()
        top_ser["popis"] = top_ser["vzor"] + "  ·  " + top_ser["úřad"].str.title()
        rank_table(top_ser, "popis", "kusů", ("Vzor a úřad", "Kusů"),
                   limit=14, color=SERIES[6])
        st.caption(
            f"Nalezeno {fmt_int(len(ser))} sérií — skupin značek, které se u téhož "
            "úřadu liší jedinou číslicí na stejné pozici. Typicky jde o firemní "
            "flotily nebo o sourozenecké sady."
        )
    with c2:
        pick = st.selectbox(
            "Prohlédnout sérii",
            ser.head(30).apply(lambda r: f"{r['vzor']} · {r['úřad'].title()} "
                                         f"({r['kusů']} ks)", axis=1).tolist(),
            key="ku_series",
        )
        idx = ser.head(30).apply(
            lambda r: f"{r['vzor']} · {r['úřad'].title()} ({r['kusů']} ks)", axis=1
        ).tolist().index(pick)
        members = ser.iloc[idx]["značky"][:10]
        info = g[g["plate_id"].isin(members)].set_index("plate_id")
        caps = [
            (info.loc[p, "brand_clean"].title()
             if p in info.index and info.loc[p, "brand_clean"] != "Neuvedeno" else "—")
            for p in members
        ]
        plate_gallery(list(members), caps, width=172)
else:
    st.info("Ve zvoleném výběru nejsou žádné série.")

# =============================================================================
# 05 Rekordy
# =============================================================================
section("Rekordy registru", "krajní hodnoty napříč daty")

ep = ds.episodes[ds.episodes["plate_id"].isin(set(g["plate_id"]))]
per_plate = ep.groupby("plate_id").agg(epizod=("plate_id", "size"))
records: list[tuple[str, str, str, str]] = []

if len(per_plate):
    r = per_plate["epizod"].idxmax()
    records.append(("Nejvíc vystřídaných vozidel", r,
                    f"{int(per_plate['epizod'].max())} epizod",
                    "značka putovala z auta na auto"))

oldest = g.dropna(subset=["issued_at"]).nsmallest(1, "issued_at")
if len(oldest):
    o = oldest.iloc[0]
    records.append(("Nejstarší stále aktivní" if o["is_currently_active"]
                    else "Nejstarší vydaná", o["plate_id"],
                    f"{pd.Timestamp(o['issued_at']):%-d. %-m. %Y}",
                    f"{o['brand_clean'].title()}"))

slowest = g.dropna(subset=["wait_days"]).nlargest(1, "wait_days")
if len(slowest):
    s0 = slowest.iloc[0]
    records.append(("Nejdelší cesta k vozidlu", s0["plate_id"],
                    f"{fmt_int(s0['wait_days'])} dní",
                    f"rezervace {pd.Timestamp(s0['reserved_at']):%Y}, "
                    f"vydání {pd.Timestamp(s0['issued_at']):%Y}"))

wordy = g.nlargest(1, "n_words")
if len(wordy) and int(wordy.iloc[0]["n_words"]) > 0:
    w0 = wordy.iloc[0]
    records.append(("Nejvíc slov v osmi znacích", w0["plate_id"],
                    ", ".join(sem.split_words(w0["words"])), w0["primary_theme"]))

rep = g.nlargest(1, "max_run")
if len(rep):
    r0 = rep.iloc[0]
    records.append(("Nejdelší řada stejných znaků", r0["plate_id"],
                    f"{int(r0['max_run'])}× stejný znak",
                    r0["registry_name"].title()))

fewest = g[g["n_unique_chars"] > 0].nsmallest(1, "n_unique_chars")
if len(fewest):
    f0 = fewest.iloc[0]
    records.append(("Nejmenší abeceda", f0["plate_id"],
                    f"jen {int(f0['n_unique_chars'])} různé znaky",
                    f0["registry_name"].title()))

cols = st.columns(3, gap="medium")
for i, (title, plate, value, sub) in enumerate(records):
    with cols[i % 3]:
        st.markdown(
            f"<div class='plate-card'><div class='plate-title'>{title}</div>"
            f"{plate_svg(plate, width=210)}"
            f"<div style='margin-top:0.45rem;font-size:0.82rem;color:{C['ink']};"
            f"font-weight:600'>{value}</div>"
            f"<div style='font-size:0.74rem;color:{C['ink_muted']}'>{sub}</div></div>",
            unsafe_allow_html=True,
        )
        spacer(10)

# =============================================================================
# 06 Exotika
# =============================================================================
section("Na čem to jezdí", "značky na vozech, které v Česku nepotkáte každý den")

EXOTIC = {"FERRARI", "LAMBORGHINI", "MCLAREN", "BUGATTI", "ASTON MARTIN", "MASERATI",
          "BENTLEY", "ROLLS-ROYCE", "LOTUS", "MORGAN", "KOENIGSEGG", "PAGANI"}
ex = g[g["brand_clean"].str.upper().isin(EXOTIC)]
c1, c2 = st.columns([1, 1.5], gap="medium")
with c1:
    if len(ex):
        cnt = ex["brand_clean"].value_counts().reset_index()
        cnt.columns = ["znacka", "n"]
        cnt["znacka"] = cnt["znacka"].str.title()
        with panel("Exotické značky v registru", "kusů s vlastní tabulkou"):
            show(ch.bar_h(cnt, "znacka", "n", color=SERIES[7], height=310))
    else:
        st.info("Ve výběru nejsou žádné exotické vozy.")
with c2:
    if len(ex):
        st.markdown("**Co si na ně majitelé pořídili**")
        pick = ex.sort_values(["n_words", "reserved_at"], ascending=[False, False]).head(8)
        plate_gallery(
            pick["plate_id"].tolist(),
            [f"{r.brand_clean.title()} {str(r.vehicle_model or '')[:16]}"
             for r in pick.itertuples()],
            width=176,
        )

themed_share_ex = ex["has_theme"].mean() if len(ex) else np.nan
note(
    f"Na exotických vozech nese čitelný vzkaz <b>{fmt_pct(themed_share_ex)}</b> značek, "
    f"zatímco v celém registru je to {fmt_pct(g['has_theme'].mean())}. "
    "Kdo si pořídí Ferrari, chce to zpravidla dát vědět i tabulkou."
    if pd.notna(themed_share_ex) else
    "Pro zvolený výběr nejsou k dispozici žádné exotické vozy."
)

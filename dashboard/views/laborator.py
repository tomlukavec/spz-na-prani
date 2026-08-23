"""List 5 — Laboratoř značek: textová analytika sedmi a osmi znaků."""
from __future__ import annotations

import re
from collections import Counter

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import charts as ch
from core import semantics as sem
from core.context import ctx, page_header
from core.render import show, table_view
from core.theme import C, SERIES, STATUS
from core.ui import (fmt_int, fmt_pct, kpi, note, plate_gallery, plate_svg,
                     section, spacer)

ds, scope = ctx()
g = scope.gold

page_header(
    "Detailní analýza · Textová analytika",
    "Laboratoř značek",
    "Osm znaků, žádné G, O, Q ani W a zákaz hanlivého významu — v těchto mantinelech "
    "vzniklo přes 54 tisíc nápadů. Tahle stránka rozebírá samotný text značky: "
    "z čeho se skládá, jak se obchází chybějící písmena a co se lidé snaží sdělit.",
    scope,
)

plates = g["plate_id"].astype(str)
p8 = plates[plates.str.len() == 8]

# =============================================================================
# KPI
# =============================================================================
cols = st.columns(6, gap="small")
for col, k in zip(cols, [
    dict(label="Analyzovaných značek", value=fmt_int(len(g)),
         note_text=f"z toho {fmt_int(len(p8))} v osmiznakovém formátu"),
    dict(label="Průměrný podíl číslic", value=fmt_pct(g["digit_share"].mean()),
         note_text="zbytek tvoří písmena", accent=SERIES[0]),
    dict(label="Používá 0 nebo 6 za písmeno", value=fmt_pct(g["uses_banned_subst"].mean()),
         note_text="náhrada za zakázaná O a G", accent=SERIES[1]),
    dict(label="Značek se slovem ve slovníku", value=fmt_pct(g["has_theme"].mean()),
         note_text=f"{fmt_int(len(sem.ALL_WORDS))} klíčových slov v "
                   f"{len(sem.ALL_THEMES)} tématech",
         accent=SERIES[1]),
    dict(label="Palindromů", value=fmt_int(g["is_palindrome"].sum()),
         note_text="čte se stejně zepředu i zezadu", accent=SERIES[4]),
    dict(label="Se čtyřnásobným opakováním", value=fmt_int(g["has_quad"].sum()),
         note_text="např. 7777, 00000", accent=SERIES[4]),
]):
    with col:
        kpi(**k)

# =============================================================================
# 01 Zakázaná písmena
# =============================================================================
section("Čtyři písmena, která na značce nesmí být",
        "G · O · Q · W — a jak si s tím řidiči poradili")

freq = Counter("".join(plates))
alphabet = list("0123456789") + list("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
fdf = pd.DataFrame({"znak": alphabet, "n": [freq.get(c, 0) for c in alphabet]})
fdf["typ"] = np.where(fdf["znak"].isin(sem.BANNED_LETTERS), "zakázané", "povolené")

c1, c2 = st.columns([1.6, 1], gap="medium")
with c1:
    fig = go.Figure(go.Bar(
        x=fdf["znak"], y=fdf["n"],
        marker=dict(color=np.where(fdf["typ"] == "zakázané", STATUS["critical"], SERIES[0]),
                    cornerradius=3),
        hovertemplate="<b>%{x}</b><br>%{y:,.0f} výskytů<extra></extra>",
    ))
    for ltr in sem.BANNED_LETTERS:
        fig.add_annotation(x=ltr, y=0, text="✕", showarrow=False, yshift=14,
                           font=dict(color=STATUS["critical"], size=13, family="system-ui"))
    fig.add_annotation(
        x="Q", y=max(fdf["n"]) * 0.86, text="✕ zakázaná písmena G · O · Q · W",
        showarrow=False, xanchor="center",
        font=dict(color=STATUS["critical"], size=12),
    )
    fig.update_layout(title="Četnost znaků v celém registru", height=360,
                      bargap=0.25, yaxis=dict(title="výskytů"),
                      xaxis=dict(type="category"))
    show(fig)
with c2:
    subst = pd.DataFrame({
        "náhrada": ["0 → O", "6 → G", "1 → I", "5 → S", "3 → E",
                    "4 → A", "8 → B", "7 → T", "2 → Z", "9 → P"],
        "n": [freq.get(d, 0) for d in "0615348729"],
    })
    subst["důvod"] = ["zakázané písmeno", "zakázané písmeno"] + ["vizuální podoba"] * 8
    show(ch.bar_h(subst, "náhrada", "n", title="Číslice v roli písmene",
                  color=SERIES[1], height=360))

zero = freq.get("0", 0)
most_letter = max((c for c in alphabet if c.isalpha()), key=lambda c: freq.get(c, 0))
note(
    f"Nula je s <b>{fmt_int(zero)}</b> výskyty nejčastějším znakem celého registru — "
    f"častějším než kterékoli písmeno (nejsilnější je <b>{most_letter}</b> s "
    f"{fmt_int(freq.get(most_letter, 0))}). Není to náhoda: písmeno O je na značce "
    "zakázané, takže kdo chce napsat SLONI, MOTOR nebo BOSS, musí sáhnout po nule. "
    "Stejnou roli hraje šestka místo G. Důvod zákazu je praktický: G, O a Q se "
    "na tabulce snadno pletou s nulou i mezi sebou, W se v českém pravopisu "
    "prakticky nevyskytuje."
)

# =============================================================================
# 02 Poziční mapa
# =============================================================================
section("Kde na značce který znak stojí",
        "podíl znaku v rámci dané pozice · jen osmiznakový formát")

if len(p8) > 100:
    mat = sem.char_position_matrix(p8, 8)
    norm = (mat / mat.sum(axis=0)).T * 100          # pozice v řádcích, znaky ve sloupcích
    show(ch.heatmap(norm, title="Poziční rozložení znaků (% v rámci pozice)",
                    height=340, hover_label="podíl v pozici (%)",
                    colorbar_title="% pozice"))
    first = mat.iloc[:, 0].idxmax()
    last = mat.iloc[:, 7].idxmax()
    st.caption(
        f"Nejčastější znak na první pozici je **{first}**, na poslední **{last}**. "
        "Rozdíly mezi pozicemi vypovídají o tom, jak lidé značku skládají — "
        "číslice se hromadí na krajích jako výplň, písmena drží střed slova."
    )
else:
    st.info("Pro zvolený výběr není dost osmiznakových značek.")

# =============================================================================
# 03 Skladba
# =============================================================================
section("Kolik číslic a kolik písmen", "morfologie textu značky")

c1, c2, c3 = st.columns(3, gap="medium")
with c1:
    dd = p8.str.count(r"\d").value_counts().sort_index().reset_index()
    dd.columns = ["cislic", "n"]
    dd["cislic"] = dd["cislic"].astype(str)
    show(ch.bar_v(dd, "cislic", "n", title="Počet číslic v osmiznakové značce",
                  y_title="značek", height=300, color=SERIES[0], show_values=False))
with c2:
    uu = g["n_unique_chars"].value_counts().sort_index().reset_index()
    uu.columns = ["unikatnich", "n"]
    uu["unikatnich"] = uu["unikatnich"].astype(str)
    show(ch.bar_v(uu, "unikatnich", "n", title="Počet různých znaků",
                  y_title="značek", height=300, color=SERIES[0]))
with c3:
    rr = g["max_run"].clip(upper=8).value_counts().sort_index().reset_index()
    rr.columns = ["run", "n"]
    rr["run"] = rr["run"].astype(str)
    show(ch.bar_v(rr, "run", "n", title="Nejdelší souvislé opakování znaku",
                  y_title="značek", height=300, color=SERIES[0]))

only_digits = int(g["is_all_digits"].sum())
only_letters = int((g["n_digits"] == 0).sum())
st.caption(
    f"Čistě číselných značek je {fmt_int(only_digits)} "
    f"({fmt_pct(only_digits / max(len(g), 1))}). Naopak značek bez jediné číslice je "
    f"v registru {fmt_int(only_letters)} — samá písmena se tedy prakticky nevydávají."
)

# =============================================================================
# 04 Slovník
# =============================================================================
section("Co se do osmi znaků vejde", "slova rozpoznaná po dekódování číslic")

wf = sem.word_frequency(g)
if len(wf):
    c1, c2 = st.columns([1.4, 1], gap="medium")
    with c1:
        top_w = wf.head(60).copy()
        # Osm pevných odstínů, deváté a další téma se slévá do neutrální skupiny —
        # kategoriální odstíny se nikdy necyklují.
        rank = top_w.groupby("theme")["n"].sum().sort_values(ascending=False)
        keep = list(rank.head(8).index)
        top_w["skupina"] = np.where(top_w["theme"].isin(keep), top_w["theme"],
                                    "Ostatní témata")
        groups = keep + (["Ostatní témata"] if (~top_w["theme"].isin(keep)).any() else [])
        palette = dict(zip(groups, SERIES[:8] + ["#4a4c53"]))
        grp_tot = top_w.groupby("skupina")["n"].sum()
        labels = ["Slova"] + groups + top_w["word"].tolist()
        parents = [""] + ["Slova"] * len(groups) + top_w["skupina"].tolist()
        values = ([int(top_w["n"].sum())]
                  + [int(grp_tot[gname]) for gname in groups]
                  + top_w["n"].astype(int).tolist())
        colors = ([C["surface"]] + [palette[gname] for gname in groups]
                  + [palette[gname] for gname in top_w["skupina"]])
        show(ch.treemap(labels, parents, values, colors=colors, height=480,
                        title="60 nejčastějších slov v registru", hover_unit="značek"))
    with c2:
        th = g.loc[g["has_theme"], "primary_theme"].value_counts().reset_index()
        th.columns = ["theme", "n"]
        show(ch.bar_h(th, "theme", "n", title="Značky podle hlavního tématu",
                      color=SERIES[1], height=480))
    table_view(
        wf.rename(columns={"word": "Slovo", "theme": "Téma", "n": "Výskytů"}),
        f"Zobrazit všech {fmt_int(len(wf))} nalezených slov",
    )
else:
    st.info("Ve zvoleném výběru nebylo nalezeno žádné slovníkové slovo.")

# =============================================================================
# 05 Vzory
# =============================================================================
section("Sbírka vzorů", "strukturální kuriozity registru")

PATTERNS = [
    ("Palindromy", g["is_palindrome"], "čtou se stejně zepředu i zezadu"),
    ("Čtyři a více stejných znaků", g["has_quad"], "vizuálně nejnápadnější typ značky"),
    ("Souvislá číselná řada", g["is_sequential"], "např. 12345678"),
    ("Vypadá jako datum", g["is_date_like"], "formát DDMMRRRR — narozeniny a výročí"),
    ("Obsahuje letopočet", g["contains_year"], "čtyřčíslí 1950–2049 uvnitř značky"),
    ("Jen číslice", g["is_all_digits"], "žádné písmeno"),
]
pat = pd.DataFrame([{"vzor": name, "n": int(mask.sum()), "popis": desc}
                    for name, mask, desc in PATTERNS]).sort_values("n", ascending=False)

c1, c2 = st.columns([1, 1.25], gap="medium")
with c1:
    show(ch.bar_h(pat, "vzor", "n", title="Zastoupení vzorů", color=SERIES[4], height=330))
with c2:
    choice = st.selectbox("Ukázat značky ze vzoru", pat["vzor"].tolist(), key="pl_pattern")
    mask = dict((name, m) for name, m, _ in PATTERNS)[choice]
    sub = g[mask]
    if len(sub):
        sample = sub.sort_values(["n_words", "plate_len"], ascending=False).head(8)
        plate_gallery(sample["plate_id"].tolist(),
                      [f"{r.registry_name.title()} · {r.status}" for r in sample.itertuples()],
                      width=175)
        st.caption(f"Celkem {fmt_int(len(sub))} značek odpovídá vzoru „{choice}“.")
    else:
        st.caption("Žádná značka tomuto vzoru ve výběru neodpovídá.")

# =============================================================================
# 06 Dekodér a vyhledávání
# =============================================================================
section("Dekodér a vyhledávání", "jak by značka vypadala a co v registru už existuje")

c1, c2 = st.columns([1, 1.3], gap="medium")
with c1:
    st.markdown("**Zkuste si vlastní text**")
    raw = st.text_input("Text značky", value="M0J3AUT0", max_chars=8, key="pl_try",
                        help="Povoleny jsou číslice a písmena kromě G, O, Q a W.")
    candidate = re.sub(r"[^A-Z0-9]", "", raw.upper())[:8]
    if candidate:
        st.markdown(plate_svg(candidate, width=300), unsafe_allow_html=True)
        problems = [c for c in candidate if c in sem.BANNED_LETTERS]
        checks = []
        if problems:
            checks.append((STATUS["critical"], "✕",
                           f"obsahuje zakázaná písmena: {', '.join(sorted(set(problems)))}"))
        else:
            checks.append((STATUS["good"], "✓", "všechny znaky jsou povolené"))
        if len(candidate) != 8:
            checks.append((STATUS["warning"], "!",
                           f"značka na přání má 8 znaků, zadáno {len(candidate)}"))
        else:
            checks.append((STATUS["good"], "✓", "má přesně 8 znaků"))
        taken = candidate in set(g["plate_id"])
        checks.append((STATUS["critical"], "✕", "v registru už existuje") if taken
                      else (STATUS["good"], "✓", "v tomto výběru registru zatím není"))
        words = sem.detect_words((sem.decode_strict(candidate), sem.decode_loose(candidate)))
        if words:
            checks.append((SERIES[0], "•",
                           "slovník rozpoznal: " + ", ".join(words)
                           + f" → {sem.WORD_TO_THEME.get(words[0], '')}"))
        spacer(8)
        st.markdown(
            "".join(
                f"<div style='display:flex;gap:0.5rem;align-items:flex-start;"
                f"margin-bottom:0.35rem;font-size:0.85rem;color:#c3c2b7'>"
                f"<span style='color:{c};font-weight:700'>{i}</span><span>{t}</span></div>"
                for c, i, t in checks
            ),
            unsafe_allow_html=True,
        )
        st.caption("Kontrola je orientační — o povolení značky rozhoduje registr vozidel.")
with c2:
    st.markdown("**Hledat v registru**")
    q = st.text_input("Část textu značky", value="BOSS", key="pl_search",
                      help="Hledá se v původním zápisu i v dekódované podobě.")
    qq = re.sub(r"[^A-Z0-9]", "", q.upper())
    if qq:
        hit = g[
            g["plate_id"].str.contains(qq, na=False)
            | g["decoded_strict"].str.contains(qq, na=False)
            | g["decoded_loose"].str.contains(qq, na=False)
        ]
        st.caption(f"Nalezeno **{fmt_int(len(hit))}** značek.")
        if len(hit):
            gal = hit.sort_values("reserved_at", ascending=False).head(9)
            plate_gallery(
                gal["plate_id"].tolist(),
                [f"{r.brand_clean.title() if r.brand_clean != 'Neuvedeno' else '—'} · "
                 f"{pd.Timestamp(r.reserved_at):%Y}" for r in gal.itertuples()],
                width=175,
            )
            spacer(10)
            st.dataframe(
                hit[["plate_id", "decoded_loose", "brand_clean", "vehicle_model",
                     "registry_name", "status", "primary_theme"]]
                .sort_values("plate_id")
                .rename(columns={"plate_id": "Značka", "decoded_loose": "Dekódováno",
                                 "brand_clean": "Vozidlo", "vehicle_model": "Model",
                                 "registry_name": "Úřad", "status": "Stav",
                                 "primary_theme": "Téma"}),
                width="stretch", hide_index=True, height=260,
            )

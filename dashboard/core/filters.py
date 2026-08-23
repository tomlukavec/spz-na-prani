"""Globální filtry v postranním panelu.

Filtry se drží v session_state, takže přechod mezi listy nic neresetuje.
Filtrovaný výřez se počítá jednou za běh a předává se listům.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd
import streamlit as st

from .config import OBLAST_ORDER
from .data import Dataset
from .ui import fmt_int

# Klíče všech filtrovacích widgetů — používá je tlačítko pro reset.
KEYS_MULTI = ("f_oblast", "f_registry", "f_status", "f_vtype", "f_theme",
              "f_brand", "f_model", "f_format")
YEAR_BASIS = {
    "Rok rezervace": ("res_year", "rezervováno"),
    "Rok vydání na vozidlo": ("iss_year", "vydáno na vůz"),
}


@dataclass
class Scope:
    gold: pd.DataFrame
    episodes: pd.DataFrame
    label: str
    is_filtered: bool
    active: dict = field(default_factory=dict)

    @property
    def n(self) -> int:
        return len(self.gold)


def _multi(label: str, options: list[str], key: str, help_text: str = "") -> list[str]:
    return st.multiselect(label, options, default=[], key=key, help=help_text or None,
                          placeholder="vše")


def sidebar_filters(ds: Dataset) -> Scope:
    g = ds.gold

    with st.sidebar:
        st.markdown("#### Filtry")

        basis_label = st.radio(
            "Rok se vztahuje k", list(YEAR_BASIS), key="f_basis", horizontal=True,
            help="„Rok vydání“ pracuje jen se značkami, které už jsou přiřazené "
                 "k vozidlu — tedy s aktuálně jezdícím parkem.",
        )
        basis_col, basis_word = YEAR_BASIS[basis_label]

        years = sorted(int(y) for y in g[basis_col].dropna().unique())
        if len(years) > 1:
            yr = st.select_slider("Rok", options=years, value=(years[0], years[-1]),
                                  key=f"f_years_{basis_col}")
        else:
            yr = (years[0], years[0]) if years else (0, 0)

        with st.expander("Území", expanded=False):
            oblasti = [o for o in OBLAST_ORDER if o in set(g["oblast"])]
            f_oblast = _multi("Oblast", oblasti, "f_oblast",
                              "Odvozeno z kódu registračního místa.")
            reg_opts = sorted(x for x in g["registry_name"].dropna().unique()
                              if x != "Neuvedeno")
            if f_oblast:
                allowed = set(g.loc[g["oblast"].isin(f_oblast), "registry_name"])
                reg_opts = [r for r in reg_opts if r in allowed]
            f_registry = _multi(f"Registrační místo ({len(reg_opts)})", reg_opts,
                                "f_registry", "Obec s rozšířenou působností. "
                                              "Lze psát část názvu.")

        with st.expander("Vozidlo", expanded=False):
            brand_counts = g.loc[g["brand_clean"] != "Neuvedeno", "brand_clean"].value_counts()
            f_brand = _multi(f"Značka vozidla ({len(brand_counts)})",
                             brand_counts.index.tolist(), "f_brand",
                             "Seřazeno podle počtu značek na přání.")
            base_models = g[g["brand_clean"].isin(f_brand)] if f_brand else g
            model_counts = base_models["vehicle_model"].dropna().value_counts()
            f_model = _multi(f"Model vozidla ({len(model_counts)})",
                             model_counts.index.tolist(), "f_model",
                             "Nabídka se zúží podle vybraných značek vozidla.")
            vtypes = sorted(g["vehicle_type"].dropna().unique())
            f_vtype = _multi("Typ vozidla", vtypes, "f_vtype")

        with st.expander("Značka na přání", expanded=False):
            statuses = [s for s in ["Aktivní na voze", "Pouze rezervovaná",
                                    "Zrušená / vrácená", "Neznámý stav"]
                        if s in set(g["status"])]
            f_status = _multi("Stav", statuses, "f_status")
            themes = sorted(t for t in g["primary_theme"].dropna().unique())
            f_theme = _multi("Hlavní téma", themes, "f_theme")
            fmt_opts = {
                "8 znaků — automobily": 8,
                "7 znaků — motocykly": 7,
            }
            extra_lens = sorted(set(g["plate_len"]) - {7, 8})
            for n in extra_lens:
                fmt_opts[f"{n} znaků — anomálie"] = n
            f_format = _multi("Formát značky", list(fmt_opts), "f_format",
                              "Motocyklová tabulka má o znak méně než automobilová.")

        if st.button("Zrušit všechny filtry", width="stretch"):
            for k in KEYS_MULTI:
                st.session_state[k] = []
            for k in list(st.session_state):
                if k.startswith("f_years_"):
                    del st.session_state[k]
            st.rerun()

    # --- Aplikace filtrů -----------------------------------------------------
    m = pd.Series(True, index=g.index)
    active: dict[str, str] = {}

    y0, y1 = yr
    if years:
        m &= g[basis_col].between(y0, y1)
        if basis_col != "res_year":
            active["Rok"] = f"{y0}–{y1} ({basis_word})"
        elif (y0, y1) != (years[0], years[-1]):
            active["Rok"] = f"{y0}–{y1}"

    for col, sel, name in (
        ("oblast", f_oblast, "Oblast"),
        ("registry_name", f_registry, "Úřad"),
        ("status", f_status, "Stav"),
        ("vehicle_type", f_vtype, "Typ vozidla"),
        ("primary_theme", f_theme, "Téma"),
        ("brand_clean", f_brand, "Značka vozu"),
        ("vehicle_model", f_model, "Model"),
    ):
        if sel:
            m &= g[col].isin(sel)
            active[name] = ", ".join(str(s).title() for s in sel[:2]) + (
                f" +{len(sel) - 2}" if len(sel) > 2 else "")

    if f_format:
        lens = [fmt_opts[f] for f in f_format]
        m &= g["plate_len"].isin(lens)
        active["Formát"] = ", ".join(f"{n} znaků" for n in lens)

    gf = g[m]
    ef = ds.episodes[ds.episodes["plate_id"].isin(set(gf["plate_id"]))]

    label = f"{fmt_int(len(gf))} značek" + (" · filtrováno" if active else " · celý registr")

    with st.sidebar:
        share = len(gf) / max(len(g), 1)
        st.caption(f"Výběr: **{fmt_int(len(gf))}** z {fmt_int(len(g))} značek ({share:.1%})")

    return Scope(gold=gf, episodes=ef, label=label, is_filtered=bool(active), active=active)

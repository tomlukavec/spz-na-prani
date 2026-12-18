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
from .ui import fmt_date, fmt_int, fmt_pct

# Klíče všech filtrovacích widgetů: používá je tlačítko pro reset.
KEYS_MULTI = ("f_oblast", "f_registry", "f_status", "f_vtype", "f_theme",
              "f_brand", "f_model", "f_format")
DATE_KEYS = ("f_from_", "f_to_")
BASIS = {
    "Rezervace": ("reserved_at", "rezervováno"),
    "Vydání": ("issued_at", "vydáno na vůz"),
}
BASIS_DEFAULT = "Rezervace"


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
    return st.multiselect(label, options, key=key, help=help_text or None,
                          placeholder="vše")


def _days(col: pd.Series) -> pd.Series:
    """Časové razítko bez zóny a bez času, aby šlo porovnávat s datem z widgetu."""
    t = pd.to_datetime(col)
    if isinstance(t.dtype, pd.DatetimeTZDtype):
        t = t.dt.tz_localize(None)
    return t.dt.normalize()


def _reset() -> None:
    """Callback tlačítka: vrátí všechny filtry na výchozí stav před dalším během."""
    for k in KEYS_MULTI:
        st.session_state[k] = []
    st.session_state["f_basis"] = BASIS_DEFAULT
    for k in list(st.session_state):
        if str(k).startswith(DATE_KEYS):
            del st.session_state[k]


def sidebar_filters(ds: Dataset) -> Scope:
    g = ds.gold
    ss = st.session_state
    ss.setdefault("f_basis", BASIS_DEFAULT)

    with st.sidebar:
        box = st.container(key="sb_filters")
    with box:
        head = st.empty()

        basis_label = st.segmented_control(
            "Datum", list(BASIS), key="f_basis", required=True, width="stretch",
            label_visibility="collapsed",
            help="Podle kterého data se filtruje. „Vydání“ bere jen značky, které už jsou na vozidle.",
        ) or BASIS_DEFAULT
        basis_col, basis_word = BASIS[basis_label]

        days = _days(g[basis_col])
        lo, hi = days.min(), days.max()
        has_dates = pd.notna(lo) and pd.notna(hi)
        if has_dates:
            lo, hi = lo.date(), hi.date()
            k_from, k_to = f"f_from_{basis_col}", f"f_to_{basis_col}"
            ss.setdefault(k_from, lo)
            ss.setdefault(k_to, hi)
            d_from = st.date_input("Od", min_value=lo, max_value=hi, key=k_from,
                                   format="DD.MM.YYYY")
            d_to = st.date_input("Do", min_value=lo, max_value=hi, key=k_to,
                                 format="DD.MM.YYYY")
            d_from, d_to = d_from or lo, d_to or hi
            if d_from > d_to:
                d_from, d_to = d_to, d_from

        with st.expander("Území", icon=":material/map:"):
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

        with st.expander("Vozidlo", icon=":material/directions_car:"):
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

        with st.expander("Značka na přání", icon=":material/badge:"):
            statuses = [s for s in ["Aktivní na voze", "Pouze rezervovaná",
                                    "Zrušená / vrácená", "Neznámý stav"]
                        if s in set(g["status"])]
            f_status = _multi("Stav", statuses, "f_status")
            themes = sorted(t for t in g["primary_theme"].dropna().unique())
            f_theme = _multi("Hlavní téma", themes, "f_theme")
            fmt_opts = {
                "8 znaků (automobily)": 8,
                "7 znaků (motocykly)": 7,
            }
            extra_lens = sorted(set(g["plate_len"]) - {7, 8})
            for n in extra_lens:
                fmt_opts[f"{n} znaků (anomálie)"] = n
            f_format = _multi("Formát značky", list(fmt_opts), "f_format",
                              "Motocyklová tabulka má o znak méně než automobilová.")

    # --- Aplikace filtrů -----------------------------------------------------
    m = pd.Series(True, index=g.index)
    active: dict[str, str] = {}

    if has_dates:
        m &= days.between(pd.Timestamp(d_from), pd.Timestamp(d_to))
        span = f"{fmt_date(d_from)} až {fmt_date(d_to)}"
        if basis_col != "reserved_at":
            active["Vydáno"] = span
        elif (d_from, d_to) != (lo, hi):
            active["Období"] = span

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

    # --- Hlavička karty, souhrn výběru a reset -------------------------------
    n_active = len(active)
    badge = (f'<span class="sb-badge">{n_active} aktivní</span>' if n_active
             else '<span class="sb-badge sb-badge--off">vše</span>')
    head.markdown(f'<div class="sb-head"><span class="sb-title">Filtry</span>{badge}</div>',
                  unsafe_allow_html=True)
    share = len(gf) / max(len(g), 1)
    with box:
        st.markdown(
            '<div class="sb-scope">'
            f'<div class="sb-scope-top"><span><b>{fmt_int(len(gf))}</b> z {fmt_int(len(g))} značek</span>'
            f'<span class="sb-scope-pct">{fmt_pct(share, 0 if share in (0, 1) else 1)}</span></div>'
            f'<div class="sb-bar"><i style="width:{share * 100:.2f}%"></i></div></div>',
            unsafe_allow_html=True,
        )
        st.button("Zrušit filtry", on_click=_reset, disabled=not n_active,
                  width="stretch", icon=":material/restart_alt:", key="f_reset")

    return Scope(gold=gf, episodes=ef, label=label, is_filtered=bool(active), active=active)

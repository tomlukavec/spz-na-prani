"""Světlý a tmavý režim.

Přepínání obstarává **samotný Streamlit** (⋮ → Settings → Appearance) a bez
zásahu uživatele se řídí nastavením operačního systému — v `config.toml` není
zvolen `theme.base`, takže Streamlit sáhne po systémové preferenci. Paleta
dashboardu se pak podle výsledku dopočítá z `st.context.theme.type`.

Vlastní přepínač tu dřív byl a nefungoval dobře. První varianta přepisovala
`localStorage` a znovu načítala stránku; na Streamlit Community Cloudu se
dostala do smyčky (Streamlit si klíč při načtení vracel zpět, skript ho přepsal
znovu) a kontejner s 1 GB paměti to shodilo. Druhá varianta reload vynechala
a měnila jen naši paletu, ale Streamlit si vlastní widgety maluje z vlastního
tématu — postranní panel a hlavně mřížka `st.dataframe`, která se kreslí do
canvasu a CSS na ni nedosáhne, zůstávaly v opačném režimu.

Nativní přepínač obarví všechno, včetně canvasu, a nic nerestartuje.
"""
from __future__ import annotations

import streamlit as st

from . import theme

LABELS = {"light": "Světlý", "dark": "Tmavý"}


def detected_mode() -> str:
    """Režim, ve kterém prohlížeč aplikaci právě vykresluje."""
    try:
        detected = st.context.theme.type
    except Exception:  # noqa: BLE001 — starší Streamlit nebo běh mimo runtime
        detected = None
    return "light" if detected == "light" else "dark"


def bootstrap() -> str:
    """Aktivuje paletu ještě před vykreslením CSS a prvního grafu."""
    mode = detected_mode()
    theme.activate(mode)
    return mode


def render_hint(mode: str) -> None:
    """Ukáže aktuální režim a navede na nativní přepínač."""
    st.caption(
        f"Vzhled: **{LABELS.get(mode, mode)}** — řídí se systémem. "
        "Přepnout jde v nabídce **⋮ → Settings → Appearance**."
    )

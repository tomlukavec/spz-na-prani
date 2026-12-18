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


# Výchozí tmavý režim. Streamlit 1.68 neumí výchozí motiv nastavit
# v config.toml (theme.base se při [theme.light] i [theme.dark] ignoruje),
# volbu ale čte z localStorage klíče `stActiveTheme-<cesta>-v2`.
# Skript proto JEDNOU za život prohlížeče zapíše „Dark“, pokud uživatel nic
# nevybral (Streamlit si při načtení sám uloží „System“) a systém je světlý,
# a stránku jednou obnoví. Vlastní příznak
# `spz-dark-default-<cesta>` se zapisuje PŘED obnovením, takže ke smyčce z dřívějšího
# přepínače (viz docstring modulu) dojít nemůže. Klíč i příznak jsou po cestách,
# protože Streamlit drží volbu motivu zvlášť pro každou cestu v URL.
# Pozor: do JS nepiš řádkové komentáře se znaky < a >; v Streamlit 1.68 to skript rozbilo.
DARK_DEFAULT_JS = """
<script>
(function () {
  try {
    var ls = window.localStorage, flag = "spz-dark-default-" + window.location.pathname;
    if (ls.getItem(flag) === "1") return;
    ls.setItem(flag, "1");
    if (ls.getItem(flag) !== "1") return;
    var key = "stActiveTheme-" + window.location.pathname + "-v2";
    var cur = ls.getItem(key);
    if (cur && cur !== JSON.stringify("System")) return;
    if (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches) return;
    ls.setItem(key, JSON.stringify("Dark"));
    window.location.reload();
  } catch (e) { /* bez localStorage zůstane systémový režim */ }
})();
</script>
"""


def ensure_dark_default() -> None:
    """Při první návštěvě přepne na tmavý režim; ruční volbu nikdy nepřepíše."""
    st.html(DARK_DEFAULT_JS, unsafe_allow_javascript=True)


def render_hint(mode: str) -> None:
    """Ukáže aktuální režim a navede na nativní přepínač."""
    st.caption(
        f"Vzhled: **{LABELS.get(mode, mode)}**, výchozí je tmavý. "
        "Přepnout jde v nabídce **⋮** vpravo nahoře (System, Light, Dark)."
    )

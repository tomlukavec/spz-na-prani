"""Přepínač světlého a tmavého režimu.

Streamlit si zvolený vzhled drží v `localStorage` prohlížeče a čte ho při startu.
Přepínač proto pracuje ve dvou krocích: volba se uloží do URL (aby přežila
znovunačtení stránky) a krátký skript ji promítne do `localStorage`. Skript
porovnává cílovou hodnotu s tou uloženou a stránku znovu načte jen tehdy,
když se liší — nemůže tak vzniknout smyčka.

Bez zásahu uživatele se režim řídí nastavením operačního systému: v
`config.toml` není zvolen `theme.base`, takže Streamlit sáhne po systémové
preferenci a `st.context.theme.type` vrátí výsledný režim.
"""
from __future__ import annotations

import streamlit as st

from . import theme

PARAM = "vzhled"

OPTIONS = {
    "auto": ("Auto", "System"),
    "svetly": ("Světlý", "Light"),
    "tmavy": ("Tmavý", "Dark"),
}
LABEL_TO_KEY = {label: key for key, (label, _) in OPTIONS.items()}


def resolve_mode() -> str:
    """Vrátí režim, ve kterém prohlížeč aplikaci právě vykresluje."""
    try:
        detected = st.context.theme.type
    except Exception:  # noqa: BLE001 — starší Streamlit nebo běh mimo runtime
        detected = None
    return "light" if detected == "light" else "dark"


def _sync_script(target: str) -> str:
    return f"""
<script>
(function () {{
  try {{
    var want = {target!r};
    var store = window.parent.localStorage;
    var keys = [];
    for (var i = 0; i < store.length; i++) {{
      var k = store.key(i);
      if (k && k.indexOf('stActiveTheme-') === 0) keys.push(k);
    }}
    if (keys.length === 0) keys = ['stActiveTheme-' + window.parent.location.pathname + '-v2'];
    var changed = false;
    keys.forEach(function (k) {{
      var current = store.getItem(k);
      var next = JSON.stringify(want);
      if (current !== next) {{ store.setItem(k, next); changed = true; }}
    }});
    if (changed) window.parent.location.reload();
  }} catch (e) {{ /* jiný origin nebo zakázané úložiště — necháme systémový režim */ }}
}})();
</script>
"""


def bootstrap() -> str:
    """Zjistí aktivní režim prohlížeče a aktivuje odpovídající paletu.

    Volá se hned na začátku běhu, ještě před vykreslením CSS a grafů.
    """
    mode = resolve_mode()
    theme.activate(mode)
    return mode


def render_switch() -> None:
    """Vykreslí přepínač vzhledu v postranním panelu."""
    choice = st.query_params.get(PARAM, "auto")
    if choice not in OPTIONS:
        choice = "auto"

    labels = [label for label, _ in OPTIONS.values()]
    picked_label = st.segmented_control(
        "Vzhled", labels, default=OPTIONS[choice][0], key="ui_theme",
        help="Auto se řídí nastavením operačního systému.",
        width="stretch", label_visibility="collapsed",
    )
    picked = LABEL_TO_KEY.get(picked_label or OPTIONS[choice][0], choice)
    if picked != choice:
        st.query_params[PARAM] = picked
        st.rerun()

    # Výška 1 px — st.iframe nulu nepřijme; CSS ho schová úplně.
    st.iframe(_sync_script(OPTIONS[picked][1]), height=1)

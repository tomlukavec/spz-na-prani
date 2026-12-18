"""SPZ na přání: analytický dashboard nad třívrstvým datovým modelem.

Spuštění:  streamlit run dashboard/app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

DASHBOARD_DIR = Path(__file__).resolve().parent
ASSETS = DASHBOARD_DIR / "assets"
sys.path.insert(0, str(DASHBOARD_DIR))

st.set_page_config(
    page_title="SPZ na přání · analytický dashboard",
    page_icon=str(ASSETS / "icon.svg"),
    layout="wide",
    initial_sidebar_state="auto",            # na mobilu sbalený, na počítači otevřený
    menu_items={"about": "Analytika registračních značek na přání z otevřených dat "
                         "Ministerstva dopravy ČR."},
)

from core import appearance                    # noqa: E402
from core import data as D                     # noqa: E402
from core import theme                         # noqa: E402
from core.config import credentials_path       # noqa: E402
from core.filters import sidebar_filters       # noqa: E402
from core.ui import fmt_date, fmt_int          # noqa: E402

# Paleta se musí aktivovat dřív, než se vykreslí CSS nebo první graf.
MODE = appearance.bootstrap()
appearance.ensure_dark_default()
st.markdown(theme.css(), unsafe_allow_html=True)
st.logo(str(ASSETS / f"logo-{MODE}.svg"), icon_image=str(ASSETS / "icon.svg"), size="large")


# =============================================================================
# Data
# =============================================================================
def get_dataset():
    try:
        return D.load_dataset()
    except Exception as exc:  # noqa: BLE001
        st.error(
            "**Nepodařilo se načíst data.**\n\n"
            "Dashboard čte tři vrstvy z BigQuery (`spz_00`, `spz_10`, `spz_20`) "
            "a ukládá si je do lokální cache `dashboard/.cache/`.\n\n"
            "Zkontroluj servisní klíč v `keys/bigquery_key.json`, proměnnou "
            "`GOOGLE_APPLICATION_CREDENTIALS` nebo `st.secrets['gcp_service_account']`."
        )
        st.exception(exc)
        st.stop()


ds = get_dataset()


# =============================================================================
# Postranní panel
# =============================================================================
scope = sidebar_filters(ds)

with st.sidebar:
    meta = ds.meta or {}
    fetched = ""
    if meta.get("fetched_at"):
        word = "Načteno z BigQuery" if meta.get("source") == "bigquery" else "Snímek pořízen"
        fetched = f'<div class="sb-meta-sub">{word} {meta["fetched_at"][:16].replace("T", " ")}</div>'
    layers = "".join(
        f'<span><b>{name}</b> {fmt_int(ds.layers[key].rows)}</span>'
        for name, key in (("RAW", "raw"), ("STG", "staging"), ("GOLD", "marts"))
    )
    st.markdown(
        '<div class="sb-meta">'
        f'<div class="sb-meta-top"><span class="sb-live"></span>Data k '
        f'<b>{fmt_date(ds.gold["reserved_at"].max())}</b></div>'
        f'<div class="sb-layers">{layers}</div>{fetched}'
        '<div class="sb-meta-sub">Zdroj: <a href="https://www.dataovozidlech.cz" '
        'target="_blank">Portál dopravy</a>, Ministerstvo dopravy ČR</div>'
        f'<div class="sb-meta-sub">Vzhled: {appearance.LABELS.get(MODE, MODE)}, '
        'přepnutí v nabídce ⋮ vpravo nahoře</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    # Ruční obnovení jen při lokálním vývoji se servisním klíčem. Na veřejném
    # nasazení se data obnovují sama (BigQuery s TTL), tlačítko by tam mohl
    # zmáčknout kdokoli.
    if credentials_path() is not None:
        if st.button("Obnovit z BigQuery", width="stretch", type="tertiary",
                     icon=":material/refresh:"):
            st.cache_data.clear()
            D.load_raw_layers(force_refresh=True)
            st.rerun()


# =============================================================================
# Navigace
# =============================================================================
st.session_state["_scope"] = scope
st.session_state["_ds"] = ds
st.session_state["_mode"] = MODE

pribeh = [
    st.Page("views/prehled.py", title="Přehled", icon=":material/home:", default=True),
    st.Page("views/kuriozity.py", title="Síň slávy", icon=":material/emoji_events:"),
]
analyza = [
    st.Page("views/vyvoj.py", title="Vývoj v čase", icon=":material/trending_up:"),
    st.Page("views/regiony.py", title="Regiony a úřady", icon=":material/map:"),
    st.Page("views/vozidla.py", title="Vozidla", icon=":material/directions_car:"),
    st.Page("views/laborator.py", title="Laboratoř značek", icon=":material/science:"),
    st.Page("views/cyklus.py", title="Životní cyklus", icon=":material/autorenew:"),
]
data_vrstva = [
    st.Page("views/kvalita.py", title="Datový model a kvalita", icon=":material/layers:"),
    st.Page("views/pruzkumnik.py", title="Průzkumník", icon=":material/search:"),
]

nav = st.navigation({
    "Příběh": pribeh,
    "Detailní analýza": analyza,
    "Data": data_vrstva,
})
nav.run()

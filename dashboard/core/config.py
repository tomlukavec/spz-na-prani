"""Konfigurace projektu: cesty, identifikátory tabulek, konstanty."""
from __future__ import annotations

import json
import os
from pathlib import Path

# --- Cesty -------------------------------------------------------------------
DASHBOARD_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = DASHBOARD_DIR.parent
CACHE_DIR = DASHBOARD_DIR / ".cache"
CACHE_DIR.mkdir(exist_ok=True)

# --- BigQuery ----------------------------------------------------------------
BQ_LOCATION = os.getenv("SPZ_BQ_LOCATION", "EU")


def _bq_project() -> str:
    """Identifikátor GCP projektu — nikdy není zapsaný v kódu.

    Hledá se v proměnné prostředí, v `st.secrets` a nakonec v servisním klíči.
    Když není k dispozici nic, dashboard běží jen z lokální parquet cache
    a BigQuery se vůbec neoslovuje.
    """
    env = os.getenv("SPZ_BQ_PROJECT")
    if env:
        return env
    try:
        import streamlit as st

        for key in ("gcp_project", "SPZ_BQ_PROJECT"):
            if key in st.secrets:
                return str(st.secrets[key])
        acc = st.secrets.get("gcp_service_account")
        if acc and acc.get("project_id"):
            return str(acc["project_id"])
    except Exception:  # noqa: BLE001 — mimo Streamlit nebo bez secrets.toml
        pass
    key_file = _find_credentials()
    if key_file is not None:
        try:
            return json.loads(key_file.read_text(encoding="utf-8")).get("project_id", "")
        except (json.JSONDecodeError, OSError):
            return ""
    return ""

LAYERS = {
    "raw": {
        "label": "RAW / Bronze",
        "dataset": "spz_00",
        "table": "spz_raw",
        "grain": "Řádek = záznam ze zdrojového CSV (surový text)",
        "owner": "Mage.ai · data_exporters/load_spz.py",
    },
    "staging": {
        "label": "Staging / Silver",
        "dataset": "spz_10",
        "table": "spz_stg",
        "grain": "Řádek = jedna epizoda značky (rezervace → vydání → ukončení)",
        "owner": "dbt · models/staging/transform_spz.sql",
    },
    "marts": {
        "label": "Marts / Gold",
        "dataset": "spz_20",
        "table": "spz_overview",
        "grain": "Řádek = unikátní značka (deduplikováno, poslední stav)",
        "owner": "dbt · models/marts/spz_overview.sql",
    },
}


BQ_PROJECT = ""  # doplní se v _init_project() na konci modulu


def table_ref(layer: str) -> str:
    cfg = LAYERS[layer]
    return f"`{BQ_PROJECT}.{cfg['dataset']}.{cfg['table']}`"


def _find_credentials() -> Path | None:
    candidates = [
        os.getenv("GOOGLE_APPLICATION_CREDENTIALS"),
        REPO_ROOT / "keys" / "bigquery_key.json",
        DASHBOARD_DIR / "keys" / "bigquery_key.json",
    ]
    for cand in candidates:
        if cand and Path(cand).exists():
            return Path(cand)
    return None


def credentials_path() -> Path | None:
    """Najde servisní klíč pro BigQuery, pokud je k dispozici lokálně."""
    return _find_credentials()


def has_bigquery_access() -> bool:
    """Je vůbec čím se k BigQuery přihlásit? Podle toho se skryje obnovení dat."""
    if _find_credentials() is not None:
        return True
    try:
        import streamlit as st

        return "gcp_service_account" in st.secrets
    except Exception:  # noqa: BLE001
        return False


# Veřejná adresa aplikace: základ pro sdílené odkazy (?plate=XXXX).
APP_URL = "https://spz-na-prani.streamlit.app/"


# --- Doména ------------------------------------------------------------------
# Registrační značky na přání v ČR nesmí obsahovat písmena G, O, Q, W.
# Ověřeno nad daty: v celém registru není jediný jejich výskyt.
BANNED_LETTERS = ("G", "O", "Q", "W")

# Prefix kódu registračního místa (kod_rm_pro_rzp) odpovídá historickému
# krajskému uspořádání ČR z let 1960–2000, které registr vozidel dodnes používá.
OBLAST_BY_PREFIX = {
    31: "Praha",
    32: "Střední Čechy",
    33: "Jižní Čechy",
    34: "Západní Čechy",
    35: "Severní Čechy",
    36: "Východní Čechy",
    37: "Jižní Morava",
    38: "Severní Morava",
    39: "Jižní Morava",          # Židlochovice (ORP zřízeno 2007)
    90: "Ministerstvo dopravy",
}

OBLAST_ORDER = [
    "Praha",
    "Střední Čechy",
    "Jižní Čechy",
    "Západní Čechy",
    "Severní Čechy",
    "Východní Čechy",
    "Jižní Morava",
    "Severní Morava",
    "Ministerstvo dopravy",
    "Neznámá",
]

STATUS_ORDER = ["Aktivni na voze", "Pouze rezervovana", "Zrusena / Vracena", "Neznamy stav"]
STATUS_LABELS = {
    "Aktivni na voze": "Aktivní na voze",
    "Pouze rezervovana": "Pouze rezervovaná",
    "Zrusena / Vracena": "Zrušená / vrácená",
    "Neznamy stav": "Neznámý stav",
}


BQ_PROJECT = _bq_project()

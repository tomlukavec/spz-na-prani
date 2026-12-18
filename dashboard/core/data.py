"""Načtení tří vrstev z BigQuery + odvozená sémantická vrstva.

Datová sada je malá (≈ 91 tis. řádků), takže se celá načte jednou do paměti
a všechny agregace pak běží v pandas. Interakce v dashboardu jsou tím okamžité
a BigQuery se dotazuje jen při explicitním obnovení.
"""
from __future__ import annotations

import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st

from . import semantics as sem
from .config import (
    BQ_LOCATION,
    BQ_PROJECT,
    CACHE_DIR,
    LAYERS,
    OBLAST_BY_PREFIX,
    STATUS_LABELS,
    credentials_path,
    has_bigquery_access,
    table_ref,
)

_log = logging.getLogger(__name__)

CACHE_FILES = {k: CACHE_DIR / f"{k}.parquet" for k in LAYERS}
META_FILE = CACHE_DIR / "meta.json"

CZ_MONTHS = ["led", "úno", "bře", "dub", "kvě", "čvn", "čvc", "srp", "zář", "říj", "lis", "pro"]
CZ_MONTHS_FULL = ["leden", "únor", "březen", "duben", "květen", "červen",
                  "červenec", "srpen", "září", "říjen", "listopad", "prosinec"]
CZ_DOW = ["pondělí", "úterý", "středa", "čtvrtek", "pátek", "sobota", "neděle"]


# =============================================================================
# BigQuery
# =============================================================================
def _bq_client():
    from google.cloud import bigquery

    # 1) Streamlit Cloud / secrets.toml
    try:
        secret = st.secrets["gcp_service_account"]
    except Exception:  # noqa: BLE001 — secrets.toml nemusí existovat
        secret = None
    if secret:
        from google.oauth2 import service_account

        creds = service_account.Credentials.from_service_account_info(dict(secret))
        return bigquery.Client(credentials=creds, project=creds.project_id, location=BQ_LOCATION)

    # 2) Lokální servisní klíč

    key = credentials_path()
    if key is not None:
        from google.oauth2 import service_account

        creds = service_account.Credentials.from_service_account_file(str(key))
        return bigquery.Client(credentials=creds, project=creds.project_id, location=BQ_LOCATION)

    # 3) Application Default Credentials
    return bigquery.Client(project=BQ_PROJECT, location=BQ_LOCATION)


def fetch_from_bigquery() -> dict[str, pd.DataFrame]:
    client = _bq_client()
    frames: dict[str, pd.DataFrame] = {}
    for layer in LAYERS:
        sql = f"SELECT * FROM {table_ref(layer)}"
        frames[layer] = client.query(sql).to_dataframe()
    return frames


def write_cache(frames: dict[str, pd.DataFrame]) -> None:
    for layer, df in frames.items():
        df.to_parquet(CACHE_FILES[layer], index=False)
    META_FILE.write_text(json.dumps({
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "rows": {k: int(len(v)) for k, v in frames.items()},
        "project": BQ_PROJECT,
    }, ensure_ascii=False, indent=2))


def cache_meta() -> dict:
    if META_FILE.exists():
        try:
            return json.loads(META_FILE.read_text())
        except json.JSONDecodeError:
            return {}
    return {}


# Jak často se veřejná aplikace ptá BigQuery na čerstvá data. Pipeline běží
# jednou denně, šest hodin tedy stačí a dotazy zůstanou ve free tieru.
LIVE_TTL_S = 6 * 3600


def live_source_enabled() -> bool:
    """Číst živě z BigQuery? Jen s přihlašovacími údaji a bez ručního vypnutí."""
    if os.getenv("SPZ_DATA_SOURCE", "").lower() == "snapshot":
        return False
    return bool(BQ_PROJECT) and has_bigquery_access()


def load_raw_layers(force_refresh: bool = False) -> tuple[dict[str, pd.DataFrame], dict]:
    """Vrátí syrové DataFrame všech tří vrstev a popis, odkud přišly.

    Pořadí: živě z BigQuery (jsou-li přihlašovací údaje), jinak parquet snímek
    v repozitáři. Když BigQuery selže, aplikace spadne na snímek a dál běží.
    Výsledek se zvlášť necachuje, drží ho jen :func:`load_dataset`, aby
    v paměti Streamlit Cloudu nebyly syrové rámce dvakrát.
    """
    snapshot_ok = all(f.exists() for f in CACHE_FILES.values())
    if force_refresh or live_source_enabled() or not snapshot_ok:
        try:
            frames = fetch_from_bigquery()
            if force_refresh or not snapshot_ok:
                write_cache(frames)
            return frames, {
                "source": "bigquery",
                "fetched_at": datetime.now().isoformat(timespec="seconds"),
                "rows": {k: int(len(v)) for k, v in frames.items()},
            }
        except Exception as exc:  # noqa: BLE001
            if not snapshot_ok:
                raise
            _log.warning("BigQuery nedostupné, beru parquet snímek: %s", exc)
    frames = {k: pd.read_parquet(f) for k, f in CACHE_FILES.items()}
    return frames, {**cache_meta(), "source": "snapshot"}


# =============================================================================
# Odvozené vrstvy
# =============================================================================
def _naive(s: pd.Series) -> pd.Series:
    """Odstraní časovou zónu. Zdroj ukládá lokální český čas, BigQuery ho
    interpretuje jako UTC — pro analýzu hodin/dnů chceme původní hodnoty."""
    if isinstance(s.dtype, pd.DatetimeTZDtype):
        return s.dt.tz_localize(None)
    return s


def registry_lookup(stg: pd.DataFrame) -> pd.DataFrame:
    """Číselník registračních míst: název → kód → oblast."""
    lk = (
        stg.dropna(subset=["registry_name", "registry_id"])
        .groupby("registry_name", as_index=False)["registry_id"]
        .agg(lambda s: s.mode().iat[0])
    )
    lk["registry_id"] = lk["registry_id"].astype("Int64")
    lk["oblast"] = (lk["registry_id"] // 100).map(OBLAST_BY_PREFIX).fillna("Neznámá")
    return lk


def _add_time_parts(df: pd.DataFrame, col: str, prefix: str) -> pd.DataFrame:
    """Rozpad časového razítka na části. Úsporné typy — rámec se drží
    v paměti celý běh a serializuje se do cache."""
    t = _naive(df[col])
    df[f"{prefix}_year"] = t.dt.year.astype("Int16")
    df[f"{prefix}_quarter"] = t.dt.quarter.astype("Int8")
    df[f"{prefix}_month"] = t.dt.month.astype("Int8")
    df[f"{prefix}_ym"] = t.dt.to_period("M").dt.to_timestamp()
    df[f"{prefix}_yq"] = t.dt.to_period("Q").dt.to_timestamp()
    df[f"{prefix}_dow"] = t.dt.dayofweek.astype("Int8")
    df[f"{prefix}_hour"] = t.dt.hour.astype("Int8")
    return df


def build_gold(gold_raw: pd.DataFrame, stg_raw: pd.DataFrame) -> pd.DataFrame:
    """Gold vrstva obohacená o sémantiku značky, geografii a typologii vozidla."""
    g = gold_raw.copy()

    # --- Sémantika textu značky ---
    g = sem.enrich_plates(g, col="plate_id")

    # --- Geografie ---
    lk = registry_lookup(stg_raw)
    g = g.merge(lk, on="registry_name", how="left")
    g["oblast"] = g["oblast"].fillna("Neznámá")
    g["registry_name"] = g["registry_name"].fillna("Neuvedeno")

    # --- Vozidlo ---
    g["vehicle_type"] = [
        sem.classify_vehicle_type(b, m) for b, m in zip(g["vehicle_brand"], g["vehicle_model"])
    ]
    g["is_premium"] = g["vehicle_brand"].fillna("").str.upper().isin(sem.PREMIUM_BRANDS)
    g["brand_clean"] = g["vehicle_brand"].fillna("Neuvedeno")

    # --- Stav ---
    g["status"] = g["current_status"].map(STATUS_LABELS).fillna(g["current_status"])

    # --- Čas ---
    for col, prefix in (("reserved_at", "res"), ("issued_at", "iss"), ("terminated_at", "term")):
        g = _add_time_parts(g, col, prefix)

    # --- Čekací doba: očištěná o zjevné anomálie ---
    wait = g["days_to_issue"].astype("Float64")
    g["wait_days"] = wait
    g["wait_days_clean"] = wait.where((wait >= 0) & (wait <= 730))
    g["wait_anomaly"] = wait.notna() & ((wait < 0) | (wait > 730))
    g["wait_bucket"] = pd.cut(
        g["wait_days_clean"].astype("float"),
        bins=[-0.1, 3, 7, 14, 30, 90, 365, 730],
        labels=["0–3 dny", "4–7 dní", "8–14 dní", "15–30 dní", "1–3 měsíce", "3–12 měsíců", "1–2 roky"],
    )

    ref = pd.Timestamp(_naive(gold_raw["reserved_at"]).max()).normalize()
    g["age_days"] = (ref - pd.to_datetime(_naive(g["issued_at"]))).dt.days

    # Pozn.: převod textových sloupců na `category` by ušetřil dalších ~8 MB,
    # ale `value_counts()` pak vrací i kategorie s nulovým počtem. To by se
    # muselo hlídat na všech ~40 místech, kde se počítají žebříčky — za tu
    # úsporu to nestojí.
    return g


def build_episodes(stg_raw: pd.DataFrame) -> pd.DataFrame:
    """Staging vrstva jako log epizod: jedna značka → jedno vozidlo → jedno období."""
    e = stg_raw.copy()
    for c in ("reserved_at", "assigned_at", "issued_at", "terminated_at", "stored_at"):
        e[c] = _naive(e[c])

    e = e.sort_values(["plate_id", "reserved_at"]).reset_index(drop=True)
    e["episode_no"] = e.groupby("plate_id").cumcount() + 1
    n = e.groupby("plate_id")["plate_id"].transform("size")
    e["episodes_total"] = n
    e["is_first_episode"] = e["episode_no"] == 1
    e["is_last_episode"] = e["episode_no"] == n

    e["oblast"] = (e["registry_id"] // 100).map(OBLAST_BY_PREFIX).fillna("Neznámá")
    e["vehicle_type"] = [
        sem.classify_vehicle_type(b, m) for b, m in zip(e["vehicle_brand"], e["vehicle_model"])
    ]

    # Doby se počítají v KALENDÁŘNÍCH dnech, ne v rozdílu časových razítek.
    # Zdroj u ukončení eviduje pouze datum (100 % hodnot má čas 00:00:00),
    # zatímco vydání nese plný čas — rozdíl timestampů by u značky vydané
    # a týž den ukončené vycházel jako −1 den. Kalendářní rozdíl tento
    # artefakt odstraní (501 → 124 skutečně nekonzistentních epizod)
    # a odpovídá i tomu, jak dobu čekání počítá dbt v Gold vrstvě.
    res_d, iss_d = e["reserved_at"].dt.normalize(), e["issued_at"].dt.normalize()
    term_d = e["terminated_at"].dt.normalize()
    e["wait_days"] = (iss_d - res_d).dt.days
    e["holding_days"] = (term_d - iss_d).dt.days
    e["holding_days_clean"] = e["holding_days"].where(e["holding_days"].between(0, 4000))
    e["is_open"] = e["issued_at"].notna() & e["terminated_at"].isna()
    e["reached_assigned"] = e["assigned_at"].notna()
    e["reached_issued"] = e["issued_at"].notna()
    e["reached_terminated"] = e["terminated_at"].notna()
    e["reached_stored"] = e["stored_at"].notna()

    # Skutečná pauza mezi vozy: od ukončení na jednom voze po vydání na dalším.
    # (Pole `datum_ulozeni_na_rm` se k tomu nehodí — viz build_gap_note.)
    e["next_issued_at"] = e.groupby("plate_id")["issued_at"].shift(-1)
    e["gap_days"] = (e["next_issued_at"].dt.normalize() - term_d).dt.days
    e["gap_days_clean"] = e["gap_days"].where(e["gap_days"].between(0, 1825))

    e["res_year"] = e["reserved_at"].dt.year.astype("Int16")
    e["res_ym"] = e["reserved_at"].dt.to_period("M").dt.to_timestamp()
    e["iss_ym"] = e["issued_at"].dt.to_period("M").dt.to_timestamp()
    e["term_ym"] = e["terminated_at"].dt.to_period("M").dt.to_timestamp()
    return e.drop(columns=["next_issued_at"])


REGISTRY_START = pd.Timestamp("2016-01-01")


def build_fleet_curve(episodes: pd.DataFrame) -> pd.DataFrame:
    """Skutečný stav aktivního parku v čase: +1 při vydání, −1 při ukončení.

    Registr RZ na přání běží od ledna 2016; několik ojedinělých ukončení nese
    ve zdroji datum z 90. let, což jsou zjevné překlepy. Události se proto
    ořezávají na začátek registru, aby křivka nezačínala prázdnou dekádou.
    """
    iss = episodes.dropna(subset=["issued_at"])[["issued_at"]].rename(columns={"issued_at": "ts"})
    iss["delta"] = 1
    term = episodes.dropna(subset=["terminated_at"])[["terminated_at"]].rename(columns={"terminated_at": "ts"})
    term["delta"] = -1
    iss = iss[iss["ts"] >= REGISTRY_START]
    term = term[term["ts"] >= REGISTRY_START]
    ev = pd.concat([iss, term], ignore_index=True)
    ev["ym"] = ev["ts"].dt.to_period("M").dt.to_timestamp()
    m = ev.groupby("ym", as_index=False)["delta"].sum().sort_values("ym")
    m["active_fleet"] = m["delta"].cumsum()
    issued_m = iss.assign(ym=iss["ts"].dt.to_period("M").dt.to_timestamp()).groupby("ym").size()
    term_m = term.assign(ym=term["ts"].dt.to_period("M").dt.to_timestamp()).groupby("ym").size()
    m["issued"] = m["ym"].map(issued_m).fillna(0).astype(int)
    m["terminated"] = m["ym"].map(term_m).fillna(0).astype(int)
    return m


# Původní sloupce Staging vrstvy — podle nich se hledají úplné duplicity.
STAGING_COLUMNS = ["plate_id", "reserved_at", "assigned_at", "issued_at",
                   "terminated_at", "stored_at", "vehicle_brand", "vehicle_model",
                   "registry_id", "registry_name"]


@dataclass
class LayerInfo:
    """Souhrn jedné vrstvy skladu.

    Surové rámce se v paměti nedrží — na listu kvality z nich potřebujeme
    jen počty a úplnost sloupců, což je pár kilobajtů místo desítek megabajtů.
    """
    key: str
    label: str
    dataset: str
    table: str
    grain: str
    owner: str
    rows: int
    columns: list[str]
    completeness: pd.DataFrame

    @property
    def n_columns(self) -> int:
        return len(self.columns)


def build_layer_info(key: str, df: pd.DataFrame) -> LayerInfo:
    from .metrics import completeness

    cfg = LAYERS[key]
    return LayerInfo(
        key=key, label=cfg["label"], dataset=cfg["dataset"], table=cfg["table"],
        grain=cfg["grain"], owner=cfg["owner"],
        rows=int(len(df)), columns=list(df.columns),
        completeness=completeness(df),
    )


@dataclass
class Dataset:
    gold: pd.DataFrame
    episodes: pd.DataFrame
    fleet: pd.DataFrame
    registries: pd.DataFrame
    layers: dict[str, LayerInfo]
    parse_ok: float
    meta: dict

    @property
    def as_of(self) -> pd.Timestamp:
        return pd.Timestamp(self.gold["reserved_at"].max()).tz_localize(None)

    @property
    def n_derived_columns(self) -> int:
        """Kolik sloupců přidává sémantická vrstva dashboardu nad Gold vrstvou."""
        return len(self.gold.columns) - self.layers["marts"].n_columns


@st.cache_data(show_spinner="Načítám datový model…", ttl=LIVE_TTL_S)
def load_dataset(force_refresh: bool = False) -> Dataset:
    frames, meta = load_raw_layers(force_refresh=force_refresh)
    raw, stg, gold_raw = frames["raw"], frames["staging"], frames["marts"]

    layers = {k: build_layer_info(k, df) for k, df in
              (("raw", raw), ("staging", stg), ("marts", gold_raw))}
    parse_ok = float(stg["reserved_at"].notna().mean())

    gold = build_gold(gold_raw, stg)
    episodes = build_episodes(stg)
    fleet = build_fleet_curve(episodes)
    registries = registry_lookup(stg)

    # Surové rámce dál nedržíme — vše potřebné je v layers a v odvozených vrstvách.
    del raw, stg, gold_raw, frames

    return Dataset(gold=gold, episodes=episodes, fleet=fleet,
                   registries=registries, layers=layers, parse_ok=parse_ok,
                   meta=meta)


# =============================================================================
# Pomocné agregace
# =============================================================================
def month_label(ts) -> str:
    ts = pd.Timestamp(ts)
    return f"{CZ_MONTHS[ts.month - 1]} {ts.year}"


def ts_counts(df: pd.DataFrame, col: str, freq: str = "M") -> pd.DataFrame:
    """Časová řada počtů podle zvoleného timestampu a granularity."""
    s = df[col].dropna()
    if isinstance(s.dtype, pd.DatetimeTZDtype):
        s = s.dt.tz_localize(None)
    per = s.dt.to_period(freq).dt.to_timestamp()
    out = per.value_counts().sort_index().rename("n").reset_index()
    out.columns = ["period", "n"]
    return out


def yoy(df: pd.DataFrame, value: str = "n", period: str = "period") -> pd.DataFrame:
    d = df.copy().sort_values(period)
    d["prev"] = d[value].shift(12)
    d["yoy"] = np.where(d["prev"] > 0, d[value] / d["prev"] - 1, np.nan)
    return d


def top_n(df: pd.DataFrame, col: str, n: int = 12, other: str = "Ostatní") -> pd.DataFrame:
    vc = df[col].value_counts()
    keep = vc.head(n)
    rest = vc.iloc[n:].sum()
    out = keep.rename_axis(col).reset_index(name="n")
    if rest > 0:
        out = pd.concat([out, pd.DataFrame({col: [other], "n": [rest]})], ignore_index=True)
    return out


"""Anonymní měření hledání značek do GA4 přes Measurement Protocol.

Zapne se jen tehdy, když jsou v `st.secrets` klíče `ga4_measurement_id`
a `ga4_api_secret`. Neposílají se žádné cookies ani údaje o zařízení:
client_id je náhodné UUID platné jen pro jednu session Streamlitu.
Odeslání nikdy nesmí shodit aplikaci, chyby se tiše ignorují.
"""
from __future__ import annotations

import logging
import re
import threading
import time
import uuid

import streamlit as st

ENDPOINT = "https://www.google-analytics.com/mp/collect"
TIMEOUT_S = 2.0
_log = logging.getLogger(__name__)


def _config() -> tuple[str, str] | None:
    try:
        mid = str(st.secrets.get("ga4_measurement_id", "") or "")
        secret = str(st.secrets.get("ga4_api_secret", "") or "")
    except Exception:  # noqa: BLE001: secrets.toml nemusí existovat
        return None
    return (mid, secret) if mid and secret else None


def enabled() -> bool:
    return _config() is not None


def _client_id() -> str:
    cid = st.session_state.get("_ga_client_id")
    if not cid:
        cid = f"{uuid.uuid4().int % 10**10}.{int(time.time())}"
        st.session_state["_ga_client_id"] = cid
    return cid


def track_search(term: str, result: str, source: str) -> None:
    """Pošle event `search`; stejnou kombinaci v jedné session jen jednou."""
    cfg = _config()
    if cfg is None:
        return
    term = re.sub(r"[^A-Z0-9]", "", str(term).upper())[:8]
    if not term:
        return
    sent = st.session_state.setdefault("_ga_sent", set())
    key = (term, result, source)
    if key in sent:
        return
    sent.add(key)
    mid, secret = cfg
    payload = {
        "client_id": _client_id(),
        "non_personalized_ads": True,
        "events": [{
            "name": "search",
            "params": {
                "search_term": term,
                "search_result": result,
                "search_source": source,
                "engagement_time_msec": 1,
            },
        }],
    }
    # Odesílá se ve vlákně na pozadí, aby pomalá síť nezdržela vykreslení listu.
    threading.Thread(target=_post, args=(mid, secret, payload), daemon=True).start()


def _post(mid: str, secret: str, payload: dict) -> None:
    try:
        import requests

        requests.post(ENDPOINT, params={"measurement_id": mid, "api_secret": secret},
                      json=payload, timeout=TIMEOUT_S)
    except Exception as exc:  # noqa: BLE001: měření nikdy nesmí shodit aplikaci
        _log.debug("GA4 search event se nepodařilo odeslat: %s", exc)

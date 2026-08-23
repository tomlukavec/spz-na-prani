"""Přístup ke sdílenému datasetu a hlavička listu."""
from __future__ import annotations

import html

import streamlit as st

from .data import Dataset
from .filters import Scope


def ctx() -> tuple[Dataset, Scope]:
    return st.session_state["_ds"], st.session_state["_scope"]


def mode() -> str:
    return st.session_state.get("_mode", "dark")


def page_header(eyebrow: str, title: str, lead: str, scope: Scope | None = None) -> None:
    """Jednotná hlavička listu: nadtitulek, název, perex a aktivní filtry."""
    chips = ""
    if scope is not None and scope.is_filtered:
        chips = (
            '<div class="ph-chips">'
            + " ".join(f'<span class="pill">{html.escape(str(k))}: '
                       f"<b>{html.escape(str(v))}</b></span>"
                       for k, v in scope.active.items())
            + "</div>"
        )
    st.markdown(
        '<div class="page-head">'
        f'<span class="ph-eyebrow">{html.escape(eyebrow)}</span>'
        f"<h1>{html.escape(title)}</h1>"
        f'<p class="ph-lead">{lead}</p>{chips}</div>',
        unsafe_allow_html=True,
    )

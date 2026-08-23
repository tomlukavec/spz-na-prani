"""Tenká vrstva mezi plotly figurami a Streamlitem."""
from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from .theme import PLOTLY_CONFIG


def show(fig: go.Figure, key: str | None = None) -> None:
    st.plotly_chart(fig, width="stretch", config=PLOTLY_CONFIG, key=key, theme=None)


def table_view(df, label: str = "Zobrazit data v tabulce", **kwargs) -> None:
    """Tabulková alternativa ke grafu — identita nikdy nestojí jen na barvě."""
    with st.expander(label):
        st.dataframe(df, width="stretch", hide_index=True, **kwargs)

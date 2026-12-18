"""Stavebnice grafů.

Každá funkce vrací hotovou plotly figuru se sjednocenou anatomií:
tenké značky, zaoblené konce dat, 2px mezera mezi výplněmi, ustupující mřížka,
vrstva hoveru jako výchozí stav a legenda jen tam, kde jsou dvě a více sérií.
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd
import plotly.graph_objects as go

from .theme import C, DIVERGING, FONT_STACK, SEQ_DEEP, SEQ_R, SERIES

CORNER = 6          # zaoblení konce sloupce (px)
GAPLINE = 1.6       # mezera mezi výplněmi, kreslená barvou povrchu
MARKER = 9


def _scale(colors: list[str]) -> list[list]:
    n = len(colors) - 1
    return [[i / n, c] for i, c in enumerate(colors)]


def scale_seq() -> list[list]:
    """Sekvenční rampa aktivního režimu (tmavá → světlá)."""
    return _scale(SEQ_R)


def scale_div() -> list[list]:
    """Divergentní pár aktivního režimu s neutrálním středem."""
    return _scale(DIVERGING)


def apply_height(fig: go.Figure, h: int) -> go.Figure:
    fig.update_layout(height=h)
    return fig


# =============================================================================
# Časové řady
# =============================================================================
def line_ts(
    df: pd.DataFrame,
    x: str,
    y: str,
    title: str = "",
    color: str | None = None,
    fill: bool = True,
    rolling: int | None = None,
    rolling_label: str = "klouzavý průměr 12 M",
    y_title: str = "",
    hover_fmt: str = "%{y:,.0f}",
    height: int = 320,
    end_label: bool = True,
) -> go.Figure:
    """Jedna série v čase + volitelný klouzavý průměr. Křížový hover je výchozí."""
    color = color or SERIES[0]
    d = df.sort_values(x)
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=d[x], y=d[y], mode="lines", name=y_title or y,
            line=dict(color=color, width=2.4, shape="linear"),
            fill="tozeroy" if fill else None,
            fillgradient=_fade(color, 0.30) if fill else None,
            hovertemplate=f"<b>%{{x|%m/%Y}}</b><br>{hover_fmt}<extra></extra>",
        )
    )
    if rolling and len(d) > rolling:
        roll = d[y].rolling(rolling, min_periods=max(2, rolling // 2)).mean()
        fig.add_trace(
            go.Scatter(
                x=d[x], y=roll, mode="lines", name=rolling_label,
                line=dict(color=C["ink_2"], width=2, dash="dot"),
                hovertemplate=f"{rolling_label}: %{{y:,.0f}}<extra></extra>",
            )
        )
    if end_label and len(d):
        last = d.iloc[-1]
        fig.add_trace(go.Scatter(
            x=[last[x]], y=[last[y]], mode="markers", showlegend=False, hoverinfo="skip",
            marker=dict(size=9, color=color, line=dict(color=C["surface"], width=2.5)),
        ))
        fig.add_annotation(
            x=last[x], y=last[y], text=f"<b>{last[y]:,.0f}</b>".replace(",", " "),
            showarrow=False, xanchor="left", xshift=8, font=dict(color=C["ink"], size=12),
        )
    fig.update_layout(
        title=title, height=height, hovermode="x unified",
        showlegend=bool(rolling),
        yaxis=dict(title=y_title, rangemode="tozero"),
        xaxis=dict(showspikes=True, spikemode="across", spikethickness=1,
                   spikecolor=C["axis"], spikedash="solid"),
        margin=dict(l=8, r=58 if end_label else 12, t=64 if title else 34, b=8),
    )
    return fig


def multi_line(
    df: pd.DataFrame, x: str, y: str, series: str,
    title: str = "", y_title: str = "", height: int = 340,
    color_map: dict[str, str] | None = None,
) -> go.Figure:
    fig = go.Figure()
    names = list(df[series].dropna().unique())
    for i, name in enumerate(names):
        sub = df[df[series] == name].sort_values(x)
        col = (color_map or {}).get(name, SERIES[i % len(SERIES)])
        fig.add_trace(
            go.Scatter(
                x=sub[x], y=sub[y], name=str(name), mode="lines",
                line=dict(color=col, width=2),
                hovertemplate=f"<b>{name}</b><br>%{{y:,.0f}}<extra></extra>",
            )
        )
    fig.update_layout(
        title=title, height=height, hovermode="x unified",
        showlegend=len(names) > 1, yaxis=dict(title=y_title, rangemode="tozero"),
        xaxis=dict(showspikes=True, spikemode="across", spikethickness=1, spikecolor=C["axis"]),
    )
    return fig


def stacked_area(
    df: pd.DataFrame, x: str, y: str, series: str,
    title: str = "", height: int = 340, normalize: bool = False,
    color_map: dict[str, str] | None = None, order: list[str] | None = None,
) -> go.Figure:
    names = order or list(df[series].dropna().unique())
    fig = go.Figure()
    for i, name in enumerate(names):
        sub = df[df[series] == name].sort_values(x)
        col = (color_map or {}).get(name, SERIES[i % len(SERIES)])
        fig.add_trace(
            go.Scatter(
                x=sub[x], y=sub[y], name=str(name), mode="lines",
                line=dict(color=C["surface"], width=GAPLINE),
                stackgroup="one", groupnorm="percent" if normalize else None,
                fillcolor=col,
                hovertemplate=f"<b>{name}</b><br>%{{y:,.0f}}"
                              f"{'%' if normalize else ''}<extra></extra>",
            )
        )
    fig.update_layout(
        title=title, height=height, hovermode="x unified", showlegend=len(names) > 1,
        yaxis=dict(title="podíl (%)" if normalize else "", ticksuffix="%" if normalize else ""),
    )
    return fig


# =============================================================================
# Sloupce
# =============================================================================
def bar_h(
    df: pd.DataFrame, y: str, x: str, title: str = "", color: str | None = None,
    height: int | None = None, value_fmt: str = ",.0f", show_values: bool = True,
    color_values: pd.Series | None = None, colorbar_title: str = "",
    x_title: str = "",
) -> go.Figure:
    color = color or SERIES[0]
    d = df.iloc[::-1]
    marker = dict(cornerradius=CORNER)
    if color_values is not None:
        marker.update(
            color=color_values.iloc[::-1], colorscale=scale_seq(),
            colorbar=dict(title=dict(text=colorbar_title, side="right")),
        )
    else:
        marker.update(color=color)
    if not show_values:
        text = None
    elif value_fmt.endswith("%"):
        text = [f"{v:.0%}" for v in d[x]]
    else:
        text = [f"{v:,.0f}".replace(",", " ") for v in d[x]]
    fig = go.Figure(
        go.Bar(
            y=d[y].astype(str), x=d[x], orientation="h", marker=marker,
            text=text, textposition="outside", cliponaxis=False,
            textfont=dict(color=C["ink_2"], size=11),
            hovertemplate=f"<b>%{{y}}</b><br>%{{x:{value_fmt}}}<extra></extra>",
        )
    )
    h = height or max(220, 26 * len(d) + 70)
    fig.update_layout(
        title=title, height=h, bargap=0.32,
        xaxis=dict(title=x_title, showgrid=True),
        yaxis=dict(showgrid=False, autorange=True),
        margin=dict(l=8, r=54, t=64 if title else 14, b=8),
    )
    return fig


def bar_v(
    df: pd.DataFrame, x: str, y: str, title: str = "", color: str | None = None,
    height: int = 300, y_title: str = "", show_values: bool = False,
    color_values: pd.Series | None = None, categoryorder: str | None = None,
    hover_suffix: str = "",
) -> go.Figure:
    color = color or SERIES[0]
    marker = dict(cornerradius=CORNER)
    if color_values is not None:
        marker.update(color=color_values, colorscale=scale_seq(), showscale=False)
    else:
        marker.update(color=color)
    fig = go.Figure(
        go.Bar(
            x=df[x], y=df[y], marker=marker,
            text=[f"{v:,.0f}".replace(",", " ") for v in df[y]] if show_values else None,
            textposition="outside", cliponaxis=False,
            textfont=dict(color=C["ink_2"], size=11),
            hovertemplate=f"<b>%{{x}}</b><br>%{{y:,.0f}}{hover_suffix}<extra></extra>",
        )
    )
    fig.update_layout(
        title=title, height=height, bargap=0.28,
        yaxis=dict(title=y_title, rangemode="tozero"),
        xaxis=dict(categoryorder=categoryorder) if categoryorder else {},
    )
    return fig


def bar_diverging(
    df: pd.DataFrame, x: str, y: str, title: str = "", height: int = 300,
    y_title: str = "", pos_color: str | None = None, neg_color: str | None = None,
    tickformat: str = ".0%",
) -> go.Figure:
    pos_color = pos_color or SERIES[2]
    neg_color = neg_color or SERIES[7]
    colors = [pos_color if v >= 0 else neg_color for v in df[y]]
    fig = go.Figure(
        go.Bar(
            x=df[x], y=df[y], marker=dict(color=colors, cornerradius=CORNER),
            hovertemplate=f"<b>%{{x}}</b><br>%{{y:{tickformat}}}<extra></extra>",
        )
    )
    fig.add_hline(y=0, line=dict(color=C["axis"], width=1))
    fig.update_layout(title=title, height=height, bargap=0.3,
                      yaxis=dict(title=y_title, tickformat=tickformat))
    return fig


def stacked_bar(
    df: pd.DataFrame, x: str, series_cols: list[str], title: str = "",
    height: int = 340, normalize: bool = False, horizontal: bool = False,
    color_map: dict[str, str] | None = None, y_title: str = "",
) -> go.Figure:
    d = df.copy()
    if normalize:
        tot = d[series_cols].sum(axis=1).replace(0, np.nan)
        for c in series_cols:
            d[c] = d[c] / tot * 100
    fig = go.Figure()
    for i, c in enumerate(series_cols):
        col = (color_map or {}).get(c, SERIES[i % len(SERIES)])
        common = dict(
            name=str(c),
            marker=dict(color=col, line=dict(color=C["surface"], width=GAPLINE), cornerradius=CORNER),
            hovertemplate=f"<b>{c}</b><br>%{{value:,.1f}}{'%' if normalize else ''}<extra></extra>",
        )
        if horizontal:
            fig.add_trace(go.Bar(y=d[x].astype(str), x=d[c], orientation="h", **common))
        else:
            fig.add_trace(go.Bar(x=d[x].astype(str), y=d[c], **common))
    fig.update_layout(
        title=title, height=height, barmode="stack", bargap=0.3,
        showlegend=len(series_cols) > 1,
    )
    if normalize:
        (fig.update_xaxes if horizontal else fig.update_yaxes)(ticksuffix="%", range=[0, 100])
    (fig.update_yaxes if horizontal else fig.update_yaxes)(title=y_title)
    return fig


def grouped_bar(
    df: pd.DataFrame, x: str, series_cols: list[str], title: str = "",
    height: int = 320, y_title: str = "", color_map: dict[str, str] | None = None,
) -> go.Figure:
    fig = go.Figure()
    for i, c in enumerate(series_cols):
        col = (color_map or {}).get(c, SERIES[i % len(SERIES)])
        fig.add_trace(
            go.Bar(
                x=df[x].astype(str), y=df[c], name=str(c),
                marker=dict(color=col, cornerradius=CORNER),
                hovertemplate=f"<b>%{{x}}</b> · {c}<br>%{{y:,.0f}}<extra></extra>",
            )
        )
    fig.update_layout(title=title, height=height, barmode="group", bargap=0.28,
                      bargroupgap=0.08, showlegend=len(series_cols) > 1,
                      yaxis=dict(title=y_title, rangemode="tozero"))
    return fig


# =============================================================================
# Rozdělení a matice
# =============================================================================
def heatmap(
    matrix: pd.DataFrame, title: str = "", height: int = 380,
    colorscale=None, zmid: float | None = None, hover_label: str = "hodnota",
    text_fmt: str | None = None, colorbar_title: str = "", reverse_y: bool = False,
) -> go.Figure:
    z = matrix.values.astype(float)
    text = None
    if text_fmt:
        # Prázdné buňky (např. kohorta, která ještě nemohla dožít) zůstanou bez textu,
        # Plotly by jinak vypsal „NaN“. Desetinná místa se berou z formátu "%{text:.1f}".
        m = re.search(r"\.(\d+)f", text_fmt)
        dec = int(m.group(1)) if m else 0
        text = [["" if np.isnan(v) else f"{v:.{dec}f}".replace(".", ",") for v in row] for row in z]
    zmin = zmax = None
    if zmid is not None and np.isfinite(z).any():
        # Index se středem v 1,0 nemá smysl kreslit do záporu: stupnice jde od
        # nejmenší skutečné hodnoty a divergentní rampa se zlomí přesně v zmid.
        zmin = min(float(np.nanmin(z)), zmid)
        zmax = max(float(np.nanmax(z)), zmid + 1e-9)
        colorscale = _div_around(zmid, zmin, zmax)
        zmid = None
    xs = [str(c) for c in matrix.columns]
    # Dlouhé popisky sloupců by se nahoře srazily s titulkem, dáme je dolů.
    x_side = "top" if max((len(c) for c in xs), default=0) <= 6 else "bottom"
    fig = go.Figure(
        go.Heatmap(
            z=z, x=xs, y=[str(i) for i in matrix.index],
            colorscale=colorscale or scale_seq(), zmid=zmid, zmin=zmin, zmax=zmax,
            xgap=3, ygap=3, hoverongaps=False,
            text=text, texttemplate="%{text}" if text_fmt else None,
            textfont=dict(size=10),
            hovertemplate=f"<b>%{{y}}</b> · %{{x}}<br>{hover_label}: %{{z:,.2f}}<extra></extra>",
            colorbar=dict(title=dict(text=colorbar_title, side="right"),
                          outlinewidth=0, thickness=10, len=0.8,
                          tickfont=dict(size=10, color=C["ink_muted"])),
        )
    )
    fig.update_layout(title=title, height=height,
                      xaxis=dict(showgrid=False, side=x_side, ticks=""),
                      yaxis=dict(showgrid=False, autorange="reversed" if reverse_y else True))
    return fig


def histogram(
    values: pd.Series, title: str = "", nbins: int = 40, color: str | None = None,
    height: int = 300, x_title: str = "", median_line: bool = True,
) -> go.Figure:
    color = color or SERIES[0]
    v = pd.to_numeric(values, errors="coerce").dropna()
    fig = go.Figure(
        go.Histogram(
            x=v, nbinsx=nbins, marker=dict(color=color, cornerradius=3),
            hovertemplate=f"{x_title or 'hodnota'}: %{{x}}<br>počet: %{{y:,.0f}}<extra></extra>",
        )
    )
    if median_line and len(v):
        med = float(v.median())
        fig.add_vline(
            x=med, line=dict(color=C["ink_2"], width=2, dash="dot"),
            annotation_text=f"medián {med:,.0f}".replace(",", " "),
            annotation_position="top right",
            annotation_font=dict(color=C["ink"], size=11),
        )
    fig.update_layout(title=title, height=height, bargap=0.06,
                      xaxis=dict(title=x_title), yaxis=dict(title="počet značek"))
    return fig


def box_by(
    df: pd.DataFrame, x: str, y: str, title: str = "", height: int = 340,
    color: str | None = None, y_title: str = "",
) -> go.Figure:
    color = color or SERIES[0]
    fig = go.Figure()
    for cat in df[x].dropna().unique():
        fig.add_trace(
            go.Box(
                y=df.loc[df[x] == cat, y], name=str(cat), boxpoints=False,
                marker=dict(color=color), line=dict(color=color, width=1.6),
                fillcolor=_alpha(color, 0.22), whiskerwidth=0.4,
            )
        )
    fig.update_layout(title=title, height=height, showlegend=False,
                      yaxis=dict(title=y_title))
    return fig


def treemap(
    labels: list[str], parents: list[str], values: list[float],
    title: str = "", height: int = 400, colors: list[str] | None = None,
    hover_unit: str = "značek",
) -> go.Figure:
    fig = go.Figure(
        go.Treemap(
            labels=labels, parents=parents, values=values, branchvalues="total",
            marker=dict(colors=colors, line=dict(color=C["surface"], width=2), cornerradius=6),
            textinfo="label+value+percent root",
            textfont=dict(size=12, color="#ffffff", family=FONT_STACK),
            hovertemplate=f"<b>%{{label}}</b><br>%{{value:,.0f}} {hover_unit}"
                          "<br>%{percentRoot:.1%} z celku<extra></extra>",
            pathbar=dict(visible=False),
            tiling=dict(pad=2),
        )
    )
    fig.update_layout(title=title, height=height, margin=dict(l=0, r=0, t=56 if title else 4, b=0))
    return fig


def seq_colors(values, ramp: list[str] | None = None) -> list[str]:
    """Odstíny jedné sekvenční rampy podle velikosti hodnoty.

    Pro plochy, kde se potkávají všechny dvojice naráz (treemapa, choropleth),
    je bezpečnější magnitudu kódovat jednou rampou než osmi kategoriemi.
    Největší hodnota dostane nejtmavší krok. Protože jde o plochy s bílým
    popiskem uvnitř, rampa začíná až u kroků, kde text drží kontrast.
    """
    ramp = ramp or SEQ_DEEP
    v = np.asarray(values, dtype=float)
    if len(v) == 0:
        return []
    rank = np.argsort(np.argsort(v))           # 0 = nejmenší hodnota
    idx = (rank / max(len(v) - 1, 1) * (len(ramp) - 1)).round().astype(int)
    return [ramp[i] for i in idx]


def donut(
    labels: list[str], values: list[float], title: str = "", height: int = 300,
    colors: list[str] | None = None, center_text: str = "", center_sub: str = "",
) -> go.Figure:
    fig = go.Figure(
        go.Pie(
            labels=labels, values=values, hole=0.66, sort=False, direction="clockwise",
            marker=dict(colors=colors or SERIES[: len(labels)],
                        line=dict(color=C["surface"], width=2)),
            textinfo="none",
            hovertemplate="<b>%{label}</b><br>%{value:,.0f} · %{percent}<extra></extra>",
        )
    )
    if center_text:
        fig.add_annotation(text=f"<b>{center_text}</b>", showarrow=False,
                           font=dict(size=24, color=C["ink"]), y=0.54)
    if center_sub:
        fig.add_annotation(text=center_sub, showarrow=False,
                           font=dict(size=11, color=C["ink_muted"]), y=0.40)
    fig.update_layout(title=title, height=height, showlegend=True,
                      legend=dict(orientation="v", x=1.0, y=0.5, yanchor="middle"),
                      margin=dict(l=4, r=4, t=56 if title else 8, b=4))
    return fig


def funnel(stages: list[str], values: list[float], title: str = "",
           height: int = 320, colors: list[str] | None = None) -> go.Figure:
    # Ordinální rampa: krok nejblíže povrchu musí zůstat čitelný (min. 2:1).
    default = ["#3987e5", "#2f76ca", "#256abf", "#1c5cab", "#184f95"]
    fig = go.Figure(
        go.Funnel(
            y=stages, x=values, orientation="h",
            marker=dict(color=(colors or default)[: len(stages)],
                        line=dict(color=C["surface"], width=2)),
            connector=dict(fillcolor=_alpha(SERIES[0], 0.14),
                           line=dict(color=C["axis"], width=1, dash="dot")),
            # Explicitní český formát: bez něj Plotly zkracuje na „91.026k“.
            text=[f"{v:,.0f}".replace(",", "\u202f")
                  + f"<br>{(v / values[0] * 100 if values and values[0] else 0):.0f}\u202f%"
                  for v in values],
            texttemplate="%{text}",
            textfont=dict(color="#ffffff", size=12),
            hovertemplate="<b>%{y}</b><br>%{x:,.0f} · %{percentInitial:.1%} z rezervací<extra></extra>",
        )
    )
    fig.update_layout(title=title, height=height,
                      yaxis=dict(showgrid=False), xaxis=dict(showgrid=False, visible=False),
                      margin=dict(l=8, r=8, t=56 if title else 8, b=8))
    return fig


def scatter_quadrant(
    df: pd.DataFrame, x: str, y: str, size: str, label: str,
    title: str = "", height: int = 460, x_title: str = "", y_title: str = "",
    color_values: pd.Series | None = None, colorbar_title: str = "",
    annotate_top: int = 8, log_x: bool = False,
) -> go.Figure:
    smax = float(df[size].max()) or 1.0
    marker = dict(
        size=np.sqrt(df[size] / smax) * 34 + MARKER,
        line=dict(color=C["surface"], width=2),
        opacity=0.92,
    )
    if color_values is not None:
        marker.update(color=color_values, colorscale=scale_seq(),
                      colorbar=dict(title=dict(text=colorbar_title, side="right"),
                                    outlinewidth=0, thickness=10, len=0.7))
    else:
        marker.update(color=SERIES[0])
    fig = go.Figure(
        go.Scatter(
            x=df[x], y=df[y], mode="markers", marker=marker, text=df[label],
            hovertemplate=f"<b>%{{text}}</b><br>{x_title}: %{{x:,.0f}}"
                          f"<br>{y_title}: %{{y:,.1f}}<extra></extra>",
        )
    )
    fig.add_hline(y=float(df[y].median()), line=dict(color=C["axis"], width=1, dash="dot"))
    # Na logaritmické ose se poloha tvaru zadává v log10 souřadnici.
    xmed = float(df[x].median())
    fig.add_vline(x=np.log10(xmed) if log_x else xmed,
                  line=dict(color=C["axis"], width=1, dash="dot"))
    top = df.nlargest(annotate_top, size)
    same_y: dict[float, int] = {}
    for _, r in top.sort_values(x).iterrows():
        # Popisky na stejné výšce se střídají nad a pod bublinou, ať se nepřekrývají.
        k = round(float(r[y]), 1)
        n = same_y.get(k, 0)
        same_y[k] = n + 1
        # Na logaritmické ose se i poloha popisku zadává v log10.
        fig.add_annotation(x=np.log10(r[x]) if log_x else r[x], y=r[y], text=str(r[label]),
                           showarrow=False, yshift=18 if n % 2 == 0 else -18,
                           font=dict(size=10.5, color=C["ink_2"]))
    fig.update_layout(title=title, height=height,
                      xaxis=dict(title=x_title, type="log" if log_x else "linear",
                                 dtick=1 if log_x else None),
                      yaxis=dict(title=y_title))
    return fig


def sankey(
    labels: list[str], source: list[int], target: list[int], value: list[float],
    node_colors: list[str] | None = None, title: str = "", height: int = 480,
) -> go.Figure:
    fig = go.Figure(
        go.Sankey(
            arrangement="snap",
            node=dict(
                label=labels, pad=16, thickness=14,
                color=node_colors or [SERIES[0]] * len(labels),
                line=dict(color=C["surface"], width=1),
            ),
            link=dict(
                source=source, target=target, value=value,
                color="rgba(57,135,229,0.22)",
                hovertemplate="%{source.label} → %{target.label}<br>"
                              "<b>%{value:,.0f}</b> značek<extra></extra>",
            ),
            textfont=dict(color=C["ink_2"], size=11),
        )
    )
    fig.update_layout(title=title, height=height, margin=dict(l=4, r=4, t=56, b=4))
    return fig


def step_curve(
    df: pd.DataFrame, x: str, y: str, title: str = "", height: int = 340,
    color: str | None = None, y_title: str = "", x_title: str = "",
    yformat: str = ".0%", reference: dict | None = None,
) -> go.Figure:
    color = color or SERIES[0]
    fig = go.Figure(
        go.Scatter(
            x=df[x], y=df[y], mode="lines", line=dict(color=color, width=2.4, shape="hv"),
            fill="tozeroy", fillgradient=_fade(color, 0.28),
            hovertemplate=f"{x_title}: %{{x:,.0f}}<br>{y_title}: %{{y:{yformat}}}<extra></extra>",
        )
    )
    if reference:
        for label, (xv, yv) in reference.items():
            fig.add_annotation(x=xv, y=yv, text=label, showarrow=True, arrowhead=0,
                               arrowcolor=C["axis"], ax=28, ay=-26,
                               font=dict(size=11, color=C["ink_2"]))
    fig.update_layout(title=title, height=height,
                      xaxis=dict(title=x_title),
                      yaxis=dict(title=y_title, tickformat=yformat, rangemode="tozero"))
    return fig


def bullet_row(
    df: pd.DataFrame, label: str, value: str, target: str,
    title: str = "", height: int | None = None, target_label: str = "celkový průměr",
) -> go.Figure:
    """Vodorovné porovnání hodnoty vůči referenci (tenká značka + ryska)."""
    d = df.iloc[::-1]
    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=d[label].astype(str), x=d[value], orientation="h",
            marker=dict(color=SERIES[0], cornerradius=CORNER),
            hovertemplate="<b>%{y}</b><br>%{x:,.1f}<extra></extra>", name="hodnota",
        )
    )
    fig.add_trace(
        go.Scatter(
            y=d[label].astype(str), x=d[target], mode="markers",
            marker=dict(symbol="line-ns", size=18, line=dict(color=C["ink"], width=2)),
            name=target_label, hovertemplate=f"{target_label}: %{{x:,.1f}}<extra></extra>",
        )
    )
    fig.update_layout(title=title, height=height or max(200, 26 * len(d) + 70),
                      bargap=0.35, showlegend=True,
                      xaxis=dict(showgrid=True), yaxis=dict(showgrid=False))
    return fig


# =============================================================================
# Pomocné
# =============================================================================
def _div_around(mid: float, lo: float, hi: float) -> list[list]:
    """Divergentní rampa, jejíž neutrální střed leží na hodnotě `mid` v rozsahu lo..hi."""
    pos = (mid - lo) / (hi - lo) if hi > lo else 0.5
    k = len(DIVERGING) // 2
    left, right = DIVERGING[: k + 1], DIVERGING[k:]
    scale = [[pos * i / k, c] for i, c in enumerate(left)]
    scale += [[pos + (1 - pos) * i / k, c] for i, c in enumerate(right)][1:]
    if pos <= 0:                      # vše nad středem: jen pravá půlka
        scale = [[i / k, c] for i, c in enumerate(right)]
    return scale


def _fade(hex_color: str, a: float) -> dict:
    """Svislý přechod pod křivkou: u osy průhledný, u čáry s krytím `a`."""
    return dict(type="vertical", colorscale=[[0, _alpha(hex_color, 0.0)], [1, _alpha(hex_color, a)]])


def _alpha(hex_color: str, a: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{a})"


def empty_state(msg: str = "Pro zvolené filtry nejsou k dispozici žádná data.") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font=dict(color=C["ink_muted"], size=13))
    fig.update_layout(height=220, xaxis=dict(visible=False), yaxis=dict(visible=False))
    return fig

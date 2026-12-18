"""Vizuální systém dashboardu: paleta, Plotly šablona a CSS.

Aplikace umí světlý i tmavý režim. Nejde o mechanické převrácení barev —
každý režim má vlastní, samostatně validovanou sadu odstínů:

* kategoriální paleta má osm pevných slotů, které se **nikdy necyklují**,
* obě sady prošly kontrolou barvosleposti (nejhorší sousední dvojice
  ΔE 8,4 tmavá / 9,1 světlá v OKLab ×100, práh 8),
* kontrast vůči povrchu je ≥ 3:1 v tmavém režimu; ve světlém tři odstíny
  (akvamarín, žlutá, magenta) leží pod 3:1 — proto u nich grafy vždy nesou
  přímé popisky nebo tabulkovou alternativu.

Režim se přepíná funkcí :func:`activate`. Aby přepnutí zabralo i v modulech,
které si barvy naimportovaly při startu, mění se obsah sdílených kontejnerů
(`SERIES`, `STATUS`, `C`, …) na místě, nikoli jejich navázání.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import plotly.graph_objects as go
import plotly.io as pio

FONT_STACK = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif'
MONO_STACK = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"


# =============================================================================
# Definice režimů
# =============================================================================
@dataclass(frozen=True)
class Palette:
    mode: str
    plane: str              # podklad stránky
    surface: str            # povrch karty a grafu
    surface_raised: str     # zvýšená plocha (hover, tooltip)
    ink: str                # hlavní text
    ink_2: str              # sekundární text
    ink_muted: str          # popisky os, poznámky
    grid: str               # vlasová mřížka
    axis: str               # základní osa
    hairline: str           # obrys karty
    shadow: str
    neutral: str            # kategorie „Ostatní“
    series: list[str] = field(default_factory=list)
    seq: list[str] = field(default_factory=list)       # tmavá → světlá
    diverging: list[str] = field(default_factory=list)


# Povrchy a text tmavého režimu ladí k webu (noční #121211, měsíční #f7f7f5);
# kategoriální, sekvenční i divergentní paleta zůstávají validované beze změny.
DARK = Palette(
    mode="dark",
    plane="#121211",
    surface="#181817",
    surface_raised="#20201f",
    ink="#f7f7f5",
    ink_2="#cbcbc8",
    ink_muted="#9e9e9c",
    grid="#272725",
    axis="#363634",
    hairline="rgba(255,255,255,0.09)",
    shadow="0 1px 2px rgba(0,0,0,0.4)",
    neutral="#4a4c53",
    series=["#3987e5", "#d95926", "#199e70", "#c98500",
            "#d55181", "#008300", "#9085e9", "#e66767"],
    seq=["#0d366b", "#184f95", "#256abf", "#3987e5", "#5598e7", "#86b6ef", "#cde2fb"],
    diverging=["#0d366b", "#256abf", "#5598e7", "#383835", "#e57d54", "#d03b3b", "#7d1f1f"],
)

LIGHT = Palette(
    mode="light",
    plane="#f4f4f1",
    surface="#ffffff",
    surface_raised="#f7f7f4",
    ink="#0b0b0b",
    ink_2="#52514e",
    ink_muted="#7c7a74",
    grid="#e7e6e1",
    axis="#c3c2b7",
    hairline="rgba(11,11,11,0.12)",
    shadow="0 1px 2px rgba(11,11,11,0.06)",
    neutral="#b6b5ae",
    series=["#2a78d6", "#eb6834", "#1baf7a", "#eda100",
            "#e87ba4", "#008300", "#4a3aa7", "#e34948"],
    seq=["#0d366b", "#184f95", "#256abf", "#3987e5", "#5598e7", "#86b6ef", "#cde2fb"],
    diverging=["#0d366b", "#256abf", "#5598e7", "#d9d8d3", "#e57d54", "#d03b3b", "#7d1f1f"],
)

PALETTES = {"dark": DARK, "light": LIGHT}

# Stavová paleta je pevná — nikdy se nepoužívá jako „další série“
# a vždy chodí spolu s ikonou a popiskem, nikdy jen barvou.
STATUS_DARK = {"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"}
STATUS_LIGHT = {"good": "#0a8a0a", "warning": "#b57a00", "serious": "#c9603a", "critical": "#c62f2f"}


# =============================================================================
# Sdílené kontejnery — mění se na místě, aby přepnutí režimu prošlo
# i do modulů, které si je naimportovaly při startu.
# =============================================================================
SERIES: list[str] = list(DARK.series)
SEQ: list[str] = list(DARK.seq)
# Kroky rampy, na kterých bílý popisek drží kontrast alespoň 4,4:1 —
# pro plochy s textem uvnitř (treemapa, dlaždice).
SEQ_DEEP: list[str] = ["#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281", "#0d366b"]
SEQ_R: list[str] = list(reversed(DARK.seq))
DIVERGING: list[str] = list(DARK.diverging)
STATUS: dict[str, str] = dict(STATUS_DARK)
STATUS_COLORS: dict[str, str] = {}
C: dict[str, str] = {}

_active: Palette = DARK


def palette() -> Palette:
    return _active


def mode() -> str:
    return _active.mode


def activate(name: str) -> Palette:
    """Přepne aktivní režim a přeregistruje Plotly šablonu."""
    global _active
    p = PALETTES.get(name, DARK)
    _active = p

    SERIES[:] = p.series
    SEQ[:] = p.seq
    SEQ_R[:] = list(reversed(p.seq))
    DIVERGING[:] = p.diverging
    STATUS.clear()
    STATUS.update(STATUS_DARK if p.mode == "dark" else STATUS_LIGHT)

    STATUS_COLORS.clear()
    STATUS_COLORS.update({
        "Aktivní na voze": p.series[2],
        "Pouze rezervovaná": p.series[3],
        "Zrušená / vrácená": p.series[7],
        "Neznámý stav": p.ink_muted,
    })

    C.clear()
    C.update({
        "plane": p.plane, "surface": p.surface, "surface_raised": p.surface_raised,
        "ink": p.ink, "ink_2": p.ink_2, "ink_muted": p.ink_muted,
        "grid": p.grid, "axis": p.axis, "hairline": p.hairline,
        "neutral": p.neutral, "shadow": p.shadow,
    })

    pio.templates["spz"] = _template(p)
    pio.templates.default = "spz"
    return p


def _template(p: Palette) -> go.layout.Template:
    tpl = go.layout.Template()
    tpl.layout = go.Layout(
        colorway=p.series,
        # Česká čísla: desetinná čárka, tisíce oddělené mezerou (54 392; 13,5 %).
        separators=", ",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=FONT_STACK, size=13, color=p.ink_2),
        # Titulek se kotví ke kontejneru, legenda k ploše grafu — jinak by se
        # u grafů s legendou nahoře oba texty překrývaly.
        title=dict(font=dict(size=15, color=p.ink, family=FONT_STACK),
                   x=0, xanchor="left", y=1.0, yref="container", yanchor="top",
                   pad=dict(t=6, b=10)),
        margin=dict(l=8, r=8, t=64, b=8),
        hoverlabel=dict(bgcolor=p.surface_raised, bordercolor=p.hairline,
                        font=dict(family=FONT_STACK, size=12, color=p.ink), align="left"),
        hovermode="closest",
        legend=dict(orientation="h", yanchor="bottom", y=1.015, xanchor="left", x=0,
                    font=dict(size=12, color=p.ink_2), bgcolor="rgba(0,0,0,0)",
                    itemsizing="constant", title=dict(text="")),
        # exponentformat="none": osy ukazují „40 000“, ne anglické „40k“.
        xaxis=dict(gridcolor=p.grid, gridwidth=1, zeroline=False, exponentformat="none",
                   linecolor=p.axis, linewidth=1, ticks="outside", ticklen=4,
                   tickcolor="rgba(0,0,0,0)", tickfont=dict(size=11, color=p.ink_muted),
                   title=dict(font=dict(size=12, color=p.ink_muted)), automargin=True),
        yaxis=dict(gridcolor=p.grid, gridwidth=1, zeroline=False, exponentformat="none",
                   linecolor="rgba(0,0,0,0)", ticks="",
                   tickfont=dict(size=11, color=p.ink_muted),
                   title=dict(font=dict(size=12, color=p.ink_muted)), automargin=True),
        coloraxis=dict(colorbar=dict(outlinewidth=0, thickness=10, len=0.75,
                                     ticks="outside", ticklen=3,
                                     tickfont=dict(size=10, color=p.ink_muted),
                                     title=dict(font=dict(size=11, color=p.ink_muted)))),
    )
    tpl.data.bar = [go.Bar(marker=dict(line=dict(width=0)))]
    tpl.data.scatter = [go.Scatter(line=dict(width=2))]
    return tpl


PLOTLY_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": [
        "select2d", "lasso2d", "autoScale2d", "toggleSpikelines",
        "hoverCompareCartesian", "hoverClosestCartesian",
    ],
    "toImageButtonOptions": {"format": "png", "scale": 2},
}


# =============================================================================
# CSS
# =============================================================================
def css() -> str:
    p = _active
    st = STATUS
    dark = p.mode == "dark"
    track = "rgba(255,255,255,0.07)" if dark else "rgba(11,11,11,0.07)"
    row_line = "rgba(255,255,255,0.05)" if dark else "rgba(11,11,11,0.05)"
    accent_wash = "rgba(57,135,229,0.09)" if dark else "rgba(42,120,214,0.07)"
    warn_wash = "rgba(250,178,25,0.09)" if dark else "rgba(181,122,0,0.08)"
    up_wash = "rgba(12,163,12,0.14)" if dark else "rgba(10,138,10,0.11)"
    down_wash = "rgba(208,59,59,0.15)" if dark else "rgba(198,47,47,0.10)"
    flat_wash = "rgba(255,255,255,0.07)" if dark else "rgba(11,11,11,0.06)"
    sidebar_bg = "#0d0d0c" if dark else "#efefeb"
    hero_wash = ("linear-gradient(115deg, rgba(57,135,229,0.20), rgba(255,63,164,0.06) 58%, "
                 "rgba(18,18,17,0) 82%)"
                 if dark else
                 "linear-gradient(115deg, rgba(42,120,214,0.10), rgba(42,120,214,0.01) 62%)")

    return f"""
<style>
:root {{
  --plane: {p.plane};
  --surface: {p.surface};
  --surface-raised: {p.surface_raised};
  --ink: {p.ink};
  --ink-2: {p.ink_2};
  --ink-muted: {p.ink_muted};
  --hairline: {p.hairline};
  --accent: {p.series[0]};
  --good: {st['good']};
  --critical: {st['critical']};
  --warning: {st['warning']};
  --track: {track};
  --radius: 14px;
}}

.stApp {{ background: var(--plane); }}
html, body, [class*="css"] {{ font-family: {FONT_STACK}; }}

/* --- Plocha a rytmus ---------------------------------------------------- */
.block-container {{ padding-top: 1.4rem; padding-bottom: 5rem; max-width: 1420px; }}
section[data-testid="stSidebar"] {{
  background: {sidebar_bg}; border-right: 1px solid var(--hairline);
}}
section[data-testid="stSidebar"] .block-container {{ padding-top: 0.9rem; }}
section[data-testid="stSidebar"] hr {{ margin: 0.7rem 0; }}

/* --- Typografie --------------------------------------------------------- */
h1, h2, h3, h4 {{ color: var(--ink); letter-spacing: -0.024em; }}
p, li, label, .stMarkdown {{ color: var(--ink-2); }}

/* --- Hero na úvodním listu ---------------------------------------------- */
.hero {{
  background: {hero_wash};
  border: 1px solid var(--hairline);
  border-radius: 18px;
  padding: 2.1rem 2.3rem 1.9rem;
  margin-bottom: 1.6rem;
}}
.hero .h-eyebrow {{
  display: block; font-size: 0.7rem; font-weight: 700; letter-spacing: 0.19em;
  text-transform: uppercase; color: var(--accent); margin-bottom: 0.85rem;
}}
.hero .h-badge {{
  display: inline-flex; align-items: center; flex-wrap: wrap; gap: 0.5rem;
  margin: -0.2rem 0 1rem; padding: 0.38rem 0.85rem; border-radius: 999px;
  background: var(--surface-raised); border: 1px solid var(--hairline);
  font-size: 0.86rem; color: var(--ink-2);
}}
.hero .h-badge b {{ color: var(--ink); font-weight: 650; }}
.hero .h-dot {{ width: 8px; height: 8px; border-radius: 50%; flex: none; }}
.hero .h-badge-how {{ color: var(--ink-muted); font-size: 0.78rem; }}
.hero .h-badge-how::before {{ content: "·"; margin-right: 0.5rem; }}

/* --- Kontrola vlastní značky na Přehledu -------------------------------- */
.pc-head {{ font-size: 1.02rem; font-weight: 650; color: var(--ink); margin: 0.6rem 0 0.5rem; }}
.pc-head.free {{ color: var(--good); }}
.pc-head.taken, .pc-head.invalid {{ color: var(--critical); }}
.pc-sub {{ font-size: 0.8rem; color: var(--ink-muted); line-height: 1.45; margin-top: 0.3rem; }}

.hero h1 {{
  font-size: 3.1rem !important; line-height: 1.03; font-weight: 760;
  letter-spacing: -0.042em; margin: 0 0 0.85rem 0 !important; color: var(--ink);
  max-width: 20ch;
}}
.hero .h-lead {{
  font-size: 1.06rem; line-height: 1.55; color: var(--ink-2);
  max-width: 68ch; margin: 0;
}}
.hero .h-meta {{
  display: flex; flex-wrap: wrap; gap: 1.9rem; margin-top: 1.5rem;
  padding-top: 1.25rem; border-top: 1px solid var(--hairline);
}}
.hero .h-meta div {{ min-width: 0; }}
.hero .h-meta .m-k {{
  display: block; font-size: 0.68rem; text-transform: uppercase;
  letter-spacing: 0.11em; color: var(--ink-muted); font-weight: 650;
  margin-bottom: 0.22rem;
}}
.hero .h-meta .m-v {{
  display: block; font-size: 1rem; font-weight: 640; color: var(--ink);
  font-variant-numeric: tabular-nums;
}}

/* --- Hlavička ostatních listů ------------------------------------------- */
.page-head {{ margin: 0 0 1.5rem 0; }}
.page-head .ph-eyebrow {{
  display: block; font-size: 0.68rem; font-weight: 700; letter-spacing: 0.17em;
  text-transform: uppercase; color: var(--accent); margin-bottom: 0.5rem;
}}
.page-head h1 {{
  font-size: 2.35rem !important; line-height: 1.08; font-weight: 740;
  margin: 0 0 0.6rem 0 !important;
}}
.page-head .ph-lead {{
  font-size: 0.98rem; color: var(--ink-2); max-width: 76ch;
  line-height: 1.55; margin: 0;
}}
.page-head .ph-chips {{ margin-top: 0.75rem; }}

/* --- Nadpis sekce ------------------------------------------------------- */
.sec {{ margin: 2.4rem 0 1rem 0; }}
.sec .sec-t {{
  display: block; font-size: 1.42rem; font-weight: 640; color: var(--ink);
  letter-spacing: -0.024em; line-height: 1.2;
}}
.sec .sec-s {{
  display: block; font-size: 0.88rem; color: var(--ink-muted);
  margin-top: 0.28rem; max-width: 78ch; line-height: 1.5;
}}

/* --- KPI: bez rámečku, s pilulkovou změnou ------------------------------ */
div[data-testid="stHorizontalBlock"] {{ align-items: stretch; }}
div[data-testid="stColumn"] > div,
div[data-testid="stColumn"] > div > div[data-testid="stVerticalBlock"] {{ height: 100%; }}

.kpi {{
  display: flex; flex-direction: column; height: 100%;
  padding: 0.1rem 0.9rem 0.2rem 0; min-height: 118px;
}}
.kpi .k-label {{
  font-size: 0.815rem; color: var(--ink-muted); font-weight: 550;
  line-height: 1.35; margin-bottom: 0.4rem; display: block; min-height: 2.7em;
}}
.kpi .k-value {{
  font-size: 2.05rem; font-weight: 560; color: var(--ink);
  line-height: 1.02; display: block; letter-spacing: -0.035em;
  font-variant-numeric: tabular-nums;
}}
.kpi .k-unit {{
  font-size: 0.95rem; font-weight: 500; color: var(--ink-muted); margin-left: 0.28rem;
}}
.kpi .k-delta {{
  align-self: flex-start; font-size: 0.755rem; font-weight: 620;
  margin-top: 0.55rem; padding: 0.14rem 0.5rem; border-radius: 7px;
  font-variant-numeric: tabular-nums; white-space: nowrap;
}}
.kpi .k-note {{
  font-size: 0.755rem; color: var(--ink-muted); margin-top: auto;
  padding-top: 0.5rem; display: block; line-height: 1.4;
}}
.k-up {{ color: var(--good); background: {up_wash}; }}
.k-down {{ color: var(--critical); background: {down_wash}; }}
.k-flat {{ color: var(--ink-muted); background: {flat_wash}; }}

/* --- Ohraničený panel s grafem ------------------------------------------ */
div[data-testid="stVerticalBlockBorderWrapper"] {{
  background: var(--surface);
  border-radius: var(--radius) !important;
}}
div[data-testid="stVerticalBlockBorderWrapper"]:has(.panel-h) {{
  border: 1px solid var(--hairline) !important;
  box-shadow: {p.shadow};
}}
.panel-h {{ margin-bottom: 0.3rem; }}
.panel-h .panel-t {{
  display: block; font-size: 0.95rem; font-weight: 650; color: var(--ink);
  letter-spacing: -0.012em; line-height: 1.3;
}}
.panel-h .panel-s {{
  display: block; font-size: 0.775rem; color: var(--ink-muted);
  margin-top: 0.15rem; line-height: 1.4;
}}

/* --- Karta / poznámka --------------------------------------------------- */
.card {{
  background: var(--surface); border: 1px solid var(--hairline);
  border-radius: var(--radius); padding: 1rem 1.15rem;
  box-shadow: {p.shadow}; height: 100%;
  display: flex; flex-direction: column;
}}
.card-label {{
  font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.09em;
  color: var(--ink-muted); font-weight: 650; line-height: 1.3;
}}
.card-value {{
  font-size: 1.42rem; font-weight: 640; color: var(--ink);
  margin: 0.4rem 0 0.3rem; line-height: 1.15; letter-spacing: -0.025em;
}}
.card-sub {{ font-size: 0.775rem; color: var(--ink-muted); line-height: 1.45; margin-top: auto; }}

.note {{
  border-left: 3px solid var(--accent);
  background: {accent_wash};
  padding: 0.8rem 1.05rem; border-radius: 0 10px 10px 0;
  font-size: 0.885rem; color: var(--ink-2); line-height: 1.6;
  margin: 0.3rem 0 0.5rem;
}}
.note.warn {{ border-left-color: var(--warning); background: {warn_wash}; }}
.note b, .note strong {{ color: var(--ink); }}
.note code {{ font-family: {MONO_STACK}; font-size: 0.9em; }}

/* --- Vyprávěcí odstavec ------------------------------------------------- */
.lede {{
  font-size: 1.03rem; line-height: 1.65; color: var(--ink-2);
  max-width: 74ch; margin: 0 0 1rem 0;
}}
.lede b, .lede strong {{ color: var(--ink); font-weight: 640; }}

/* --- Pilulka ------------------------------------------------------------ */
.pill {{
  display: inline-flex; align-items: center; gap: 0.42rem;
  background: var(--surface-raised); border: 1px solid var(--hairline);
  border-radius: 999px; padding: 0.26rem 0.72rem; font-size: 0.765rem;
  color: var(--ink-2); margin: 0.15rem 0.3rem 0.15rem 0;
}}
.pill b {{ color: var(--ink); font-weight: 640; }}

/* --- Streamlit prvky ---------------------------------------------------- */
.stTabs [data-baseweb="tab-list"] {{ gap: 0.15rem; border-bottom: 1px solid var(--hairline); }}
.stTabs [data-baseweb="tab"] {{
  height: 2.5rem; padding: 0 0.95rem; background: transparent;
  color: var(--ink-muted); font-size: 0.87rem; font-weight: 560;
}}
.stTabs [aria-selected="true"] {{ color: var(--ink) !important; }}
div[data-testid="stDataFrame"] {{ border: 1px solid var(--hairline); border-radius: 10px; }}
div[data-testid="stExpander"] {{
  border: 1px solid var(--hairline); border-radius: 10px; background: var(--surface);
}}
div[data-testid="stExpander"] summary {{ font-size: 0.85rem; }}
hr {{ border-color: var(--hairline); }}

/* --- Nativní prvky Streamlitu při ruční volbě režimu -------------------- */
/* Rozbalovací nabídky a štítky se renderují mimo strom aplikace, proto je
   potřeba je adresovat zvlášť — jinak by při ručním přepnutí zůstaly
   v barvách nativního tématu. */
div[data-baseweb="popover"] div[data-baseweb="menu"],
div[data-baseweb="popover"] ul[role="listbox"] {{
  background: var(--surface) !important;
  border: 1px solid var(--hairline) !important;
}}
div[data-baseweb="popover"] li[role="option"] {{ color: var(--ink-2) !important; }}
div[data-baseweb="popover"] li[role="option"]:hover,
div[data-baseweb="popover"] li[aria-selected="true"] {{
  background: var(--surface-raised) !important; color: var(--ink) !important;
}}
span[data-baseweb="tag"] {{
  background: var(--surface-raised) !important;
  border: 1px solid var(--hairline) !important;
  color: var(--ink) !important;
}}
div[data-baseweb="select"] > div, div[data-baseweb="input"] > div {{
  background: var(--surface) !important;
  border-color: var(--hairline) !important;
}}
div[data-baseweb="select"] input, div[data-baseweb="input"] input {{ color: var(--ink) !important; }}

/* --- Vykreslená SPZ ----------------------------------------------------- */
.plate-grid {{ display: flex; flex-wrap: wrap; gap: 0.65rem; align-items: flex-start; }}
.plate-cap {{
  font-size: 0.715rem; color: var(--ink-muted); text-align: center;
  margin-top: 0.3rem; line-height: 1.3;
}}
.plate-card {{
  background: var(--surface); border: 1px solid var(--hairline);
  border-radius: 12px; padding: 0.7rem 0.7rem 0.6rem; box-shadow: {p.shadow};
}}
.plate-card .plate-title {{
  font-size: 0.78rem; color: var(--ink); font-weight: 630;
  margin-bottom: 0.5rem; line-height: 1.3;
}}

/* --- Tabulka žebříčku --------------------------------------------------- */
table.rank {{ width: 100%; border-collapse: collapse; font-size: 0.835rem; }}
table.rank th {{
  text-align: left; color: var(--ink-muted); font-weight: 650; font-size: 0.68rem;
  text-transform: uppercase; letter-spacing: 0.08em; padding: 0.4rem 0.6rem;
  border-bottom: 1px solid var(--hairline); white-space: nowrap;
}}
table.rank td {{
  padding: 0.44rem 0.6rem; border-bottom: 1px solid {row_line};
  color: var(--ink-2); font-variant-numeric: tabular-nums;
}}
table.rank td.name {{ color: var(--ink); font-weight: 560; font-variant-numeric: normal; }}
table.rank td.num {{ text-align: right; }}
table.rank .bar {{ height: 6px; border-radius: 3px; background: var(--accent); display: block; }}
table.rank .bar-track {{ background: var(--track); border-radius: 3px; width: 100%; display: block; }}
</style>
"""


# Výchozí režim, dokud aplikace nezjistí nastavení prohlížeče.
activate("dark")

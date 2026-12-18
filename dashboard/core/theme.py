"""Vizuální systém dashboardu: paleta, Plotly šablona a CSS.

Aplikace umí světlý i tmavý režim. Nejde o mechanické převrácení barev,
každý režim má vlastní, samostatně validovanou sadu odstínů:

* kategoriální paleta má osm pevných slotů, které se **nikdy necyklují**,
* obě sady prošly kontrolou barvosleposti (nejhorší sousední dvojice
  ΔE 8,4 tmavá / 9,1 světlá v OKLab ×100, práh 8),
* kontrast vůči povrchu je ≥ 3:1 v tmavém režimu; ve světlém tři odstíny
  (akvamarín, žlutá, magenta) leží pod 3:1, proto u nich grafy vždy nesou
  přímé popisky nebo tabulkovou alternativu.

Režim se přepíná funkcí :func:`activate`. Aby přepnutí zabralo i v modulech,
které si barvy naimportovaly při startu, mění se obsah sdílených kontejnerů
(`SERIES`, `STATUS`, `C`, …) na místě, nikoli jejich navázání.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import plotly.graph_objects as go
import plotly.io as pio

# Inter se načítá přes theme.font v .streamlit/config.toml; Plotly ho pak najde v prohlížeči.
FONT_STACK = 'Inter, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", sans-serif'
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

# Stavová paleta je pevná: nikdy se nepoužívá jako „další série“
# a vždy chodí spolu s ikonou a popiskem, nikdy jen barvou.
STATUS_DARK = {"good": "#0ca30c", "warning": "#fab219", "serious": "#ec835a", "critical": "#d03b3b"}
STATUS_LIGHT = {"good": "#0a8a0a", "warning": "#b57a00", "serious": "#c9603a", "critical": "#c62f2f"}


# =============================================================================
# Sdílené kontejnery se mění na místě, aby přepnutí režimu prošlo
# i do modulů, které si je naimportovaly při startu.
# =============================================================================
SERIES: list[str] = list(DARK.series)
SEQ: list[str] = list(DARK.seq)
# Kroky rampy, na kterých bílý popisek drží kontrast alespoň 4,4:1,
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
        font=dict(family=FONT_STACK, size=12.5, color=p.ink_2),
        # Titulek se kotví ke kontejneru, legenda k ploše grafu, jinak by se
        # u grafů s legendou nahoře oba texty překrývaly.
        title=dict(font=dict(size=15, color=p.ink, family=FONT_STACK, weight=650),
                   x=0, xanchor="left", y=1.0, yref="container", yanchor="top",
                   pad=dict(t=6, b=10)),
        margin=dict(l=8, r=8, t=60, b=8),
        hoverlabel=dict(bgcolor=p.surface_raised, bordercolor=p.hairline,
                        font=dict(family=FONT_STACK, size=12, color=p.ink), align="left"),
        hovermode="closest",
        legend=dict(orientation="h", yanchor="bottom", y=1.015, xanchor="left", x=0,
                    font=dict(size=12, color=p.ink_2), bgcolor="rgba(0,0,0,0)",
                    itemsizing="constant", title=dict(text="")),
        # exponentformat="none": osy ukazují „40 000“, ne anglické „40k“.
        xaxis=dict(gridcolor=p.grid, gridwidth=1, griddash="dot", zeroline=False,
                   exponentformat="none", showgrid=False,
                   linecolor=p.axis, linewidth=1, ticks="outside", ticklen=4,
                   tickcolor="rgba(0,0,0,0)", tickfont=dict(size=11, color=p.ink_muted),
                   title=dict(font=dict(size=12, color=p.ink_muted)), automargin=True),
        yaxis=dict(gridcolor=p.grid, gridwidth=1, griddash="dot", zeroline=False,
                   exponentformat="none",
                   linecolor="rgba(0,0,0,0)", ticks="",
                   tickfont=dict(size=11, color=p.ink_muted),
                   title=dict(font=dict(size=12, color=p.ink_muted)), automargin=True),
        coloraxis=dict(colorbar=dict(outlinewidth=0, thickness=10, len=0.75,
                                     ticks="outside", ticklen=3,
                                     tickfont=dict(size=10, color=p.ink_muted),
                                     title=dict(font=dict(size=11, color=p.ink_muted)))),
    )
    tpl.data.bar = [go.Bar(marker=dict(line=dict(width=0)))]
    tpl.data.scatter = [go.Scatter(line=dict(width=2.4))]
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
    accent_2 = "#d55181" if dark else "#c2417a"          # růžová do přechodů, jako na webu
    track = "rgba(255,255,255,0.07)" if dark else "rgba(11,11,11,0.07)"
    row_line = "rgba(255,255,255,0.05)" if dark else "rgba(11,11,11,0.06)"
    accent_wash = "rgba(57,135,229,0.10)" if dark else "rgba(42,120,214,0.07)"
    accent_line = "rgba(57,135,229,0.32)" if dark else "rgba(42,120,214,0.28)"
    warn_wash = "rgba(250,178,25,0.09)" if dark else "rgba(181,122,0,0.08)"
    warn_line = "rgba(250,178,25,0.30)" if dark else "rgba(181,122,0,0.28)"
    up_wash = "rgba(12,163,12,0.15)" if dark else "rgba(10,138,10,0.11)"
    down_wash = "rgba(208,59,59,0.16)" if dark else "rgba(198,47,47,0.10)"
    flat_wash = "rgba(255,255,255,0.07)" if dark else "rgba(11,11,11,0.06)"
    sidebar_bg = (
        "radial-gradient(420px 260px at 0% 0%, rgba(57,135,229,0.13), transparent 70%),"
        "radial-gradient(380px 300px at 100% 100%, rgba(213,81,129,0.07), transparent 70%), #0c0c0e"
        if dark else
        "radial-gradient(420px 260px at 0% 0%, rgba(42,120,214,0.08), transparent 70%),"
        "radial-gradient(380px 300px at 100% 100%, rgba(194,65,122,0.05), transparent 70%), #f1f1ee"
    )
    sb_card = "rgba(255,255,255,0.03)" if dark else "rgba(255,255,255,0.75)"
    sb_field = "rgba(255,255,255,0.04)" if dark else "#ffffff"
    card_bg = ("linear-gradient(180deg, rgba(255,255,255,0.035), rgba(255,255,255,0.01))"
               if dark else "linear-gradient(180deg, #ffffff, #fbfbf9)")
    card_shadow = ("0 1px 0 rgba(255,255,255,0.04) inset, 0 10px 30px -18px rgba(0,0,0,0.9)"
                   if dark else "0 1px 2px rgba(11,11,11,0.04), 0 10px 28px -20px rgba(11,11,11,0.25)")
    app_bg = (
        "radial-gradient(1100px 520px at 88% -8%, rgba(57,135,229,0.10), transparent 62%),"
        "radial-gradient(900px 480px at -6% 18%, rgba(213,81,129,0.06), transparent 60%)"
        if dark else
        "radial-gradient(1100px 520px at 88% -8%, rgba(42,120,214,0.07), transparent 62%),"
        "radial-gradient(900px 480px at -6% 18%, rgba(194,65,122,0.04), transparent 60%)"
    )
    hero_bg = (
        "radial-gradient(620px 320px at 100% 0%, rgba(213,81,129,0.20), transparent 70%),"
        "radial-gradient(760px 420px at 0% 0%, rgba(57,135,229,0.26), transparent 72%)"
        if dark else
        "radial-gradient(620px 320px at 100% 0%, rgba(194,65,122,0.09), transparent 70%),"
        "radial-gradient(760px 420px at 0% 0%, rgba(42,120,214,0.13), transparent 72%)"
    )
    title_grad = ("linear-gradient(92deg, #ffffff 35%, #9cc4f2 100%)" if dark
                  else "linear-gradient(92deg, #0b0b0b 40%, #1f5fb0 100%)")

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
  --accent-2: {accent_2};
  --good: {st['good']};
  --critical: {st['critical']};
  --warning: {st['warning']};
  --track: {track};
  --card-bg: {card_bg};
  --card-shadow: {card_shadow};
  --radius: 20px;
  --radius-sm: 12px;
}}

.stApp {{ background: {app_bg}, var(--plane); background-attachment: fixed; }}
header[data-testid="stHeader"] {{ background: transparent; }}

/* --- Plocha a rytmus ---------------------------------------------------- */
.block-container {{ padding-top: 1.6rem; padding-bottom: 5rem; max-width: 1360px; }}
section[data-testid="stSidebar"] {{
  background: {sidebar_bg}; border-right: 1px solid var(--hairline);
}}
section[data-testid="stSidebar"] .block-container {{ padding-top: 0.6rem; }}
section[data-testid="stSidebar"] hr {{ margin: 0.8rem 0; }}
[data-testid="stSidebarHeader"] {{ padding-bottom: 0.4rem; }}

/* Navigace: sekce jako drobné nadpisy, položky jako pilulky s ikonou */
[data-testid="stSidebarNavItems"] {{ padding-top: 0.2rem; }}
[data-testid="stNavSectionHeader"] {{
  font-size: 0.64rem !important; font-weight: 750 !important; letter-spacing: 0.16em;
  text-transform: uppercase; color: var(--ink-muted) !important;
  margin-top: 0.7rem !important; padding-left: 0.75rem;
}}
a[data-testid="stSidebarNavLink"] {{
  position: relative; border-radius: 12px; margin: 1px 0;
  padding-top: 0.36rem; padding-bottom: 0.36rem;
  transition: background 0.15s ease, transform 0.15s ease;
}}
a[data-testid="stSidebarNavLink"]:hover {{ background: {flat_wash}; transform: translateX(2px); }}
a[data-testid="stSidebarNavLink"] span[data-testid="stIconMaterial"] {{ color: var(--ink-muted); }}
a[data-testid="stSidebarNavLink"][aria-current="page"] {{
  background: linear-gradient(90deg, {accent_wash}, transparent 92%);
  box-shadow: inset 0 0 0 1px {accent_line};
}}
a[data-testid="stSidebarNavLink"][aria-current="page"]::before {{
  content: ""; position: absolute; left: -2px; top: 22%; bottom: 22%; width: 3px;
  border-radius: 3px; background: linear-gradient(180deg, var(--accent), var(--accent-2));
}}
a[data-testid="stSidebarNavLink"][aria-current="page"] span {{ font-weight: 650; color: var(--ink); }}
a[data-testid="stSidebarNavLink"][aria-current="page"] span[data-testid="stIconMaterial"] {{ color: var(--accent); }}
[data-testid="stSidebarNavSeparator"] {{ display: none; }}

/* Karta filtrů */
.st-key-sb_filters {{
  margin-top: 0.9rem; padding: 0.85rem 0.85rem 0.75rem;
  background: {sb_card}; border: 1px solid var(--hairline); border-radius: 18px;
  box-shadow: var(--card-shadow); gap: 0.6rem;
}}
.st-key-sb_filters div[data-testid="stMarkdownContainer"] {{ margin-bottom: 0 !important; }}
.sb-head {{ display: flex; align-items: center; justify-content: space-between; }}
.sb-title {{
  display: inline-flex; align-items: center; gap: 0.5rem;
  font-size: 0.68rem; font-weight: 750; letter-spacing: 0.16em; text-transform: uppercase;
  color: var(--ink);
}}
.sb-title::before {{
  content: ""; width: 7px; height: 7px; border-radius: 50%;
  background: linear-gradient(135deg, var(--accent), var(--accent-2));
  box-shadow: 0 0 0 3px {accent_wash};
}}
.sb-badge {{
  font-size: 0.7rem; font-weight: 650; padding: 0.12rem 0.55rem; border-radius: 999px;
  color: var(--accent); background: {accent_wash}; box-shadow: inset 0 0 0 1px {accent_line};
}}
.sb-badge--off {{ color: var(--ink-muted); background: {flat_wash}; box-shadow: none; }}
.st-key-sb_filters [data-testid="stButtonGroup"] button {{ border-radius: 10px; font-size: 0.82rem; }}
.st-key-sb_filters [data-testid="stDateInput"] label p {{
  font-size: 0.7rem; font-weight: 650; letter-spacing: 0.06em; text-transform: uppercase;
  color: var(--ink-muted);
}}
.st-key-sb_filters [data-baseweb="select"] > div {{
  border-radius: 10px; background: {sb_field};
}}
.st-key-sb_filters [data-testid="stDateInputField"] {{
  border-radius: 10px; background: {sb_field}; font-variant-numeric: tabular-nums;
}}
.st-key-sb_filters [data-testid="stDateInputCalendarButton"] {{ color: var(--ink-muted); }}
.st-key-sb_filters div[data-testid="stExpander"] details {{
  border: none !important; border-top: 1px solid var(--hairline) !important;
  border-radius: 0 !important; background: transparent;
}}
.st-key-sb_filters [data-testid="stExpanderDetails"] {{ border: none; padding-left: 0.1rem; padding-right: 0.1rem; }}
.st-key-sb_filters div[data-testid="stExpander"] summary:hover p {{ color: var(--accent); }}
.st-key-sb_filters div[data-testid="stExpander"] summary {{ padding-left: 0.1rem; padding-right: 0.1rem; }}
.st-key-sb_filters div[data-testid="stExpander"] summary p {{ font-weight: 600; font-size: 0.88rem; }}
.st-key-sb_filters div[data-testid="stExpander"] summary span[data-testid="stIconMaterial"] {{ color: var(--ink-muted); }}
.sb-scope {{ border-top: 1px solid var(--hairline); padding-top: 0.7rem; }}
.sb-scope-top {{
  display: flex; justify-content: space-between; align-items: baseline;
  font-size: 0.8rem; color: var(--ink-muted); margin-bottom: 0.4rem;
}}
.sb-scope-top b {{ color: var(--ink); font-weight: 700; font-variant-numeric: tabular-nums; }}
.sb-scope-pct {{ font-weight: 650; color: var(--ink-2); font-variant-numeric: tabular-nums; }}
.sb-bar {{ height: 5px; border-radius: 999px; background: var(--track); overflow: hidden; }}
.sb-bar i {{
  display: block; height: 100%; border-radius: 999px;
  background: linear-gradient(90deg, var(--accent), var(--accent-2));
}}
.st-key-f_reset button {{
  border-radius: 999px; min-height: 2.1rem; font-size: 0.82rem;
  background: transparent; border: 1px solid var(--hairline);
}}
.st-key-f_reset button:not(:disabled):hover {{ border-color: var(--accent); color: var(--accent); }}

/* Patička: odkud data jsou a jak čerstvá */
.sb-meta {{
  margin-top: 0.9rem; padding: 0.8rem 0.85rem; border-radius: 16px;
  border: 1px dashed var(--hairline); font-size: 0.76rem; color: var(--ink-muted);
  line-height: 1.5;
}}
.sb-meta-top {{ display: flex; align-items: center; gap: 0.45rem; color: var(--ink-2); font-size: 0.82rem; }}
.sb-meta-top b {{ color: var(--ink); }}
.sb-live {{
  width: 7px; height: 7px; border-radius: 50%; background: var(--good);
  box-shadow: 0 0 0 3px {up_wash};
}}
.sb-layers {{ display: flex; flex-wrap: wrap; gap: 0.3rem; margin: 0.55rem 0 0.45rem; }}
.sb-layers span {{
  font-size: 0.68rem; padding: 0.1rem 0.45rem; border-radius: 6px;
  background: {flat_wash}; font-variant-numeric: tabular-nums; color: var(--ink-2);
}}
.sb-layers b {{ font-weight: 700; color: var(--ink-muted); letter-spacing: 0.04em; margin-right: 0.15rem; }}
.sb-meta-sub {{ margin-top: 0.15rem; }}
.sb-meta a {{ color: var(--ink-2); text-decoration: underline; text-underline-offset: 2px; }}

/* --- Typografie --------------------------------------------------------- */
h1, h2, h3, h4 {{ color: var(--ink); letter-spacing: -0.025em; }}
p, li, label, .stMarkdown {{ color: var(--ink-2); }}
.stCaption, [data-testid="stCaptionContainer"] {{ color: var(--ink-muted); }}

/* --- Hero na úvodním listu ---------------------------------------------- */
.hero {{
  position: relative; overflow: hidden;
  background: {hero_bg}, var(--surface);
  border: 1px solid var(--hairline);
  border-radius: 28px;
  padding: 2.4rem 2.6rem 2.1rem;
  margin-bottom: 1.4rem;
  box-shadow: var(--card-shadow);
}}
.hero .h-eyebrow {{
  display: inline-flex; align-items: center; gap: 0.55rem;
  font-size: 0.7rem; font-weight: 700; letter-spacing: 0.18em;
  text-transform: uppercase; color: var(--accent); margin-bottom: 0.9rem;
}}
.hero .h-eyebrow::before {{
  content: ""; width: 7px; height: 7px; border-radius: 50%;
  background: var(--accent); box-shadow: 0 0 0 4px {accent_wash};
}}
.hero .h-badge {{
  display: flex; width: fit-content; align-items: center; flex-wrap: wrap; gap: 0.5rem;
  margin: 0 0 1.1rem; padding: 0.36rem 0.9rem; border-radius: 999px;
  background: var(--surface-raised); border: 1px solid var(--hairline);
  font-size: 0.84rem; color: var(--ink-2);
}}
.hero .h-badge b {{ color: var(--ink); font-weight: 650; }}
.hero .h-dot {{ width: 8px; height: 8px; border-radius: 50%; flex: none; }}
.hero .h-badge-how {{ color: var(--ink-muted); font-size: 0.78rem; }}
.hero .h-badge-how::before {{ content: "·"; margin-right: 0.5rem; }}
.hero h1 {{
  font-size: 3.3rem !important; line-height: 1.02 !important; font-weight: 800 !important;
  letter-spacing: -0.045em; margin: 0 0 0.8rem 0 !important; padding: 0 !important;
  max-width: 18ch; background: {title_grad};
  -webkit-background-clip: text; background-clip: text; color: transparent !important;
}}
.hero .h-lead {{
  font-size: 1.08rem; line-height: 1.55; color: var(--ink-2);
  max-width: 60ch; margin: 0;
}}
.hero .h-meta {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 0.75rem; margin-top: 1.6rem; max-width: 720px;
}}
.hero .h-meta div {{
  min-width: 0; text-align: center; padding: 0.75rem 0.9rem;
  border-radius: 16px; background: var(--surface-raised); border: 1px solid var(--hairline);
}}
.hero .h-meta .m-k {{
  display: block; font-size: 0.74rem; color: var(--ink-muted); font-weight: 600;
  margin-bottom: 0.2rem;
}}
.hero .h-meta .m-v {{
  display: block; font-size: 1.06rem; font-weight: 700; color: var(--ink);
  font-variant-numeric: tabular-nums;
}}

/* --- Kontrola vlastní značky na Přehledu -------------------------------- */
.pc-head {{ font-size: 1.02rem; font-weight: 700; color: var(--ink); margin: 0.6rem 0 0.5rem; }}
.pc-head.free {{ color: var(--good); }}
.pc-head.taken, .pc-head.invalid {{ color: var(--critical); }}
.pc-sub {{ font-size: 0.8rem; color: var(--ink-muted); line-height: 1.45; margin-top: 0.3rem; }}

/* --- Hlavička ostatních listů ------------------------------------------- */
.page-head {{ margin: 0.2rem 0 1.6rem 0; }}
.page-head .ph-eyebrow {{
  display: inline-flex; align-items: center; gap: 0.5rem;
  font-size: 0.68rem; font-weight: 700; letter-spacing: 0.16em;
  text-transform: uppercase; color: var(--accent); margin-bottom: 0.6rem;
}}
.page-head .ph-eyebrow::before {{
  content: ""; width: 7px; height: 7px; border-radius: 50%;
  background: var(--accent); box-shadow: 0 0 0 4px {accent_wash};
}}
.page-head h1 {{
  font-size: 2.5rem !important; line-height: 1.06 !important; font-weight: 800 !important;
  letter-spacing: -0.04em; margin: 0 0 0.55rem 0 !important; padding: 0 !important;
}}
.page-head .ph-lead {{
  font-size: 1rem; color: var(--ink-2); max-width: 64ch;
  line-height: 1.55; margin: 0;
}}
.page-head .ph-chips {{ margin-top: 0.8rem; }}

/* --- Nadpis sekce ------------------------------------------------------- */
.sec {{ margin: 2.6rem 0 1.05rem 0; }}
.sec .sec-t {{
  display: flex; align-items: center; gap: 0.65rem;
  font-size: 1.36rem; font-weight: 750; color: var(--ink);
  letter-spacing: -0.028em; line-height: 1.2;
}}
.sec .sec-t::before {{
  content: ""; flex: none; width: 5px; height: 1.05em; border-radius: 5px;
  background: linear-gradient(180deg, var(--accent), var(--accent-2));
}}
.sec .sec-s {{
  display: block; font-size: 0.86rem; color: var(--ink-muted);
  margin: 0.3rem 0 0 calc(5px + 0.65rem); max-width: 70ch; line-height: 1.45;
}}

/* --- KPI bubliny: stejná výška, vše na středu --------------------------- */
/* Sloupce v řadě se natáhnou na nejvyšší bublinu (stretch) a obaly uvnitř
   ji předají dál přes flex-grow. Procentní výšky tu nefungují: výška
   sloupce by se počítala bez obsahu a delší bublina by z ní přetekla. */
div[data-testid="stHorizontalBlock"] {{ align-items: stretch; }}
div[data-testid="stColumn"]:has(.kpi), div[data-testid="stColumn"]:has(.card) {{
  display: flex; flex-direction: column;
}}
div[data-testid="stColumn"]:has(.kpi) > div[data-testid="stVerticalBlock"],
div[data-testid="stColumn"]:has(.card) > div[data-testid="stVerticalBlock"] {{ flex: 1 1 auto; }}
div[data-testid="stElementContainer"]:has(.kpi),
div[data-testid="stElementContainer"]:has(.kpi) div:has(.kpi),
div[data-testid="stElementContainer"]:has(.card),
div[data-testid="stElementContainer"]:has(.card) div:has(.card) {{
  flex: 1 1 auto; display: flex; flex-direction: column; margin-bottom: 0 !important;
}}

.kpi {{
  position: relative; overflow: hidden;
  display: flex; flex-direction: column; align-items: center; text-align: center;
  flex: 1 1 auto; box-sizing: border-box;
  padding: 1.1rem 1rem 1rem;
  background: var(--card-bg), var(--surface);
  border: 1px solid var(--hairline); border-radius: 22px;
  box-shadow: var(--card-shadow);
}}
.kpi::before {{
  content: ""; position: absolute; top: 0; left: 22%; right: 22%; height: 2px;
  border-radius: 0 0 2px 2px;
  background: linear-gradient(90deg, transparent, var(--k-accent, var(--accent)), transparent);
  opacity: 0.9;
}}
.kpi .k-label {{
  display: flex; align-items: center; justify-content: center;
  min-height: 2.5em; margin-bottom: 0.35rem;
  font-size: 0.86rem; font-weight: 700; color: var(--ink); line-height: 1.25;
  letter-spacing: -0.005em;
}}
.kpi .k-value {{
  display: block; font-size: 2.15rem; font-weight: 750; color: var(--ink);
  line-height: 1.05; letter-spacing: -0.04em; font-variant-numeric: tabular-nums;
}}
.kpi .k-value.k-text {{ font-size: 1.5rem; letter-spacing: -0.025em; line-height: 1.25; }}
.kpi .k-unit {{
  font-size: 0.95rem; font-weight: 600; color: var(--ink-muted); margin-left: 0.25rem;
  letter-spacing: 0;
}}
.kpi .k-foot {{
  margin-top: auto; padding-top: 0.6rem;
  display: flex; flex-direction: column; align-items: center; gap: 0.35rem;
}}
.kpi .k-delta {{
  font-size: 0.75rem; font-weight: 650; padding: 0.16rem 0.6rem; border-radius: 999px;
  font-variant-numeric: tabular-nums; white-space: nowrap;
}}
.kpi .k-note {{
  font-size: 0.76rem; color: var(--ink-muted); line-height: 1.35; display: block;
}}
.k-up {{ color: var(--good); background: {up_wash}; }}
.k-down {{ color: var(--critical); background: {down_wash}; }}
.k-flat {{ color: var(--ink-muted); background: {flat_wash}; }}

/* --- Karty s grafem ----------------------------------------------------- */
/* Panel z ui.panel(): orámovaný kontejner, jehož přímý potomek nese .panel-h */
div[data-testid="stVerticalBlock"]:has(> div[data-testid="stElementContainer"] .panel-h) {{
  background: var(--card-bg), var(--surface);
  border: 1px solid var(--hairline) !important;
  border-radius: var(--radius) !important;
  box-shadow: var(--card-shadow);
  padding: 1.05rem 1.15rem 0.7rem !important;
}}
/* Graf mimo panel dostane stejnou kartu, ať všechny listy vypadají jednotně */
div[data-testid="stVerticalBlock"]:not(:has(> div[data-testid="stElementContainer"] .panel-h))
  > div[data-testid="stElementContainer"]:has(div[data-testid="stPlotlyChart"]) {{
  background: var(--card-bg), var(--surface);
  border: 1px solid var(--hairline);
  border-radius: var(--radius);
  box-shadow: var(--card-shadow);
  padding: 0.75rem 0.95rem 0.45rem;
  box-sizing: border-box;
}}
.panel-h {{ margin-bottom: 0.2rem; }}
.panel-h .panel-t {{
  display: block; font-size: 0.98rem; font-weight: 700; color: var(--ink);
  letter-spacing: -0.015em; line-height: 1.3;
}}
.panel-h .panel-s {{
  display: block; font-size: 0.78rem; color: var(--ink-muted);
  margin-top: 0.15rem; line-height: 1.4;
}}

/* --- Karta s poznatkem -------------------------------------------------- */
.card {{
  position: relative; overflow: hidden;
  background: var(--card-bg), var(--surface); border: 1px solid var(--hairline);
  border-radius: 22px; padding: 1.15rem 1.2rem 1.05rem;
  box-shadow: var(--card-shadow); flex: 1 1 auto; box-sizing: border-box;
  display: flex; flex-direction: column; align-items: center; text-align: center;
}}
.card::before {{
  content: ""; position: absolute; top: 0; left: 22%; right: 22%; height: 2px;
  background: linear-gradient(90deg, transparent, var(--accent-2), transparent); opacity: 0.85;
}}
.card-label {{
  font-size: 0.86rem; font-weight: 700; color: var(--ink); line-height: 1.3;
}}
.card-value {{
  font-size: 1.75rem; font-weight: 750; color: var(--ink);
  margin: 0.45rem 0 0.35rem; line-height: 1.1; letter-spacing: -0.035em;
  font-variant-numeric: tabular-nums;
}}
.card-sub {{ font-size: 0.78rem; color: var(--ink-muted); line-height: 1.45; margin-top: auto; }}

/* --- Poznámka ----------------------------------------------------------- */
.note {{
  position: relative;
  border: 1px solid {accent_line};
  background: {accent_wash};
  padding: 0.85rem 1.1rem 0.85rem 2.6rem; border-radius: 16px;
  font-size: 0.9rem; color: var(--ink-2); line-height: 1.6;
  margin: 0.6rem 0 0.5rem;
}}
.note::before {{
  content: "i"; position: absolute; left: 0.95rem; top: 0.95rem;
  width: 1.05rem; height: 1.05rem; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 0.7rem; font-weight: 800; font-style: italic;
  color: var(--accent); border: 1.5px solid var(--accent);
}}
.note.warn {{ border-color: {warn_line}; background: {warn_wash}; }}
.note.warn::before {{ content: "!"; font-style: normal; color: var(--warning); border-color: var(--warning); }}
.note b, .note strong {{ color: var(--ink); }}
.note code {{ font-family: {MONO_STACK}; font-size: 0.9em; }}

/* --- Vyprávěcí odstavec ------------------------------------------------- */
.lede {{
  font-size: 1rem; line-height: 1.6; color: var(--ink-2);
  max-width: 70ch; margin: 0.4rem 0 1rem 0;
}}
.lede b, .lede strong {{ color: var(--ink); font-weight: 700; }}

/* --- Pilulka ------------------------------------------------------------ */
.pill {{
  display: inline-flex; align-items: center; gap: 0.42rem;
  background: var(--surface-raised); border: 1px solid var(--hairline);
  border-radius: 999px; padding: 0.28rem 0.78rem; font-size: 0.77rem;
  color: var(--ink-2); margin: 0.15rem 0.3rem 0.15rem 0;
}}
.pill b {{ color: var(--ink); font-weight: 650; }}

/* --- Streamlit prvky ---------------------------------------------------- */
.stTabs [data-baseweb="tab-list"] {{
  gap: 0.25rem; width: fit-content; max-width: 100%;
  background: var(--surface); border: 1px solid var(--hairline);
  border-radius: 14px; padding: 0.25rem;
}}
.stTabs [data-baseweb="tab"] {{
  height: 2.2rem; padding: 0 1rem; background: transparent; border-radius: 10px;
  color: var(--ink-muted); font-size: 0.86rem; font-weight: 600;
}}
.stTabs [aria-selected="true"] {{
  color: var(--ink) !important; background: var(--surface-raised) !important;
  box-shadow: inset 0 0 0 1px var(--hairline);
}}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {{ display: none; }}
div[data-testid="stDataFrame"] {{ border: 1px solid var(--hairline); border-radius: var(--radius-sm); overflow: hidden; }}
div[data-testid="stExpander"] details {{
  border: 1px solid var(--hairline) !important; border-radius: var(--radius-sm) !important;
  background: var(--surface);
}}
div[data-testid="stExpander"] summary {{ font-size: 0.85rem; font-weight: 600; }}
hr {{ border-color: var(--hairline); }}

/* --- Nativní prvky Streamlitu při ruční volbě režimu -------------------- */
/* Rozbalovací nabídky a štítky se renderují mimo strom aplikace, proto je
   potřeba je adresovat zvlášť. Jinak by při ručním přepnutí zůstaly
   v barvách nativního tématu. */
div[data-baseweb="popover"] div[data-baseweb="menu"],
div[data-baseweb="popover"] ul[role="listbox"] {{
  background: var(--surface) !important;
  border: 1px solid var(--hairline) !important;
  border-radius: var(--radius-sm) !important;
}}
div[data-baseweb="popover"] li[role="option"] {{ color: var(--ink-2) !important; }}
div[data-baseweb="popover"] li[role="option"]:hover,
div[data-baseweb="popover"] li[aria-selected="true"] {{
  background: var(--surface-raised) !important; color: var(--ink) !important;
}}
span[data-baseweb="tag"] {{
  background: var(--surface-raised) !important;
  border: 1px solid var(--hairline) !important;
  color: var(--ink) !important; border-radius: 999px !important;
}}
div[data-baseweb="select"] > div, div[data-baseweb="input"] > div {{
  background: var(--surface) !important;
  border-color: var(--hairline) !important;
}}
div[data-baseweb="select"] input, div[data-baseweb="input"] input {{ color: var(--ink) !important; }}

/* --- Vykreslená SPZ ----------------------------------------------------- */
.plate-grid {{ display: flex; flex-wrap: wrap; gap: 0.8rem 0.7rem; align-items: flex-start; }}
.plate-cap {{
  font-size: 0.72rem; color: var(--ink-muted); text-align: center;
  margin-top: 0.35rem; line-height: 1.3;
}}
.plate-card {{
  background: var(--card-bg), var(--surface); border: 1px solid var(--hairline);
  border-radius: 16px; padding: 0.75rem 0.75rem 0.65rem; box-shadow: var(--card-shadow);
}}
.plate-card .plate-title {{
  font-size: 0.8rem; color: var(--ink); font-weight: 700;
  margin-bottom: 0.5rem; line-height: 1.3;
}}

/* --- Tabulka žebříčku --------------------------------------------------- */
table.rank {{ width: 100%; border-collapse: collapse; font-size: 0.84rem; }}
table.rank th {{
  text-align: left; color: var(--ink-muted); font-weight: 650; font-size: 0.7rem;
  text-transform: uppercase; letter-spacing: 0.08em; padding: 0.45rem 0.6rem;
  border-bottom: 1px solid var(--hairline); white-space: nowrap;
}}
table.rank td {{
  padding: 0.48rem 0.6rem; border-bottom: 1px solid {row_line};
  color: var(--ink-2); font-variant-numeric: tabular-nums;
}}
table.rank tbody tr:last-child td {{ border-bottom: 0; }}
table.rank td.name {{ color: var(--ink); font-weight: 600; font-variant-numeric: normal; }}
table.rank td.num {{ text-align: right; }}
table.rank .bar {{ height: 6px; border-radius: 999px; background: var(--accent); display: block; }}
table.rank .bar-track {{ background: var(--track); border-radius: 999px; width: 100%; display: block; }}

/* --- Mobil -------------------------------------------------------------- */
@media (max-width: 640px) {{
  .hero {{ padding: 1.6rem 1.3rem 1.4rem; border-radius: 22px; }}
  .hero h1 {{ font-size: 2.3rem !important; }}
  .page-head h1 {{ font-size: 1.9rem !important; }}
  .kpi .k-value {{ font-size: 1.85rem; }}
}}
</style>
"""


# Výchozí režim, dokud aplikace nezjistí nastavení prohlížeče.
activate("dark")

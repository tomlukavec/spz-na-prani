"""Analytické výpočty sdílené více listy dashboardu."""
from __future__ import annotations

import numpy as np
import pandas as pd

# =============================================================================
# Trychtýř životního cyklu
# =============================================================================
# Depozit ("uložení na RM") není dalším krokem trychtýře — značka do něj může
# spadnout i bez zaevidovaného ukončení, proto se sleduje zvlášť.
# Ukončení na vozidle také není krok k cíli, ale konec epizody (typicky výměna
# vozu), proto stojí mimo trychtýř a počítá ho termination_summary().
FUNNEL_STAGES = [
    ("Rezervace", "reserved_at"),
    ("Přidělení k VIN", "assigned_at"),
    ("Vydání na vozidlo", "issued_at"),
]


def termination_summary(episodes: pd.DataFrame) -> dict:
    """Kolik vydaných epizod už na vozidle skončilo."""
    issued = int(episodes["issued_at"].notna().sum())
    ended = int((episodes["issued_at"].notna() & episodes["terminated_at"].notna()).sum())
    return {"issued": issued, "ended": ended, "share": ended / issued if issued else np.nan}


def funnel_counts(episodes: pd.DataFrame) -> pd.DataFrame:
    rows = []
    base = len(episodes)
    for label, col in FUNNEL_STAGES:
        n = int(episodes[col].notna().sum())
        rows.append({"stage": label, "n": n, "share": n / base if base else np.nan})
    out = pd.DataFrame(rows)
    out["step_conv"] = out["n"] / out["n"].shift(1)
    return out


# =============================================================================
# Období a meziroční srovnání
# =============================================================================
def window_counts(s: pd.Series, as_of: pd.Timestamp, months: int = 12) -> tuple[int, int]:
    """Počet událostí v posledních N měsících a v N měsících předtím."""
    s = pd.to_datetime(s.dropna())
    if getattr(s.dtype, "tz", None) is not None:
        s = s.dt.tz_localize(None)
    end = as_of
    mid = end - pd.DateOffset(months=months)
    start = end - pd.DateOffset(months=2 * months)
    cur = int(((s > mid) & (s <= end)).sum())
    prev = int(((s > start) & (s <= mid)).sum())
    return cur, prev


def growth(cur: float, prev: float) -> float | None:
    if not prev:
        return None
    return cur / prev - 1


# =============================================================================
# Kohorty a přežití
# =============================================================================
def cohort_survival(gold: pd.DataFrame, max_years: int = 10) -> pd.DataFrame:
    """Podíl značek z ročníku vydání, které jsou po N letech stále aktivní."""
    d = gold.dropna(subset=["issued_at"]).copy()
    d["cohort"] = d["iss_year"]
    as_of = pd.Timestamp(d["issued_at"].max()).tz_localize(None).normalize()
    term = pd.to_datetime(d["terminated_at"]).dt.tz_localize(None)
    issued = pd.to_datetime(d["issued_at"]).dt.tz_localize(None)

    rows = []
    for cohort, idx in d.groupby("cohort").groups.items():
        sub_iss = issued.loc[idx]
        sub_term = term.loc[idx]
        n = len(idx)
        max_obs = int((as_of - sub_iss.min()).days // 365)
        for k in range(0, min(max_years, max_obs) + 1):
            cutoff = sub_iss + pd.to_timedelta(k * 365.25, unit="D")
            observable = cutoff <= as_of
            alive = observable & (sub_term.isna() | (sub_term > cutoff))
            denom = int(observable.sum())
            if denom < max(20, 0.5 * n):
                continue
            rows.append({"cohort": int(cohort), "year": k,
                         "alive": int(alive.sum()), "base": denom,
                         "rate": alive.sum() / denom})
    return pd.DataFrame(rows)


def survival_curve(episodes: pd.DataFrame, horizon_days: int = 3650) -> pd.DataFrame:
    """Kaplanův–Meierův odhad doby, po kterou značka zůstane na jednom vozidle."""
    d = episodes.dropna(subset=["issued_at"]).copy()
    as_of = pd.Timestamp(d["issued_at"].max()).normalize()
    dur = np.where(
        d["terminated_at"].notna(),
        (d["terminated_at"] - d["issued_at"]).dt.days,
        (as_of - d["issued_at"]).dt.days,
    )
    event = d["terminated_at"].notna().to_numpy()
    ok = (dur >= 0) & (dur <= horizon_days)
    dur, event = dur[ok].astype(int), event[ok]

    order = np.argsort(dur)
    dur, event = dur[order], event[order]
    n = len(dur)
    times, surv = [0], [1.0]
    s = 1.0
    at_risk = n
    i = 0
    while i < n:
        t = dur[i]
        j = i
        d_ev = 0
        while j < n and dur[j] == t:
            d_ev += int(event[j])
            j += 1
        censored_and_events = j - i
        if d_ev > 0 and at_risk > 0:
            s *= 1 - d_ev / at_risk
            times.append(int(t))
            surv.append(s)
        at_risk -= censored_and_events
        i = j
    return pd.DataFrame({"days": times, "survival": surv, "n_at_start": n})


# =============================================================================
# Koncentrace
# =============================================================================
def concentration(counts: pd.Series) -> dict:
    v = np.sort(counts.to_numpy(dtype=float))[::-1]
    total = v.sum()
    if total <= 0:
        return {}
    share = v / total
    cum = np.cumsum(share)
    hhi = float((share ** 2).sum())
    # Gini z Lorenzovy křivky (vzestupně)
    asc = np.sort(share)
    idx = np.arange(1, len(asc) + 1)
    gini = float((2 * (idx * asc).sum()) / (len(asc) * asc.sum()) - (len(asc) + 1) / len(asc))
    return {
        "hhi": hhi,
        "gini": gini,
        "top1": float(cum[0]),
        "top5": float(cum[min(4, len(cum) - 1)]),
        "top10": float(cum[min(9, len(cum) - 1)]),
        "n": int(len(v)),
        "n_for_half": int(np.searchsorted(cum, 0.5) + 1),
    }


def lorenz(counts: pd.Series) -> pd.DataFrame:
    v = np.sort(counts.to_numpy(dtype=float))[::-1]
    if v.sum() <= 0:
        return pd.DataFrame({"x": [0, 1], "y": [0, 1]})
    cum = np.cumsum(v) / v.sum()
    x = np.arange(1, len(v) + 1) / len(v)
    return pd.DataFrame({"x": np.r_[0, x], "y": np.r_[0, cum]})


# =============================================================================
# Sezónnost
# =============================================================================
def seasonality(df: pd.DataFrame, col_month: str, col_dow: str, col_hour: str) -> dict:
    out = {}
    m = df[col_month].dropna().astype(int).value_counts().sort_index()
    out["month"] = m.reindex(range(1, 13), fill_value=0)
    d = df[col_dow].dropna().astype(int).value_counts().sort_index()
    out["dow"] = d.reindex(range(0, 7), fill_value=0)
    h = df[col_hour].dropna().astype(int).value_counts().sort_index()
    out["hour"] = h.reindex(range(0, 24), fill_value=0)
    return out


# =============================================================================
# Nadreprezentace dvojice dimenzí
# =============================================================================
def lift_matrix(df: pd.DataFrame, row: str, col: str, min_row: int = 30,
                min_cell: int = 0) -> pd.DataFrame:
    """Index nadreprezentace (pozorováno / očekáváno) pro dvojici dimenzí.

    Hodnota 1,0 znamená, že se kategorie vyskytují nezávisle; nad 1 jsou
    kombinace častější, než by odpovídalo součinu okrajových podílů.
    `min_cell` vyprázdní buňky s příliš málo pozorováními — u nich by index
    byl jen šum a v heatmapě by přebil skutečné vzorce.
    """
    ct = pd.crosstab(df[row], df[col])
    ct = ct[ct.sum(axis=1) >= min_row]
    if ct.empty:
        return ct.astype(float)
    expected = np.outer(ct.sum(axis=1), ct.sum(axis=0)) / ct.values.sum()
    lift = pd.DataFrame(ct.values / expected, index=ct.index, columns=ct.columns)
    if min_cell:
        lift = lift.where(ct >= min_cell)
    return lift


def cell_counts(df: pd.DataFrame, row: str, col: str) -> pd.DataFrame:
    return pd.crosstab(df[row], df[col])


# =============================================================================
# Přechody značky mezi vozidly
# =============================================================================
def brand_transitions(episodes: pd.DataFrame, top_brands: int = 8) -> pd.DataFrame:
    """Značka RZ se přenáší z jednoho vozu na druhý — kam nejčastěji putuje?"""
    d = episodes.dropna(subset=["vehicle_brand"]).sort_values(["plate_id", "reserved_at"])
    d = d[["plate_id", "vehicle_brand", "reserved_at"]]
    d["next_brand"] = d.groupby("plate_id")["vehicle_brand"].shift(-1)
    tr = d.dropna(subset=["next_brand"])
    keep = tr["vehicle_brand"].value_counts().head(top_brands).index
    tr = tr.assign(
        src=np.where(tr["vehicle_brand"].isin(keep), tr["vehicle_brand"], "Ostatní"),
        dst=np.where(tr["next_brand"].isin(keep), tr["next_brand"], "Ostatní"),
    )
    return (tr.groupby(["src", "dst"], as_index=False).size()
              .rename(columns={"size": "n"}).sort_values("n", ascending=False))


# =============================================================================
# Kvalita dat
# =============================================================================
def completeness(df: pd.DataFrame, columns: list[str] | None = None) -> pd.DataFrame:
    cols = columns or list(df.columns)
    rows = []
    for c in cols:
        s = df[c]
        filled = int(s.notna().sum())
        if s.dtype == object:
            filled = int((s.notna() & (s.astype(str).str.strip() != "")).sum())
        rows.append({"sloupec": c, "vyplněno": filled,
                     "podíl": filled / len(df) if len(df) else np.nan,
                     "chybí": len(df) - filled})
    return pd.DataFrame(rows)


def anomaly_report(gold: pd.DataFrame, episodes: pd.DataFrame) -> pd.DataFrame:
    """Kontroly kvality s ověřeným verdiktem.

    Každý nález byl proti datům prověřen ručně: sloupec `verdikt` říká, zda jde
    o chování zdroje (a jaké), o vlastnost datového modelu, nebo o skutečnou
    chybu. `dopad` popisuje, co s tím dashboard dělá.
    """
    g, e = gold, episodes
    ng, ne = len(gold), len(episodes)
    rows: list[dict] = []

    def add(kontrola, n, base, verdikt, zavaznost, zjisteni, dopad):
        rows.append({
            "kontrola": kontrola, "počet": int(n),
            "podíl": (n / base) if base else np.nan,
            "verdikt": verdikt, "závažnost": zavaznost,
            "zjištění": zjisteni, "dopad": dopad,
        })

    moto7 = int(((g["plate_len"] == 7) & (g["vehicle_type"] == "Motocykl")).sum())
    n7 = int((g["plate_len"] == 7).sum())
    add("Značka nemá 8 znaků", n7 + int((~g["plate_len"].isin([7, 8])).sum()), ng,
        "Záměr — druhý povolený formát", "ok",
        f"Ze {n7} sedmiznakových značek jich {moto7} sedí na motocyklu. "
        "Napříč vozidly se známým typem má 99 % motocyklů 7 znaků a 99,9 % "
        "ostatních vozidel 8 — jde o menší motocyklovou tabulku, ne o anomálii.",
        "Formát je v dashboardu samostatná dimenze, ne příznak chyby. "
        "Sloupec `is_custom_format` v Gold vrstvě ve skutečnosti odlišuje "
        "automobil od motocyklu.")

    n_len_odd = int((~g["plate_len"].isin([7, 8])).sum())
    add("Značka mimo oba formáty", n_len_odd, ng,
        "Chyba zdroje", "critical",
        "Jediný záznam „PB250“ s pěti znaky — neodpovídá žádnému platnému formátu.",
        "Ponecháno v datech, ve filtru formátu vedeno jako anomálie.")

    n_neg = int((g["wait_days"] < 0).sum())
    add("Vydání předchází rezervaci", n_neg, ng,
        "Chování zdroje — pole se přepisuje", "warning",
        "U všech případů je `datum_rezervace` rovné datu ukončení, zatímco "
        "přidělení a vydání pocházejí z původní epizody. Zdroj tedy hodnotu "
        "rezervace přepisuje okamžikem, kdy se značka vrací do fondu.",
        "Vyloučeno z výpočtu mediánů (`wait_days_clean`), řádek zůstává.")

    n_long = int((g["wait_days"] > 730).sum())
    add("Čekání na vydání nad 2 roky", n_long, ng,
        "Nelze ověřit — plausibilní", "warning",
        "Kontrola historie ukazuje značky rezervované v roce 2016 a přidělené "
        "na vůz až po letech. Buď šlo o dlouhodobě drženou rezervaci, nebo "
        "o tentýž přepis data jako výše. Ze samotných dat nelze rozhodnout.",
        "Vyloučeno z mediánů, ponecháno v žebříčcích a v Průzkumníku.")

    n_hold = int((e["holding_days"] < 0).sum())
    add("Ukončení dříve než vydání", n_hold, ne,
        "Z větší části artefakt granularity", "warning",
        "Pole `datum_ukonceni` má ve 100 % případů čas 00:00:00 — zdroj u něj "
        "eviduje jen datum. Při rozdílu časových razítek vycházelo 501 epizod "
        f"záporně; po přepočtu na kalendářní dny jich zbývá {n_hold}.",
        "Dashboard počítá všechny doby v kalendářních dnech, stejně jako dbt.")

    dep = int((e["stored_at"].notna() & e["terminated_at"].isna()).sum())
    add("Uložení na RM bez ukončení", dep, ne,
        "Záměr — jde o konec platnosti záznamu", "ok",
        "U 97,6 % epizod se `datum_ulozeni_na_rm` přesně rovná datu rezervace "
        "následující epizody a jen 8 z 54 tisíc aktuálních záznamů ho má "
        "vyplněné. Pole tedy funguje jako `valid_to` řádku, ne jako fyzický depozit.",
        "Dashboard měří pauzu mezi vozy jako rozdíl ukončení a příštího vydání "
        "(`gap_days`), nikoli přes toto pole.")

    from .data import STAGING_COLUMNS

    stg_cols = [c for c in STAGING_COLUMNS if c in e.columns]
    dup_full = int(e.duplicated(subset=stg_cols).sum())
    dup_key = int(e.duplicated(subset=["plate_id", "reserved_at", "issued_at"]).sum())
    add("Epizody se shodným klíčem", dup_key, ne,
        "Denormalizace zdroje", "warning",
        f"Z toho {dup_full} řádků je zcela identických. Zbytek sdílí rezervaci "
        "i vydání, ale liší se vozidlem nebo datem ukončení — zdroj vede řádek "
        "na každé vozidlo a časy rezervace a vydání do nich kopíruje z posledního stavu.",
        "Analýzy nad životním cyklem to zohledňují; Gold vrstva díky "
        "deduplikaci na poslední stav zasažená není.")

    n_noassign = int((e["issued_at"].notna() & e["assigned_at"].isna()).sum())
    add("Vydáno bez přidělení k VIN", n_noassign, ne,
        "Skutečná nekonzistence", "warning",
        "Ojedinělé případy vynechaného mezikroku v evidenci úřadu; "
        "vydání i vozidlo jsou přitom vyplněné.",
        "Trychtýř tyto epizody započítá do kroku „Vydání“, do kroku "
        "„Přidělení“ nikoli — konverze mezi kroky proto může mírně přesáhnout 100 %.")

    n_noreg = int((g["registry_name"] == "Neuvedeno").sum())
    add("Chybí registrační místo", n_noreg, ng,
        "Neúplnost zdroje", "warning",
        f"Ve Staging vrstvě jde o {int(e['registry_name'].isna().sum())} řádků, "
        "z nich více než polovina pochází z roku 2016, tedy z náběhu registru. "
        "Ostatní pole (vozidlo, data) jsou přitom vyplněná.",
        "Vedeno jako samostatná kategorie „Neuvedeno“, z geografických "
        "žebříčků vyřazeno.")

    n_pre = int((e["terminated_at"] < pd.Timestamp("2016-01-01")).sum())
    add("Ukončení před vznikem registru", n_pre, ne,
        "Chyba zdroje", "critical",
        "Dva záznamy s datem ukončení v letech 1993 a 2015, přestože značka "
        "byla vydána až v roce 2017, resp. 2018. Jednoznačný překlep v datu.",
        "Křivka aktivního parku události ořezává na leden 2016, jinak by "
        "graf začínal prázdnou dekádou.")

    return pd.DataFrame(rows)


SEVERITY_ORDER = {"critical": 0, "warning": 1, "ok": 2}
SEVERITY_LABEL = {
    "critical": "chyba ve zdroji",
    "warning": "k prověření",
    "ok": "vysvětleno",
}

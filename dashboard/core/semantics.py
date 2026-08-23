"""Sémantická vrstva nad Gold tabulkou.

Obsahuje doménovou logiku, kterou by bylo drahé (nebo neohrabané) držet
v SQL: morfologii značky, dekódování leetspeaku, slovníkové tagování témat,
typologii vozidel a odvození oblasti z kódu registračního místa.
"""
from __future__ import annotations

import re
from collections import Counter

import numpy as np
import pandas as pd

from .config import BANNED_LETTERS  # noqa: F401 — re-export pro listy

# =============================================================================
# 1. Dekódování značky
# =============================================================================
# Značka na přání smí obsahovat jen číslice a písmena bez G, O, Q, W
# (omezení plyne z vyhlášky o registraci vozidel; v datech je ověřitelné —
# tato čtyři písmena se v registru nevyskytují ani jednou).
# Číslice proto často zastupují chybějící písmena i další vizuálně podobné znaky.
LEET_STRICT = {"0": "O", "6": "G"}                     # nahrazují ZAKÁZANÁ písmena
LEET_LOOSE = {
    "0": "O", "1": "I", "2": "Z", "3": "E", "4": "A",
    "5": "S", "6": "G", "7": "T", "8": "B", "9": "P",
}
_TBL_STRICT = str.maketrans(LEET_STRICT)
_TBL_LOOSE = str.maketrans(LEET_LOOSE)


def decode_strict(s: str) -> str:
    return s.translate(_TBL_STRICT)


def decode_loose(s: str) -> str:
    return s.translate(_TBL_LOOSE)


# =============================================================================
# 2. Tématický slovník (multi-label)
# =============================================================================
THEMES: dict[str, list[str]] = {
    "Ego a status": [
        "BOSS", "KING", "QUEEN", "LORD", "CHIEF", "MASTER", "ELITE", "PRIME",
        "TOPGUN", "LEGEND", "ALPHA", "SIGMA", "WINNER", "CHAMP", "FIRST",
        "NUMBER1", "ORIGIN", "UNIQUE", "PERFEC", "ROYAL", "NOBLE", "SEFIK", "REBEL",
        "PANBUH", "BOHEM", "VIPVIP", "PRESID", "TITAN", "IMPERI", "MAJOR",
    ],
    "Peníze a byznys": [
        "CASH", "MONEY", "PENIZE", "RICH", "BOHATY", "MILION", "PROFIT",
        "BANKA", "INVEST", "BROKER", "TRADER", "BURZA", "DIVIDE", "EURO",
        "DOLAR", "KORUNA", "BIZNIS", "FIRMA", "CEOCEO", "STARTU",
    ],
    "Rychlost a tuning": [
        "FAST", "SPEED", "RACE", "RACING", "RALLY", "DRIFT", "TURBO", "NITRO",
        "BOOST", "POWER", "TUNING", "STANCE", "SLAMMD", "LOWLOW", "APEX",
        "REDLIN", "GEARS", "SHIFT", "LAUNCH", "TRACK", "CIRCUI", "QUATTR",
        "BITURB", "SUPERC", "HORSES", "TORQUE", "BURNOU", "DRAG", "SPRINT",
    ],
    "Motory a auta": [
        "DIESEL", "BENZIN", "ELEKTR", "TESLA", "HYBRID", "MOTOR", "ENGINE",
        "PISTON", "GARAGE", "AUTO", "AUTIC", "CARCAR", "COUPE", "CABRIO",
        "ROADST", "TRUCK", "KAMION", "VETERA", "OLDTIM", "YOUNGT", "JDMJDM",
        "MUSCLE", "PICKUP", "OFFROA", "TERENA", "CARAVA", "CAMPER", "OBYTNY",
    ],
    "Jména a rodina": [
        "PETR", "PAVEL", "TOMAS", "MARTIN", "JAKUB", "LUKAS", "DAVID", "MICHAL",
        "JIRKA", "HONZA", "JANEK", "MILAN", "ROMAN", "RADEK", "MAREK", "ADAM",
        "FILIP", "VOJTA", "STEPAN", "MATEJ", "DANIEL", "PATRIK", "ONDRA",
        "ANNA", "JANA", "EVA", "LUCKA", "TEREZA", "KATKA", "PETRA", "MARKET",
        "VERCA", "BARBOR", "KRISTY", "NIKOLA", "MICHAE", "MONIKA", "DENISA",
        "MAMINK", "TATINE", "BABICK", "RODINA", "FAMILY", "SESTRA", "BRATR",
        "SYNEK", "DCERKA", "BABY", "KIDS", "MAMA", "TATA",
    ],
    "Láska a emoce": [
        "LOVE", "LASKA", "MILUJI", "MILUJU", "SRDCE", "HEART", "KISS", "PUSA",
        "HONEY", "SWEET", "ANGEL", "ANDEL", "DREAM", "SNENI", "HAPPY", "STESTI",
        "SMILE", "USMEV", "PEACE", "FREE", "SVOBOD", "RADOST", "SUNNY",
    ],
    "Zvířata": [
        "DOG", "PES", "KOCKA", "CAT", "HORSE", "KUN", "WOLF", "VLK", "TIGER",
        "TYGR", "BEAR", "MEDVED", "LION", "LEV", "EAGLE", "OREL", "FALCON",
        "SOKOL", "HAWK", "SHARK", "ZRALOK", "SNAKE", "HAD", "PANTHE", "PUMA",
        "COBRA", "RAVEN", "KRKAVE", "BULL", "MUSTAN", "STALIO", "BEAST",
        "MONKEY", "PANDA", "LISKA", "SOKOL", "JEZEK", "SOVA",
    ],
    "Jídlo a pití": [
        "PIVO", "BEER", "PILSNE", "BIRELL", "RUM", "VODKA", "WHISKY", "SLIVO",
        "BECHER", "VINO", "WINE", "KAFE", "CAFE", "KAVA", "COFFEE", "MASO",
        "GULAS", "SVICKO", "KNEDLI", "PAREK", "BUCHTY", "DORT", "CUKRAR",
        "PIZZA", "BURGER", "SUSHI", "KEBAB", "STEAK", "GRIL", "CHILLI",
        "HONEYB", "MEDMED", "CHLEBA", "SYRSYR",
    ],
    "Sport": [
        "SPARTA", "SLAVIA", "BANIK", "KOMETA", "SIGMA", "VIKTOR", "BOHEMK",
        "SPORT", "FOTBAL", "HOKEJ", "HOCKEY", "SOCCER", "TENIS", "TENNIS",
        "GOLF", "SQUASH", "BIKE", "KOLO", "CYKLO", "ENDURO", "MOTOKR", "SKIING",
        "SNOWBO", "SURFER", "FITNES", "GYMGYM", "CROSSF", "RUNNER", "MARATO",
        "TRIATL", "BOXER", "JUDO", "KARATE", "MMAMMA", "YOGA", "FISHER",
        "RYBAR", "LOVEC", "HUNTER",
    ],
    "Hudba, film a pop": [
        "METAL", "ROCK", "PUNK", "TECHNO", "HIPHOP", "RAPPER", "DISCO",
        "JAZZ", "BLUES", "REGGAE", "DJDJDJ", "BEATS", "MUSIC", "HUDBA",
        "GUITAR", "KYTARA", "PIANO", "DRUMS", "BATMAN", "JOKER", "MATRIX",
        "JEDI", "YODA", "VADER", "MARVEL", "HOBBIT", "GANDAL", "POKEMO",
        "SIMPSO", "NETFLI", "STARWA", "AVENGE", "SPIDER", "SUPERM", "BONDOO",
    ],
    "IT a technika": [
        "JAVA", "PYTHON", "LINUX", "HACKER", "CODER", "CODE", "ADMIN", "ROOT",
        "SUDO", "DEBUG", "ERROR", "NULL", "BYTE", "PIXEL", "SERVER", "CLOUD",
        "CRYPTO", "BITCOI", "ETHERE", "BLOCKC", "DIGITA", "ROBOT", "LASER",
        "TESLAA", "NEURON", "MATRIX", "DATABA", "GAMER", "GAMING", "ESPORT",
    ],
    "Profese": [
        "DOCTOR", "DOKTOR", "MUDR", "JUDR", "INGING", "ZUBAR", "DENTIS",
        "LAWYER", "ADVOKA", "PILOT", "LETEC", "TAXI", "UBER", "KURYR",
        "STAVBA", "ZEDNIK", "TESAR", "MALIR", "KADERN", "BARBER", "MASER",
        "KOUCUJ", "TRENER", "UCITEL", "SESTRA", "HASIC", "POLICI", "VOJAK",
        "FARMAR", "SEDLAK", "REALIT", "MAKLER", "FOTOGR", "DESIGN", "ARCHIT",
    ],
    "Humor a provokace": [
        "SORRY", "PARDON", "UPSUPS", "HAHA", "LOLLOL", "CAUKY", "AHOJ",
        "NAZDAR", "BYEBYE", "CATCHM", "POMALU", "NESPEC", "JEDEME", "TAKJED",
        "NEVIM", "MOZNA", "PROC", "JOJOJO", "NENENE", "SUPER", "FAKEFA",
        "KLIDNE", "DOBRE", "POHODA", "VPOHOD", "SMEJKO", "PRUSER",
    ],
    "Temná strana": [
        "HELL", "DEVIL", "DEMON", "SATAN", "LUCIFE", "EVIL", "DARK", "TEMNO",
        "SMRT", "DEATH", "KILLER", "ZABIJA", "SKULL", "LEBKA", "GHOST",
        "DUCH", "ZOMBIE", "VAMPIR", "CHAOS", "PEKLO", "BLACK", "NOIR",
        "SHADOW", "STIN", "VENOM", "TOXIC", "BADBOY", "OUTLAW", "PIRAT",
    ],
    "Místa a cestování": [
        "PRAHA", "PRAGUE", "BRNO", "OSTRAVA", "PLZEN", "ZLIN", "OLOMOU",
        "LIBERE", "MORAVA", "CECHY", "SLEZSK", "CESKO", "CZECH", "SLOVAK",
        "EUROPE", "AMERIC", "AFRIKA", "ASIA", "ITALIA", "ESPANA", "PARIS",
        "LONDON", "BERLIN", "VIENNA", "DUBAI", "MIAMI", "VEGAS", "TRAVEL",
        "CESTA", "ROADTR", "NOMAD", "EXPLOR", "SAFARI", "OCEAN", "MORE",
        "HORY", "ALPY", "TATRY", "SUMAVA", "BESKYD", "KRKONO",
    ],
}

# Sada slov → téma (pro rychlé vyhledání).
# Slova kratší než 4 znaky se ignorují — na 7–8 znakové značce by generovala
# příliš mnoho náhodných shod uvnitř delších řetězců.
MIN_WORD_LEN = 4
WORD_TO_THEME: dict[str, str] = {}
for theme, words in THEMES.items():
    for w in words:
        if len(w) >= MIN_WORD_LEN:
            WORD_TO_THEME.setdefault(w, theme)

ALL_WORDS = sorted(WORD_TO_THEME.keys(), key=len, reverse=True)
ALL_THEMES = sorted(set(WORD_TO_THEME.values()))
_WORD_RE = re.compile("|".join(re.escape(w) for w in ALL_WORDS)) if ALL_WORDS else None

CZECH_FIRST_NAMES = {
    w for w in THEMES["Jména a rodina"] if len(w) >= 4
}


# =============================================================================
# 3. Typologie vozidel
# =============================================================================
MOTO_BRANDS = {
    "HARLEY-DAVIDSON", "YAMAHA", "DUCATI", "KAWASAKI", "PIAGGIO", "TRIUMPH",
    "KTM", "APRILIA", "MOTO GUZZI", "MV AGUSTA", "INDIAN", "ROYAL ENFIELD",
    "VESPA", "JAWA", "SIMSON", "HUSQVARNA", "BENELLI", "SYM", "KYMCO",
    "BUELL", "VICTORY", "CFMOTO", "ZONTES", "SUPER SOCO", "NIU", "SEGWAY",
    "CAN-AM", "BRP", "POLARIS", "GAS GAS", "BETA", "SHERCO", "SWM", "MASH",
    "HYOSUNG", "DAELIM", "MOTORHISPANIA", "RIEJU", "PEUGEOT MOTOCYCLES",
}
MOTO_KEYWORDS = ("MOTO", "SCOOTER", "SKUTR", "MOPED", "QUAD", "ATV")

TRUCK_BRANDS = {
    "MAN", "SCANIA", "DAF", "IVECO", "TATRA", "AVIA", "LIAZ", "SETRA",
    "NEOPLAN", "SOR", "IRISBUS", "KAROSA", "SOLARIS", "VOLVO TRUCK",
    "RENAULT TRUCKS", "FREIGHTLINER", "KENWORTH", "PETERBILT", "WESTERN STAR",
    "MERCEDES-BENZ TRUCKS", "ZETOR", "JOHN DEERE", "NEW HOLLAND", "CLAAS",
    "FENDT", "CASE IH", "MASSEY FERGUSON", "DEUTZ-FAHR", "KUBOTA", "JCB",
}
CAMPER_BRANDS = {
    "ADRIA", "HYMER", "KNAUS", "DETHLEFFS", "BURSTNER", "WEINSBERG", "CHAUSSON",
    "RAPIDO", "CARTHAGO", "LMC", "SUNLIGHT", "ETRUSCO", "ELDDIS", "BENIMAR",
    "CHALLENGER", "PILOTE", "MOBILVETTA", "LAIKA", "NIESMANN+BISCHOFF",
    "FENDT-CARAVAN", "TABBERT", "HOBBY", "CARAVELAIR", "ERIBA",
}
PREMIUM_BRANDS = {
    "MERCEDES-BENZ", "BMW", "AUDI", "PORSCHE", "LEXUS", "JAGUAR", "LAND ROVER",
    "MASERATI", "FERRARI", "LAMBORGHINI", "BENTLEY", "ROLLS-ROYCE", "ASTON MARTIN",
    "MCLAREN", "TESLA", "VOLVO", "MERCEDES-AMG", "ALPINA", "GENESIS", "CADILLAC",
    "LINCOLN", "INFINITI", "ACURA", "ALFA ROMEO", "MINI", "LOTUS", "MORGAN",
    "BUGATTI", "KOENIGSEGG", "PAGANI", "POLESTAR", "LUCID", "RIVIAN",
}


def classify_vehicle_type(brand, model) -> str:
    if brand is None or (isinstance(brand, float) and np.isnan(brand)) or not str(brand).strip():
        return "Neuvedeno"
    b = str(brand).upper().strip()
    m = "" if model is None or (isinstance(model, float) and np.isnan(model)) else str(model).upper()
    if b in MOTO_BRANDS or any(k in b for k in MOTO_KEYWORDS):
        return "Motocykl"
    if b in CAMPER_BRANDS or "OBYTN" in m or "CAMPER" in m or "CARAVAN" in m:
        return "Obytný vůz / karavan"
    if b in TRUCK_BRANDS:
        return "Nákladní / užitkové"
    if b in {"BRP", "SEA-DOO", "LINHAI", "TGB", "ARCTIC CAT"}:
        return "Motocykl"
    return "Osobní automobil"


# =============================================================================
# 4. Morfologie značky
# =============================================================================
def max_run(s: str) -> int:
    best = run = 1
    for i in range(1, len(s)):
        run = run + 1 if s[i] == s[i - 1] else 1
        best = max(best, run)
    return best if s else 0


_SEQ_UP = "0123456789"
_SEQ_ALPHA = "ABCDEFHIJKLMNPRSTUVXYZ"   # bez G, O, Q, W


def is_sequential(s: str) -> bool:
    if len(s) < 4:
        return False
    for base in (_SEQ_UP, _SEQ_UP[::-1], _SEQ_ALPHA, _SEQ_ALPHA[::-1]):
        if s in base:
            return True
    return False


_YEAR_RE = re.compile(r"(19[5-9]\d|20[0-4]\d)")
_DATE_RE = re.compile(r"^(0[1-9]|[12]\d|3[01])(0[1-9]|1[0-2])(19|20)\d\d$")


WORD_SEP = "|"


def split_words(value) -> list[str]:
    """Rozdělí uložený seznam slov zpátky na položky.

    Slova se v rámci drží jako řetězec oddělený svislítkem, ne jako Python
    seznam — u 54 tisíc řádků je to rozdíl několika megabajtů v paměti
    a serializované cache.
    """
    if not value or not isinstance(value, str):
        return []
    return value.split(WORD_SEP)


def detect_words(variants: tuple[str, ...]) -> list[str]:
    """Vrátí seznam slovníkových slov nalezených v některé z dekódovaných variant."""
    if _WORD_RE is None:
        return []
    hits: list[str] = []
    for v in variants:
        for m in _WORD_RE.finditer(v):
            w = m.group(0)
            if w not in hits:
                hits.append(w)
    return hits


def enrich_plates(df: pd.DataFrame, col: str = "plate_id") -> pd.DataFrame:
    """Přidá morfologické a sémantické atributy značky. Vrací NOVÝ DataFrame."""
    out = df.copy()
    p = out[col].fillna("").astype(str)

    out["plate_len"] = p.str.len()
    out["n_digits"] = p.str.count(r"\d")
    out["n_letters"] = out["plate_len"] - out["n_digits"]
    out["digit_share"] = np.where(out["plate_len"] > 0, out["n_digits"] / out["plate_len"], np.nan)
    out["n_unique_chars"] = p.map(lambda s: len(set(s)))
    out["max_run"] = p.map(max_run)

    dec_strict = p.map(decode_strict)
    dec_loose = p.map(decode_loose)
    out["decoded_strict"] = dec_strict
    out["decoded_loose"] = dec_loose

    # Kolik číslic reálně zastupuje ZAKÁZANÉ písmeno (0→O, 6→G)
    out["n_banned_subst"] = p.str.count(r"[06]")
    out["uses_banned_subst"] = out["n_banned_subst"] > 0
    # Leet skóre = podíl číslic, které mají písmenný protějšek
    out["leet_score"] = np.where(
        out["plate_len"] > 0,
        p.str.count(r"[0123456789]") / out["plate_len"].where(out["plate_len"] > 0),
        np.nan,
    )

    out["is_palindrome"] = p.map(lambda s: len(s) >= 4 and s == s[::-1])
    out["is_all_digits"] = p.str.fullmatch(r"\d+").fillna(False)
    out["is_sequential"] = p.map(is_sequential)
    out["has_triple"] = out["max_run"] >= 3
    out["has_quad"] = out["max_run"] >= 4
    out["contains_year"] = p.map(lambda s: bool(_YEAR_RE.search(s)))
    out["is_date_like"] = p.map(lambda s: bool(_DATE_RE.match(s)))

    words = [detect_words((a, b)) for a, b in zip(dec_strict, dec_loose)]
    themes = [sorted({WORD_TO_THEME[w] for w in ws}) for ws in words]
    structural = out["has_triple"] | out["is_palindrome"] | out["is_sequential"]
    out["words"] = [WORD_SEP.join(ws) for ws in words]
    out["n_words"] = np.fromiter((len(w) for w in words), dtype="int16", count=len(words))
    out["primary_theme"] = [t[0] if t else ("Vzory a čísla" if r else "Nezařazeno")
                            for t, r in zip(themes, structural)]
    out["has_theme"] = out["n_words"] > 0
    out["has_first_name"] = [any(w in CZECH_FIRST_NAMES for w in ws) for ws in words]

    return out


def char_position_matrix(plates: pd.Series, length: int = 8) -> pd.DataFrame:
    """Matice četností znak × pozice pro značky dané délky."""
    sub = plates[plates.str.len() == length]
    counts: dict[int, Counter] = {i: Counter() for i in range(length)}
    for s in sub:
        for i, ch in enumerate(s):
            counts[i][ch] += 1
    chars = sorted({c for cnt in counts.values() for c in cnt})
    mat = pd.DataFrame(
        [[counts[i].get(ch, 0) for i in range(length)] for ch in chars],
        index=chars,
        columns=[f"{i + 1}." for i in range(length)],
    )
    return mat


def word_frequency(df: pd.DataFrame) -> pd.DataFrame:
    """Četnost jednotlivých slovníkových slov + jejich téma."""
    cnt = Counter()
    for value in df["words"]:
        for w in split_words(value):
            cnt[w] += 1
    if not cnt:
        return pd.DataFrame(columns=["word", "theme", "n"])
    out = pd.DataFrame({"word": list(cnt), "n": list(cnt.values())})
    out["theme"] = out["word"].map(WORD_TO_THEME)
    return out.sort_values("n", ascending=False).reset_index(drop=True)

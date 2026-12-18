import io
import time
import pandas as pd
import requests
import unicodedata

if 'data_loader' not in globals():
    from mage_ai.data_preparation.decorators import data_loader

SOURCE_URL = 'https://download.dataovozidlech.cz/seznamrzp'
# (spojení, čtení) v sekundách; soubor má kolem 10 MB
TIMEOUT = (15, 180)
ATTEMPTS = 3
# Sloupec, bez kterého nemá smysl pokračovat (primární klíč zdroje)
KEY_COLUMN = 'cislo_rzp'


def remove_accents(input_str):
    nfkd_form = unicodedata.normalize('NFKD', input_str)
    return "".join([c for c in nfkd_form if not unicodedata.combining(c)])


def download(url, attempts=ATTEMPTS, timeout=TIMEOUT):
    """Stáhne zdroj s opakováním: portál občas vrátí chybu nebo spojení utne."""
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=timeout)
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            if attempt == attempts:
                raise
            wait = 30 * attempt
            print(f"Pokus {attempt}/{attempts} selhal ({exc}), další za {wait} s")
            time.sleep(wait)


@data_loader
def load_data_from_api(*args, **kwargs):
    url = SOURCE_URL

    print(f"Stahuji data z: {url}")
    response = download(url)

    # Zdroj je v cp1250; čte se z bajtů, aby kódování nezáviselo na odhadu requests
    df = pd.read_csv(io.BytesIO(response.content), sep=';', encoding='cp1250')

    # 1. Odstranění diakritiky z názvů sloupců
    # 2. Nahrazení mezer a divných znaků podtržítkem
    # 3. Převedení na malá písmena
    new_columns = []
    for col in df.columns:
        clean_name = remove_accents(col)
        clean_name = clean_name.replace(' ', '_').replace('.', '').replace('(', '').replace(')', '').replace('/', '_')
        new_columns.append(clean_name.lower())

    df.columns = new_columns

    if df.empty or KEY_COLUMN not in df.columns:
        raise ValueError(f"Zdroj vrátil neočekávaný obsah: {len(df)} řádků, sloupce {df.columns.tolist()[:5]}")

    print(f"Staženo {len(df)} řádků. Sloupce upraveny na: {df.columns.tolist()[:5]}...")  # Ukázka prvních 5
    return df

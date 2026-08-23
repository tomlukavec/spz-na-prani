import io
import pandas as pd
import requests
import unicodedata

if 'data_loader' not in globals():
    from mage_ai.data_preparation.decorators import data_loader

def remove_accents(input_str):
    nfkd_form = unicodedata.normalize('NFKD', input_str)
    return "".join([c for c in nfkd_form if not unicodedata.combining(c)])

@data_loader
def load_data_from_api(*args, **kwargs):
    url = 'https://download.dataovozidlech.cz/seznamrzp'
    
    print(f"Stahuji data z: {url}")
    response = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'})
    response.raise_for_status()
    
    # Načtení s kódováním cp1250 (pro česká data)
    df = pd.read_csv(io.StringIO(response.text), sep=';', encoding='cp1250')
    
    # 1. Odstranění diakritiky z názvů sloupců
    # 2. Nahrazení mezer a divných znaků podtržítkem
    # 3. Převedení na malá písmena
    new_columns = []
    for col in df.columns:
        clean_name = remove_accents(col)
        clean_name = clean_name.replace(' ', '_').replace('.', '').replace('(', '').replace(')', '').replace('/', '_')
        new_columns.append(clean_name.lower())
    
    df.columns = new_columns
    
    print(f"Sloupce upraveny na: {df.columns.tolist()[:5]}...") # Ukázka prvních 5
    return df
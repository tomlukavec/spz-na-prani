from mage_ai.data_preparation.shared.secrets import get_secret_value
from mage_ai.io.bigquery import BigQuery
import pandas as pd
import json

if 'data_exporter' not in globals():
    from mage_ai.data_preparation.decorators import data_exporter

@data_exporter
def export_data_to_bigquery(df_input, **kwargs) -> None:
    # 1. Převod na DataFrame
    df = pd.DataFrame(df_input) if isinstance(df_input, list) else df_input

    # 2. POJISTKA: Nahradíme prázdná místa za prázdný řetězec, až pak převedeme na text
    df = df.fillna('').astype(str) 

    # 3. Načtení klíče ze souboru keys
    key_path = '/home/src/keys/bigquery_key.json'
    with open(key_path) as f:
        credentials_info = json.load(f)

    # 4. Kompletní cesta k tabulce včetně projektu
    table_id = 'your-gcp-project.spz_00.spz_raw'

    print(f"Startuji RAW export do: {table_id}")
    
    # Použijeme čisté řešení přes Mage.ai BigQuery IO
    BigQuery(credentials_mapping=credentials_info).export(
        df,
        table_id,
        if_exists='replace',    
        create_dataset=True     
    )
    
    print("Export úspěšně dokončen.")
    return df

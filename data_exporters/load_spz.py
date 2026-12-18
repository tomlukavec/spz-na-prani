from mage_ai.io.bigquery import BigQuery
import pandas as pd
import json
import os

if 'data_exporter' not in globals():
    from mage_ai.data_preparation.decorators import data_exporter

# Projekt se bere z project_id v servisním klíči, takže není potřeba nic
# nastavovat. GCP_PROJECT_ID (prostředí nebo proměnná pipeline) ho jen přebije.
KEY_PATH_DEFAULT = '/home/src/keys/bigquery_key.json'
RAW_TABLE = 'spz_00.spz_raw'
# Pojistka: když nový stav zdroje spadne proti tomu v BigQuery o víc než 10 %,
# pipeline skončí chybou a RAW tabulku nepřepíše.
MAX_ROW_DROP = 0.10


def _project_id(credentials_info, kwargs):
    return (os.getenv('GCP_PROJECT_ID')
            or kwargs.get('GCP_PROJECT_ID')
            or credentials_info.get('project_id'))


def _guard_row_count(credentials_info, table_id, new_rows):
    """Porovná počet řádků s tabulkou z minulého běhu (metadata, žádný dotaz)."""
    from google.cloud import bigquery
    from google.api_core.exceptions import NotFound

    client = bigquery.Client.from_service_account_info(credentials_info)
    try:
        previous = client.get_table(table_id).num_rows or 0
    except NotFound:
        print(f"{table_id} zatím neexistuje, kontrola počtu řádků se přeskakuje.")
        return
    if previous and new_rows < previous * (1 - MAX_ROW_DROP):
        raise ValueError(
            f"Zdroj má {new_rows} řádků, minulý běh {previous}: pokles o víc než "
            f"{MAX_ROW_DROP:.0%}. RAW se nepřepisuje, zkontroluj zdroj."
        )
    print(f"Kontrola počtu řádků v pořádku: {previous} -> {new_rows}")


@data_exporter
def export_data_to_bigquery(df_input, **kwargs) -> None:
    # 1. Převod na DataFrame
    df = pd.DataFrame(df_input) if isinstance(df_input, list) else df_input

    # 2. POJISTKA: Nahradíme prázdná místa za prázdný řetězec, až pak převedeme na text
    df = df.fillna('').astype(str)

    # 3. Načtení klíče (výchozí cesta odpovídá Mage na VPS)
    key_path = os.getenv('GOOGLE_SERVICE_ACC_KEY_FILEPATH', KEY_PATH_DEFAULT)
    with open(key_path) as f:
        credentials_info = json.load(f)

    # 4. Kompletní cesta k tabulce včetně projektu
    project_id = _project_id(credentials_info, kwargs)
    if not project_id:
        raise ValueError("Chybí GCP projekt: klíč nemá project_id, nastav GCP_PROJECT_ID.")
    table_id = f'{project_id}.{RAW_TABLE}'

    _guard_row_count(credentials_info, table_id, len(df))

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

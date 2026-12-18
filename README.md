# SPZ na přání 🇨🇿

Datová pipeline a analytický dashboard nad otevřenými daty Ministerstva dopravy ČR
o **registračních značkách na přání**. Od ledna 2016 si řidič může koupit vlastní
text na značku — za deset let jich vzniklo přes 54 tisíc.

Projekt má dvě části: **ETL** (Mage.ai + dbt + BigQuery, medailonová architektura)
a **dashboard** (Streamlit, jedenáct listů).

---

## Rychlý start — jen dashboard

Dashboard funguje **bez jakýchkoli přihlašovacích údajů**. V repozitáři je
parquet snímek všech tří vrstev (`dashboard/.cache/`, ~10 MB), takže se spustí
okamžitě a offline.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run dashboard/app.py
```

Podrobnosti k dashboardu: [`dashboard/README.md`](dashboard/README.md).

Dashboard se drží pod **50 MB dat v paměti** (RSS ~450 MB včetně pandas,
plotly a Streamlitu), aby se vešel do 1 GB free tieru Streamlit Cloudu.
Surové vrstvy se po odvození nedrží — na listu kvality z nich stačí
předpočítané souhrny.

Výchozí je tmavý režim; přepnout jde v nabídce **⋮** vpravo nahoře
(System, Light, Dark).

### Nasazení na Streamlit Community Cloud

1. [share.streamlit.io](https://share.streamlit.io) → **New app**
2. Repository: tento repozitář · Branch: `main` · **Main file path: `dashboard/app.py`**
3. Deploy

Žádné secrets nastavovat nemusíš — aplikace si vystačí s parquet snímkem.
Volitelné secrets (App settings → Secrets) zapnou živá data a měření hledání:

```toml
gcp_project = "tvuj-projekt"
ga4_measurement_id = "G-XXXXXXX"      # volitelné, měření hledaných značek
ga4_api_secret = "..."                # Measurement Protocol API secret

[gcp_service_account]                 # jen čtení: BigQuery Data Viewer + Job User
type = "service_account"
# ... obsah JSON klíče
```

---

## Architektura ETL

```
Portál dopravy  →  RAW (spz_00)  →  Staging (spz_10)  →  Marts (spz_20)  →  Dashboard
   CSV, cp1250       Mage.ai            dbt                  dbt              Streamlit
```

### 1. Extrakce — `data_loaders/extract_spz.py`

Stáhne CSV (~10 MB) z `download.dataovozidlech.cz/seznamrzp`, načte ho
v kódování `cp1250` a normalizuje názvy sloupců (odstranění diakritiky,
mezer a speciálních znaků přes `unicodedata`).

### 2. RAW vrstva — `data_exporters/load_spz.py`

Import do `spz_00.spz_raw`. Všechny hodnoty jdou do BigQuery jako `STRING`
a `NaN` se převádí na prázdný řetězec — jinak by se do skladu dostal text
„nan“. RAW vrstva je tedy věrný log zdroje, bez interpretace.

### 3. Staging — `dbt/models/staging/transform_spz.sql`

Typování a čištění. České datum `DD.MM.YYYY H:MM:SS` se parsuje pomocí
`SAFE.PARSE_TIMESTAMP`, prázdné řetězce a texty `None` / `nan` se přes
zanořený `NULLIF` mění na skutečné `NULL`.

Granularita: **jedna epizoda značky** — jedna značka na jednom vozidle
v jednom období.

### 4. Marts — `dbt/models/marts/spz_overview.sql`

Golden record. `QUALIFY ROW_NUMBER() OVER (PARTITION BY plate_id ...) = 1`
ponechá poslední stav každé značky, takže tabulka odpovídá otázce „kolik
existuje značek“. Dále přidává:

- **dekódování textu** — `TRANSLATE` převádí číslice na vizuálně podobná
  písmena (`B055` → `BOSS`),
- **kategorizaci** obsahu značky přes RegEx,
- odvozené příznaky `is_currently_active`, `days_to_issue`.

> **Pozor na granularitu.** Gold vrstva je deduplikovaná, takže *nevidí
> historii*. Otázky typu „jak dlouho značka vydrží na autě“ nebo „kam se
> stěhuje“ se musí ptát Staging vrstvy. Dashboard proto používá obě.

---

## Co se v datech ukázalo

- **Písmena G, O, Q a W** se na značku na přání použít nesmí. V celém registru
  není jediný jejich výskyt — a proto je **nula nejčastější znak databáze**,
  častější než kterékoli písmeno. Kdo chce napsat `BOSS`, napíše `B0SS`.
- **Sedmiznakový formát není chyba** — 99 % motocyklů má o znak kratší tabulku
  než automobily.
- **Pole `datum_ulozeni_na_rm` není depozit**, ale konec platnosti záznamu
  (`valid_to`). U 97,6 % epizod se rovná datu rezervace té následující.
- **Pondělí a středa** drží 57 % všech rezervací — klasické úřední dny.
  V datech je vidět i pauza na oběd.
- Nejprodávanější **Škoda je v registru až třetí**, před ní Mercedes-Benz a BMW.

Ověření všech deseti kontrol datové kvality včetně důkazů je na listu
*Datový model a kvalita*.

---

## Vlastní prostředí (celá pipeline)

Pro spuštění ETL potřebuješ vlastní projekt v Google Cloud.

1. Vytvoř service account s rolí *BigQuery Data Editor* a stáhni JSON klíč.
2. Ulož ho jako `keys/bigquery_key.json` (celá složka je v `.gitignore`;
   šablona je v `keys/bigquery_key.example.json`).
3. Zkopíruj `io_config.yaml.example` → `io_config.yaml`.
4. Zkopíruj `dbt/profiles.example.yml` → `dbt/profiles.yml` a doplň v něm
   svůj projekt.
5. Spusť pipeline v Mage.ai (obsahuje i dbt modely).

Žádné proměnné prostředí nejsou potřeba: exportér si projekt vezme
z `project_id` v klíči a dbt z `profiles.yml`. `GCP_PROJECT_ID` jde použít jen
jako volitelné přebití.

Dashboard si identifikátor projektu nikdy nedrží v kódu — bere ho z proměnné
`SPZ_BQ_PROJECT`, ze `st.secrets`, nebo z `project_id` v servisním klíči.

---

## Automatický denní refresh

Pipeline běží v Mage.ai na VPS a dashboard čte BigQuery přímo:

1. **Mage (Docker na VPS)** spouští pipeline podle
   `pipelines/mdcr_registrace_značek/triggers.yaml` každý den v 04:30 UTC.
   Stačí klíč v `keys/bigquery_key.json` a kontejner s `restart: unless-stopped`.
2. **Extrakce** zkusí stažení až třikrát; **exportér** odmítne přepsat RAW,
   když počet řádků proti minulému běhu spadne o víc než 10 %.
3. **dbt** přestaví Staging a Marts.
4. **Streamlit Cloud** se servisním klíčem v secrets (`[gcp_service_account]`)
   čte všechny tři vrstvy
   z BigQuery a drží je v cache 6 hodin; když BigQuery selže, spadne na parquet
   snímek v repozitáři. Hlavička Přehledu ukazuje, k jakému dni data jsou.

BigQuery bez billing účtu (sandbox) maže tabulky po 60 dnech; s denním
refreshem se tabulky obnovují, ale bezpečnější je billing zapnout a výchozí
expiraci datasetů zrušit.

---

## Zdroj dat

[Portál dopravy — Data o vozidlech](https://www.dataovozidlech.cz),
Ministerstvo dopravy ČR. Otevřená data, sada *Seznam RZ na přání*.

# Dashboard — SPZ na přání

Streamlit aplikace nad třívrstvým modelem v BigQuery (`spz_00` → `spz_10` → `spz_20`).
Jedenáct listů ve třech úrovních: příběh, detailní analýza a datová vrstva.

## Spuštění

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
streamlit run dashboard/app.py
```

Aplikace poběží na `http://localhost:8501`.

### Přístup k datům

Dashboard hledá přihlašovací údaje v tomto pořadí:

1. `st.secrets["gcp_service_account"]` — pro nasazení na Streamlit Community Cloud
2. `GOOGLE_APPLICATION_CREDENTIALS` — cesta k servisnímu klíči
3. `keys/bigquery_key.json` — lokální klíč v repozitáři
4. Application Default Credentials (`gcloud auth application-default login`)

Po prvním načtení se všechny tři vrstvy uloží do `dashboard/.cache/*.parquet`
(≈ 10 MB). Další starty jsou pak okamžité a offline. Tlačítko **Obnovit z BigQuery**
v postranním panelu cache přepíše.

## Struktura

```
dashboard/
├── app.py                 vstupní bod, navigace, postranní panel
├── core/
│   ├── config.py          identifikátory tabulek, oblasti, konstanty domény
│   ├── data.py            načtení vrstev, cache, odvozené sloupce
│   ├── semantics.py       slovník témat, morfologie značky, typologie vozidel
│   ├── metrics.py         trychtýř, kohorty, přežití, koncentrace, kontroly kvality
│   ├── charts.py          stavebnice grafů se sjednocenou anatomií
│   ├── theme.py           světlá i tmavá paleta, plotly šablona, CSS
│   ├── appearance.py      přepínač vzhledu a detekce systémového režimu
│   ├── ui.py              KPI dlaždice, žebříčky, vykreslení SPZ, formátování
│   ├── filters.py         globální filtry v postranním panelu
│   ├── context.py         hlavička listu a přístup ke sdílenému datasetu
│   └── render.py          obálka nad st.plotly_chart
├── views/                 jedenáct listů
├── assets/                logo pro oba režimy a favicon
├── smoke_test.py          headless test všech listů
└── .cache/                parquet snímek vrstev (negitovaný)

`.streamlit/config.toml` je v **kořeni repozitáře** — Streamlit ho hledá relativně
k adresáři, ze kterého se spouští (`streamlit run dashboard/app.py`).
```

## Listy

Navigace je rozdělená na tři části. **Příběh** odpovídá na hlavní otázky
v přehledné formě, **Detailní analýza** jde do hloubky a **Data** ukazuje,
na čem to celé stojí.

### Příběh

| List | Co odpovídá |
|------|-------------|
| Přehled | O čem report je, jak roste poptávka a tři věci, které z dat nejdou přehlédnout |
| Kdo a kde | Odkud poptávka přichází, na čem značky jezdí a kde se vyřídí rychle |
| Co na nich stojí | Zakázaná písmena, kolik značek vůbec něco říká, ukázky |
| Síň slávy | Kuriozity: galerie podle témat, souboje slov, sbírky, rekordy |

### Detailní analýza

| List | Vrstva | Co obsahuje |
|------|--------|-------------|
| Vývoj v čase | Gold + Staging | Trend, sezónnost, kohorty, tok vs. stav parku |
| Regiony a úřady | Gold | Všech 207 úřadů, koncentrace, kvadrant objem × rychlost, profily regionů |
| Vozidla | Gold | Výrobci, modely, typy, matice vůz × téma značky, rychlost podle značky |
| Laboratoř značek | Gold | Poziční mapa znaků, morfologie, slovník, vzory, dekodér vlastního textu |
| Životní cyklus | Staging | Trychtýř, křivka přežití, Sankey přechodů, pauza mezi vozy |

### Data

| List | Co obsahuje |
|------|-------------|
| Datový model a kvalita | Lineage vrstev, úplnost, **ověřené** kontroly kvality, slovník z dbt |
| Průzkumník | Filtrovatelná řádková data s exportem do CSV |

## Filtry

Postranní panel filtruje všechny listy najednou; volby přežijí přechod mezi listy.

- **Rok** se dá vztáhnout buď k rezervaci, nebo k **vydání na vozidlo** —
  druhá volba pracuje jen s aktuálně přiřazenými značkami.
- **Území** — oblast (8 historických krajů) a konkrétní registrační místo
  (všech 207, s vyhledáváním; nabídka se zúží podle vybrané oblasti).
- **Vozidlo** — značka vozidla (všech 1 085), model (nabídka se zúží podle
  vybraných značek) a typ vozidla.
- **Značka na přání** — stav, hlavní téma a formát tabulky.

## Vzhled

Aplikace má světlý i tmavý režim. Bez zásahu se řídí nastavením operačního
systému; přepínač **Auto / Světlý / Tmavý** je nahoře v postranním panelu.
Volba se ukládá do URL a do `localStorage` prohlížeče, takže přežije i restart.

Každý režim má vlastní, samostatně validovanou sadu odstínů — nejde
o mechanické převrácení barev:

- Vizuální jazyk vychází z šablony *Seattle Weather*: velký titulek, metriky
  bez rámečku s pilulkovou změnou a grafy v ohraničených panelech s vlastním
  nadpisem.
- Kategoriální paleta má osm pevných slotů, které se **nikdy necyklují**.
  Devátá kategorie se slévá do neutrální „Ostatní“.
- Magnituda (treemapy, heatmapy) se kóduje **jednou sekvenční rampou**,
  polarita (indexy nadreprezentace) **divergentním párem** s neutrálním středem.
- Obě sady prošly kontrolou barvosleposti (nejhorší sousední dvojice
  ΔE 8,4 tmavá / 9,1 světlá, práh 8) a kontrastu vůči povrchu.
- Žádný graf nemá dvě osy y. Legenda je vždy u dvou a více sérií,
  u jedné série ji nahrazuje titulek.

## Sémantická vrstva

Nad Gold tabulkou (14 sloupců) dashboard dopočítává dalších ~60 atributů:

- **Geografie** — `oblast` z prefixu kódu registračního místa (31–39, 90).
  Kód dodnes kopíruje krajské uspořádání z let 1960–2000, jde tedy o přesné
  odvození, ne o odhad.
- **Morfologie značky** — podíl číslic, počet různých znaků, nejdelší opakování,
  palindromy, číselné řady, datum-like vzory.
- **Dekódování** — `decoded_strict` (0→O, 6→G, tedy náhrady za *zakázaná*
  písmena) a `decoded_loose` (všechny vizuálně podobné číslice).
- **Tématický slovník** — 470+ klíčových slov ve 14 kategoriích, multi-label.
- **Typologie vozidel** — osobní / motocykl / nákladní / obytný podle výrobce.

## Test

```bash
python dashboard/smoke_test.py     # projde všech jedenáct listů headless
pytest dashboard/smoke_test.py     # totéž jako pytest, včetně testů filtrů
```

## Co ukázalo ověření datové kvality

Deset kontrol nad Gold i Staging vrstvou bylo ručně prověřeno proti datům.
Dva „nálezy“ se ukázaly jako nepochopení zdroje, nikoli jako chyby:

| Nález | Ověření |
|---|---|
| 8 535 značek nemá 8 znaků | **Záměr.** 99 % motocyklů má sedmiznakovou tabulku a 99,9 % ostatních vozidel osmiznakovou — jde o druhý povolený formát. |
| 11 867 „uložení na RM bez ukončení“ | **Záměr.** U 97,6 % epizod se pole rovná datu rezervace následující epizody a jen 8 z 54 tisíc aktuálních záznamů ho má vyplněné — funguje jako `valid_to` řádku, ne jako depozit. |
| 501 „ukončeno dříve než vydáno“ | **Artefakt granularity.** `datum_ukonceni` má ve 100 % případů čas 00:00:00. Po přepočtu na kalendářní dny zbývá 124 případů. |
| 2 503 duplicitních epizod | **Denormalizace zdroje.** Řádek je veden na každé vozidlo, ale časy rezervace a vydání se do nich kopírují z posledního stavu. Jen 132 řádků je zcela identických. |
| 4 značky s vydáním před rezervací | **Chování zdroje.** `datum_rezervace` se přepisuje okamžikem, kdy se značka vrací do fondu. |
| 3 řádky | **Skutečné chyby zdroje** — jedna pětiznaková značka a dvě ukončení s datem před vznikem registru (1993, 2015). |

Důkazy ke každému závěru jsou přímo na listu *Datový model a kvalita*.

## Poznámky k datům

- Časová razítka jsou ve zdroji v místním čase; dashboard je záměrně
  **nepřevádí do UTC**, aby analýza hodin a dnů odpovídala realitě úřadu.
- Všechny doby se počítají v **kalendářních dnech**, stejně jako v dbt —
  rozdíl časových razítek by u polí s různou granularitou dával záporné hodnoty.
- Doba čekání se dále čistí na interval 0–730 dní; mimo něj leží méně než 0,1 %
  záznamů.
- Křivka aktivního parku se počítá z událostního logu Staging vrstvy
  (+1 při vydání, −1 při ukončení), nikoli jako kumulace rezervací.
- Gold vrstva je deduplikovaná na poslední stav značky, takže **historii nevidí**.
  Listy o životním cyklu proto čtou Staging.

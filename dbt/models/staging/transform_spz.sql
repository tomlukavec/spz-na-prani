    {{ config(
        materialized='table',
        alias='spz_stg'
    ) }}
    
    WITH source AS (
        SELECT * FROM {{ source('raw_data', 'spz_raw') }}
    ),
    
    transformed AS (
        SELECT
            UPPER(TRIM(cislo_rzp)) AS plate_id,
    
            SAFE.PARSE_TIMESTAMP('%d.%m.%Y %H:%M:%S', NULLIF(NULLIF(NULLIF(TRIM(datum_rezervace), 'None'), 'nan'), ''))
  AS reserved_at,
            SAFE.PARSE_TIMESTAMP('%d.%m.%Y %H:%M:%S', NULLIF(NULLIF(NULLIF(TRIM(datum_prideleni_na_vozidlo), 'None'),
  'nan'), '')) AS assigned_at,
            SAFE.PARSE_TIMESTAMP('%d.%m.%Y %H:%M:%S', NULLIF(NULLIF(NULLIF(TRIM(datum_vydani_na_vozidlo), 'None'),
  'nan'), '')) AS issued_at,
            SAFE.PARSE_TIMESTAMP('%d.%m.%Y %H:%M:%S', NULLIF(NULLIF(NULLIF(TRIM(datum_ukonceni_rz_na_vozidle), 'None'),
  'nan'), '')) AS terminated_at,
            SAFE.PARSE_TIMESTAMP('%d.%m.%Y %H:%M:%S', NULLIF(NULLIF(NULLIF(TRIM(datum_ulozeni_na_rm), 'None'), 'nan'),
  '')) AS stored_at,
    
            NULLIF(NULLIF(NULLIF(NULLIF(TRIM(tovarni_znacka_vozidla), 'None'), 'nan'), ''), '.') AS vehicle_brand,
            NULLIF(NULLIF(NULLIF(NULLIF(TRIM(obchodni_oznaceni_vozidla), 'None'), 'nan'), ''), '.') AS vehicle_model,
    
            SAFE_CAST(SAFE_CAST(TRIM(kod_rm_pro_rzp) AS FLOAT64) AS INT64) AS registry_id,
            NULLIF(NULLIF(NULLIF(TRIM(nazev_rm_rzp), 'None'), 'nan'), '') AS registry_name
    
        FROM source
    )
    
    SELECT * FROM transformed

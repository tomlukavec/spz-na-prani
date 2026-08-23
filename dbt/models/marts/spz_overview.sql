    {{ config(
        materialized='table',
        alias='spz_overview',
        schema='spz_20'
    ) }}
    
    WITH stg AS (
        SELECT * FROM {{ ref('transform_spz') }}
    ),
    
    normalized AS (
        SELECT 
            *,
            TRANSLATE(plate_id, '0123456789', 'OIZEASGTBP') AS plate_id_text_only
        FROM stg
    ),
    
    enriched AS (
        SELECT
            plate_id,
            plate_id_text_only,
            vehicle_brand,
            vehicle_model,
            registry_name,
            reserved_at,
            issued_at,
            terminated_at,
    
            CASE
                WHEN terminated_at IS NOT NULL THEN 'Zrusena / Vracena'
                WHEN issued_at IS NOT NULL THEN 'Aktivni na voze'
                WHEN reserved_at IS NOT NULL THEN 'Pouze rezervovana'
                ELSE 'Neznamy stav'
            END AS current_status,
    
            CASE
                WHEN UPPER(vehicle_brand) LIKE '%KODA%' THEN 'Skoda'
                WHEN UPPER(vehicle_brand) LIKE '%MERCEDES%' 
                  OR UPPER(vehicle_brand) LIKE '%MB%' THEN 'Mercedes-Benz'
                WHEN UPPER(vehicle_brand) LIKE '%BMW%' THEN 'BMW'
                WHEN UPPER(vehicle_brand) LIKE '%AUDI%' THEN 'Audi'
                WHEN UPPER(vehicle_brand) LIKE '%VOLKSWAGEN%' 
                  OR UPPER(vehicle_brand) LIKE '%VW%' THEN 'Volkswagen'
                WHEN UPPER(vehicle_brand) LIKE '%PORSCHE%' THEN 'Porsche'
                WHEN vehicle_brand IS NULL THEN 'Nezadano'
                ELSE 'Ostatni'
            END AS brand_category,
    
            DATE_DIFF(DATE(issued_at), DATE(reserved_at), DAY) AS days_to_issue,
    
            IF(LENGTH(plate_id) = 8, TRUE, FALSE) AS is_custom_format,
            IF(issued_at IS NOT NULL AND terminated_at IS NULL, TRUE, FALSE) AS is_currently_active,
    
            CASE
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'BOSS|KING|VIP|TOP|GOD|LORD|BOH|BEST|PIMP|RICH|CASH|MONEY|BOHAT'
                ) THEN 'Ego a Status'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'PIVO|BEER|RUM|MASO|GULAS|DORT|VINKO|VODKA|SLIVO|PAREK'
                ) THEN 'Ceska gastronomie'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'JAVA|HTML|CODER|LINUX|HACKER|ERROR|ADMIN|CRYPTO|BITCO|GEEK'
                ) THEN 'IT a Popkultura'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'BATMAN|JEDI|YODA|GOKU|MARVEL|MATRIX|HOBBIT|VADER|GANDAL|POKEM'
                ) THEN 'IT a Popkultura'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'HELL|DEVIL|ZABIJ|KILL|LUCIF|SATAN|SMRT|DEMON|EVIL|BADBOY'
                ) THEN 'Temna strana sily'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'LOVE|MILUJU|CUTE|BABE|HONEY|SLAWC|SWEET|HEART'
                ) THEN 'Romantika'
                
                WHEN REGEXP_CONTAINS(
                    plate_id, 
                    '1111|2222|3333|7777|8888|9999|0000|007'
                ) THEN 'Magicka cisla'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'SPARTA|SLAVIA|BANIK|KOMETA|SPORT|GOLF|TENNIS|BIKE|HOCKEY|GYM|FIT|RUN'
                ) THEN 'Sport a konicky'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'FAST|SPEED|RACE|RALLY|DRIFT|TURBO|MPOWER|GTR|V8|V12|RACING|LOW'
                ) THEN 'Zavodnici a tuning'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'POLICIE|FAKE|SORRY|BYEBYE|CAUKY|CATCHME|HAHA|UPS|PARDON|POMALU'
                ) THEN 'Provokateri'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'DOCTOR|MUDR|PILOT|TAXI|UBER|BARBER|CAFE|PIZZA|LAWYER|JUDR|DENT|KOUC'
                ) THEN 'Profese a podnikani'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'DOG|CAT|HORSE|WOLF|TIGER|BEAR|LION|PES|KOCKA'
                ) THEN 'Milovnici zvirat'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'JAN|PETR|TOMAS|LUKAS|PAVEL|DAVID|MARTIN|MICHAL|LUCKA'
                ) THEN 'Jmena a Rodina'
                
                WHEN REGEXP_CONTAINS(
                    plate_id_text_only, 
                    'ANNA|JANA|EVA|MAMA|TATA|KIDS|BABY'
                ) THEN 'Jmena a Rodina'
                
                ELSE 'Standardni'
            END AS ai_content_category

        FROM normalized
    )

    SELECT * FROM enriched
    QUALIFY ROW_NUMBER() OVER (PARTITION BY plate_id ORDER BY reserved_at DESC) = 1

-- One row per FRED series per month, numeric value.
-- Missing values are '.' in the API and empty in fredgraph.csv; both dropped.
select
    series_id,
    cast(observation_date as date)                as observation_month,
    cast(value as numeric)                        as index_value,
    extract_method,
    _loaded_at                                    as loaded_at
from {{ source('raw', 'fred_observations') }}
where nullif(nullif(trim(value), '.'), '') is not null

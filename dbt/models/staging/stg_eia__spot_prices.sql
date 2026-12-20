-- EIA monthly spot prices; period comes as 'YYYY-MM'.
select
    series_id,
    to_date(period, 'YYYY-MM')                    as observation_month,
    cast(value as numeric)                        as price_value,
    units,
    series_description,
    _loaded_at                                    as loaded_at
from {{ source('raw', 'eia_spot_prices') }}
where value is not null

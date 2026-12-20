-- All price/index series in one long table: one row per series per month,
-- with the material category from the seed mapping.
with fred as (
    select series_id, observation_month, index_value as value
    from {{ ref('stg_fred__observations') }}
),

eia as (
    select series_id, observation_month, price_value as value
    from {{ ref('stg_eia__spot_prices') }}
),

unioned as (
    select * from fred
    union all
    select * from eia
)

select
    u.series_id,
    m.source,
    m.series_name,
    m.material_category,
    m.unit,
    m.value_type,
    m.yoy_alert_threshold_pct,
    u.observation_month,
    u.value
from unioned u
inner join {{ ref('material_series') }} m using (series_id)

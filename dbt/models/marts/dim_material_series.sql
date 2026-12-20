-- One row per tracked series, with coverage so users know how current it is.
select
    m.series_id,
    m.source,
    m.series_name,
    m.material_category,
    m.unit,
    m.value_type,
    min(s.observation_month) as first_month,
    max(s.observation_month) as latest_month,
    count(s.observation_month) as months_of_data
from {{ ref('material_series') }} m
left join {{ ref('int_material_series_monthly') }} s using (series_id)
group by 1, 2, 3, 4, 5, 6

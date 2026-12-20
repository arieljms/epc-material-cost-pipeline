-- If a bid's base month is missing from any of its series, the mart would
-- silently drop that bid. Fail loudly instead.
-- Only checked for sources that have been loaded (see dim_material_series).
select f.bid_id, f.series_id, f.base_month
from {{ ref('bid_escalation_formula') }} f
inner join {{ ref('dim_material_series') }} d
    on d.series_id = f.series_id and d.months_of_data > 0
left join {{ ref('int_material_series_monthly') }} s
    on s.series_id = f.series_id and s.observation_month = f.base_month
where f.series_id is not null
  and s.series_id is null

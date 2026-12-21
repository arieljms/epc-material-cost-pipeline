-- A missing base month would silently drop the bid from the mart.
-- Only checked for series that have been loaded.
select f.bid_id, f.series_id, f.base_month
from {{ ref('bid_escalation_formula') }} f
inner join {{ ref('dim_material_series') }} d
    on d.series_id = f.series_id and d.months_of_data > 0
left join {{ ref('int_material_series_monthly') }} s
    on s.series_id = f.series_id and s.observation_month = f.base_month
where f.series_id is not null
  and s.series_id is null

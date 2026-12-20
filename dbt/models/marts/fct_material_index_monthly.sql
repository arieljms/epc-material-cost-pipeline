-- Monthly series values with month-over-month and year-over-year change,
-- a value rebased to the series' first month (= 100) so indexes and $ prices
-- can share a chart, and an alert flag when YoY moves past the category's
-- threshold (seed material_series: 10% for steel, 25% for volatile energy).
with base as (
    select
        *,
        lag(value, 1)  over w as value_prev_month,
        lag(value, 12) over w as value_prev_year,
        first_value(value) over w as value_first_month,
        avg(value) over (w rows between 2 preceding and current row) as value_rolling_3m
    from {{ ref('int_material_series_monthly') }}
    window w as (partition by series_id order by observation_month)
)

select
    series_id,
    source,
    series_name,
    material_category,
    value_type,
    observation_month,
    value,
    yoy_alert_threshold_pct,
    round(value_rolling_3m, 3) as value_rolling_3m,
    round(100 * value / nullif(value_first_month, 0), 2) as value_rebased,
    round(100 * (value / nullif(value_prev_month, 0) - 1), 2) as mom_pct,
    round(100 * (value / nullif(value_prev_year, 0) - 1), 2) as yoy_pct,
    coalesce(
        abs(100 * (value / nullif(value_prev_year, 0) - 1)) > yoy_alert_threshold_pct,
        false
    ) as is_yoy_alert
from base

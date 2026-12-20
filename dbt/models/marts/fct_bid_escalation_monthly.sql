-- Escalation of each (illustrative) bid since its base month, using the usual
-- EPC price-adjustment formula:
--   factor_t = fixed + sum_i( weight_i * index_i,t / index_i,base )
--   escalation_pct = (factor_t - 1) * 100
-- A month is reported only when every indexed component has data for it,
-- so a late-published series never produces a silently wrong number.
with formula as (
    select * from {{ ref('bid_escalation_formula') }}
),

indexed_components as (
    select * from formula where series_id is not null
),

fixed_part as (
    select bid_id, sum(weight) as fixed_weight
    from formula
    where series_id is null
    group by bid_id
),

base_values as (
    select c.bid_id, c.component, c.series_id, c.weight, c.base_month, s.value as base_value
    from indexed_components c
    inner join {{ ref('int_material_series_monthly') }} s
        on s.series_id = c.series_id
       and s.observation_month = c.base_month
),

component_months as (
    select
        b.bid_id,
        b.component,
        b.base_month,
        s.observation_month,
        b.weight,
        b.weight * s.value / b.base_value as weighted_ratio
    from base_values b
    inner join {{ ref('int_material_series_monthly') }} s
        on s.series_id = b.series_id
       and s.observation_month >= b.base_month
),

component_counts as (
    select bid_id, count(*) as n_components
    from indexed_components
    group by bid_id
),

per_month as (
    select
        cm.bid_id,
        cm.base_month,
        cm.observation_month,
        count(*) as n_components_with_data,
        sum(cm.weighted_ratio) as variable_part
    from component_months cm
    group by 1, 2, 3
)

select
    p.bid_id,
    f.bid_name,
    p.base_month,
    p.observation_month,
    round(coalesce(fx.fixed_weight, 0) + p.variable_part, 4) as escalation_factor,
    round(100 * (coalesce(fx.fixed_weight, 0) + p.variable_part - 1), 2) as escalation_pct
from per_month p
inner join component_counts c using (bid_id)
left join fixed_part fx using (bid_id)
inner join (select distinct bid_id, bid_name from formula) f using (bid_id)
where p.n_components_with_data = c.n_components

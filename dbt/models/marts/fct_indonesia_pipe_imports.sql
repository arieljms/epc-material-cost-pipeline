-- Indonesia's annual steel pipe imports (HS 7304-7306) by origin country,
-- with share of the world total and implied unit value (USD/kg).
with flows as (
    select * from {{ ref('stg_comtrade__flows') }}
),

world as (
    select trade_year, hs_code, trade_value_usd as world_value_usd
    from flows
    where is_world_total
),

by_partner as (
    select
        f.trade_year,
        f.hs_code,
        f.partner_code,
        p.partner_name,
        p.iso3 as partner_iso3,
        f.trade_value_usd,
        f.net_weight_kg
    from flows f
    left join {{ ref('stg_comtrade__partners') }} p using (partner_code)
    where not f.is_world_total
)

select
    b.trade_year,
    b.hs_code,
    h.hs_description,
    b.partner_code,
    b.partner_name,
    b.partner_iso3,
    b.trade_value_usd,
    b.net_weight_kg,
    round(b.trade_value_usd / nullif(b.net_weight_kg, 0), 3) as unit_value_usd_per_kg,
    round(100 * b.trade_value_usd / nullif(w.world_value_usd, 0), 2) as share_of_world_pct,
    rank() over (partition by b.trade_year, b.hs_code order by b.trade_value_usd desc) as partner_rank
from by_partner b
left join world w using (trade_year, hs_code)
left join {{ ref('hs_codes') }} h using (hs_code)

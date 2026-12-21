-- partner_code 0 is the World total, kept but flagged.
select
    cast(period as int)                           as trade_year,
    reporter_code,
    flow_code,
    partner_code,
    partner_code = 0                              as is_world_total,
    cmd_code                                      as hs_code,
    primary_value                                 as trade_value_usd,
    nullif(net_wgt, 0)                            as net_weight_kg,
    _loaded_at                                    as loaded_at
from {{ source('raw', 'comtrade_flows') }}
-- Aggregated rows only, to avoid double counting.
where customs_code = 'C00'
  and mot_code = 0
  and partner2_code = 0

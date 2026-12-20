-- Sanity check of the formula: at the base month every ratio is 1, so the
-- factor must be exactly 1 (0% escalation).
select *
from {{ ref('fct_bid_escalation_monthly') }}
where observation_month = base_month
  and abs(escalation_factor - 1) > 0.0001

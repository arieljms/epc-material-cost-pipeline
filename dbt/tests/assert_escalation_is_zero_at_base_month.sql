-- At the base month every ratio is 1, so the factor must be 1.
select *
from {{ ref('fct_bid_escalation_monthly') }}
where observation_month = base_month
  and abs(escalation_factor - 1) > 0.0001

-- Each bid formula's weights (fixed + indexed) must add up to exactly 1.
select bid_id, sum(weight) as total_weight
from {{ ref('bid_escalation_formula') }}
group by bid_id
having abs(sum(weight) - 1) > 0.0001

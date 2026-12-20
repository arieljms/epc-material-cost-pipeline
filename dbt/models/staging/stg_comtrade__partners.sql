select
    partner_code,
    partner_name,
    iso3,
    is_group
from {{ source('raw', 'comtrade_partners') }}

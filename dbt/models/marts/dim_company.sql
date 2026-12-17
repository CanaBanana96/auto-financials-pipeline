select
    c.cik,
    c.ticker,
    c.company_name,
    c.segment,
    max(f.entity_name) as sec_entity_name
from {{ ref('companies') }} as c
left join {{ ref('stg_sec__facts') }} as f
    on c.cik = f.cik
group by 1, 2, 3, 4

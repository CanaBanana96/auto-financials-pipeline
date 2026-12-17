-- Every tracked company should report revenue in at least one of the last 3 loaded years.
with latest as (select max(fiscal_year) as y from {{ ref('fct_annual_financials') }})
select d.ticker
from {{ ref('dim_company') }} as d
left join {{ ref('fct_annual_financials') }} as f
    on d.cik = f.cik
    and f.fiscal_year >= (select y - 2 from latest)
    and f.revenue is not null
group by d.ticker
having count(f.cik) = 0

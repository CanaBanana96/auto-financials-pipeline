-- Wide fact table: one row per company and fiscal (calendar) year, values in USD.
{%- set metrics = [
    'revenue', 'gross_profit', 'operating_income', 'net_income', 'rd_expense',
    'operating_cash_flow', 'capex', 'total_assets', 'total_liabilities', 'cash'
] %}

select
    m.cik,
    d.ticker,
    d.company_name,
    d.segment,
    m.fiscal_year,
    {%- for metric in metrics %}
    max(case when m.metric = '{{ metric }}' then m.value end) as {{ metric }},
    {%- endfor %}
    max(m.filed_date) as last_filed_date
from {{ ref('int_annual_metrics') }} as m
inner join {{ ref('dim_company') }} as d
    on m.cik = d.cik
group by 1, 2, 3, 4, 5

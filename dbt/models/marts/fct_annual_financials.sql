-- Wide fact table: one row per company and fiscal (calendar) year, values in USD.
-- Several companies (Ford, Harley-Davidson, Lucid, ...) never tag GrossProfit, so it is
-- derived as revenue - cost_of_revenue when missing, and flagged.
{%- set metrics = [
    'revenue', 'cost_of_revenue', 'gross_profit', 'operating_income', 'net_income', 'rd_expense',
    'operating_cash_flow', 'capex', 'total_assets', 'total_liabilities', 'cash'
] %}

with pivoted as (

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

)

select
    cik, ticker, company_name, segment, fiscal_year,
    revenue,
    cost_of_revenue,
    coalesce(gross_profit, revenue - cost_of_revenue) as gross_profit,
    gross_profit is null and revenue is not null and cost_of_revenue is not null
        as gross_profit_is_derived,
    operating_income, net_income, rd_expense, operating_cash_flow, capex,
    total_assets, total_liabilities, cash, last_filed_date
from pivoted

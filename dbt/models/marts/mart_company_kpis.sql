-- KPIs an analyst (or a CarGurus market-insights team) would chart per company-year.
with f as (
    select * from {{ ref('fct_annual_financials') }}
)

select
    cik,
    ticker,
    company_name,
    segment,
    fiscal_year,
    revenue,
    {{ safe_divide('revenue - lag(revenue) over (partition by cik order by fiscal_year)',
                   'lag(revenue) over (partition by cik order by fiscal_year)') }} as revenue_yoy_growth,
    {{ safe_divide('gross_profit', 'revenue') }}        as gross_margin,
    {{ safe_divide('operating_income', 'revenue') }}    as operating_margin,
    {{ safe_divide('net_income', 'revenue') }}          as net_margin,
    {{ safe_divide('rd_expense', 'revenue') }}          as rd_intensity,
    operating_cash_flow - capex                         as free_cash_flow,
    {{ safe_divide('total_liabilities', 'total_assets') }} as liabilities_to_assets,
    rank() over (partition by segment, fiscal_year order by revenue desc) as revenue_rank_in_segment
from f

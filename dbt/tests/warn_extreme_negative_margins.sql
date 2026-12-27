-- Very negative gross margins are real for pre-scale EV makers (Rivian FY2021:
-- $55M revenue, -$465M gross profit), so this only warns, for a human to review.
{{ config(severity='warn') }}
select ticker, fiscal_year, revenue, gross_margin
from {{ ref('mart_company_kpis') }}
where gross_margin < -5

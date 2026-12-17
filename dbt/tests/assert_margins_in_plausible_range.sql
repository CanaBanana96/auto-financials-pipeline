-- A gross margin above 100% or below -500% almost always means a unit or concept
-- mapping bug (e.g. a segment revenue tag picked instead of total revenue).
select ticker, fiscal_year, gross_margin
from {{ ref('mart_company_kpis') }}
where gross_margin > 1 or gross_margin < -5

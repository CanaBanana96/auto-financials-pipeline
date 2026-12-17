-- Typed, renamed SEC facts. `frame` is SEC's calendar alignment of a fact:
--   CY2024     an annual duration (income statement, cash flow)
--   CY2024Q4I  a year-end instant (balance sheet)
-- SEC assigns a frame to exactly one copy of a fact, which is how we de-duplicate
-- the prior-year values that every 10-K repeats.
with source as (
    select * from {{ source('sec', 'sec_facts') }}
)

select
    cast(cik as {{ dbt.type_bigint() }})              as cik,
    entity_name,
    concept,
    unit,
    cast(value as {{ dbt.type_float() }})              as value,
    cast(period_start as date)                         as period_start,
    cast(period_end as date)                           as period_end,
    fiscal_year                                        as report_fiscal_year,
    form,
    cast(filed as date)                                as filed_date,
    frame,
    case
        when frame like 'CY____' then 'duration'
        when frame like 'CY____Q4I' then 'instant'
    end                                                as period_type,
    case
        when frame like 'CY____' or frame like 'CY____Q4I'
            then cast(substr(frame, 3, 4) as {{ dbt.type_int() }})
    end                                                as calendar_year,
    accession,
    loaded_at,
    cast(cik as {{ dbt.type_string() }}) || '|' || concept || '|' || coalesce(frame, accession || '|' || cast(period_end as {{ dbt.type_string() }}))
                                                       as fact_id
from source

-- One value per company, calendar year and metric.
-- Several XBRL concepts can map to one metric (companies changed revenue tags
-- after ASC 606); the concept map's priority picks the preferred one.
with facts as (
    select f.*, m.metric, m.priority
    from {{ ref('stg_sec__facts') }} as f
    inner join {{ ref('concept_map') }} as m
        on f.concept = m.concept
        and f.period_type = m.period_type
    where f.calendar_year is not null
)

select
    cik,
    calendar_year as fiscal_year,
    metric,
    concept,
    value,
    filed_date,
    accession
from facts
qualify row_number() over (
    partition by cik, calendar_year, metric
    order by priority, filed_date desc
) = 1

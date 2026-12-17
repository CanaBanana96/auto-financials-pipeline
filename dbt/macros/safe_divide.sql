{# Null instead of a divide-by-zero error, on both DuckDB and BigQuery. #}
{% macro safe_divide(numerator, denominator) -%}
    case when ({{ denominator }}) = 0 or ({{ denominator }}) is null then null
         else cast(({{ numerator }}) as {{ dbt.type_float() }}) / ({{ denominator }}) end
{%- endmacro %}

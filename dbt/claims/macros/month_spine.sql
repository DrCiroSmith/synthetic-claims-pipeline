{# One row per month from the month of start_date to the month of end_date.
   Built from the dbt variables, so it needs no database specific series function. #}
{% macro month_spine(start_date, end_date) -%}
{%- set first = modules.datetime.date.fromisoformat(start_date) -%}
{%- set last = modules.datetime.date.fromisoformat(end_date) -%}
{%- set start_index = first.year * 12 + first.month - 1 -%}
{%- set end_index = last.year * 12 + last.month - 1 -%}
{%- for i in range(start_index, end_index + 1) %}
select '{{ "%04d-%02d-01" | format(i // 12, i % 12 + 1) }}'::date as coverage_month{% if not loop.last %} union all{% endif %}
{%- endfor %}
{%- endmacro %}

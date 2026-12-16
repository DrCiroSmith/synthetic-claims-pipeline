{# True when the value is 10 digits and its last digit is the Luhn check digit
   computed over 80840 plus the first 9 digits (the CMS NPI rule). #}
{% macro npi_is_valid(column) -%}
(case when {{ column }} ~ '^[0-9]{10}$' then (
    select sum(case when g % 2 = 0
                    then case when d * 2 > 9 then d * 2 - 9 else d * 2 end
                    else d end) % 10 = 0
    from (
        select g, substr(reverse('80840' || {{ column }}), g, 1)::int as d
        from generate_series(1, 15) as g
    ) as digits
) else false end)
{%- endmacro %}

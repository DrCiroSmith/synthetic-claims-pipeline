{# True when the value is 10 digits and its last digit is the Luhn check digit
   computed over 80840 plus the first 9 digits (the CMS NPI rule).

   Plain arithmetic so the same SQL runs on PostgreSQL and Snowflake. Digits in odd
   places are doubled and their digits added: that value is the place of the digit in
   '0516273849'. The fixed prefix 80840 always adds 24. Nothing is cast to a number,
   so a bad value gives false and never an error. #}
{% macro npi_is_valid(column) -%}
(case when regexp_like({{ column }}, '^[0-9]{10}$') then (
    {% for place in range(1, 11) -%}
    position(substr({{ column }}, {{ place }}, 1) in '{{ "0516273849" if place % 2 else "0123456789" }}') - 1 +
    {% endfor -%}
    24) % 10 = 0
else false end)
{%- endmacro %}

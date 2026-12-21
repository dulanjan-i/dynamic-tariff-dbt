{#-
  Time handling in one place. Source instants are TIMESTAMPTZ in UTC.

  to_berlin_local(col)   wall-clock time in Europe/Berlin as a naive TIMESTAMP. On the autumn DST
                         change the hour 02:00-03:00 occurs twice, so a local time alone is NOT
                         unique: always keep the UTC instant or utc_offset_hours next to it.
  utc_offset_hours(col)  Berlin offset from UTC in whole hours at that instant: 1 (CET) or 2 (CEST).
-#}
{% macro to_berlin_local(column) -%}
    timezone('Europe/Berlin', {{ column }})
{%- endmacro %}

{% macro utc_offset_hours(column) -%}
    cast(
        date_diff('hour', cast(timezone('UTC', {{ column }}) as timestamp), {{ to_berlin_local(column) }})
        as integer
    )
{%- endmacro %}

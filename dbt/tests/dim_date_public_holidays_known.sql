-- Fails (returns rows) if the computed holidays differ from dates checked by hand for 2024 and 2025
-- (Easter 2024-03-31 and 2025-04-20). Also requires exactly nine nationwide holidays per year.
with expected as (
    select * from (
        values
            (date '2024-03-29', 'Good Friday'), (date '2024-04-01', 'Easter Monday'),
            (date '2024-05-09', 'Ascension Day'), (date '2024-05-20', 'Whit Monday'),
            (date '2025-04-18', 'Good Friday'), (date '2025-04-21', 'Easter Monday'),
            (date '2025-05-29', 'Ascension Day'), (date '2025-06-09', 'Whit Monday'),
            (date '2024-10-03', 'German Unity Day'), (date '2025-10-03', 'German Unity Day')
    ) as t (date_day, holiday_name)
)

select
    e.date_day,
    e.holiday_name,
    d.public_holiday_name
from expected as e
left join {{ ref('dim_date') }} as d on e.date_day = d.date_day
where d.public_holiday_name is distinct from e.holiday_name

union all

select
    make_date(year_number, 1, 1) as date_day,
    'holidays per year: ' || count(*) as holiday_name,
    null as public_holiday_name
from {{ ref('dim_date') }}
where is_public_holiday
group by year_number
having count(*) <> 9

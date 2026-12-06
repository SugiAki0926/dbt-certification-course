type:    {{ target.type }}
name:    {{ target.name }}
host:    {{ target.host }}
port:    {{ target.port }}
user:    {{ target.user }}
schema:  {{ target.schema }}
threads: {{ target.threads }}

select current_date();

-- select
--     '{{ target.type }}'    as target_type,
--     '{{ target.name }}'    as target_name,
--     '{{ target.host }}'    as target_host,
--     {{ target.port }}      as target_port,
--     '{{ target.user }}'    as target_user,
--     '{{ target.schema }}'  as target_schema,
--     {{ target.threads }}   as target_threads

{# {{ codegen.generate_source(
    database_name='eth',
    schema_name='dev',
    generate_columns=True
) }} #}

{{ codegen.generate_model_yaml(['stg_token_transfers']) }}

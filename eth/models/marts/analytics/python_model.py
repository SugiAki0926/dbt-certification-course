import holidays

def is_holiday(date):
    japan_holidays = holidays.Japan()
    is_holiday = date in japan_holidays
    return is_holiday



def model(dbt, session):
    dbt.config(enabled=False)
    dbt.config(packages=["holidays"])
    my_sql_model_df = dbt.ref("stablecoin_activity_per_day")

    my_sql_model_df = my_sql_model_df.to_pandas()
    my_sql_model_df["is_holiday"] = my_sql_model_df["date"].apply(is_holiday)

    return my_sql_model_df

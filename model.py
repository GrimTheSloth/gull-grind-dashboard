"""Data loading and the store-by-store sales forecast."""
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

# Planning assumption for 2026 volume growth over 2025 (Downtown has been flat or falling)
GROWTH = {"S01": 1.00, "S02": 1.01, "S03": 1.03, "S04": 1.04, "S05": 1.02}
DOWNTOWN_SHIFT = "2024-09-01"   # Downtown traffic dropped to a lower level around here
FALLS_OPENED = pd.Timestamp("2024-05-17")

def load():
    """Read the three files and fill the few missing temperatures."""
    sales = pd.read_csv("data/gull_grind_daily_sales.csv", parse_dates=["date"])
    stores = pd.read_csv("data/gull_grind_stores.csv")
    plan = pd.read_csv("data/gull_grind_calendar_2026.csv", parse_dates=["date"])
    temps = sales.groupby("date").temp_high_c.first().interpolate()
    sales["temp"] = sales.date.map(temps)
    sales["rain"] = (sales.precip_mm > 0).astype(float)
    return sales, stores, plan

def features(df):
    """Add the calendar columns the regression uses."""
    df = df.fillna({"holiday": "None", "event": "None"}).copy()
    df["month"] = df.date.dt.month
    df["weekday"] = df.date.dt.dayofweek
    df["level"] = df.date.dt.year.clip(upper=2025).astype(str)
    shifted = (df.store_id == "S01") & (df.date >= DOWNTOWN_SHIFT)
    df.loc[shifted, "level"] = "new"
    df["ramp"] = (df.date - FALLS_OPENED).dt.days.clip(0, 365)
    return df

def fit(sales):
    """One regression of log daily sales per store, on open days with data."""
    data = features(sales[(sales.open == 1) & (sales.total_sales > 0)])
    base = ("np.log(total_sales) ~ C(month) + C(weekday) + C(holiday) + C(event)"
            " + C(brock_session) + promo + temp + I(temp**2) + rain")
    models = {}
    for store, rows in data.groupby("store_id"):
        # The new Niagara Falls store gets an opening ramp instead of yearly levels
        extra = " + ramp" if store == "S05" else " + C(level)"
        models[store] = smf.ols(base + extra, rows).fit()
    return models

def typical_weather(sales):
    """Average high and chance of rain/snow for each day of the year, smoothed."""
    daily = sales.groupby("date")[["temp", "rain"]].first()
    by_day = daily.groupby(daily.index.dayofyear).mean()
    wrapped = pd.concat([by_day.tail(7), by_day, by_day.head(7)])
    return wrapped.rolling(15, center=True).mean().iloc[7:-7]

def forecast(models, sales, plan, summer_temp=0.0, summer_rain=None, growth=1.0):
    """Daily 2026 forecast. Closed days are zero."""
    weather = typical_weather(sales)
    out = features(plan)
    day = out.date.dt.dayofyear
    out["temp"] = day.map(weather.temp)
    out["rain"] = day.map(weather.rain)
    summer = out.month.isin([6, 7, 8])
    out.loc[summer, "temp"] += summer_temp
    if summer_rain is not None:
        out.loc[summer, "rain"] = summer_rain
    out["forecast_total_sales"] = 0.0
    for store, model in models.items():
        mask = (out.store_id == store) & (out.open == 1)
        out.loc[mask, "forecast_total_sales"] = (
            np.exp(model.predict(out[mask])) * GROWTH[store] * growth)
    out.loc[out.date >= "2026-04-01", "forecast_total_sales"] *= 1.03  # price rise
    out["forecast_total_sales"] = out.forecast_total_sales.round(2)
    return out[["date", "store_id", "forecast_total_sales"]]

if __name__ == "__main__":
    sales, _, plan = load()
    result = forecast(fit(sales), sales, plan)
    result.to_csv("forecast_2026.csv", index=False, date_format="%Y-%m-%d")

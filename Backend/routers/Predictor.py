from fastapi import APIRouter, HTTPException
import joblib
import pandas as pd

router = APIRouter()

# Below code block is for importing.

from pathlib import Path
import lightgbm as lgb
import numpy as np

BASE_DIR = Path(__file__).resolve().parents[2]

load_model = lgb.Booster(model_file=str(BASE_DIR / "Models" / "load_model.txt"))
wind_model = lgb.Booster(model_file=str(BASE_DIR / "Models" / "wind_model.txt"))
solar_model = lgb.Booster(model_file=str(BASE_DIR / "Models" / "solar_model.txt"))


# Importing Data

train = pd.read_csv(BASE_DIR / "Datasets" / "dynamic_with_flows.csv")
power = pd.read_csv(BASE_DIR / "Datasets" / "power_flow.csv")

train["datetime"] = pd.to_datetime(train["datetime"], utc=True)
power["datetime"] = pd.to_datetime(power["datetime"], utc=True)

train["Total_Wind_MW"] = (
    train["Wind_Offshore_Actual_Aggregated_MW"]
    + train["Wind_Onshore_Actual_Aggregated_MW"]
)

# PowerFlow aggregation: source = exporter, target = importer.
outflow = (
    power.groupby(["datetime", "source"])["power_flow_mw"]
    .sum().reset_index()
    .rename(columns={"source": "country", "power_flow_mw": "total_outflow"})
)
inflow = (
    power.groupby(["datetime", "target"])["power_flow_mw"]
    .sum().reset_index()
    .rename(columns={"target": "country", "power_flow_mw": "total_inflow"})
)

flow_features = pd.merge(
    inflow, outflow, on=["datetime", "country"], how="outer"
).fillna(0)

flow_features["net_power"] = (
    flow_features["total_inflow"] - flow_features["total_outflow"]
)

train = train.merge(
    flow_features, on=["datetime", "country"], how="left"
)
train[["total_inflow", "total_outflow", "net_power"]] = (
    train[["total_inflow", "total_outflow", "net_power"]].fillna(0)
)

# Season features.
month = train["datetime"].dt.month
train["season"] = "Unknown"
train.loc[(month == 12) | (month < 3), "season"] = "Winter"
train.loc[(month >= 3) & (month < 6), "season"] = "Spring"
train.loc[(month >= 6) & (month < 9), "season"] = "Summer"
train.loc[(month >= 9) & (month < 12), "season"] = "Autumn"
train = pd.get_dummies(train, columns=["season"])

season_columns = [
    "season_Winter", "season_Summer", "season_Autumn", "season_Spring"
]
for column in season_columns:
    if column not in train.columns:
        train[column] = 0
train[season_columns] = train[season_columns].astype(int)

train = train.sort_values(["country", "datetime"]).copy()

# Lag features.
lag_sources = {
    "load": "Actual_Total_Load_MW",
    "Wind": "Total_Wind_MW",
    "Solar": "Solar_Actual_Aggregated_MW",
    "powerflow": "net_power",
}
for prefix, source_column in lag_sources.items():
    for lag in (1, 24, 168):
        train[f"{prefix}_lag_{lag}"] = (
            train.groupby("country")[source_column].shift(lag)
        )

# Rolling features use shift(1), so the current row is not included.
rolling_sources = {
    "load": "Actual_Total_Load_MW",
    "Wind": "Total_Wind_MW",
    "Solar": "Solar_Actual_Aggregated_MW",
    "powerflow": "net_power",
}
for prefix, source_column in rolling_sources.items():
    grouped = train.groupby("country")[source_column]
    train[f"{prefix}_rolling_mean_24"] = grouped.transform(
        lambda x: x.shift(1).rolling(24).mean()
    )
    train[f"{prefix}_rolling_std_24"] = grouped.transform(
        lambda x: x.shift(1).rolling(24).std()
    )
    train[f"{prefix}_rolling_mean_168"] = grouped.transform(
        lambda x: x.shift(1).rolling(168).mean()
    )

# Targets: value 24 hours after each feature timestamp.
train["target_Load"] = (
    train.groupby("country")["Actual_Total_Load_MW"].shift(-24)
)
train["target_Wind"] = (
    train.groupby("country")["Total_Wind_MW"].shift(-24)
)
train["target_Solar"] = (
    train.groupby("country")["Solar_Actual_Aggregated_MW"].shift(-24)
)

# Feature lists must match the columns and order used during model training.
load_features = [
    "load_lag_1", "load_lag_24", "load_lag_168",
    "load_rolling_mean_24", "load_rolling_std_24", "load_rolling_mean_168",
    "hod_sin", "hod_cos", "dow_sin", "dow_cos", "is_weekend", "is_holiday",
    "air_temp", "dewpoint_temp", "relative_humidity", "CDD", "HDD",
    "season_Winter", "season_Summer", "season_Autumn", "season_Spring",
    "total_inflow", "total_outflow", "net_power",
    "powerflow_lag_1", "powerflow_lag_24", "powerflow_lag_168",
    "powerflow_rolling_mean_24", "powerflow_rolling_std_24",
    "powerflow_rolling_mean_168",
]

Wind_features = [
    "Wind_lag_1", "Wind_lag_24", "Wind_lag_168",
    "Wind_rolling_mean_24", "Wind_rolling_std_24", "Wind_rolling_mean_168",
    "hod_sin", "hod_cos", "dow_sin", "dow_cos", "is_weekend", "is_holiday",
    "air_temp", "dewpoint_temp", "relative_humidity", "CDD", "HDD",
    "season_Winter", "season_Summer", "season_Autumn", "season_Spring",
    "total_inflow", "total_outflow", "net_power",
    "powerflow_lag_1", "powerflow_lag_24", "powerflow_lag_168",
    "powerflow_rolling_mean_24", "powerflow_rolling_std_24",
    "powerflow_rolling_mean_168",
]

Solar_features = [
    "Solar_lag_1", "Solar_lag_24", "Solar_lag_168",
    "Solar_rolling_mean_24", "Solar_rolling_std_24",
    "Solar_rolling_mean_168",
    "hod_sin", "hod_cos", "dow_sin", "dow_cos", "is_weekend", "is_holiday",
    "air_temp", "dewpoint_temp", "relative_humidity", "CDD", "HDD",
    "season_Winter", "season_Summer", "season_Autumn", "season_Spring",
    "total_inflow", "total_outflow", "net_power",
    "powerflow_lag_1", "powerflow_lag_24", "powerflow_lag_168",
    "powerflow_rolling_mean_24", "powerflow_rolling_std_24",
    "powerflow_rolling_mean_168",
]


@router.get("/predict")
def get_inputs(country: str, date1: str, date2: str):
    try:
        initial_date = pd.Timestamp(date1, tz="UTC")
        final_date = pd.Timestamp(date2, tz="UTC")
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Dates must use YYYY-MM-DD format.")

    if initial_date > final_date:
        raise HTTPException(status_code=400, detail="Initial date must not be after final date.")

    # Filter once, then predict in batches.
    country_data = train[
        (train["country"] == country)
        & (train["datetime"] >= initial_date)
        & (train["datetime"] <= final_date)
    ].copy()

    if country_data.empty:
        raise HTTPException(status_code=404, detail="No data for this country/date range.")

    required_features = list(dict.fromkeys(
        load_features + Wind_features + Solar_features
    ))
    missing = [column for column in required_features if column not in country_data.columns]
    if missing:
        raise HTTPException(status_code=500, detail=f"Missing features: {missing}")

    country_data = country_data.dropna(subset=required_features).copy()
    if country_data.empty:
        raise HTTPException(status_code=404, detail="No rows have all required model features.")

    predicted_load = load_model.predict(country_data[load_features])
    predicted_wind = wind_model.predict(country_data[Wind_features])
    predicted_solar = solar_model.predict(country_data[Solar_features])

    # 'datetime' is the target timestamp (forecast origin + 24 hours).
    pred_df = pd.DataFrame({
        "forecast_origin": country_data["datetime"],
        "datetime": country_data["datetime"] + pd.Timedelta(hours=24),
        "predicted_load": predicted_load,
        "actual_load": country_data["target_Load"].values,
        "predicted_wind": predicted_wind,
        "actual_wind": country_data["target_Wind"].values,
        "predicted_solar": predicted_solar,
        "actual_solar": country_data["target_Solar"].values,
    })

    # Convert timestamps to ISO strings and NaN actuals to JSON null.
    pred_df["forecast_origin"] = pred_df["forecast_origin"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    pred_df["datetime"] = pred_df["datetime"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")
    pred_df = pred_df.astype(object).where(pd.notna(pred_df), None)

    return {
        "country": country,
        "start_date": date1,
        "end_date": date2,
        "count": len(pred_df),
        "data": pred_df.to_dict(orient="records"),
    }

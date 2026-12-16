import pandas as pd
from pathlib import Path

BASE_DIR = Path(".")
out_dir = BASE_DIR / "Datasets" / "processed"
out_dir.mkdir(parents=True, exist_ok=True)

train = pd.read_csv(BASE_DIR / "Datasets" / "dynamic_with_flows.csv")
power = pd.read_csv(BASE_DIR / "Datasets" / "power_flow.csv")

train["datetime"] = pd.to_datetime(train["datetime"], utc=True)
power["datetime"] = pd.to_datetime(power["datetime"], utc=True)

train["Total_Wind_MW"] = (
    train["Wind_Offshore_Actual_Aggregated_MW"]
    + train["Wind_Onshore_Actual_Aggregated_MW"]
)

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

flow_features = pd.merge(inflow, outflow, on=["datetime", "country"], how="outer").fillna(0)
flow_features["net_power"] = flow_features["total_inflow"] - flow_features["total_outflow"]

train = train.merge(flow_features, on=["datetime", "country"], how="left")
train[["total_inflow", "total_outflow", "net_power"]] = (
    train[["total_inflow", "total_outflow", "net_power"]].fillna(0)
)

month = train["datetime"].dt.month
train["season_Winter"] = ((month == 12) | (month < 3)).astype(int)
train["season_Spring"] = ((month >= 3) & (month < 6)).astype(int)
train["season_Summer"] = ((month >= 6) & (month < 9)).astype(int)
train["season_Autumn"] = ((month >= 9) & (month < 12)).astype(int)

train = train.sort_values(["country", "datetime"]).copy()

sources = {
    "load": "Actual_Total_Load_MW",
    "Wind": "Total_Wind_MW",
    "Solar": "Solar_Actual_Aggregated_MW",
    "powerflow": "net_power",
}
for prefix, col in sources.items():
    grouped = train.groupby("country")[col]
    for lag in (1, 24, 168):
        train[f"{prefix}_lag_{lag}"] = grouped.shift(lag)
    train[f"{prefix}_rolling_mean_24"] = grouped.transform(lambda x: x.shift(1).rolling(24).mean())
    train[f"{prefix}_rolling_std_24"] = grouped.transform(lambda x: x.shift(1).rolling(24).std())
    train[f"{prefix}_rolling_mean_168"] = grouped.transform(lambda x: x.shift(1).rolling(168).mean())

train["target_Load"] = train.groupby("country")["Actual_Total_Load_MW"].shift(-24)
train["target_Wind"] = train.groupby("country")["Total_Wind_MW"].shift(-24)
train["target_Solar"] = train.groupby("country")["Solar_Actual_Aggregated_MW"].shift(-24)
train["target_datetime"] = (train["datetime"] + pd.Timedelta(hours=24)).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
train["forecast_origin"] = train["datetime"].dt.strftime("%Y-%m-%dT%H:%M:%SZ")

keep_cols = [
    "forecast_origin", "target_datetime",
    "load_lag_1", "load_lag_24", "load_lag_168", "load_rolling_mean_24", "load_rolling_std_24", "load_rolling_mean_168",
    "Wind_lag_1", "Wind_lag_24", "Wind_lag_168", "Wind_rolling_mean_24", "Wind_rolling_std_24", "Wind_rolling_mean_168",
    "Solar_lag_1", "Solar_lag_24", "Solar_lag_168", "Solar_rolling_mean_24", "Solar_rolling_std_24", "Solar_rolling_mean_168",
    "hod_sin", "hod_cos", "dow_sin", "dow_cos", "is_weekend", "is_holiday",
    "air_temp", "dewpoint_temp", "relative_humidity", "CDD", "HDD",
    "season_Winter", "season_Summer", "season_Autumn", "season_Spring",
    "total_inflow", "total_outflow", "net_power",
    "powerflow_lag_1", "powerflow_lag_24", "powerflow_lag_168",
    "powerflow_rolling_mean_24", "powerflow_rolling_std_24", "powerflow_rolling_mean_168",
    "target_Load", "target_Wind", "target_Solar",
]

feature_cols = [c for c in keep_cols if c not in ("forecast_origin", "target_datetime", "target_Load", "target_Wind", "target_Solar")]
train = train.dropna(subset=feature_cols)

for country, df_c in train.groupby("country"):
    df_c[keep_cols].to_csv(out_dir / f"{country}.csv", index=False)
print("Saved per-country files successfully!")

from datetime import datetime, timedelta, timezone
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException

from routers.Reporter import runFluxTrendAnalysis

router = APIRouter()

# Project paths
BASE_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = BASE_DIR / "Datasets" / "processed"
MODEL_DIR = BASE_DIR / "Models"

# Load the trained LightGBM models once when the API starts.
load_model = lgb.Booster(model_file=str(MODEL_DIR / "load_model.txt"))
wind_model = lgb.Booster(model_file=str(MODEL_DIR / "wind_model.txt"))
solar_model = lgb.Booster(model_file=str(MODEL_DIR / "solar_model.txt"))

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

required_features = list(dict.fromkeys(
    load_features + Wind_features + Solar_features
))


def parse_date_range(date1: str, date2: str):
    """Parse inclusive YYYY-MM-DD dates as UTC timestamps."""
    try:
        start_date = datetime.strptime(date1, "%Y-%m-%d").replace(
            tzinfo=timezone.utc
        )
        end_date = datetime.strptime(date2, "%Y-%m-%d").replace(
            tzinfo=timezone.utc
        )
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=400,
            detail="Dates must use YYYY-MM-DD format."
        )

    if start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="Initial date must not be after final date."
        )

    # The end date is inclusive, so use the next midnight as an exclusive bound.
    end_exclusive = end_date + timedelta(days=1)
    return pd.Timestamp(start_date), pd.Timestamp(end_exclusive)


def load_country_data(country: str) -> pd.DataFrame:
    """Load the processed feature dataset for one country."""
    if not country or Path(country).name != country or country in {".", ".."}:
        raise HTTPException(status_code=400, detail="Invalid country code.")

    country_file = PROCESSED_DIR / f"{country}.csv"
    if not country_file.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"Processed data was not found for country '{country}'."
        )

    try:
        data = pd.read_csv(country_file)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read processed data for {country}: {e}"
        )

    required_columns = [
        "forecast_origin", "target_datetime",
        "target_Load", "target_Wind", "target_Solar",
        *required_features
    ]
    missing = [column for column in required_columns if column not in data.columns]
    if missing:
        raise HTTPException(
            status_code=500,
            detail=f"Processed dataset is missing required columns: {missing}"
        )

    data["forecast_origin"] = pd.to_datetime(
        data["forecast_origin"], errors="coerce", utc=True
    )
    data["target_datetime"] = pd.to_datetime(
        data["target_datetime"], errors="coerce", utc=True
    )
    return data


def get_forecast_data(country: str, date1: str, date2: str):
    start_date, end_exclusive = parse_date_range(date1, date2)
    data = load_country_data(country)

    # Filter using forecast_origin, not target_datetime.
    data = data[
        (data["forecast_origin"] >= start_date)
        & (data["forecast_origin"] < end_exclusive)
    ].copy()

    if data.empty:
        raise HTTPException(
            status_code=404,
            detail="No forecasting data exists for this country/date range."
        )

    # Convert every model input to numeric. Invalid strings and infinities
    # are treated as missing instead of being passed into LightGBM.
    for column in required_features:
        data[column] = pd.to_numeric(data[column], errors="coerce")
        data[column] = data[column].replace([np.inf, -np.inf], np.nan)

    data = data.dropna(subset=required_features).copy()
    if data.empty:
        raise HTTPException(
            status_code=404,
            detail="No rows have valid values for all required model features."
        )

    X_load = data[load_features]
    X_wind = data[Wind_features]
    X_solar = data[Solar_features]

    try:
        predicted_load = load_model.predict(X_load)
        predicted_wind = wind_model.predict(X_wind)
        predicted_solar = solar_model.predict(X_solar)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Model prediction failed: {e}"
        )

    records = []
    for i, (_, row) in enumerate(data.iterrows()):
        def optional_float(value):
            if pd.isna(value):
                return None
            numeric_value = float(value)
            return numeric_value if np.isfinite(numeric_value) else None

        records.append({
            "forecast_origin": row["forecast_origin"].strftime("%Y-%m-%dT%H:%M:%SZ"),
            "datetime": (
                row["target_datetime"].strftime("%Y-%m-%dT%H:%M:%SZ")
                if pd.notna(row["target_datetime"]) else None
            ),
            "predicted_load": optional_float(predicted_load[i]),
            "actual_load": optional_float(row["target_Load"]),
            "predicted_wind": optional_float(predicted_wind[i]),
            "actual_wind": optional_float(row["target_Wind"]),
            "predicted_solar": optional_float(predicted_solar[i]),
            "actual_solar": optional_float(row["target_Solar"]),
            "total_inflow": optional_float(row["total_inflow"]),
            "total_outflow": optional_float(row["total_outflow"]),
            "net_power": optional_float(row["net_power"])
        })

    return {
        "country": country,
        "start_date": date1,
        "end_date": date2,
        "count": len(records),
        "data": records
    }


# ---------------------------------------------------------
# Forecast endpoint
# ---------------------------------------------------------

@router.get("/predict")
def get_inputs(country: str, date1: str, date2: str):
    return get_forecast_data(country, date1, date2)


# ---------------------------------------------------------
# FluxTrend Agentic Analysis endpoint
# ---------------------------------------------------------

@router.get("/getReport")
def get_report(country: str, date1: str, date2: str):
    try:
        prediction_result = get_forecast_data(
            country=country,
            date1=date1,
            date2=date2
        )
        forecast_data = prediction_result["data"]

        if not forecast_data:
            raise HTTPException(
                status_code=404,
                detail="No forecasting data available for analysis."
            )

        report_result = runFluxTrendAnalysis(
            country=country,
            start_date=date1,
            end_date=date2,
            forecast_data=forecast_data,
            model_comparison_data={}
        )

        errors = report_result.get("errors", {})
        fatal_error = (
            errors.get("graph_error")
            or errors.get("prepare_error")
        )
        if fatal_error:
            raise HTTPException(status_code=500, detail=fatal_error)

        return {
            "country": country,
            "start_date": date1,
            "end_date": date2,
            "forecast_count": len(forecast_data),
            "forecast_analysis": report_result.get("forecast_analysis"),
            "anomaly_analysis": report_result.get("anomaly_analysis"),
            "final_report": report_result.get("final_report"),
            "errors": errors
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

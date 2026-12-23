import csv
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, HTTPException
import lightgbm as lgb
import numpy as np

from Backend.routers.Reporter import runFluxTrendAnalysis

router = APIRouter()

BASE_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = BASE_DIR / "Datasets" / "processed"

load_model = lgb.Booster(model_file=str(BASE_DIR / "Models" / "load_model.txt"))
wind_model = lgb.Booster(model_file=str(BASE_DIR / "Models" / "wind_model.txt"))
solar_model = lgb.Booster(model_file=str(BASE_DIR / "Models" / "solar_model.txt"))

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


@router.get("/predict")
def get_inputs(country: str, date1: str, date2: str):
    try:
        initial_date = datetime.strptime(date1, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        final_date = datetime.strptime(date2, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Dates must use YYYY-MM-DD format.")

    if initial_date > final_date:
        raise HTTPException(status_code=400, detail="Initial date must not be after final date.")

    country_file = PROCESSED_DIR / f"{country}.csv"
    if not country_file.exists():
        raise HTTPException(status_code=404, detail="No data for this country/date range.")

    rows = []
    with country_file.open("r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise HTTPException(status_code=404, detail="No data for this country/date range.")

        missing = [column for column in required_features if column not in reader.fieldnames]
        if missing:
            raise HTTPException(status_code=500, detail=f"Missing features: {missing}")

        for row in reader:
            dt = datetime.strptime(row["forecast_origin"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if initial_date <= dt <= final_date:
                if all(row[col] != "" for col in required_features):
                    rows.append(row)

    if not rows:
        raise HTTPException(status_code=404, detail="No rows have all required model features.")

    X_load = np.array([[float(r[col]) for col in load_features] for r in rows], dtype=np.float32)
    X_wind = np.array([[float(r[col]) for col in Wind_features] for r in rows], dtype=np.float32)
    X_solar = np.array([[float(r[col]) for col in Solar_features] for r in rows], dtype=np.float32)

    predicted_load = load_model.predict(X_load)
    predicted_wind = wind_model.predict(X_wind)
    predicted_solar = solar_model.predict(X_solar)

    data = [
        {
            "forecast_origin": rows[i]["forecast_origin"],
            "datetime": rows[i]["target_datetime"],
            "predicted_load": float(predicted_load[i]),
            "actual_load": float(rows[i]["target_Load"]) if rows[i]["target_Load"] != "" else None,
            "predicted_wind": float(predicted_wind[i]),
            "actual_wind": float(rows[i]["target_Wind"]) if rows[i]["target_Wind"] != "" else None,
            "predicted_solar": float(predicted_solar[i]),
            "actual_solar": float(rows[i]["target_Solar"]) if rows[i]["target_Solar"] != "" else None,
            "total_inflow": float(rows[i]["total_inflow"]) if rows[i]["total_inflow"] != "" else None,
            "total_outflow": float(rows[i]["total_outflow"]) if rows[i]["total_outflow"] != "" else None,
            "net_power": float(rows[i]["net_power"]) if rows[i]["net_power"] != "" else None
        }
        for i in range(len(rows))
    ]

    return {
        "country": country,
        "start_date": date1,
        "end_date": date2,
        "count": len(data),
        "data": data,
    }


# ---------------------------------------------------------
# FluxTrend Agentic Analysis
# ---------------------------------------------------------

@router.get("/getReport")
def get_report(country: str, date1: str, date2: str):

    try:
        # Get forecasting predictions
        prediction_result = get_inputs(
            country=country,
            date1=date1,
            date2=date2
        )

        # Extract forecast records
        forecast_data = prediction_result["data"]

        if not forecast_data:
            raise HTTPException(
                status_code=404,
                detail="No forecasting data available for analysis."
            )

        # Pass forecasting data to Reporter.py
        report_result = runFluxTrendAnalysis(
            country=country,
            start_date=date1,
            end_date=date2,
            forecast_data=forecast_data,
            model_comparison_data={}
        )

        if report_result["errors"].get("graph_error"):
            raise HTTPException(
                status_code=500,
                detail=report_result["errors"]["graph_error"]
            )

        return {
            "country": country,
            "start_date": date1,
            "end_date": date2,
            "forecast_count": len(forecast_data),
            "forecast_analysis": report_result["forecast_analysis"],
            "anomaly_analysis": report_result["anomaly_analysis"],
            "final_report": report_result["final_report"],
            "errors": report_result["errors"]
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
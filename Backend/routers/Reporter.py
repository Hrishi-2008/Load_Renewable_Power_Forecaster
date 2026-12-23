from typing import TypedDict, Optional, List, Dict, Any
from typing import Literal
from pydantic import BaseModel, Field
from pathlib import Path
from dotenv import load_dotenv
from datetime import datetime

import numpy as np
import pandas as pd

from langgraph.graph import StateGraph, START, END
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

# Prompts
from Backend.routers.prompts import (
    Forecast_Analysis_Prompt,
    Anomaly_Risk_Prompt,
    FluxTrend_Report_Prompt
)


# Load environment variables
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=True)


# For Displaying messages at each Node
def emit(config, message: str):
    """Send a status message to the endpoint, if one is listening."""
    fn = ((config or {}).get("configurable") or {}).get("emit")
    if fn:
        fn(message)
    else:
        print(f"[status] {message}")


def sub_config(config, limit: int) -> dict:
    """Pass the emit function down into a subgraph."""
    fn = ((config or {}).get("configurable") or {}).get("emit")
    return {"recursion_limit": limit, "configurable": {"emit": fn}}


# ---------------------------------------------------------
# LangGraph Architecture Starts
# ---------------------------------------------------------

# Structured output models

class ForecastFinding(BaseModel):
    title: str = Field(description="Short title for the finding")
    observation: str = Field(description="What the forecasting evidence shows")
    evidence: str = Field(description="Specific metric or data supporting the finding")
    importance: Literal["low", "medium", "high"]


class ForecastAnalysisOutput(BaseModel):
    overall_assessment: str
    target_assessments: List[ForecastFinding]
    model_comparison: str
    key_observations: List[str]
    limitations: List[str]


class AnomalyFinding(BaseModel):
    anomaly_type: str
    target: str
    period: str
    severity: Literal["low", "medium", "high"]
    evidence: str
    interpretation: str
    recommended_investigation: str


class AnomalyRiskOutput(BaseModel):
    overall_risk_assessment: str
    anomalies: List[AnomalyFinding]
    energy_flow_observations: List[str]
    limitations: List[str]


class FluxTrendReportOutput(BaseModel):
    executive_summary: str
    forecasting_performance: str
    anomaly_and_risk_findings: str
    energy_flow_analysis: str
    recommendations: List[str]
    limitations: List[str]


# Main graph state

class State(TypedDict):
    country: str
    start_date: str
    end_date: str

    # Input from the forecasting layer
    forecast_data: List[Dict[str, Any]]

    # Optional model comparison results
    model_comparison_data: Dict[str, Any]

    # Prepared numerical evidence
    performance_metrics: Dict[str, Any]
    forecast_error_summary: Dict[str, Any]
    anomaly_indicators: List[Dict[str, Any]]
    powerflow_analysis: Dict[str, Any]

    # Agent outputs
    forecast_analysis: Optional[Dict[str, Any]]
    anomaly_analysis: Optional[Dict[str, Any]]
    final_report: Optional[Dict[str, Any]]

    # Node-level errors
    prepare_error: Optional[str]
    forecast_error: Optional[str]
    anomaly_error: Optional[str]
    report_error: Optional[str]


# LLM Configuration

llm = ChatGoogleGenerativeAI(
    model="gemini-3.1-flash-lite",
    temperature=0
)

forecast_llm = llm.with_structured_output(ForecastAnalysisOutput)
anomaly_llm = llm.with_structured_output(AnomalyRiskOutput)
report_llm = llm.with_structured_output(FluxTrendReportOutput)


# ---------------------------------------------------------
# Prepare Analysis Data
# ---------------------------------------------------------

def calculate_metrics(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    valid = np.isfinite(actual) & np.isfinite(predicted)
    actual = actual[valid]
    predicted = predicted[valid]

    if len(actual) == 0:
        return {
            "count": 0,
            "mae": None,
            "rmse": None,
            "r2": None,
            "mape": None
        }

    errors = actual - predicted
    mae = float(np.mean(np.abs(errors)))
    rmse = float(np.sqrt(np.mean(errors ** 2)))

    ss_res = float(np.sum(errors ** 2))
    ss_tot = float(np.sum((actual - np.mean(actual)) ** 2))
    r2 = float(1 - (ss_res / ss_tot)) if ss_tot != 0 else None

    nonzero = actual != 0
    mape = (
        float(np.mean(np.abs(errors[nonzero] / actual[nonzero])) * 100)
        if np.any(nonzero) else None
    )

    return {
        "count": int(len(actual)),
        "mae": mae,
        "rmse": rmse,
        "r2": r2,
        "mape": mape
    }


def prepareAnalysisData(state: State, config: RunnableConfig):
    try:
        emit(config, "Preparing forecasting and energy-flow analysis data...")

        if not state["forecast_data"]:
            raise ValueError("No forecast data was provided.")

        df = pd.DataFrame(state["forecast_data"])

        required_columns = [
            "datetime",
            "predicted_load", "actual_load",
            "predicted_wind", "actual_wind",
            "predicted_solar", "actual_solar"
        ]

        missing = [col for col in required_columns if col not in df.columns]
        if missing:
            raise ValueError(f"Missing required forecast columns: {missing}")

        df["datetime"] = pd.to_datetime(df["datetime"], errors="coerce")
        df = df.dropna(subset=["datetime"]).sort_values("datetime").reset_index(drop=True)

        target_columns = {
            "load": ("actual_load", "predicted_load"),
            "wind": ("actual_wind", "predicted_wind"),
            "solar": ("actual_solar", "predicted_solar")
        }

        performance_metrics = {}
        forecast_error_summary = {}
        anomaly_indicators = []

        for target, columns in target_columns.items():
            actual_col, predicted_col = columns

            df[actual_col] = pd.to_numeric(df[actual_col], errors="coerce")
            df[predicted_col] = pd.to_numeric(df[predicted_col], errors="coerce")

            performance_metrics[target] = calculate_metrics(
                df[actual_col],
                df[predicted_col]
            )

            error_col = f"{target}_forecast_error"
            abs_error_col = f"{target}_absolute_error"

            df[error_col] = df[actual_col] - df[predicted_col]
            df[abs_error_col] = df[error_col].abs()

            valid_errors = df[error_col].dropna()
            forecast_error_summary[target] = {
                "mean_error": (
                    float(valid_errors.mean()) if len(valid_errors) else None
                ),
                "mean_absolute_error": (
                    float(valid_errors.abs().mean()) if len(valid_errors) else None
                ),
                "maximum_absolute_error": (
                    float(valid_errors.abs().max()) if len(valid_errors) else None
                )
            }

            # Statistical anomaly indicator based on absolute forecast errors
            error_values = df[abs_error_col]
            error_mean = error_values.mean()
            error_std = error_values.std()

            if pd.notna(error_std) and error_std > 0:
                df[f"{target}_error_zscore"] = (
                    error_values - error_mean
                ) / error_std

                flagged = df[df[f"{target}_error_zscore"].abs() >= 3]

                for _, row in flagged.nlargest(10, abs_error_col).iterrows():
                    anomaly_indicators.append({
                        "type": "forecast_error",
                        "target": target,
                        "period": row["datetime"].isoformat(),
                        "actual": (
                            float(row[actual_col])
                            if pd.notna(row[actual_col]) else None
                        ),
                        "predicted": (
                            float(row[predicted_col])
                            if pd.notna(row[predicted_col]) else None
                        ),
                        "forecast_error": (
                            float(row[error_col])
                            if pd.notna(row[error_col]) else None
                        ),
                        "absolute_error": (
                            float(row[abs_error_col])
                            if pd.notna(row[abs_error_col]) else None
                        ),
                        "z_score": float(row[f"{target}_error_zscore"])
                    })

        # Power-flow analysis is optional. Columns alone do not mean that
        # usable flow observations are available; convert and validate them.
        powerflow_analysis = {
            "available": False,
            "summary": {},
            "unusual_periods": []
        }

        flow_columns = ["total_inflow", "total_outflow", "net_power"]
        if all(col in df.columns for col in flow_columns):
            for col in flow_columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")
                df[col] = df[col].replace([np.inf, -np.inf], np.nan)

                valid_values = df[col].dropna()
                powerflow_analysis["summary"][col] = {
                    "count": int(len(valid_values)),
                    "mean": float(valid_values.mean()) if len(valid_values) else None,
                    "minimum": float(valid_values.min()) if len(valid_values) else None,
                    "maximum": float(valid_values.max()) if len(valid_values) else None
                }

            valid_flow = df.dropna(subset=flow_columns).copy()
            powerflow_analysis["available"] = not valid_flow.empty

            if not valid_flow.empty:
                net_power = valid_flow["net_power"]
                net_mean = net_power.mean()
                net_std = net_power.std()

                powerflow_analysis["summary"]["net_power"].update({
                    "standard_deviation": (
                        float(net_std) if pd.notna(net_std) else None
                    ),
                    "import_dominant_periods": int((net_power > 0).sum()),
                    "export_dominant_periods": int((net_power < 0).sum()),
                    "balanced_periods": int((net_power == 0).sum())
                })

                if pd.notna(net_std) and net_std > 0:
                    net_zscore = (net_power - net_mean) / net_std
                    flagged_flow = valid_flow.loc[net_zscore.abs() >= 3].copy()
                    flagged_flow["net_power_zscore"] = net_zscore.loc[
                        net_zscore.abs() >= 3
                    ]
                    flagged_flow["absolute_z_score"] = flagged_flow[
                        "net_power_zscore"
                    ].abs()

                    for _, row in flagged_flow.nlargest(
                        10, "absolute_z_score"
                    ).iterrows():
                        powerflow_analysis["unusual_periods"].append({
                            "period": row["datetime"].isoformat(),
                            "total_inflow": float(row["total_inflow"]),
                            "total_outflow": float(row["total_outflow"]),
                            "net_power": float(row["net_power"]),
                            "z_score": float(row["net_power_zscore"])
                        })

        return {
            "performance_metrics": performance_metrics,
            "forecast_error_summary": forecast_error_summary,
            "anomaly_indicators": anomaly_indicators,
            "powerflow_analysis": powerflow_analysis,
            "prepare_error": None
        }

    except Exception as e:
        return {
            "performance_metrics": {},
            "forecast_error_summary": {},
            "anomaly_indicators": [],
            "powerflow_analysis": {},
            "prepare_error": f"Analysis preparation failed: {e}"
        }


# ---------------------------------------------------------
# Forecast Analysis Agent
# ---------------------------------------------------------

def forecastAnalysisAgent(state: State, config: RunnableConfig):
    try:
        emit(config, "Analysing load, wind and solar forecasting performance...")

        if state.get("prepare_error"):
            raise ValueError(state["prepare_error"])

        response = forecast_llm.invoke([
            SystemMessage(Forecast_Analysis_Prompt),
            HumanMessage(
                f"""
                Country: {state['country']}
                Date range: {state['start_date']} to {state['end_date']}

                Forecast performance metrics:
                {state['performance_metrics']}

                Forecast error summary:
                {state['forecast_error_summary']}

                Model comparison data:
                {state['model_comparison_data']}

                Analyse the evidence. Do not invent metrics or claim that
                one model is better unless the supplied comparison supports it.
                """
            )
        ])

        return {
            "forecast_analysis": response.model_dump(),
            "forecast_error": None
        }

    except Exception as e:
        return {
            "forecast_analysis": None,
            "forecast_error": f"Forecast Analysis Agent failed: {e}"
        }


# ---------------------------------------------------------
# Anomaly & Risk Analysis Agent
# ---------------------------------------------------------

def anomalyRiskAgent(state: State, config: RunnableConfig):
    try:
        emit(config, "Investigating unusual forecast errors and energy-flow patterns...")

        if state.get("prepare_error"):
            raise ValueError(state["prepare_error"])

        response = anomaly_llm.invoke([
            SystemMessage(Anomaly_Risk_Prompt),
            HumanMessage(
                f"""
                Country: {state['country']}
                Date range: {state['start_date']} to {state['end_date']}

                Statistical anomaly indicators:
                {state['anomaly_indicators']}

                Forecast error summary:
                {state['forecast_error_summary']}

                Power-flow analysis:
                {state['powerflow_analysis']}

                Investigate the supplied indicators. Do not create anomalies
                that are not supported by the evidence. An unusual pattern
                does not prove a grid failure.
                """
            )
        ])

        return {
            "anomaly_analysis": response.model_dump(),
            "anomaly_error": None
        }

    except Exception as e:
        return {
            "anomaly_analysis": None,
            "anomaly_error": f"Anomaly & Risk Agent failed: {e}"
        }


# ---------------------------------------------------------
# Report Generation Agent
# ---------------------------------------------------------

def reportGenerationAgent(state: State, config: RunnableConfig):
    try:
        emit(config, "Generating the FluxTrend energy-intelligence report...")

        if state.get("forecast_analysis") is None and state.get("anomaly_analysis") is None:
            raise ValueError(
                "Both analysis agents failed. A report cannot be generated."
            )

        response = report_llm.invoke([
            SystemMessage(FluxTrend_Report_Prompt),
            HumanMessage(
                f"""
                Country: {state['country']}
                Date range: {state['start_date']} to {state['end_date']}

                Forecast Analysis Agent output:
                {state['forecast_analysis']}

                Anomaly & Risk Analysis Agent output:
                {state['anomaly_analysis']}

                Forecast Analysis Agent error:
                {state['forecast_error']}

                Anomaly & Risk Agent error:
                {state['anomaly_error']}

                Prepare a consolidated energy-intelligence report.
                Clearly mention unavailable analysis if an agent failed.
                Do not invent missing findings, measurements or recommendations.
                """
            )
        ])

        return {
            "final_report": response.model_dump(),
            "report_error": None
        }

    except Exception as e:
        return {
            "final_report": None,
            "report_error": f"Report Generation Agent failed: {e}"
        }


# ---------------------------------------------------------
# LangGraph Architecture
# ---------------------------------------------------------

graph = StateGraph(State)

graph.add_node("prepareAnalysisData", prepareAnalysisData)
graph.add_node("forecastAnalysisAgent", forecastAnalysisAgent)
graph.add_node("anomalyRiskAgent", anomalyRiskAgent)
graph.add_node("reportGenerationAgent", reportGenerationAgent)

graph.add_edge(START, "prepareAnalysisData")

# Parallel execution of the two analysis agents
graph.add_edge("prepareAnalysisData", "forecastAnalysisAgent")
graph.add_edge("prepareAnalysisData", "anomalyRiskAgent")

# Both branches must finish before report generation starts
graph.add_edge("forecastAnalysisAgent", "reportGenerationAgent")
graph.add_edge("anomalyRiskAgent", "reportGenerationAgent")

graph.add_edge("reportGenerationAgent", END)

agent_app = graph.compile()


# ---------------------------------------------------------
# Function used by FastAPI / main backend
# ---------------------------------------------------------

def runFluxTrendAnalysis(
    country: str,
    start_date: str,
    end_date: str,
    forecast_data: List[Dict[str, Any]],
    model_comparison_data: Optional[Dict[str, Any]] = None,
    config: Optional[RunnableConfig] = None
):
    try:
        result = agent_app.invoke(
            {
                "country": country,
                "start_date": start_date,
                "end_date": end_date,
                "forecast_data": forecast_data,
                "model_comparison_data": model_comparison_data or {},

                "performance_metrics": {},
                "forecast_error_summary": {},
                "anomaly_indicators": [],
                "powerflow_analysis": {},

                "forecast_analysis": None,
                "anomaly_analysis": None,
                "final_report": None,

                "prepare_error": None,
                "forecast_error": None,
                "anomaly_error": None,
                "report_error": None
            },
            config=sub_config(config, 30) if config else {"recursion_limit": 30}
        )

        return {
            "country": country,
            "start_date": start_date,
            "end_date": end_date,
            "forecast_analysis": result.get("forecast_analysis"),
            "anomaly_analysis": result.get("anomaly_analysis"),
            "final_report": result.get("final_report"),
            "errors": {
                "prepare_error": result.get("prepare_error"),
                "forecast_error": result.get("forecast_error"),
                "anomaly_error": result.get("anomaly_error"),
                "report_error": result.get("report_error")
            }
        }

    except Exception as e:
        return {
            "country": country,
            "start_date": start_date,
            "end_date": end_date,
            "forecast_analysis": None,
            "anomaly_analysis": None,
            "final_report": None,
            "errors": {
                "graph_error": str(e)
            }
        }


# ---------------------------------------------------------
# Example invocation
# ---------------------------------------------------------

# result = runFluxTrendAnalysis(
#     country="DE",
#     start_date="2026-12-01",
#     end_date="2026-12-15",
#     forecast_data=your_forecast_data,
#     model_comparison_data={}
# )
#
# print(result["final_report"])

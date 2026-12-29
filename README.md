# FluxTrend --- Energy Forecasting & Grid Intelligence

FluxTrend is a machine-learning-based energy forecasting web application
that predicts **electricity load, wind generation, and solar generation
24 hours ahead**. It combines historical energy behaviour with weather,
calendar, and cross-border electricity-flow features, then presents
forecasts through an interactive dashboard.

**Live application:** https://fluxtrend.vercel.app/

## Table of Contents

-   [Overview](#overview)
-   [Features](#features)
-   [Architecture](#architecture)
-   [Machine Learning](#machine-learning)
-   [Agentic AI Layer](#agentic-ai-layer)
-   [Technology Stack](#technology-stack)
-   [Application Workflow](#application-workflow)
-   [API Endpoints](#api-endpoints)
-   [Project Structure](#project-structure)
-   [Run Locally](#run-locally)
-   [Environment Variables](#environment-variables)
-   [Deployment](#deployment)
-   [Evaluation](#evaluation)
-   [Limitations](#limitations)
-   [Future Improvements](#future-improvements)

## Overview

Electricity demand and renewable generation vary with time, weather, and
seasonal conditions. In interconnected electricity systems, cross-border
power transfers can also provide useful context.

FluxTrend uses three separate LightGBM regression models:

  Target             Description                   Forecast horizon
  ------------------ ----------------------------- ------------------
  Electricity load   Total electricity demand      24 hours ahead
  Wind generation    Total wind power generation   24 hours ahead
  Solar generation   Aggregated solar generation   24 hours ahead

For a feature timestamp `t`, each model predicts the corresponding
target at `t + 24 hours`. This is a fixed 24-hour-ahead prediction, not
a sequence of 24 future hourly values.

## Features

-   Three independent forecasting models for load, wind, and solar.
-   Country selection through an interactive map.
-   Initial and final date selection.
-   Interactive forecast charts.
-   Actual-versus-predicted comparison where actual values are
    available.
-   Engineered electricity inflow, outflow, and net-power features.
-   AI-assisted forecast and anomaly/risk analysis.
-   Deployed frontend and backend.

## Architecture

The application contains four main layers:

1.  **Data preparation:** Clean and align energy, weather, calendar, and
    PowerFlow data.
2.  **Forecasting:** Load saved LightGBM models and generate
    predictions.
3.  **Backend:** FastAPI accepts requests, runs inference, and returns
    JSON.
4.  **Frontend and analysis:** The dashboard displays charts; LangGraph
    generates a structured narrative report.

``` text
Energy + Weather + Calendar + PowerFlow Data
                    |
             Data Preparation
                    |
            Feature Engineering
                    |
        +-----------+-----------+
        |           |           |
     Load Model  Wind Model  Solar Model
        |           |           |
        +-----------+-----------+
                    |
              FastAPI Backend
                    |
             Vercel Dashboard
                    |
             Forecast Charts
                    |
               /getReport
                    |
             LangGraph Workflow
                    |
       +------------+------------+
       |            |            |
    Forecast     Anomaly &     Report
    Analysis     Risk Analysis Generation
       |            |            |
       +------------+------------+
                    |
               Agent Review
```

## Machine Learning

### Models

FluxTrend uses three independently trained **LightGBM regression
models** because electricity load, wind generation, and solar generation
have different patterns and forecasting difficulty.

### Feature Engineering

  -----------------------------------------------------------------------
  Feature group                       Examples
  ----------------------------------- -----------------------------------
  Lag features                        Lag 1, lag 24, lag 168

  Rolling statistics                  24-hour rolling mean and standard
                                      deviation; 168-hour rolling mean

  Time features                       Hour-of-day and day-of-week
                                      sine/cosine encodings

  Calendar features                   Weekend, holiday, and seasonal
                                      indicators

  Weather features                    Air temperature, dewpoint, relative
                                      humidity, CDD, HDD

  PowerFlow features                  Total inflow, total outflow, net
                                      power, lagged and rolling flow
                                      values
  -----------------------------------------------------------------------

### PowerFlow Engineering

Interconnector records are aggregated to represent electricity transfers
for each country and timestamp.

``` text
Net Power = Total Inflow - Total Outflow
```

-   Positive net power indicates a net importer.
-   Negative net power indicates a net exporter.

Historical lagged and rolling PowerFlow features provide grid context.
Feature availability at forecast issue time must be checked to avoid
using information that would not genuinely be available when a
prediction is made.

### Training and Evaluation Design

The project uses a chronological train/test split: earlier observations
are used for training, while later observations are held out for
testing. This is more suitable for forecasting than randomly mixing
earlier and later timestamps.

## Agentic AI Layer

FluxTrend uses **LangGraph** to coordinate an analysis workflow. The
agents interpret prepared evidence; they do not replace the numerical
forecasting models.

  -----------------------------------------------------------------------
  Agent                               Responsibility
  ----------------------------------- -----------------------------------
  Forecast Analysis Agent             Summarises load, wind, and solar
                                      forecast behaviour and compares
                                      predictions with actual values
                                      where available.

  Anomaly & Risk Analysis Agent       Reviews large forecast errors and
                                      unusual periods, describing
                                      candidate risks with appropriate
                                      caution.

  Report Generation Agent             Combines specialist outputs into a
                                      structured report with findings and
                                      limitations.
  -----------------------------------------------------------------------

The workflow uses structured outputs to make responses consistent.
Numerical calculations and data preparation remain Python
responsibilities wherever practical.

**Note:** The current agentic workflow does not include a separate
SHAP-analysis agent.

## Technology Stack

  Area                  Technologies
  --------------------- --------------------------------------------
  Programming           Python, JavaScript
  Machine learning      LightGBM, pandas, NumPy, scikit-learn
  Backend               FastAPI, Uvicorn
  Agent orchestration   LangGraph, LangChain
  Language model        Google Gemini via `langchain-google-genai`
  Frontend              HTML, CSS, JavaScript, Bootstrap
  Charts                Chart.js
  Map interface         Leaflet
  Frontend hosting      Vercel
  Backend hosting       Render

## Application Workflow

1.  Open the [FluxTrend web application](https://fluxtrend.vercel.app/).
2.  Select a supported country using the map.
3.  Choose the initial and final dates.
4.  Submit the request using the Predict action.
5.  The frontend sends the country and date range to FastAPI.
6.  The backend selects prepared records and generates load, wind, and
    solar predictions.
7.  The frontend displays the forecast charts.
8.  The Agent Review workflow generates a report for the selected
    period.

## API Endpoints

### `GET /predict`

Generates load, wind, and solar predictions for a selected country and
date range.

  Query parameter   Description
  ----------------- ------------------------------
  `country`         Supported country identifier
  `date1`           Start date
  `date2`           End date

Example:

``` http
GET /predict?country=DE&date1=2024-01-01&date2=2024-01-03
```

Replace the example country identifier and dates with values supported
by the deployed dataset.

### `GET /getReport`

Runs the agentic analysis workflow for the selected country and date
range. It prepares analysis inputs, invokes the LangGraph workflow, and
returns forecast analysis, anomaly/risk analysis, the final report, and
any reported errors. Refer to the backend implementation for the exact
response schema.

## Project Structure

The following is a conceptual layout; adjust it to match the repository
if the actual folders differ.

``` text
FluxTrend/
|
+-- Backend/
|   +-- main.py
|   +-- routers/
|       +-- Predictor.py
|       +-- Reporter.py
|       +-- prompts.py
|
+-- Models/
|   +-- load_model.txt
|   +-- wind_model.txt
|   +-- solar_model.txt
|
+-- Datasets/
|   +-- processed/
|       +-- <country>.csv
|
+-- Frontend/
|   +-- index.html
|   +-- CSS/
|   +-- JS/
|
+-- requirements.txt
+-- README.md
```

Keep large model and dataset files out of Git if repository size limits
require external model/data hosting.

## Run Locally

### 1. Clone the repository

``` bash
git clone <YOUR_REPOSITORY_URL>
cd FluxTrend
```

### 2. Create a virtual environment

Python 3.12 is the development environment used for this project.

**Windows PowerShell**

``` powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux / macOS**

``` bash
python3.12 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

``` bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create the environment file expected by the backend and provide the
Google API key used by the Gemini integration. For example, if the code
expects `GOOGLE_API_KEY`:

``` env
GOOGLE_API_KEY=your_google_api_key
```

Do not commit `.env` files or API keys to Git.

### 5. Check model and dataset paths

Ensure the saved model files and processed country datasets exist at the
paths expected by the backend.

### 6. Start the backend

Run from the project root:

``` bash
uvicorn Backend.main:app --reload
```

The API should be available at `http://127.0.0.1:8000`. FastAPI
documentation is normally available at `http://127.0.0.1:8000/docs`.

### 7. Run the frontend

Serve the frontend using a local development server. Configure its API
base URL to `http://127.0.0.1:8000`. Avoid opening the HTML file
directly with a `file://` URL, as this can cause browser-origin and CORS
issues.

## Environment Variables

  -----------------------------------------------------------------------
  Variable                            Purpose
  ----------------------------------- -----------------------------------
  `GOOGLE_API_KEY`                    API key for the Gemini integration,
                                      if this is the variable expected by
                                      the installed Google GenAI
                                      integration.

  -----------------------------------------------------------------------

Use the exact variable name expected by the backend code and installed
library version. Store production secrets in the hosting provider's
environment settings rather than source control.

## Deployment

### Frontend --- Vercel

The public frontend is deployed at:

https://fluxtrend.vercel.app/

### Backend --- Render

The FastAPI backend is deployed on Render. The package-based startup
command used by the project is:

``` bash
uvicorn Backend.main:app --host 0.0.0.0 --port $PORT
```

Configure required environment variables in Render. Ensure the backend
CORS configuration allows requests from the deployed Vercel origin.

## Model Evaluation

The following R² values were recorded in an earlier Model A evaluation:

  Target     Training R²   Test R²
  -------- ------------- ---------
  Load            0.9997    0.9950
  Wind            0.9953    0.5964
  Solar           0.9937    0.9254

These are historical project evaluation values, not a guarantee of
performance for every country or date range. The wind model shows a
larger training-to-test performance gap.

A more complete evaluation should include MAE and RMSE, baseline
comparisons, per-country results, and additional chronological holdout
periods.

## Limitations

-   Forecast quality depends on dataset coverage and quality.
-   Model performance differs across load, wind, and solar targets.
-   The recorded wind test performance is weaker than the load and solar
    results.
-   PowerFlow features must be checked for availability at forecast
    issue time to prevent data leakage.
-   Predictions are fixed 24-hour-ahead point forecasts.
-   AI-generated analysis supports interpretation and should be reviewed
    by a human.
-   FluxTrend is an analytical project, not an operational grid-control
    or fault-diagnosis system.

## Future Improvements

-   Evaluate models across additional chronological test windows and
    countries.
-   Improve wind-model generalisation.
-   Add forecast uncertainty intervals or probabilistic predictions.
-   Strengthen automated API and frontend regression testing.
-   Make forecast-origin and target-time labels more prominent.
-   Add report export and saved forecast comparisons.
-   Monitor data drift and model performance as new observations become
    available.

------------------------------------------------------------------------

## Project

**FluxTrend --- Energy Forecasting & Grid Intelligence**

Live application: https://fluxtrend.vercel.app/

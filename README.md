# Renewable Train Energy Monitoring

Portfolio project: a decision-support dashboard for charging a battery train
from solar and wind generation at route stations in Kazakhstan.

The prototype calculates 24-hour renewable-energy scenarios, estimates BESS
state of charge, and produces rule-based EMS recommendations for dispatchers.
It is an IT-energy project focused on APIs, energy analytics, operational
scenarios, and a usable dashboard.

## Honest Scope

This repository contains a deterministic calculation prototype. It does **not**
use a trained machine-learning model or a large language model. The forecast
curves are produced from station design inputs and scenario multipliers; the
EMS recommendations are transparent operational rules. Dashboard fleet and
infrastructure indicators are illustrative demo values, not live telemetry.

## What It Demonstrates

- Python standard-library HTTP backend with JSON REST endpoints.
- Responsive Russian-language web dashboard with energy and SOC charts.
- Renewable generation, charging load, BESS SOC, and route risk calculations.
- Scenario analysis for weather, demand, and higher-speed operation.
- Basic operational safeguards: readiness endpoint, security headers,
  path-traversal protection, rate limiting, and JSONL request logging.
- Automated validation of calculation scenarios and decision outputs.

## Technology Stack

| Layer | Technologies |
| --- | --- |
| Backend | Python 3, `http.server`, JSON REST API |
| Analytics | Deterministic 24-hour forecasting and EMS rules |
| Frontend | HTML, CSS, vanilla JavaScript, inline SVG charts |
| Verification | `unittest`, GitHub Actions |

## Architecture

```text
Station design inputs + scenario factors
              |
              v
24-hour forecast engine -----> quality validation report
              |
              v
Rule-based EMS decision support
              |
              v
REST API + monitoring dashboard
```

## Data Scope And Attribution

The embedded station values are summarized inputs prepared for a diploma
prototype; raw third-party downloads are not distributed in this repository.

- Solar-energy input review used the European Commission Joint Research Centre
  PVGIS tool and its PVGIS-ERA5 dataset documentation.
- Wind-energy input review used the Global Wind Atlas. Global Wind Atlas works
  are available under `CC BY 4.0`; attribution details are recorded in
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

The values support a software and scenario-analysis demonstration, not an
investment decision or a certified engineering design.

## Run Locally

The project has no third-party Python dependencies.

```powershell
python -m renewable_train_monitoring.app.server --check
python -m renewable_train_monitoring.app.server --host 127.0.0.1 --port 8010
```

Open <http://127.0.0.1:8010/> after starting the server.

## REST Endpoints

| Endpoint | Purpose |
| --- | --- |
| `/api/health` | Service health |
| `/api/ready` | Prototype readiness and available data |
| `/api/stations` | Station reference data |
| `/api/scenarios` | Available operating scenarios |
| `/api/dashboard?station=turkestan&scenario=base` | Dashboard payload |
| `/api/forecast-metrics` | Calculation and decision checks |
| `/api/system-audit` | Architecture checklist |

## Verify

```powershell
python -m unittest discover -s tests -v
python -m renewable_train_monitoring.app.server --check
```

## Repository Structure

```text
renewable_train_monitoring/
  app/
    data.py          # Station and scenario inputs
    forecasting.py   # 24-hour energy and BESS calculations
    ems.py           # Rule-based dispatch recommendations
    quality.py       # Scenario validation and architecture audit
    server.py        # API and static dashboard server
  static/index.html  # Dashboard interface
tests/               # Unit tests for calculations and decisions
```

## Development Roadmap

- Replace embedded inputs with PostgreSQL/TimescaleDB telemetry storage.
- Add typed FastAPI schemas and OpenAPI documentation.
- Introduce authenticated roles for dispatcher and engineer workflows.
- Compare forecast methods against observed station telemetry when available.

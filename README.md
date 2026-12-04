# Italy Energy Market & Weather Analytics Platform

[![CI Pipeline](https://github.com/petitoandrea-jpg/italy-energy-analytics-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/petitoandrea-jpg/italy-energy-analytics-platform/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PostgreSQL 16](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![dbt Core](https://img.shields.io/badge/dbt%20Core-1.8+-FF694B?logo=dbt&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

Production-style **Data & Analytics Engineering platform** that ingests real hourly European electricity market data and meteorological observations into **PostgreSQL 16**, transforms them via **dbt Core** into a tested Star Schema and analytical marts, and continuously validates every layer through **GitHub Actions CI/CD**.

> **Live Interactive Data Lineage & Catalog (dbt Docs):** Enable GitHub Pages in repo settings to publish automatically at `https://petitoandrea-jpg.github.io/italy-energy-analytics-platform/`

---

## Business Problem & Analytical Questions

Italy's electricity market is shaped by strong zonal congestion (`IT-North` vs `IT-South`), high natural-gas marginal price sensitivity, and rapid solar penetration creating pronounced intraday **Duck Curves**. This platform equips energy analysts, pricing teams, and utility retailers to answer:

1. **Merit Order Effect:** How strongly do solar radiation and renewable generation share compress wholesale electricity prices (`EUR/MWh`) across hours of the day?
2. **Zonal & European Spreads:** When do `IT-North` and `IT-South` diverge, and what is Italy's daily price premium over the German/Luxembourg benchmark (`DE-LU`)?
3. **Volatility & Anomaly Detection:** Which days exhibit statistically anomalous price spikes (`|Z-score| >= 2.0` against a 30-day rolling baseline)?
4. **Retailer Margin Simulation:** How exposed is an Italian energy retailer selling a fixed-price tariff (`125 EUR/MWh` default) when procurement is weighted across Italian **ARERA time bands (`F1`, `F2`, `F3`)**?

---

## Architecture

```mermaid
flowchart LR
    A[Energy-Charts API<br/>Spot Prices & IT Generation] --> C[Python Ingestion CLI<br/>httpx + Tenacity + Pydantic]
    B[Open-Meteo Archive API<br/>Milan & Naples Weather] --> C
    C -->|Idempotent UPSERT| D[(PostgreSQL 16<br/>raw schema)]
    D --> E[dbt Staging<br/>Deduplication, UTC -> Europe/Rome,<br/>Sub-hourly Normalization]
    E --> F[dbt Intermediate<br/>Generation Pivot & ARERA F1/F2/F3]
    F --> G[dbt Marts<br/>Incremental Fact, Star Schema,<br/>30d Z-Score Risk & Margin Sim]
    G --> H[dbt Test & Custom SQL Assertions]
    G --> I[Static dbt Docs<br/>GitHub Pages Lineage]
```

---

## Engineering Highlights

| Capability | Implementation Detail |
| :--- | :--- |
| **Multi-Source Real APIs** | Combines **Fraunhofer ISE Energy-Charts** (`IT-North`, `IT-South`, `DE-LU` spot prices + Italian power generation mix) with **Open-Meteo** hourly weather for Milan (`IT-North`) and Naples (`IT-South`). Zero API keys required. |
| **Idempotent & Resilient Ingestion** | `httpx` + `tenacity` exponential backoff, monthly date-chunking, strict **Pydantic v2** data contracts, and transactional `INSERT ... ON CONFLICT DO UPDATE` upserts on natural primary keys. |
| **Sub-Hourly & DST Safety** | Normalizes mixed 15-min/60-min generation feeds to hourly grain, stores canonical timestamps in **UTC**, and derives Italian **ARERA F1/F2/F3** time bands in `Europe/Rome` local time. |
| **Incremental Warehouse Modeling** | `fct_hourly_energy_market` uses `materialized='incremental'` (`delete+insert`) with a **48-hour lookback window** to absorb late-arriving market revisions cleanly. |
| **Statistical & Pricing Marts** | Pure SQL Window Functions compute 7-day/30-day rolling volatility, 30-day Z-score anomaly detection, profile-shaping costs, and retailer margin compression alerts. |
| **Automated CI/CD** | Every push runs `ruff`, `pytest` (mocked via `respx`), double-ingestion idempotency checks against a live PostgreSQL 16 service container, `dbt build --full-refresh`, incremental `dbt build`, and static `dbt docs` generation. |

---

## Data Model (dbt Lineage)

| Layer | Model | Materialization | Purpose |
| :--- | :--- | :--- | :--- |
| **Staging** | `stg_spot_prices` | View | Deduplicated hourly spot prices (`EUR/MWh`) with UTC & `Europe/Rome` timestamps. |
| **Staging** | `stg_power_generation` | View | Hourly-normalized Italian generation mix classified into `renewable`, `fossil`, `storage`, `system_metric`. |
| **Staging** | `stg_weather_hourly` | View | Cleaned hourly temperature, solar radiation, and wind speed per Italian zone. |
| **Intermediate** | `int_generation_hourly_pivoted` | View | Pivoted generation MW by source + `renewable_share_pct`, `solar_share_pct`, `gas_share_pct`. |
| **Intermediate** | `int_energy_weather_hourly` | View | Multi-source join enriched with Italian ARERA time bands (`F1`, `F2`, `F3`). |
| **Marts** | `dim_bidding_zone` | Table | Reference metadata for `IT-North`, `IT-South`, and `DE-LU`. |
| **Marts** | `dim_date_hour` | Table | Hourly calendar dimension with weekday/weekend flags, seasons, and ARERA bands. |
| **Marts** | `fct_hourly_energy_market` | **Incremental** | Core hourly fact table joining spot prices, generation mix, and weather. |
| **Marts** | `mart_daily_pricing_risk` | Table | Daily F1/F2/F3 averages, intraday spreads, 30d rolling volatility, Z-score anomalies, and zonal spreads. |
| **Marts** | `mart_retailer_margin_sim` | Table | Monthly fixed-tariff vs weighted spot procurement simulation and margin risk status. |

**Data Quality Tests (`dbt test`):**
* Schema assertions: `unique`, `not_null`, `accepted_values`, and foreign-key `relationships` across facts and dimensions.
* Custom singular SQL tests:
  * `assert_no_missing_hours.sql` — guarantees continuous hourly series in UTC (DST-safe).
  * `assert_reasonable_spot_prices.sql` — enforces European EPEX/GME technical price bounds (`-500` to `4000 EUR/MWh`).
  * `assert_renewable_share_bounds.sql` — validates renewable share percentage within `[0, 100]%`.

---

## Quickstart (One Command with Docker)

### Prerequisites
* Docker Desktop (with Docker Compose v2)

### 1. Configure environment
```bash
cp .env.example .env
```

### 2. Start PostgreSQL 16 and build the app container
```bash
docker compose up -d postgres
docker compose --profile cli build app
```

### 3. Ingest 12 months of real data from Energy-Charts & Open-Meteo
```bash
docker compose --profile cli run --rm app python -m ingestion.main --mode live --days 365
```
*(Want an instant offline smoke test first? Swap `--mode live --days 365` with `--mode sample --days 45`.)*

### 4. Build all dbt models and run every data quality test
```bash
docker compose --profile cli run --rm app dbt build --full-refresh --project-dir dbt_project --profiles-dir dbt_project
```

### 5. Run code quality & unit tests
```bash
docker compose --profile cli run --rm app ruff check src tests
docker compose --profile cli run --rm app pytest -v
```

### 6. Explore interactive dbt Docs & Data Lineage locally
```bash
docker compose --profile cli run --rm --service-ports app sh -c \
  "dbt docs generate --project-dir dbt_project --profiles-dir dbt_project && \
   dbt docs serve --project-dir dbt_project --profiles-dir dbt_project --host 0.0.0.0 --port 8080"
```
Open `http://localhost:8080` in your browser.

---

## Sample Analytical Queries

### Top 10 Anomalous Price Spike Days (`|Z-score| >= 2.0`)
```sql
SELECT
    date_rome,
    bidding_zone,
    avg_price_eur_mwh,
    rolling_30d_avg_price,
    price_zscore_30d,
    avg_renewable_share_pct,
    north_south_spread_eur_mwh
FROM marts.mart_daily_pricing_risk
WHERE is_anomalous_price_day
ORDER BY abs(price_zscore_30d) DESC
LIMIT 10;
```

### Monthly Retailer Margin Compression Monitor
```sql
SELECT
    month_start_rome,
    bidding_zone,
    fixed_tariff_eur_mwh,
    weighted_procurement_cost_eur_mwh,
    profile_shaping_cost_eur_mwh,
    gross_margin_eur_mwh,
    gross_margin_pct,
    risk_status
FROM marts.mart_retailer_margin_sim
ORDER BY month_start_rome DESC, bidding_zone;
```

---

## Repository Structure

```text
italy-energy-analytics-platform/
├── .github/workflows/
│   ├── ci.yml                              # Lint, pytest, idempotent load, dbt full + incremental build
│   └── docs.yml                            # Auto-deploy static dbt docs to GitHub Pages
├── docker/
│   └── Dockerfile                          # Python 3.12 + dbt-postgres image
├── sql/
│   └── init_raw_schema.sql                 # PostgreSQL raw schema DDL with natural PKs
├── src/ingestion/
│   ├── config.py                           # Pydantic Settings, zones, weather stations
│   ├── schemas.py                          # Pydantic v2 data validation contracts
│   ├── clients.py                          # httpx + tenacity API clients with date chunking
│   ├── loader.py                           # Transactional psycopg v3 UPSERT loader
│   ├── sample_data.py                      # Deterministic offline generator for CI/smoke tests
│   └── main.py                             # Parameterized CLI (--mode, --days, --start-date, --end-date)
├── tests/
│   └── test_ingestion.py                   # Unit tests with respx HTTP mocks
├── dbt_project/
│   ├── macros/generate_schema_name.sql     # Clean custom schema naming
│   ├── models/
│   │   ├── staging/                        # stg_spot_prices, stg_power_generation, stg_weather_hourly
│   │   ├── intermediate/                   # int_generation_hourly_pivoted, int_energy_weather_hourly
│   │   └── marts/                          # dim_*, fct_hourly_energy_market, mart_*
│   ├── tests/                              # Custom singular SQL quality assertions
│   ├── dbt_project.yml
│   └── profiles.yml
├── docker-compose.yml
├── Makefile
├── pyproject.toml
└── README.md
```

---

## Documented Simplifications & Next Steps

* **ARERA Holidays:** Italian `F1/F2/F3` bands are calculated on weekdays, Saturdays, and Sundays; adding a dbt seed table of Italian national public holidays (which follow `F3` all day) is the next logical enhancement.
* **Orchestration:** The CLI and dbt commands are cleanly decoupled and ready to be scheduled via **Airflow**, **Dagster**, or **Prefect**.
* **BI / AI Layer:** All `marts.*` tables are Star-Schema ready for direct connection to **Power BI**, **Metabase**, or a Text-to-SQL AI Agent.

---

**Author:** Andrea Petito — B.Sc. in Statistics & Computer Science (L-41)

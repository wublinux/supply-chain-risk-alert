# ⚠️ Supply Chain Risk Alert System

> **Multi-dimensional supplier risk intelligence system** covering delivery delays, price volatility, quality incidents, and sentiment risks. From reactive firefighting to proactive risk management.

[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.31+-red.svg)](https://streamlit.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

---

## 📖 Table of Contents

- [Why This System?](#-why-this-system)
- [Core Features](#-core-features)
- [Risk Model Explained](#-risk-model-explained)
- [Quick Start](#-quick-start)
- [Project Architecture](#-project-architecture)
- [Data Dictionary](#-data-dictionary)
- [API Documentation](#-api-documentation)
- [Technical Decisions](#-technical-decisions)
- [Roadmap](#-roadmap)

---

## 🎯 Why This System?

### The "Black Swan" Problem in Supply Chain

According to McKinsey research, **a company experiences 1-2 months of supply disruption every 3.7 years on average**, with losses up to **45% of annual profit**. Yet most procurement teams still rely on:

- 📊 Excel spreadsheets scattered across departments
- 👤 Manual tracking of dozens (or hundreds) of suppliers
- 🔥 Reactive firefighting instead of proactive prevention
- 📉 Risk signals buried in data oceans

### From "Reactive Response" to "Proactive Alert"

This system transforms supplier risk management by:

| Before | After |
|--------|-------|
| Wait for monthly review meetings | Real-time risk scoring |
| Excel-based manual tracking | Automated multi-dimensional analysis |
| "I didn't know there was a problem" | Early warning before issues escalate |
| Gut-feel decisions | Data-driven risk quantification |

### Real-World Scenario

> **Zhang Wei, a procurement manager**, manages 50+ suppliers. Last quarter, a key aluminum supplier had environmental issues that caused 3-week production delays. By the time Zhang found out, the assembly line had already stopped. With this system, the risk would have been flagged **2 weeks earlier** through delivery trend deterioration and negative news sentiment.

---

## ✨ Core Features

### 📊 Risk Overview Dashboard
*"一眼看清哪些供应商在'冒烟'，不用再翻10个Excel"*

- **4 KPI Cards**: Total suppliers, high-risk count, active alerts, average risk score
- **Risk Distribution**: Pie chart + Kraljic matrix scatter plot
- **Top Risk Table**: Sortable, filterable supplier risk rankings

### 👤 Supplier 360° Profile
*"交货、价格、质量、舆情四维评估，就像供应商的'体检报告'"*

- **Radar Chart**: Visual risk dimension comparison
- **Dimension Drill-down**: Detailed metrics for each risk factor
- **Alert History**: Active alerts and recommended actions

### 💰 Price Anomaly Monitor
*"大宗商品价格波动传导到采购成本前，提前预警"*

- **Price Trends**: Multi-supplier comparison with anomaly markers
- **Contract vs Market**: Deviation tracking for renegotiation triggers
- **Volatility Analysis**: 30/90/365-day rolling standard deviation

### 🔔 Smart Alert Center
*"风险升级自动通知，不用等月度会议才知道出事了"*

- **Severity-based Alerts**: Critical → High → Medium → Low
- **Configurable Rules**: Threshold, trend, and event-based triggers
- **Alert Analytics**: Distribution by type and monthly trends

### 📈 Kraljic Matrix View
*"不是所有供应商都一样重要，战略型和瓶颈型需要差异化管控"*

- **Strategic**: High profit impact, high supply risk → Partner management
- **Bottleneck**: Low profit impact, high supply risk → Supply continuity focus
- **Leverage**: High profit impact, low supply risk → Maximize commercial advantage
- **Non-Critical**: Low profit impact, low supply risk → Simplify procurement

---

## 🧠 Risk Model Explained

### Why Kraljic Matrix for Weight Differentiation?

Different supplier categories have fundamentally different risk impacts:

- A **strategic supplier** (e.g., sole-source specialty alloy) disruption stops your entire production
- A **non-critical supplier** (e.g., packaging) disruption is annoying but manageable

The Kraljic matrix provides a proven framework for differentiated risk management:

| Category | Risk Multiplier | Management Style |
|----------|----------------|------------------|
| Strategic | 1.2x | Partnership, joint planning |
| Bottleneck | 1.3x | Ensure supply continuity |
| Leverage | 1.0x | Commercial optimization |
| Non-Critical | 0.9x | Simplify, automate |

### Why OTIF Instead of Simple "On-Time Rate"?

**OTIF (On-Time In-Full)** measures both timeliness AND completeness:

- On-time but short-shipped? Production line still stops
- Full quantity but 2 weeks late? Customer delivery delayed

OTIF captures the real business impact: **did the supplier deliver what was needed, when it was needed?**

### Why Detect "Anomaly Jumps" Instead of Just "High Volatility"?

A sudden 20% price spike is fundamentally different from gradual 10% volatility:

- **Gradual changes** reflect market trends (manageable)
- **Sudden jumps** signal structural supply chain changes (supplier cost spike, supply shortage, speculation)

Anomaly detection using Isolation Forest catches these sudden shifts before they become normalized in rolling averages.

### Why Sentiment Time Decay?

News impact on risk decays exponentially:

- **3 months ago**: "Supplier X had a fire" → Current risk impact is low
- **3 days ago**: "Supplier X fined for environmental violation" → Current risk impact is high

We use a **7-day half-life** model: news impact halves every week, reflecting how recent events matter more than historical ones.

### Why Sole-Source is an Independent Adjustment?

**Supply continuity is priority #1 in supply chain management.**

Even if a sole-source supplier has good scores across all dimensions, the mere fact that you have no alternative creates elevated risk:

- No competitive pressure on pricing
- No backup if supply disruption occurs
- Negotiation leverage is fundamentally limited

---

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- pip or conda

### Installation

```bash
# Clone the repository
git clone https://github.com/wublinux/supply-chain-risk-alert.git
cd supply-chain-risk-alert

# Install dependencies
make install

# Initialize sample data
make init-data

# Start the dashboard
make dashboard
```

The dashboard will open at `http://localhost:8501`

### Start the API Server

```bash
# In a separate terminal
make api
```

API documentation available at `http://localhost:8000/docs`

### Run Tests

```bash
make test
```

### Docker Deployment

```bash
make docker-up
```

---

## 🏗️ Project Architecture

```mermaid
graph TB
    subgraph "Data Layer"
        CSV[CSV Files] --> Loader[Data Loader]
        Loader --> Models[Pydantic Models]
    end

    subgraph "Risk Assessment"
        Models --> Delivery[Delivery Risk]
        Models --> Price[Price Risk]
        Models --> Quality[Quality Risk]
        Models --> Sentiment[Sentiment Risk]

        Delivery --> Scorer[Risk Scorer]
        Price --> Scorer
        Quality --> Scorer
        Sentiment --> Scorer

        Scorer --> Rules[Rule Engine]
    end

    subgraph "Presentation"
        Scorer --> API[FastAPI]
        Scorer --> Dashboard[Streamlit]
        Rules --> Alerts[Alert System]
    end

    style CSV fill:#e1f5fe
    style Scorer fill:#fff3e0
    style API fill:#e8f5e9
    style Dashboard fill:#fce4ec
```

### Directory Structure

```
supply-chain-risk-alert/
├── README.md                    # This file
├── pyproject.toml               # Project configuration
├── Makefile                     # Quick commands
├── Dockerfile                   # Container config
├── docker-compose.yml           # Multi-service deployment
├── config/
│   └── settings.yaml            # All thresholds and weights
├── data/
│   ├── raw/                     # Source CSV files
│   └── processed/               # Generated data
├── src/
│   ├── models/
│   │   └── schemas.py           # Pydantic data models
│   ├── data/
│   │   └── loader.py            # CSV data loading
│   ├── risk/
│   │   ├── delivery_risk.py     # Delivery risk calculator
│   │   ├── price_risk.py        # Price risk calculator
│   │   ├── quality_risk.py      # Quality risk calculator
│   │   ├── sentiment_risk.py    # Sentiment risk calculator
│   │   ├── scorer.py            # Risk scoring engine
│   │   └── rules.py             # Business rules engine
│   ├── api/
│   │   └── main.py              # FastAPI application
│   └── dashboard/
│       └── app.py               # Streamlit dashboard
├── tests/                       # Test suite
├── scripts/
│   └── init_data.py             # Data initialization
└── docs/                        # Additional documentation
```

---

## 📋 Data Dictionary

### suppliers.csv

| Field | Type | Description |
|-------|------|-------------|
| supplier_id | string | Unique identifier (e.g., SUP001) |
| name | string | Supplier company name |
| category | string | Product category |
| kraljic_category | enum | strategic/bottleneck/leverage/non_critical |
| is_sole_source | boolean | Whether this is a sole-source supplier |
| annual_spend | float | Annual procurement spend (CNY) |
| lead_time_days | int | Standard delivery lead time |
| contract_end_date | date | Contract expiration date |

### deliveries.csv

| Field | Type | Description |
|-------|------|-------------|
| delivery_id | string | Unique delivery identifier |
| supplier_id | string | Supplier reference |
| planned_quantity | int | Ordered quantity |
| actual_quantity | int | Delivered quantity |
| delay_days | int | Days late (0 if on-time) |
| is_critical_material | boolean | Bottleneck material flag |

### prices.csv

| Field | Type | Description |
|-------|------|-------------|
| price_id | string | Unique price record identifier |
| unit_price | float | Unit price in CNY |
| contract_price | float | Contract locked price |
| market_price | float | Current market reference price |
| commodity_index | float | Related commodity index |

### quality_inspections.csv

| Field | Type | Description |
|-------|------|-------------|
| inspection_id | string | Unique inspection identifier |
| ppm | float | Parts per million defective |
| grade | enum | pass/minor_defect/major_defect/critical_defect |
| has_8d | boolean | Whether 8D report required |
| is_8d_closed | boolean | Whether 8D is resolved |

### news_articles.csv

| Field | Type | Description |
|-------|------|-------------|
| article_id | string | Unique article identifier |
| content | string | Article text for sentiment analysis |
| sentiment_score | float | Pre-computed sentiment (-1 to 1) |
| keywords_matched | string | Comma-separated risk keywords |

---

## 📡 API Documentation

### Core Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/suppliers` | GET | List all suppliers with risk scores |
| `/api/v1/suppliers/{id}` | GET | Detailed supplier profile |
| `/api/v1/suppliers/{id}/risk` | GET | Supplier risk assessment |
| `/api/v1/alerts` | GET | Active alerts |
| `/api/v1/dashboard/summary` | GET | Dashboard summary metrics |
| `/api/v1/kraljic-matrix` | GET | Kraljic matrix view |

### Example: Get Top Risk Suppliers

```bash
curl "http://localhost:8000/api/v1/suppliers?sort_by=risk_score&limit=5"
```

Response:
```json
[
  {
    "supplier_id": "SUP001",
    "supplier_name": "华信铝业",
    "risk_score": 78.5,
    "risk_level": "critical",
    "kraljic_category": "strategic",
    "dimensions": {
      "delivery": {"score": 85.2, "weight": 0.30},
      "price": {"score": 72.1, "weight": 0.25},
      "quality": {"score": 65.3, "weight": 0.25},
      "sentiment": {"score": 45.0, "weight": 0.20}
    }
  }
]
```

---

## 🔧 Technical Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| **API Framework** | FastAPI | Async support, auto-docs, type safety |
| **Dashboard** | Streamlit | Rapid prototyping, data-focused UI |
| **Data Validation** | Pydantic | Type safety, runtime validation |
| **ML Anomaly Detection** | Isolation Forest | Unsupervised, works without labeled data |
| **Chinese NLP** | jieba + SnowNLP | Mature, well-tested for Chinese text |
| **Configuration** | YAML + Pydantic | Human-readable + type-safe validation |
| **Logging** | structlog | Structured, JSON-friendly logging |
| **Testing** | pytest | Industry standard, great ecosystem |

---

## 🗺️ Roadmap

- ✅ **v1.0** — Core risk scoring + dashboard + API
- 🔄 **v1.1** — Email/Webhook alert notifications
- 📋 **v1.2** — Supplier collaboration portal (self-service data entry)
- 📋 **v1.3** — ERP integration (SAP/Oracle connector)
- 📋 **v2.0** — Multi-tier supply chain risk (N-Tier risk propagation)

---

## 📊 Sample Data Stories

The included sample data tells real business stories:

### 🔴 华信铝业 (Huaxin Aluminum) — Critical Risk
- **Category**: Strategic supplier
- **Story**: OTIF dropped from 95% to 78% over 3 months due to environmental penalties. Price surged 15%. Two negative news articles about regulatory fines.
- **Lesson**: Environmental compliance is a leading indicator of supply risk

### 🔴 精密模具科技 (Precision Mold Tech) — Critical Risk
- **Category**: Bottleneck + sole-source
- **Story**: Contract expiring in 45 days. Two consecutive quality failures with unclosed 8D reports. Key technical staff left.
- **Lesson**: Sole-source + quality issues + contract expiry = perfect storm

### 🟢 PackRight包装 — Low Risk
- **Category**: Non-critical
- **Story**: Consistent on-time delivery, stable pricing, good quality. Green factory certified.
- **Lesson**: Non-critical suppliers with good fundamentals deserve streamlined management

### 🟡 SteelPro钢材 — Medium Risk
- **Category**: Leverage
- **Story**: Price volatility tracking commodity markets, but delivery and quality remain stable.
- **Lesson**: Price risk alone doesn't make a supplier high-risk if other dimensions are solid

---

## 📄 License

MIT License - see [LICENSE](LICENSE) for details

---

## 👤 Author

**wublinux** — [GitHub](https://github.com/wublinux)

Built with ❤️ for procurement professionals who want to sleep better at night.

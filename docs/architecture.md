# System Architecture

## Overview

The Supply Chain Risk Alert System follows a layered architecture pattern:

```
┌─────────────────────────────────────────────────────────────┐
│                    Presentation Layer                        │
│  ┌─────────────────┐  ┌─────────────────┐  ┌──────────────┐│
│  │   Streamlit     │  │    FastAPI      │  │   Alerts     ││
│  │   Dashboard     │  │    REST API     │  │   System     ││
│  └────────┬────────┘  └────────┬────────┘  └──────┬───────┘│
├───────────┼────────────────────┼──────────────────┼─────────┤
│           │         Risk Assessment Layer         │         │
│  ┌────────┴────────────────────┴──────────────────┴────────┐│
│  │                   Risk Scorer                           ││
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐  ││
│  │  │ Delivery │ │  Price   │ │ Quality  │ │Sentiment │  ││
│  │  │  Risk    │ │  Risk    │ │  Risk    │ │  Risk    │  ││
│  │  └──────────┘ └──────────┘ └──────────┘ └──────────┘  ││
│  └─────────────────────────────────────────────────────────┘│
├─────────────────────────────────────────────────────────────┤
│                      Data Layer                             │
│  ┌─────────────────────────────────────────────────────────┐│
│  │              Data Loader + Pydantic Models              ││
│  └─────────────────────────────────────────────────────────┘│
├─────────────────────────────────────────────────────────────┤
│                    Storage Layer                            │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐      ││
│  │suppliers │ │deliveries│ │  prices  │ │ quality  │      ││
│  │  .csv    │ │  .csv    │ │  .csv    │ │ .csv     │      ││
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘      ││
└─────────────────────────────────────────────────────────────┘
```

## Data Flow

1. **Ingestion**: CSV files loaded by `DataLoader`
2. **Validation**: Pydantic models validate and transform data
3. **Risk Calculation**: Each dimension calculator processes relevant data
4. **Aggregation**: `RiskScorer` combines dimension scores with business rules
5. **Alerting**: `RuleEngine` evaluates scores against configurable rules
6. **Presentation**: Dashboard and API serve results to users

## Component Details

### Data Loader (`src/data/loader.py`)
- Loads CSV files with error handling
- Converts raw data to Pydantic models
- Handles missing/malformed data gracefully

### Risk Calculators (`src/risk/`)
Each calculator focuses on one risk dimension:

| Calculator | Input | Key Algorithms |
|------------|-------|----------------|
| DeliveryRisk | Deliveries | OTIF, delay severity, trend analysis |
| PriceRisk | Prices | Volatility, Isolation Forest, ARIMA |
| QualityRisk | Inspections | PPM, defect severity, 8D tracking |
| SentimentRisk | News | jieba + SnowNLP, keyword matching, time decay |

### Risk Scorer (`src/risk/scorer.py`)
- Aggregates dimension scores with configurable weights
- Applies Kraljic matrix multipliers
- Handles sole-source and contract expiry adjustments
- Generates risk level classification and recommendations

### Rule Engine (`src/risk/rules.py`)
- Configurable threshold-based rules
- Trend-based rules for pattern detection
- Event-based rules for specific conditions
- Severity-based alert classification

## Configuration

All business parameters are externalized in `config/settings.yaml`:
- Risk dimension weights
- Threshold values
- Kraljic multipliers
- Alert rule definitions

This allows tuning without code changes.

"""FastAPI Application Entry Point.

Provides REST API endpoints for supply chain risk assessment.

Endpoints:
- GET /api/v1/suppliers: List all suppliers with risk scores
- GET /api/v1/suppliers/{id}: Get detailed supplier risk profile
- GET /api/v1/suppliers/{id}/risk: Get supplier risk assessment
- GET /api/v1/alerts: Get active alerts
- GET /api/v1/dashboard/summary: Get dashboard summary metrics
- GET /health: Health check endpoint
"""

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import structlog
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from src.data.loader import DataLoader
from src.models.schemas import RiskScore, Supplier
from src.risk.rules import RuleEngine
from src.risk.scorer import RiskScorer

logger = structlog.get_logger()

# Global state (loaded on startup)
data_loader: Optional[DataLoader] = None
risk_scorer: Optional[RiskScorer] = None
rule_engine: Optional[RuleEngine] = None

# Cached data
suppliers_cache: list[Supplier] = []
risk_scores_cache: list[RiskScore] = []
alerts_cache: list[dict] = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler.

    Loads data and initializes calculators on startup.
    """
    global data_loader, risk_scorer, rule_engine
    global suppliers_cache, risk_scores_cache, alerts_cache

    logger.info("application_starting")

    try:
        # Initialize components
        data_loader = DataLoader()
        risk_scorer = RiskScorer()
        rule_engine = RuleEngine()

        # Load data
        data = data_loader.load_all()
        suppliers_cache = data["suppliers"]

        # Group data by supplier
        deliveries_by_supplier: dict[str, list] = {}
        for d in data["deliveries"]:
            if d.supplier_id not in deliveries_by_supplier:
                deliveries_by_supplier[d.supplier_id] = []
            deliveries_by_supplier[d.supplier_id].append(d)

        prices_by_supplier: dict[str, list] = {}
        for p in data["prices"]:
            if p.supplier_id not in prices_by_supplier:
                prices_by_supplier[p.supplier_id] = []
            prices_by_supplier[p.supplier_id].append(p)

        inspections_by_supplier: dict[str, list] = {}
        for i in data["quality_inspections"]:
            if i.supplier_id not in inspections_by_supplier:
                inspections_by_supplier[i.supplier_id] = []
            inspections_by_supplier[i.supplier_id].append(i)

        articles_by_supplier: dict[str, list] = {}
        for a in data["news_articles"]:
            if a.supplier_id not in articles_by_supplier:
                articles_by_supplier[a.supplier_id] = []
            articles_by_supplier[a.supplier_id].append(a)

        # Calculate risk scores
        risk_scores_cache = risk_scorer.calculate_all_suppliers(
            suppliers=suppliers_cache,
            deliveries_by_supplier=deliveries_by_supplier,
            prices_by_supplier=prices_by_supplier,
            inspections_by_supplier=inspections_by_supplier,
            articles_by_supplier=articles_by_supplier,
        )

        # Generate alerts
        alerts_cache = rule_engine.evaluate_all_suppliers(risk_scores_cache)

        logger.info(
            "application_started",
            suppliers=len(suppliers_cache),
            risk_scores=len(risk_scores_cache),
            alerts=len(alerts_cache),
        )

    except Exception as e:
        logger.error("application_start_failed", error=str(e))
        raise

    yield

    logger.info("application_stopping")


# Create FastAPI application
app = FastAPI(
    title="Supply Chain Risk Alert System",
    description="""
    Multi-dimensional supplier risk intelligence system covering:
    - Delivery performance (OTIF, delay severity, trends)
    - Price risk (volatility, anomalies, contract deviation)
    - Quality risk (PPM, defect severity, 8D tracking)
    - Sentiment risk (news analysis, keyword detection)

    Built for procurement professionals to monitor and manage supplier risks proactively.
    """,
    version="1.0.0",
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check() -> dict:
    """Health check endpoint.

    Returns:
        Dictionary with application status
    """
    return {
        "status": "healthy",
        "version": "1.0.0",
        "suppliers_loaded": len(suppliers_cache),
    }


@app.get("/api/v1/suppliers", response_model=list[dict])
async def list_suppliers(
    risk_level: Optional[str] = Query(None, description="Filter by risk level (critical/high/medium/low)"),
    kraljic_category: Optional[str] = Query(None, description="Filter by Kraljic category"),
    sort_by: str = Query("risk_score", description="Sort field (risk_score/name/annual_spend)"),
    limit: int = Query(50, ge=1, le=100, description="Maximum results"),
) -> list[dict]:
    """List all suppliers with risk scores.

    Args:
        risk_level: Filter by risk level
        kraljic_category: Filter by Kraljic category
        sort_by: Sort field
        limit: Maximum results

    Returns:
        List of supplier summaries with risk scores
    """
    results = []

    for score in risk_scores_cache:
        # Apply filters
        if risk_level and score.risk_level.value != risk_level:
            continue
        if kraljic_category and score.kraljic_category.value != kraljic_category:
            continue

        # Find supplier data
        supplier = next(
            (s for s in suppliers_cache if s.supplier_id == score.supplier_id),
            None,
        )

        results.append({
            "supplier_id": score.supplier_id,
            "supplier_name": score.supplier_name,
            "kraljic_category": score.kraljic_category.value,
            "risk_score": score.total_score,
            "risk_level": score.risk_level.value,
            "is_sole_source": score.is_sole_source,
            "contract_expiring": score.contract_expiring,
            "annual_spend": supplier.annual_spend if supplier else 0,
            "alerts_count": len(score.alerts),
            "dimensions": {
                dim: {"score": d.score, "weight": d.weight}
                for dim, d in score.dimensions.items()
            },
        })

    # Sort results
    if sort_by == "risk_score":
        results.sort(key=lambda x: x["risk_score"], reverse=True)
    elif sort_by == "name":
        results.sort(key=lambda x: x["supplier_name"])
    elif sort_by == "annual_spend":
        results.sort(key=lambda x: x["annual_spend"], reverse=True)

    return results[:limit]


@app.get("/api/v1/suppliers/{supplier_id}")
async def get_supplier(supplier_id: str) -> dict:
    """Get detailed supplier information.

    Args:
        supplier_id: Supplier identifier

    Returns:
        Detailed supplier data with risk profile

    Raises:
        HTTPException: If supplier not found
    """
    # Find supplier
    supplier = next(
        (s for s in suppliers_cache if s.supplier_id == supplier_id),
        None,
    )
    if not supplier:
        raise HTTPException(status_code=404, detail=f"Supplier {supplier_id} not found")

    # Find risk score
    risk_score = next(
        (r for r in risk_scores_cache if r.supplier_id == supplier_id),
        None,
    )

    return {
        "supplier": supplier.model_dump(),
        "risk_score": risk_score.model_dump() if risk_score else None,
    }


@app.get("/api/v1/suppliers/{supplier_id}/risk", response_model=RiskScore)
async def get_supplier_risk(supplier_id: str) -> RiskScore:
    """Get supplier risk assessment.

    Args:
        supplier_id: Supplier identifier

    Returns:
        Detailed risk score with dimension breakdown

    Raises:
        HTTPException: If supplier not found
    """
    risk_score = next(
        (r for r in risk_scores_cache if r.supplier_id == supplier_id),
        None,
    )
    if not risk_score:
        raise HTTPException(status_code=404, detail=f"Risk score not found for supplier {supplier_id}")

    return risk_score


@app.get("/api/v1/alerts")
async def list_alerts(
    severity: Optional[str] = Query(None, description="Filter by severity (critical/high/medium/low)"),
    supplier_id: Optional[str] = Query(None, description="Filter by supplier"),
    limit: int = Query(50, ge=1, le=200, description="Maximum results"),
) -> list[dict]:
    """List active alerts.

    Args:
        severity: Filter by severity level
        supplier_id: Filter by supplier
        limit: Maximum results

    Returns:
        List of active alerts
    """
    results = alerts_cache

    # Apply filters
    if severity:
        results = [a for a in results if a["severity"] == severity]
    if supplier_id:
        results = [a for a in results if a["supplier_id"] == supplier_id]

    return results[:limit]


@app.get("/api/v1/dashboard/summary")
async def get_dashboard_summary() -> dict:
    """Get dashboard summary metrics.

    Returns:
        Summary metrics for the dashboard
    """
    # Count by risk level
    risk_distribution = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for score in risk_scores_cache:
        risk_distribution[score.risk_level.value] += 1

    # Count alerts by severity
    alert_distribution = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    for alert in alerts_cache:
        severity = alert.get("severity", "low")
        if severity in alert_distribution:
            alert_distribution[severity] += 1

    # Calculate average risk score
    avg_risk_score = (
        sum(s.total_score for s in risk_scores_cache) / len(risk_scores_cache)
        if risk_scores_cache
        else 0
    )

    # Top risk suppliers
    top_risks = [
        {
            "supplier_id": s.supplier_id,
            "supplier_name": s.supplier_name,
            "risk_score": s.total_score,
            "risk_level": s.risk_level.value,
        }
        for s in risk_scores_cache[:5]
    ]

    return {
        "total_suppliers": len(suppliers_cache),
        "risk_distribution": risk_distribution,
        "alert_distribution": alert_distribution,
        "total_alerts": len(alerts_cache),
        "avg_risk_score": round(avg_risk_score, 1),
        "top_risks": top_risks,
    }


@app.get("/api/v1/kraljic-matrix")
async def get_kraljic_matrix() -> dict:
    """Get suppliers grouped by Kraljic matrix categories.

    Returns:
        Suppliers organized by Kraljic classification
    """
    matrix = {
        "strategic": [],
        "bottleneck": [],
        "leverage": [],
        "non_critical": [],
    }

    for score in risk_scores_cache:
        category = score.kraljic_category.value
        matrix[category].append({
            "supplier_id": score.supplier_id,
            "supplier_name": score.supplier_name,
            "risk_score": score.total_score,
            "risk_level": score.risk_level.value,
        })

    return matrix

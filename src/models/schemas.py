"""Pydantic data models for Supply Chain Risk Alert System.

This module defines the core data structures used throughout the system,
ensuring type safety and data validation at every layer.
"""

from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


# ============================================================================
# Enums
# ============================================================================

class RiskLevel(str, Enum):
    """Risk level classification following industry standards."""
    CRITICAL = "critical"  # >= 75: Immediate action required
    HIGH = "high"          # >= 60: Escalate to management
    MEDIUM = "medium"      # >= 40: Monitor closely
    LOW = "low"            # < 40: Normal monitoring


class KraljicCategory(str, Enum):
    """Kraljic Matrix supplier classification.

    Strategic: High profit impact, high supply risk - manage as partners
    Bottleneck: Low profit impact, high supply risk - ensure supply continuity
    Leverage: High profit impact, low supply risk - maximize commercial advantage
    NonCritical: Low profit impact, low supply risk - simplify procurement
    """
    STRATEGIC = "strategic"
    BOTTLENECK = "bottleneck"
    LEVERAGE = "leverage"
    NON_CRITICAL = "non_critical"


class AlertSeverity(str, Enum):
    """Alert severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class DeliveryStatus(str, Enum):
    """Delivery status tracking."""
    ON_TIME = "on_time"
    SLIGHT_DELAY = "slight_delay"    # 1-3 days
    MODERATE_DELAY = "moderate_delay"  # 4-7 days
    SEVERE_DELAY = "severe_delay"    # 8-14 days
    CRITICAL_DELAY = "critical_delay"  # > 14 days


class QualityGrade(str, Enum):
    """Quality inspection grades."""
    PASS = "pass"
    MINOR_DEFECT = "minor_defect"      # Acceptable with concession
    MAJOR_DEFECT = "major_defect"      # Return/rework required
    CRITICAL_DEFECT = "critical_defect"  # Line stoppage / customer complaint


# ============================================================================
# Core Data Models
# ============================================================================

class Supplier(BaseModel):
    """Supplier master data model.

    Represents a supplier with their classification, contact information,
    and risk-relevant attributes.
    """
    supplier_id: str = Field(..., description="Unique supplier identifier")
    name: str = Field(..., description="Supplier company name")
    name_en: Optional[str] = Field(None, description="English name (for international suppliers)")
    category: str = Field(..., description="Product category (e.g., 'raw_material', 'packaging')")
    kraljic_category: KraljicCategory = Field(..., description="Kraljic matrix classification")
    is_sole_source: bool = Field(False, description="Whether this is a sole-source supplier")
    country: str = Field("China", description="Supplier country")
    region: str = Field(..., description="Supplier region/province")
    contact_person: str = Field(..., description="Primary contact name")
    contact_email: str = Field(..., description="Contact email")
    contact_phone: Optional[str] = Field(None, description="Contact phone")
    certification: Optional[str] = Field(None, description="Quality certifications (ISO9001, etc.)")
    contract_end_date: Optional[date] = Field(None, description="Contract expiration date")
    annual_spend: float = Field(..., ge=0, description="Annual spend in CNY")
    payment_terms: str = Field("net_30", description="Payment terms")
    lead_time_days: int = Field(..., ge=0, description="Standard lead time in days")
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)


class DeliveryRecord(BaseModel):
    """Delivery tracking record.

    Tracks each delivery's planned vs actual performance,
    enabling OTIF (On-Time In-Full) analysis.
    """
    delivery_id: str = Field(..., description="Unique delivery identifier")
    supplier_id: str = Field(..., description="Supplier reference")
    order_id: str = Field(..., description="Purchase order reference")
    product_sku: str = Field(..., description="Product SKU delivered")
    product_name: str = Field(..., description="Product description")
    is_critical_material: bool = Field(False, description="Whether this is a bottleneck material")
    planned_quantity: int = Field(..., gt=0, description="Ordered quantity")
    actual_quantity: int = Field(..., ge=0, description="Delivered quantity")
    planned_date: date = Field(..., description="Requested delivery date")
    actual_date: Optional[date] = Field(None, description="Actual delivery date")
    delay_days: int = Field(0, ge=0, description="Days late (0 if on-time)")
    status: DeliveryStatus = Field(DeliveryStatus.ON_TIME, description="Delivery status")
    notes: Optional[str] = Field(None, description="Delivery notes")
    created_at: datetime = Field(default_factory=datetime.now)


class PriceRecord(BaseModel):
    """Price tracking record.

    Records price information for trend analysis, anomaly detection,
    and contract vs market comparison.
    """
    price_id: str = Field(..., description="Unique price record identifier")
    supplier_id: str = Field(..., description="Supplier reference")
    product_sku: str = Field(..., description="Product SKU")
    product_name: str = Field(..., description="Product description")
    category: str = Field(..., description="Product category for commodity tracking")
    unit_price: float = Field(..., gt=0, description="Unit price in CNY")
    currency: str = Field("CNY", description="Price currency")
    price_type: str = Field("contract", description="Price type: contract/spot/market")
    contract_price: Optional[float] = Field(None, description="Contract locked price")
    market_price: Optional[float] = Field(None, description="Current market reference price")
    commodity_index: Optional[float] = Field(None, description="Related commodity index value")
    quantity: int = Field(1, ge=1, description="Quantity for this price")
    effective_date: date = Field(..., description="Price effective date")
    notes: Optional[str] = Field(None, description="Price notes")
    created_at: datetime = Field(default_factory=datetime.now)


class QualityInspection(BaseModel):
    """Quality inspection record.

    Tracks incoming quality inspection results for PPM calculation
    and defect trend analysis.
    """
    inspection_id: str = Field(..., description="Unique inspection identifier")
    supplier_id: str = Field(..., description="Supplier reference")
    product_sku: str = Field(..., description="Product SKU inspected")
    product_name: str = Field(..., description="Product description")
    inspection_date: date = Field(..., description="Inspection date")
    batch_quantity: int = Field(..., gt=0, description="Batch size inspected")
    defect_quantity: int = Field(0, ge=0, description="Number of defects found")
    defect_rate: float = Field(0, ge=0, description="Defect rate (defects/batch)")
    ppm: float = Field(0, ge=0, description="Parts per million defective")
    grade: QualityGrade = Field(QualityGrade.PASS, description="Inspection grade")
    has_8d: bool = Field(False, description="Whether 8D report is required")
    is_8d_closed: Optional[bool] = Field(None, description="Whether 8D is closed")
    is_certified: bool = Field(False, description="Whether supplier has quality certification")
    notes: Optional[str] = Field(None, description="Inspection notes")
    created_at: datetime = Field(default_factory=datetime.now)


class NewsArticle(BaseModel):
    """News article for sentiment analysis.

    Captures supplier-related news for risk sentiment scoring.
    """
    article_id: str = Field(..., description="Unique article identifier")
    supplier_id: str = Field(..., description="Supplier reference")
    supplier_name: str = Field(..., description="Supplier name for display")
    title: str = Field(..., description="Article title")
    content: str = Field(..., description="Article content/text")
    source: str = Field(..., description="News source")
    published_date: datetime = Field(..., description="Publication date")
    url: Optional[str] = Field(None, description="Article URL")
    sentiment_score: Optional[float] = Field(None, description="Pre-computed sentiment score")
    keywords_matched: list[str] = Field(default_factory=list, description="Matched risk keywords")
    created_at: datetime = Field(default_factory=datetime.now)


# ============================================================================
# Risk Assessment Models
# ============================================================================

class DimensionScore(BaseModel):
    """Score for a single risk dimension."""
    dimension: str = Field(..., description="Risk dimension name")
    score: float = Field(..., ge=0, le=100, description="Risk score (0-100)")
    weight: float = Field(..., ge=0, le=1, description="Dimension weight")
    weighted_score: float = Field(..., ge=0, description="Weighted contribution to total")
    factors: dict = Field(default_factory=dict, description="Contributing factors")
    details: list[str] = Field(default_factory=list, description="Risk detail explanations")


class RiskScore(BaseModel):
    """Comprehensive risk score for a supplier.

    Aggregates all risk dimensions into a single score with
    detailed breakdown and actionable insights.
    """
    supplier_id: str = Field(..., description="Supplier reference")
    supplier_name: str = Field(..., description="Supplier name for display")
    kraljic_category: KraljicCategory = Field(..., description="Supplier category")
    total_score: float = Field(..., ge=0, le=100, description="Overall risk score (0-100)")
    risk_level: RiskLevel = Field(..., description="Risk level classification")
    dimensions: dict[str, DimensionScore] = Field(..., description="Dimension scores breakdown")
    is_sole_source: bool = Field(False, description="Sole source adjustment applied")
    contract_expiring: bool = Field(False, description="Contract expiring soon flag")
    alerts: list[str] = Field(default_factory=list, description="Active alerts")
    recommendations: list[str] = Field(default_factory=list, description="Recommended actions")
    calculated_at: datetime = Field(default_factory=datetime.now)


class AlertRule(BaseModel):
    """Configurable alert rule.

    Defines conditions that trigger alerts at different severity levels.
    """
    rule_id: str = Field(..., description="Unique rule identifier")
    name: str = Field(..., description="Rule display name")
    description: str = Field(..., description="Rule description")
    severity: AlertSeverity = Field(..., description="Alert severity when triggered")
    condition_type: str = Field(..., description="Condition type: threshold/trend/event")
    condition_config: dict = Field(..., description="Condition parameters")
    is_active: bool = Field(True, description="Whether rule is enabled")
    notification_channels: list[str] = Field(
        default_factory=lambda: ["dashboard"],
        description="Notification channels"
    )

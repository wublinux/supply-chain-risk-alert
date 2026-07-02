"""Risk Scoring Engine.

Aggregates risk scores from all dimensions into a comprehensive
supplier risk assessment with actionable insights.

Business Logic:
- Different Kraljic categories have different risk weight adjustments
- Sole-source suppliers have elevated baseline risk
- Contract expiring soon is an independent risk factor
- Risk levels: Critical(>=75) > High(>=60) > Medium(>=40) > Low(<40)
"""

from datetime import date, datetime
from typing import Optional

import structlog

from src.models.schemas import (
    AlertRule,
    AlertSeverity,
    DimensionScore,
    KraljicCategory,
    RiskLevel,
    RiskScore,
    Supplier,
)
from src.risk.delivery_risk import DeliveryRiskCalculator
from src.risk.price_risk import PriceRiskCalculator
from src.risk.quality_risk import QualityRiskCalculator
from src.risk.sentiment_risk import SentimentRiskCalculator

logger = structlog.get_logger()


class RiskScorer:
    """Comprehensive risk scoring engine.

    Aggregates scores from all risk dimensions and applies
    business rules for risk level classification.

    Usage:
        scorer = RiskScorer()
        risk_score = scorer.calculate_supplier_risk(
            supplier=supplier,
            deliveries=deliveries,
            prices=prices,
            inspections=inspections,
            articles=articles,
        )
    """

    def __init__(
        self,
        weights: Optional[dict[str, float]] = None,
        risk_levels: Optional[dict[str, int]] = None,
        kraljic_multipliers: Optional[dict[str, float]] = None,
        contract_warning_days: int = 90,
    ) -> None:
        """Initialize the risk scorer.

        Args:
            weights: Dimension weights (must sum to 1.0)
            risk_levels: Risk level thresholds
            kraljic_multipliers: Risk multipliers by Kraljic category
            contract_warning_days: Days before contract expiry to warn
        """
        self.weights = weights or {
            "delivery": 0.30,
            "price": 0.25,
            "quality": 0.25,
            "sentiment": 0.20,
        }

        self.risk_levels = risk_levels or {
            "critical": 75,
            "high": 60,
            "medium": 40,
            "low": 0,
        }

        self.kraljic_multipliers = kraljic_multipliers or {
            "strategic": 1.2,
            "bottleneck": 1.3,
            "leverage": 1.0,
            "non_critical": 0.9,
        }

        self.contract_warning_days = contract_warning_days

        # Initialize dimension calculators
        self.delivery_calculator = DeliveryRiskCalculator()
        self.price_calculator = PriceRiskCalculator()
        self.quality_calculator = QualityRiskCalculator()
        self.sentiment_calculator = SentimentRiskCalculator()

    def _classify_risk_level(self, score: float) -> RiskLevel:
        """Classify risk level based on score.

        Args:
            score: Risk score (0-100)

        Returns:
            RiskLevel classification
        """
        if score >= self.risk_levels["critical"]:
            return RiskLevel.CRITICAL
        elif score >= self.risk_levels["high"]:
            return RiskLevel.HIGH
        elif score >= self.risk_levels["medium"]:
            return RiskLevel.MEDIUM
        else:
            return RiskLevel.LOW

    def _check_contract_status(self, supplier: Supplier, reference_date: Optional[date] = None) -> bool:
        """Check if contract is expiring soon.

        Args:
            supplier: Supplier data
            reference_date: Reference date for calculation

        Returns:
            True if contract expiring within warning period
        """
        if not supplier.contract_end_date:
            return False

        ref_date = reference_date or date.today()
        days_until_expiry = (supplier.contract_end_date - ref_date).days

        return days_until_expiry <= self.contract_warning_days

    def _apply_adjustments(
        self,
        base_score: float,
        supplier: Supplier,
        contract_expiring: bool,
    ) -> tuple[float, list[str]]:
        """Apply business rule adjustments to base score.

        Args:
            base_score: Calculated base risk score
            supplier: Supplier data
            contract_expiring: Whether contract is expiring

        Returns:
            Tuple of (adjusted_score, alerts)
        """
        adjusted_score = base_score
        alerts = []

        # Kraljic category multiplier
        kraljic_key = supplier.kraljic_category.value
        multiplier = self.kraljic_multipliers.get(kraljic_key, 1.0)
        adjusted_score *= multiplier

        # Sole source penalty
        if supplier.is_sole_source:
            adjusted_score *= 1.15  # +15% for sole source
            alerts.append("Sole-source supplier: supply continuity risk elevated")

        # Contract expiring penalty
        if contract_expiring:
            adjusted_score *= 1.10  # +10% for expiring contract
            alerts.append(f"Contract expiring soon: {supplier.contract_end_date}")

        return adjusted_score, alerts

    def _generate_recommendations(
        self,
        risk_level: RiskLevel,
        dimension_scores: dict[str, DimensionScore],
        supplier: Supplier,
    ) -> list[str]:
        """Generate actionable recommendations based on risk assessment.

        Args:
            risk_level: Overall risk level
            dimension_scores: Scores for each dimension
            supplier: Supplier data

        Returns:
            List of recommendation strings
        """
        recommendations = []

        # Overall recommendations by risk level
        if risk_level == RiskLevel.CRITICAL:
            recommendations.append("URGENT: Immediate escalation to procurement leadership required")
            recommendations.append("Consider activating backup suppliers")
        elif risk_level == RiskLevel.HIGH:
            recommendations.append("Schedule supplier review meeting within 1 week")
            recommendations.append("Prepare contingency sourcing plan")

        # Dimension-specific recommendations
        delivery_score = dimension_scores.get("delivery")
        if delivery_score and delivery_score.score > 60:
            recommendations.append("Delivery: Request supplier capacity improvement plan")
            if supplier.is_sole_source:
                recommendations.append("Delivery: Identify and qualify alternative sources")

        price_score = dimension_scores.get("price")
        if price_score and price_score.score > 60:
            recommendations.append("Price: Initiate contract renegotiation")
            recommendations.append("Price: Evaluate market benchmarking")

        quality_score = dimension_scores.get("quality")
        if quality_score and quality_score.score > 60:
            recommendations.append("Quality: Conduct on-site quality audit")
            recommendations.append("Quality: Request 8D closure timeline")

        sentiment_score = dimension_scores.get("sentiment")
        if sentiment_score and sentiment_score.score > 50:
            recommendations.append("Sentiment: Monitor news closely and request supplier clarification")

        # Sole source recommendations
        if supplier.is_sole_source:
            recommendations.append("Strategic: Develop dual-source strategy for critical materials")

        return recommendations

    def calculate_supplier_risk(
        self,
        supplier: Supplier,
        deliveries: list,
        prices: list,
        inspections: list,
        articles: list,
        reference_date: Optional[date] = None,
    ) -> RiskScore:
        """Calculate comprehensive risk score for a supplier.

        Aggregates all risk dimensions and applies business rules.

        Args:
            supplier: Supplier master data
            deliveries: Delivery records
            prices: Price records
            inspections: Quality inspection records
            articles: News articles
            reference_date: Reference date for calculations

        Returns:
            RiskScore with detailed breakdown
        """
        # Calculate dimension scores
        delivery_result = self.delivery_calculator.calculate_risk(deliveries, reference_date)
        price_result = self.price_calculator.calculate_risk(prices)
        quality_result = self.quality_calculator.calculate_risk(inspections)
        sentiment_result = self.sentiment_calculator.calculate_risk(articles)

        # Create dimension scores
        dimensions = {
            "delivery": DimensionScore(
                dimension="delivery",
                score=delivery_result["score"],
                weight=self.weights["delivery"],
                weighted_score=delivery_result["score"] * self.weights["delivery"],
                factors={
                    "otif_rate": delivery_result["otif_rate"],
                    "fill_rate": delivery_result["fill_rate"],
                    "trend": delivery_result["trend"]["direction"],
                },
                details=delivery_result["details"],
            ),
            "price": DimensionScore(
                dimension="price",
                score=price_result["score"],
                weight=self.weights["price"],
                weighted_score=price_result["score"] * self.weights["price"],
                factors={
                    "volatility_30d": price_result["volatility"].get("vol_30d", 0),
                    "anomalies": price_result["anomalies"]["anomaly_count"],
                    "trend": price_result["trend"]["direction"],
                },
                details=price_result["details"],
            ),
            "quality": DimensionScore(
                dimension="quality",
                score=quality_result["score"],
                weight=self.weights["quality"],
                weighted_score=quality_result["score"] * self.weights["quality"],
                factors={
                    "avg_ppm": quality_result["avg_ppm"],
                    "open_8d": quality_result["8d_status"]["open_8d"],
                    "trend": quality_result["trend"]["direction"],
                },
                details=quality_result["details"],
            ),
            "sentiment": DimensionScore(
                dimension="sentiment",
                score=sentiment_result["score"],
                weight=self.weights["sentiment"],
                weighted_score=sentiment_result["score"] * self.weights["sentiment"],
                factors={
                    "negative_articles": sentiment_result["negative_count"],
                    "keyword_risk": sentiment_result["total_keyword_risk"],
                },
                details=sentiment_result["details"],
            ),
        }

        # Calculate base score (weighted sum)
        base_score = sum(d.weighted_score for d in dimensions.values())

        # Check contract status
        contract_expiring = self._check_contract_status(supplier, reference_date)

        # Apply adjustments
        adjusted_score, alerts = self._apply_adjustments(base_score, supplier, contract_expiring)

        # Classify risk level
        risk_level = self._classify_risk_level(adjusted_score)

        # Generate recommendations
        recommendations = self._generate_recommendations(risk_level, dimensions, supplier)

        return RiskScore(
            supplier_id=supplier.supplier_id,
            supplier_name=supplier.name,
            kraljic_category=supplier.kraljic_category,
            total_score=min(100.0, max(0.0, adjusted_score)),
            risk_level=risk_level,
            dimensions=dimensions,
            is_sole_source=supplier.is_sole_source,
            contract_expiring=contract_expiring,
            alerts=alerts,
            recommendations=recommendations,
        )

    def calculate_all_suppliers(
        self,
        suppliers: list[Supplier],
        deliveries_by_supplier: dict[str, list],
        prices_by_supplier: dict[str, list],
        inspections_by_supplier: dict[str, list],
        articles_by_supplier: dict[str, list],
        reference_date: Optional[date] = None,
    ) -> list[RiskScore]:
        """Calculate risk scores for all suppliers.

        Args:
            suppliers: List of all suppliers
            deliveries_by_supplier: Deliveries grouped by supplier_id
            prices_by_supplier: Prices grouped by supplier_id
            inspections_by_supplier: Inspections grouped by supplier_id
            articles_by_supplier: Articles grouped by supplier_id
            reference_date: Reference date for calculations

        Returns:
            List of RiskScore for all suppliers
        """
        risk_scores = []

        for supplier in suppliers:
            try:
                risk_score = self.calculate_supplier_risk(
                    supplier=supplier,
                    deliveries=deliveries_by_supplier.get(supplier.supplier_id, []),
                    prices=prices_by_supplier.get(supplier.supplier_id, []),
                    inspections=inspections_by_supplier.get(supplier.supplier_id, []),
                    articles=articles_by_supplier.get(supplier.supplier_id, []),
                    reference_date=reference_date,
                )
                risk_scores.append(risk_score)
            except Exception as e:
                logger.error(
                    "risk_calculation_error",
                    supplier_id=supplier.supplier_id,
                    error=str(e),
                )

        # Sort by risk score (highest first)
        risk_scores.sort(key=lambda x: x.total_score, reverse=True)

        return risk_scores

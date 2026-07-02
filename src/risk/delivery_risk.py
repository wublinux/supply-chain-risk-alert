"""Delivery Risk Assessment Module.

Evaluates supplier delivery performance using OTIF (On-Time In-Full) metrics,
delay severity analysis, trend detection, and seasonal adjustments.

Business Logic:
- OTIF measures both timeliness AND completeness of deliveries
- Delay severity is weighted: slight(1.0) < moderate(1.5) < severe(2.5) < critical(4.0)
- Trend analysis compares recent performance vs historical baseline
- Critical materials (bottleneck items) have 30% higher risk weight
- Q4 and Spring Festival periods allow more lenient thresholds
"""

from datetime import date, datetime
from typing import Optional

import numpy as np
import structlog

from src.models.schemas import DeliveryRecord, DeliveryStatus

logger = structlog.get_logger()


class DeliveryRiskCalculator:
    """Calculate delivery risk score for a supplier.

    This calculator evaluates multiple dimensions of delivery performance:
    1. OTIF (On-Time In-Full) rate
    2. Delay severity distribution
    3. Performance trend (improving vs deteriorating)
    4. Seasonal adjustment
    5. Critical material impact

    The final score is 0-100, where higher = more risk.
    """

    def __init__(
        self,
        delay_multipliers: Optional[dict[str, float]] = None,
        delay_thresholds: Optional[dict[str, int]] = None,
        trend_months: int = 3,
        seasonal_adjustment: Optional[dict[str, float]] = None,
        critical_material_penalty: float = 1.3,
    ) -> None:
        """Initialize the delivery risk calculator.

        Args:
            delay_multipliers: Severity multipliers for each delay level
            delay_thresholds: Day thresholds for delay classification
            trend_months: Number of months for trend analysis
            seasonal_adjustment: Seasonal factors (q4_factor, spring_factor)
            critical_material_penalty: Multiplier for critical material delays
        """
        self.delay_multipliers = delay_multipliers or {
            "slight": 1.0,
            "moderate": 1.5,
            "severe": 2.5,
            "critical": 4.0,
        }
        self.delay_thresholds = delay_thresholds or {
            "slight": 3,
            "moderate": 7,
            "severe": 14,
        }
        self.trend_months = trend_months
        self.seasonal_adjustment = seasonal_adjustment or {
            "q4_factor": 0.9,
            "spring_factor": 0.85,
        }
        self.critical_material_penalty = critical_material_penalty

    def _classify_delay(self, delay_days: int) -> DeliveryStatus:
        """Classify delay by severity.

        Args:
            delay_days: Number of days late

        Returns:
            DeliveryStatus classification
        """
        if delay_days <= 0:
            return DeliveryStatus.ON_TIME
        elif delay_days <= self.delay_thresholds["slight"]:
            return DeliveryStatus.SLIGHT_DELAY
        elif delay_days <= self.delay_thresholds["moderate"]:
            return DeliveryStatus.MODERATE_DELAY
        elif delay_days <= self.delay_thresholds["severe"]:
            return DeliveryStatus.SEVERE_DELAY
        else:
            return DeliveryStatus.CRITICAL_DELAY

    def _calculate_otif(self, deliveries: list[DeliveryRecord]) -> tuple[float, float]:
        """Calculate OTIF (On-Time In-Full) metrics.

        OTIF = (On-Time AND In-Full deliveries) / Total deliveries

        Args:
            deliveries: List of delivery records

        Returns:
            Tuple of (otif_rate, fill_rate)
        """
        if not deliveries:
            return 100.0, 100.0

        on_time_in_full = 0
        in_full = 0

        for d in deliveries:
            # In-Full: actual quantity >= planned quantity
            is_in_full = d.actual_quantity >= d.planned_quantity
            if is_in_full:
                in_full += 1

            # On-Time: no delay
            is_on_time = d.delay_days <= 0

            # OTIF: both conditions met
            if is_on_time and is_in_full:
                on_time_in_full += 1

        total = len(deliveries)
        otif_rate = (on_time_in_full / total) * 100
        fill_rate = (in_full / total) * 100

        return otif_rate, fill_rate

    def _calculate_delay_score(self, deliveries: list[DeliveryRecord]) -> float:
        """Calculate delay severity score.

        Each delay contributes to the score based on its severity multiplier.
        Critical material delays get additional penalty.

        Args:
            deliveries: List of delivery records

        Returns:
            Delay score (0-100, higher = more risk)
        """
        if not deliveries:
            return 0.0

        total_penalty = 0.0
        max_possible_penalty = len(deliveries) * self.delay_multipliers["critical"]

        for d in deliveries:
            status = self._classify_delay(d.delay_days)
            multiplier = self.delay_multipliers.get(status.value, 1.0) if status != DeliveryStatus.ON_TIME else 0.0

            # Apply critical material penalty
            if d.is_critical_material and d.delay_days > 0:
                multiplier *= self.critical_material_penalty

            total_penalty += multiplier

        # Normalize to 0-100
        score = (total_penalty / max_possible_penalty) * 100 if max_possible_penalty > 0 else 0
        return min(100.0, score)

    def _calculate_trend(
        self, deliveries: list[DeliveryRecord], reference_date: Optional[date] = None
    ) -> tuple[float, str]:
        """Calculate delivery performance trend.

        Compares recent performance (last N months) vs historical average.
        Returns trend direction and magnitude.

        Args:
            deliveries: List of delivery records
            reference_date: Reference date for calculation (default: today)

        Returns:
            Tuple of (trend_score, direction)
            trend_score: -100 to +100 (negative = improving, positive = deteriorating)
            direction: "improving", "stable", or "worsening"
        """
        if not deliveries:
            return 0.0, "stable"

        ref_date = reference_date or date.today()

        # Split deliveries into recent and historical
        recent_cutoff = date(
            ref_date.year - (1 if ref_date.month <= self.trend_months else 0),
            (ref_date.month - self.trend_months) % 12 or 12,
            1,
        )

        recent_deliveries = [d for d in deliveries if d.planned_date >= recent_cutoff]
        historical_deliveries = [d for d in deliveries if d.planned_date < recent_cutoff]

        if not recent_deliveries or not historical_deliveries:
            return 0.0, "stable"

        # Calculate average delay for each period
        recent_avg_delay = np.mean([d.delay_days for d in recent_deliveries])
        historical_avg_delay = np.mean([d.delay_days for d in historical_deliveries])

        # Calculate trend: positive = worsening
        trend_score = ((recent_avg_delay - historical_avg_delay) / max(historical_avg_delay, 1)) * 100

        # Determine direction
        if trend_score < -10:
            direction = "improving"
        elif trend_score > 10:
            direction = "worsening"
        else:
            direction = "stable"

        return trend_score, direction

    def _apply_seasonal_adjustment(
        self, score: float, reference_date: Optional[date] = None
    ) -> float:
        """Apply seasonal adjustment to the score.

        Q4 (Oct-Dec) and Spring Festival (Jan-Feb) periods allow
        more lenient thresholds due to known logistics challenges.

        Args:
            score: Original risk score
            reference_date: Reference date for calculation

        Returns:
            Adjusted score
        """
        ref_date = reference_date or date.today()
        month = ref_date.month

        # Q4 adjustment (Oct-Dec)
        if month in [10, 11, 12]:
            score *= self.seasonal_adjustment["q4_factor"]
        # Spring Festival adjustment (Jan-Feb)
        elif month in [1, 2]:
            score *= self.seasonal_adjustment["spring_factor"]

        return score

    def calculate_risk(
        self,
        deliveries: list[DeliveryRecord],
        reference_date: Optional[date] = None,
    ) -> dict:
        """Calculate comprehensive delivery risk score.

        Combines OTIF, delay severity, trend, and seasonal factors
        into a single risk score with detailed breakdown.

        Args:
            deliveries: List of delivery records for a supplier
            reference_date: Reference date for calculations

        Returns:
            Dictionary with risk score and detailed metrics
        """
        if not deliveries:
            return {
                "score": 0.0,
                "otif_rate": 100.0,
                "fill_rate": 100.0,
                "delay_score": 0.0,
                "trend": {"score": 0.0, "direction": "stable"},
                "seasonal_adjusted": False,
                "details": ["No delivery data available"],
            }

        # Calculate individual components
        otif_rate, fill_rate = self._calculate_otif(deliveries)
        delay_score = self._calculate_delay_score(deliveries)
        trend_score, trend_direction = self._calculate_trend(deliveries, reference_date)

        # Base score: weighted combination
        # OTIF contribution (40%): lower OTIF = higher risk
        otif_risk = max(0, 100 - otif_rate) * 0.4

        # Delay severity contribution (40%)
        delay_contribution = delay_score * 0.4

        # Trend contribution (20%)
        trend_contribution = max(0, trend_score) * 0.2

        base_score = otif_risk + delay_contribution + trend_contribution

        # Apply seasonal adjustment
        adjusted_score = self._apply_seasonal_adjustment(base_score, reference_date)

        # Check for critical material delays
        critical_delays = [
            d for d in deliveries
            if d.is_critical_material and d.delay_days > self.delay_thresholds["moderate"]
        ]

        # Build details
        details = []
        if otif_rate < 90:
            details.append(f"OTIF below target: {otif_rate:.1f}% (target: 90%)")
        if critical_delays:
            details.append(f"{len(critical_delays)} critical material deliveries severely delayed")
        if trend_direction == "worsening":
            details.append(f"Delivery trend worsening: +{trend_score:.1f}% vs historical")

        return {
            "score": min(100.0, max(0.0, adjusted_score)),
            "otif_rate": otif_rate,
            "fill_rate": fill_rate,
            "delay_score": delay_score,
            "trend": {
                "score": trend_score,
                "direction": trend_direction,
            },
            "seasonal_adjusted": adjusted_score != base_score,
            "critical_delays": len(critical_delays),
            "details": details or ["Delivery performance within acceptable range"],
        }

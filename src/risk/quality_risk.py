"""Quality Risk Assessment Module.

Evaluates supplier quality performance using PPM (Parts Per Million),
defect severity analysis, 8D report tracking, and certification status.

Business Logic:
- PPM is the industry standard quality metric (lower is better)
- Defect severity is weighted: minor(1) < major(3) < critical(10)
- Unclosed 8D reports indicate unresolved quality issues
- Certified suppliers have lower quality risk baseline
"""

from datetime import date
from typing import Optional

import numpy as np
import structlog

from src.models.schemas import QualityGrade, QualityInspection

logger = structlog.get_logger()


class QualityRiskCalculator:
    """Calculate quality risk score for a supplier.

    This calculator evaluates multiple dimensions of quality performance:
    1. PPM (Parts Per Million) defect rate
    2. Defect severity distribution
    3. 8D report status (open vs closed)
    4. Certification status
    5. Quality trend (improving vs deteriorating)

    The final score is 0-100, where higher = more risk.
    """

    def __init__(
        self,
        ppm_thresholds: Optional[dict[str, int]] = None,
        defect_weights: Optional[dict[str, int]] = None,
        certification_bonus: float = 0.9,
        open_8d_penalty: float = 1.5,
    ) -> None:
        """Initialize the quality risk calculator.

        Args:
            ppm_thresholds: PPM thresholds for quality levels
            defect_weights: Severity weights for different defect types
            certification_bonus: Risk reduction factor for certified suppliers
            open_8d_penalty: Penalty multiplier for unclosed 8D reports
        """
        self.ppm_thresholds = ppm_thresholds or {
            "excellent": 500,
            "good": 1000,
            "acceptable": 3000,
            "poor": 5000,
        }
        self.defect_weights = defect_weights or {
            "minor": 1,
            "major": 3,
            "critical": 10,
        }
        self.certification_bonus = certification_bonus
        self.open_8d_penalty = open_8d_penalty

    def _calculate_ppm_score(self, inspections: list[QualityInspection]) -> tuple[float, float]:
        """Calculate PPM-based quality score.

        Args:
            inspections: List of quality inspection records

        Returns:
            Tuple of (average_ppm, ppm_score)
        """
        if not inspections:
            return 0.0, 0.0

        # Calculate average PPM
        ppm_values = [i.ppm for i in inspections]
        avg_ppm = np.mean(ppm_values)

        # Convert PPM to score (0-100, higher = more risk)
        if avg_ppm <= self.ppm_thresholds["excellent"]:
            ppm_score = 0
        elif avg_ppm <= self.ppm_thresholds["good"]:
            ppm_score = 25 * (avg_ppm - self.ppm_thresholds["excellent"]) / (self.ppm_thresholds["good"] - self.ppm_thresholds["excellent"])
        elif avg_ppm <= self.ppm_thresholds["acceptable"]:
            ppm_score = 25 + 25 * (avg_ppm - self.ppm_thresholds["good"]) / (self.ppm_thresholds["acceptable"] - self.ppm_thresholds["good"])
        elif avg_ppm <= self.ppm_thresholds["poor"]:
            ppm_score = 50 + 25 * (avg_ppm - self.ppm_thresholds["acceptable"]) / (self.ppm_thresholds["poor"] - self.ppm_thresholds["acceptable"])
        else:
            ppm_score = 75 + 25 * min(1, (avg_ppm - self.ppm_thresholds["poor"]) / self.ppm_thresholds["poor"])

        return avg_ppm, min(100.0, ppm_score)

    def _calculate_defect_severity_score(self, inspections: list[QualityInspection]) -> tuple[float, dict]:
        """Calculate defect severity score.

        Weighted scoring: minor(1) < major(3) < critical(10)

        Args:
            inspections: List of quality inspection records

        Returns:
            Tuple of (severity_score, defect_distribution)
        """
        if not inspections:
            return 0.0, {"minor": 0, "major": 0, "critical": 0}

        # Count defects by severity
        defect_counts = {"minor": 0, "major": 0, "critical": 0}

        for inspection in inspections:
            if inspection.grade == QualityGrade.MINOR_DEFECT:
                defect_counts["minor"] += 1
            elif inspection.grade == QualityGrade.MAJOR_DEFECT:
                defect_counts["major"] += 1
            elif inspection.grade == QualityGrade.CRITICAL_DEFECT:
                defect_counts["critical"] += 1

        # Calculate weighted score
        total_weight = sum(
            count * self.defect_weights[severity]
            for severity, count in defect_counts.items()
        )

        # Normalize: max possible = all critical
        max_possible = len(inspections) * self.defect_weights["critical"]
        severity_score = (total_weight / max_possible) * 100 if max_possible > 0 else 0

        return severity_score, defect_counts

    def _check_8d_status(self, inspections: list[QualityInspection]) -> dict:
        """Check 8D report status.

        Args:
            inspections: List of quality inspection records

        Returns:
            Dictionary with 8D status metrics
        """
        inspections_with_8d = [i for i in inspections if i.has_8d]

        if not inspections_with_8d:
            return {
                "total_8d": 0,
                "open_8d": 0,
                "has_open_8d": False,
            }

        open_8d = [i for i in inspections_with_8d if not i.is_8d_closed]

        return {
            "total_8d": len(inspections_with_8d),
            "open_8d": len(open_8d),
            "has_open_8d": len(open_8d) > 0,
        }

    def _check_certification(self, inspections: list[QualityInspection]) -> dict:
        """Check supplier certification status.

        Args:
            inspections: List of quality inspection records

        Returns:
            Dictionary with certification metrics
        """
        if not inspections:
            return {"is_certified": False, "certification_rate": 0.0}

        certified_count = sum(1 for i in inspections if i.is_certified)
        certification_rate = certified_count / len(inspections)

        return {
            "is_certified": certification_rate > 0.5,
            "certification_rate": certification_rate,
        }

    def _calculate_quality_trend(self, inspections: list[QualityInspection]) -> dict:
        """Calculate quality trend direction.

        Args:
            inspections: List of quality inspection records

        Returns:
            Dictionary with trend metrics
        """
        if len(inspections) < 2:
            return {
                "direction": "stable",
                "ppm_change": 0.0,
            }

        # Sort by date
        sorted_inspections = sorted(inspections, key=lambda i: i.inspection_date)

        # Split into first and second half
        mid = len(sorted_inspections) // 2
        first_half = sorted_inspections[:mid]
        second_half = sorted_inspections[mid:]

        # Calculate average PPM for each half
        first_ppm = np.mean([i.ppm for i in first_half])
        second_ppm = np.mean([i.ppm for i in second_half])

        # Calculate change
        if first_ppm > 0:
            ppm_change = ((second_ppm - first_ppm) / first_ppm) * 100
        else:
            ppm_change = 0.0

        # Determine direction
        if ppm_change > 10:
            direction = "worsening"
        elif ppm_change < -10:
            direction = "improving"
        else:
            direction = "stable"

        return {
            "direction": direction,
            "ppm_change": ppm_change,
        }

    def calculate_risk(self, inspections: list[QualityInspection]) -> dict:
        """Calculate comprehensive quality risk score.

        Combines PPM, defect severity, 8D status, and certification
        into a single risk score with detailed breakdown.

        Args:
            inspections: List of quality inspection records for a supplier

        Returns:
            Dictionary with risk score and detailed metrics
        """
        if not inspections:
            return {
                "score": 0.0,
                "avg_ppm": 0.0,
                "ppm_score": 0.0,
                "severity_score": 0.0,
                "defect_distribution": {"minor": 0, "major": 0, "critical": 0},
                "8d_status": {"total_8d": 0, "open_8d": 0, "has_open_8d": False},
                "certification": {"is_certified": False},
                "trend": {"direction": "stable"},
                "details": ["No quality data available"],
            }

        # Calculate individual components
        avg_ppm, ppm_score = self._calculate_ppm_score(inspections)
        severity_score, defect_distribution = self._calculate_defect_severity_score(inspections)
        status_8d = self._check_8d_status(inspections)
        certification = self._check_certification(inspections)
        trend = self._calculate_quality_trend(inspections)

        # Weighted combination
        # PPM score (40%)
        # Severity score (30%)
        # 8D status (20%)
        # Trend (10%)
        base_score = (
            ppm_score * 0.40
            + severity_score * 0.30
            + (100 if status_8d["has_open_8d"] else 0) * 0.20
            + (max(0, trend["ppm_change"]) if trend["direction"] == "worsening" else 0) * 0.10
        )

        # Apply adjustments
        adjusted_score = base_score

        # Penalty for unclosed 8D reports
        if status_8d["has_open_8d"]:
            adjusted_score *= self.open_8d_penalty

        # Bonus for certified suppliers
        if certification["is_certified"]:
            adjusted_score *= self.certification_bonus

        # Build details
        details = []
        if avg_ppm > self.ppm_thresholds["acceptable"]:
            details.append(f"PPM above acceptable threshold: {avg_ppm:.0f} (limit: {self.ppm_thresholds['acceptable']})")
        if defect_distribution["critical"] > 0:
            details.append(f"{defect_distribution['critical']} critical quality incidents detected")
        if status_8d["has_open_8d"]:
            details.append(f"{status_8d['open_8d']} unclosed 8D reports")
        if trend["direction"] == "worsening":
            details.append(f"Quality trend worsening: +{trend['ppm_change']:.1f}% PPM increase")

        return {
            "score": min(100.0, max(0.0, adjusted_score)),
            "avg_ppm": avg_ppm,
            "ppm_score": ppm_score,
            "severity_score": severity_score,
            "defect_distribution": defect_distribution,
            "8d_status": status_8d,
            "certification": certification,
            "trend": trend,
            "details": details or ["Quality performance within acceptable range"],
        }

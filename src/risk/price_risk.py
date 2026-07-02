"""Price Risk Assessment Module.

Evaluates supplier price stability using volatility analysis, anomaly detection,
and market comparison.

Business Logic:
- Price volatility measured via rolling standard deviation (30/90/365 days)
- Anomaly detection using Isolation Forest for sudden price jumps
- Contract vs market price deviation tracking
- Multi-supplier price comparison for negotiation leverage
- Commodity index correlation for raw materials
"""

from datetime import date, datetime
from typing import Optional

import numpy as np
import pandas as pd
import structlog
from sklearn.ensemble import IsolationForest

from src.models.schemas import PriceRecord

logger = structlog.get_logger()


class PriceRiskCalculator:
    """Calculate price risk score for a supplier.

    This calculator evaluates multiple dimensions of price risk:
    1. Price volatility (rolling standard deviation)
    2. Anomaly detection (sudden price jumps)
    3. Contract vs market deviation
    4. Price trend (increasing vs decreasing)
    5. Commodity correlation (for raw materials)

    The final score is 0-100, where higher = more risk.
    """

    def __init__(
        self,
        volatility_windows: list[int] | None = None,
        anomaly_std_threshold: float = 2.0,
        anomaly_contamination: float = 0.05,
        price_jump_threshold: float = 0.10,
        contract_deviation_warn: float = 0.10,
        contract_deviation_critical: float = 0.20,
        forecast_days: int = 30,
    ) -> None:
        """Initialize the price risk calculator.

        Args:
            volatility_windows: Rolling windows in days for volatility calculation
            anomaly_std_threshold: Standard deviation threshold for anomaly detection
            anomaly_contamination: Expected proportion of anomalies
            price_jump_threshold: Single-day price change threshold (10% = 0.10)
            contract_deviation_warn: Contract deviation warning threshold
            contract_deviation_critical: Contract deviation critical threshold
            forecast_days: Days to forecast for trend analysis
        """
        self.volatility_windows = volatility_windows or [30, 90, 365]
        self.anomaly_std_threshold = anomaly_std_threshold
        self.anomaly_contamination = anomaly_contamination
        self.price_jump_threshold = price_jump_threshold
        self.contract_deviation_warn = contract_deviation_warn
        self.contract_deviation_critical = contract_deviation_critical
        self.forecast_days = forecast_days

    def _calculate_volatility(self, prices: list[PriceRecord]) -> dict[str, float]:
        """Calculate price volatility using rolling standard deviation.

        Args:
            prices: List of price records

        Returns:
            Dictionary with volatility metrics for each window
        """
        if len(prices) < 2:
            return {f"vol_{w}d": 0.0 for w in self.volatility_windows}

        # Sort by date
        sorted_prices = sorted(prices, key=lambda p: p.effective_date)
        price_values = [p.unit_price for p in sorted_prices]

        # Calculate price changes
        price_changes = np.diff(price_values) / price_values[:-1]

        volatility = {}
        for window in self.volatility_windows:
            if len(price_changes) >= window:
                # Use last N changes
                recent_changes = price_changes[-window:]
                vol = np.std(recent_changes) * 100  # Convert to percentage
            elif len(price_changes) > 0:
                vol = np.std(price_changes) * 100
            else:
                vol = 0.0

            volatility[f"vol_{window}d"] = vol

        return volatility

    def _detect_anomalies(self, prices: list[PriceRecord]) -> dict:
        """Detect price anomalies using Isolation Forest.

        Identifies sudden price jumps that may indicate supply chain issues.

        Args:
            prices: List of price records

        Returns:
            Dictionary with anomaly detection results
        """
        if len(prices) < 4:
            return {
                "anomaly_count": 0,
                "anomaly_dates": [],
                "anomaly_scores": [],
            }

        # Sort by date
        sorted_prices = sorted(prices, key=lambda p: p.effective_date)
        price_values = np.array([p.unit_price for p in sorted_prices])

        # Calculate daily changes
        changes = np.diff(price_values) / price_values[:-1]

        # Reshape for Isolation Forest
        X = changes.reshape(-1, 1)

        # Fit Isolation Forest
        clf = IsolationForest(
            contamination=self.anomaly_contamination,
            random_state=42,
            n_estimators=100,
        )
        predictions = clf.fit_predict(X)
        scores = clf.decision_function(X)

        # Find anomalies
        anomaly_indices = np.where(predictions == -1)[0]
        anomaly_dates = [sorted_prices[i + 1].effective_date for i in anomaly_indices]
        anomaly_scores = [float(scores[i]) for i in anomaly_indices]

        # Check for large single-day jumps
        large_jumps = []
        for i, change in enumerate(changes):
            if abs(change) > self.price_jump_threshold:
                large_jumps.append({
                    "date": sorted_prices[i + 1].effective_date,
                    "change": float(change),
                })

        return {
            "anomaly_count": len(anomaly_indices),
            "anomaly_dates": anomaly_dates,
            "anomaly_scores": anomaly_scores,
            "large_jumps": large_jumps,
        }

    def _calculate_contract_deviation(self, prices: list[PriceRecord]) -> dict:
        """Calculate contract vs market price deviation.

        Args:
            prices: List of price records

        Returns:
            Dictionary with deviation metrics
        """
        contract_prices = [p for p in prices if p.contract_price is not None and p.market_price is not None]

        if not contract_prices:
            return {
                "avg_deviation": 0.0,
                "max_deviation": 0.0,
                "has_deviation": False,
            }

        deviations = []
        for p in contract_prices:
            if p.contract_price > 0:
                deviation = abs(p.market_price - p.contract_price) / p.contract_price
                deviations.append(deviation)

        return {
            "avg_deviation": float(np.mean(deviations)) if deviations else 0.0,
            "max_deviation": float(np.max(deviations)) if deviations else 0.0,
            "has_deviation": any(d > self.contract_deviation_warn for d in deviations),
        }

    def _calculate_price_trend(self, prices: list[PriceRecord]) -> dict:
        """Calculate price trend direction and magnitude.

        Args:
            prices: List of price records

        Returns:
            Dictionary with trend metrics
        """
        if len(prices) < 2:
            return {
                "direction": "stable",
                "change_pct": 0.0,
                "forecast": None,
            }

        # Sort by date
        sorted_prices = sorted(prices, key=lambda p: p.effective_date)
        price_values = [p.unit_price for p in sorted_prices]

        # Calculate overall change
        first_price = price_values[0]
        last_price = price_values[-1]
        total_change = ((last_price - first_price) / first_price) * 100

        # Simple trend: compare first half vs second half
        mid = len(price_values) // 2
        first_half_avg = np.mean(price_values[:mid])
        second_half_avg = np.mean(price_values[mid:])
        trend_change = ((second_half_avg - first_half_avg) / first_half_avg) * 100

        # Determine direction
        if trend_change > 5:
            direction = "increasing"
        elif trend_change < -5:
            direction = "decreasing"
        else:
            direction = "stable"

        # Simple forecast (exponential smoothing)
        alpha = 0.3
        forecast = price_values[-1]
        for _ in range(self.forecast_days):
            forecast = alpha * last_price + (1 - alpha) * forecast

        return {
            "direction": direction,
            "change_pct": total_change,
            "trend_change": trend_change,
            "forecast": float(forecast),
        }

    def _check_commodity_correlation(self, prices: list[PriceRecord]) -> dict:
        """Check correlation with commodity index.

        Args:
            prices: List of price records with commodity index data

        Returns:
            Dictionary with correlation metrics
        """
        prices_with_index = [p for p in prices if p.commodity_index is not None]

        if len(prices_with_index) < 3:
            return {
                "has_correlation": False,
                "correlation": 0.0,
            }

        price_values = [p.unit_price for p in prices_with_index]
        index_values = [p.commodity_index for p in prices_with_index]

        # Calculate correlation coefficient
        correlation = float(np.corrcoef(price_values, index_values)[0, 1])

        return {
            "has_correlation": True,
            "correlation": correlation,
        }

    def calculate_risk(self, prices: list[PriceRecord]) -> dict:
        """Calculate comprehensive price risk score.

        Combines volatility, anomalies, deviations, and trends
        into a single risk score with detailed breakdown.

        Args:
            prices: List of price records for a supplier

        Returns:
            Dictionary with risk score and detailed metrics
        """
        if not prices:
            return {
                "score": 0.0,
                "volatility": {},
                "anomalies": {"anomaly_count": 0},
                "contract_deviation": {"avg_deviation": 0.0},
                "trend": {"direction": "stable", "change_pct": 0.0},
                "details": ["No price data available"],
            }

        # Calculate individual components
        volatility = self._calculate_volatility(prices)
        anomalies = self._detect_anomalies(prices)
        contract_deviation = self._calculate_contract_deviation(prices)
        trend = self._calculate_price_trend(prices)
        commodity = self._check_commodity_correlation(prices)

        # Calculate score components
        score_components = []

        # Volatility score (30% weight)
        vol_30d = volatility.get("vol_30d", 0)
        vol_score = min(100, vol_30d * 10)  # 10% volatility = 100 score
        score_components.append(("volatility", vol_score, 0.30))

        # Anomaly score (25% weight)
        anomaly_score = min(100, anomalies["anomaly_count"] * 25)
        if anomalies.get("large_jumps"):
            anomaly_score = min(100, anomaly_score + len(anomalies["large_jumps"]) * 30)
        score_components.append(("anomaly", anomaly_score, 0.25))

        # Contract deviation score (25% weight)
        deviation_pct = contract_deviation["max_deviation"]
        if deviation_pct > self.contract_deviation_critical:
            deviation_score = 100
        elif deviation_pct > self.contract_deviation_warn:
            deviation_score = 50 + (deviation_pct - self.contract_deviation_warn) / (self.contract_deviation_critical - self.contract_deviation_warn) * 50
        else:
            deviation_score = (deviation_pct / self.contract_deviation_warn) * 50
        score_components.append(("deviation", deviation_score, 0.25))

        # Trend score (20% weight)
        trend_change = abs(trend.get("trend_change", 0))
        trend_score = min(100, trend_change * 5)
        score_components.append(("trend", trend_score, 0.20))

        # Calculate weighted total
        total_score = sum(score * weight for _, score, weight in score_components)

        # Apply commodity correlation adjustment
        if commodity["has_correlation"] and commodity["correlation"] > 0.7:
            # High correlation with volatile commodity = higher risk
            total_score *= 1.1

        # Build details
        details = []
        if vol_30d > 5:
            details.append(f"High 30-day volatility: {vol_30d:.1f}%")
        if anomalies["anomaly_count"] > 0:
            details.append(f"{anomalies['anomaly_count']} price anomalies detected")
        if contract_deviation["has_deviation"]:
            details.append(f"Contract-market deviation: {contract_deviation['max_deviation']*100:.1f}%")
        if trend["direction"] == "increasing" and trend_change > 10:
            details.append(f"Price trend increasing: +{trend_change:.1f}%")

        return {
            "score": min(100.0, max(0.0, total_score)),
            "volatility": volatility,
            "anomalies": anomalies,
            "contract_deviation": contract_deviation,
            "trend": trend,
            "commodity": commodity,
            "details": details or ["Price performance within acceptable range"],
        }

"""Business Rules Engine.

Configurable alert rules for supply chain risk monitoring.
Implements threshold-based, trend-based, and event-based rules.

Business Logic:
- Rules are configurable via YAML configuration
- Immediate alerts for critical conditions
- Daily/weekly digests for trend monitoring
- Rules can be enabled/disabled per supplier category
"""

from datetime import date, datetime
from typing import Optional

import structlog

from src.models.schemas import (
    AlertRule,
    AlertSeverity,
    RiskLevel,
    RiskScore,
)

logger = structlog.get_logger()


class RuleEngine:
    """Business rules engine for risk alerting.

    Evaluates risk scores against configurable rules to generate
    alerts at different severity levels.

    Usage:
        engine = RuleEngine()
        alerts = engine.evaluate_risk(risk_score)
    """

    def __init__(self, rules: Optional[list[AlertRule]] = None) -> None:
        """Initialize the rule engine.

        Args:
            rules: List of alert rules. If None, uses default rules.
        """
        self.rules = rules or self._default_rules()

    def _default_rules(self) -> list[AlertRule]:
        """Create default alert rules.

        Returns:
            List of default AlertRule instances
        """
        return [
            # Critical immediate alerts
            AlertRule(
                rule_id="RULE001",
                name="Critical Risk Score",
                description="Supplier risk score exceeds critical threshold",
                severity=AlertSeverity.CRITICAL,
                condition_type="threshold",
                condition_config={"dimension": "total", "operator": ">=", "value": 75},
                is_active=True,
                notification_channels=["dashboard", "email"],
            ),
            AlertRule(
                rule_id="RULE002",
                name="Critical OTIF Drop",
                description="OTIF rate below critical threshold",
                severity=AlertSeverity.CRITICAL,
                condition_type="threshold",
                condition_config={"dimension": "delivery", "metric": "otif_rate", "operator": "<", "value": 70},
                is_active=True,
                notification_channels=["dashboard", "email"],
            ),
            AlertRule(
                rule_id="RULE003",
                name="Quality Incident",
                description="Critical quality incident detected",
                severity=AlertSeverity.CRITICAL,
                condition_type="event",
                condition_config={"dimension": "quality", "metric": "critical_defects", "operator": ">", "value": 0},
                is_active=True,
                notification_channels=["dashboard", "email"],
            ),
            AlertRule(
                rule_id="RULE004",
                name="Price Spike",
                description="Single-day price increase exceeds threshold",
                severity=AlertSeverity.HIGH,
                condition_type="threshold",
                condition_config={"dimension": "price", "metric": "max_jump", "operator": ">", "value": 0.20},
                is_active=True,
                notification_channels=["dashboard"],
            ),
            # High severity alerts
            AlertRule(
                rule_id="RULE005",
                name="High Risk Score",
                description="Supplier risk score exceeds high threshold",
                severity=AlertSeverity.HIGH,
                condition_type="threshold",
                condition_config={"dimension": "total", "operator": ">=", "value": 60},
                is_active=True,
                notification_channels=["dashboard"],
            ),
            AlertRule(
                rule_id="RULE006",
                name="Unclosed 8D Reports",
                description="Supplier has unclosed 8D quality reports",
                severity=AlertSeverity.HIGH,
                condition_type="event",
                condition_config={"dimension": "quality", "metric": "open_8d", "operator": ">", "value": 0},
                is_active=True,
                notification_channels=["dashboard"],
            ),
            AlertRule(
                rule_id="RULE007",
                name="Contract Expiring Soon",
                description="Supplier contract expiring within warning period",
                severity=AlertSeverity.MEDIUM,
                condition_type="event",
                condition_config={"dimension": "contract", "metric": "expiring", "operator": "==", "value": True},
                is_active=True,
                notification_channels=["dashboard"],
            ),
            AlertRule(
                rule_id="RULE008",
                name="Sole Source Risk",
                description="Sole-source supplier with elevated risk",
                severity=AlertSeverity.MEDIUM,
                condition_type="event",
                condition_config={"dimension": "supplier", "metric": "sole_source", "operator": "==", "value": True},
                is_active=True,
                notification_channels=["dashboard"],
            ),
            # Trend-based alerts
            AlertRule(
                rule_id="RULE009",
                name="Worsening Delivery Trend",
                description="Delivery performance trend is worsening",
                severity=AlertSeverity.MEDIUM,
                condition_type="trend",
                condition_config={"dimension": "delivery", "metric": "trend", "operator": "==", "value": "worsening"},
                is_active=True,
                notification_channels=["dashboard"],
            ),
            AlertRule(
                rule_id="RULE010",
                name="Worsening Quality Trend",
                description="Quality performance trend is worsening",
                severity=AlertSeverity.MEDIUM,
                condition_type="trend",
                condition_config={"dimension": "quality", "metric": "trend", "operator": "==", "value": "worsening"},
                is_active=True,
                notification_channels=["dashboard"],
            ),
            AlertRule(
                rule_id="RULE011",
                name="Negative Sentiment Spike",
                description="Multiple negative news articles detected",
                severity=AlertSeverity.MEDIUM,
                condition_type="threshold",
                condition_config={"dimension": "sentiment", "metric": "negative_count", "operator": ">=", "value": 2},
                is_active=True,
                notification_channels=["dashboard"],
            ),
        ]

    def _evaluate_threshold(self, rule: AlertRule, risk_score: RiskScore) -> bool:
        """Evaluate threshold-based rule.

        Args:
            rule: Alert rule to evaluate
            risk_score: Risk score to check against

        Returns:
            True if rule condition is met
        """
        config = rule.condition_config
        dimension = config.get("dimension")
        operator = config.get("operator")
        threshold = config.get("value")
        metric = config.get("metric")

        if dimension == "total":
            value = risk_score.total_score
        elif dimension in risk_score.dimensions:
            dim_score = risk_score.dimensions[dimension]
            if metric:
                value = dim_score.factors.get(metric, 0)
            else:
                value = dim_score.score
        else:
            return False

        # Evaluate condition
        if operator == ">=":
            return value >= threshold
        elif operator == ">":
            return value > threshold
        elif operator == "<=":
            return value <= threshold
        elif operator == "<":
            return value < threshold
        elif operator == "==":
            return value == threshold

        return False

    def _evaluate_event(self, rule: AlertRule, risk_score: RiskScore) -> bool:
        """Evaluate event-based rule.

        Args:
            rule: Alert rule to evaluate
            risk_score: Risk score to check against

        Returns:
            True if rule condition is met
        """
        config = rule.condition_config
        dimension = config.get("dimension")
        metric = config.get("metric")
        operator = config.get("operator")
        threshold = config.get("value")

        # Handle special dimensions
        if dimension == "contract":
            if metric == "expiring":
                return risk_score.contract_expiring
        elif dimension == "supplier":
            if metric == "sole_source":
                return risk_score.is_sole_source

        # Handle dimension metrics
        if dimension in risk_score.dimensions:
            dim_score = risk_score.dimensions[dimension]
            value = dim_score.factors.get(metric, 0)
        else:
            return False

        # Evaluate condition
        if operator == ">":
            return value > threshold
        elif operator == ">=":
            return value >= threshold
        elif operator == "<":
            return value < threshold
        elif operator == "<=":
            return value <= threshold
        elif operator == "==":
            return value == threshold

        return False

    def _evaluate_trend(self, rule: AlertRule, risk_score: RiskScore) -> bool:
        """Evaluate trend-based rule.

        Args:
            rule: Alert rule to evaluate
            risk_score: Risk score to check against

        Returns:
            True if rule condition is met
        """
        config = rule.condition_config
        dimension = config.get("dimension")
        metric = config.get("metric")
        operator = config.get("operator")
        expected_value = config.get("value")

        if dimension in risk_score.dimensions:
            dim_score = risk_score.dimensions[dimension]
            actual_value = dim_score.factors.get(metric)
        else:
            return False

        if operator == "==":
            return actual_value == expected_value

        return False

    def evaluate_risk(self, risk_score: RiskScore) -> list[dict]:
        """Evaluate all rules against a risk score.

        Args:
            risk_score: Risk score to evaluate

        Returns:
            List of triggered alerts with details
        """
        triggered_alerts = []

        for rule in self.rules:
            if not rule.is_active:
                continue

            triggered = False

            # Evaluate based on condition type
            if rule.condition_type == "threshold":
                triggered = self._evaluate_threshold(rule, risk_score)
            elif rule.condition_type == "event":
                triggered = self._evaluate_event(rule, risk_score)
            elif rule.condition_type == "trend":
                triggered = self._evaluate_trend(rule, risk_score)

            if triggered:
                alert = {
                    "rule_id": rule.rule_id,
                    "rule_name": rule.name,
                    "description": rule.description,
                    "severity": rule.severity.value,
                    "notification_channels": rule.notification_channels,
                    "supplier_id": risk_score.supplier_id,
                    "supplier_name": risk_score.supplier_name,
                    "risk_score": risk_score.total_score,
                    "triggered_at": datetime.now().isoformat(),
                }
                triggered_alerts.append(alert)

                logger.info(
                    "alert_triggered",
                    rule_id=rule.rule_id,
                    supplier_id=risk_score.supplier_id,
                    severity=rule.severity.value,
                )

        return triggered_alerts

    def evaluate_all_suppliers(
        self, risk_scores: list[RiskScore]
    ) -> list[dict]:
        """Evaluate rules for all suppliers.

        Args:
            risk_scores: List of risk scores for all suppliers

        Returns:
            List of all triggered alerts, sorted by severity
        """
        all_alerts = []

        for risk_score in risk_scores:
            alerts = self.evaluate_risk(risk_score)
            all_alerts.extend(alerts)

        # Sort by severity (critical first)
        severity_order = {
            "critical": 0,
            "high": 1,
            "medium": 2,
            "low": 3,
            "info": 4,
        }
        all_alerts.sort(key=lambda a: severity_order.get(a["severity"], 5))

        return all_alerts

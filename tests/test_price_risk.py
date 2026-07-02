"""Tests for price risk calculation module."""

from datetime import date

import pytest

from src.models.schemas import PriceRecord
from src.risk.price_risk import PriceRiskCalculator


@pytest.fixture
def calculator():
    """Create a PriceRiskCalculator instance."""
    return PriceRiskCalculator()


@pytest.fixture
def stable_prices():
    """Create stable price records."""
    return [
        PriceRecord(
            price_id=f"PRI{i:03d}",
            supplier_id="SUP001",
            product_sku="SKU001",
            product_name="Test Product",
            category="test",
            unit_price=100.0 + i * 0.5,  # Small stable increase
            effective_date=date(2025, 1, i),
        )
        for i in range(1, 31)
    ]


@pytest.fixture
def volatile_prices():
    """Create volatile price records."""
    return [
        PriceRecord(
            price_id=f"PRI{i:03d}",
            supplier_id="SUP001",
            product_sku="SKU001",
            product_name="Test Product",
            category="test",
            unit_price=100.0 + (i % 3) * 10 - 10,  # Oscillating prices
            effective_date=date(2025, 1, i),
        )
        for i in range(1, 31)
    ]


@pytest.fixture
def contract_prices():
    """Create prices with contract deviation."""
    return [
        PriceRecord(
            price_id=f"PRI{i:03d}",
            supplier_id="SUP001",
            product_sku="SKU001",
            product_name="Test Product",
            category="test",
            unit_price=100.0,
            contract_price=100.0,
            market_price=100.0 + i * 2,  # Market price increasing
            effective_date=date(2025, 1, i),
        )
        for i in range(1, 11)
    ]


class TestPriceRiskCalculator:
    """Test cases for PriceRiskCalculator."""

    def test_calculate_volatility_stable(self, calculator, stable_prices):
        """Test volatility calculation with stable prices."""
        volatility = calculator._calculate_volatility(stable_prices)
        assert volatility["vol_30d"] < 5.0  # Low volatility

    def test_calculate_volatility_volatile(self, calculator, volatile_prices):
        """Test volatility calculation with volatile prices."""
        volatility = calculator._calculate_volatility(volatile_prices)
        assert volatility["vol_30d"] > 5.0  # High volatility

    def test_calculate_volatility_empty(self, calculator):
        """Test volatility calculation with empty data."""
        volatility = calculator._calculate_volatility([])
        assert volatility["vol_30d"] == 0.0

    def test_detect_anomalies_normal(self, calculator, stable_prices):
        """Test anomaly detection with normal prices."""
        result = calculator._detect_anomalies(stable_prices)
        # Stable prices should have few or no anomalies
        assert result["anomaly_count"] <= 2

    def test_detect_anomalies_with_jump(self, calculator):
        """Test anomaly detection with price jump."""
        prices = [
            PriceRecord(
                price_id=f"PRI{i:03d}",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                category="test",
                unit_price=100.0 if i < 10 else 150.0,  # 50% jump
                effective_date=date(2025, 1, i),
            )
            for i in range(1, 21)
        ]
        result = calculator._detect_anomalies(prices)
        assert result["anomaly_count"] > 0

    def test_calculate_contract_deviation(self, calculator, contract_prices):
        """Test contract deviation calculation."""
        result = calculator._calculate_contract_deviation(contract_prices)
        assert result["has_deviation"] is True
        assert result["max_deviation"] > 0.10  # More than 10%

    def test_calculate_contract_deviation_none(self, calculator, stable_prices):
        """Test contract deviation with no contract data."""
        result = calculator._calculate_contract_deviation(stable_prices)
        assert result["has_deviation"] is False

    def test_calculate_price_trend_increasing(self, calculator):
        """Test price trend with increasing prices."""
        prices = [
            PriceRecord(
                price_id=f"PRI{i:03d}",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                category="test",
                unit_price=100.0 + i * 5,  # Steady increase
                effective_date=date(2025, 1, i),
            )
            for i in range(1, 31)
        ]
        result = calculator._calculate_price_trend(prices)
        assert result["direction"] == "increasing"
        assert result["change_pct"] > 0

    def test_calculate_price_trend_decreasing(self, calculator):
        """Test price trend with decreasing prices."""
        prices = [
            PriceRecord(
                price_id=f"PRI{i:03d}",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                category="test",
                unit_price=200.0 - i * 5,  # Steady decrease
                effective_date=date(2025, 1, i),
            )
            for i in range(1, 31)
        ]
        result = calculator._calculate_price_trend(prices)
        assert result["direction"] == "decreasing"
        assert result["change_pct"] < 0

    def test_calculate_risk_empty(self, calculator):
        """Test risk calculation with empty data."""
        result = calculator.calculate_risk([])
        assert result["score"] == 0.0
        assert "No price data available" in result["details"]

    def test_calculate_risk_with_data(self, calculator, volatile_prices):
        """Test risk calculation with sample data."""
        result = calculator.calculate_risk(volatile_prices)
        assert 0 <= result["score"] <= 100
        assert "volatility" in result
        assert "anomalies" in result
        assert "trend" in result
        assert "details" in result

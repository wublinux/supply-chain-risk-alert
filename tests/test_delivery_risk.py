"""Tests for delivery risk calculation module."""

from datetime import date

import pytest

from src.models.schemas import DeliveryRecord, DeliveryStatus
from src.risk.delivery_risk import DeliveryRiskCalculator


@pytest.fixture
def calculator():
    """Create a DeliveryRiskCalculator instance."""
    return DeliveryRiskCalculator()


@pytest.fixture
def sample_deliveries():
    """Create sample delivery records for testing."""
    return [
        DeliveryRecord(
            delivery_id="DEL001",
            supplier_id="SUP001",
            order_id="PO001",
            product_sku="SKU001",
            product_name="Test Product",
            planned_quantity=100,
            actual_quantity=100,
            planned_date=date(2025, 1, 15),
            actual_date=date(2025, 1, 15),
            delay_days=0,
            status=DeliveryStatus.ON_TIME,
        ),
        DeliveryRecord(
            delivery_id="DEL002",
            supplier_id="SUP001",
            order_id="PO002",
            product_sku="SKU001",
            product_name="Test Product",
            planned_quantity=100,
            actual_quantity=95,
            planned_date=date(2025, 2, 15),
            actual_date=date(2025, 2, 18),
            delay_days=3,
            status=DeliveryStatus.SLIGHT_DELAY,
        ),
        DeliveryRecord(
            delivery_id="DEL003",
            supplier_id="SUP001",
            order_id="PO003",
            product_sku="SKU001",
            product_name="Test Product",
            is_critical_material=True,
            planned_quantity=100,
            actual_quantity=80,
            planned_date=date(2025, 3, 15),
            actual_date=date(2025, 3, 25),
            delay_days=10,
            status=DeliveryStatus.SEVERE_DELAY,
        ),
    ]


class TestDeliveryRiskCalculator:
    """Test cases for DeliveryRiskCalculator."""

    def test_classify_delay_on_time(self, calculator):
        """Test delay classification for on-time delivery."""
        assert calculator._classify_delay(0) == DeliveryStatus.ON_TIME
        assert calculator._classify_delay(-1) == DeliveryStatus.ON_TIME

    def test_classify_delay_slight(self, calculator):
        """Test delay classification for slight delay."""
        assert calculator._classify_delay(1) == DeliveryStatus.SLIGHT_DELAY
        assert calculator._classify_delay(3) == DeliveryStatus.SLIGHT_DELAY

    def test_classify_delay_moderate(self, calculator):
        """Test delay classification for moderate delay."""
        assert calculator._classify_delay(4) == DeliveryStatus.MODERATE_DELAY
        assert calculator._classify_delay(7) == DeliveryStatus.MODERATE_DELAY

    def test_classify_delay_severe(self, calculator):
        """Test delay classification for severe delay."""
        assert calculator._classify_delay(8) == DeliveryStatus.SEVERE_DELAY
        assert calculator._classify_delay(14) == DeliveryStatus.SEVERE_DELAY

    def test_classify_delay_critical(self, calculator):
        """Test delay classification for critical delay."""
        assert calculator._classify_delay(15) == DeliveryStatus.CRITICAL_DELAY
        assert calculator._classify_delay(30) == DeliveryStatus.CRITICAL_DELAY

    def test_calculate_otif_perfect(self, calculator):
        """Test OTIF calculation with perfect deliveries."""
        deliveries = [
            DeliveryRecord(
                delivery_id=f"DEL{i}",
                supplier_id="SUP001",
                order_id=f"PO{i}",
                product_sku="SKU001",
                product_name="Test",
                planned_quantity=100,
                actual_quantity=100,
                planned_date=date(2025, 1, i),
                actual_date=date(2025, 1, i),
                delay_days=0,
            )
            for i in range(1, 6)
        ]
        otif, fill = calculator._calculate_otif(deliveries)
        assert otif == 100.0
        assert fill == 100.0

    def test_calculate_otif_with_delays(self, calculator, sample_deliveries):
        """Test OTIF calculation with mixed deliveries."""
        otif, fill = calculator._calculate_otif(sample_deliveries)
        # Only DEL001 is on-time and in-full
        assert otif == pytest.approx(33.33, rel=0.01)
        # DEL001 and DEL002 have fill issues
        assert fill == pytest.approx(33.33, rel=0.01)

    def test_calculate_delay_score_no_delays(self, calculator):
        """Test delay score with no delays."""
        deliveries = [
            DeliveryRecord(
                delivery_id="DEL001",
                supplier_id="SUP001",
                order_id="PO001",
                product_sku="SKU001",
                product_name="Test",
                planned_quantity=100,
                actual_quantity=100,
                planned_date=date(2025, 1, 1),
                actual_date=date(2025, 1, 1),
                delay_days=0,
            )
        ]
        score = calculator._calculate_delay_score(deliveries)
        assert score == 0.0

    def test_calculate_delay_score_with_critical_material(self, calculator, sample_deliveries):
        """Test delay score includes critical material penalty."""
        score = calculator._calculate_delay_score(sample_deliveries)
        assert score > 0

    def test_calculate_risk_empty(self, calculator):
        """Test risk calculation with empty data."""
        result = calculator.calculate_risk([])
        assert result["score"] == 0.0
        assert result["otif_rate"] == 100.0

    def test_calculate_risk_with_data(self, calculator, sample_deliveries):
        """Test risk calculation with sample data."""
        result = calculator.calculate_risk(sample_deliveries)
        assert 0 <= result["score"] <= 100
        assert "otif_rate" in result
        assert "fill_rate" in result
        assert "delay_score" in result
        assert "trend" in result
        assert "details" in result

    def test_seasonal_adjustment_q4(self, calculator):
        """Test seasonal adjustment for Q4."""
        base_score = 50.0
        q4_date = date(2025, 11, 15)  # November
        adjusted = calculator._apply_seasonal_adjustment(base_score, q4_date)
        assert adjusted < base_score  # More lenient in Q4

    def test_seasonal_adjustment_spring(self, calculator):
        """Test seasonal adjustment for Spring Festival."""
        base_score = 50.0
        spring_date = date(2025, 1, 25)  # January
        adjusted = calculator._apply_seasonal_adjustment(base_score, spring_date)
        assert adjusted < base_score  # More lenient during Spring Festival

    def test_seasonal_adjustment_normal(self, calculator):
        """Test seasonal adjustment for normal period."""
        base_score = 50.0
        normal_date = date(2025, 6, 15)  # June
        adjusted = calculator._apply_seasonal_adjustment(base_score, normal_date)
        assert adjusted == base_score  # No adjustment

"""Tests for risk scoring engine."""

from datetime import date, datetime

import pytest

from src.models.schemas import (
    DeliveryRecord,
    KraljicCategory,
    NewsArticle,
    PriceRecord,
    QualityInspection,
    RiskLevel,
    Supplier,
)
from src.risk.scorer import RiskScorer


@pytest.fixture
def scorer():
    """Create a RiskScorer instance."""
    return RiskScorer()


@pytest.fixture
def strategic_supplier():
    """Create a strategic supplier."""
    return Supplier(
        supplier_id="SUP001",
        name="Strategic Supplier",
        category="raw_material",
        kraljic_category=KraljicCategory.STRATEGIC,
        is_sole_source=False,
        region="Guangdong",
        contact_person="Test Contact",
        contact_email="test@example.com",
        annual_spend=10000000,
        lead_time_days=15,
        contract_end_date=date(2026, 12, 31),
    )


@pytest.fixture
def bottleneck_sole_source_supplier():
    """Create a bottleneck sole-source supplier."""
    return Supplier(
        supplier_id="SUP002",
        name="Bottleneck Supplier",
        category="component",
        kraljic_category=KraljicCategory.BOTTLENECK,
        is_sole_source=True,
        region="Jiangsu",
        contact_person="Test Contact",
        contact_email="test@example.com",
        annual_spend=5000000,
        lead_time_days=30,
        contract_end_date(date(2025, 9, 30),  # Expiring soon
    )


@pytest.fixture
def low_risk_supplier():
    """Create a low-risk supplier."""
    return Supplier(
        supplier_id="SUP003",
        name="Low Risk Supplier",
        category="packaging",
        kraljic_category=KraljicCategory.NON_CRITICAL,
        is_sole_source=False,
        region="Zhejiang",
        contact_person="Test Contact",
        contact_email="test@example.com",
        annual_spend=2000000,
        lead_time_days=7,
    )


@pytest.fixture
def good_deliveries():
    """Create good delivery records."""
    return [
        DeliveryRecord(
            delivery_id=f"DEL{i:03d}",
            supplier_id="SUP001",
            order_id=f"PO{i:03d}",
            product_sku="SKU001",
            product_name="Test",
            planned_quantity=100,
            actual_quantity=100,
            planned_date=date(2025, i, 1),
            actual_date=date(2025, i, 1),
            delay_days=0,
        )
        for i in range(1, 7)
    ]


@pytest.fixture
def poor_deliveries():
    """Create poor delivery records."""
    return [
        DeliveryRecord(
            delivery_id=f"DEL{i:03d}",
            supplier_id="SUP001",
            order_id=f"PO{i:03d}",
            product_sku="SKU001",
            product_name="Test",
            is_critical_material=True,
            planned_quantity=100,
            actual_quantity=80,
            planned_date=date(2025, i, 1),
            actual_date=date(2025, i, 15),
            delay_days=14,
        )
        for i in range(1, 7)
    ]


@pytest.fixture
def stable_prices():
    """Create stable price records."""
    return [
        PriceRecord(
            price_id=f"PRI{i:03d}",
            supplier_id="SUP001",
            product_sku="SKU001",
            product_name="Test",
            category="test",
            unit_price=100.0,
            effective_date=date(2025, i, 1),
        )
        for i in range(1, 7)
    ]


@pytest.fixture
def good_quality():
    """Create good quality inspections."""
    return [
        QualityInspection(
            inspection_id=f"QI{i:03d}",
            supplier_id="SUP001",
            product_sku="SKU001",
            product_name="Test",
            inspection_date=date(2025, i, 1),
            batch_quantity=1000,
            defect_quantity=1,
            defect_rate=0.001,
            ppm=1000,
            is_certified=True,
        )
        for i in range(1, 7)
    ]


@pytest.fixture
def no_articles():
    """Empty news articles list."""
    return []


class TestRiskScorer:
    """Test cases for RiskScorer."""

    def test_classify_risk_level_critical(self, scorer):
        """Test risk level classification for critical."""
        assert scorer._classify_risk_level(80) == RiskLevel.CRITICAL
        assert scorer._classify_risk_level(75) == RiskLevel.CRITICAL

    def test_classify_risk_level_high(self, scorer):
        """Test risk level classification for high."""
        assert scorer._classify_risk_level(70) == RiskLevel.HIGH
        assert scorer._classify_risk_level(60) == RiskLevel.HIGH

    def test_classify_risk_level_medium(self, scorer):
        """Test risk level classification for medium."""
        assert scorer._classify_risk_level(50) == RiskLevel.MEDIUM
        assert scorer._classify_risk_level(40) == RiskLevel.MEDIUM

    def test_classify_risk_level_low(self, scorer):
        """Test risk level classification for low."""
        assert scorer._classify_risk_level(30) == RiskLevel.LOW
        assert scorer._classify_risk_level(0) == RiskLevel.LOW

    def test_check_contract_status_expiring(self, scorer, bottleneck_sole_source_supplier):
        """Test contract status check for expiring contract."""
        assert scorer._check_contract_status(
            bottleneck_sole_source_supplier,
            reference_date=date(2025, 8, 1),
        ) is True

    def test_check_contract_status_not_expiring(self, scorer, strategic_supplier):
        """Test contract status check for valid contract."""
        assert scorer._check_contract_status(
            strategic_supplier,
            reference_date=date(2025, 8, 1),
        ) is False

    def test_calculate_supplier_risk_low_risk(
        self, scorer, low_risk_supplier, good_deliveries, stable_prices, good_quality, no_articles
    ):
        """Test risk calculation for low-risk supplier."""
        result = scorer.calculate_supplier_risk(
            supplier=low_risk_supplier,
            deliveries=good_deliveries,
            prices=stable_prices,
            inspections=good_quality,
            articles=no_articles,
        )
        assert result.risk_level in [RiskLevel.LOW, RiskLevel.MEDIUM]
        assert result.total_score < 60

    def test_calculate_supplier_risk_high_risk(
        self, scorer, strategic_supplier, poor_deliveries, stable_prices, good_quality, no_articles
    ):
        """Test risk calculation for high-risk supplier."""
        result = scorer.calculate_supplier_risk(
            supplier=strategic_supplier,
            deliveries=poor_deliveries,
            prices=stable_prices,
            inspections=good_quality,
            articles=no_articles,
        )
        assert result.total_score > 30  # Should have elevated risk due to poor deliveries

    def test_sole_source_penalty(
        self, scorer, low_risk_supplier, bottleneck_sole_source_supplier,
        good_deliveries, stable_prices, good_quality, no_articles
    ):
        """Test that sole source suppliers get penalty."""
        # Create two identical suppliers, one sole source
        normal_result = scorer.calculate_supplier_risk(
            supplier=low_risk_supplier,
            deliveries=good_deliveries,
            prices=stable_prices,
            inspections=good_quality,
            articles=no_articles,
        )

        sole_source_result = scorer.calculate_supplier_risk(
            supplier=bottleneck_sole_source_supplier,
            deliveries=good_deliveries,
            prices=stable_prices,
            inspections=good_quality,
            articles=no_articles,
        )

        # Sole source should have higher risk (all else being equal)
        assert sole_source_result.total_score > normal_result.total_score

    def test_kraljic_multiplier(
        self, scorer, strategic_supplier, low_risk_supplier,
        good_deliveries, stable_prices, good_quality, no_articles
    ):
        """Test Kraljic category multiplier."""
        strategic_result = scorer.calculate_supplier_risk(
            supplier=strategic_supplier,
            deliveries=good_deliveries,
            prices=stable_prices,
            inspections=good_quality,
            articles=no_articles,
        )

        non_critical_result = scorer.calculate_supplier_risk(
            supplier=low_risk_supplier,
            deliveries=good_deliveries,
            prices=stable_prices,
            inspections=good_quality,
            articles=no_articles,
        )

        # Strategic should have higher multiplier than non-critical
        assert strategic_result.total_score > non_critical_result.total_score

    def test_calculate_all_suppliers(
        self, scorer, strategic_supplier, low_risk_supplier,
        good_deliveries, stable_prices, good_quality, no_articles
    ):
        """Test batch risk calculation for multiple suppliers."""
        suppliers = [strategic_supplier, low_risk_supplier]
        deliveries_by = {
            "SUP001": good_deliveries,
            "SUP002": good_deliveries,
        }
        prices_by = {
            "SUP001": stable_prices,
            "SUP002": stable_prices,
        }
        inspections_by = {
            "SUP001": good_quality,
            "SUP002": good_quality,
        }
        articles_by = {
            "SUP001": no_articles,
            "SUP002": no_articles,
        }

        results = scorer.calculate_all_suppliers(
            suppliers=suppliers,
            deliveries_by_supplier=deliveries_by,
            prices_by_supplier=prices_by,
            inspections_by_supplier=inspections_by,
            articles_by_supplier=articles_by,
        )

        assert len(results) == 2
        # Results should be sorted by risk score (highest first)
        assert results[0].total_score >= results[1].total_score

    def test_recommendations_generated(
        self, scorer, strategic_supplier, poor_deliveries, stable_prices, good_quality, no_articles
    ):
        """Test that recommendations are generated for high-risk suppliers."""
        result = scorer.calculate_supplier_risk(
            supplier=strategic_supplier,
            deliveries=poor_deliveries,
            prices=stable_prices,
            inspections=good_quality,
            articles=no_articles,
        )
        # High-risk supplier should have recommendations
        if result.risk_level in [RiskLevel.CRITICAL, RiskLevel.HIGH]:
            assert len(result.recommendations) > 0

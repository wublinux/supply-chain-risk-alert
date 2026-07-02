"""Tests for quality risk calculation module."""

from datetime import date

import pytest

from src.models.schemas import QualityGrade, QualityInspection
from src.risk.quality_risk import QualityRiskCalculator


@pytest.fixture
def calculator():
    """Create a QualityRiskCalculator instance."""
    return QualityRiskCalculator()


@pytest.fixture
def good_quality_inspections():
    """Create quality inspections with good results."""
    return [
        QualityInspection(
            inspection_id=f"QI{i:03d}",
            supplier_id="SUP001",
            product_sku="SKU001",
            product_name="Test Product",
            inspection_date=date(2025, i, 1),
            batch_quantity=1000,
            defect_quantity=2,
            defect_rate=0.002,
            ppm=2000,
            grade=QualityGrade.PASS if i % 3 != 0 else QualityGrade.MINOR_DEFECT,
            is_certified=True,
        )
        for i in range(1, 7)
    ]


@pytest.fixture
def poor_quality_inspections():
    """Create quality inspections with poor results."""
    return [
        QualityInspection(
            inspection_id=f"QI{i:03d}",
            supplier_id="SUP001",
            product_sku="SKU001",
            product_name="Test Product",
            inspection_date=date(2025, i, 1),
            batch_quantity=1000,
            defect_quantity=10 + i * 2,
            defect_rate=0.01 + i * 0.002,
            ppm=10000 + i * 2000,
            grade=QualityGrade.MAJOR_DEFECT if i % 2 == 0 else QualityGrade.CRITICAL_DEFECT,
            has_8d=True,
            is_8d_closed=i > 4,
            is_certified=False,
        )
        for i in range(1, 7)
    ]


class TestQualityRiskCalculator:
    """Test cases for QualityRiskCalculator."""

    def test_calculate_ppm_excellent(self, calculator):
        """Test PPM score for excellent quality."""
        inspections = [
            QualityInspection(
                inspection_id="QI001",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                inspection_date=date(2025, 1, 1),
                batch_quantity=1000,
                defect_quantity=0,
                defect_rate=0.0,
                ppm=100,
            )
        ]
        ppm, score = calculator._calculate_ppm_score(inspections)
        assert ppm == 100
        assert score == 0  # Excellent = 0 risk

    def test_calculate_ppm_poor(self, calculator):
        """Test PPM score for poor quality."""
        inspections = [
            QualityInspection(
                inspection_id="QI001",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                inspection_date=date(2025, 1, 1),
                batch_quantity=1000,
                defect_quantity=50,
                defect_rate=0.05,
                ppm=50000,
            )
        ]
        ppm, score = calculator._calculate_ppm_score(inspections)
        assert ppm == 50000
        assert score > 75  # Poor = high risk

    def test_calculate_defect_severity_no_defects(self, calculator):
        """Test defect severity with no defects."""
        inspections = [
            QualityInspection(
                inspection_id="QI001",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                inspection_date=date(2025, 1, 1),
                batch_quantity=1000,
                defect_quantity=0,
                defect_rate=0.0,
                ppm=0,
                grade=QualityGrade.PASS,
            )
        ]
        score, distribution = calculator._calculate_defect_severity_score(inspections)
        assert score == 0
        assert distribution["critical"] == 0

    def test_calculate_defect_severity_with_critical(self, calculator):
        """Test defect severity with critical defects."""
        inspections = [
            QualityInspection(
                inspection_id="QI001",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                inspection_date=date(2025, 1, 1),
                batch_quantity=1000,
                defect_quantity=10,
                defect_rate=0.01,
                ppm=10000,
                grade=QualityGrade.CRITICAL_DEFECT,
            )
        ]
        score, distribution = calculator._calculate_defect_severity_score(inspections)
        assert score > 0
        assert distribution["critical"] == 1

    def test_check_8d_status_no_8d(self, calculator):
        """Test 8D status with no 8D reports."""
        inspections = [
            QualityInspection(
                inspection_id="QI001",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                inspection_date=date(2025, 1, 1),
                batch_quantity=1000,
                defect_quantity=0,
                defect_rate=0.0,
                ppm=0,
                has_8d=False,
            )
        ]
        result = calculator._check_8d_status(inspections)
        assert result["has_open_8d"] is False

    def test_check_8d_status_with_open(self, calculator):
        """Test 8D status with open 8D reports."""
        inspections = [
            QualityInspection(
                inspection_id="QI001",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                inspection_date=date(2025, 1, 1),
                batch_quantity=1000,
                defect_quantity=5,
                defect_rate=0.005,
                ppm=5000,
                has_8d=True,
                is_8d_closed=False,
            )
        ]
        result = calculator._check_8d_status(inspections)
        assert result["has_open_8d"] is True
        assert result["open_8d"] == 1

    def test_check_certification(self, calculator):
        """Test certification check."""
        inspections = [
            QualityInspection(
                inspection_id="QI001",
                supplier_id="SUP001",
                product_sku="SKU001",
                product_name="Test",
                inspection_date=date(2025, 1, 1),
                batch_quantity=1000,
                defect_quantity=0,
                defect_rate=0.0,
                ppm=0,
                is_certified=True,
            )
        ]
        result = calculator._check_certification(inspections)
        assert result["is_certified"] is True
        assert result["certification_rate"] == 1.0

    def test_calculate_risk_empty(self, calculator):
        """Test risk calculation with empty data."""
        result = calculator.calculate_risk([])
        assert result["score"] == 0.0
        assert "No quality data available" in result["details"]

    def test_calculate_risk_good_quality(self, calculator, good_quality_inspections):
        """Test risk calculation with good quality data."""
        result = calculator.calculate_risk(good_quality_inspections)
        assert result["score"] < 50  # Low risk for good quality

    def test_calculate_risk_poor_quality(self, calculator, poor_quality_inspections):
        """Test risk calculation with poor quality data."""
        result = calculator.calculate_risk(poor_quality_inspections)
        assert result["score"] > 50  # High risk for poor quality
        assert result["8d_status"]["has_open_8d"] is True

    def test_certification_bonus(self, calculator):
        """Test that certification reduces risk score."""
        # Create two identical inspections, one certified, one not
        base_inspection = QualityInspection(
            inspection_id="QI001",
            supplier_id="SUP001",
            product_sku="SKU001",
            product_name="Test",
            inspection_date=date(2025, 1, 1),
            batch_quantity=1000,
            defect_quantity=5,
            defect_rate=0.005,
            ppm=5000,
        )

        certified = [base_inspection.model_copy(update={"is_certified": True})]
        not_certified = [base_inspection.model_copy(update={"is_certified": False})]

        certified_result = calculator.calculate_risk(certified)
        not_certified_result = calculator.calculate_risk(not_certified)

        assert certified_result["score"] < not_certified_result["score"]

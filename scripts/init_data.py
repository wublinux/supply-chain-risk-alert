#!/usr/bin/env python3
"""Initialize sample data for Supply Chain Risk Alert System.

This script loads raw CSV data, processes it, and stores it in the
SQLite database for the API and dashboard to use.

Usage:
    python scripts/init_data.py
    make init-data
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import structlog

from src.data.loader import DataLoader

logger = structlog.get_logger()


def init_data() -> None:
    """Load and validate all sample data."""
    logger.info("starting_data_initialization")

    try:
        loader = DataLoader()

        # Load all data
        data = loader.load_all()

        # Print summary
        print("\n" + "=" * 60)
        print("Data Initialization Summary")
        print("=" * 60)

        for name, records in data.items():
            print(f"  {name}: {len(records)} records loaded")

        print("=" * 60)

        # Validate critical data
        suppliers = data["suppliers"]
        deliveries = data["deliveries"]
        prices = data["prices"]
        inspections = data["quality_inspections"]
        articles = data["news_articles"]

        # Check supplier coverage
        supplier_ids = {s.supplier_id for s in suppliers}
        delivery_suppliers = {d.supplier_id for d in deliveries}
        price_suppliers = {p.supplier_id for p in prices}
        inspection_suppliers = {i.supplier_id for i in inspections}
        article_suppliers = {a.supplier_id for a in articles}

        print("\nSupplier Coverage Check:")
        print(f"  Total suppliers: {len(supplier_ids)}")
        print(f"  With deliveries: {len(delivery_suppliers)}")
        print(f"  With prices: {len(price_suppliers)}")
        print(f"  With inspections: {len(inspection_suppliers)}")
        print(f"  With news: {len(article_suppliers)}")

        # Check for missing data
        missing_deliveries = supplier_ids - delivery_suppliers
        if missing_deliveries:
            print(f"  WARNING: Suppliers without deliveries: {missing_deliveries}")

        missing_prices = supplier_ids - price_suppliers
        if missing_prices:
            print(f"  WARNING: Suppliers without prices: {missing_prices}")

        print("\n✅ Data initialization completed successfully!")
        print("\nNext steps:")
        print("  1. Run 'make api' to start the API server")
        print("  2. Run 'make dashboard' to start the Streamlit dashboard")

    except Exception as e:
        logger.error("data_initialization_failed", error=str(e))
        print(f"\n❌ Data initialization failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    init_data()

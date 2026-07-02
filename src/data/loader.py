"""Data loading module for Supply Chain Risk Alert System.

Handles loading CSV data files and converting them to Pydantic models
with proper error handling and data validation.
"""

from pathlib import Path
from typing import Optional

import pandas as pd
import structlog

from src.models.schemas import (
    DeliveryRecord,
    NewsArticle,
    PriceRecord,
    QualityInspection,
    Supplier,
)

logger = structlog.get_logger()

# Default data directory
DEFAULT_DATA_DIR = Path(__file__).parent.parent.parent / "data" / "raw"


class DataLoader:
    """Load and validate supply chain data from CSV files.

    This class provides methods to load each data type with proper
    validation and error handling. Missing or malformed data is
    logged and gracefully handled.

    Usage:
        loader = DataLoader()
        suppliers = loader.load_suppliers()
        deliveries = loader.load_deliveries()
    """

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        """Initialize the data loader.

        Args:
            data_dir: Path to the data directory. Defaults to data/raw/
        """
        self.data_dir = data_dir or DEFAULT_DATA_DIR
        if not self.data_dir.exists():
            raise FileNotFoundError(f"Data directory not found: {self.data_dir}")

    def _load_csv(self, filename: str) -> pd.DataFrame:
        """Load a CSV file with error handling.

        Args:
            filename: Name of the CSV file

        Returns:
            DataFrame with the loaded data

        Raises:
            FileNotFoundError: If the file doesn't exist
        """
        filepath = self.data_dir / filename
        if not filepath.exists():
            logger.error("data_file_not_found", filepath=str(filepath))
            raise FileNotFoundError(f"Data file not found: {filepath}")

        logger.info("loading_data", filepath=str(filepath))
        df = pd.read_csv(filepath)
        logger.info("data_loaded", filepath=str(filepath), rows=len(df))
        return df

    def load_suppliers(self) -> list[Supplier]:
        """Load supplier master data.

        Returns:
            List of Supplier models with validation
        """
        df = self._load_csv("suppliers.csv")
        suppliers = []

        for _, row in df.iterrows():
            try:
                # Parse contract_end_date
                contract_end = None
                if pd.notna(row.get("contract_end_date")):
                    contract_end = pd.to_datetime(row["contract_end_date"]).date()

                supplier = Supplier(
                    supplier_id=str(row["supplier_id"]),
                    name=str(row["name"]),
                    name_en=str(row["name_en"]) if pd.notna(row.get("name_en")) else None,
                    category=str(row["category"]),
                    kraljic_category=str(row["kraljic_category"]),
                    is_sole_source=bool(row.get("is_sole_source", False)),
                    country=str(row.get("country", "China")),
                    region=str(row["region"]),
                    contact_person=str(row["contact_person"]),
                    contact_email=str(row["contact_email"]),
                    contact_phone=str(row.get("contact_phone")) if pd.notna(row.get("contact_phone")) else None,
                    certification=str(row["certification"]) if pd.notna(row.get("certification")) else None,
                    contract_end_date=contract_end,
                    annual_spend=float(row["annual_spend"]),
                    payment_terms=str(row.get("payment_terms", "net_30")),
                    lead_time_days=int(row["lead_time_days"]),
                )
                suppliers.append(supplier)
            except Exception as e:
                logger.warning(
                    "supplier_parse_error",
                    supplier_id=row.get("supplier_id"),
                    error=str(e),
                )

        logger.info("suppliers_loaded", count=len(suppliers))
        return suppliers

    def load_deliveries(self) -> list[DeliveryRecord]:
        """Load delivery tracking records.

        Returns:
            List of DeliveryRecord models with validation
        """
        df = self._load_csv("deliveries.csv")
        deliveries = []

        for _, row in df.iterrows():
            try:
                # Parse dates
                planned_date = pd.to_datetime(row["planned_date"]).date()
                actual_date = None
                if pd.notna(row.get("actual_date")):
                    actual_date = pd.to_datetime(row["actual_date"]).date()

                delivery = DeliveryRecord(
                    delivery_id=str(row["delivery_id"]),
                    supplier_id=str(row["supplier_id"]),
                    order_id=str(row["order_id"]),
                    product_sku=str(row["product_sku"]),
                    product_name=str(row["product_name"]),
                    is_critical_material=bool(row.get("is_critical_material", False)),
                    planned_quantity=int(row["planned_quantity"]),
                    actual_quantity=int(row["actual_quantity"]),
                    planned_date=planned_date,
                    actual_date=actual_date,
                    delay_days=int(row.get("delay_days", 0)),
                    status=str(row.get("status", "on_time")),
                    notes=str(row["notes"]) if pd.notna(row.get("notes")) else None,
                )
                deliveries.append(delivery)
            except Exception as e:
                logger.warning(
                    "delivery_parse_error",
                    delivery_id=row.get("delivery_id"),
                    error=str(e),
                )

        logger.info("deliveries_loaded", count=len(deliveries))
        return deliveries

    def load_prices(self) -> list[PriceRecord]:
        """Load price tracking records.

        Returns:
            List of PriceRecord models with validation
        """
        df = self._load_csv("prices.csv")
        prices = []

        for _, row in df.iterrows():
            try:
                effective_date = pd.to_datetime(row["effective_date"]).date()

                price = PriceRecord(
                    price_id=str(row["price_id"]),
                    supplier_id=str(row["supplier_id"]),
                    product_sku=str(row["product_sku"]),
                    product_name=str(row["product_name"]),
                    category=str(row["category"]),
                    unit_price=float(row["unit_price"]),
                    currency=str(row.get("currency", "CNY")),
                    price_type=str(row.get("price_type", "contract")),
                    contract_price=float(row["contract_price"]) if pd.notna(row.get("contract_price")) else None,
                    market_price=float(row["market_price"]) if pd.notna(row.get("market_price")) else None,
                    commodity_index=float(row["commodity_index"]) if pd.notna(row.get("commodity_index")) else None,
                    quantity=int(row.get("quantity", 1)),
                    effective_date=effective_date,
                    notes=str(row["notes"]) if pd.notna(row.get("notes")) else None,
                )
                prices.append(price)
            except Exception as e:
                logger.warning(
                    "price_parse_error",
                    price_id=row.get("price_id"),
                    error=str(e),
                )

        logger.info("prices_loaded", count=len(prices))
        return prices

    def load_quality_inspections(self) -> list[QualityInspection]:
        """Load quality inspection records.

        Returns:
            List of QualityInspection models with validation
        """
        df = self._load_csv("quality_inspections.csv")
        inspections = []

        for _, row in df.iterrows():
            try:
                inspection_date = pd.to_datetime(row["inspection_date"]).date()

                inspection = QualityInspection(
                    inspection_id=str(row["inspection_id"]),
                    supplier_id=str(row["supplier_id"]),
                    product_sku=str(row["product_sku"]),
                    product_name=str(row["product_name"]),
                    inspection_date=inspection_date,
                    batch_quantity=int(row["batch_quantity"]),
                    defect_quantity=int(row["defect_quantity"]),
                    defect_rate=float(row["defect_rate"]),
                    ppm=float(row["ppm"]),
                    grade=str(row["grade"]),
                    has_8d=bool(row.get("has_8d", False)),
                    is_8d_closed=bool(row["is_8d_closed"]) if pd.notna(row.get("is_8d_closed")) else None,
                    is_certified=bool(row.get("is_certified", False)),
                    notes=str(row["notes"]) if pd.notna(row.get("notes")) else None,
                )
                inspections.append(inspection)
            except Exception as e:
                logger.warning(
                    "inspection_parse_error",
                    inspection_id=row.get("inspection_id"),
                    error=str(e),
                )

        logger.info("inspections_loaded", count=len(inspections))
        return inspections

    def load_news_articles(self) -> list[NewsArticle]:
        """Load news articles for sentiment analysis.

        Returns:
            List of NewsArticle models with validation
        """
        df = self._load_csv("news_articles.csv")
        articles = []

        for _, row in df.iterrows():
            try:
                published_date = pd.to_datetime(row["published_date"])

                # Parse keywords_matched
                keywords = []
                if pd.notna(row.get("keywords_matched")):
                    keywords_str = str(row["keywords_matched"])
                    if keywords_str:
                        keywords = [k.strip() for k in keywords_str.split(",") if k.strip()]

                article = NewsArticle(
                    article_id=str(row["article_id"]),
                    supplier_id=str(row["supplier_id"]),
                    supplier_name=str(row["supplier_name"]),
                    title=str(row["title"]),
                    content=str(row["content"]),
                    source=str(row["source"]),
                    published_date=published_date,
                    url=str(row["url"]) if pd.notna(row.get("url")) else None,
                    sentiment_score=float(row["sentiment_score"]) if pd.notna(row.get("sentiment_score")) else None,
                    keywords_matched=keywords,
                )
                articles.append(article)
            except Exception as e:
                logger.warning(
                    "article_parse_error",
                    article_id=row.get("article_id"),
                    error=str(e),
                )

        logger.info("articles_loaded", count=len(articles))
        return articles

    def load_all(self) -> dict[str, list]:
        """Load all data files at once.

        Returns:
            Dictionary with all loaded data
        """
        return {
            "suppliers": self.load_suppliers(),
            "deliveries": self.load_deliveries(),
            "prices": self.load_prices(),
            "quality_inspections": self.load_quality_inspections(),
            "news_articles": self.load_news_articles(),
        }

"""Sentiment Risk Assessment Module.

Evaluates supplier risk based on news sentiment analysis using Chinese NLP.

Business Logic:
- Uses jieba for Chinese text segmentation
- Uses SnowNLP for sentiment scoring
- Risk keywords are pre-defined with severity scores
- News impact decays exponentially over time (half-life: 7 days)
- Recent negative news has higher weight than older news
"""

import math
from datetime import datetime, timedelta
from typing import Optional

import jieba
import structlog
from snownlp import SnowNLP

from src.models.schemas import NewsArticle

logger = structlog.get_logger()


class SentimentRiskCalculator:
    """Calculate sentiment risk score for a supplier.

    This calculator evaluates multiple dimensions of sentiment risk:
    1. News sentiment analysis (positive/neutral/negative)
    2. Risk keyword detection
    3. Time decay of news impact
    4. News volume and recency

    The final score is 0-100, where higher = more risk.
    """

    # Default risk keywords with severity scores
    DEFAULT_KEYWORDS = {
        "破产": 3.0,
        "重组": 2.5,
        "停产": 2.5,
        "火灾": 2.0,
        "环保处罚": 2.0,
        "劳动纠纷": 1.5,
        "制裁": 3.0,
        "出口管制": 2.5,
        "诉讼": 1.5,
        "欺诈": 3.0,
        "延期交付": 1.5,
        "客户投诉": 1.5,
        "人才流失": 1.0,
        "产能不足": 1.5,
        "芯片短缺": 1.5,
        "供应紧张": 1.5,
        "监管趋严": 1.0,
        "成本上涨": 1.0,
    }

    def __init__(
        self,
        keywords: Optional[dict[str, float]] = None,
        half_life_days: int = 7,
        analysis_window_days: int = 90,
        sentiment_mapping: Optional[dict[str, float]] = None,
    ) -> None:
        """Initialize the sentiment risk calculator.

        Args:
            keywords: Risk keywords with severity scores
            half_life_days: Days for news impact to halve
            analysis_window_days: Days to look back for news
            sentiment_mapping: Sentiment score mapping
        """
        self.keywords = keywords or self.DEFAULT_KEYWORDS
        self.half_life_days = half_life_days
        self.analysis_window_days = analysis_window_days
        self.sentiment_mapping = sentiment_mapping or {
            "positive": -0.5,
            "neutral": 0.0,
            "negative_min": 1.0,
            "negative_max": 3.0,
        }

    def _analyze_sentiment(self, text: str) -> tuple[float, str]:
        """Analyze sentiment of Chinese text.

        Args:
            text: Chinese text to analyze

        Returns:
            Tuple of (sentiment_score, category)
            sentiment_score: -1.0 to 1.0 (negative to positive)
            category: "positive", "neutral", or "negative"
        """
        try:
            # Use SnowNLP for sentiment analysis
            s = SnowNLP(text)
            score = s.sentiments  # 0 to 1

            # Convert to -1 to 1 scale
            normalized_score = (score - 0.5) * 2

            # Categorize
            if normalized_score > 0.2:
                category = "positive"
            elif normalized_score < -0.2:
                category = "negative"
            else:
                category = "neutral"

            return normalized_score, category

        except Exception as e:
            logger.warning("sentiment_analysis_error", error=str(e))
            return 0.0, "neutral"

    def _detect_keywords(self, text: str) -> list[tuple[str, float]]:
        """Detect risk keywords in text.

        Args:
            text: Text to search for keywords

        Returns:
            List of (keyword, severity_score) tuples
        """
        # Segment text using jieba
        words = jieba.lcut(text)

        detected = []
        for word in words:
            if word in self.keywords:
                detected.append((word, self.keywords[word]))

        # Also check for multi-word keywords
        for keyword, score in self.keywords.items():
            if keyword in text and keyword not in [d[0] for d in detected]:
                detected.append((keyword, score))

        return detected

    def _calculate_time_decay(self, published_date: datetime, reference_date: Optional[datetime] = None) -> float:
        """Calculate time decay factor for news impact.

        Uses exponential decay with half-life.

        Args:
            published_date: When the news was published
            reference_date: Reference date for calculation

        Returns:
            Decay factor (0 to 1, where 1 = no decay)
        """
        ref_date = reference_date or datetime.now()
        days_old = (ref_date - published_date).days

        # Exponential decay: factor = 2^(-days/half_life)
        decay_factor = math.pow(2, -days_old / self.half_life_days)

        return max(0.01, decay_factor)  # Minimum 1% impact

    def _calculate_article_risk(
        self,
        article: NewsArticle,
        reference_date: Optional[datetime] = None,
    ) -> dict:
        """Calculate risk contribution of a single article.

        Args:
            article: News article to analyze
            reference_date: Reference date for time decay

        Returns:
            Dictionary with article risk metrics
        """
        # Analyze sentiment
        sentiment_score, sentiment_category = self._analyze_sentiment(article.content)

        # Detect keywords
        keywords_detected = self._detect_keywords(article.content)
        keyword_risk = sum(score for _, score in keywords_detected)

        # Calculate time decay
        time_decay = self._calculate_time_decay(article.published_date, reference_date)

        # Calculate article risk score
        # Base risk from sentiment
        if sentiment_category == "negative":
            base_risk = abs(sentiment_score) * 2  # 0-2 scale
        elif sentiment_category == "positive":
            base_risk = sentiment_score * -0.5  # Negative = reduces risk
        else:
            base_risk = 0.0

        # Add keyword risk
        total_risk = (base_risk + keyword_risk) * time_decay

        return {
            "article_id": article.article_id,
            "sentiment_score": sentiment_score,
            "sentiment_category": sentiment_category,
            "keywords_detected": keywords_detected,
            "keyword_risk": keyword_risk,
            "time_decay": time_decay,
            "total_risk": total_risk,
        }

    def calculate_risk(
        self,
        articles: list[NewsArticle],
        reference_date: Optional[datetime] = None,
    ) -> dict:
        """Calculate comprehensive sentiment risk score.

        Analyzes all news articles for a supplier and combines
        sentiment, keywords, and time decay into a single score.

        Args:
            articles: List of news articles for a supplier
            reference_date: Reference date for calculations

        Returns:
            Dictionary with risk score and detailed metrics
        """
        if not articles:
            return {
                "score": 0.0,
                "article_count": 0,
                "negative_count": 0,
                "positive_count": 0,
                "keywords_detected": [],
                "total_keyword_risk": 0.0,
                "details": ["No news data available"],
            }

        # Filter articles within analysis window
        ref_date = reference_date or datetime.now()
        cutoff_date = ref_date - timedelta(days=self.analysis_window_days)
        recent_articles = [a for a in articles if a.published_date >= cutoff_date]

        if not recent_articles:
            return {
                "score": 0.0,
                "article_count": len(articles),
                "negative_count": 0,
                "positive_count": 0,
                "keywords_detected": [],
                "total_keyword_risk": 0.0,
                "details": [f"No recent news (within {self.analysis_window_days} days)"],
            }

        # Analyze each article
        article_risks = []
        all_keywords = []
        negative_count = 0
        positive_count = 0

        for article in recent_articles:
            risk = self._calculate_article_risk(article, ref_date)
            article_risks.append(risk)

            if risk["sentiment_category"] == "negative":
                negative_count += 1
            elif risk["sentiment_category"] == "positive":
                positive_count += 1

            all_keywords.extend(risk["keywords_detected"])

        # Calculate total risk
        total_risk = sum(r["total_risk"] for r in article_risks)

        # Normalize to 0-100 scale
        # Assume max risk = 10 articles with max severity
        max_expected_risk = 10 * 5.0  # 10 articles * max risk per article
        score = min(100, (total_risk / max_expected_risk) * 100)

        # Aggregate keywords
        keyword_summary = {}
        for keyword, severity in all_keywords:
            if keyword not in keyword_summary:
                keyword_summary[keyword] = {"count": 0, "severity": severity}
            keyword_summary[keyword]["count"] += 1

        # Build details
        details = []
        if negative_count > 0:
            details.append(f"{negative_count} negative news articles detected")
        if keyword_summary:
            top_keywords = sorted(keyword_summary.items(), key=lambda x: x[1]["severity"], reverse=True)[:3]
            details.append(f"Top risk keywords: {', '.join(k for k, _ in top_keywords)}")
        if total_risk > 5:
            details.append(f"Total sentiment risk: {total_risk:.1f}")

        return {
            "score": min(100.0, max(0.0, score)),
            "article_count": len(recent_articles),
            "negative_count": negative_count,
            "positive_count": positive_count,
            "keywords_detected": keyword_summary,
            "total_keyword_risk": sum(v["severity"] * v["count"] for v in keyword_summary.values()),
            "total_risk": total_risk,
            "details": details or ["No significant sentiment risks detected"],
        }

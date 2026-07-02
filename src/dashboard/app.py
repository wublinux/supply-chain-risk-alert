"""Streamlit Dashboard Application.

Provides interactive visualization for supply chain risk monitoring.

Pages:
1. Risk Overview - KPI cards, risk distribution, top risks
2. Supplier Profile - 360° supplier view with radar chart
3. Price Analysis - Price trends and anomaly detection
4. Alert Center - Active alerts and notification history
"""

import sys
from pathlib import Path
from typing import Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from src.data.loader import DataLoader
from src.models.schemas import RiskLevel
from src.risk.rules import RuleEngine
from src.risk.scorer import RiskScorer

# Page configuration
st.set_page_config(
    page_title="Supply Chain Risk Alert System",
    page_icon="⚠️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Custom CSS
st.markdown("""
<style>
    .metric-card {
        background-color: #f0f2f6;
        border-radius: 10px;
        padding: 20px;
        text-align: center;
    }
    .metric-value {
        font-size: 36px;
        font-weight: bold;
        color: #1f77b4;
    }
    .metric-label {
        font-size: 14px;
        color: #666;
    }
    .risk-critical { color: #ff4444; }
    .risk-high { color: #ff8800; }
    .risk-medium { color: #ffcc00; }
    .risk-low { color: #44cc44; }
</style>
""", unsafe_allow_html=True)


@st.cache_data(ttl=300)
def load_data():
    """Load and cache all data."""
    loader = DataLoader()
    data = loader.load_all()

    # Calculate risk scores
    scorer = RiskScorer()

    # Group data by supplier
    deliveries_by_supplier = {}
    for d in data["deliveries"]:
        if d.supplier_id not in deliveries_by_supplier:
            deliveries_by_supplier[d.supplier_id] = []
        deliveries_by_supplier[d.supplier_id].append(d)

    prices_by_supplier = {}
    for p in data["prices"]:
        if p.supplier_id not in prices_by_supplier:
            prices_by_supplier[p.supplier_id] = []
        prices_by_supplier[p.supplier_id].append(p)

    inspections_by_supplier = {}
    for i in data["quality_inspections"]:
        if i.supplier_id not in inspections_by_supplier:
            inspections_by_supplier[i.supplier_id] = []
        inspections_by_supplier[i.supplier_id].append(i)

    articles_by_supplier = {}
    for a in data["news_articles"]:
        if a.supplier_id not in articles_by_supplier:
            articles_by_supplier[a.supplier_id] = []
        articles_by_supplier[a.supplier_id].append(a)

    risk_scores = scorer.calculate_all_suppliers(
        suppliers=data["suppliers"],
        deliveries_by_supplier=deliveries_by_supplier,
        prices_by_supplier=prices_by_supplier,
        inspections_by_supplier=inspections_by_supplier,
        articles_by_supplier=articles_by_supplier,
    )

    # Generate alerts
    engine = RuleEngine()
    alerts = engine.evaluate_all_suppliers(risk_scores)

    return {
        "suppliers": data["suppliers"],
        "deliveries": data["deliveries"],
        "prices": data["prices"],
        "inspections": data["quality_inspections"],
        "articles": data["news_articles"],
        "risk_scores": risk_scores,
        "alerts": alerts,
    }


def render_risk_badge(risk_level: str) -> str:
    """Render risk level as colored badge."""
    colors = {
        "critical": "🔴",
        "high": "🟠",
        "medium": "🟡",
        "low": "🟢",
    }
    return f"{colors.get(risk_level, '⚪')} {risk_level.upper()}"


def page_risk_overview(data: dict):
    """Risk Overview page."""
    st.title("📊 Risk Overview Dashboard")

    risk_scores = data["risk_scores"]
    alerts = data["alerts"]

    # KPI Cards
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label="Total Suppliers",
            value=len(data["suppliers"]),
        )

    with col2:
        high_risk_count = sum(
            1 for s in risk_scores
            if s.risk_level in [RiskLevel.CRITICAL, RiskLevel.HIGH]
        )
        st.metric(
            label="High Risk Suppliers",
            value=high_risk_count,
            delta=f"{high_risk_count/len(risk_scores)*100:.1f}%" if risk_scores else "0%",
        )

    with col3:
        critical_alerts = sum(1 for a in alerts if a["severity"] == "critical")
        st.metric(
            label="Critical Alerts",
            value=critical_alerts,
            delta="Immediate action needed" if critical_alerts > 0 else None,
            delta_color="inverse" if critical_alerts > 0 else "off",
        )

    with col4:
        avg_score = sum(s.total_score for s in risk_scores) / len(risk_scores) if risk_scores else 0
        st.metric(
            label="Avg Risk Score",
            value=f"{avg_score:.1f}",
        )

    st.divider()

    # Risk Distribution Chart
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("Risk Distribution")

        risk_counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
        for s in risk_scores:
            risk_counts[s.risk_level.value.capitalize()] += 1

        fig = px.pie(
            values=list(risk_counts.values()),
            names=list(risk_counts.keys()),
            color=list(risk_counts.keys()),
            color_discrete_map={
                "Critical": "#ff4444",
                "High": "#ff8800",
                "Medium": "#ffcc00",
                "Low": "#44cc44",
            },
            hole=0.4,
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.subheader("Kraljic Matrix")

        # Create Kraljic matrix scatter plot
        matrix_data = []
        for s in risk_scores:
            supplier = next(
                (sup for sup in data["suppliers"] if sup.supplier_id == s.supplier_id),
                None,
            )
            if supplier:
                matrix_data.append({
                    "Supplier": s.supplier_name,
                    "Category": s.kraljic_category.value.capitalize(),
                    "Risk Score": s.total_score,
                    "Annual Spend": supplier.annual_spend / 1000000,  # Convert to millions
                })

        df_matrix = pd.DataFrame(matrix_data)

        fig = px.scatter(
            df_matrix,
            x="Annual Spend",
            y="Risk Score",
            color="Category",
            size="Annual Spend",
            hover_name="Supplier",
            color_discrete_map={
                "Strategic": "#ff4444",
                "Bottleneck": "#ff8800",
                "Leverage": "#4488ff",
                "Non_critical": "#44cc44",
            },
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)

    st.divider()

    # Top Risk Suppliers Table
    st.subheader("🚨 Top Risk Suppliers")

    top_risks_data = []
    for s in risk_scores[:10]:
        supplier = next(
            (sup for sup in data["suppliers"] if sup.supplier_id == s.supplier_id),
            None,
        )
        top_risks_data.append({
            "Supplier": s.supplier_name,
            "Risk Level": render_risk_badge(s.risk_level.value),
            "Score": f"{s.total_score:.1f}",
            "Delivery": f"{s.dimensions['delivery'].score:.1f}",
            "Price": f"{s.dimensions['price'].score:.1f}",
            "Quality": f"{s.dimensions['quality'].score:.1f}",
            "Sentiment": f"{s.dimensions['sentiment'].score:.1f}",
            "Category": s.kraljic_category.value.capitalize(),
            "Sole Source": "⚠️ Yes" if s.is_sole_source else "No",
        })

    df_top_risks = pd.DataFrame(top_risks_data)
    st.dataframe(df_top_risks, use_container_width=True, hide_index=True)


def page_supplier_profile(data: dict):
    """Supplier Profile page."""
    st.title("👤 Supplier Profile")

    # Supplier selector
    supplier_names = {s.name: s.supplier_id for s in data["suppliers"]}
    selected_name = st.selectbox("Select Supplier", list(supplier_names.keys()))

    if not selected_name:
        return

    supplier_id = supplier_names[selected_name]
    supplier = next(s for s in data["suppliers"] if s.supplier_id == supplier_id)
    risk_score = next(
        (r for r in data["risk_scores"] if r.supplier_id == supplier_id),
        None,
    )

    if not risk_score:
        st.warning("No risk data available for this supplier")
        return

    # Supplier info card
    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown(f"### {supplier.name}")
        st.markdown(f"**Category:** {supplier.kraljic_category.value.capitalize()}")
        st.markdown(f"**Region:** {supplier.region}, {supplier.country}")

    with col2:
        st.markdown(f"**Annual Spend:** ¥{supplier.annual_spend:,.0f}")
        st.markdown(f"**Lead Time:** {supplier.lead_time_days} days")
        st.markdown(f"**Sole Source:** {'⚠️ Yes' if supplier.is_sole_source else 'No'}")

    with col3:
        st.markdown(f"### Risk Score: {risk_score.total_score:.1f}")
        st.markdown(f"**Risk Level:** {render_risk_badge(risk_score.risk_level.value)}")
        if risk_score.contract_expiring:
            st.warning("⚠️ Contract expiring soon!")

    st.divider()

    # Radar Chart
    st.subheader("Risk Dimension Analysis")

    dimensions = list(risk_score.dimensions.keys())
    scores = [risk_score.dimensions[d].score for d in dimensions]

    fig = go.Figure(data=go.Scatterpolar(
        r=scores,
        theta=[d.capitalize() for d in dimensions],
        fill='toself',
        name=supplier.name,
    ))

    fig.update_layout(
        polar=dict(
            radial=dict(
                visible=True,
                range=[0, 100]
            )),
        showlegend=False,
        height=400,
    )

    col1, col2 = st.columns([1, 1])

    with col1:
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        st.markdown("#### Dimension Details")
        for dim_name, dim_score in risk_score.dimensions.items():
            with st.expander(f"{dim_name.capitalize()} - {dim_score.score:.1f}"):
                st.markdown(f"**Weight:** {dim_score.weight*100:.0f}%")
                st.markdown(f"**Weighted Score:** {dim_score.weighted_score:.1f}")
                st.markdown("**Factors:**")
                for key, value in dim_score.factors.items():
                    st.markdown(f"- {key}: {value}")
                st.markdown("**Details:**")
                for detail in dim_score.details:
                    st.markdown(f"- {detail}")

    st.divider()

    # Alerts and Recommendations
    col1, col2 = st.columns(2)

    with col1:
        st.subheader("🚨 Active Alerts")
        if risk_score.alerts:
            for alert in risk_score.alerts:
                st.warning(alert)
        else:
            st.success("No active alerts")

    with col2:
        st.subheader("💡 Recommendations")
        if risk_score.recommendations:
            for rec in risk_score.recommendations:
                st.info(rec)
        else:
            st.success("No recommendations at this time")


def page_price_analysis(data: dict):
    """Price Analysis page."""
    st.title("💰 Price Analysis")

    # Supplier selector
    supplier_names = {s.name: s.supplier_id for s in data["suppliers"]}
    selected_name = st.selectbox("Select Supplier", list(supplier_names.keys()))

    if not selected_name:
        return

    supplier_id = supplier_names[selected_name]
    prices = [p for p in data["prices"] if p.supplier_id == supplier_id]

    if not prices:
        st.warning("No price data available for this supplier")
        return

    # Create price DataFrame
    df_prices = pd.DataFrame([{
        "Date": p.effective_date,
        "Unit Price": p.unit_price,
        "Product": p.product_name,
        "Type": p.price_type,
        "Contract Price": p.contract_price,
        "Market Price": p.market_price,
    } for p in prices])

    # Price Trend Chart
    st.subheader("Price Trends")

    fig = px.line(
        df_prices,
        x="Date",
        y="Unit Price",
        color="Product",
        title=f"Price Trend - {selected_name}",
        markers=True,
    )

    # Add contract price line if available
    if df_prices["Contract Price"].notna().any():
        fig.add_scatter(
            x=df_prices["Date"],
            y=df_prices["Contract Price"],
            mode="lines",
            name="Contract Price",
            line=dict(dash="dash", color="gray"),
        )

    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

    # Price Metrics
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            label="Current Price",
            value=f"¥{prices[-1].unit_price:,.2f}",
        )

    with col2:
        if len(prices) >= 2:
            price_change = ((prices[-1].unit_price - prices[0].unit_price) / prices[0].unit_price) * 100
            st.metric(
                label="Total Change",
                value=f"{price_change:+.1f}%",
                delta=f"{price_change:+.1f}%",
            )

    with col3:
        price_values = [p.unit_price for p in prices]
        volatility = pd.Series(price_values).pct_change().std() * 100
        st.metric(
            label="Volatility",
            value=f"{volatility:.1f}%",
        )

    with col4:
        contract_prices = [p for p in prices if p.contract_price and p.market_price]
        if contract_prices:
            max_deviation = max(
                abs(p.market_price - p.contract_price) / p.contract_price * 100
                for p in contract_prices
            )
            st.metric(
                label="Max Contract Deviation",
                value=f"{max_deviation:.1f}%",
            )

    st.divider()

    # Contract vs Market Analysis
    if contract_prices:
        st.subheader("Contract vs Market Price")

        df_contract = pd.DataFrame([{
            "Date": p.effective_date,
            "Contract": p.contract_price,
            "Market": p.market_price,
            "Deviation": abs(p.market_price - p.contract_price) / p.contract_price * 100,
        } for p in contract_prices])

        fig = make_subplots(specs=[[{"secondary_y": True}]])

        fig.add_trace(
            go.Scatter(x=df_contract["Date"], y=df_contract["Contract"], name="Contract Price"),
            secondary_y=False,
        )

        fig.add_trace(
            go.Scatter(x=df_contract["Date"], y=df_contract["Market"], name="Market Price"),
            secondary_y=False,
        )

        fig.add_trace(
            go.Bar(x=df_contract["Date"], y=df_contract["Deviation"], name="Deviation %", opacity=0.3),
            secondary_y=True,
        )

        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)


def page_alert_center(data: dict):
    """Alert Center page."""
    st.title("🔔 Alert Center")

    alerts = data["alerts"]

    if not alerts:
        st.success("🎉 No active alerts!")
        return

    # Alert Summary
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        critical_count = sum(1 for a in alerts if a["severity"] == "critical")
        st.metric("Critical", critical_count)

    with col2:
        high_count = sum(1 for a in alerts if a["severity"] == "high")
        st.metric("High", high_count)

    with col3:
        medium_count = sum(1 for a in alerts if a["severity"] == "medium")
        st.metric("Medium", medium_count)

    with col4:
        st.metric("Total Alerts", len(alerts))

    st.divider()

    # Filters
    col1, col2 = st.columns(2)

    with col1:
        severity_filter = st.multiselect(
            "Filter by Severity",
            ["critical", "high", "medium", "low"],
            default=["critical", "high"],
        )

    with col2:
        supplier_filter = st.selectbox(
            "Filter by Supplier",
            ["All"] + list(set(a["supplier_name"] for a in alerts)),
        )

    # Apply filters
    filtered_alerts = alerts
    if severity_filter:
        filtered_alerts = [a for a in filtered_alerts if a["severity"] in severity_filter]
    if supplier_filter != "All":
        filtered_alerts = [a for a in filtered_alerts if a["supplier_name"] == supplier_filter]

    # Alert List
    st.subheader(f"Alerts ({len(filtered_alerts)})")

    for alert in filtered_alerts:
        severity_icon = {
            "critical": "🔴",
            "high": "🟠",
            "medium": "🟡",
            "low": "🟢",
        }.get(alert["severity"], "⚪")

        with st.expander(f"{severity_icon} {alert['rule_name']} - {alert['supplier_name']}"):
            st.markdown(f"**Supplier:** {alert['supplier_name']}")
            st.markdown(f"**Risk Score:** {alert['risk_score']:.1f}")
            st.markdown(f"**Description:** {alert['description']}")
            st.markdown(f"**Triggered:** {alert['triggered_at']}")
            st.markdown(f"**Channels:** {', '.join(alert['notification_channels'])}")


def main():
    """Main dashboard application."""
    # Load data
    data = load_data()

    # Sidebar navigation
    st.sidebar.title("Navigation")
    page = st.sidebar.radio(
        "Go to",
        ["Risk Overview", "Supplier Profile", "Price Analysis", "Alert Center"],
    )

    # Render selected page
    if page == "Risk Overview":
        page_risk_overview(data)
    elif page == "Supplier Profile":
        page_supplier_profile(data)
    elif page == "Price Analysis":
        page_price_analysis(data)
    elif page == "Alert Center":
        page_alert_center(data)

    # Sidebar info
    st.sidebar.divider()
    st.sidebar.markdown("### About")
    st.sidebar.markdown(
        "Supply Chain Risk Alert System v1.0.0\n\n"
        "Multi-dimensional supplier risk intelligence covering "
        "delivery, price, quality, and sentiment risks."
    )


if __name__ == "__main__":
    main()

"""Clean e-commerce datasets, compute RFM & cohort churn KPIs, run SQL queries, and export Excel/CSV reports."""

from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd


REFERENCE_DATE = pd.Timestamp("2026-01-01")
CHURN_THRESHOLD_DAYS = 90


def clean_customers(df: pd.DataFrame) -> pd.DataFrame:
    """Deduplicate customers, standardize strings, and impute missing regions."""
    cleaned = df.drop_duplicates(subset=["customer_id"]).copy()
    cleaned["signup_date"] = pd.to_datetime(cleaned["signup_date"], errors="coerce")
    cleaned["region"] = cleaned["region"].fillna("Unknown").str.strip()
    cleaned["acquisition_channel"] = cleaned["acquisition_channel"].fillna("Other").str.strip()
    return cleaned.dropna(subset=["customer_id", "signup_date"]).reset_index(drop=True)


def clean_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Remove duplicate/invalid orders, impute missing discounts, and compute net revenue."""
    cleaned = df.drop_duplicates(subset=["order_id"]).copy()
    cleaned["order_date"] = pd.to_datetime(cleaned["order_date"], errors="coerce")
    cleaned = cleaned[(cleaned["unit_price"] > 0) & (cleaned["quantity"] > 0)].copy()
    cleaned["discount_pct"] = cleaned["discount_pct"].fillna(0.0).clip(0, 80)
    cleaned["gross_revenue"] = (cleaned["unit_price"] * cleaned["quantity"]).round(2)
    cleaned["net_revenue"] = (
        cleaned["gross_revenue"] * (1.0 - cleaned["discount_pct"] / 100.0)
    ).round(2)
    return cleaned.dropna(subset=["order_id", "customer_id", "order_date"]).reset_index(drop=True)


def compute_rfm(customers: pd.DataFrame, delivered_orders: pd.DataFrame) -> pd.DataFrame:
    """Compute Recency, Frequency, Monetary metrics, churn flag, and RFM segments."""
    rfm = (
        delivered_orders.groupby("customer_id", as_index=False)
        .agg(
            last_order_date=("order_date", "max"),
            first_order_date=("order_date", "min"),
            frequency=("order_id", "nunique"),
            monetary=("net_revenue", "sum"),
        )
    )
    rfm = customers[["customer_id", "signup_date", "region", "acquisition_channel"]].merge(
        rfm, on="customer_id", how="left"
    )
    rfm["frequency"] = rfm["frequency"].fillna(0).astype(int)
    rfm["monetary"] = rfm["monetary"].fillna(0.0).round(2)
    rfm["recency_days"] = np.where(
        rfm["last_order_date"].notna(),
        (REFERENCE_DATE - rfm["last_order_date"]).dt.days,
        (REFERENCE_DATE - rfm["signup_date"]).dt.days,
    ).astype(int)
    rfm["is_churned"] = (rfm["recency_days"] > CHURN_THRESHOLD_DAYS).astype(int)

    # Quantile-based R, F, M scores (1..5)
    active = rfm[rfm["frequency"] > 0].copy()
    active["r_score"] = pd.qcut(active["recency_days"].rank(method="first"), 5, labels=[5, 4, 3, 2, 1]).astype(int)
    active["f_score"] = pd.qcut(active["frequency"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    active["m_score"] = pd.qcut(active["monetary"].rank(method="first"), 5, labels=[1, 2, 3, 4, 5]).astype(int)
    active["rfm_score"] = active["r_score"] + active["f_score"] + active["m_score"]

    def label_segment(row: pd.Series) -> str:
        if row["r_score"] >= 4 and row["f_score"] >= 4:
            return "Champions"
        if row["r_score"] >= 3 and row["f_score"] >= 3:
            return "Loyal Customers"
        if row["r_score"] >= 4 and row["f_score"] <= 2:
            return "Potential Loyalists"
        if row["r_score"] <= 2 and row["f_score"] >= 3:
            return "At Risk"
        return "Hibernating"

    active["segment"] = active.apply(label_segment, axis=1)
    rfm = rfm.merge(
        active[["customer_id", "r_score", "f_score", "m_score", "rfm_score", "segment"]],
        on="customer_id",
        how="left",
    )
    rfm["segment"] = rfm["segment"].fillna("No Purchase")
    return rfm


def compute_cohort_retention(delivered_orders: pd.DataFrame) -> pd.DataFrame:
    """Build monthly cohort retention percentages (cohort_month x months_since_first)."""
    df = delivered_orders.copy()
    df["order_month"] = df["order_date"].dt.to_period("M")
    df["cohort_month"] = df.groupby("customer_id")["order_month"].transform("min")
    df["cohort_index"] = (df["order_month"] - df["cohort_month"]).apply(lambda p: p.n)

    cohort_counts = (
        df.groupby(["cohort_month", "cohort_index"])["customer_id"]
        .nunique()
        .unstack(fill_value=0)
    )
    cohort_sizes = cohort_counts[0]
    retention = cohort_counts.divide(cohort_sizes, axis=0).mul(100).round(2)
    retention.index = retention.index.astype(str)
    return retention


def run_sql_analytics(customers: pd.DataFrame, orders: pd.DataFrame, db_path: Path) -> dict[str, pd.DataFrame]:
    """Load cleaned tables into SQLite and execute analytical SQL queries."""
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    try:
        cust_sql = customers.copy()
        cust_sql["signup_date"] = cust_sql["signup_date"].dt.strftime("%Y-%m-%d")
        ord_sql = orders.copy()
        ord_sql["order_date"] = ord_sql["order_date"].dt.strftime("%Y-%m-%d")

        cust_sql.to_sql("customers", conn, index=False, if_exists="replace")
        ord_sql.to_sql("orders", conn, index=False, if_exists="replace")

        category_kpi = pd.read_sql_query(
            """
            SELECT
                category,
                COUNT(DISTINCT order_id) AS total_orders,
                COUNT(DISTINCT customer_id) AS unique_customers,
                ROUND(SUM(net_revenue), 2) AS total_net_revenue,
                ROUND(AVG(net_revenue), 2) AS avg_order_value,
                ROUND(AVG(discount_pct), 2) AS avg_discount_pct
            FROM orders
            WHERE order_status = 'Delivered'
            GROUP BY category
            ORDER BY total_net_revenue DESC;
            """,
            conn,
        )

        regional_kpi = pd.read_sql_query(
            """
            SELECT
                c.region,
                COUNT(DISTINCT c.customer_id) AS total_customers,
                COUNT(DISTINCT o.order_id) AS delivered_orders,
                ROUND(COALESCE(SUM(o.net_revenue), 0), 2) AS net_revenue
            FROM customers c
            LEFT JOIN orders o
                ON c.customer_id = o.customer_id AND o.order_status = 'Delivered'
            GROUP BY c.region
            ORDER BY net_revenue DESC;
            """,
            conn,
        )
    finally:
        conn.close()

    return {"category_kpi": category_kpi, "regional_kpi": regional_kpi}


def run_pipeline() -> dict[str, object]:
    """Execute end-to-end ETL, SQL analytics, RFM, Cohort Retention, and Excel export."""
    base_dir = Path(__file__).resolve().parent.parent
    raw_dir = base_dir / "data" / "raw"
    proc_dir = base_dir / "data" / "processed"
    reports_dir = base_dir / "reports"
    proc_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)

    customers_raw = pd.read_csv(raw_dir / "customers_raw.csv")
    orders_raw = pd.read_csv(raw_dir / "orders_raw.csv")

    customers = clean_customers(customers_raw)
    orders = clean_orders(orders_raw)
    delivered = orders[orders["order_status"] == "Delivered"].copy()

    rfm = compute_rfm(customers, delivered)
    cohort = compute_cohort_retention(delivered)
    sql_results = run_sql_analytics(customers, orders, proc_dir / "ecommerce_analytics.db")

    segment_summary = (
        rfm.groupby("segment", as_index=False)
        .agg(
            customer_count=("customer_id", "count"),
            avg_recency_days=("recency_days", "mean"),
            avg_frequency=("frequency", "mean"),
            total_revenue=("monetary", "sum"),
            churn_rate_pct=("is_churned", lambda s: round(s.mean() * 100, 2)),
        )
        .sort_values("total_revenue", ascending=False)
    )
    segment_summary["avg_recency_days"] = segment_summary["avg_recency_days"].round(1)
    segment_summary["avg_frequency"] = segment_summary["avg_frequency"].round(2)
    segment_summary["total_revenue"] = segment_summary["total_revenue"].round(2)

    # Save Power BI ready processed tables
    customers.to_csv(proc_dir / "dim_customers.csv", index=False)
    orders.to_csv(proc_dir / "fact_orders.csv", index=False)
    rfm.to_csv(proc_dir / "customer_rfm_churn.csv", index=False)
    cohort.to_csv(proc_dir / "cohort_retention.csv")
    segment_summary.to_csv(proc_dir / "segment_summary.csv", index=False)

    # Export multi-sheet Excel KPI report
    excel_path = reports_dir / "ecommerce_churn_report.xlsx"
    overall_kpis = pd.DataFrame([
        {"metric": "Total Customers", "value": len(customers)},
        {"metric": "Delivered Orders", "value": len(delivered)},
        {"metric": "Total Net Revenue", "value": round(float(delivered["net_revenue"].sum()), 2)},
        {"metric": "Average Order Value (AOV)", "value": round(float(delivered["net_revenue"].mean()), 2)},
        {"metric": "Overall Churn Rate (%)", "value": round(float(rfm["is_churned"].mean() * 100), 2)},
        {"metric": "At-Risk Revenue (Churned)", "value": round(float(rfm.loc[rfm["is_churned"] == 1, "monetary"].sum()), 2)},
    ])

    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        overall_kpis.to_excel(writer, sheet_name="Executive_KPIs", index=False)
        segment_summary.to_excel(writer, sheet_name="RFM_Segments", index=False)
        sql_results["category_kpi"].to_excel(writer, sheet_name="Category_Performance", index=False)
        sql_results["regional_kpi"].to_excel(writer, sheet_name="Regional_Performance", index=False)
        cohort.iloc[:12, :12].to_excel(writer, sheet_name="Cohort_Retention")

    return {
        "customers_clean": len(customers),
        "orders_clean": len(orders),
        "delivered_orders": len(delivered),
        "churn_rate_pct": round(float(rfm["is_churned"].mean() * 100), 2),
        "excel_path": excel_path,
    }


if __name__ == "__main__":
    summary = run_pipeline()
    print("E-Commerce Churn & Retention Pipeline Complete:")
    for k, v in summary.items():
        print(f"  {k}: {v}")

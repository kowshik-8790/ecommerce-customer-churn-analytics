# E-Commerce Customer Churn & Retention Analytics

End-to-end **Data Analytics & Business Intelligence** project analyzing customer purchasing behavior, cohort retention, RFM (Recency, Frequency, Monetary) segmentation, and churn risk across e-commerce transactions.

## Tech Stack
- **Programming & Data Processing:** Python, Pandas, NumPy
- **Databases & Querying:** MySQL / SQLite, SQL (CTEs, Window Functions, Cohort Queries)
- **Reporting & Visualization:** Power BI (DAX Measures & Star Schema), Microsoft Excel (`openpyxl`), VS Code

## Project Structure
```
ecommerce-customer-churn-analytics/
├── data/
│   ├── raw/                  # Raw customer & transaction CSVs (with realistic anomalies)
│   └── processed/            # Cleaned datasets & analytical exports for Power BI
├── sql/
│   └── schema_and_queries.sql
├── powerbi/
│   └── dax_measures.md       # Power BI Star Schema & DAX KPI formulas
├── reports/
│   └── ecommerce_churn_report.xlsx
├── src/
│   ├── generate_data.py      # Reproducible dataset generator
│   └── etl_and_analysis.py   # Data cleaning, SQL execution, RFM/Cohort & Excel export
├── tests/
│   └── test_pipeline.py      # Automated pipeline & KPI validation tests
└── requirements.txt
```

## Key KPIs & Analytics Implemented
- **Customer Churn Rate & At-Risk Revenue:** Identifies inactive cohorts (> 90 days since last order) and quantifies revenue exposure.
- **RFM Customer Segmentation:** Classifies customers into *Champions*, *Loyal Customers*, *Potential Loyalists*, *At Risk*, and *Hibernating*.
- **Monthly Cohort Retention Matrix:** Tracks repeat purchase retention across signup months.
- **Category & Payment Method Profitability:** Evaluates Average Order Value (AOV), Net Revenue, and Discount Impact.

## How to Run
```bash
pip install -r requirements.txt
python src/generate_data.py
python src/etl_and_analysis.py
python -m unittest discover -s tests -v
```

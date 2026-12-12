"""Generate reproducible raw e-commerce customers and transactions datasets."""

from pathlib import Path
import numpy as np
import pandas as pd


def generate_datasets(seed: int = 42, n_customers: int = 1500, n_orders: int = 7500) -> tuple[Path, Path]:
    """Create raw customer and order CSV files with realistic data-quality noise."""
    rng = np.random.default_rng(seed)
    base_dir = Path(__file__).resolve().parent.parent
    raw_dir = base_dir / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    regions = ["South", "West", "North", "East"]
    channels = ["Organic Search", "Social Media", "Email Campaign", "Paid Ads", "Referral"]
    categories = ["Electronics", "Fashion", "Home & Kitchen", "Beauty", "Sports"]
    payments = ["UPI", "Credit Card", "Debit Card", "Net Banking", "Cash on Delivery"]

    signup_dates = pd.to_datetime("2024-01-01") + pd.to_timedelta(
        rng.integers(0, 540, size=n_customers), unit="D"
    )
    customers = pd.DataFrame({
        "customer_id": [f"CUST-{1000 + i}" for i in range(n_customers)],
        "signup_date": signup_dates.strftime("%Y-%m-%d"),
        "region": rng.choice(regions, size=n_customers, p=[0.32, 0.28, 0.24, 0.16]),
        "acquisition_channel": rng.choice(channels, size=n_customers),
        "age_group": rng.choice(["18-24", "25-34", "35-44", "45+"], size=n_customers, p=[0.22, 0.42, 0.24, 0.12]),
    })

    # Introduce realistic missing region values and duplicate rows
    missing_idx = rng.choice(n_customers, size=25, replace=False)
    customers.loc[missing_idx, "region"] = np.nan
    customers = pd.concat([customers, customers.iloc[:12]], ignore_index=True)

    ref_end = pd.Timestamp("2025-12-31")
    cust_ids = customers["customer_id"].iloc[:n_customers].values
    chosen_custs = rng.choice(cust_ids, size=n_orders)
    cust_signup_map = dict(zip(cust_ids, signup_dates))

    order_dates = []
    for cid in chosen_custs:
        start = cust_signup_map[cid]
        max_days = max(1, (ref_end - start).days)
        # Skew some customers to stop ordering early (churn behavior)
        if hash(cid) % 4 == 0:
            max_days = max(1, min(max_days, 180))
        order_dates.append(start + pd.Timedelta(days=int(rng.integers(0, max_days))))

    categories_picked = rng.choice(categories, size=n_orders, p=[0.28, 0.26, 0.22, 0.14, 0.10])
    base_prices = {
        "Electronics": 4200,
        "Fashion": 1450,
        "Home & Kitchen": 1950,
        "Beauty": 850,
        "Sports": 1650,
    }
    gross_amount = np.array([
        round(base_prices[c] * rng.uniform(0.55, 2.2), 2) for c in categories_picked
    ])
    discount_pct = rng.choice([0, 5, 10, 15, 20], size=n_orders, p=[0.35, 0.25, 0.20, 0.12, 0.08])
    quantity = rng.integers(1, 5, size=n_orders)
    order_status = rng.choice(["Delivered", "Returned", "Cancelled"], size=n_orders, p=[0.86, 0.08, 0.06])

    orders = pd.DataFrame({
        "order_id": [f"ORD-{100000 + i}" for i in range(n_orders)],
        "customer_id": chosen_custs,
        "order_date": pd.Series(order_dates).dt.strftime("%Y-%m-%d"),
        "category": categories_picked,
        "quantity": quantity,
        "unit_price": gross_amount,
        "discount_pct": discount_pct,
        "payment_method": rng.choice(payments, size=n_orders),
        "order_status": order_status,
    })

    # Inject realistic anomalies: negative prices, null discounts, and duplicate order IDs
    orders.loc[rng.choice(n_orders, size=15, replace=False), "unit_price"] = -199.0
    orders.loc[rng.choice(n_orders, size=20, replace=False), "discount_pct"] = np.nan
    orders = pd.concat([orders, orders.iloc[:18]], ignore_index=True)

    cust_path = raw_dir / "customers_raw.csv"
    orders_path = raw_dir / "orders_raw.csv"
    customers.to_csv(cust_path, index=False)
    orders.to_csv(orders_path, index=False)
    return cust_path, orders_path


if __name__ == "__main__":
    c_path, o_path = generate_datasets()
    print(f"Generated raw datasets:\n  - {c_path}\n  - {o_path}")

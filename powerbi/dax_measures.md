# Power BI Star Schema & DAX Measures

## Data Model (Star Schema)
- **Fact Table:** `fact_orders` (`order_id`, `customer_id`, `order_date`, `category`, `net_revenue`, `order_status`)
- **Dimension Table:** `dim_customers` (`customer_id`, `signup_date`, `region`, `acquisition_channel`, `age_group`)
- **Analytics Table:** `customer_rfm_churn` (`customer_id`, `recency_days`, `frequency`, `monetary`, `segment`, `is_churned`)

## Core DAX KPIs
```dax
Total Net Revenue =
CALCULATE(
    SUM(fact_orders[net_revenue]),
    fact_orders[order_status] = "Delivered"
)

Average Order Value =
DIVIDE(
    [Total Net Revenue],
    CALCULATE(DISTINCTCOUNT(fact_orders[order_id]), fact_orders[order_status] = "Delivered"),
    0
)

Customer Churn Rate % =
DIVIDE(
    CALCULATE(COUNTROWS(customer_rfm_churn), customer_rfm_churn[is_churned] = 1),
    COUNTROWS(customer_rfm_churn),
    0
) * 100

At-Risk Revenue =
CALCULATE(
    SUM(customer_rfm_churn[monetary]),
    customer_rfm_churn[is_churned] = 1
)
```

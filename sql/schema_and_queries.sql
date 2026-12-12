-- Schema & Analytical SQL Queries (MySQL / SQLite Compatible)

CREATE TABLE IF NOT EXISTS customers (
    customer_id VARCHAR(20) PRIMARY KEY,
    signup_date DATE NOT NULL,
    region VARCHAR(30) NOT NULL,
    acquisition_channel VARCHAR(50) NOT NULL,
    age_group VARCHAR(20) NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id VARCHAR(25) PRIMARY KEY,
    customer_id VARCHAR(20) NOT NULL,
    order_date DATE NOT NULL,
    category VARCHAR(50) NOT NULL,
    quantity INT NOT NULL,
    unit_price DECIMAL(10, 2) NOT NULL,
    discount_pct DECIMAL(5, 2) NOT NULL,
    payment_method VARCHAR(30) NOT NULL,
    order_status VARCHAR(20) NOT NULL,
    gross_revenue DECIMAL(12, 2) NOT NULL,
    net_revenue DECIMAL(12, 2) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

-- 1. Monthly Revenue & Repeat Customer Rate
WITH monthly_orders AS (
    SELECT
        SUBSTR(order_date, 1, 7) AS order_month,
        customer_id,
        order_id,
        net_revenue
    FROM orders
    WHERE order_status = 'Delivered'
)
SELECT
    order_month,
    COUNT(DISTINCT order_id) AS total_orders,
    COUNT(DISTINCT customer_id) AS active_customers,
    ROUND(SUM(net_revenue), 2) AS net_revenue,
    ROUND(AVG(net_revenue), 2) AS avg_order_value
FROM monthly_orders
GROUP BY order_month
ORDER BY order_month;

-- 2. Top Acquisition Channels by Customer Lifetime Value (CLV)
SELECT
    c.acquisition_channel,
    COUNT(DISTINCT c.customer_id) AS customers_acquired,
    ROUND(SUM(o.net_revenue), 2) AS total_revenue,
    ROUND(SUM(o.net_revenue) / COUNT(DISTINCT c.customer_id), 2) AS avg_clv
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
WHERE o.order_status = 'Delivered'
GROUP BY c.acquisition_channel
ORDER BY avg_clv DESC;

-- 3. High-Value At-Risk Customers (No purchase in > 90 days)
WITH customer_activity AS (
    SELECT
        customer_id,
        MAX(order_date) AS last_order_date,
        COUNT(DISTINCT order_id) AS total_orders,
        ROUND(SUM(net_revenue), 2) AS lifetime_spend
    FROM orders
    WHERE order_status = 'Delivered'
    GROUP BY customer_id
)
SELECT
    customer_id,
    last_order_date,
    total_orders,
    lifetime_spend
FROM customer_activity
WHERE last_order_date < '2025-10-03'
  AND total_orders >= 3
ORDER BY lifetime_spend DESC
LIMIT 25;

-- Sprocket Central: analysis queries (SQLite; notes for SQL Server / PostgreSQL at the bottom)
-- Tables: FactSales, DimCustomer, DimProduct, DimDate, Shortlist, Excluded
-- "Approved" means FactSales.is_approved = 1. Missing-product orders have product_key 0 and NULL profit.

-- Q1: Headline numbers and cancel rate
SELECT COUNT(*) AS total_orders,
       SUM(is_approved) AS approved_orders,
       COUNT(*) - SUM(is_approved) AS cancelled_orders,
       ROUND(100.0 * (COUNT(*) - SUM(is_approved)) / COUNT(*), 2) AS cancel_rate_pct,
       ROUND(SUM(CASE WHEN is_approved = 1 THEN profit END), 2) AS approved_profit
FROM FactSales;

-- Q2: Orders and profit by month (is demand seasonal?)
SELECT d.year_month,
       COUNT(*) AS approved_orders,
       ROUND(SUM(f.profit), 0) AS profit,
       ROUND(AVG(f.profit), 1) AS avg_profit_per_order
FROM FactSales f
JOIN DimDate d ON d.date_key = f.date_key
WHERE f.is_approved = 1
GROUP BY d.year_month
ORDER BY d.year_month;

-- Q3: Profit by brand, with each brand's share of total profit
SELECT p.brand,
       COUNT(*) AS approved_orders,
       ROUND(SUM(f.profit), 0) AS profit,
       ROUND(100.0 * SUM(f.profit) / SUM(SUM(f.profit)) OVER (), 1) AS pct_of_profit
FROM FactSales f
JOIN DimProduct p ON p.product_key = f.product_key
WHERE f.is_approved = 1 AND p.product_key <> 0
GROUP BY p.brand
ORDER BY profit DESC;

-- Q4: Average profit per order, brand by product line
SELECT p.brand, p.product_line,
       COUNT(*) AS approved_orders,
       ROUND(AVG(f.profit), 2) AS avg_profit_per_order
FROM FactSales f
JOIN DimProduct p ON p.product_key = f.product_key
WHERE f.is_approved = 1 AND p.product_key <> 0
GROUP BY p.brand, p.product_line
ORDER BY p.brand, avg_profit_per_order DESC;

-- Q5: Share of orders vs share of profit by product line
SELECT p.product_line,
       COUNT(*) AS approved_orders,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_of_orders,
       ROUND(100.0 * SUM(f.profit) / SUM(SUM(f.profit)) OVER (), 1) AS pct_of_profit
FROM FactSales f
JOIN DimProduct p ON p.product_key = f.product_key
WHERE f.is_approved = 1 AND p.product_key <> 0
GROUP BY p.product_line
ORDER BY approved_orders DESC;

-- Note: a customer whose orders all lack a cost has NULL profit, so totals use COALESCE(..., 0).
-- Q6: RFM segments on the full year (as of 2017-12-31): customers and average profit per segment
WITH cust AS (
    SELECT f.customer_id,
           MAX(date(d.date)) AS last_purchase,
           COUNT(*) AS frequency,
           COALESCE(SUM(f.profit), 0) AS monetary
    FROM FactSales f
    JOIN DimDate d ON d.date_key = f.date_key
    WHERE f.is_approved = 1
    GROUP BY f.customer_id
),
scored AS (
    SELECT customer_id, monetary,
           NTILE(4) OVER (ORDER BY julianday('2017-12-31') - julianday(last_purchase) DESC, customer_id) AS r,
           NTILE(4) OVER (ORDER BY frequency, customer_id) AS f,
           NTILE(4) OVER (ORDER BY monetary, customer_id) AS m
    FROM cust
)
SELECT CASE WHEN r + f + m <= 5 THEN 'Low' WHEN r + f + m <= 7 THEN 'Fair'
            WHEN r + f + m <= 9 THEN 'Good' ELSE 'Top' END AS segment,
       COUNT(*) AS customers,
       ROUND(AVG(monetary), 0) AS avg_profit
FROM scored
GROUP BY segment
ORDER BY avg_profit;

-- Q7: Holdout test. Score customers on Jan-Sep, then check who bought again in Oct-Dec
WITH past AS (
    SELECT f.customer_id,
           MAX(date(d.date)) AS last_purchase,
           COUNT(*) AS frequency,
           COALESCE(SUM(f.profit), 0) AS monetary
    FROM FactSales f
    JOIN DimDate d ON d.date_key = f.date_key
    WHERE f.is_approved = 1 AND date(d.date) <= '2017-09-30'
    GROUP BY f.customer_id
),
scored AS (
    SELECT customer_id,
           NTILE(4) OVER (ORDER BY julianday('2017-09-30') - julianday(last_purchase) DESC, customer_id) AS r,
           NTILE(4) OVER (ORDER BY frequency, customer_id) AS f,
           NTILE(4) OVER (ORDER BY monetary, customer_id) AS m
    FROM past
),
future AS (
    SELECT f.customer_id, SUM(f.profit) AS next_profit
    FROM FactSales f
    JOIN DimDate d ON d.date_key = f.date_key
    WHERE f.is_approved = 1 AND date(d.date) > '2017-09-30'
    GROUP BY f.customer_id
)
SELECT CASE WHEN s.r + s.f + s.m <= 5 THEN 'Low' WHEN s.r + s.f + s.m <= 7 THEN 'Fair'
            WHEN s.r + s.f + s.m <= 9 THEN 'Good' ELSE 'Top' END AS segment,
       COUNT(*) AS customers,
       ROUND(AVG(CASE WHEN fu.customer_id IS NOT NULL THEN 1.0 ELSE 0 END), 2) AS bought_again,
       ROUND(AVG(COALESCE(fu.next_profit, 0)), 0) AS avg_next_quarter_profit
FROM scored s
LEFT JOIN future fu ON fu.customer_id = s.customer_id
GROUP BY segment
ORDER BY bought_again DESC;

-- Q8: Does customer profile separate value? Average profit per customer by wealth segment
WITH cust AS (
    SELECT customer_id, COALESCE(SUM(profit), 0) AS monetary
    FROM FactSales
    WHERE is_approved = 1
    GROUP BY customer_id
)
SELECT c.wealth_segment,
       COUNT(*) AS customers,
       ROUND(AVG(cu.monetary), 0) AS avg_profit_per_customer
FROM cust cu
JOIN DimCustomer c ON c.customer_id = cu.customer_id
WHERE c.wealth_segment <> 'Unknown'
GROUP BY c.wealth_segment
ORDER BY avg_profit_per_customer DESC;

-- Q9: New-customer funnel and shortlist by state and tier
SELECT 'Received' AS step, (SELECT COUNT(*) FROM Shortlist) + (SELECT COUNT(*) FROM Excluded) AS customers
UNION ALL SELECT 'Excluded: ' || exclusion_reason, COUNT(*) FROM Excluded GROUP BY exclusion_reason
UNION ALL SELECT 'Shortlisted', COUNT(*) FROM Shortlist;

SELECT state,
       SUM(CASE WHEN priority_tier = 'High' THEN 1 ELSE 0 END) AS high,
       SUM(CASE WHEN priority_tier = 'Medium' THEN 1 ELSE 0 END) AS medium,
       SUM(CASE WHEN priority_tier = 'Low' THEN 1 ELSE 0 END) AS low,
       COUNT(*) AS total
FROM Shortlist
GROUP BY state
ORDER BY total DESC;

-- Q10: Integrity checks (every row should be 0)
SELECT 'fact rows with no matching customer' AS check_name,
       COUNT(*) AS failures FROM FactSales f LEFT JOIN DimCustomer c ON c.customer_id = f.customer_id WHERE c.customer_id IS NULL
UNION ALL SELECT 'fact rows with no matching product', COUNT(*) FROM FactSales f LEFT JOIN DimProduct p ON p.product_key = f.product_key WHERE p.product_key IS NULL
UNION ALL SELECT 'fact rows with no matching date', COUNT(*) FROM FactSales f LEFT JOIN DimDate d ON d.date_key = f.date_key WHERE d.date_key IS NULL
UNION ALL SELECT 'duplicate transaction ids', COUNT(*) - COUNT(DISTINCT transaction_id) FROM FactSales
UNION ALL SELECT 'duplicate customer ids', COUNT(*) - COUNT(DISTINCT customer_id) FROM DimCustomer;

-- Dialect notes: SQL Server uses DATEDIFF(day, last_purchase, '2017-12-31') instead of julianday(),
-- and TOP / OFFSET FETCH instead of LIMIT. PostgreSQL uses ('2017-12-31'::date - last_purchase).

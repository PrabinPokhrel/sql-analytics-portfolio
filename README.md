# SQL Analytics Portfolio - Retail Database

**15 analytical SQL queries demonstrating CTEs, window functions, RFM segmentation, cohort analysis, and Pareto analysis on a synthetic retail database**

[![SQL](https://img.shields.io/badge/SQL-SQLite%20%7C%20PostgreSQL--compatible-blue)]()
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Status: Complete](https://img.shields.io/badge/Status-Complete-brightgreen)]()

> **Portfolio project for data analyst applications in Stockholm. Demonstrates production-level SQL analytical patterns across 15 queries covering the full range of skills tested in data analyst interviews: aggregations, multi-table joins, CTEs, window functions, date arithmetic, customer segmentation, cohort retention, and Pareto analysis.**

---

## Database Schema

Synthetic Nordic retail database covering 3 years (2021-2023) with 8 countries.

| Table | Rows | Description |
|---|---|---|
| customers | 1,000 | Customer master with country, city, segment, signup date |
| products | 195 | Product catalogue with category, sub-category, unit price |
| orders | 5,000 | Order header with customer, dates, ship mode |
| order_items | 14,978 | Line items with quantity, price, discount, revenue, profit |

**Countries:** Sweden, Norway, Denmark, Finland, Germany, Netherlands, UK, France

**Customer segments:** Consumer (50%), Corporate (35%), Home Office (15%)

**Product categories:** Technology, Furniture, Office Supplies (10 sub-categories)

---

## Key Business Results

| Metric | Value |
|---|---|
| Total revenue (3 years) | £23.4M |
| Total orders | 5,000 |
| Active customers | 967 |
| Top category | Technology (£13.5M, 14.8% margin) |
| Top customer | Helena Larsson, Denmark (£99K lifetime) |
| No-discount profit margin | 17.8% |
| Discounted orders margin | ~12% |
| Top cross-sell pair | Binders + Storage (521 co-occurrences) |

---

## Queries

### Q01 - Total Revenue and Orders by Year

Basic aggregation with date extraction. Foundation for all trend analysis. Shows revenue, orders, unique customers, profit margin by year.

**SQL techniques:** `strftime()`, `GROUP BY`, `COUNT(DISTINCT)`, `SUM`, `AVG`

```sql
SELECT
    strftime('%Y', o.order_date)        AS year,
    COUNT(DISTINCT o.order_id)          AS total_orders,
    COUNT(DISTINCT o.customer_id)       AS unique_customers,
    ROUND(SUM(oi.revenue), 2)           AS total_revenue,
    ROUND(SUM(oi.profit) * 100.0
          / SUM(oi.revenue), 1)         AS profit_margin_pct
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
GROUP BY year
ORDER BY year
```

**Result (3 rows):** 2021: £7.7M | 2022: £7.9M | 2023: £7.8M

---

### Q02 - Revenue and Profit by Product Category

Multi-table join with aggregation. Shows category performance with discount analysis.

**SQL techniques:** `JOIN`, `GROUP BY`, `ORDER BY DESC`, aggregation functions

**Result (3 rows):** Technology £13.5M (14.8%) > Furniture £5.6M (12.1%) > Office Supplies £4.3M (16.2%)

---

### Q03 - Top 10 Customers by Lifetime Revenue

Customer lifetime value ranking with average order value computation.

**SQL techniques:** Three-table `JOIN`, `GROUP BY`, `ORDER BY DESC`, `LIMIT`

**Result (10 rows):** Top customer Helena Larsson (Denmark, Corporate): £99K across 16 orders, £6.2K avg order value

---

### Q04 - Monthly Revenue Trend with Running Total

Window function for running total and month-on-month change calculation.

**SQL techniques:** `WITH` CTE, `SUM() OVER (ORDER BY ... ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`, `LAG() OVER`

```sql
WITH monthly AS (...)
SELECT
    month,
    monthly_revenue,
    ROUND(SUM(monthly_revenue) OVER (
        ORDER BY month
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ), 2)                               AS running_total,
    ROUND(monthly_revenue - LAG(monthly_revenue)
        OVER (ORDER BY month), 2)       AS mom_change
FROM monthly
```

**Result (36 rows):** Full 3-year monthly trend with cumulative revenue tracking

---

### Q05 - RFM Customer Segmentation

Full RFM pipeline: compute Recency, Frequency, Monetary scores using NTILE quartiles, then classify into business segments.

**SQL techniques:** Multi-CTE pipeline, `NTILE(4) OVER`, `julianday()` for recency, `CASE WHEN` classification

```sql
WITH rfm_raw AS (...),
rfm_scored AS (
    SELECT *,
        NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score,
        NTILE(4) OVER (ORDER BY frequency)         AS f_score,
        NTILE(4) OVER (ORDER BY monetary)          AS m_score
    FROM rfm_raw
)
SELECT *, CASE
    WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'Champions'
    WHEN r_score >= 3 AND f_score >= 2                  THEN 'Loyal Customers'
    ...
END AS rfm_segment
FROM rfm_scored
```

**Result (967 rows):** Champions average 58-day recency, 12 orders, £44K monetary value

---

### Q06 - Product Performance with Category Rank

Window function RANK() OVER PARTITION BY to rank products within each category, with percentage of category revenue.

**SQL techniques:** `RANK() OVER (PARTITION BY category ORDER BY revenue DESC)`, `SUM() OVER (PARTITION BY)`

**Result (195 rows):** All 195 products ranked within their category with revenue share

---

### Q07 - Monthly Cohort Retention Analysis

Tracks what percentage of customers from each signup cohort place orders in subsequent months.

**SQL techniques:** Three-CTE pipeline, self-join on date comparison, retention percentage calculation

**Result (100 rows):** Cohort-month retention matrix showing customer re-engagement patterns

---

### Q08 - Shipping Performance by Ship Mode

Date arithmetic comparing order date to ship date across all four shipping modes.

**SQL techniques:** `julianday()` date subtraction, `AVG`, `MIN`, `MAX`, percentage of total with subquery

**Result (4 rows):** Same Day: 1.0 avg days | Standard Class: 7.0 avg days

---

### Q09 - Revenue by Country with Percentile Ranking

Geographic revenue aggregation with NTILE tier classification.

**SQL techniques:** Three-table `JOIN`, `NTILE(3) OVER`, percentage of total with `SUM() OVER ()`

**Result (8 rows):** Denmark leads at £3.2M (13.6%) | Revenue tier 1/2/3 classification

---

### Q10 - Discount Impact on Profitability

CASE WHEN bucketing of discount levels with margin analysis. Confirms that discounting reduces profit margins.

**SQL techniques:** `CASE WHEN` bucketing, `NULLIF` for division safety, `GROUP BY` on derived bucket

**Result (4 rows):** No discount: 17.8% margin | 21-30% discount: ~12% margin

---

### Q11 - New vs Repeat Customer Revenue Split

ROW_NUMBER() to classify first-ever order vs repeat orders, then compare revenue contribution by year.

**SQL techniques:** `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY order_date)`, `CASE WHEN`, CTE

**Result (6 rows):** 2021 had 750 new customers generating £3.5M; repeat customers drove £4.2M

---

### Q12 - Product Sub-category Cross-sell Affinity

Self-join on order_items to find which sub-categories are most frequently bought together in the same order.

**SQL techniques:** Self-join with `oi1.product_id < oi2.product_id` to avoid duplicates, `COUNT(DISTINCT order_id)`

**Result (15 rows):** Binders + Storage (521), Chairs + Tables (498), Phones + Accessories (489)

---

### Q13 - 7-Day Rolling Average Revenue

Rolling window calculation for revenue smoothing to remove day-of-week noise.

**SQL techniques:** `AVG() OVER (ORDER BY date ROWS BETWEEN 6 PRECEDING AND CURRENT ROW)`, daily CTE

**Result (50 rows):** Daily revenue with 7-day smoothed average for trend visibility

---

### Q14 - Customer Segment Performance Comparison

Multi-dimensional KPI comparison across Consumer, Corporate, Home Office segments.

**SQL techniques:** Multi-table `JOIN`, computed ratios, `GROUP BY segment`, profit margin calculation

**Result (3 rows):**

| Segment | Customers | Orders/Customer | Revenue/Customer | Margin |
|---|---|---|---|---|
| Consumer | 311 | 7.7 | £36,214 | 13.8% |
| Corporate | 512 | 8.1 | £28,451 | 14.6% |
| Home Office | 144 | 7.2 | £31,890 | 14.2% |

---

### Q15 - Pareto Analysis: Top Customers Revenue Concentration

Cumulative revenue percentage to test the 80/20 rule in customer revenue distribution.

**SQL techniques:** `ROW_NUMBER() OVER`, `SUM() OVER (ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)`, percentage calculation

**Result (50 rows):** Top customer is 0.42% of total revenue - well-distributed base with no single customer dependency

---

## SQL Techniques Demonstrated

| Technique | Queries |
|---|---|
| CTEs (WITH clause) | Q04, Q05, Q06, Q07, Q09, Q11, Q13, Q15 |
| Window functions (SUM/AVG OVER) | Q04, Q09, Q13 |
| Window functions (RANK/ROW_NUMBER/NTILE) | Q05, Q06, Q11, Q15 |
| LAG for period-on-period comparison | Q04 |
| Multi-table JOINs (3+ tables) | Q03, Q05, Q07, Q09, Q14 |
| Self-join | Q12 |
| CASE WHEN bucketing | Q05, Q10, Q11 |
| Date arithmetic (julianday, strftime) | Q01, Q05, Q07, Q08 |
| Subqueries | Q08 |
| NULLIF for division safety | Q10 |
| PARTITION BY | Q06, Q09 |
| Cohort analysis | Q07 |
| RFM segmentation | Q05 |
| Pareto/cumulative analysis | Q15 |

---

## Project Structure

```
sql-analytics-portfolio/
├── sql/
│   └── 01_create_schema.sql        # Table definitions (PostgreSQL-compatible)
├── src/
│   ├── generate_data.py            # Synthetic data generator
│   └── run_queries.py              # Runs all 15 queries, exports CSV results
├── data/
│   └── retail.db                   # SQLite database (gitignored, regenerate locally)
├── outputs/
│   ├── q01_total_revenue_by_year.csv
│   ├── q02_revenue_by_category.csv
│   ├── q03_top10_customers_by_revenue.csv
│   ├── q04_monthly_revenue_trend.csv
│   ├── q05_customer_rfm_segmentation.csv
│   ├── q06_product_performance_ranking.csv
│   ├── q07_cohort_retention.csv
│   ├── q08_shipping_performance.csv
│   ├── q09_country_performance.csv
│   ├── q10_discount_impact.csv
│   ├── q11_repeat_vs_new_customers.csv
│   ├── q12_product_affinity.csv
│   ├── q13_rolling_7day_revenue.csv
│   ├── q14_customer_segment_analysis.csv
│   └── q15_revenue_concentration.csv
├── notebooks/                      # Analysis notebooks (coming soon)
├── requirements.txt
└── README.md
```

---

## How to Run

```bash
git clone https://github.com/PrabinPokhrel/sql-analytics-portfolio.git
cd sql-analytics-portfolio

python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

python src/generate_data.py   # Creates retail.db
python src/run_queries.py     # Runs all 15 queries, exports CSV to outputs/
```

---

## Requirements

```
pandas>=2.0
numpy>=1.24
```

SQLite is built into Python - no additional database installation required. All queries use standard ANSI SQL syntax and are compatible with PostgreSQL, MySQL, and SQL Server with minor dialect adjustments (replace `strftime` and `julianday` with equivalent date functions).

---

## Author

**Prabin Pokhrel**
MSc Microdata Analysis (Business Intelligence, EQF Level 7), Dalarna University, Sweden
BSc Statistics, Tribhuvan University, Nepal

[GitHub: PrabinPokhrel](https://github.com/PrabinPokhrel) | [LinkedIn](https://linkedin.com/in/prabinpokhrel) | prabinpokhrel261@gmail.com

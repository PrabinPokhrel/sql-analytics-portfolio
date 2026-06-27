"""
run_queries.py
Runs 15 analytical SQL queries on the retail database.
Demonstrates: CTEs, window functions, aggregations,
subqueries, ranking, cohort analysis, RFM segmentation.

All queries are SQLite-compatible and PostgreSQL-equivalent.
"""

import os
import sqlite3
import pandas as pd

DB_PATH    = os.path.join(os.path.dirname(__file__), "..", "data", "retail.db")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

conn = sqlite3.connect(DB_PATH)

QUERIES = {

    "q01_total_revenue_by_year": {
        "title": "Q01 - Total Revenue and Orders by Year",
        "description": "Basic aggregation with date extraction. Foundation for all trend analysis.",
        "sql": """
            SELECT
                strftime('%Y', o.order_date)        AS year,
                COUNT(DISTINCT o.order_id)          AS total_orders,
                COUNT(DISTINCT o.customer_id)       AS unique_customers,
                ROUND(SUM(oi.revenue), 2)           AS total_revenue,
                ROUND(AVG(oi.revenue), 2)           AS avg_item_revenue,
                ROUND(SUM(oi.profit), 2)            AS total_profit,
                ROUND(SUM(oi.profit) * 100.0
                      / SUM(oi.revenue), 1)         AS profit_margin_pct
            FROM orders o
            JOIN order_items oi ON o.order_id = oi.order_id
            GROUP BY year
            ORDER BY year
        """
    },

    "q02_revenue_by_category": {
        "title": "Q02 - Revenue and Profit by Product Category",
        "description": "Multi-table join with aggregation. Shows category performance ranking.",
        "sql": """
            SELECT
                p.category,
                COUNT(DISTINCT oi.order_id)         AS orders,
                SUM(oi.quantity)                    AS units_sold,
                ROUND(SUM(oi.revenue), 2)           AS total_revenue,
                ROUND(SUM(oi.profit), 2)            AS total_profit,
                ROUND(AVG(oi.discount) * 100, 1)    AS avg_discount_pct,
                ROUND(SUM(oi.profit) * 100.0
                      / SUM(oi.revenue), 1)         AS profit_margin_pct
            FROM order_items oi
            JOIN products p ON oi.product_id = p.product_id
            GROUP BY p.category
            ORDER BY total_revenue DESC
        """
    },

    "q03_top10_customers_by_revenue": {
        "title": "Q03 - Top 10 Customers by Lifetime Revenue",
        "description": "Customer lifetime value ranking with subquery for order count.",
        "sql": """
            SELECT
                c.customer_id,
                c.customer_name,
                c.country,
                c.segment,
                COUNT(DISTINCT o.order_id)          AS total_orders,
                ROUND(SUM(oi.revenue), 2)           AS lifetime_revenue,
                ROUND(SUM(oi.profit), 2)            AS lifetime_profit,
                ROUND(SUM(oi.revenue) /
                      COUNT(DISTINCT o.order_id), 2) AS avg_order_value
            FROM customers c
            JOIN orders o      ON c.customer_id = o.customer_id
            JOIN order_items oi ON o.order_id   = oi.order_id
            GROUP BY c.customer_id, c.customer_name, c.country, c.segment
            ORDER BY lifetime_revenue DESC
            LIMIT 10
        """
    },

    "q04_monthly_revenue_trend": {
        "title": "Q04 - Monthly Revenue Trend with Running Total",
        "description": "Window function: SUM OVER for running total, LAG for month-on-month change.",
        "sql": """
            WITH monthly AS (
                SELECT
                    strftime('%Y-%m', o.order_date)     AS month,
                    ROUND(SUM(oi.revenue), 2)           AS monthly_revenue,
                    COUNT(DISTINCT o.order_id)          AS monthly_orders
                FROM orders o
                JOIN order_items oi ON o.order_id = oi.order_id
                GROUP BY month
            )
            SELECT
                month,
                monthly_revenue,
                monthly_orders,
                ROUND(SUM(monthly_revenue) OVER (
                    ORDER BY month
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ), 2)                                   AS running_total,
                ROUND(monthly_revenue - LAG(monthly_revenue)
                    OVER (ORDER BY month), 2)           AS mom_change,
                ROUND((monthly_revenue - LAG(monthly_revenue)
                    OVER (ORDER BY month)) * 100.0
                    / LAG(monthly_revenue)
                    OVER (ORDER BY month), 1)           AS mom_change_pct
            FROM monthly
            ORDER BY month
        """
    },

    "q05_customer_rfm_segmentation": {
        "title": "Q05 - RFM Customer Segmentation",
        "description": "CTE pipeline: compute R, F, M scores then classify into segments. Classic interview question.",
        "sql": """
            WITH last_order AS (
                SELECT MAX(order_date) AS max_date FROM orders
            ),
            rfm_raw AS (
                SELECT
                    c.customer_id,
                    c.customer_name,
                    c.segment,
                    CAST(julianday((SELECT max_date FROM last_order))
                         - julianday(MAX(o.order_date)) AS INTEGER)
                                                        AS recency_days,
                    COUNT(DISTINCT o.order_id)          AS frequency,
                    ROUND(SUM(oi.revenue), 2)           AS monetary
                FROM customers c
                JOIN orders o       ON c.customer_id = o.customer_id
                JOIN order_items oi ON o.order_id    = oi.order_id
                GROUP BY c.customer_id, c.customer_name, c.segment
            ),
            rfm_scored AS (
                SELECT *,
                    NTILE(4) OVER (ORDER BY recency_days DESC) AS r_score,
                    NTILE(4) OVER (ORDER BY frequency)         AS f_score,
                    NTILE(4) OVER (ORDER BY monetary)          AS m_score
                FROM rfm_raw
            )
            SELECT
                customer_id,
                customer_name,
                segment,
                recency_days,
                frequency,
                monetary,
                r_score,
                f_score,
                m_score,
                r_score + f_score + m_score                 AS rfm_total,
                CASE
                    WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3
                        THEN 'Champions'
                    WHEN r_score >= 3 AND f_score >= 2
                        THEN 'Loyal Customers'
                    WHEN r_score >= 3 AND f_score = 1
                        THEN 'Recent Customers'
                    WHEN r_score = 2 AND f_score >= 2
                        THEN 'Potential Loyalists'
                    WHEN r_score <= 2 AND f_score >= 3
                        THEN 'At Risk'
                    ELSE 'Needs Attention'
                END                                         AS rfm_segment
            FROM rfm_scored
            ORDER BY rfm_total DESC
        """
    },

    "q06_product_performance_ranking": {
        "title": "Q06 - Product Performance with Category Rank",
        "description": "Window function: RANK() OVER PARTITION BY to rank products within each category.",
        "sql": """
            WITH product_summary AS (
                SELECT
                    p.product_id,
                    p.product_name,
                    p.category,
                    p.sub_category,
                    COUNT(DISTINCT oi.order_id)         AS orders,
                    SUM(oi.quantity)                    AS units_sold,
                    ROUND(SUM(oi.revenue), 2)           AS total_revenue,
                    ROUND(SUM(oi.profit), 2)            AS total_profit,
                    ROUND(AVG(oi.discount) * 100, 1)    AS avg_discount_pct
                FROM products p
                JOIN order_items oi ON p.product_id = oi.product_id
                GROUP BY p.product_id, p.product_name,
                         p.category, p.sub_category
            )
            SELECT
                product_name,
                category,
                sub_category,
                orders,
                units_sold,
                total_revenue,
                total_profit,
                avg_discount_pct,
                RANK() OVER (
                    PARTITION BY category
                    ORDER BY total_revenue DESC
                )                                       AS category_rank,
                ROUND(total_revenue * 100.0 / SUM(total_revenue)
                    OVER (PARTITION BY category), 1)    AS pct_of_category_revenue
            FROM product_summary
            ORDER BY category, category_rank
        """
    },

    "q07_cohort_retention": {
        "title": "Q07 - Monthly Cohort Retention Analysis",
        "description": "CTE cohort analysis: tracks which signup cohort customers re-order in subsequent months.",
        "sql": """
            WITH customer_cohort AS (
                SELECT
                    customer_id,
                    strftime('%Y-%m', signup_date)      AS cohort_month
                FROM customers
            ),
            customer_orders AS (
                SELECT
                    o.customer_id,
                    strftime('%Y-%m', o.order_date)     AS order_month
                FROM orders o
            ),
            cohort_orders AS (
                SELECT
                    cc.cohort_month,
                    co.order_month,
                    COUNT(DISTINCT cc.customer_id)      AS customers
                FROM customer_cohort cc
                JOIN customer_orders co
                    ON cc.customer_id = co.customer_id
                GROUP BY cc.cohort_month, co.order_month
            ),
            cohort_size AS (
                SELECT cohort_month, MAX(customers)     AS cohort_size
                FROM cohort_orders
                WHERE order_month = cohort_month
                GROUP BY cohort_month
            )
            SELECT
                co.cohort_month,
                co.order_month,
                co.customers,
                cs.cohort_size,
                ROUND(co.customers * 100.0
                      / cs.cohort_size, 1)             AS retention_pct
            FROM cohort_orders co
            JOIN cohort_size cs ON co.cohort_month = cs.cohort_month
            ORDER BY co.cohort_month, co.order_month
            LIMIT 100
        """
    },

    "q08_shipping_performance": {
        "title": "Q08 - Shipping Performance by Ship Mode",
        "description": "Date arithmetic with julianday(), aggregation by ship mode.",
        "sql": """
            SELECT
                ship_mode,
                COUNT(*)                                AS total_orders,
                ROUND(AVG(julianday(ship_date)
                    - julianday(order_date)), 1)        AS avg_days_to_ship,
                MIN(CAST(julianday(ship_date)
                    - julianday(order_date) AS INTEGER)) AS min_days,
                MAX(CAST(julianday(ship_date)
                    - julianday(order_date) AS INTEGER)) AS max_days,
                ROUND(SUM(oi.revenue), 2)               AS total_revenue,
                ROUND(SUM(oi.revenue) * 100.0 /
                    (SELECT SUM(revenue) FROM order_items), 1) AS pct_of_revenue
            FROM orders o
            JOIN order_items oi ON o.order_id = oi.order_id
            GROUP BY ship_mode
            ORDER BY avg_days_to_ship
        """
    },

    "q09_country_performance": {
        "title": "Q09 - Revenue by Country with Percentile Ranking",
        "description": "Geographic aggregation with NTILE window function for tier classification.",
        "sql": """
            WITH country_revenue AS (
                SELECT
                    c.country,
                    COUNT(DISTINCT c.customer_id)       AS customers,
                    COUNT(DISTINCT o.order_id)          AS orders,
                    ROUND(SUM(oi.revenue), 2)           AS total_revenue,
                    ROUND(AVG(oi.revenue), 2)           AS avg_order_item_revenue
                FROM customers c
                JOIN orders o       ON c.customer_id = o.customer_id
                JOIN order_items oi ON o.order_id    = oi.order_id
                GROUP BY c.country
            )
            SELECT
                country,
                customers,
                orders,
                total_revenue,
                avg_order_item_revenue,
                ROUND(total_revenue * 100.0 /
                    SUM(total_revenue) OVER (), 1)      AS pct_of_total,
                NTILE(3) OVER (
                    ORDER BY total_revenue DESC
                )                                       AS revenue_tier
            FROM country_revenue
            ORDER BY total_revenue DESC
        """
    },

    "q10_discount_impact": {
        "title": "Q10 - Discount Impact on Profitability",
        "description": "GROUP BY discount bucket with CASE WHEN bucketing. Shows discount-profit relationship.",
        "sql": """
            SELECT
                CASE
                    WHEN discount = 0           THEN '0% (No discount)'
                    WHEN discount <= 0.10       THEN '1-10%'
                    WHEN discount <= 0.20       THEN '11-20%'
                    WHEN discount <= 0.30       THEN '21-30%'
                    ELSE '30%+'
                END                                     AS discount_bucket,
                COUNT(*)                                AS order_items,
                ROUND(SUM(revenue), 2)                  AS total_revenue,
                ROUND(SUM(profit), 2)                   AS total_profit,
                ROUND(AVG(profit / NULLIF(revenue, 0))
                      * 100, 1)                         AS avg_margin_pct,
                ROUND(AVG(quantity), 1)                 AS avg_quantity
            FROM order_items
            GROUP BY discount_bucket
            ORDER BY MIN(discount)
        """
    },

    "q11_repeat_vs_new_customers": {
        "title": "Q11 - New vs Repeat Customer Revenue Split",
        "description": "CTE with row number to classify first vs repeat orders.",
        "sql": """
            WITH order_sequence AS (
                SELECT
                    customer_id,
                    order_id,
                    order_date,
                    ROW_NUMBER() OVER (
                        PARTITION BY customer_id
                        ORDER BY order_date
                    )                                   AS order_number
                FROM orders
            ),
            order_type AS (
                SELECT
                    os.order_id,
                    os.customer_id,
                    strftime('%Y', os.order_date)       AS year,
                    CASE WHEN os.order_number = 1
                        THEN 'New Customer'
                        ELSE 'Repeat Customer'
                    END                                 AS customer_type
                FROM order_sequence os
            )
            SELECT
                year,
                customer_type,
                COUNT(DISTINCT ot.order_id)             AS orders,
                COUNT(DISTINCT ot.customer_id)          AS customers,
                ROUND(SUM(oi.revenue), 2)               AS total_revenue,
                ROUND(AVG(oi.revenue), 2)               AS avg_item_revenue
            FROM order_type ot
            JOIN order_items oi ON ot.order_id = oi.order_id
            GROUP BY year, customer_type
            ORDER BY year, customer_type
        """
    },

    "q12_product_affinity": {
        "title": "Q12 - Product Sub-category Cross-sell Affinity",
        "description": "Self-join on order_items to find which sub-categories are frequently bought together.",
        "sql": """
            SELECT
                p1.sub_category                         AS sub_cat_1,
                p2.sub_category                         AS sub_cat_2,
                COUNT(DISTINCT oi1.order_id)            AS co_occurrences
            FROM order_items oi1
            JOIN order_items oi2
                ON  oi1.order_id   = oi2.order_id
                AND oi1.product_id < oi2.product_id
            JOIN products p1 ON oi1.product_id = p1.product_id
            JOIN products p2 ON oi2.product_id = p2.product_id
            WHERE p1.sub_category <> p2.sub_category
            GROUP BY p1.sub_category, p2.sub_category
            ORDER BY co_occurrences DESC
            LIMIT 15
        """
    },

    "q13_rolling_7day_revenue": {
        "title": "Q13 - 7-Day Rolling Average Revenue",
        "description": "Window function with ROWS BETWEEN frame for rolling average smoothing.",
        "sql": """
            WITH daily AS (
                SELECT
                    o.order_date,
                    ROUND(SUM(oi.revenue), 2)           AS daily_revenue
                FROM orders o
                JOIN order_items oi ON o.order_id = oi.order_id
                GROUP BY o.order_date
            )
            SELECT
                order_date,
                daily_revenue,
                ROUND(AVG(daily_revenue) OVER (
                    ORDER BY order_date
                    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
                ), 2)                                   AS rolling_7day_avg,
                ROUND(SUM(daily_revenue) OVER (
                    ORDER BY order_date
                    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
                ), 2)                                   AS rolling_7day_total
            FROM daily
            ORDER BY order_date
            LIMIT 50
        """
    },

    "q14_customer_segment_analysis": {
        "title": "Q14 - Customer Segment Performance Comparison",
        "description": "Multi-dimensional aggregation comparing Consumer, Corporate, Home Office segments.",
        "sql": """
            SELECT
                c.segment,
                COUNT(DISTINCT c.customer_id)           AS customers,
                COUNT(DISTINCT o.order_id)              AS total_orders,
                ROUND(COUNT(DISTINCT o.order_id) * 1.0
                    / COUNT(DISTINCT c.customer_id), 1) AS orders_per_customer,
                ROUND(SUM(oi.revenue), 2)               AS total_revenue,
                ROUND(SUM(oi.revenue) /
                    COUNT(DISTINCT c.customer_id), 2)   AS revenue_per_customer,
                ROUND(SUM(oi.revenue) /
                    COUNT(DISTINCT o.order_id), 2)      AS avg_order_value,
                ROUND(SUM(oi.profit) * 100.0
                    / SUM(oi.revenue), 1)               AS profit_margin_pct,
                ROUND(AVG(oi.discount) * 100, 1)        AS avg_discount_pct
            FROM customers c
            JOIN orders o       ON c.customer_id = o.customer_id
            JOIN order_items oi ON o.order_id    = oi.order_id
            GROUP BY c.segment
            ORDER BY total_revenue DESC
        """
    },

    "q15_revenue_concentration": {
        "title": "Q15 - Pareto Analysis: Top Customers Revenue Concentration",
        "description": "CTE with cumulative sum and percentage to show 80/20 rule in customer revenue.",
        "sql": """
            WITH customer_revenue AS (
                SELECT
                    c.customer_id,
                    c.customer_name,
                    ROUND(SUM(oi.revenue), 2)           AS total_revenue
                FROM customers c
                JOIN orders o       ON c.customer_id = o.customer_id
                JOIN order_items oi ON o.order_id    = oi.order_id
                GROUP BY c.customer_id, c.customer_name
            ),
            ranked AS (
                SELECT *,
                    ROW_NUMBER() OVER (ORDER BY total_revenue DESC) AS rank,
                    SUM(total_revenue) OVER ()          AS grand_total
                FROM customer_revenue
            )
            SELECT
                rank,
                customer_name,
                total_revenue,
                ROUND(total_revenue * 100.0
                    / grand_total, 2)                   AS pct_of_total,
                ROUND(SUM(total_revenue) OVER (
                    ORDER BY rank
                    ROWS BETWEEN UNBOUNDED PRECEDING
                         AND CURRENT ROW
                ) * 100.0 / grand_total, 1)             AS cumulative_pct
            FROM ranked
            ORDER BY rank
            LIMIT 50
        """
    },

}


def run_all_queries():
    print("=" * 60)
    print("SQL ANALYTICS PORTFOLIO - RUNNING 15 QUERIES")
    print("=" * 60)

    summary = []

    for query_id, query_info in QUERIES.items():
        print(f"\n{query_info['title']}")
        print(f"  {query_info['description']}")

        try:
            df = pd.read_sql_query(query_info["sql"], conn)
            out_path = os.path.join(OUTPUT_DIR, f"{query_id}.csv")
            df.to_csv(out_path, index=False)
            print(f"  Rows returned : {len(df)}")
            print(f"  Columns       : {list(df.columns)}")
            if len(df) > 0:
                print(f"  Preview       : {df.iloc[0].to_dict()}")
            summary.append({"query": query_id, "rows": len(df),
                            "status": "OK"})
        except Exception as e:
            print(f"  ERROR: {e}")
            summary.append({"query": query_id, "rows": 0,
                            "status": f"ERROR: {e}"})

    print(f"\n{'='*60}")
    print(f"✓ ALL QUERIES COMPLETE")
    print(f"  Results saved to: {OUTPUT_DIR}")
    summary_df = pd.DataFrame(summary)
    print(f"\n{summary_df.to_string(index=False)}")


if __name__ == "__main__":
    run_all_queries()
    conn.close()
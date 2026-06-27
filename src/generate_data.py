"""
generate_data.py
Generates synthetic retail database and loads into SQLite.

Schema: customers, products, orders, order_items
Scale : 1,000 customers, 500 products, 5,000 orders, ~20,000 order items
Period: 2021-01-01 to 2023-12-31 (3 years)
"""

import os
import sqlite3
import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta

random.seed(42)
np.random.seed(42)

DB_PATH  = os.path.join(os.path.dirname(__file__), "..", "data", "retail.db")
SQL_PATH = os.path.join(os.path.dirname(__file__), "..", "sql", "01_create_schema.sql")
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

# ── Reference data ────────────────────────────────────────────
COUNTRIES = ["Sweden", "Norway", "Denmark", "Finland", "Germany",
             "Netherlands", "UK", "France"]
CITIES = {
    "Sweden":      ["Stockholm", "Gothenburg", "Malmo", "Uppsala"],
    "Norway":      ["Oslo", "Bergen", "Trondheim"],
    "Denmark":     ["Copenhagen", "Aarhus"],
    "Finland":     ["Helsinki", "Tampere"],
    "Germany":     ["Berlin", "Munich", "Hamburg", "Frankfurt"],
    "Netherlands": ["Amsterdam", "Rotterdam"],
    "UK":          ["London", "Manchester", "Birmingham"],
    "France":      ["Paris", "Lyon", "Marseille"],
}
SEGMENTS   = ["Consumer", "Corporate", "Home Office"]
SHIP_MODES = ["Standard Class", "Second Class", "First Class", "Same Day"]
CATEGORIES = {
    "Technology":  {
        "Phones":     ("Phone", 200, 1200),
        "Computers":  ("Laptop", 400, 2000),
        "Accessories":("Accessory", 10, 150),
    },
    "Furniture": {
        "Chairs":     ("Chair", 80, 600),
        "Tables":     ("Table", 150, 1200),
        "Bookcases":  ("Bookcase", 60, 400),
    },
    "Office Supplies": {
        "Binders":    ("Binder", 5, 80),
        "Paper":      ("Paper", 3, 40),
        "Storage":    ("Storage", 20, 200),
        "Art":        ("Art Supply", 5, 60),
    }
}

FIRST_NAMES = ["Erik", "Anna", "Lars", "Maria", "Johan", "Emma",
               "Anders", "Sofia", "Mikael", "Lina", "Karl", "Sara",
               "Nils", "Karin", "Peter", "Helena", "Magnus", "Ingrid"]
LAST_NAMES  = ["Johansson", "Andersson", "Karlsson", "Nilsson", "Eriksson",
               "Larsson", "Olsson", "Persson", "Svensson", "Gustafsson",
               "Pettersson", "Jonsson", "Lindstrom", "Berg", "Holm"]


def random_date(start, end):
    delta = end - start
    return start + timedelta(days=random.randint(0, delta.days))


def generate_customers(n=1000):
    records = []
    for i in range(1, n + 1):
        country = random.choice(COUNTRIES)
        city    = random.choice(CITIES[country])
        records.append({
            "customer_id":   i,
            "customer_name": f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}",
            "country":       country,
            "city":          city,
            "signup_date":   random_date(datetime(2020, 1, 1),
                                          datetime(2021, 12, 31)).strftime("%Y-%m-%d"),
            "segment":       random.choice(SEGMENTS),
        })
    return pd.DataFrame(records)


def generate_products():
    records = []
    pid = 1
    for category, subcats in CATEGORIES.items():
        for subcat, (prefix, price_min, price_max) in subcats.items():
            for j in range(1, random.randint(15, 25) + 1):
                records.append({
                    "product_id":   f"PROD-{pid:04d}",
                    "product_name": f"{prefix} Model {j}",
                    "category":     category,
                    "sub_category": subcat,
                    "unit_price":   round(random.uniform(price_min, price_max), 2),
                })
                pid += 1
    return pd.DataFrame(records)


def generate_orders(customers, products, n_orders=5000):
    orders      = []
    order_items = []
    start = datetime(2021, 1, 1)
    end   = datetime(2023, 12, 31)

    # Weight customers by segment - Corporate orders more frequently
    seg_weights = {"Consumer": 0.5, "Corporate": 0.35, "Home Office": 0.15}
    cust_weights = customers["segment"].map(seg_weights).values
    cust_weights = cust_weights / cust_weights.sum()

    for i in range(1, n_orders + 1):
        order_id    = f"ORD-{i:05d}"
        customer    = customers.sample(1, weights=cust_weights).iloc[0]
        order_date  = random_date(start, end)
        ship_days   = {"Standard Class": 5, "Second Class": 3,
                       "First Class": 2, "Same Day": 0}
        ship_mode   = random.choice(SHIP_MODES)
        ship_date   = order_date + timedelta(days=ship_days[ship_mode]
                                              + random.randint(0, 2))

        orders.append({
            "order_id":    order_id,
            "customer_id": int(customer["customer_id"]),
            "order_date":  order_date.strftime("%Y-%m-%d"),
            "ship_date":   ship_date.strftime("%Y-%m-%d"),
            "ship_mode":   ship_mode,
        })

        # 1-5 items per order
        n_items  = random.randint(1, 5)
        products_sample = products.sample(n_items)
        for _, prod in products_sample.iterrows():
            qty      = random.randint(1, 10)
            discount = random.choice([0, 0, 0, 0.1, 0.15, 0.2, 0.3])
            price    = prod["unit_price"]
            revenue  = round(qty * price * (1 - discount), 2)
            # Profit margin varies by category
            margin   = {"Technology": 0.15, "Furniture": 0.10,
                        "Office Supplies": 0.25}.get(prod["category"], 0.15)
            profit   = round(revenue * margin * random.uniform(0.5, 1.5), 2)

            order_items.append({
                "order_id":   order_id,
                "product_id": prod["product_id"],
                "quantity":   qty,
                "unit_price": price,
                "discount":   discount,
                "revenue":    revenue,
                "profit":     profit,
            })

    return pd.DataFrame(orders), pd.DataFrame(order_items)


def load_to_sqlite(customers, products, orders, order_items):
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur  = conn.cursor()

    with open(SQL_PATH, "r") as f:
        cur.executescript(f.read())

    customers.to_sql("customers",   conn, if_exists="append", index=False)
    products.to_sql("products",     conn, if_exists="append", index=False)
    orders.to_sql("orders",         conn, if_exists="append", index=False)
    order_items.to_sql("order_items", conn, if_exists="append", index=False)

    conn.commit()
    conn.close()


def main():
    print("=" * 55)
    print("SQL ANALYTICS PORTFOLIO - DATABASE GENERATION")
    print("=" * 55)

    print("\nGenerating customers...")
    customers = generate_customers(1000)
    print(f"  {len(customers):,} customers")

    print("Generating products...")
    products = generate_products()
    print(f"  {len(products):,} products")

    print("Generating orders and order items...")
    orders, order_items = generate_orders(customers, products, 5000)
    print(f"  {len(orders):,} orders")
    print(f"  {len(order_items):,} order items")

    print("\nLoading to SQLite...")
    load_to_sqlite(customers, products, orders, order_items)

    print(f"\n✓ Database created: {DB_PATH}")
    print(f"\nTable sizes:")
    conn = sqlite3.connect(DB_PATH)
    for table in ["customers", "products", "orders", "order_items"]:
        count = pd.read_sql(f"SELECT COUNT(*) as n FROM {table}", conn).iloc[0, 0]
        print(f"  {table:<15}: {count:,} rows")
    conn.close()
    print(f"\n[NEXT] Run: python src/run_queries.py")


if __name__ == "__main__":
    main()
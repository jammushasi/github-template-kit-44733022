"""Generates synthetic sample data. No real personal or confidential data is used."""

import csv
import random
from pathlib import Path

random.seed(42)
OUT = Path(__file__).parent
SUPPLIERS = ["Northwind Traders", "Bluepeak Supplies", "Sunrise Wholesale",
             "Greenleaf Distributors", "Apex Industrial", "Metro Essentials"]
ITEMS = ["Notebook A5", "Ballpoint Pen", "Stapler", "A4 Paper Ream", "USB-C Cable",
         "Wireless Mouse", "LED Desk Lamp", "Whiteboard Marker", "File Folder", "Sticky Notes"]
HEADER = ["sku", "product_name", "supplier", "stock_on_hand",
          "avg_daily_sales", "lead_time_days", "unit_cost"]

rows = []
for i in range(1, 201):  # 200 rows
    avg = round(random.uniform(0.5, 30), 1)
    lead = random.randint(3, 21)
    stock = random.randint(0, int(avg * (lead + 14)))
    rows.append([
        f"SKU-{i:04d}",
        f"{random.choice(ITEMS)} ({random.choice(['Standard', 'Premium', 'Eco'])})",
        random.choice(SUPPLIERS),
        stock,
        avg,
        lead,
        round(random.uniform(20, 900), 2),
    ])

with open(OUT / "inventory.csv", "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows([HEADER, *rows])

# Edge cases for testing: zero sales, negative stock, blank supplier, non-numeric value
edge = [
    ["SKU-E001", "Zero Sales Item", "Northwind Traders", 40, 0, 7, 120.0],
    ["SKU-E002", "Negative Stock Item", "Bluepeak Supplies", -5, 4, 10, 85.5],
    ["SKU-E003", "Blank Supplier Item", "", 10, 2, 5, 60.0],
    ["SKU-E004", "Non-numeric Stock Item", "Sunrise Wholesale", "abc", 3, 6, 45.0],
]
with open(OUT / "edge_cases.csv", "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows([HEADER, *edge])

print("Wrote data/inventory.csv (200 rows) and data/edge_cases.csv (4 rows)")

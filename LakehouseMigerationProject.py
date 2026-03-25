import os
from datetime import datetime, timedelta
import numpy as np
import pandas as pd

def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)

def write_batch(df_map: dict, out_dir: str) -> None:
    ensure_dir(out_dir)
    for name, df in df_map.items():
        df.to_csv(os.path.join(out_dir, f"{name}.csv"), index=False)

def make_date_dim(start="2022-01-01", end="2025-12-31") -> pd.DataFrame:
    dates = pd.date_range(start=start, end=end, freq="D")
    df = pd.DataFrame({
        "date_id": np.arange(1, len(dates) + 1),
        "date": dates.date,
        "year": dates.year,
        "month": dates.month,
        "day": dates.day,
        "weekofyear": dates.isocalendar().week.astype(int),
    })
    return df

def generate_initial(seed=7,
                     n_customers=50_000,
                     n_products=10_000,
                     n_orders=1_000_000) -> dict:
    rng = np.random.default_rng(seed)
    now = datetime(2025, 1, 1, 0, 0, 0)

    regions = np.array(["west", "midwest", "south", "northeast"])
    statuses = np.array(["completed", "cancelled", "refunded", "pending"])

    customers = pd.DataFrame({
        "customer_id": np.arange(1, n_customers + 1),
        "region": rng.choice(regions, size=n_customers, replace=True),
        "signup_date": (pd.to_datetime("2022-01-01") +
                        pd.to_timedelta(rng.integers(0, 900, size=n_customers), unit="D")).date,
        "updated_at": (now - timedelta(days=1)).isoformat(sep=" ")
    })

    products = pd.DataFrame({
        "product_id": np.arange(1, n_products + 1),
        "category": rng.choice(["A", "B", "C", "D", "E"], size=n_products, replace=True),
        "price": np.round(rng.uniform(5, 500, size=n_products), 2),
        "updated_at": (now - timedelta(days=1)).isoformat(sep=" ")
    })

    date_dim = make_date_dim()
    # Pick random date_id for orders
    date_ids = rng.integers(1, len(date_dim) + 1, size=n_orders)

    qty = rng.integers(1, 6, size=n_orders)
    product_ids = rng.integers(1, n_products + 1, size=n_orders)
    customer_ids = rng.integers(1, n_customers + 1, size=n_orders)

    # Amount derived from product price * qty (join-like, but fast approximate)
    # Use product prices array for lookup
    price_lookup = products.set_index("product_id")["price"].to_dict()
    prices = np.array([price_lookup[int(pid)] for pid in product_ids])
    amount = np.round(prices * qty, 2)

    orders = pd.DataFrame({
        "order_id": np.arange(1, n_orders + 1),
        "customer_id": customer_ids,
        "product_id": product_ids,
        "date_id": date_ids,
        "qty": qty,
        "amount": amount,
        "status": rng.choice(statuses, size=n_orders, replace=True, p=[0.82, 0.10, 0.03, 0.05]),
        "updated_at": (now - timedelta(days=1)).isoformat(sep=" ")
    })

    return {
        "dim_customers": customers,
        "dim_products": products,
        "dim_date": date_dim,
        "fact_orders": orders
    }

def apply_changes(batch_num: int,
                  data: dict,
                  seed=7,
                  new_orders=50_000,
                  update_customers=2_000,
                  update_orders=5_000) -> dict:
    """
    Simulate incremental change:
    - add new orders
    - update some customers (region changes)
    - update some orders (status changes)
    """
    rng = np.random.default_rng(seed + batch_num)
    ts = (datetime(2025, 1, 1) + timedelta(days=batch_num)).isoformat(sep=" ")

    customers = data["dim_customers"].copy()
    products = data["dim_products"].copy()
    date_dim = data["dim_date"].copy()
    orders = data["fact_orders"].copy()

    # Update some customers
    cust_ids = rng.choice(customers["customer_id"].values, size=update_customers, replace=False)
    new_regions = rng.choice(["west", "midwest", "south", "northeast"], size=update_customers, replace=True)
    customers.loc[customers["customer_id"].isin(cust_ids), "region"] = new_regions
    customers.loc[customers["customer_id"].isin(cust_ids), "updated_at"] = ts

    # Update some orders (status flips)
    order_ids = rng.choice(orders["order_id"].values, size=update_orders, replace=False)
    statuses = np.array(["completed", "cancelled", "refunded", "pending"])
    orders.loc[orders["order_id"].isin(order_ids), "status"] = rng.choice(statuses, size=update_orders, replace=True)
    orders.loc[orders["order_id"].isin(order_ids), "updated_at"] = ts

    # Add new orders
    n_customers = customers["customer_id"].max()
    n_products = products["product_id"].max()
    next_order_id = int(orders["order_id"].max()) + 1

    date_ids = rng.integers(1, len(date_dim) + 1, size=new_orders)
    qty = rng.integers(1, 6, size=new_orders)
    product_ids = rng.integers(1, n_products + 1, size=new_orders)
    customer_ids = rng.integers(1, n_customers + 1, size=new_orders)

    price_lookup = products.set_index("product_id")["price"].to_dict()
    prices = np.array([price_lookup[int(pid)] for pid in product_ids])
    amount = np.round(prices * qty, 2)

    new_orders_df = pd.DataFrame({
        "order_id": np.arange(next_order_id, next_order_id + new_orders),
        "customer_id": customer_ids,
        "product_id": product_ids,
        "date_id": date_ids,
        "qty": qty,
        "amount": amount,
        "status": rng.choice(statuses, size=new_orders, replace=True, p=[0.82, 0.10, 0.03, 0.05]),
        "updated_at": ts
    })

    orders = pd.concat([orders, new_orders_df], ignore_index=True)

    return {
        "dim_customers": customers,
        "dim_products": products,
        "dim_date": date_dim,
        "fact_orders": orders
    }

if __name__ == "__main__":
    # Export next to this script so it works regardless of cwd
    script_dir = os.path.dirname(os.path.abspath(__file__))
    exports_base = os.path.join(script_dir, "exports")

    # 1) Initial full dump
    base = generate_initial(n_orders=300_000)  # reduce for local dev; scale up later
    write_batch(base, os.path.join(exports_base, "batch_000"))

    # 2) Two incremental export batches
    b1 = apply_changes(1, base, new_orders=20_000, update_customers=1_000, update_orders=2_000)
    write_batch(b1, os.path.join(exports_base, "batch_001"))

    b2 = apply_changes(2, b1, new_orders=20_000, update_customers=1_000, update_orders=2_000)
    write_batch(b2, os.path.join(exports_base, "batch_002"))

    print("Wrote exports to:", exports_base)

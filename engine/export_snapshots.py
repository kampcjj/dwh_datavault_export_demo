import sqlite3
import pandas as pd
import os
from config.settings import DB_PATH


def export_snapshots(snapshot_label, snapshot_time):
    """Exporteert per snapshot-dag de actuele customers en orders (as-of)."""
    with sqlite3.connect(DB_PATH) as conn:
        out_dir = f"data/snapshots/{snapshot_label}"
        os.makedirs(out_dir, exist_ok=True)

        # --- CUSTOMERS ------------------------------------------------------
        q_customers = f"""
        WITH latest AS (
            SELECT customer_business_key, MAX(load_dts) AS latest_load
            FROM sat_customer_details
            WHERE load_dts <= '{snapshot_time.isoformat()}'
            GROUP BY customer_business_key
        )
        SELECT s.customer_business_key AS customer_id,
               s.name, s.city, s.country, s.load_dts
        FROM sat_customer_details s
        JOIN latest l
          ON s.customer_business_key = l.customer_business_key
         AND s.load_dts = l.latest_load
        ORDER BY s.customer_business_key;
        """
        df_cust = pd.read_sql_query(q_customers, conn)
        df_cust.to_csv(f"{out_dir}/customers_snapshot.csv", index=False)

        # --- ORDERS ---------------------------------------------------------
        q_orders = f"""
        WITH latest_sat AS (
            SELECT order_business_key, MAX(load_dts) AS latest_load
            FROM sat_order_details
            WHERE load_dts <= '{snapshot_time.isoformat()}'
            GROUP BY order_business_key
        ),
        unique_link AS (
            SELECT order_business_key,
                   MIN(customer_business_key) AS customer_business_key
            FROM link_customer_order
            GROUP BY order_business_key
        )
        SELECT s.order_business_key AS order_id,
               s.order_date,
               s.total,
               ul.customer_business_key AS customer_id,
               s.load_dts
        FROM sat_order_details s
        JOIN latest_sat ls
          ON s.order_business_key = ls.order_business_key
         AND s.load_dts = ls.latest_load
        LEFT JOIN unique_link ul
          ON ul.order_business_key = s.order_business_key
        ORDER BY s.order_business_key;
        """
        df_orders = pd.read_sql_query(q_orders, conn)
        df_orders.to_csv(f"{out_dir}/orders_snapshot.csv", index=False)

    print(
        f"Snapshot {snapshot_label} saved: "
        f"{len(df_cust)} customers, {len(df_orders)} orders."
    )

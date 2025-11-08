import pandas as pd
import hashlib
from config.db_connection import get_connection


def hash_row(row, cols):
    """Genereert een SHA256-hash over opgegeven kolommen."""
    concat = "|".join([str(row[c]).strip() if pd.notna(row[c]) else "" for c in cols])
    return hashlib.sha256(concat.encode()).hexdigest()


def build_data_vault(day_path, load_time):
    conn = get_connection()
    cur = conn.cursor()

    # Tabellen aanmaken
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS hub_customer (
        customer_business_key INTEGER PRIMARY KEY,
        record_source TEXT,
        load_dts TEXT
    );

    CREATE TABLE IF NOT EXISTS sat_customer_details (
        customer_business_key INTEGER,
        name TEXT,
        city TEXT,
        country TEXT,
        row_hash TEXT,
        record_source TEXT,
        load_dts TEXT
    );

    CREATE TABLE IF NOT EXISTS hub_order (
        order_business_key INTEGER PRIMARY KEY,
        record_source TEXT,
        load_dts TEXT
    );

    CREATE TABLE IF NOT EXISTS sat_order_details (
        order_business_key INTEGER,
        order_date TEXT,
        total REAL,
        row_hash TEXT,
        record_source TEXT,
        load_dts TEXT
    );

    CREATE TABLE IF NOT EXISTS link_customer_order (
        customer_business_key INTEGER,
        order_business_key INTEGER,
        record_source TEXT,
        load_dts TEXT
    );
    """)

    # --- CUSTOMERS ----------------------------------------------------------
    try:
        df_cust = pd.read_csv(
            f"{day_path}/customers.csv",
            sep=",",
            header=0,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8",
        )
    except Exception as e:
        raise ValueError(f"Fout bij inlezen customers.csv uit {day_path}: {e}")

    if len(df_cust) > 0:
        df_cust["customer_id"] = df_cust["customer_id"].astype(int)
        for col in ["name", "city", "country"]:
            df_cust[col] = df_cust[col].astype(str).str.strip()

        df_cust["row_hash"] = df_cust.apply(lambda r: hash_row(r, ["name", "city", "country"]), axis=1)

        print(f"Brondata customers ({len(df_cust)} records uit {day_path}):")
        print(df_cust.head(3))

        hubs, sats = 0, 0

        for _, row in df_cust.iterrows():
            cid = int(row["customer_id"])
            name, city, country, row_hash = row["name"], row["city"], row["country"], row["row_hash"]

            cur.execute("""
                INSERT OR IGNORE INTO hub_customer (customer_business_key, record_source, load_dts)
                VALUES (?, ?, ?)
            """, (cid, "source_system", load_time.isoformat()))
            if cur.rowcount > 0:
                hubs += 1

            last = cur.execute("""
                SELECT row_hash FROM sat_customer_details
                WHERE customer_business_key = ?
                ORDER BY load_dts DESC LIMIT 1
            """, (cid,)).fetchone()

            if not last or last[0] != row_hash:
                cur.execute("""
                    INSERT INTO sat_customer_details
                        (customer_business_key, name, city, country,
                         row_hash, record_source, load_dts)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (cid, name, city, country, row_hash,
                      "source_system", load_time.isoformat()))
                sats += 1

        print(f"Loaded {len(df_cust)} customers: {hubs} hubs, {sats} satellites")

    # --- ORDERS -------------------------------------------------------------
    try:
        df_orders = pd.read_csv(
            f"{day_path}/orders.csv",
            sep=",",
            header=0,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8",
        )
    except FileNotFoundError:
        print(f"Geen orders.csv in {day_path} — wordt overgeslagen.")
        df_orders = pd.DataFrame()

    if not df_orders.empty:
        df_orders["order_id"] = df_orders["order_id"].astype(int)
        df_orders["customer_id"] = df_orders["customer_id"].astype(int)
        df_orders["order_date"] = df_orders["order_date"].astype(str).str.strip()
        df_orders["total"] = df_orders["total"].astype(float)

        df_orders["row_hash"] = df_orders.apply(lambda r: hash_row(r, ["order_date", "total"]), axis=1)

        print(f"Brondata orders ({len(df_orders)} records uit {day_path}):")
        print(df_orders.head(3))

        hubs, sats, links = 0, 0, 0

        for _, row in df_orders.iterrows():
            oid = int(row["order_id"])
            cid = int(row["customer_id"])
            order_date = row["order_date"]
            total = row["total"]
            row_hash = row["row_hash"]

            # Hub order
            cur.execute("""
                INSERT OR IGNORE INTO hub_order (order_business_key, record_source, load_dts)
                VALUES (?, ?, ?)
            """, (oid, "source_system", load_time.isoformat()))
            if cur.rowcount > 0:
                hubs += 1

            # Link customer-order
            cur.execute("""
                INSERT OR IGNORE INTO link_customer_order
                    (customer_business_key, order_business_key, record_source, load_dts)
                VALUES (?, ?, ?, ?)
            """, (cid, oid, "source_system", load_time.isoformat()))
            if cur.rowcount > 0:
                links += 1

            # Satellite order details
            last = cur.execute("""
                SELECT row_hash FROM sat_order_details
                WHERE order_business_key = ?
                ORDER BY load_dts DESC LIMIT 1
            """, (oid,)).fetchone()

            if not last or last[0] != row_hash:
                cur.execute("""
                    INSERT INTO sat_order_details
                        (order_business_key, order_date, total,
                         row_hash, record_source, load_dts)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (oid, order_date, total, row_hash, "source_system", load_time.isoformat()))
                sats += 1

        print(f"Loaded {len(df_orders)} orders: {hubs} hubs, {links} links, {sats} satellites")

    conn.commit()
    conn.close()

import pandas as pd
import sqlite3
from config.db_connection import get_connection

def load_source_data():
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript(open("sql/init_source.sql").read())
    conn.commit()

    for table, file in [("customers","data/source/customers.csv"),
                        ("orders","data/source/orders.csv")]:
        df = pd.read_csv(file)
        df.to_sql(table, conn, if_exists="replace", index=False)
    print("Loaded source data.")
    conn.close()

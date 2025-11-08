import sqlite3
from config.settings import DB_PATH


def get_connection(for_pandas: bool = False):
    """Retourneert een SQLite-verbinding.
       Gebruik for_pandas=True bij pd.read_sql_query().
    """
    # open volledig nieuwe verbinding
    conn = sqlite3.connect(DB_PATH)
    if not for_pandas:
        # alleen bij 'normaal' gebruik row_factory aan
        conn.row_factory = sqlite3.Row
    return conn

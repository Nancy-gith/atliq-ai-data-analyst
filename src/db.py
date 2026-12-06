"""Database helpers: connect to MySQL and run SQL queries.

Settings come from the .env file. The password is never printed or logged.
"""

import os
from functools import lru_cache

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

# Read the .env file and put its values into environment variables.
load_dotenv()


@lru_cache(maxsize=1)
def get_engine():
    """Create the SQLAlchemy engine once and reuse it on every later call."""
    # Stop early with a clear message if a required setting is missing.
    # Only the variable NAMES are shown, never their values.
    required = ["DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME"]
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError(f"Missing settings in .env: {', '.join(missing)}")

    # URL.create escapes special characters (like @ : / #) in the password,
    # so we never have to build the connection string by hand.
    url = URL.create(
        drivername="mysql+pymysql",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", "3306")),
        database=os.getenv("DB_NAME"),
    )

    # pool_pre_ping checks a connection is still alive before using it.
    return create_engine(url, pool_pre_ping=True)


def run_query(sql):
    """Run a SQL query and return the result as a pandas DataFrame."""
    # "with" opens a connection and always gives it back to the pool afterwards.
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn)


def test_connection():
    """Check we can read from both databases and print the row counts."""
    # Fully-qualified names (database.table) because the data is split
    # across two databases on the same MySQL server.
    checks = {
        "gdb041.dim_customer": "SELECT COUNT(*) FROM gdb041.dim_customer",
        "gdb056.gross_price": "SELECT COUNT(*) FROM gdb056.gross_price",
    }
    for table, sql in checks.items():
        count = run_query(sql).iloc[0, 0]  # first row, first column
        print(f"{table}: {count:,} rows")
    print("Connection OK")

"""Read the database structure (tables, columns, types) as compact text for the LLM.

Only names and data types are read here, never the actual rows.
"""

from functools import lru_cache

from src.db import run_query

# The two databases our data lives in.
DATABASES = ("gdb041", "gdb056")


@lru_cache(maxsize=1)
def get_schema_text():
    """Return one line per table, e.g.
    gdb041.dim_customer(customer_code varchar, customer varchar, ...)

    Cached: the schema is read from MySQL only once per run.
    """
    # information_schema.columns is MySQL's built-in list of every column.
    # Lower-case aliases so the DataFrame column names are predictable.
    sql = """
        SELECT table_schema AS db,
               table_name   AS tbl,
               column_name  AS col,
               data_type    AS dtype
        FROM information_schema.columns
        WHERE table_schema IN ('gdb041', 'gdb056')
        ORDER BY table_schema, table_name, ordinal_position
    """
    df = run_query(sql)

    # Group the columns by table and build "db.table(col type, col type, ...)".
    lines = []
    for (db, tbl), cols in df.groupby(["db", "tbl"], sort=False):
        col_list = ", ".join(f"{c} {t}" for c, t in zip(cols["col"], cols["dtype"]))
        lines.append(f"{db}.{tbl}({col_list})")
    return "\n".join(lines)

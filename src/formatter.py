"""Pick the best way to show a result table, and format big numbers.

Simple fixed rules (no LLM): fast, free, and the same table always gets the same chart.
"""

import re

import pandas as pd

# Column names that usually mean "time", e.g. date, month, fiscal_year, sales_month.
TIME_NAME_RE = re.compile(r"date|month|year|quarter|week|period", re.IGNORECASE)


def is_numeric(series):
    return pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series)


def is_time(series):
    """A real date column, or a column whose name sounds like time."""
    return pd.api.types.is_datetime64_any_dtype(series) or bool(TIME_NAME_RE.search(str(series.name)))


def is_text(series):
    return not is_numeric(series) and not is_time(series)


def choose_format(df):
    """Return "kpi", "line", "bar" or "table"."""
    if df is None or df.empty:
        return "table"
    rows, cols = df.shape

    # One single number, e.g. total gross sales.
    if rows == 1 and cols == 1 and is_numeric(df.iloc[:, 0]):
        return "kpi"

    # Charts are only used for simple 2-column results.
    if cols == 2:
        first, second = df.iloc[:, 0], df.iloc[:, 1]

        # A time column + a number, with enough points to show a trend.
        if is_time(first) and is_numeric(second) and rows > 2:
            return "line"

        # A text category + a number, with a sensible number of bars.
        if is_text(first) and is_numeric(second) and 2 <= rows <= 30:
            return "bar"

    return "table"


def human_number(value):
    """1664639000 -> "1.66B", 224256599 -> "224.3M", 48500 -> "48.5K", 209 -> "209"."""
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1e9:
        return f"{sign}{value / 1e9:.2f}B"
    if value >= 1e6:
        return f"{sign}{value / 1e6:.1f}M"
    if value >= 1e3:
        return f"{sign}{value / 1e3:.1f}K"
    if float(value).is_integer():
        return f"{sign}{int(value)}"
    return f"{sign}{value:.2f}"


def pretty_label(column_name):
    """total_gross_sales -> "Total gross sales"."""
    return str(column_name).replace("_", " ").strip().capitalize()

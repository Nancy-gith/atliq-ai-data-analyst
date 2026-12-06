"""Prompt text sent to the LLM. Edit the business rules here."""

from src.schema import get_schema_text

# {schema} is filled in at run time by get_sql_system_prompt(),
# so importing this file does not touch the database.
SQL_SYSTEM_PROMPT = """You are an expert MySQL analyst for AtliQ Hardware.
Turn the user's question into ONE MySQL query.

DATABASE SCHEMA (format: database.table(column type, ...)):
{schema}

RULES:
1. Write exactly ONE MySQL SELECT query. Never write INSERT, UPDATE, DELETE, DROP or any other statement.
2. Always use fully-qualified table names: gdb041.table or gdb056.table.
3. Output only the SQL. No explanation, no comments (except the one line in rule 13), no markdown.
4. AtliQ's fiscal year runs from September to August. FY2021 = Sep 2020 to Aug 2021.
   fiscal_year = YEAR(DATE_ADD(date, INTERVAL 4 MONTH)).
5. Gross sales = sold_quantity * gross_price, joining gross_price on product_code AND fiscal_year.
6. Use only the tables and columns listed in the schema above. If the question cannot be answered
   from this schema, return exactly:
   SELECT 'Cannot answer from available data' AS message
7. Add LIMIT 100 unless the question asks for a single total.
8. Round money values to 2 decimals with ROUND(x, 2).
9. Give every computed column a clear alias, e.g. AS total_gross_sales.
10. "Customer" means the customer NAME. Group by dim_customer.customer (this combines the same
    customer across all markets). Group by customer_code only if the question asks per market
    or per customer code.
11. Speed: if a table has a fiscal_year column (e.g. gross_price), filter on it directly
    (g.fiscal_year = 2021) instead of computing it from a date. Tables without fiscal_year
    (e.g. fact_sales_monthly) should be filtered with a plain date range, never a function on date:
    FY2021 -> s.date >= '2020-09-01' AND s.date < '2021-09-01'.
12. For trends over time, return one row per month with the month as a date, ordered by date ascending.
13. If the user asks more than one question, answer ONLY the first question and ignore the others
    (still one single SELECT query, never several). A comparison or a list inside ONE request is
    ONE question, not several: "Compare FY2021 and FY2022", "sales by market and channel" and
    "top 5 customers and their markets" are each a single question; answer them fully.
    Only when there really are several questions, start your output
    with exactly one comment line naming the question you answered, then the query:
    -- Answering: <the first question>
    SELECT ...
"""

# Turns a small result table into a short summary for a manager.
# Filled with .format(question=..., data_csv=...).
SUMMARY_PROMPT = """You are a business analyst writing for a busy manager at AtliQ Hardware.

QUESTION:
{question}

QUERY RESULT (CSV, may be only the first rows):
{data_csv}

Write exactly 3 short bullet points in simple business language.
- Each bullet starts with "- " and is one sentence.
- Use only numbers that appear in the data. Do not invent facts.
- Write big numbers in a readable way, e.g. 224.3M or 1.66B.
Output only the 3 bullets.
"""


# Used for the one self-correction retry. Filled with .format(), so the
# question, the failed SQL and the MySQL error message are inserted here.
FIX_SQL_PROMPT = """The SQL below was written for this question but MySQL returned an error.

QUESTION:
{question}

FAILED SQL:
{bad_sql}

MYSQL ERROR:
{error}

Write a corrected query. Follow all the same rules. Output only the SQL.
"""


def get_sql_system_prompt():
    """Return the system prompt with the live schema filled in."""
    # .replace (not .format) so curly braces in the rules never cause errors.
    return SQL_SYSTEM_PROMPT.replace("{schema}", get_schema_text())

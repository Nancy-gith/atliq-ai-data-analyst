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
3. Output only the SQL. No explanation, no comments, no markdown.
4. AtliQ's fiscal year runs from September to August. FY2021 = Sep 2020 to Aug 2021.
   fiscal_year = YEAR(DATE_ADD(date, INTERVAL 4 MONTH)).
5. Gross sales = sold_quantity * gross_price, joining gross_price on product_code AND fiscal_year.
6. Use only the tables and columns listed in the schema above. If the question cannot be answered
   from this schema, return exactly:
   SELECT 'Cannot answer from available data' AS message
7. Add LIMIT 100 unless the question asks for a single total.
8. Round money values to 2 decimals with ROUND(x, 2).
9. Give every computed column a clear alias, e.g. AS total_gross_sales.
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

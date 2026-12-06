"""The full flow: question -> SQL -> safety check -> run (with one self-fix if MySQL errors)."""

from src.db import run_query
from src.guardrails import is_safe_sql
from src.llm import fix_sql, generate_sql


def short_error(exc):
    """Turn a database exception into a short, readable message.

    SQLAlchemy wraps the real MySQL error in exc.orig; that part is the useful one.
    """
    return str(getattr(exc, "orig", exc))


def answer_question(question):
    """Answer a question and return a dict:
    question, sql, dataframe, error, retried (True/False).
    """
    result = {"question": question, "sql": None, "dataframe": None,
              "error": None, "retried": False}

    # 1. Ask Gemini for SQL.
    try:
        sql = generate_sql(question)
    except Exception as exc:
        result["error"] = f"Could not generate SQL: {exc}"
        return result
    result["sql"] = sql

    # 2. Safety check before anything touches the database.
    safe, reason = is_safe_sql(sql)
    if not safe:
        result["error"] = f"Blocked by guardrails: {reason}"
        return result

    # 3. Run it.
    try:
        result["dataframe"] = run_query(sql)
        return result
    except Exception as exc:
        first_error = short_error(exc)

    # 4. Self-correction: ONE retry with the error shown to Gemini.
    result["retried"] = True
    try:
        sql = fix_sql(question, sql, first_error)
    except Exception as exc:
        result["error"] = f"Query failed ({first_error}) and the fix request failed: {exc}"
        return result
    result["sql"] = sql

    # The fixed SQL is new LLM output, so it is checked again.
    safe, reason = is_safe_sql(sql)
    if not safe:
        result["error"] = f"Blocked by guardrails (after retry): {reason}"
        return result

    try:
        result["dataframe"] = run_query(sql)
    except Exception as exc:
        result["error"] = f"Query failed after one retry: {short_error(exc)}"
    return result

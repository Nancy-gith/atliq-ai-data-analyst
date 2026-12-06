"""The full flow: question -> SQL -> safety check -> run (one self-fix if MySQL errors) -> summary."""

import re

from src.db import run_query
from src.guardrails import is_safe_sql
from src.llm import fix_sql, generate_sql, summarize


def short_error(exc):
    """Turn a database exception into a short, readable message.

    SQLAlchemy wraps the real MySQL error in exc.orig; that part is the useful one.
    """
    return str(getattr(exc, "orig", exc))


def split_answering_line(sql):
    """Take out the optional first line "-- Answering: <question>" (prompt rule 13).

    Returns (sql_without_that_line, answered_question or None).
    """
    match = re.match(r"\s*--\s*Answering:\s*(.+?)\s*(?:\n|$)", sql, re.IGNORECASE)
    if not match:
        return sql, None
    return sql[match.end():].strip(), match.group(1)


def has_real_data(df):
    """True if the result has rows worth summarising (not empty, not a "Cannot answer" message)."""
    return df is not None and not df.empty and list(df.columns) != ["message"]


def make_summary(question, df):
    """Return 3 summary bullets (1 Gemini call). Raises an error if it fails."""
    return summarize(question, df)


def add_summary(result):
    """Add an executive summary if there is real data. If it fails, skip it quietly."""
    if not has_real_data(result["dataframe"]):
        return
    try:
        result["summary"] = make_summary(result["question"], result["dataframe"])
    except Exception:
        result["summary"] = None  # the answer is still useful without a summary


def answer_question(question, with_summary=False):
    """Answer a question and return a dict:
    question, sql, dataframe, error, retried (True/False), summary (list of bullets or None),
    answered_question (the first question, if the user asked several; else None).

    with_summary=False (default) uses 1 Gemini call; True adds 1 more for the summary.
    """
    result = {"question": question, "sql": None, "dataframe": None,
              "error": None, "retried": False, "summary": None, "answered_question": None}

    # 1. Ask Gemini for SQL.
    try:
        sql = generate_sql(question)
    except Exception as exc:
        result["error"] = f"Could not generate SQL: {exc}"
        return result
    # If several questions were asked, Gemini names the one it answered (rule 13).
    sql, result["answered_question"] = split_answering_line(sql)
    result["sql"] = sql

    # 2. Safety check before anything touches the database.
    safe, reason = is_safe_sql(sql)
    if not safe:
        result["error"] = f"Blocked by guardrails: {reason}"
        return result

    # 3. Run it.
    try:
        result["dataframe"] = run_query(sql)
        if with_summary:
            add_summary(result)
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
    # The fixed SQL may repeat the "-- Answering:" line: take it out again.
    sql, answered_again = split_answering_line(sql)
    result["answered_question"] = result["answered_question"] or answered_again
    result["sql"] = sql

    # The fixed SQL is new LLM output, so it is checked again.
    safe, reason = is_safe_sql(sql)
    if not safe:
        result["error"] = f"Blocked by guardrails (after retry): {reason}"
        return result

    try:
        result["dataframe"] = run_query(sql)
        if with_summary:
            add_summary(result)
    except Exception as exc:
        result["error"] = f"Query failed after one retry: {short_error(exc)}"
    return result

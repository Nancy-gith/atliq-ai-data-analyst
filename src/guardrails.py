"""Check that SQL from the LLM is a single, read-only SELECT before we run it.

This is a safety net in code. The prompt rules alone are not security.
"""

import re

# Words that must never appear in our SQL (as whole words, any case).
BLOCKED_WORDS = [
    "DELETE", "DROP", "UPDATE", "INSERT", "ALTER", "TRUNCATE", "CREATE",
    "REPLACE", "GRANT", "REVOKE", "RENAME", "LOAD", "SLEEP", "BENCHMARK",
]
BLOCKED_WORDS_RE = re.compile(r"\b(" + "|".join(BLOCKED_WORDS) + r")\b", re.IGNORECASE)

# Writing query results to a file on the server.
INTO_FILE_RE = re.compile(r"\bINTO\s+(OUTFILE|DUMPFILE)\b", re.IGNORECASE)

# Finds, in one pass from left to right, either a quoted text or a comment:
#   'text'  "text"  `name`  /* comment */  -- comment  # comment
# Doing it in one pass matters: a quote inside a comment, or a comment
# marker inside a quote, is then handled correctly.
TOKEN_RE = re.compile(
    r"""
      '(?:[^'\\]|\\.)*'          # 'single-quoted text'
    | "(?:[^"\\]|\\.)*"          # "double-quoted text"
    | `[^`]*`                    # `backtick name`
    | /\*.*?\*/                  # /* block comment */
    | --(?=\s|$)[^\n]*           # -- line comment (MySQL needs a space after --)
    | \#[^\n]*                   # # line comment
    """,
    re.VERBOSE | re.DOTALL,
)


def clean_for_check(sql):
    """Remove comments and blank out quoted text, so only real SQL keywords remain.

    Returns (cleaned_sql, problem). problem is "" if all is fine.
    """
    problem = ""

    def replace(match):
        nonlocal problem
        token = match.group(0)
        if token.startswith("/*!"):
            # MySQL RUNS the code inside /*! ... */, so it is not a real comment.
            problem = "MySQL executable comments (/*! ... */) are not allowed."
        if token[0] in "'\"`":
            return "''"  # keep a placeholder so the SQL shape stays the same
        return " "  # a comment becomes a space

    cleaned = TOKEN_RE.sub(replace, sql)
    return cleaned, problem


def is_safe_sql(sql):
    """Return (True, "") if the SQL looks safe to run, else (False, reason)."""
    if not sql or not sql.strip():
        return False, "Empty SQL."

    cleaned, problem = clean_for_check(sql)
    if problem:
        return False, problem

    # An unclosed quote or comment would leave these behind: refuse to guess.
    if "/*" in cleaned or "'" in cleaned.replace("''", "") or '"' in cleaned:
        return False, "Unclosed quote or comment."

    cleaned = cleaned.strip()

    # 1. Must be a read query.
    if not re.match(r"^\(?\s*(SELECT|WITH)\b", cleaned, re.IGNORECASE):
        return False, "Only SELECT (or WITH ... SELECT) queries are allowed."

    # 2. Only one statement: a ; is allowed only at the very end.
    if ";" in cleaned.rstrip(";").rstrip():
        return False, "Only one SQL statement is allowed."

    # 3. No write / admin / slow-down keywords.
    found = BLOCKED_WORDS_RE.search(cleaned)
    if found:
        return False, f"Blocked keyword: {found.group(1).upper()}"
    if INTO_FILE_RE.search(cleaned):
        return False, "Writing results to a file (INTO OUTFILE/DUMPFILE) is not allowed."

    return True, ""

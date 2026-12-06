"""Ask Gemini to turn a plain-English question into a MySQL query."""

import os
import re
from functools import lru_cache

from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.prompts import FIX_SQL_PROMPT, get_sql_system_prompt

load_dotenv()

# Model name comes from .env, with a sensible default.
MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash"


@lru_cache(maxsize=1)
def get_client():
    """Create the Gemini client once and reuse it. The key is never printed."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing setting in .env: GEMINI_API_KEY")
    return genai.Client(api_key=api_key)


def clean_sql(text):
    """Remove ```sql fences, extra spaces and a trailing semicolon."""
    text = text.strip()
    # If the model wrapped the SQL in a ``` block, keep only what is inside it.
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1)
    return text.strip().rstrip(";").strip()


def ask_gemini(message):
    """Send one message (with the schema + rules as system prompt), return clean SQL."""
    response = get_client().models.generate_content(
        model=MODEL,
        contents=message,
        config=types.GenerateContentConfig(
            system_instruction=get_sql_system_prompt(),
            temperature=0,  # 0 = most predictable output, best for SQL
        ),
    )
    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")
    return clean_sql(response.text)


def generate_sql(question):
    """Turn a plain-English question into SQL."""
    return ask_gemini(question)


def fix_sql(question, bad_sql, error):
    """Show Gemini its failed SQL and the MySQL error, and ask for a corrected query."""
    message = FIX_SQL_PROMPT.format(question=question, bad_sql=bad_sql, error=error)
    return ask_gemini(message)

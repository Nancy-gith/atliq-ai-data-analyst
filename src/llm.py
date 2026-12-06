"""Talk to Gemini: write SQL from a question, fix failed SQL, and summarise results."""

import os
import re
from functools import lru_cache

from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.prompts import FIX_SQL_PROMPT, SUMMARY_PROMPT, get_sql_system_prompt

load_dotenv()

# Model name comes from .env, with a sensible default.
MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash"

# The summary only ever sees this many result rows.
SUMMARY_MAX_ROWS = 30


@lru_cache(maxsize=1)
def get_client():
    """Create the Gemini client once and reuse it. The key is never printed."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing setting in .env: GEMINI_API_KEY")
    # Fail fast instead of waiting minutes: at most 2 attempts, max 5 s wait between, 60 s timeout each.
    # (When the quota is used up, endless retries cannot help.)
    http_options = types.HttpOptions(
        timeout=60_000,  # milliseconds
        retry_options=types.HttpRetryOptions(attempts=2, max_delay=5),  # wait at most 5 s
    )
    return genai.Client(api_key=api_key, http_options=http_options)


def call_gemini(message, system_prompt=None):
    """Send one message to Gemini and return its plain text reply."""
    response = get_client().models.generate_content(
        model=MODEL,
        contents=message,
        config=types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=0,  # 0 = most predictable output
        ),
    )
    if not response.text:
        raise RuntimeError("Gemini returned an empty response.")
    return response.text


def clean_sql(text):
    """Remove ```sql fences, extra spaces and a trailing semicolon."""
    text = text.strip()
    # If the model wrapped the SQL in a ``` block, keep only what is inside it.
    match = re.search(r"```(?:sql)?\s*(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if match:
        text = match.group(1)
    return text.strip().rstrip(";").strip()


def ask_gemini(message):
    """Send a message with the schema + SQL rules as system prompt, return clean SQL."""
    return clean_sql(call_gemini(message, system_prompt=get_sql_system_prompt()))


def generate_sql(question):
    """Turn a plain-English question into SQL."""
    return ask_gemini(question)


def fix_sql(question, bad_sql, error):
    """Show Gemini its failed SQL and the MySQL error, and ask for a corrected query."""
    message = FIX_SQL_PROMPT.format(question=question, bad_sql=bad_sql, error=error)
    return ask_gemini(message)


def summarize(question, df):
    """Return 3 short bullet strings that explain the result to a manager.

    Only the first SUMMARY_MAX_ROWS rows of the RESULT table are sent,
    never the raw database tables.
    """
    data_csv = df.head(SUMMARY_MAX_ROWS).to_csv(index=False)
    reply = call_gemini(SUMMARY_PROMPT.format(question=question, data_csv=data_csv))

    # Keep only lines that look like bullets, without the "-", "*" or "•" marker.
    bullets = [line.strip().lstrip("-*•").strip()
               for line in reply.splitlines()
               if line.strip().startswith(("-", "*", "•"))]
    if not bullets:
        raise RuntimeError("Summary had no bullet points.")
    return bullets[:3]

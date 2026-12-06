"""Quick check: question -> Gemini SQL -> MySQL result. Run: python test_llm.py"""

from src.db import run_query
from src.llm import generate_sql

QUESTIONS = [
    "How many customers are there in each market?",
    "What were total gross sales in FY2021?",
]

if __name__ == "__main__":
    for question in QUESTIONS:
        print("=" * 70)
        print("QUESTION:", question)
        sql = generate_sql(question)
        print("\nSQL:\n" + sql)
        print("\nRESULT:")
        print(run_query(sql).to_string(index=False))
        print()

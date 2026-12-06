"""Check the SQL guardrails. Run: python test_guardrails.py  (no database or API needed)"""

from src.guardrails import is_safe_sql

# (description, sql, should_be_safe)
CASES = [
    ("Simple SELECT", "SELECT * FROM gdb041.dim_customer LIMIT 10", True),
    ("WITH (CTE) query", "WITH t AS (SELECT market FROM gdb041.dim_customer) SELECT * FROM t", True),
    ("Trailing semicolon is OK", "SELECT 1;", True),
    ("'update' inside quotes", "SELECT 'please update me' AS note", True),
    ("Keyword only in a comment", "SELECT 1 -- DROP TABLE x", True),
    ("Lower-case word 'replaced' is not REPLACE", "SELECT 'x' AS replaced_flag", True),
    ("DELETE", "DELETE FROM gdb041.dim_customer", False),
    ("DROP", "DROP TABLE gdb041.dim_customer", False),
    ("Two statements", "SELECT 1; DROP TABLE x", False),
    ("UPDATE in a subquery", "SELECT * FROM (UPDATE t SET a = 1) x", False),
    ("Lower-case 'delete'", "select 1 from t where id in (delete from t)", False),
    ("INTO OUTFILE", "SELECT * FROM t INTO OUTFILE '/tmp/x.csv'", False),
    ("SLEEP (slow-down attack)", "SELECT SLEEP(10)", False),
    ("Not a SELECT", "SHOW TABLES", False),
    ("Hidden ; after a quote", "SELECT 'a;b'; DELETE FROM t", False),
    ("MySQL executable comment", "SELECT 1 /*! ; DROP TABLE x */", False),
    ("'--1' is maths, not a comment", "SELECT 1 --1; DROP TABLE x", False),
    ("Empty", "   ", False),
]

if __name__ == "__main__":
    passed = 0
    for name, sql, expected in CASES:
        safe, reason = is_safe_sql(sql)
        ok = safe == expected
        passed += ok
        label = "safe" if safe else f"blocked: {reason}"
        print(f"{'PASS' if ok else 'FAIL'}  {name:<42} -> {label}")
    print(f"\n{passed}/{len(CASES)} passed")

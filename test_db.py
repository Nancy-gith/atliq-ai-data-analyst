"""Quick check that the MySQL connection works. Run: python test_db.py"""

from src.db import test_connection

if __name__ == "__main__":
    test_connection()

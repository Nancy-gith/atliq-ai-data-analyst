# AtliQ AI Data Analyst — Project Journal

My learning and interview log. One section per step. Old entries are never deleted. No secrets are ever written here.

---

## Step 1: Setup

### What we built
- An empty but well-organised Python project for an AI data analyst app.
- A one-line Streamlit page (`app.py`) that only shows the title "AtliQ AI Data Analyst".
- The supporting files: dependencies, an environment-variable template, git ignore rules, a README and this journal.

### Why we built it this way
- **Structure first, logic later.** A clean skeleton makes later steps easier to add and easier to explain.
- **`src/` package.** App logic (database, AI, charts) will live in `src/`, keeping `app.py` small. `src/__init__.py` makes it an importable Python package.
- **`requirements.txt`.** Anyone can recreate the same environment with one command.
  - `streamlit` – web UI
  - `sqlalchemy` + `pymysql` – connect to the MySQL database (`gdb041`)
  - `cryptography` – needed by PyMySQL for MySQL 8's default login method (`caching_sha2_password`)
  - `pandas` – work with query results as tables
  - `plotly` – interactive charts
  - `python-dotenv` – load settings from a `.env` file
  - `google-genai` – Google's current official SDK for Gemini
- **`.env.example` instead of `.env`.** It shows which settings are needed without exposing real values. The real `.env` stays on my machine only.
- **`.gitignore`.** Stops secrets (`.env`, `.streamlit/secrets.toml`), the virtual environment, Python cache files and data files (`*.sql`, `*.csv`, `*.xlsx`, `data/`) from being pushed to GitHub. Company data and passwords must never be public.
- **Virtual environment (`venv`).** Keeps this project's packages separate from other projects on the same computer.

### Files changed
| File | Action |
|---|---|
| `app.py` | Created – shows the title only |
| `src/__init__.py` | Created – empty, marks `src` as a package |
| `requirements.txt` | Created – 8 dependencies |
| `.env.example` | Created – placeholders only |
| `.gitignore` | Created |
| `README.md` | Created – title only |
| `PROJECT_JOURNAL.md` | Created – this file |

### Changes and reasons
- None yet. (Future format: *what changed → why → what I learned*.)

### Problems I hit and how I fixed them
- None so far. (Add any install or activation errors here, e.g. PowerShell blocking `Activate.ps1`, and how they were fixed.)

### Likely interview questions
1. **Why use a virtual environment?**
   It keeps each project's packages and versions separate, so one project cannot break another, and the setup is easy to repeat.

2. **Why is there a `.env.example` but no `.env` in the repo?**
   `.env` holds real secrets like API keys and passwords, so it is git-ignored. `.env.example` shows which variables are needed, with empty values, so others know what to fill in.

3. **What does `.gitignore` do, and why ignore `*.csv` and `*.sql`?**
   It tells git which files never to track. Data exports and SQL dumps can contain private business data and can be very large, so they should not go to GitHub.

4. **Why do you need both SQLAlchemy and PyMySQL?**
   PyMySQL is the driver that actually talks to MySQL. SQLAlchemy sits on top and gives a clean, standard way to create connections and run queries, and works well with pandas.

5. **Why is `cryptography` in the requirements?**
   MySQL 8 uses `caching_sha2_password` login by default. PyMySQL needs the `cryptography` package to handle it, otherwise the connection fails.

6. **What is `src/__init__.py` for?**
   It marks `src` as a Python package, so `app.py` can do imports like `from src.db import ...`.

7. **Why Streamlit?**
   It turns a Python script into a web app quickly, with no HTML/JS needed. Great for data apps and demos.

8. **Why `google-genai` and not `google-generativeai`?**
   `google-genai` is Google's newer, official, unified SDK for Gemini. The older package is deprecated.

---

## Step 2: Local environment, .env and Git init

### What we built
- Created the virtual environment (`venv`) and installed the requirements.
- Made a local `.env` file by copying `.env.example` (real values go only here).
- Turned the folder into a Git repository with `git init`.

### Why we built it this way
- **`.env` copied from the template** so it has the exact variable names the app will expect. Real secrets are typed only into `.env`, never into the template.
- **`git init` after `.gitignore` exists**, so ignored files (`.env`, `venv/`) are never tracked, not even by accident on the first commit.
- **Check `git status` before the first commit.** It confirms what will be committed. `.env` and `venv/` did not appear, which proves `.gitignore` works.

### Files changed
| File | Action |
|---|---|
| `.env` | Created locally from `.env.example` (git-ignored, never committed) |
| `venv/` | Created (git-ignored) |
| `.git/` | Created by `git init` |
| `PROJECT_JOURNAL.md` | Added this Step 2 section |

### Changes and reasons
- None to existing files.

### Problems I hit and how I fixed them
- None. `git status` showed only the safe files as untracked.

### Likely interview questions
1. **How do you make sure secrets never reach GitHub?**
   I keep them in a `.env` file that is listed in `.gitignore`, and I run `git status` before committing to check that `.env` is not listed.

2. **What happens if you add `.env` to `.gitignore` after it was already committed?**
   Git keeps tracking it. You must run `git rm --cached .env`, commit, and rotate (change) any secret that was exposed, because it stays in the history.

3. **What does `git status` show?**
   Which files are new (untracked), changed, or staged for the next commit. It is a quick safety check before committing.

4. **Why not commit the `venv` folder?**
   It is large, specific to one computer and OS, and can be rebuilt any time with `pip install -r requirements.txt`.

---

## Step 3: MySQL connection

### What we built
- `src/db.py`: connects to MySQL using settings from `.env`, and can run any SQL and return a pandas DataFrame.
- `test_db.py`: a one-command check (`python test_db.py`) that reads row counts from both databases.

### Why we built it this way
- **What an engine is.** A SQLAlchemy *engine* is the app's single entry point to the database. It knows how to connect (driver, host, user, database) and keeps a *pool* of open connections to reuse, so each query does not pay the cost of a fresh login.
- **Why SQLAlchemy.** It gives one standard way to connect and run SQL, whatever the database. pandas works with it directly (`pd.read_sql`). PyMySQL is the driver underneath that talks to MySQL.
- **`URL.create` instead of an f-string URL.** A password with `@`, `:`, `/` or `#` would break a hand-built `mysql+pymysql://user:pass@host/db` string. `URL.create` escapes these characters safely.
- **`get_engine()` is cached (`@lru_cache`).** The engine is built once and reused. Building one per query would waste time and open too many connections.
- **`pool_pre_ping=True`.** Checks that a pooled connection is still alive before using it, which avoids "MySQL server has gone away" errors after idle time.
- **`with engine.connect()`.** The connection is always returned to the pool, even if the query fails.
- **`text(sql)`.** Marks a plain string as SQL for SQLAlchemy 2.x, which no longer accepts raw strings.
- **Fully-qualified names (`gdb041.dim_customer`, `gdb056.gross_price`).** The data is split across two databases on the same MySQL server. The engine's default database is `gdb041`. Writing `database.table` lets one connection read from both, and makes every query clear about where its data comes from.
- **No password in output.** A missing setting is reported by its *name* only. SQLAlchemy also masks the password (`***`) when it shows a URL.

### Files changed
| File | Action |
|---|---|
| `src/db.py` | Created – `get_engine()`, `run_query()`, `test_connection()` |
| `test_db.py` | Created – runs `test_connection()` |
| `PROJECT_JOURNAL.md` | Added this Step 3 section |

### Changes and reasons
- None to earlier files.

### Problems I hit and how I fixed them
- First test run stopped with `Missing settings in .env: DB_USER, DB_PASSWORD`, because `.env` still had empty values. Fix: fill in the real values in `.env`, save it, then run `python test_db.py` again. (The check exists so this error is clear instead of a confusing MySQL login error.)

### Likely interview questions
1. **What is a SQLAlchemy engine?**
   It is the object that manages database connections. It holds the connection details and a pool of reusable connections. You create it once per app.

2. **Why use a connection pool?**
   Opening a new database connection is slow. A pool keeps a few connections open and reuses them, so queries are faster and the server is not overloaded.

3. **Why `URL.create` instead of writing the connection string yourself?**
   Special characters in a password (like `@` or `#`) break a hand-written URL. `URL.create` escapes them correctly.

4. **Why cache `get_engine()`?**
   So only one engine exists for the whole app. Creating many engines would create many pools and waste connections.

5. **Why use `database.table` names?**
   Our tables live in two databases (`gdb041` and `gdb056`) on one server. Fully-qualified names let one connection query both, and even join across them, without switching databases.

6. **How do you keep the password safe in this code?**
   It is read from `.env` (git-ignored), never hard-coded, never printed. Error messages only name missing variables, not their values.

7. **What does `pool_pre_ping` do?**
   Before handing out a pooled connection, SQLAlchemy runs a tiny check. If the connection has died (for example after a timeout), it reconnects instead of failing the query.

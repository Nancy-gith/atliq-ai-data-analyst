# AtliQ Business Insights Copilot

**Ask business questions about AtliQ Hardwares in plain English and get a safe SQL query, a chart and a short summary back in seconds.**

![Home screen: branded header, "How it works" flow and the question box](photos/home.png)

| KPI answer | Trend answer | Ranking answer |
|---|---|---|
| ![KPI card showing total gross sales of $1.66B for FY2021](photos/kpi.png) | ![Line chart of monthly gross sales in FY2021, peaking at $219.6M](photos/trend.png) | ![Horizontal bar chart of the top 5 customers by gross sales in FY2021](photos/bar.png) |

---

## Features

- **Plain English → SQL**: Google Gemini writes one MySQL query from your question, using only the database *structure* (table and column names).
- **Built-in business rules**: AtliQ's fiscal year (Sep–Aug), the gross sales formula, "customer" = customer name across all markets, and data spread across two databases.
- **Safe by design**: a Python guardrail allows only a single read-only `SELECT`, and the app connects with a MySQL user that can only read.
- **Self-correction**: if MySQL rejects a query, Gemini sees the error and fixes it once.
- **Best format, picked automatically**: a KPI card for one number, a line chart for trends, a bar chart for rankings, or a table. Money is shown as `$224.3M` / `$1.66B`.
- **Optional executive summary**: 3 short bullets for managers (off by default to save API quota).
- **See the work**: every answer shows the generated SQL and the raw data.
- **Fast repeats**: answers are cached for 1 hour, so a repeated question returns instantly with no API call.
- **Quota-friendly**: the model is configurable, failures return fast, and there is a clear message when the free-tier limit is reached.

## How it works

```mermaid
flowchart LR
    Q["🙋 Question<br/>(plain English)"] --> G["🧠 Gemini<br/>schema + business rules"]
    G -->|"one SQL query"| GR{"🛡️ Python guardrail<br/>single read-only SELECT?"}
    GR -->|"blocked"| X["🔒 Friendly 'read-only' message"]
    GR -->|"safe"| DB[("🗄️ MySQL<br/>read-only user<br/>gdb041 + gdb056")]
    DB -->|"MySQL error"| FIX["🔁 Gemini fixes the SQL<br/>(one retry)"]
    FIX --> GR
    DB -->|"result table"| F["📐 Formatter<br/>KPI / line / bar / table"]
    F --> UI["📊 Streamlit<br/>chart + optional summary"]
```

### Why the LLM writes SQL instead of reading the data

| Reason | Explanation |
|---|---|
| **Size** | The sales table has about 1.4 million rows. That would never fit in a prompt; the schema is about 1 KB. |
| **Accuracy** | LLMs are bad at adding up large tables. MySQL calculates totals exactly; the LLM only writes the query. |
| **Privacy** | Customer and sales rows never leave the database to write the query. Only table and column names are sent. (The optional summary sees at most 30 rows of the *final, aggregated result*, the same numbers already shown on screen.) |

## Safety

Several independent layers, so one failure is not a disaster (defence in depth):

1. **Prompt rules**: Gemini is told to write exactly one `SELECT`. This is a request, not security on its own.
2. **Python guardrail** (`src/guardrails.py`): it removes comments, ignores text inside quotes, then blocks:
   - anything that is not `SELECT`/`WITH`
   - more than one statement
   - `DELETE`, `DROP`, `UPDATE`, `INSERT`, `ALTER`, `TRUNCATE`, `CREATE`, `REPLACE`, `GRANT`, `REVOKE`, `RENAME`, `LOAD`, `SLEEP`, `BENCHMARK`, `INTO OUTFILE`/`DUMPFILE`
   - MySQL "executable comments" (`/*! … */`)

   18 test cases are in `test_guardrails.py`.
3. **Read-only MySQL user**: the app logs in as a user with only `SELECT` rights on `gdb041` and `gdb056`. Even if bad SQL got through, the database itself would refuse to change data.
4. **Secrets stay local**: the API key and password live only in `.env`, which is git-ignored.

## Tech stack

| Layer | Tools |
|---|---|
| UI | Streamlit, Plotly |
| LLM | Google Gemini (`google-genai` SDK) |
| Database | MySQL 8, SQLAlchemy, PyMySQL |
| Data handling | pandas |
| Config | python-dotenv |

## Project structure

```
app.py                 Streamlit page (only displays results)
src/
  pipeline.py          question → SQL → guardrail → MySQL → (retry) → result
  llm.py               Gemini calls: generate SQL, fix SQL, summarise
  prompts.py           system prompt: schema + business rules
  schema.py            reads table/column names from information_schema
  guardrails.py        SQL safety checks
  db.py                MySQL connection (SQLAlchemy engine)
  formatter.py         picks KPI / line / bar / table, formats numbers
  charts.py            chart styling and KPI card
  ui.py                header banner, "How it works", footer
test_db.py             check the database connection
test_llm.py            check question → SQL → result (uses Gemini)
test_guardrails.py     18 safe/unsafe SQL cases (no database or API needed)
```

## Setup

### 1. Get the dataset (not included)

> **⚠️ The dataset is NOT included in this repository.** It comes from the **Codebasics** course (AtliQ Hardwares, databases `gdb041` and `gdb056`) and is their material. Get it from the course, then import both databases into your own MySQL 8 server. `.gitignore` blocks `*.sql`, `*.csv`, `*.xlsx` and `data/`, so data files are never committed.

### 2. Clone and install (Windows PowerShell)

```powershell
git clone https://github.com/Nancy-gith/atliq-ai-data-analyst.git
cd atliq-ai-data-analyst
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

<sub>macOS/Linux: `python3 -m venv venv` and `source venv/bin/activate`. If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.</sub>

### 3. Create a read-only MySQL user (recommended)

Run once as a MySQL admin (choose your own strong password):

```sql
CREATE USER 'atliq_reader'@'localhost' IDENTIFIED BY '<strong-password>';
GRANT SELECT ON gdb041.* TO 'atliq_reader'@'localhost';
GRANT SELECT ON gdb056.* TO 'atliq_reader'@'localhost';

-- Optional, for speed: fiscal-year questions filter the sales table by date.
CREATE INDEX idx_date ON gdb041.fact_sales_monthly (date);
```

### 4. Configure `.env`

```powershell
copy .env.example .env
```

Fill in `.env` (never commit it):

| Setting | Value |
|---|---|
| `GEMINI_API_KEY` | your key from [Google AI Studio](https://aistudio.google.com/apikey) |
| `DB_HOST`, `DB_PORT` | `localhost`, `3306` |
| `DB_USER`, `DB_PASSWORD` | the read-only user from step 3 |
| `DB_NAME` | `gdb041` |
| `GEMINI_MODEL` | e.g. `gemini-3.5-flash-lite` (free-tier limits are per model) |

### 5. Check and run

```powershell
python test_db.py           # prints row counts from both databases
python test_guardrails.py   # 18/18 passed (no API calls)
streamlit run app.py
```

## Example questions

| Topic | Question |
|---|---|
| Sales | Total gross sales in FY2021 |
| Sales | Monthly gross sales trend for FY2021 |
| Customers | Top 5 customers by gross sales in FY2021 |
| Customers | How many customers are on each platform? |
| Products | How many products in each segment? |
| Products | Top 5 products by quantity sold in FY2021 |
| Markets | Gross sales by market in FY2021 |
| Markets | Gross sales by region in FY2021 |
| Comparison | Compare gross sales in FY2021 and FY2022 |

## Limitations

- **One question at a time.** If several are asked, only the first is answered.
- **The LLM can misread vague questions.** Business rules in the prompt reduce this, and the generated SQL is always shown so answers can be checked.
- **Free-tier API quota.** Gemini's free tier allows a limited number of requests per model per day; the summary uses one extra request.
- **Speed.** Questions over the full sales table take about 10–20 s (1.4M rows); repeats are instant thanks to the cache.
- **Keyword guardrail trade-off.** Blocking `REPLACE` also blocks MySQL's harmless `REPLACE()` text function.
- **Charts only for simple results.** Results with more than 2 columns are shown as a table.
- **No memory between questions.** Follow-ups like "and for FY2022?" are not understood yet.
- **Only `gdb041` and `gdb056`.** The app knows only these two databases.

## Future improvements

- An **evaluation set** of questions with known correct answers, run automatically after every prompt change.
- **Few-shot examples** (question → correct SQL) in the prompt for harder business questions.
- **Follow-up questions** using conversation history.
- **Faster queries**: indexes on join columns or pre-aggregated summary tables.
- **Download buttons** for results (CSV) and charts (PNG).
- **Deployment** with login, and pinned package versions for reproducible installs.
- More charts (e.g. grouped bars for comparisons) and a dark theme.

## Learning log

Every step of this project, including what was built, why, problems hit and likely interview questions, is documented in **[PROJECT_JOURNAL.md](PROJECT_JOURNAL.md)**.

---

<sub>Built by Nancy · Python, Streamlit, MySQL, Gemini · Dataset © Codebasics (not included)</sub>

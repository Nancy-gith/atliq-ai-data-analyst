"""AtliQ AI Data Analyst: Streamlit UI. Run: streamlit run app.py

The UI only collects the question and shows the answer.
All the real work happens in src/pipeline.py: answer_question() for the answer,
and make_summary() for the optional executive summary (cached separately).
"""

import plotly.express as px
import streamlit as st

from src.formatter import choose_format, human_number, pretty_label
from src.pipeline import answer_question, make_summary

EXAMPLE_QUESTIONS = [
    "Total gross sales in FY2021",
    "Top 5 customers by gross sales in FY2021",
    "Monthly gross sales trend for FY2021",
    "Gross sales by market in FY2021",
    "How many products in each segment?",
]

# ---------- Page setup ----------
st.set_page_config(page_title="AtliQ AI Data Analyst", layout="wide")
st.title("AtliQ AI Data Analyst")
st.caption("Ask a business question about AtliQ Hardwares in plain English.")


# ---------- Caching ----------
class AnswerNotCached(Exception):
    """Raised to stop a failed answer from being cached (Streamlit never caches errors)."""

    def __init__(self, result):
        super().__init__(result["error"])
        self.result = result


@st.cache_data(ttl=3600, show_spinner=False)  # keep answers for 1 hour
def cached_answer(question):
    # No summary here: it is cached separately below, so turning the summary
    # toggle on later costs only 1 extra call, not a whole new answer.
    result = answer_question(question, with_summary=False)
    if result["error"]:
        # Don't keep a failure for an hour: it may work on the next try.
        raise AnswerNotCached(result)
    return result


def get_answer(question):
    """Same question within 1 hour -> instant answer from the cache."""
    try:
        return cached_answer(question)
    except AnswerNotCached as exc:
        return exc.result


@st.cache_data(ttl=3600, show_spinner=False)
def cached_summary(question, df):
    # If make_summary raises an error, nothing is cached, so it can be tried again later.
    return make_summary(question, df)


def get_summary(question, df):
    """Summary bullets, or None if it failed (skipped quietly)."""
    try:
        return cached_summary(question, df)
    except Exception:
        return None


# ---------- Session state ----------
# Streamlit re-runs this whole file on every click.
# st.session_state is a dictionary that survives those re-runs.
if "question" not in st.session_state:
    st.session_state.question = ""
if "result" not in st.session_state:
    st.session_state.result = None


def use_example(text):
    """Button callback: put the example into the question box."""
    # Callbacks run before the page is redrawn, so the text box shows the new value.
    st.session_state.question = text


# ---------- Sidebar: example questions ----------
with st.sidebar:
    # OFF by default: each question then uses 1 Gemini call instead of 2 (saves free quota).
    st.toggle("Executive summary", value=False, key="want_summary",
              help="Adds a 3-bullet summary for managers. Uses 1 extra AI request per question.")
    st.header("Example questions")
    for example in EXAMPLE_QUESTIONS:
        st.button(example, on_click=use_example, args=(example,), width="stretch")

# ---------- Question box ----------
# A form lets the user press Enter or click "Ask".
with st.form("ask_form"):
    st.text_input("Your question", key="question",
                  placeholder="e.g. Top 5 products by quantity sold in FY2021")
    asked = st.form_submit_button("Ask", type="primary")

if asked:
    # Tidy spaces so "  total sales " and "total sales" share one cache entry.
    question = " ".join(st.session_state.question.split())
    if not question:
        st.warning("Please type a question first.")
    else:
        with st.spinner("Thinking..."):
            # The ONE call to the back end. Save the answer so it stays on screen.
            st.session_state.result = get_answer(question)


# ---------- Showing results ----------
def show_result_table(df):
    st.dataframe(df, width="stretch", hide_index=True)
    st.caption(f"{len(df):,} row(s)")


def show_data(df):
    """Show the answer in the best format, with the raw table always available."""
    fmt = choose_format(df)

    if fmt == "kpi":
        column = df.columns[0]
        st.metric(pretty_label(column), human_number(float(df.iloc[0, 0])))

    elif fmt == "line":
        x, y = df.columns
        fig = px.line(df, x=x, y=y, markers=True,
                      labels={x: pretty_label(x), y: pretty_label(y)})
        st.plotly_chart(fig, width="stretch")

    elif fmt == "bar":
        x, y = df.columns
        sorted_df = df.sort_values(y, ascending=False)  # biggest bar first
        fig = px.bar(sorted_df, x=x, y=y, text=sorted_df[y].map(human_number),
                     labels={x: pretty_label(x), y: pretty_label(y)})
        st.plotly_chart(fig, width="stretch")

    else:  # "table": the table IS the answer, so show it directly.
        show_result_table(df)
        return

    with st.expander("See data"):
        show_result_table(df)


result = st.session_state.result
if result:
    st.subheader(result["question"])

    if result["sql"]:
        with st.expander("Generated SQL"):
            st.code(result["sql"], language="sql")
    if result["retried"]:
        st.caption("ℹ️ The first query failed, so it was corrected automatically (1 retry).")

    error = result["error"]
    df = result["dataframe"]

    if error and error.startswith("Blocked"):
        st.error("This app is read-only and can only answer questions about the data.")
    elif error and ("RESOURCE_EXHAUSTED" in error or "429" in error):
        # Gemini's usage limit (e.g. free-tier requests per day) was reached.
        st.error("The AI service's usage limit has been reached. Please try again later.")
    elif error:
        st.error("Sorry, I couldn't answer that. Try rephrasing your question.")
        with st.expander("Error details"):
            st.text(error)
    elif df is not None and list(df.columns) == ["message"]:
        # The model's "Cannot answer from available data" reply.
        st.info(df.iloc[0, 0])
    elif df is not None and df.empty:
        st.info("The query ran but returned no rows.")
    elif df is not None:
        show_data(df)

        # Executive summary: only when the toggle is ON (1 extra Gemini call).
        # Tried once per answer, so page re-runs don't keep calling Gemini.
        if st.session_state.want_summary and not result.get("summary_tried"):
            with st.spinner("Writing summary..."):
                result["summary"] = get_summary(result["question"], df)
            result["summary_tried"] = True

        # Shown only if it worked (it is skipped quietly otherwise).
        if st.session_state.want_summary and result.get("summary"):
            st.subheader("Executive summary")
            st.markdown("\n".join(f"- {bullet}" for bullet in result["summary"]))

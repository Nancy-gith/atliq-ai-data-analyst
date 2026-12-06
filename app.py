"""AtliQ Business Insights Copilot: Streamlit UI. Run: streamlit run app.py

The UI only collects the question and shows the answer.
All the real work happens in src/pipeline.py: answer_question() for the answer,
and make_summary() for the optional executive summary (cached separately).
"""

import streamlit as st

from src.charts import bar_chart, kpi_card_html, line_chart
from src.formatter import choose_format, fiscal_year_from_question, format_value, is_money, pretty_label
from src.pipeline import answer_question, make_summary
from src.ui import APP_NAME, banner_html, footer_html, how_it_works_html

# Example questions grouped by topic: {group title: [questions]}.
EXAMPLE_GROUPS = {
    "💰 Sales": [
        "Total gross sales in FY2021",
        "Monthly gross sales trend for FY2021",
    ],
    "👥 Customers": [
        "Top 5 customers by gross sales in FY2021",
        "How many customers are on each platform?",
    ],
    "📦 Products": [
        "How many products in each segment?",
        "Top 5 products by quantity sold in FY2021",
    ],
    "🌍 Markets": [
        "Gross sales by market in FY2021",
        "Gross sales by region in FY2021",
    ],
}

# ---------- Page setup ----------
st.set_page_config(page_title=APP_NAME, page_icon="📊", layout="wide")
st.markdown(banner_html(), unsafe_allow_html=True)
with st.expander("ℹ️ How it works"):
    st.markdown(how_it_works_html(), unsafe_allow_html=True)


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


# ---------- Sidebar: settings + example questions by topic ----------
with st.sidebar:
    st.subheader("⚙️ Settings")
    # OFF by default: each question then uses 1 Gemini call instead of 2 (saves free quota).
    st.toggle("Executive summary", value=False, key="want_summary",
              help="Adds a 3-bullet summary for managers. Uses 1 extra AI request per question.")
    st.divider()
    st.subheader("💡 Example questions")
    for group, examples in EXAMPLE_GROUPS.items():
        st.caption(group)
        for example in examples:
            st.button(example, key=f"ex_{example}", on_click=use_example, args=(example,),
                      width="stretch")

# ---------- Question box ----------
# A form lets the user press Enter or click "Ask".
with st.form("ask_form"):
    st.text_input("Your question", key="question",
                  placeholder="e.g. Which 5 customers had the highest gross sales in FY2021?")
    # A fixed hint instead of guessing whether the text holds several questions.
    st.caption("💡 Tip: ask one question at a time for the best answer.")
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


def show_data(df, question):
    """Show the answer in the best format. Returns True if a chart or card was drawn."""
    fmt = choose_format(df)

    if fmt == "kpi":
        column = df.columns[0]
        value = format_value(float(df.iloc[0, 0]), money=is_money(column))
        st.markdown(kpi_card_html(pretty_label(column), value, fiscal_year_from_question(question)),
                    unsafe_allow_html=True)
    elif fmt in ("line", "bar"):
        fig = line_chart(df, question) if fmt == "line" else bar_chart(df, question)
        # theme=None: keep our own colours instead of Streamlit's default chart theme.
        st.plotly_chart(fig, width="stretch", theme=None)
    else:  # "table": the table IS the answer, so show it directly.
        show_result_table(df)
        return False
    return True


def show_summary(bullets):
    """Executive summary in a neat bordered box."""
    with st.container(border=True):
        st.markdown("##### 📝 Executive summary")
        # Escape "$" as "\$": in Streamlit markdown, text between two $ signs
        # becomes a maths formula ("$139.8M) and ... ($117.7M" in italics).
        lines = []
        for bullet in bullets:
            safe = bullet.replace("$", "\\$")
            lines.append(f"- {safe}")
        st.markdown("\n".join(lines))


result = st.session_state.result
if result:
    st.divider()
    st.subheader("Answer")

    # If several questions were asked, Gemini answers only the first (prompt rule 13)
    # and names it; charts and the summary then use that question as their title.
    shown_question = result.get("answered_question") or result["question"]
    error = result["error"]
    df = result["dataframe"]
    drew_visual = False

    if error and error.startswith("Blocked"):
        st.error("This app is read-only and can only answer questions about the data.", icon="🔒")
    elif error and ("RESOURCE_EXHAUSTED" in error or "429" in error):
        # Gemini's usage limit (e.g. free-tier requests per day) was reached.
        st.error("The AI service's usage limit has been reached. Please try again later.", icon="⏳")
    elif error:
        st.error("Sorry, I couldn't answer that. Try rephrasing your question.", icon="⚠️")
        with st.expander("Error details"):
            st.text(error)
    elif df is not None and list(df.columns) == ["message"]:
        # The model's "Cannot answer from available data" reply.
        st.info(df.iloc[0, 0], icon="ℹ️")
    elif df is not None and df.empty:
        st.info("The query ran but returned no rows.", icon="ℹ️")
    elif df is not None:
        drew_visual = show_data(df, shown_question)

        # Executive summary: only when the toggle is ON (1 extra Gemini call).
        # Tried once per answer, so page re-runs don't keep calling Gemini.
        if st.session_state.want_summary and not result.get("summary_tried"):
            with st.spinner("Writing summary..."):
                result["summary"] = get_summary(shown_question, df)
            result["summary_tried"] = True

        # Shown only if it worked (it is skipped quietly otherwise).
        if st.session_state.want_summary and result.get("summary"):
            st.write("")  # a little space between sections
            show_summary(result["summary"])

    # ---------- Details: the data and the SQL, for anyone who wants to check ----------
    st.write("")
    if drew_visual:
        with st.expander("📋 See data"):
            show_result_table(df)
    if result["sql"]:
        with st.expander("🧾 Generated SQL"):
            st.code(result["sql"], language="sql")
    if result["retried"]:
        st.caption("ℹ️ The first query failed, so it was corrected automatically (1 retry).")

# ---------- Footer (always shown) ----------
st.markdown(footer_html(), unsafe_allow_html=True)

"""Page pieces as small HTML snippets: header banner, "How it works" flow, footer.

Colours match src/charts.py and .streamlit/config.toml.
"""

import html

from src.charts import BLUE_DARK, GRID, MUTED, TEAL, TEXT

APP_NAME = "AtliQ Business Insights Copilot"
SUBTITLE = "Ask questions about AtliQ Hardwares sales, customers, products and markets in plain English."
NAVY = "#0e3d7e"  # darkest blue: white text on it is very readable

# The five steps shown in "How it works".
HOW_IT_WORKS = [
    ("❓", "Question", "You ask in plain English."),
    ("🧠", "SQL", "Gemini writes one MySQL query, using only the table structure."),
    ("🛡️", "Safe check", "Code guardrails allow a single read-only SELECT."),
    ("🗄️", "Database", "MySQL runs it with a read-only user."),
    ("📊", "Chart + Summary", "The best chart or table, plus an optional summary."),
]


def banner_html():
    """Branded header: dark blue gradient, white title, teal accent line, trust badges."""
    badge = ("background:rgba(255,255,255,0.14);color:#ffffff;border-radius:999px;"
             "padding:3px 12px;font-size:13px;font-weight:600;margin-right:8px;white-space:nowrap;")
    return f"""
<div style="background:linear-gradient(120deg,{NAVY} 0%,{BLUE_DARK} 100%);
            border-radius:14px;padding:26px 30px 22px 30px;border-bottom:5px solid {TEAL};
            box-shadow:0 2px 8px rgba(14,61,126,0.18);margin-bottom:18px;">
  <div style="color:#ffffff;font-size:34px;font-weight:700;line-height:1.2;">📊 {html.escape(APP_NAME)}</div>
  <div style="color:#e3edfa;font-size:17px;margin-top:6px;">{html.escape(SUBTITLE)}</div>
  <div style="margin-top:14px;">
    <span style="{badge}">🔒 Read-only</span>
    <span style="{badge}">🛡️ SQL guardrails</span>
    <span style="{badge}">⚡ Cached answers</span>
  </div>
</div>
"""


def how_it_works_html():
    """The 5 steps as cards joined by arrows (wraps onto two lines on narrow screens)."""
    cards = []
    for icon, title, text in HOW_IT_WORKS:
        cards.append(f"""
  <div style="flex:1 1 0;min-width:130px;border:1px solid {GRID};border-top:3px solid {BLUE_DARK};border-radius:10px;
              padding:10px 12px;background:#ffffff;">
    <div style="font-size:15px;font-weight:700;color:{TEXT};">{icon} {html.escape(title)}</div>
    <div style="font-size:13px;color:{MUTED};margin-top:4px;">{html.escape(text)}</div>
  </div>""")
    arrow = f'<div style="align-self:center;color:{MUTED};font-size:20px;">→</div>'
    return f'<div style="display:flex;flex-wrap:wrap;gap:8px;">{arrow.join(cards)}</div>'


def footer_html():
    return f"""
<div style="border-top:1px solid {GRID};margin-top:40px;padding-top:14px;
            text-align:center;color:{MUTED};font-size:13px;">
  Built by Nancy · Python, Streamlit, MySQL, Gemini
</div>
"""

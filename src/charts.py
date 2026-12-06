"""All the visual styling in one place: colours, charts and the KPI card.

Colours come from a tested palette (checked for colour-blind safety):
blue for every data mark, teal only as a decorative accent.
"""

import html
import math

import plotly.graph_objects as go

from src.formatter import format_value, is_money, pretty_label

# ---------- Palette ----------
BLUE = "#257de0"        # every bar / line (one series = one colour)
BLUE_DARK = "#1b64be"   # buttons and links (see .streamlit/config.toml)
TEAL = "#00b894"        # accent stripe only: too light for text or data on white
TEXT = "#191919"        # main text
MUTED = "#666666"       # axis labels, captions
GRID = "#e9edf2"        # light grid lines
FONT = "Source Sans Pro, Segoe UI, Arial, sans-serif"

# Bars with a label longer than this (or more bars than LONG_COUNT) go horizontal.
LONG_LABEL = 12
LONG_COUNT = 8


def nice_ticks(max_value, count=5):
    """Round tick values for an axis, e.g. 0, 50M, 100M, 150M, 200M, 250M."""
    if max_value <= 0:
        return [0]
    raw_step = max_value / count
    power = 10 ** math.floor(math.log10(raw_step))
    # Pick the first "nice" step (1, 2, 2.5, 5, 10 x power) that is big enough.
    step = next(power * m for m in (1, 2, 2.5, 5, 10) if power * m >= raw_step)
    return [i * step for i in range(int(max_value // step) + 2)]


def base_layout(fig, title):
    """Shared look for every chart: white background, readable fonts, quiet grid."""
    fig.update_layout(
        template="plotly_white",
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        title=dict(text=html.escape(title), x=0, xanchor="left",
                   font=dict(size=18, color=TEXT)),
        font=dict(family=FONT, size=13, color=MUTED),
        margin=dict(l=10, r=30, t=60, b=10),
        hoverlabel=dict(bgcolor="white", bordercolor=GRID, font=dict(color=TEXT, size=13)),
        showlegend=False,  # one series: the title names it, no legend needed
    )
    return fig


def value_axis(values, money):
    """Axis settings with round, readable tick labels ($50M instead of 5e7)."""
    ticks = nice_ticks(float(max(values.max(), 0)))
    return dict(tickvals=ticks, ticktext=[format_value(t, money) for t in ticks],
                gridcolor=GRID, zeroline=True, zerolinecolor="#cccccc", rangemode="tozero")


def bar_chart(df, title):
    """Bar chart, biggest first, a value label on each bar. Horizontal if labels are long."""
    cat, val = df.columns
    money = is_money(val)
    data = df.sort_values(val, ascending=False)
    labels = [format_value(v, money) for v in data[val]]

    long_labels = data[cat].astype(str).str.len().max() > LONG_LABEL or len(data) > LONG_COUNT
    # customdata carries the formatted value into the hover tooltip.
    common = dict(marker=dict(color=BLUE, cornerradius=4), text=labels, customdata=labels,
                  textposition="outside", textfont=dict(color=TEXT, size=12), cliponaxis=False)

    if long_labels:
        # Horizontal: plotly draws from the bottom up, so reverse to put the biggest on top.
        data, labels = data.iloc[::-1], labels[::-1]
        common.update(text=labels, customdata=labels)
        fig = go.Bar(x=data[val], y=data[cat].astype(str), orientation="h",
                     hovertemplate="<b>%{y}</b><br>" + pretty_label(val) + ": %{customdata}<extra></extra>",
                     **common)
        fig = base_layout(go.Figure(fig), title)
        fig.update_xaxes(title=pretty_label(val), **value_axis(data[val], money))
        fig.update_yaxes(title=None, tickfont=dict(color=TEXT))
        fig.update_layout(height=max(320, 34 * len(data) + 100), bargap=0.3)
    else:
        fig = go.Bar(x=data[cat].astype(str), y=data[val],
                     hovertemplate="<b>%{x}</b><br>" + pretty_label(val) + ": %{customdata}<extra></extra>",
                     **common)
        fig = base_layout(go.Figure(fig), title)
        fig.update_xaxes(title=None, tickfont=dict(color=TEXT))
        fig.update_yaxes(title=pretty_label(val), **value_axis(data[val], money))
        fig.update_layout(height=420, bargap=0.35)
    return fig


def line_chart(df, title):
    """Line chart with markers; only the highest point gets a label (not every point)."""
    x, y = df.columns
    money = is_money(y)
    labels = [format_value(v, money) for v in df[y]]

    # Dates show as "Sep 2020" in the tooltip; anything else as it is.
    is_date = str(df[x].dtype).startswith("datetime")
    x_hover = "%{x|%b %Y}" if is_date else "%{x}"

    fig = go.Figure(go.Scatter(
        x=df[x], y=df[y], mode="lines+markers", customdata=labels,
        line=dict(color=BLUE, width=2), marker=dict(color=BLUE, size=8),
        hovertemplate=f"<b>{x_hover}</b><br>{pretty_label(y)}: %{{customdata}}<extra></extra>",
    ))
    base_layout(fig, title)

    # Label the peak so the key number is visible without hovering.
    peak = df[y].idxmax()
    fig.add_annotation(x=df[x][peak], y=df[y][peak], text=f"Peak: {labels[df.index.get_loc(peak)]}",
                       showarrow=False, yshift=16, font=dict(color=TEXT, size=12))

    fig.update_xaxes(title=pretty_label(x), showgrid=False, tickfont=dict(color=TEXT))
    fig.update_yaxes(title=pretty_label(y), **value_axis(df[y], money))
    fig.update_layout(height=420)
    return fig


def kpi_card_html(label, value, fiscal_year=None):
    """A styled card: small label, big value, optional fiscal-year chip."""
    chip = (f'<span style="background:#e8f1fc;color:{BLUE_DARK};border-radius:12px;'
            f'padding:2px 10px;font-size:13px;font-weight:600;margin-left:8px;">'
            f'{html.escape(fiscal_year)}</span>') if fiscal_year else ""
    return f"""
<div style="border:1px solid {GRID};border-left:6px solid {TEAL};border-radius:10px;
            padding:20px 24px;background:#ffffff;box-shadow:0 1px 3px rgba(0,0,0,0.06);
            max-width:420px;margin:8px 0 16px 0;">
  <div style="color:{MUTED};font-size:15px;font-weight:600;">{html.escape(label)}{chip}</div>
  <div style="color:{TEXT};font-size:44px;font-weight:700;line-height:1.2;margin-top:6px;">
    {html.escape(value)}</div>
</div>
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

MAIN, SECOND, THIRD = "#5B5BD6", "#1A9E8F", "#D98324"
QUIET, INK, SOFT, GRID = "#C3C6D6", "#22263F", "#6B7089", "#E8EAF3"


def show(fig, title, note="", height=340, legend=False):
    """Apply one clean style to a chart and draw it with a title that says what it shows."""
    st.markdown(f"**{title}**" + (f"  \n{note}" if note else ""))
    fig.update_layout(
        height=height, showlegend=legend, plot_bgcolor="white", paper_bgcolor="white",
        font=dict(family="Inter, Segoe UI, Arial", size=13, color=SOFT),
        margin=dict(l=10, r=20, t=35 if legend else 15, b=10), bargap=0.3,
        barcornerradius=4, hoverlabel=dict(bgcolor="white", font=dict(color=INK, size=13)),
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(color=INK)))
    fig.update_xaxes(gridcolor=GRID, zeroline=False, automargin=True, title=None)
    fig.update_yaxes(gridcolor=GRID, zerolinecolor=QUIET, automargin=True, title=None)
    st.plotly_chart(fig, theme=None, width="stretch", config={"displayModeBar": False})


def end_label(fig, series, text, shift=0):
    """Name a line at its right-hand end."""
    fig.add_annotation(x=series.index[-1], y=series.iloc[-1], text=text, showarrow=False,
                       xanchor="left", xshift=8, yshift=shift, font=dict(color=INK, size=13))


def lines(table, colours, value_format, prefix="", suffix="", labels=True):
    """One line for each column, sharing one hover box."""
    fig = go.Figure()
    for name, colour in zip(table.columns, colours):
        series = table[name].dropna()
        fig.add_scatter(x=series.index, y=series.values, name=name, mode="lines",
                        line=dict(color=colour, width=2),
                        hovertemplate=f"{prefix}%{{y:{value_format}}}{suffix}")
        if labels and len(series):
            others = [table[c].dropna().iloc[-1] for c in table if c != name and table[c].notna().any()]
            above = all(series.iloc[-1] >= other for other in others)
            end_label(fig, series, name, 8 if above and others else -8 if others else 0)
    fig.update_layout(hovermode="x unified")
    fig.update_yaxes(tickprefix=prefix, ticksuffix=suffix, tickformat=value_format)
    fig.update_xaxes(showgrid=False)
    return fig


def bars(series, value_format, prefix="", suffix="", highlight=None):
    """Upright bars with the value written on each. Others go grey if one is highlighted."""
    colours = [MAIN if highlight is None or name == highlight else QUIET for name in series.index]
    fig = go.Figure(go.Bar(
        x=[str(name) for name in series.index], y=series.values, marker_color=colours,
        texttemplate=f"{prefix}%{{y:{value_format}}}{suffix}", textposition="outside",
        textfont=dict(color=INK), cliponaxis=False,
        hovertemplate=f"%{{x}}: {prefix}%{{y:{value_format}}}{suffix}<extra></extra>"))
    low, high = min(series.min(), 0), max(series.max(), 0)
    room = (high - low) * 0.15 or 1
    fig.update_yaxes(visible=False, range=[low - (room if low < 0 else 0), high + room])
    fig.update_xaxes(type="category", showgrid=False)
    return fig


def side_bars(table, value_format, prefix="", suffix="", upright=False):
    """Bars next to each other, one colour for each column, with values written on them."""
    fig = go.Figure()
    order = list(table.columns)
    rows = [str(row) for row in table.index]
    axis = "y" if upright else "x"
    for name, colour in zip(order, [MAIN, SECOND, THIRD]):
        values = table[name].values
        fig.add_bar(x=rows if upright else values, y=values if upright else rows, name=name,
                    orientation="v" if upright else "h", marker_color=colour, cliponaxis=False,
                    texttemplate=f"{prefix}%{{{axis}:{value_format}}}{suffix}", textposition="outside",
                    textfont=dict(color=INK, size=11 if upright else 12),
                    hovertemplate=f"{name}: {prefix}%{{{axis}:{value_format}}}{suffix}<extra></extra>")
    low, high = min(table.min().min(), 0), max(table.max().max(), 0)
    room = (high - low) * 0.12 or 1
    values_axis = dict(visible=False, range=[low - (room if low < 0 else 0), high + room])
    names_axis = dict(type="category", showgrid=False, tickfont=dict(color=INK))
    if upright:
        fig.update_layout(yaxis=values_axis, xaxis=names_axis)
    else:
        fig.update_layout(xaxis=values_axis, yaxis={**names_axis, "autorange": "reversed"})
    fig.update_layout(barmode="group", bargroupgap=0.1)
    return fig


def short(name):
    """Company name without its legal ending, cut to fit beside a bar."""
    for ending in [" Limited", " Ltd.", " Ltd"]:
        name = name.removesuffix(ending)
    return name if len(name) <= 28 else name[:27] + "…"


def ranked(series, highlight, middle, suffix="x"):
    """Sideways bars from high to low, with the peers' median marked."""
    series = series.dropna().sort_values()
    labels = [f"{short(name)}  <b>{value:.1f}{suffix}</b>" for name, value in series.items()]
    fig = go.Figure(go.Bar(
        x=series.values, y=list(range(len(series))), orientation="h", customdata=list(series.index),
        marker_color=[MAIN if name == highlight else QUIET for name in series.index],
        hovertemplate=f"%{{customdata}}: %{{x:.1f}}{suffix}<extra></extra>"))
    if pd.notna(middle):
        fig.add_vline(x=middle, line=dict(color=INK, width=1.5, dash="dot"))
        fig.add_annotation(x=middle, y=1, yref="paper", yanchor="bottom", showarrow=False,
                           text=f"Peer median {middle:.1f}{suffix}", font=dict(color=INK))
    fig.update_xaxes(visible=False, range=[min(series.min(), 0) * 1.05, max(series.max(), 0) * 1.1 or 1])
    fig.update_yaxes(showgrid=False, zeroline=False, tickvals=list(range(len(series))),
                     ticktext=labels, tickfont=dict(color=INK))
    return fig


def value_ranges(ranges, price):
    """Low, middle and high value from each method against the market price."""
    fig = go.Figure()
    names = list(ranges)[::-1]
    for name in names:
        low, middle, high = ranges[name]
        fig.add_bar(x=[high - low], base=[low], y=[name], orientation="h", width=0.4,
                    marker_color=QUIET if middle is None else MAIN,
                    hovertemplate=f"{name}: ₹{low:,.0f} to ₹{high:,.0f}<extra></extra>")
        for value, side, shift in [(low, "right", -6), (high, "left", 6)]:
            fig.add_annotation(x=value, y=name, text=f"₹{value:,.0f}", showarrow=False,
                               xanchor=side, xshift=shift, font=dict(color=INK))
        if middle is not None:
            fig.add_scatter(x=[middle], y=[name], mode="markers",
                            marker=dict(symbol="line-ns", size=20, line=dict(color="white", width=3)),
                            hovertemplate=f"Middle: ₹{middle:,.0f}<extra></extra>")
    fig.add_vline(x=price, line=dict(color=INK, width=2, dash="dot"))
    fig.add_annotation(x=price, y=1, yref="paper", yanchor="bottom", showarrow=False,
                       text=f"Price today ₹{price:,.0f}", font=dict(color=INK, size=14))
    low = min([price] + [r[0] for r in ranges.values()])
    high = max([price] + [r[2] for r in ranges.values()])
    room = (high - low) * 0.2
    fig.update_xaxes(range=[low - room, high + room], tickprefix="₹", tickformat=",.0f")
    fig.update_yaxes(showgrid=False, tickfont=dict(color=INK, size=14))
    return fig

"""Plotly charts sharing one quiet style: one axis, thin marks, direct labels."""
import plotly.graph_objects as go
import streamlit as st

from wattwise.ui import theme as t


def _style(fig, height, **layout):
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=12, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(family="Archivo, sans-serif", color=t.MUTED, size=13), showlegend=False, dragmode=False,
                      hoverlabel=dict(bgcolor="#0C1723", bordercolor=t.LINE, font=dict(color=t.TEXT, family="Archivo, sans-serif")), **layout)
    fig.update_xaxes(gridcolor=t.LINE, zeroline=False, fixedrange=True, automargin=True)
    fig.update_yaxes(gridcolor=t.LINE, zeroline=False, fixedrange=True, automargin=True)
    return fig


def show(fig, key):
    st.plotly_chart(fig, width="stretch", theme=None, key=key, config={"displayModeBar": False, "responsive": True})


def bars(pairs, suffix="", prefix="", colour=t.LIME_MARK, max_rows=8):
    """Horizontal bars, largest first; the tail folds into 'Everything else'."""
    pairs = sorted(pairs, key=lambda p: -p[1])
    if len(pairs) > max_rows:
        pairs = pairs[:max_rows - 1] + [("Everything else", sum(v for _, v in pairs[max_rows - 1:]))]
    names, values = [p[0] for p in pairs], [p[1] for p in pairs]
    fig = go.Figure(go.Bar(y=list(range(len(pairs))), x=values, orientation="h", width=.62, marker=dict(color=colour, cornerradius=4),
                           text=[f"{prefix}{v:,.0f}{suffix}" if v >= 10 else f"{prefix}{v:,.1f}{suffix}" for v in values],
                           textposition="outside", textfont=dict(color=t.TEXT), cliponaxis=False,
                           customdata=names, hovertemplate="%{customdata}<br>%{text}<extra></extra>"))
    _style(fig, 46 + 38 * len(pairs))
    fig.update_xaxes(visible=False, range=[0, max(values + [1]) * 1.25])
    fig.update_yaxes(autorange="reversed", showgrid=False, tickmode="array", tickvals=list(range(len(names))), ticktext=names, tickfont=dict(color=t.TEXT))
    return fig


def pace(total_days, day_now, used, projected, threshold, estimated=False):
    """Cumulative units through the billing cycle against the threshold."""
    fig = go.Figure()
    if estimated:
        fig.add_scatter(x=[0, total_days], y=[0, projected], mode="lines", line=dict(color=t.LIME, width=2), hovertemplate="Day %{x}<br>%{y:.0f} units<extra></extra>")
    else:
        fig.add_scatter(x=[0, day_now], y=[0, used], mode="lines", line=dict(color=t.LIME, width=3), hovertemplate="Day %{x}<br>%{y:.0f} units<extra></extra>")
        fig.add_scatter(x=[day_now, total_days], y=[used, projected], mode="lines", line=dict(color=t.LIME, width=2, dash="dot"), hovertemplate="Day %{x}<br>%{y:.0f} units projected<extra></extra>")
        fig.add_scatter(x=[day_now], y=[used], mode="markers", marker=dict(color=t.LIME, size=11, line=dict(color=t.SURFACE, width=2)), hovertemplate=f"Today: {used:.0f} units<extra></extra>")
    fig.add_annotation(x=total_days, y=projected, text=f"{projected:.0f} units", showarrow=False, xanchor="right", yanchor="bottom", yshift=6, font=dict(color=t.TEXT))
    fig.add_hline(y=threshold, line=dict(color=t.AMBER, width=1.5, dash="dash"))
    fig.add_annotation(x=0, y=threshold, text=f"{threshold}-unit limit", showarrow=False, xanchor="left", yanchor="bottom", font=dict(color=t.AMBER))
    _style(fig, 290)
    fig.update_xaxes(title="Day of billing cycle", showgrid=False, range=[0, total_days])
    fig.update_yaxes(title="Units", range=[0, max(projected, threshold, used) * 1.2], nticks=5)
    return fig


def history(rows, threshold):
    values = [r["units"] for r in rows]
    fig = go.Figure(go.Bar(x=[r["month"] for r in rows], y=values, width=.6, marker=dict(color=[t.AMBER if v > threshold else t.LIME_MARK for v in values], cornerradius=4),
                           text=[f"{v:,}" for v in values], textposition="outside", textfont=dict(color=t.TEXT), cliponaxis=False, hovertemplate="%{x}<br>%{y:,} units<extra></extra>"))
    fig.add_hline(y=threshold, line=dict(color=t.AMBER, width=1.5, dash="dash"))
    _style(fig, 270)
    fig.update_xaxes(type="category", showgrid=False)
    fig.update_yaxes(range=[0, max(values + [threshold]) * 1.2], nticks=5)
    return fig


def bill_curve(points, current_units, current_bill, threshold):
    """Estimated bill at every unit count; jumps are the slab boundaries."""
    fig = go.Figure(go.Scatter(x=[p[0] for p in points], y=[p[1] for p in points], mode="lines", line=dict(color=t.LIME, width=2, shape="hv"),
                               hovertemplate="%{x} units<br>Rs %{y:,.0f}<extra></extra>"))
    fig.add_scatter(x=[current_units], y=[current_bill], mode="markers+text", marker=dict(color=t.BLUE, size=12, line=dict(color=t.SURFACE, width=2)),
                    text=["Your estimate"], textposition="top left", textfont=dict(color=t.TEXT), hovertemplate="Your estimate<br>%{x} units, Rs %{y:,.0f}<extra></extra>")
    fig.add_vline(x=threshold, line=dict(color=t.AMBER, width=1.5, dash="dash"))
    _style(fig, 320)
    fig.update_xaxes(title="Units in the month", showgrid=False)
    fig.update_yaxes(title="Estimated bill (Rs)", tickformat=",", nticks=6)
    return fig

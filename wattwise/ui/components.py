"""Reusable HTML pieces. All user text goes through escape()."""
from html import escape

import streamlit as st

from wattwise.config import nice_date
from wattwise.services import schedule as sch
from wattwise.ui import theme as t


def rs(value) -> str:
    return f"Rs {value:,.0f}"


def units(value) -> str:
    return f"{value:,.0f}" if value >= 100 or value == int(value) else f"{value:,.1f}"


def header(title, sub):
    st.title(title, anchor=False)
    st.html(f'<p class="ww-sub">{escape(sub)}</p>')


def stats(items):
    """items: (label, value, detail[, tone]); tone is main, good, warn or bad."""
    cells = "".join(
        f'<div class="ww-stat {i[3] if len(i) > 3 else ""}"><div class="k">{escape(i[0])}</div>'
        f'<div class="v">{escape(i[1])}</div><div class="d">{escape(i[2])}</div></div>' for i in items)
    st.html(f'<div class="ww-stats">{cells}</div>')


def source_note(text, url=None, link=None):
    tail = f' <a href="{escape(url)}" target="_blank" rel="noopener">{escape(link or "Open source")}</a>' if url else ""
    st.html(f'<div class="ww-src">{escape(text)}{tail}</div>')


def _segments(windows, css, title=""):
    out = ""
    for w in sch.split_at_midnight(windows):
        out += (f'<div class="{css}" title="{escape(title or w.label)}" '
                f'style="left:{w.start / 14.4:.3f}%;width:{w.minutes / 14.4:.3f}%"></div>')
    return out


def ribbon(outages, jobs=(), now_minute=None, show_key=True) -> str:
    """The 24-hour power ribbon: published windows, planned jobs and the current time."""
    mark = f'<div class="now" style="left:{now_minute / 14.4:.3f}%"></div>' if now_minute is not None else ""
    label = "; ".join(w.label for w in outages) or "none"
    html = f'<div class="ww-ribbon" role="img" aria-label="Published load-shedding: {escape(label)}">{_segments(outages, "off")}{mark}</div>'
    html += '<div class="ww-ticks">' + "".join(f"<span>{x}</span>" for x in ("12 AM", "6 AM", "12 PM", "6 PM", "12 AM")) + "</div>"
    for name, window in jobs:
        html += (f'<div class="ww-row" style="margin-top:.5rem"><span>{escape(name)}</span><span class="ww-dim">{window.label}</span></div>'
                 f'<div class="ww-lane">{_segments([window], "job", f"{name}: {window.label}")}{mark}</div>')
    if show_key:
        html += f'<div class="ww-key"><span><i style="background:{t.AMBER}"></i>Published load-shedding</span><span><i style="background:#35521F"></i>Outside published windows</span>'
        html += f'<span><i style="background:{t.BLUE}"></i>Planned job</span>' if jobs else ""
        html += '<span><i style="background:#fff;width:3px"></i>Now</span>' if now_minute is not None else ""
        html += "</div>"
    return html


def meter(status):
    colour = {"safe": t.LIME, "none": t.LIME, "watch": t.AMBER, "risk": t.AMBER, "over": t.RED}[status.level]
    scale = max(status.threshold, status.used, status.projected if status.used else 0)
    limit = status.threshold / scale * 100
    proj = f'<div class="proj" style="left:0;width:{min(100, status.projected / scale * 100):.2f}%"></div>' if status.used else ""
    line = f'<div style="position:absolute;top:0;bottom:0;left:calc({limit:.2f}% - 3px);width:3px;background:{t.RED}"></div>' if limit < 100 else ""
    st.html(f'<div class="ww-meter" role="img" aria-label="{status.used:.0f} of {status.threshold:.0f} units used">'
            f'<div class="fill" style="width:{status.used / scale * 100:.2f}%;background:{colour}"></div>{line}{proj}</div>'
            f'<div class="ww-key"><span><i style="background:{colour}"></i>Used so far</span><span><i style="background:#fff;width:3px"></i>Projected cycle end</span>'
            + (f'<span><i style="background:{t.RED};width:3px"></i>{status.threshold:.0f}-unit limit</span>' if limit < 100 else f"<span>Bar ends at {status.threshold:.0f} units</span>") + "</div>")


def bill_table(bill):
    rows = ""
    for line in bill.lines:
        flag = ' <span class="ww-tag" style="color:#F59E0B">press-reported rate</span>' if line.confidence == "press" else ""
        rows += f'<tr><td>{escape(line.label)}{flag}<small>{escape(line.detail)}</small></td><td class="n">{line.amount:,.0f}</td></tr>'
    st.html(f'<table class="ww"><tr><th>Charge</th><th class="n">Rs</th></tr>{rows}<tr class="sum"><td>Estimated bill</td><td class="n">{bill.total:,.0f}</td></tr></table>')


def schedule_source():
    m = sch.official()["meta"]
    source_note(f"Published by {m['publisher']}, applicable from {nice_date(m['effective_date'])}, last checked {nice_date(m['retrieved_date'])}. "
                "Times are tentative and may vary slightly. This is not a live outage status.", m["source_page"], "Check K-Electric's page")

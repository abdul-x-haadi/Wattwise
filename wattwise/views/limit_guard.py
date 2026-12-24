import datetime as dt

import pandas as pd
import streamlit as st

from wattwise.config import now_pkt
from wattwise.services import limits, tariff
from wattwise.ui import charts, components as ui, state

p = state.profile()
today = now_pkt().date()
limit = p["limit"]
ui.header("Limit guard", "Watch the month as it happens. Enter your units so far and see whether you will stay under your limit.")


def stamp():
    limit["used_on"] = now_pkt().date().isoformat()


c1, c2, c3 = st.columns(3)
with c1:
    state.bind(st.number_input, "Units used so far this cycle", "limit", "used", on_change=stamp, min_value=0.0, max_value=20000.0, step=1.0, format="%.0f",
               help="Today's meter reading minus the reading on your last bill. The KE Live app may also show it.")
with c2:
    state.bind(st.number_input, "Your limit (units)", "limit", "threshold", min_value=10, max_value=5000, step=10, help="200 is the usual reference, because protected rates stop there.")
with c3:
    state.bind(st.number_input, "Cycle starts on day", "limit", "cycle_day", min_value=1, max_value=31, step=1, help="The day your meter is usually read.")

status = limits.from_profile(limit, today)
start, end = limits.cycle_bounds(today, limit["cycle_day"])
if not status:
    text = "Your last reading belongs to an earlier cycle. Enter a new one." if limit["used"] and limit["used_on"] else "Enter your units so far to start tracking."
    st.info(f"{text} This cycle runs from {start.day} {start:%B} to {(end - dt.timedelta(days=1)).day} {(end - dt.timedelta(days=1)):%B}.", icon=":material/speed:")
else:
    message = {
        "over": (st.error, f"You are {ui.units(status.used - status.threshold)} units over your limit with {status.days_left} days left."),
        "risk": (st.warning, f"At this pace you will reach about {status.projected:.0f} units and pass your limit. Keep to {status.daily_allowance:.1f} units a day to stay under."),
        "watch": (st.warning, f"You are close. At this pace the cycle ends near {status.projected:.0f} units."),
        "safe": (st.success, f"On track. At this pace the cycle ends near {status.projected:.0f} units."),
    }[status.level]
    message[0](message[1], icon=":material/speed:")
    tone = {"over": "bad", "risk": "warn", "watch": "warn", "safe": "good"}[status.level]
    ui.stats([("Used so far", f"{ui.units(status.used)} units", f"{status.progress:.0%} of {limit['threshold']}", tone),
              ("Left", f"{ui.units(status.remaining)} units", f"{status.days_left} days to go"),
              ("Safe to use", f"{status.daily_allowance:.1f} a day", f"You average {status.daily_average:.1f} a day"),
              ("Projected bill", ui.rs(state.estimate(status.projected).total), f"at {status.projected:.0f} units")])
    ui.meter(status)
    read = dt.date.fromisoformat(limit["used_on"])
    if (today - read).days >= 3:
        st.caption(f"Based on your reading from {read.day} {read:%B}. Update it for a better projection.")
    charts.show(charts.pace(status.days_total, status.days_elapsed, status.used, status.projected, limit["threshold"]), "guard_pace")

st.subheader(f"What crossing {limit['threshold']} units costs", anchor=False)
top = limit["threshold"]
at, over = state.estimate(top), state.estimate(top + 1)
jump = over.total - at.total
if jump > 200:
    extra = f" At {top + 1} units the estimate moves to {tariff.tariff()['categories'][over.category]['label'].lower()} rates." if over.category != at.category else " The higher slab rate applies to every unit, not just the extra one."
    st.markdown(f"One unit more, from {top} to {top + 1}, raises the estimated bill from **{ui.rs(at.total)}** to **{ui.rs(over.total)}**.{extra}")
else:
    st.markdown(f"There is no slab boundary at {top} units for your category, so one more unit adds about {ui.rs(jump)}.")
monthly = state.monthly_units()
span = max(400, int(top * 1.5), int(monthly * 1.2))
step = max(1, span // 400)
points = [(u, state.estimate(u).total) for u in sorted(set(range(0, span + 1, step)) | {x + d for x in range(100, 701, 100) for d in (0, 1) if x < span})]
charts.show(charts.bill_curve(points, round(monthly), state.estimate(monthly).total, top), "guard_curve")

st.subheader("Past months", anchor=False)
st.caption("Copy the units from your old bills. Six months are needed to check protected status.")


def months_back(n):
    y, m = divmod(today.year * 12 + today.month - 1 - n, 12)
    return f"{y}-{m + 1:02d}"


saved = {h["month"]: h["units"] for h in p["history"]}
older = [m for m in saved if m < months_back(6)]
base, key = state.editor_base("history", lambda: pd.DataFrame(
    [{"month": m, "units": saved.get(m)} for m in sorted(set(older) | {months_back(i) for i in range(1, 7)} | set(saved))]).astype({"units": "Int64"}))
c1, c2 = st.columns([1, 1.6], gap="large")
with c1:
    edited = st.data_editor(base, key=key, hide_index=True, width="stretch", placeholder="Add", disabled=["month"], column_config={
        "month": st.column_config.TextColumn("Month"), "units": st.column_config.NumberColumn("Units", min_value=0, max_value=20000, step=1)})
rows = [{"month": r["month"], "units": int(r["units"])} for r in edited.to_dict("records") if pd.notna(r["units"])]
if rows != p["history"]:
    p["history"] = rows
    state.save()
    st.rerun()
with c2:
    if rows:
        charts.show(charts.history(rows[-12:], top), "guard_history")
    else:
        st.caption("Your chart appears here once you add a month.")

last_six = [saved.get(months_back(i)) for i in range(1, 7)]
guess, reason = tariff.suggest_category(p["home"]["load_kw"], last_six, p["home"]["phase"], max(saved.values()) if len(saved) >= 12 else None)
with st.container(border=True):
    st.markdown("**Protected status: what the published rule says**")
    if guess:
        st.markdown(f"From what you entered, K-Electric's definition points to **{tariff.tariff()['categories'][guess]['label']}**. {reason}")
    else:
        st.markdown(reason)
    st.markdown("Staying under 200 this month does not make a home protected. K-Electric looks at the past six months and your sanctioned load, and it decides the category printed on your bill.")
    ui.source_note("K-Electric FAQs, consumer categories.", tariff.source("ke_faq")["url"], "Read the definition")

import streamlit as st

from wattwise.config import now_pkt
from wattwise.services import advisor, limits, planner_input
from wattwise.services import schedule as sch
from wattwise.ui import charts, components as ui, state

p = state.profile()
now = now_pkt()
ui.header("Today's electricity game plan", f"{now:%A}, {now.day} {now:%B}. When the power is scheduled, what to run when, and what the month is likely to cost.")

items, monthly = state.appliances(), state.monthly_units()
bill = state.estimate(monthly)
limit = p["limit"]
status = limits.from_profile(limit, now.date())

if status:
    left = (f"{ui.units(status.remaining)} units", f"{ui.units(status.daily_allowance)} a day for {status.days_left} more days", "bad" if status.level == "over" else "warn" if status.level in ("watch", "risk") else "good")
    left_label = f"Left before {limit['threshold']}"
else:
    room = limit["threshold"] - monthly
    left = (f"{ui.units(abs(room))} units", "over, by appliance estimate" if room < 0 else "to spare, by appliance estimate", "bad" if room < 0 else "warn" if room < limit["threshold"] * .1 else "good")
    left_label = f"Against {limit['threshold']} units"

ui.stats([
    ("Estimated monthly bill", ui.rs(bill.total), f"{ui.rs(bill.average_rate)} a unit, all in", "main"),
    ("Monthly use", f"{ui.units(monthly)} units", f"{len(items)} appliance types"),
    ("Average day", f"{ui.units(monthly / 30)} units", f"about {ui.rs(bill.total / 30)}"),
    (left_label, *left),
])

windows = state.outage_windows()
mode = p["schedule"]["mode"]


@st.fragment(run_every=60)
def today():
    moment = now_pkt()
    minute = moment.hour * 60 + moment.minute
    current, when, nxt = sch.current_and_next(windows, moment)
    if mode == "none":
        head, sub = "Choose your feeder to see today's windows", "Without it, planned jobs only follow your preferred times."
    elif not windows:
        head, sub = "No published windows for your home", state.schedule_label()
    else:
        head = (f"Scheduled off now, until {sch.clock(current.end)}" if current else f"Next scheduled off: {sch.clock(nxt.start)} to {sch.clock(nxt.end)}")
        wait = int((when - moment).total_seconds() // 60) + 1
        sub = state.schedule_label() + ("" if current else f", in {sch.duration(wait)}")
    jobs = [(x.task.name, x.window) for x in planner_input.default_plan(p, windows, moment.month) if x.window]
    st.html(f'<div class="ww-panel"><div class="ww-row"><span class="ww-now">{head}</span><span class="ww-dim">{ui.escape(sub)}</span></div>{ui.ribbon(windows, jobs, minute)}</div>')


st.subheader("Power today", anchor=False)
today()
if mode == "official":
    ui.schedule_source()
a, b, _ = st.columns([1.2, 1.2, 2])
a.page_link("wattwise/views/load_shedding.py", label="Choose your feeder" if mode == "none" else "Schedule and reminders", icon=":material/power_off:")
b.page_link("wattwise/views/planner.py", label="Change planned jobs", icon=":material/event_available:")

if not items:
    st.info("Add your appliances to see where your units go.", icon=":material/add_circle:")
    st.page_link("wattwise/views/calculator.py", label="Add appliances", icon=":material/calculate:")
    st.stop()

left_col, right_col = st.columns(2, gap="large")
with left_col:
    st.subheader("Where the units go", anchor=False)
    st.caption("Estimated units a month, by appliance")
    charts.show(charts.bars([(x.name, x.kwh) for x in items]), "dash_units")
with right_col:
    st.subheader("Pace this billing cycle", anchor=False)
    if status:
        st.caption(f"From your reading of {ui.units(status.used)} units")
        charts.show(charts.pace(status.days_total, status.days_elapsed, status.used, status.projected, limit["threshold"]), "dash_pace")
    else:
        start, end = limits.cycle_bounds(now.date(), limit["cycle_day"])
        st.caption("From your appliance list. Add a meter reading in Limit guard for the real pace.")
        charts.show(charts.pace((end - start).days, 0, 0, monthly, limit["threshold"], estimated=True), "dash_pace")

recs = advisor.recommend(items, lambda u: state.estimate(u).total)
if recs:
    top = recs[0]
    st.subheader("Best next step", anchor=False)
    with st.container(border=True):
        c1, c2 = st.columns([3, 1], vertical_alignment="center")
        c1.markdown(f"**{top.title}**  \n{top.why}")
        c2.html(f'<div class="ww-now" style="color:#A3E635">{ui.rs(top.rupees_saved)} a month</div><div class="ww-dim">{top.units_saved:.0f} units, estimated</div>')
        c1.page_link("wattwise/views/savings.py", label="See all savings", icon=":material/savings:")

if p["history"]:
    st.subheader("Past months", anchor=False)
    st.caption(f"Units you entered. Amber months were above {limit['threshold']}.")
    charts.show(charts.history(p["history"][-12:], limit["threshold"]), "dash_history")

import datetime as dt

import pandas as pd
import streamlit as st

from wattwise.config import now_pkt
from wattwise.services import planner, planner_input, tariff
from wattwise.services import schedule as sch
from wattwise.ui import components as ui, state

p = state.profile()
now = now_pkt()
windows = state.outage_windows()
ui.header("Power window planner", "Say what you need to run and when it suits you. WattWise finds a time that stays clear of scheduled load-shedding.")
if p["schedule"]["mode"] == "none":
    st.info("No feeder chosen yet, so jobs only follow your preferred times.", icon=":material/power_off:")
    st.page_link("wattwise/views/load_shedding.py", label="Choose your feeder", icon=":material/power_off:")

NAMES = ["name", "watts", "minutes", "earliest", "latest"]


def table():
    return pd.DataFrame([{**r, "earliest": dt.time.fromisoformat(r["earliest"]), "latest": dt.time.fromisoformat(r["latest"])} for r in p["tasks"]], columns=NAMES).astype({"watts": float})


st.subheader("Jobs for the day", anchor=False)
have = {t["name"] for t in p["tasks"]}
extra = {a.name: a for a in state.appliances() if a.name not in have and a.hours < 24}
if extra:
    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
    pick = c1.selectbox("Add from your appliances", extra, index=None, placeholder="Choose an appliance")
    if c2.button("Add job", disabled=pick is None, width="stretch", icon=":material/add:"):
        a = extra[pick]
        p["tasks"].append({"name": a.name, "watts": a.watts * a.quantity, "minutes": max(5, min(720, round(a.hours * 60))), "earliest": "08:00", "latest": "22:00"})
        state.reset_editors()
        state.save()
        st.rerun()
base, key = state.editor_base("tasks", table)
edited = st.data_editor(base, key=key, num_rows="dynamic", hide_index=True, width="stretch", column_config={
    "name": st.column_config.TextColumn("Job", required=True, max_chars=60, width="medium"),
    "watts": st.column_config.NumberColumn("Watts", min_value=0, max_value=20000, default=500, required=True, format="%d"),
    "minutes": st.column_config.NumberColumn("Minutes needed", min_value=5, max_value=1440, step=5, default=60, required=True),
    "earliest": st.column_config.TimeColumn("Not before", format="h:mm a", default=dt.time(8), required=True, step=300),
    "latest": st.column_config.TimeColumn("Finish by", format="h:mm a", default=dt.time(22), required=True, step=300)})
rows = []
for r in edited.dropna(subset=NAMES).to_dict("records"):
    if r["earliest"] == r["latest"]:
        st.warning(f"{r['name']}: 'Not before' and 'Finish by' need to be different.")
        continue
    rows.append({"name": str(r["name"]), "watts": float(r["watts"]), "minutes": int(r["minutes"]), "earliest": f"{r['earliest']:%H:%M}", "latest": f"{r['latest']:%H:%M}"})
if rows != p["tasks"]:
    p["tasks"] = rows
    state.save()
    st.rerun()

home = p["home"]
c1, c2, c3 = st.columns(3, gap="medium", vertical_alignment="bottom")
buffer = c1.slider("Safety gap around load-shedding (minutes)", 0, 30, 10, step=5, help="K-Electric says its times may vary slightly.")
limit_load = c2.toggle(f"Keep the total under {home['load_kw']:g} kW", True, help="Avoids running too many of these jobs at once. Uses the sanctioned load in My home.")
peak = [sch.parse_slot("-".join(tariff.peak_window(now.month)))]
avoid_peak = c3.toggle("Avoid peak hours", home["category"] == "tou", help=f"{peak[0].label} this season. It only changes the bill on Time of Use meters.")

if not rows:
    st.info("Add a job above to get a plan.", icon=":material/add_circle:")
    st.stop()

result = planner.plan(planner_input.tasks(rows), windows, buffer, peak if avoid_peak else (), home["load_kw"] * 1000 if limit_load else None)
placed = [r for r in result if r.window]
st.subheader("Your plan", anchor=False)
st.html(f'<div class="ww-panel"><div class="ww-dim">{ui.escape(state.schedule_label())}</div>{ui.ribbon(windows, [(r.task.name, r.window) for r in placed], now.hour * 60 + now.minute)}</div>')
if p["schedule"]["mode"] == "official":
    ui.schedule_source()

TAGS = {"fits": ("#A3E635", "Fits your time"), "moved": ("#F59E0B", "Moved"), "impossible": ("#FB7185", "Does not fit")}
body = ""
for r in sorted(result, key=lambda r: r.window.start if r.window else 9999):
    colour, tag = TAGS[r.status]
    body += (f'<tr><td><b>{ui.escape(r.task.name)}</b><small>{r.task.watts:g} W for {sch.duration(r.task.minutes)}, {r.task.watts * r.task.minutes / 60000:.2f} units</small></td>'
             f'<td>{r.window.label if r.window else "No time found"}<small>{ui.escape(r.reason)}</small></td><td class="n"><span class="ww-tag" style="color:{colour}">{tag}</span></td></tr>')
st.html(f'<table class="ww"><tr><th>Job</th><th>Run it</th><th></th></tr>{body}</table>')

if placed:
    events = [(f"Run: {r.task.name}", "Planned in WattWise around the published schedule. Times may vary.", r.window) for r in placed]
    c1, c2 = st.columns([1, 2], vertical_alignment="center")
    c1.download_button("Add plan to calendar", sch.build_ics(events, now.date(), 7, 10, now), "wattwise-plan.ics", "text/calendar", type="primary", icon=":material/calendar_add_on:")
    c2.caption("Repeats for 7 days with a 10 minute reminder.")
if windows:
    longest = max(sch.powered_windows(windows), key=lambda w: w.minutes)
    st.markdown(f"**Before each window:** fill the water tank, charge phones and power banks, and cool the fridge without opening it. Your longest powered stretch is **{longest.label}**.")

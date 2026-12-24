import datetime as dt

import streamlit as st

from wattwise.config import nice_date, now_pkt
from wattwise.services import schedule as sch
from wattwise.ui import components as ui, state

p = state.profile()
s = p["schedule"]
now = now_pkt()
meta = sch.official()["meta"]
ui.header("Load-shedding schedule", f"K-Electric's own published timings for {len(sch.feeders())} feeders. A plan to work around, not a live outage status.")

MODES = {"official": "Find my feeder", "unlisted": "My feeder is not listed", "custom": "Enter my own timings"}


def set_mode():
    choice = st.session_state.w_mode or "official"
    s["mode"] = "none" if choice == "official" and not s["feeder"] else choice
    state.save()


st.session_state.w_mode = s["mode"] if s["mode"] in MODES else "official"
mode = st.segmented_control("How do you want to set it?", MODES, format_func=MODES.get, key="w_mode", on_change=set_mode, label_visibility="collapsed") or "official"

if mode == "official":
    names = {sch.feeder_key(f): f"{f['feeder']}  ({f['grid']})" for f in sch.feeders()}

    def set_feeder():
        s["feeder"] = st.session_state.w_feeder
        s["mode"] = "official" if s["feeder"] else "none"
        state.save()

    c1, c2 = st.columns([1, 2])
    grid = c1.selectbox("Grid station (optional)", sch.grids(), index=None, placeholder="All grids")
    options = [sch.feeder_key(f) for f in sch.feeders(grid)]
    if s["feeder"] and s["feeder"] not in options:
        options.insert(0, s["feeder"])
    st.session_state.w_feeder = s["feeder"]
    c2.selectbox("Feeder", options, index=None, format_func=names.get, key="w_feeder", on_change=set_feeder, placeholder="Type part of the name")
    with st.expander("Where do I find my feeder name?", icon=":material/help:"):
        st.markdown("It is in the **top section of your K-Electric bill**. You can also tap **Power** in the KE Live app, or call **118**. An area can have several feeders, so your neighbourhood's name alone is not enough.")
elif mode == "unlisted":
    st.info(f"K-Electric lists only feeders that face scheduled load-shedding. If yours is not in the list that applies from {nice_date(meta['effective_date'])}, no windows are published for it. Faults and maintenance can still happen.", icon=":material/info:")
else:
    with st.container(border=True):
        c1, c2, c3 = st.columns([1, 1, 1], vertical_alignment="bottom")
        a = c1.time_input("Power goes off", dt.time(14), step=300)
        b = c2.time_input("Power returns", dt.time(16), step=300)
        if c3.button("Add window", type="primary", width="stretch", disabled=a == b, icon=":material/add:"):
            slot = f"{a:%H:%M}-{b:%H:%M}"
            if slot not in s["custom"]:
                s["custom"] = sorted(s["custom"] + [slot])
                state.save()
                st.rerun()
        if s["custom"]:
            keep = st.pills("Your windows (tap one to remove it)", s["custom"], format_func=lambda x: sch.parse_slot(x).label, key=f"pills_{len(s['custom'])}")
            if keep:
                s["custom"] = [x for x in s["custom"] if x != keep]
                state.save()
                st.rerun()

windows = state.outage_windows()
if windows:
    current, when, nxt = sch.current_and_next(windows, now)
    wait = int((when - now).total_seconds() // 60) + 1
    st.subheader(state.schedule_label(), anchor=False)
    ui.stats([("Schedule for right now", "Off" if current else "On", f"until {sch.clock(current.end)}" if current else f"{sch.duration(wait)} until the next window", "warn" if current else "good"),
              ("Next window", sch.clock(nxt.start), f"to {sch.clock(nxt.end)}, {sch.duration(nxt.minutes)}"),
              ("Scheduled off each day", sch.duration(sch.outage_minutes(windows)), f"{len(windows)} windows"),
              ("Longest powered stretch", sch.duration(max(w.minutes for w in sch.powered_windows(windows))), max(sch.powered_windows(windows), key=lambda w: w.minutes).label)])
    st.html(f'<div class="ww-panel">{ui.ribbon(windows, now_minute=now.hour * 60 + now.minute)}</div>')
    if mode == "official":
        ui.schedule_source()
    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.subheader("Daily timings", anchor=False)
        rows = "".join(f'<tr><td>{w.label}{"<small>runs past midnight</small>" if w.end > sch.DAY else ""}</td><td class="n">{sch.duration(w.minutes)}</td></tr>' for w in windows)
        st.html(f'<table class="ww"><tr><th>Scheduled off</th><th class="n">Length</th></tr>{rows}</table>')
        if mode == "official":
            st.caption("**Days:** K-Electric's file gives one set of times with no day-by-day differences, so WattWise shows it for every day.")
    with c2:
        st.subheader("Reminders", anchor=False)
        st.markdown("Add the windows to Google, Apple or Outlook Calendar. Your phone then reminds you, even with WattWise closed.")
        d1, d2 = st.columns(2)
        days = d1.selectbox("Repeat for", [7, 14, 30], index=1, format_func=lambda x: f"{x} days")
        remind = d2.selectbox("Remind me", [0, 10, 15, 30, 60], index=2, format_func=lambda x: f"{x} min before" if x else "No reminder")
        origin = f"K-Electric schedule applicable from {nice_date(meta['effective_date'])}. {meta['source_page']}" if mode == "official" else "Timings you entered in WattWise."
        events = [("Scheduled load-shedding", f"{state.schedule_label()}. {origin} Times may vary. Not a live status.", w) for w in windows]
        st.download_button("Download calendar file", sch.build_ics(events, now.date(), days, remind, now), "wattwise-load-shedding.ics", "text/calendar", type="primary", icon=":material/calendar_add_on:")
        st.caption("Schedules change. Delete the old events when K-Electric publishes a new one.")
    st.page_link("wattwise/views/planner.py", label="Plan appliances around these times", icon=":material/event_available:")
elif mode == "official":
    st.info("Choose a feeder to see its times.", icon=":material/search:")
    ui.schedule_source()
elif mode == "custom":
    st.info("Add your first window above.", icon=":material/schedule:")

if (now.date() - dt.date.fromisoformat(meta["retrieved_date"])).days > 45:
    st.warning("This copy of the schedule is more than 45 days old. Check K-Electric's page for a newer one.", icon=":material/update:")

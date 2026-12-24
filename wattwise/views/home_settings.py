import json

import streamlit as st

from wattwise.services import storage, tariff
from wattwise.ui import components as ui, state

p = state.profile()
ui.header("My home", "Your connection details and your data. Your category and sanctioned load are printed on your K-Electric bill.")

c1, c2 = st.columns(2, gap="large")
with c1:
    st.subheader("Connection", anchor=False)
    labels = {k: v["label"] for k, v in tariff.tariff()["categories"].items()}
    state.bind(st.selectbox, "Consumer category", "home", "category", options=list(labels), format_func=labels.get)
    state.bind(st.number_input, "Sanctioned load (kW)", "home", "load_kw", min_value=0.5, max_value=100.0, step=0.5)
    state.bind(st.radio, "Phase", "home", "phase", options=["single", "three"], format_func=lambda x: f"{x.title()} phase", horizontal=True)
    if p["home"]["category"] == "tou":
        state.bind(st.slider, "Share of units used in peak hours", "home", "peak_share", min_value=0.0, max_value=1.0, step=0.05)
with c2:
    st.subheader("Taxes and charges", anchor=False)
    state.bind(st.toggle, "On the active taxpayer list", "home", "active_taxpayer", help="Homes not on the list pay 7.5% advance income tax on bills of Rs 25,000 or more.")
    state.bind(st.toggle, "In a cantonment area", "home", "cantonment", help="Municipal charges (MUCT) are not collected there.")
    state.bind(st.toggle, "Include the debt service surcharge", "home", "include_surcharge", help="Rs 3.23 a unit, as reported by Dawn. WattWise could not find a current official table for it, so you can switch it off.")
    bill = state.estimate(state.monthly_units())
    st.html(f'<div class="ww-panel"><div class="ww-dim">Estimate with these settings</div><div class="ww-now">{ui.rs(bill.total)} for {bill.units:,} units</div></div>')

st.subheader("Which category am I?", anchor=False)
months = [h["units"] for h in p["history"]]
st.markdown("""
- **Lifeline:** single phase, load up to 1 kW, and never above 100 units in the last twelve months.
- **Protected:** load below 5 kW and at or under 200 units in each of the past six months.
- **Unprotected:** load below 5 kW, with any of the past six months above 200 units.
- **Time of Use:** sanctioned load of 5 kW or more.
""")
st.page_link("wattwise/views/limit_guard.py", label="Check with my past units", icon=":material/speed:")

st.subheader("Your data", anchor=False)
st.markdown("WattWise is running on this computer and saves your household here automatically." if state.is_local()
            else "Your household lives only in this browser tab and is gone when you close it. Download a copy to keep it.")
c1, c2, c3 = st.columns(3, gap="medium")
c1.download_button("Download my household", storage.dumps(p), "wattwise-household.json", "application/json", width="stretch", icon=":material/download:")
with c2.popover("Load a saved household", width="stretch", icon=":material/upload:"):
    file = st.file_uploader("WattWise file", type="json")
    if file and st.button("Replace what is here", type="primary"):
        try:
            state.replace_profile(storage.normalise(json.loads(file.getvalue())))
            st.rerun()
        except ValueError as e:
            st.error(f"Could not load this file. {e}")
with c3.popover("Start again", width="stretch", icon=":material/restart_alt:"):
    st.markdown("This removes your appliances, past months and planned jobs.")
    if st.button("Erase and start empty", type="primary"):
        state.replace_profile(storage.default_profile(sample=False))
        st.rerun()
    if st.button("Erase and load the sample household"):
        state.replace_profile(storage.default_profile())
        st.rerun()

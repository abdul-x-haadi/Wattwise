"""WattWise entry point. Run with: streamlit run app.py"""
import streamlit as st

from wattwise import config
from wattwise.ui import state, theme

st.set_page_config(page_title="WattWise", page_icon="assets/icon.svg", layout="wide")
theme.inject()
st.logo("assets/logo.svg", icon_image="assets/icon.svg", size="large")

V = "wattwise/views/"
page = st.navigation({
    "Plan": [
        st.Page(V + "dashboard.py", title="Today", icon=":material/today:", default=True),
        st.Page(V + "load_shedding.py", title="Load-shedding", icon=":material/power_off:"),
        st.Page(V + "planner.py", title="Power planner", icon=":material/event_available:"),
    ],
    "Bill": [
        st.Page(V + "calculator.py", title="Bill calculator", icon=":material/calculate:"),
        st.Page(V + "savings.py", title="Savings advisor", icon=":material/savings:"),
        st.Page(V + "limit_guard.py", title="Limit guard", icon=":material/speed:"),
        st.Page(V + "scanner.py", title="Bill scanner", icon=":material/document_scanner:"),
    ],
    "Setup": [
        st.Page(V + "home_settings.py", title="My home", icon=":material/home:"),
        st.Page(V + "sources.py", title="Data and sources", icon=":material/verified:"),
    ],
})

if st.session_state.get("last_page") != page.title:
    state.reset_editors()
    st.session_state.last_page = page.title

with st.sidebar:
    st.caption(f"{config.TAGLINE}\n\nIndependent planning tool. Not affiliated with K-Electric. Faults and live status: KE Live app or 118.")

if state.profile()["is_sample"]:
    left, right = st.columns([4, 1], vertical_alignment="center")
    left.info("You are looking at a **sample household**. Edit anything, or start with an empty list of your own.", icon=":material/science:")
    if right.button("Start my own", type="primary", width="stretch"):
        fresh = state.storage.default_profile(sample=False)
        fresh["schedule"] = state.profile()["schedule"]
        state.replace_profile(fresh)
        st.switch_page(V + "calculator.py")

page.run()

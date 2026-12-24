import streamlit as st

from wattwise.services import advisor
from wattwise.services.consumption import total_kwh
from wattwise.ui import components as ui, state

ui.header("Savings advisor", "Changes ranked by what they take off your bill. Tick the ones you would really do and watch the total.")
items = state.appliances()
if not items:
    st.info("Add your appliances first. The advice is worked out from your own list.", icon=":material/add_circle:")
    st.page_link("wattwise/views/calculator.py", label="Add appliances", icon=":material/calculate:")
    st.stop()

recs = advisor.recommend(items, lambda u: state.estimate(u).total)
summary = st.container()
if not recs:
    st.success("Nothing on your list stands out. The habits below still help.", icon=":material/check_circle:")
chosen = []
for i, r in enumerate(recs):
    with st.container(border=True):
        c1, c2, c3 = st.columns([5, 1.3, 1.3], vertical_alignment="center")
        with c1:
            if st.checkbox(f"**{r.title}**", key=f"rec_{r.id}_{r.title}"):
                chosen.append(r)
            st.html(f'<div class="ww-dim" style="padding-left:1.7rem">{ui.escape(r.why)} <b>Assumes:</b> {ui.escape(r.assumption)}</div>')
        c2.html(f'<div class="ww-now">{r.units_saved:.1f} units</div><div class="ww-dim">saved a month</div>')
        c3.html(f'<div class="ww-now" style="color:#A3E635">{ui.rs(r.rupees_saved)}</div><div class="ww-dim">off the bill</div>')
        if r.effort == "Purchase" and r.rupees_saved >= 1:
            price = c1.number_input("What would it cost you in total? (Rs)", 0, 1_000_000, None, step=500, placeholder="Enter a quote", key=f"price_{r.id}_{r.title}",
                                    help="Enter a price you were quoted to see how long it takes to pay back.")
            if price:
                c1.markdown(f"Pays for itself in about **{price / r.rupees_saved:.0f} months** at this usage and tariff.")

before = total_kwh(items)
after = total_kwh(advisor.combine(items, chosen))
bill_before, bill_after = state.estimate(before), state.estimate(after)
with summary:
    ui.stats([("Bill now", ui.rs(bill_before.total), f"{bill_before.units:,} units, estimated"),
              ("Bill with ticked changes", ui.rs(bill_after.total), f"{bill_after.units:,} units, estimated", "main" if chosen else ""),
              ("You would save", ui.rs(bill_before.total - bill_after.total) + " a month", f"{len(chosen)} ticked, counted together" if chosen else "Tick a change below", "good" if chosen else "")])
    for floor in (100, 200, 300, 400, 500, 600, 700):
        gap = bill_before.units - floor
        if 0 < gap <= 25:
            drop = bill_before.total - state.estimate(floor).total
            st.info(f"You are **{gap} units above {floor}**. Getting to {floor} would lower the estimate by **{ui.rs(drop)}**, because the slab rate applies to more than the extra units.", icon=":material/trending_down:")
            break
    st.subheader("Ranked changes", anchor=False)

st.caption("Units come from the kWh formula on your list. Rupees come from working out the whole bill again, so a small change can be worth more when it crosses a slab. Real savings depend on real use.")
st.subheader("Good habits, no numbers claimed", anchor=False)
for name, tip in advisor.GENERAL_TIPS:
    st.markdown(f"**{name}.** {tip}")

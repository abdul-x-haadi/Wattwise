import pandas as pd
import streamlit as st

from wattwise.config import GROUPS, load_json, nice_date
from wattwise.services import tariff
from wattwise.services.consumption import Appliance, by_group
from wattwise.ui import charts, components as ui, state

p = state.profile()
ui.header("Bill calculator", "List what you run at home. WattWise turns it into units, then into an estimated K-Electric bill, line by line.")

presets = {x["name"]: x for x in load_json("appliances.json")["presets"]}
COLUMNS = ["name", "group", "watts", "quantity", "hours", "days"]

with st.container(border=True):
    c1, c2, c3 = st.columns([3, 1, 1], vertical_alignment="bottom")
    pick = c1.selectbox("Add a common appliance", presets, index=None, placeholder="Fan, fridge, AC, motor...")
    qty = c2.number_input("Quantity", 1, 50, 1)
    if c3.button("Add", type="primary", width="stretch", disabled=pick is None, icon=":material/add:"):
        x = presets[pick]
        p["appliances"].append(Appliance(x["name"], x["watts"], qty, x["hours"], x.get("days", 30), x["group"]).to_dict())
        state.reset_editors()
        state.save()
        st.rerun()
    st.caption("Presets use typical wattages. Correct them from the label on your own appliance. For fridges and inverter ACs, enter the hours the compressor really runs.")

base, key = state.editor_base("appliances", lambda: pd.DataFrame(p["appliances"], columns=COLUMNS).astype({"watts": float, "hours": float}))
edited = st.data_editor(base, key=key, num_rows="dynamic", hide_index=True, width="stretch", column_config={
    "name": st.column_config.TextColumn("Appliance", required=True, max_chars=60, width="medium"),
    "group": st.column_config.SelectboxColumn("Type", options=GROUPS, default="Other", required=True),
    "watts": st.column_config.NumberColumn("Watts", min_value=0, max_value=20000, required=True, format="%d"),
    "quantity": st.column_config.NumberColumn("Quantity", min_value=0, max_value=200, step=1, default=1, required=True),
    "hours": st.column_config.NumberColumn("Hours a day", min_value=0.0, max_value=24.0, step=0.05, default=1.0, required=True, format="%.2f"),
    "days": st.column_config.NumberColumn("Days a month", min_value=0, max_value=31, step=1, default=30, required=True),
})
rows = []
for r in edited.dropna(subset=COLUMNS).to_dict("records"):
    try:
        rows.append(Appliance.from_dict(r).to_dict())
    except ValueError as e:
        st.warning(str(e))
if rows != p["appliances"]:
    p["appliances"] = rows
    state.save()
    st.rerun()

items = state.appliances()
if not items:
    st.info("Your list is empty. Add your first appliance above, or type straight into the table.", icon=":material/add_circle:")
    st.stop()

monthly = state.monthly_units()
bill = state.estimate(monthly)
home = p["home"]
cat = tariff.tariff()["categories"][bill.category]["label"]
ui.stats([("Estimated monthly bill", ui.rs(bill.total), f"{cat}, {home['load_kw']:g} kW sanctioned load", "main"),
          ("Monthly use", f"{monthly:,.1f} units", f"Billed as {bill.units:,} whole units"),
          ("Average cost", f"Rs {bill.average_rate:,.1f}", "per unit, with fixed charges and taxes")])
for note in bill.notes:
    st.warning(note, icon=":material/info:")

tab1, tab2, tab3 = st.tabs(["Bill breakdown", "Units by appliance", "How it is worked out"])
with tab1:
    c1, c2 = st.columns([1.3, 1], gap="large")
    with c1:
        ui.bill_table(bill)
    with c2:
        st.markdown("**Your connection**")
        labels = {k: v["label"] for k, v in tariff.tariff()["categories"].items()}
        state.bind(st.selectbox, "Consumer category", "home", "category", options=list(labels), format_func=labels.get,
                   help="Printed on your bill. Not sure? My home checks K-Electric's definitions against your past units.")
        state.bind(st.number_input, "Sanctioned load (kW)", "home", "load_kw", min_value=0.5, max_value=100.0, step=0.5, help="Printed on your bill. Fixed charges depend on it.")
        if home["category"] == "tou":
            state.bind(st.slider, "Share of units used in peak hours", "home", "peak_share", min_value=0.0, max_value=1.0, step=0.05)
        st.page_link("wattwise/views/home_settings.py", label="More connection settings", icon=":material/home:")
        st.markdown("**An estimate, not your K-Electric bill.** It leaves out: " + "; ".join(x[0].lower() + x[1:] if not x.startswith("PTV") else x for x in tariff.tariff()["not_included"]) + ".")
with tab2:
    c1, c2 = st.columns([1.3, 1], gap="large")
    with c1:
        body = "".join(f'<tr><td>{ui.escape(a.name)}<small>{a.watts:g} W × {a.quantity} × {a.hours:g} h × {a.days} days ÷ 1000</small></td><td class="n">{a.kwh:,.1f}</td><td class="n">{(a.kwh / monthly if monthly else 0):.0%}</td></tr>'
                       for a in sorted(items, key=lambda a: -a.kwh))
        st.html(f'<table class="ww"><tr><th>Appliance</th><th class="n">Units a month</th><th class="n">Share</th></tr>{body}<tr class="sum"><td>Total</td><td class="n">{monthly:,.1f}</td><td></td></tr></table>')
    with c2:
        st.markdown("**By type**")
        charts.show(charts.bars(list(by_group(items).items()), " units"), "calc_groups")
with tab3:
    m = tariff.tariff()["meta"]
    st.markdown(f"""
1. **Units.** `kWh = watts × quantity × hours × days ÷ 1000` for each appliance, then added up and rounded to a whole number.
2. **Energy charge.** Unprotected and lifeline homes pay their slab's rate on **every** unit. Protected homes pay the lower rate on the first 100 units and the higher one on the rest.
3. **Fixed charge.** Your slab's rate per kW times your sanctioned load.
4. **Adjustments.** Fuel and quarterly adjustments, only for the months they were notified for, plus the debt service surcharge.
5. **Duty and tax.** 1.5% electricity duty on variable charges, then 18% GST on charges, adjustments and duty. Municipal charges are a flat amount.

The GST base is WattWise's reading of K-Electric's statement that GST applies to the total bill amount. Base rates were notified on {nice_date(m['notified_date'])} and last checked on {nice_date(m['last_checked'])}.
""")
    st.page_link("wattwise/views/sources.py", label="See every rate and its source", icon=":material/verified:")

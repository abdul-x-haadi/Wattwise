import streamlit as st

from wattwise.config import nice_date, now_pkt
from wattwise.services import schedule as sch
from wattwise.services import tariff
from wattwise.ui import components as ui

t = tariff.tariff()
ui.header("Data and sources", "Every rate and timing WattWise uses, where it came from and how far to trust it.")


def link(key):
    s = t["sources"][key]
    return f'<a href="{ui.escape(s["url"])}" target="_blank" rel="noopener">{ui.escape(s["title"])}</a>'


today = now_pkt().date()
tab1, tab2, tab3, tab4 = st.tabs(["Unit rates", "Adjustments and taxes", "Load-shedding", "What is estimated"])
with tab1:
    rows = ""
    for c in t["categories"].values():
        if c["slab_method"] == "time_of_use":
            rows += f'<tr><td>{c["label"]}</td><td>Peak</td><td class="n">{c["peak_rate"]:.2f}</td><td class="n" rowspan="2">{c["fixed_per_kw"]}<small>on half the load, or MDI if higher</small></td></tr><tr><td></td><td>Off-peak</td><td class="n">{c["offpeak_rate"]:.2f}</td></tr>'
            continue
        low = 1
        for s in c["slabs"]:
            rows += f'<tr><td>{c["label"]}</td><td>{f"{low}-{s["upto"]}" if s["upto"] else f"Above {low - 1}"} units</td><td class="n">{s["rate"]:.2f}</td><td class="n">{s["fixed_per_kw"] or "None"}</td></tr>'
            low = (s["upto"] or 0) + 1
    st.html(f'<table class="ww"><tr><th>Category</th><th>Slab</th><th class="n">Rs per unit</th><th class="n">Fixed, Rs per kW a month</th></tr>{rows}</table>')
    st.html(f'<div class="ww-src">{link("sro279")}. Notified {nice_date(t["meta"]["notified_date"])}, last checked {nice_date(t["meta"]["last_checked"])}. {ui.escape(t["meta"]["status_note"])}</div>')
    peak = tariff.peak_window(today.month)
    st.caption(f"Peak hours this season: {sch.parse_slot('-'.join(peak)).label}. Peak rates apply only to Time of Use meters.")
with tab2:
    rows = ""
    for a in t["per_unit_adjustments"]:
        until = f"{nice_date(a['valid_from'])} to {nice_date(a['valid_to'])}" if a["valid_to"] else "Still charged when last checked"
        tag = '<span class="ww-tag" style="color:#A3E635">Official</span>' if a["confidence"] == "official" else '<span class="ww-tag" style="color:#F59E0B">Press report</span>'
        rows += f'<tr><td>{a["label"]}<small>{until}. Lifeline homes are exempt.</small><small>{link(a["source"])}</small></td><td class="n">Rs {a["rates"]["unprotected"]:g} a unit</td><td class="n">{tag}</td></tr>'
    x = t["taxes"]
    official = '<span class="ww-tag" style="color:#A3E635">Official</span>'
    rows += f'<tr><td>{x["electricity_duty"]["label"]}<small>of variable charges</small><small>{link("ke_tariff")}</small></td><td class="n">1.5%</td><td class="n">{official}</td></tr>'
    rows += f'<tr><td>{x["gst"]["label"]}<small>of charges, adjustments and duty</small><small>{link("ke_faq")}</small></td><td class="n">18%</td><td class="n">{official}</td></tr>'
    rows += f'<tr><td>{x["income_tax"]["label"]}<small>bills of Rs 25,000 or more, if not on the active taxpayer list</small><small>{link("ke_tariff")}</small></td><td class="n">7.5%</td><td class="n">{official}</td></tr>'
    rows += f'<tr><td>{x["muct"]["label"]}<small>by slab. {x["muct"]["note"]}</small><small>{link("ke_faq")}</small></td><td class="n">Rs 0 to 300</td><td class="n">{official}</td></tr>'
    st.html(f'<table class="ww"><tr><th>Charge</th><th class="n">Rate</th><th class="n">Source type</th></tr>{rows}</table>')
with tab3:
    m = sch.official()["meta"]
    st.markdown(f"**{m['title']}**, published by {m['publisher']}. Applicable from **{nice_date(m['effective_date'])}**, last checked {nice_date(m['retrieved_date'])}. It covers {len(sch.feeders())} feeders on {len(sch.grids())} grids.")
    st.markdown("All of the rows were read from the PDF's own table, with no rows skipped or filled in. K-Electric calls the schedule tentative, says times may vary slightly, and reviews feeders from time to time.")
    st.html(f'<div class="ww-src"><a href="{m["source_page"]}" target="_blank" rel="noopener">K-Electric schedule page</a> · <a href="{m["source_url"]}" target="_blank" rel="noopener">The PDF used here</a></div>')
with tab4:
    st.markdown("""
- **Appliance wattages** in the preset list are typical planning values, not measurements.
- **Monthly units** follow from the hours you enter. Fridges and inverter ACs cycle on and off, so theirs are the least certain.
- **Bills** use today's rates. K-Electric's meter reading, billing period and category decide the real one.
- **Savings** are the difference between two estimates. They are not a promise.
- **GST base** and the way the slabs combine are WattWise's reading of the published rules.
- **Protected status** is K-Electric's decision. WattWise only compares your numbers with the published definition.
""")
    st.markdown("**Left out of the estimate:** " + "; ".join(t["not_included"]) + ".")

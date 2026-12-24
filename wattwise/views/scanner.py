import datetime as dt

import pandas as pd
import streamlit as st

from wattwise.config import now_pkt
from wattwise.services import bill_scanner as scan
from wattwise.ui import components as ui, state

p = state.profile()
ui.header("Bill scanner", "Photograph your K-Electric bill. Gemini reads the numbers and explains them in English and Roman Urdu. You check them before anything is used.")

key = scan.find_api_key(st.secrets) or st.session_state.get("gemini_key")
tab_scan, tab_manual, tab_terms = st.tabs(["Scan a photo", "Type it in", "Bill terms explained"])


def keep(data, source):
    st.session_state.bill_data, st.session_state.bill_source = data, source
    st.session_state.bill_version = st.session_state.get("bill_version", 0) + 1


with tab_scan:
    if not key:
        with st.container(border=True):
            st.markdown("**Connect Gemini to scan real bills**")
            st.markdown("Get a free key from [Google AI Studio](https://aistudio.google.com/apikey), then paste it here for this visit only. To keep it, put it in `.streamlit/secrets.toml` as the README shows.")
            c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
            typed = c1.text_input("Gemini API key", type="password", autocomplete="off")
            if c2.button("Use this key", type="primary", width="stretch", disabled=not typed.strip()):
                st.session_state.gemini_key = typed.strip()
                st.rerun()
    c1, c2 = st.columns(2, gap="large")
    with c1:
        way = st.segmented_control("Photo from", ["Upload", "Camera"], default="Upload", label_visibility="collapsed") or "Upload"
        photo = st.file_uploader("Bill photo", type=["jpg", "jpeg", "png", "webp"]) if way == "Upload" else st.camera_input("Bill photo")
        if st.button("Try it with sample data", icon=":material/science:"):
            keep(scan.SAMPLE, "sample")
    with c2:
        if photo:
            crop = st.slider("Keep only this part of the photo (%)", 0, 100, (0, 100), help="Cut off your name, address and account number. Only the part you see below is sent.")
            try:
                image = scan.prepare_image(photo.getvalue(), crop[0] / 100, crop[1] / 100)
                st.image(image, caption="Exactly what will be sent", width="stretch")
                agreed = st.checkbox("Send this image to Google Gemini. On Google's free tier, content may be used to improve Google's products.")
                if st.button("Read my bill", type="primary", disabled=not (agreed and key), icon=":material/document_scanner:"):
                    with st.spinner("Reading the bill..."):
                        keep(scan.scan(image, key), "scan")
                if not key:
                    st.caption("Add a Gemini key above to scan.")
            except scan.ScanError as e:
                st.error(str(e))
        else:
            st.markdown("**For a clean read**\n- Lay the bill flat in good light.\n- Include the units, the charges table and the billing month.\n- Crop out your name and account number.")
            st.caption("WattWise does not save the photo. It asks Gemini to skip personal details and not to store the request.")

with tab_manual:
    st.markdown("No key, or a blurry photo? Copy four numbers from the bill.")
    if st.button("Open a blank form", icon=":material/edit:"):
        keep(scan.BillData(is_electricity_bill=True), "manual")

with tab_terms:
    urdu = st.toggle("Roman Urdu", key="terms_urdu")
    for term, english, roman in scan.GLOSSARY:
        st.markdown(f"**{term}.** {roman if urdu else english}")

data = st.session_state.get("bill_data")
if not data:
    st.stop()

src, v = st.session_state.bill_source, st.session_state.bill_version
st.divider()
st.subheader("Check the values", anchor=False)
if src == "sample":
    st.warning("Sample data, not a real bill.", icon=":material/science:")
elif src == "scan":
    st.info("AI can misread digits. Compare each value with your bill before you confirm.", icon=":material/fact_check:")

if data.explanation_english:
    with st.container(border=True):
        lang = st.segmented_control("Language", ["English", "Roman Urdu"], default="English", key=f"lang_{v}", label_visibility="collapsed")
        st.text(data.explanation_roman_urdu if lang == "Roman Urdu" and data.explanation_roman_urdu else data.explanation_english)

today = now_pkt().date()
months = [f"{y}-{m + 1:02d}" for y, m in (divmod(today.year * 12 + today.month - 1 - i, 12) for i in range(24))]
with st.form(f"confirm_{v}"):
    c1, c2, c3, c4 = st.columns(4)
    month = c1.selectbox("Billing month", months, index=months.index(data.billing_month) if data.billing_month in months else None, placeholder="Choose")
    units = c2.number_input("Units billed", 0, 20000, None if data.units_consumed is None else min(20000, max(0, round(data.units_consumed))))
    load = c3.number_input("Sanctioned load (kW)", 0.5, 100.0, None if not data.sanctioned_load_kw else min(100.0, max(0.5, float(data.sanctioned_load_kw))), step=0.5)
    current = c4.number_input("This month's charges (Rs)", 0.0, None, None if data.current_charges is None else max(0.0, float(data.current_charges)), help="Without arrears, if your bill shows them separately.")
    if data.charges:
        st.dataframe(pd.DataFrame([{"Charge on the bill": x.label, "Rs": x.amount} for x in data.charges]), hide_index=True, width="stretch")
    facts = [f"{k}: {x}" for k, x in (("Period", f"{data.period_start} to {data.period_end}" if data.period_start and data.period_end else None), ("Category printed", data.tariff_category), ("Payable by due date", ui.rs(data.amount_payable) if data.amount_payable is not None else None), ("Due", data.due_date)) if x]
    if facts:
        st.text("   |   ".join(facts))
    confirmed = st.form_submit_button("These are right, use them", type="primary", icon=":material/check:")

if confirmed:
    if month is None or units is None:
        st.error("Billing month and units are needed.")
    else:
        save_it = src != "sample" or p["is_sample"]
        if save_it:
            p["history"] = sorted([h for h in p["history"] if h["month"] != month] + [{"month": month, "units": int(units)}], key=lambda h: h["month"])[-24:]
            if load:
                p["home"]["load_kw"] = float(load)
            state.save()
            st.success(f"Saved {units:,} units for {month}. They now count in Limit guard and your past months.", icon=":material/check_circle:")
        else:
            st.info("Sample values are not saved to your own household.", icon=":material/science:")
        est = state.estimate(units)
        if current:
            gap = current - est.total
            ui.stats([("Your bill", ui.rs(current), "this month's charges"), ("WattWise estimate", ui.rs(est.total), "at today's rates and your category"), ("Difference", ui.rs(abs(gap)), "bill is higher" if gap > 0 else "bill is lower")])
            st.caption("A gap is normal when the bill is from a month with other adjustments, or has items WattWise leaves out. Check your category in My home too.")
        else:
            st.markdown(f"At today's rates and your category, {units:,} units is about **{ui.rs(est.total)}**.")

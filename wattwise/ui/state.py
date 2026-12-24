"""Session profile: one dict, edited by widgets through ``bind`` and saved after each change."""
import streamlit as st

from wattwise.services import schedule as sch
from wattwise.services import storage, tariff
from wattwise.services.consumption import Appliance, total_kwh


def is_local() -> bool:
    """Only write files when the app runs on the user's own computer, never on a shared host."""
    try:
        return (st.context.url or "").split("//")[-1].split("/")[0].split(":")[0] in ("localhost", "127.0.0.1")
    except Exception:
        return False


def profile() -> dict:
    if "profile" not in st.session_state:
        st.session_state.profile = (storage.load_local() if is_local() else None) or storage.default_profile()
    return st.session_state.profile


def save():
    if is_local():
        try:
            storage.save_local(profile())
        except OSError:
            pass  # read-only folder: the session copy still works


def replace_profile(new: dict):
    st.session_state.profile = new
    reset_editors()
    for key in [k for k in st.session_state if str(k).startswith(("rec_", "price_"))]:
        del st.session_state[key]
    save()


def reset_editors():
    """Table editors keep their own base data; drop it when the profile changes elsewhere."""
    for key in [k for k in st.session_state if str(k).startswith("base_")]:
        del st.session_state[key]
    st.session_state.editor_version = st.session_state.get("editor_version", 0) + 1


def editor_base(name, build):
    """(stable base table, widget key). Rebuilding it on every run would discard edits."""
    if f"base_{name}" not in st.session_state:
        st.session_state[f"base_{name}"] = build()
    return st.session_state[f"base_{name}"], f"{name}_{st.session_state.get('editor_version', 0)}"


def bind(widget, label, section, field, on_change=None, **kwargs):
    """Two-way binding between a widget and profile[section][field]."""
    key = f"w_{section}_{field}"
    st.session_state[key] = profile()[section][field]

    def changed():
        profile()[section][field] = st.session_state[key]
        if on_change:
            on_change()
        save()

    return widget(label, key=key, on_change=changed, **kwargs)


def appliances() -> list[Appliance]:
    return [Appliance.from_dict(a) for a in profile()["appliances"]]


def monthly_units() -> float:
    return total_kwh(appliances())


def estimate(units, category=None):
    h = profile()["home"]
    return tariff.estimate_bill(units, category or h["category"], h["load_kw"], peak_share=h["peak_share"], phase=h["phase"],
                                active_taxpayer=h["active_taxpayer"], cantonment=h["cantonment"], include_surcharge=h["include_surcharge"])


def outage_windows() -> list:
    s = profile()["schedule"]
    if s["mode"] == "official" and (f := sch.find_feeder(s["feeder"])):
        return sch.parse_slots(f["slots"])
    return sch.parse_slots(s["custom"]) if s["mode"] == "custom" else []


def schedule_label() -> str:
    s = profile()["schedule"]
    if s["mode"] == "official":
        f = sch.find_feeder(s["feeder"])
        return f"{f['feeder']} feeder, {f['grid']} grid"
    return {"custom": "Timings you entered", "unlisted": "Feeder not on K-Electric's load-shed list"}.get(s["mode"], "No feeder chosen")

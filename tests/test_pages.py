"""Run every page through Streamlit's own test runner and fail on any exception."""
import copy
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from wattwise.services import storage

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted(p.name for p in (ROOT / "wattwise" / "views").glob("*.py") if p.name != "__init__.py")


def variant(kind):
    p = storage.default_profile(sample=kind == "sample")
    if kind == "full":
        p["appliances"] = [{"name": "<b>AC</b>", "watts": 1800, "quantity": 1, "hours": 8, "days": 30, "group": "Cooling"}]
        p["home"] |= {"category": "tou", "load_kw": 6.0, "active_taxpayer": False}
        p["limit"] |= {"used": 260.0, "used_on": "2099-01-01"}
        p["history"] = [{"month": "2026-10", "units": 240}, {"month": "2026-11", "units": 180}]
        p["schedule"] = {"mode": "official", "feeder": "ELENDER RD|TIBET CENTER", "custom": []}
    if kind == "custom":
        p["schedule"] = {"mode": "custom", "feeder": None, "custom": ["14:00-16:00", "23:00-01:00"]}
        p["home"]["category"] = "protected"
    return p


def run(page, profile):
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20)
    at.session_state["profile"] = copy.deepcopy(profile)
    at.run()
    if page != "dashboard.py":
        at.switch_page(f"wattwise/views/{page}").run()
    assert not at.exception, [e.value for e in at.exception]
    return at


@pytest.mark.parametrize("kind", ["sample", "empty", "full", "custom"])
@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page, kind):
    at = run(page, variant(kind))
    assert at.title


def test_choosing_a_feeder_sticks():
    at = run("load_shedding.py", variant("sample"))
    at.selectbox(key="w_feeder").set_value("VALIKA|POLE 49").run()
    assert at.session_state["profile"]["schedule"] == {"mode": "official", "feeder": "VALIKA|POLE 49", "custom": []}
    assert not at.exception


def test_changing_category_changes_profile():
    at = run("home_settings.py", variant("sample"))
    at.selectbox(key="w_home_category").set_value("protected").run()
    assert at.session_state["profile"]["home"]["category"] == "protected" and not at.exception


def test_sample_scan_needs_confirmation():
    at = run("scanner.py", variant("sample"))
    next(b for b in at.button if b.label.startswith("Try it")).click().run()
    assert at.session_state["profile"]["history"] == []
    next(b for b in at.button if b.label.startswith("These are right")).click().run()
    assert at.session_state["profile"]["history"] == [{"month": "2026-11", "units": 236}] and not at.exception


def test_sample_scan_never_touches_a_real_household():
    at = run("scanner.py", variant("empty"))
    next(b for b in at.button if b.label.startswith("Try it")).click().run()
    next(b for b in at.button if b.label.startswith("These are right")).click().run()
    assert at.session_state["profile"]["history"] == [] and not at.exception


def test_adding_a_preset_appliance():
    at = run("calculator.py", variant("empty"))
    next(s for s in at.selectbox if s.label.startswith("Add a common")).set_value("Refrigerator").run()
    next(b for b in at.button if b.label == "Add").click().run()
    assert [a["name"] for a in at.session_state["profile"]["appliances"]] == ["Refrigerator"] and not at.exception


def test_start_my_own_clears_the_sample_but_keeps_the_feeder():
    p = variant("sample")
    p["schedule"] = {"mode": "official", "feeder": "VALIKA|POLE 49", "custom": []}
    at = run("dashboard.py", p)
    next(b for b in at.button if b.label == "Start my own").click().run()
    after = at.session_state["profile"]
    assert after["appliances"] == [] and not after["is_sample"] and after["schedule"]["feeder"] == "VALIKA|POLE 49"

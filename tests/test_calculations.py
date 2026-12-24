import datetime as dt

import pytest

from wattwise.services import advisor, limits, tariff
from wattwise.services.consumption import Appliance, by_group, monthly_kwh, total_kwh

DEC = dt.date(2026, 12, 25)


def bill(units, cat="unprotected", **kw):
    kw.setdefault("on_date", DEC)
    return tariff.estimate_bill(units, cat, kw.pop("load_kw", 2), **kw)


def test_kwh_formula():
    assert monthly_kwh(1000, 1, 1, 30) == 30
    assert monthly_kwh(80, 3, 8, 30) == pytest.approx(57.6)


def test_totals_and_groups():
    items = [Appliance("a", 1000, 1, 1, 30, "Pump"), Appliance("b", 100, 2, 5, 30, "Fans"), Appliance("c", 100, 1, 5, 30, "Fans")]
    assert total_kwh(items) == pytest.approx(75)
    assert by_group(items) == {"Fans": pytest.approx(45), "Pump": pytest.approx(30)}


@pytest.mark.parametrize("kw", [{"hours": 25}, {"watts": -1}, {"days": 32}, {"quantity": -1}, {"name": " "}])
def test_bad_appliance_rejected(kw):
    with pytest.raises(ValueError):
        Appliance(**({"name": "x", "watts": 10} | kw))


# Expected values are hand-worked from S.R.O. 279(I)/2026, Annex-C.
@pytest.mark.parametrize("units,cat,energy", [
    (50, "lifeline", 50 * 3.95), (51, "lifeline", 51 * 7.74), (100, "protected", 1054), (150, "protected", 1054 + 50 * 13.01),
    (200, "protected", 1054 + 1301), (100, "unprotected", 2244), (101, "unprotected", 101 * 28.91),
    (250, "unprotected", 250 * 33.10), (700, "unprotected", 700 * 41.85), (701, "unprotected", 701 * 47.20)])
def test_energy_charges(units, cat, energy):
    assert bill(units, cat).amount("energy") == pytest.approx(energy)


@pytest.mark.parametrize("units,cat,fixed", [(80, "lifeline", 0), (80, "protected", 400), (180, "protected", 600), (80, "unprotected", 550),
                                             (300, "unprotected", 700), (501, "unprotected", 1350)])
def test_fixed_charges_follow_slab_and_load(units, cat, fixed):
    assert bill(units, cat).amount("fixed") == pytest.approx(fixed)


def test_full_bill_worked_by_hand():
    b = bill(250)
    energy, fixed, duty = 250 * 33.10, 700, 250 * 33.10 * 0.015
    adjustments = 250 * (2.86 + 1.1948 + 3.23)
    before_gst = energy + fixed + adjustments + duty
    assert b.total == pytest.approx(before_gst * 1.18 + 40)


def test_tou():
    b = bill(500, "tou", load_kw=6, peak_share=0.2)
    assert b.amount("energy") == pytest.approx(100 * 46.85 + 400 * 34.53)
    assert b.amount("fixed") == pytest.approx(3 * 675)
    assert bill(500, "tou", load_kw=6, mdi_kw=4).amount("fixed") == pytest.approx(4 * 675)


def test_category_falls_back_above_its_limit():
    assert bill(200, "protected").category == "protected"
    b = bill(201, "protected")
    assert b.category == "unprotected" and b.notes and b.total == pytest.approx(bill(201).total)


def test_adjustments_expire():
    later = bill(250, on_date=dt.date(2027, 3, 1))
    assert later.amount("fca") == later.amount("qta") == 0
    assert len(later.notes) == 2
    assert bill(250, on_date=dt.date(2027, 2, 28)).amount("fca") > 0


def test_lifeline_pays_no_adjustments():
    b = bill(80, "lifeline")
    assert not any(b.amount(x) for x in ("fca", "qta", "dss", "fixed"))


def test_minimum_charge_only_without_fixed_charge():
    assert bill(5, "lifeline").amount("energy") + bill(5, "lifeline").amount("minimum") == 75
    assert bill(0).amount("minimum") == 0


def test_income_tax_and_muct():
    assert bill(300, active_taxpayer=False).amount("income_tax") == 0
    b = bill(600, active_taxpayer=False)
    base = b.total - b.amount("income_tax") - b.amount("muct")
    assert b.amount("income_tax") == pytest.approx(base * 0.075)
    assert bill(600).amount("income_tax") == 0
    assert bill(600, cantonment=True).amount("muct") == 0
    assert bill(600).amount("muct") == 150


def test_every_line_has_a_known_source():
    for cat in tariff.tariff()["categories"]:
        for line in bill(90, cat).lines:
            assert tariff.source(line.source)["url"].startswith("https://")


def test_category_guidance():
    assert tariff.suggest_category(6, [])[0] == "tou"
    assert tariff.suggest_category(2, [150] * 6)[0] == "protected"
    assert tariff.suggest_category(2, [150] * 5 + [201])[0] == "unprotected"
    assert tariff.suggest_category(2, [150] * 3)[0] is None
    assert tariff.suggest_category(1, [80] * 6, max_twelve_months=95)[0] == "lifeline"


def test_peak_window_by_season():
    assert tariff.peak_window(12) == ("18:00", "22:00")
    assert tariff.peak_window(6) == ("18:30", "22:30")


def test_cycle_bounds():
    assert limits.cycle_bounds(dt.date(2026, 12, 25), 1) == (dt.date(2026, 12, 1), dt.date(2027, 1, 1))
    assert limits.cycle_bounds(dt.date(2027, 1, 5), 20) == (dt.date(2026, 12, 20), dt.date(2027, 1, 20))
    assert limits.cycle_bounds(dt.date(2027, 3, 1), 31) == (dt.date(2027, 2, 28), dt.date(2027, 3, 31))


@pytest.mark.parametrize("used,level", [(0, "none"), (100, "safe"), (150, "watch"), (170, "risk"), (200, "risk"), (201, "over")])
def test_limit_levels(used, level):
    assert limits.check_limit(used, 200, DEC, 1).level == level


def test_limit_allowance():
    s = limits.check_limit(140, 200, dt.date(2026, 12, 21), 1)
    assert (s.days_elapsed, s.days_left) == (21, 10)
    assert s.daily_allowance == pytest.approx(6)
    assert limits.check_limit(140, 200, dt.date(2026, 12, 31), 1).daily_allowance == 0


HOME = [Appliance("Ceiling fan", 80, 3, 8, 30, "Fans"), Appliance("Air conditioner", 1300, 1, 6, 30, "Cooling"), Appliance("Clothes iron", 1000, 1, .5, 26, "Laundry")]


def test_advice_is_ranked_and_never_exceeds_usage():
    recs = advisor.recommend(HOME, lambda u: bill(u).total)
    assert recs and [r.rupees_saved for r in recs] == sorted((r.rupees_saved for r in recs), reverse=True)
    assert all(0 < r.units_saved <= HOME[r.index].kwh for r in recs)


def test_combined_advice_is_not_double_counted():
    recs = [r for r in advisor.recommend(HOME, lambda u: bill(u).total) if r.index == 0]
    assert len(recs) == 2
    after = advisor.combine(HOME, recs)
    assert after[0].watts == 35 and after[0].hours == 7
    assert total_kwh(HOME) - total_kwh(after) < sum(r.units_saved for r in recs)
    assert advisor.combine(HOME, []) == HOME

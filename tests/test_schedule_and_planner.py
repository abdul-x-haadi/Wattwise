import datetime as dt

import pytest

from wattwise.config import PKT
from wattwise.services import schedule as s
from wattwise.services.planner import Task, plan

SLOTS = s.parse_slots(["10:35-14:35", "15:35-19:05", "20:05-23:05", "00:35-02:05"])
LATE = s.parse_slots(["17:05-21:05", "23:05-01:35"])


def at(h, m=0):
    return dt.datetime(2026, 12, 25, h, m, tzinfo=PKT)


def test_official_dataset_is_complete():
    data = s.official()
    assert data["meta"]["effective_date"] == "2026-10-23" and data["meta"]["source_url"].startswith("https://www.ke.com.pk/")
    assert len(data["feeders"]) == 651
    assert len({s.feeder_key(f) for f in data["feeders"]}) == 651
    assert sum(len(s.parse_slots(f["slots"])) for f in data["feeders"]) == 2604


def test_known_feeders_match_the_pdf():
    """Read off the rendered PDF pages by eye."""
    assert s.find_feeder("ELENDER RD|TIBET CENTER")["slots"] == ["10:05-13:35", "15:05-18:35", "19:35-23:05", "00:35-02:05"]
    assert s.find_feeder("WEST WHARF|SEA MILL")["slots"] == ["07:05-09:35", "11:05-14:05", "16:05-19:35", "20:35-23:35"]
    assert s.find_feeder("VALIKA|POLE 49")["slots"] == ["09:35-11:05", "15:05-17:05", "19:05-20:35", "21:35-22:35"]


def test_powered_and_outage_cover_the_day_for_every_feeder():
    for f in s.feeders():
        w = s.parse_slots(f["slots"])
        assert s.outage_minutes(w) + sum(x.minutes for x in s.powered_windows(w)) == s.DAY


def test_current_and_next():
    current, when, _ = s.current_and_next(LATE, at(0, 30))
    assert current.start == 23 * 60 + 5 and when == at(17, 5)
    current, when, _ = s.current_and_next(LATE, at(21, 5))
    assert current is None and when == at(23, 5)
    current, when, _ = s.current_and_next(LATE, at(23, 5))
    assert current and when == at(17, 5) + dt.timedelta(days=1)
    assert s.current_and_next([], at(1)) == (None, None, None)


@pytest.mark.parametrize("bad", ["10:00-10:00", "25:00-26:00", "ab-cd", "10:75-11:00"])
def test_bad_slots(bad):
    with pytest.raises(ValueError):
        s.parse_slot(bad)


def test_ics():
    text = s.build_ics([("Load-shedding, published", "Times may vary; check KE Live", LATE[1])], dt.date(2026, 12, 25), 30, 15, at(9))
    assert "DTSTART:20261225T180500Z" in text and "DTEND:20261225T203500Z" in text
    assert "RRULE:FREQ=DAILY;COUNT=30" in text and "TRIGGER:-PT15M" in text and "SUMMARY:Load-shedding\\, published" in text
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))


def clear(placement, outages):
    w = placement.window
    busy = {m % s.DAY for o in outages for m in range(o.start, o.end)}
    return not busy & {m % s.DAY for m in range(w.start, w.end)}


def test_planner_avoids_every_window_on_every_feeder():
    tasks = [Task("pump", 750, 60, 360, 720), Task("wash", 500, 90, 540, 1020), Task("iron", 1000, 30, 1080, 1380)]
    for slots in {tuple(f["slots"]) for f in s.feeders()}:
        w = s.parse_slots(slots)
        for p in plan(tasks, w):
            assert p.status != "impossible" and clear(p, w), (slots, p)


def test_planner_moves_when_the_preference_is_blocked():
    p = plan([Task("iron", 1000, 60, 11 * 60, 13 * 60)], SLOTS)[0]
    assert p.status == "moved" and clear(p, SLOTS)


def test_planner_reports_impossible():
    assert plan([Task("long", 100, 20 * 60, 0, 1439)], SLOTS)[0].status == "impossible"


def test_planner_without_outages_uses_preferred_start():
    p = plan([Task("x", 100, 60, 600, 720)], [])[0]
    assert p.status == "fits" and p.window.start == 600


def test_planner_past_midnight_range():
    p = plan([Task("charge", 300, 120, 22 * 60, 6 * 60)], LATE)[0]
    assert p.status == "fits" and clear(p, LATE)


def test_planner_avoids_peak_and_overload():
    peak = [s.Window(1080, 1320)]
    p = plan([Task("iron", 1000, 60, 1080, 1410)], [], avoid=peak)[0]
    assert p.window.start >= 1320
    a, b = plan([Task("a", 1500, 60, 600, 900), Task("b", 1500, 60, 600, 900)], [], load_limit=2000)
    assert a.window.end <= b.window.start or b.window.end <= a.window.start
    assert plan([Task("big", 3000, 60, 600, 900)], [], load_limit=2000)[0].window

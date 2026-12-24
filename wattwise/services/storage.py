"""Household profile: validation, defaults and optional local autosave."""
import copy
import datetime as dt
import json
import math

from wattwise.config import GROUPS, LOCAL_PROFILE, load_json
from wattwise.services.consumption import Appliance
from wattwise.services.schedule import find_feeder, parse_slots

VERSION = 1


def default_profile(sample=True) -> dict:
    return {
        "version": VERSION,
        "is_sample": sample,
        "appliances": copy.deepcopy(load_json("appliances.json")["sample_household"]) if sample else [],
        "home": {"category": "unprotected", "load_kw": 2.0, "phase": "single", "peak_share": 0.2,
                 "active_taxpayer": True, "cantonment": False, "include_surcharge": True},
        "limit": {"threshold": 200, "cycle_day": 1, "used": 0.0, "used_on": None},
        "history": [],
        "schedule": {"mode": "none", "feeder": None, "custom": []},
        "tasks": [
            {"name": "Water pump", "watts": 750, "minutes": 60, "earliest": "06:00", "latest": "12:00"},
            {"name": "Washing machine", "watts": 500, "minutes": 90, "earliest": "09:00", "latest": "17:00"},
            {"name": "Clothes iron", "watts": 1000, "minutes": 30, "earliest": "18:00", "latest": "23:00"},
        ],
    }


def _num(value, low, high, default):
    try:
        value = float(value)
        return min(max(value, low), high) if math.isfinite(value) else default
    except (TypeError, ValueError):
        return default


def _date(value):
    try:
        return dt.date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        return None


def normalise(raw: dict) -> dict:
    """Clean an imported profile. Raises ValueError when it is not a WattWise profile."""
    if not isinstance(raw, dict) or raw.get("version") != VERSION or not isinstance(raw.get("appliances"), list):
        raise ValueError("This is not a WattWise profile file.")
    p = default_profile(sample=False)
    p["is_sample"] = bool(raw.get("is_sample"))
    try:
        p["appliances"] = [Appliance.from_dict(a).to_dict() for a in raw["appliances"][:200]]
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"An appliance in this file is not valid: {e}") from e
    for a in p["appliances"]:
        if a["group"] not in GROUPS:
            a["group"] = "Other"

    def section(name):
        value = raw.get(name)
        return value if isinstance(value, dict) else {}

    h, home = section("home"), p["home"]
    if h.get("category") in load_json("tariffs.json")["categories"]:
        home["category"] = h["category"]
    if h.get("phase") in ("single", "three"):
        home["phase"] = h["phase"]
    home["load_kw"] = _num(h.get("load_kw"), 0.5, 100, 2.0)
    home["peak_share"] = _num(h.get("peak_share"), 0, 1, 0.2)
    for k in ("active_taxpayer", "cantonment", "include_surcharge"):
        home[k] = bool(h.get(k, home[k]))

    lim = section("limit")
    p["limit"] = {"threshold": int(_num(lim.get("threshold"), 10, 5000, 200)), "cycle_day": int(_num(lim.get("cycle_day"), 1, 31, 1)),
                  "used": _num(lim.get("used"), 0, 20000, 0.0), "used_on": _date(lim.get("used_on"))}
    history = {}
    for row in raw.get("history") or []:
        if isinstance(row, dict) and isinstance(row.get("month"), str) and len(row["month"]) == 7:
            history[row["month"]] = int(_num(row.get("units"), 0, 20000, 0))
    p["history"] = [{"month": m, "units": u} for m, u in sorted(history.items())][-24:]

    s = section("schedule")
    try:
        custom = [x for x in s.get("custom") or [] if parse_slots([x])]
    except (ValueError, AttributeError):
        custom = []
    feeder = s.get("feeder") if find_feeder(s.get("feeder")) else None
    mode = s.get("mode") if s.get("mode") in ("none", "official", "custom", "unlisted") else "none"
    p["schedule"] = {"mode": "none" if mode == "official" and not feeder else mode, "feeder": feeder, "custom": custom}

    tasks = []
    for t in (raw.get("tasks") or [])[:30]:
        try:
            parse_slots([f"{t['earliest']}-{t['latest']}"])
            tasks.append({"name": str(t["name"])[:60], "watts": _num(t["watts"], 0, 20000, 0),
                          "minutes": int(_num(t["minutes"], 5, 1440, 60)), "earliest": t["earliest"], "latest": t["latest"]})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
    p["tasks"] = tasks
    return p


def dumps(profile: dict) -> str:
    return json.dumps(profile, indent=2, ensure_ascii=False)


def load_local() -> dict | None:
    try:
        return normalise(json.loads(LOCAL_PROFILE.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return None


def save_local(profile: dict) -> None:
    LOCAL_PROFILE.parent.mkdir(exist_ok=True)
    tmp = LOCAL_PROFILE.with_suffix(".tmp")
    tmp.write_text(dumps(profile), encoding="utf-8")
    tmp.replace(LOCAL_PROFILE)

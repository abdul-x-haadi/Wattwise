"""Turn saved planner rows into Task objects."""
from wattwise.services import tariff
from wattwise.services.planner import Task, plan
from wattwise.services.schedule import parse_slot, to_minutes


def tasks(rows) -> list[Task]:
    return [Task(r["name"], r["watts"], r["minutes"], to_minutes(r["earliest"]), to_minutes(r["latest"])) for r in rows]


def default_plan(profile, windows, month):
    """The plan shown on the Today page: the planner's own default settings."""
    home = profile["home"]
    peak = [parse_slot("-".join(tariff.peak_window(month)))] if home["category"] == "tou" else ()
    return plan(tasks(profile["tasks"]), windows, avoid=peak, load_limit=home["load_kw"] * 1000)

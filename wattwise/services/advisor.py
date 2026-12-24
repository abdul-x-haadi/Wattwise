"""Savings Advisor: every figure is arithmetic on the household's own appliance list.

A recommendation is a concrete change to one appliance row. Units saved come from the kWh formula and
rupees saved come from re-running the whole bill, so slab changes and taxes are included.
"""
from dataclasses import dataclass, replace

from wattwise.services.consumption import Appliance, total_kwh

EFFICIENT_FAN_W = 35
EFFICIENT_BULB_W = 12
EFFICIENT_TUBE_W = 20


@dataclass(frozen=True)
class Recommendation:
    id: str
    index: int
    title: str
    why: str
    assumption: str
    effort: str          # "Free habit" or "Purchase"
    changed: Appliance
    units_saved: float
    rupees_saved: float


def _hours_cut(a: Appliance, wanted: float) -> float:
    return min(wanted, a.hours / 2)


def _hm(hours: float) -> str:
    minutes = round(hours * 60)
    return f"{minutes // 60} h {minutes % 60} min" if minutes > 60 and minutes % 60 else f"{minutes // 60} h" if minutes >= 60 else f"{minutes} min"


def _inline(name: str) -> str:
    """'Ceiling fan' reads as 'ceiling fan' mid-sentence, while 'LED bulb', 'UPS' and 'Wi-Fi' stay as they are."""
    first = name.split()[0]
    return name[0].lower() + name[1:] if first[1:].islower() and "-" not in first else name


def _candidates(a: Appliance):
    name = a.name.lower()
    label = _inline(a.name)
    if a.group == "Cooling":
        cut = _hours_cut(a, 1)
        yield "less", replace(a, hours=a.hours - cut), f"Run the {label} {_hm(cut)} less a day", "Cooling is usually the heaviest load in the house. Switch on later, or use the timer to stop before you wake.", f"{a.hours:g} h a day becomes {a.hours - cut:g} h.", "Free habit"
    elif a.group in ("Water heating", "Heating"):
        cut = _hours_cut(a, 0.5)
        yield "less", replace(a, hours=a.hours - cut), f"Run the {label} {_hm(cut)} less a day", "Heating elements draw full power the whole time they are on. Switch on just before use and off straight after.", f"{_hm(a.hours)} a day becomes {_hm(a.hours - cut)}.", "Free habit"
    elif a.group == "Fans":
        if a.watts > EFFICIENT_FAN_W * 1.4 and "ceiling" in name:
            yield "swap", replace(a, watts=EFFICIENT_FAN_W), f"Replace the {label} with an inverter (AC/DC) model", "Fans run for many hours, so a lower wattage adds up every day. It also runs longer on a UPS.", f"{a.watts:g} W becomes {EFFICIENT_FAN_W} W each. Check the wattage on the box before buying.", "Purchase"
        cut = _hours_cut(a, 1)
        yield "less", replace(a, hours=a.hours - cut), f"Switch the {label} off in empty rooms", "A fan cools people, not rooms. Running it with nobody there does nothing.", f"{_hm(cut)} less a day for each fan.", "Free habit"
    elif a.group == "Lighting":
        target = EFFICIENT_TUBE_W if "tube" in name else EFFICIENT_BULB_W
        if a.watts > target * 1.4:
            yield "swap", replace(a, watts=target), f"Replace the {label} with LED", "An LED gives similar light for much less power.", f"{a.watts:g} W becomes {target} W each. Compare lumens to match brightness.", "Purchase"
        elif a.hours >= 4:
            yield "less", replace(a, hours=a.hours - 1), f"Use the {label} 1 h less a day", "Work near daylight and switch off when you leave the room.", f"{a.hours:g} h a day becomes {a.hours - 1:g} h.", "Free habit"
    elif a.group == "Pump":
        cut = _hours_cut(a, 0.25)
        yield "less", replace(a, hours=a.hours - cut), f"Stop the {label} as soon as the tank is full", "Overflowing tanks waste both water and units. A float switch does this for you.", f"{_hm(cut)} less a day.", "Free habit"
    elif "wash" in name:
        if a.days >= 6:
            fewer = max(1, a.days // 4)
            yield "less", replace(a, days=a.days - fewer), f"Combine loads in the {label}", "One full load uses less than two half loads.", f"{fewer} fewer wash days a month.", "Free habit"
    elif "iron" in name:
        if a.days >= 12:
            fewer = a.days // 4
            yield "less", replace(a, days=a.days - fewer), "Iron several outfits in one go", "Every session spends power heating the plate from cold.", f"{fewer} fewer ironing days a month, same time per session.", "Free habit"
    elif a.group == "Electronics" and a.hours < 24 and a.kwh >= 3:
        cut = _hours_cut(a, 1)
        yield "less", replace(a, hours=a.hours - cut), f"Use the {label} {_hm(cut)} less a day", "Switch off at the wall when nobody is watching or working.", f"{_hm(a.hours)} a day becomes {_hm(a.hours - cut)}.", "Free habit"


def _with(appliances, changes: dict):
    return [changes.get(i, a) for i, a in enumerate(appliances)]


def recommend(appliances, bill_for) -> list[Recommendation]:
    """``bill_for(units) -> rupees``. Ranked by rupees, then units."""
    base_units = total_kwh(appliances)
    base_bill = bill_for(base_units)
    out = []
    for i, a in enumerate(appliances):
        if a.kwh <= 0:
            continue
        for kind, changed, title, why, assumption, effort in _candidates(a):
            saved = a.kwh - changed.kwh
            if saved < 0.5:
                continue
            rupees = max(0.0, base_bill - bill_for(base_units - saved))
            out.append(Recommendation(f"{i}-{kind}", i, title, why, assumption, effort, changed, saved, rupees))
    return sorted(out, key=lambda r: (-r.rupees_saved, -r.units_saved))


def combine(appliances, chosen) -> list[Appliance]:
    """Apply several recommendations together. Two changes to one appliance both take effect."""
    changes = {}
    for r in chosen:
        original = appliances[r.index]
        current = changes.get(r.index, original)
        updates = {f: getattr(r.changed, f) for f in ("watts", "hours", "days") if getattr(r.changed, f) != getattr(original, f)}
        changes[r.index] = replace(current, **updates)
    return _with(appliances, changes)


GENERAL_TIPS = [
    ("Refrigerator", "Leave a gap behind it, keep the door seal clean and let food cool before storing it."),
    ("Air conditioner", "Clean the filter regularly, close doors and curtains, and run a fan alongside so a higher setting feels comfortable."),
    ("After load-shedding", "Bring heavy appliances back one at a time instead of all together."),
    ("Standby power", "Switch chargers, TVs and set-top boxes off at the wall."),
]

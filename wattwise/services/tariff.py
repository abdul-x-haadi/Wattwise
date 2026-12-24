"""Bill estimation driven entirely by data/tariffs.json (no rates in code)."""
import datetime as dt
from dataclasses import dataclass, field

from wattwise.config import load_json, now_pkt


@dataclass
class Line:
    id: str
    label: str
    amount: float
    detail: str
    source: str
    kind: str  # energy | fixed | adjustment | tax
    confidence: str = "official"


@dataclass
class Bill:
    units: int
    requested_category: str
    category: str
    lines: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    @property
    def total(self) -> float:
        return sum(line.amount for line in self.lines)

    @property
    def average_rate(self) -> float:
        return self.total / self.units if self.units else 0.0

    def amount(self, line_id: str) -> float:
        return sum(line.amount for line in self.lines if line.id == line_id)


def tariff() -> dict:
    return load_json("tariffs.json")


def source(key: str) -> dict:
    return tariff()["sources"][key]


def slab_for(slabs, units):
    return next(s for s in slabs if s["upto"] is None or units <= s["upto"])


def _energy_and_fixed(cat, units, load_kw, peak_units, mdi_kw):
    method = cat["slab_method"]
    src = cat["source"]
    if method == "time_of_use":
        off = units - peak_units
        kw = max(load_kw * cat["fixed_load_factor"], mdi_kw or 0)
        return [
            Line("energy", "Energy, peak hours", peak_units * cat["peak_rate"], f"{peak_units:,} units × Rs {cat['peak_rate']:.2f}", src, "energy"),
            Line("energy", "Energy, off-peak hours", off * cat["offpeak_rate"], f"{off:,} units × Rs {cat['offpeak_rate']:.2f}", src, "energy"),
            Line("fixed", "Fixed charges", kw * cat["fixed_per_kw"], f"{kw:g} kW × Rs {cat['fixed_per_kw']:,}", src, "fixed"),
        ]
    slab = slab_for(cat["slabs"], units)
    lines = []
    if method == "single_rate":
        lines.append(Line("energy", "Energy charges", units * slab["rate"], f"{units:,} units × Rs {slab['rate']:.2f}", src, "energy"))
    else:  # previous_slab_benefit: each block of units is charged at its own rate
        start = 0
        for s in cat["slabs"]:
            end = units if s["upto"] is None else min(units, s["upto"])
            if end > start:
                lines.append(Line("energy", f"Energy, units {start + 1}-{end}", (end - start) * s["rate"], f"{end - start:,} units × Rs {s['rate']:.2f}", src, "energy"))
            start = max(start, end)
    lines.append(Line("fixed", "Fixed charges", load_kw * slab["fixed_per_kw"], f"{load_kw:g} kW × Rs {slab['fixed_per_kw']:,}", src, "fixed"))
    return lines


def estimate_bill(units, category="unprotected", load_kw=2.0, *, peak_share=0.2, phase="single", mdi_kw=None,
                  active_taxpayer=True, cantonment=False, include_surcharge=True, on_date: dt.date | None = None) -> Bill:
    """Estimate one month's bill. Units are rounded to whole units, as on a meter reading."""
    t = tariff()
    units = max(0, int(units + 0.5))
    on_date = on_date or now_pkt().date()
    if category not in t["categories"]:
        raise ValueError(f"Unknown category: {category}")
    bill = Bill(units, category, category)

    while (limit := t["categories"][bill.category]["max_units"]) is not None and units > limit:
        old, new = t["categories"][bill.category], t["categories"][bill.category]["fallback"]
        bill.notes.append(f"{old['label']} rates stop at {limit} units, so this month is estimated at {t['categories'][new]['label'].lower()} rates.")
        bill.category = new
    cat = t["categories"][bill.category]
    peak_units = int(units * min(max(peak_share, 0), 1) + 0.5)
    bill.lines += _energy_and_fixed(cat, units, load_kw, peak_units, mdi_kw)

    minimum = t["minimum_charge"]
    if bill.amount("fixed") == 0 and bill.amount("energy") < minimum[phase]:
        gap = minimum[phase] - bill.amount("energy")
        bill.lines.append(Line("minimum", "Minimum charge top-up", gap, f"Minimum Rs {minimum[phase]} a month", minimum["source"], "fixed"))

    variable = bill.amount("energy")
    for adj in t["per_unit_adjustments"]:
        if adj["id"] == "dss" and not include_surcharge:
            continue
        rate = adj["rates"][bill.category]
        starts, ends = dt.date.fromisoformat(adj["valid_from"]), adj["valid_to"] and dt.date.fromisoformat(adj["valid_to"])
        if on_date < starts or (ends and on_date > ends):
            bill.notes.append(f"{adj['label']} is left out: the notified rate does not cover {on_date:%b %Y}. Add the new rate in data/tariffs.json.")
            continue
        if rate:
            bill.lines.append(Line(adj["id"], adj["label"], units * rate, f"{units:,} units × Rs {rate:g}", adj["source"], "adjustment", adj["confidence"]))

    tax = t["taxes"]
    duty = tax["electricity_duty"]
    bill.lines.append(Line("duty", duty["label"], variable * duty["rate"], f"{duty['rate']:.1%} of variable charges", duty["source"], "tax"))
    gst = tax["gst"]
    bill.lines.append(Line("gst", gst["label"], bill.total * gst["rate"], f"{gst['rate']:.0%} of {gst['base']}", gst["source"], "tax"))
    inc = tax["income_tax"]
    rate = inc["rate_active"] if active_taxpayer else inc["rate_inactive"]
    if rate and bill.total >= inc["threshold"]:
        bill.lines.append(Line("income_tax", inc["label"], bill.total * rate, f"{rate:.1%}, bill of Rs {inc['threshold']:,} or more, not on active taxpayer list", inc["source"], "tax"))
    if not cantonment:
        amount = next(v for top, v in tax["muct"]["slabs"] if top is None or units <= top)
        if amount:
            bill.lines.append(Line("muct", tax["muct"]["label"], amount, f"Flat amount at {units:,} units", tax["muct"]["source"], "tax"))
    return bill


def suggest_category(load_kw, past_six_months, phase="single", max_twelve_months=None) -> tuple[str | None, str]:
    """Apply K-Electric's published definitions. Returns (category or None, reason). Guidance only."""
    if load_kw >= 5:
        return "tou", "Sanctioned load is 5 kW or more, which the tariff schedule places under Time of Use."
    months = [m for m in past_six_months if m is not None]
    if any(m > 200 for m in months):
        return "unprotected", "At least one of the last six months was above 200 units."
    if len(months) < 6:
        return None, f"Six months of units are needed to check this; you have entered {len(months)}."
    if phase == "single" and load_kw <= 1 and max_twelve_months is not None and max_twelve_months <= 100:
        return "lifeline", "Single phase, load up to 1 kW and no month above 100 units in the last twelve."
    return "protected", "Load is below 5 kW and all six months were at or below 200 units."


def peak_window(month: int) -> tuple[str, str]:
    p = tariff()["peak_hours"]
    season = p["summer"] if month in p["summer"]["months"] else p["winter"]
    return season["start"], season["end"]

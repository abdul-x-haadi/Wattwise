"""Appliance energy arithmetic."""
from dataclasses import asdict, dataclass

DAYS_PER_MONTH = 30


def monthly_kwh(watts: float, quantity: float, hours: float, days: float) -> float:
    """kWh = (Wattage x Quantity x Hours x Days) / 1000"""
    return watts * quantity * hours * days / 1000


@dataclass(frozen=True)
class Appliance:
    name: str
    watts: float
    quantity: int = 1
    hours: float = 1.0
    days: int = 30
    group: str = "Other"

    def __post_init__(self):
        if not str(self.name).strip():
            raise ValueError("Appliance needs a name")
        if not 0 <= self.watts <= 20000:
            raise ValueError(f"{self.name}: wattage must be between 0 and 20,000 W")
        if not 0 <= self.quantity <= 200:
            raise ValueError(f"{self.name}: quantity must be between 0 and 200")
        if not 0 <= self.hours <= 24:
            raise ValueError(f"{self.name}: hours per day must be between 0 and 24")
        if not 0 <= self.days <= 31:
            raise ValueError(f"{self.name}: days per month must be between 0 and 31")

    @property
    def kwh(self) -> float:
        return monthly_kwh(self.watts, self.quantity, self.hours, self.days)

    @classmethod
    def from_dict(cls, d: dict) -> "Appliance":
        return cls(name=str(d["name"]).strip()[:60], watts=float(d["watts"]), quantity=int(d.get("quantity", 1)),
                   hours=float(d.get("hours", 1)), days=int(d.get("days", 30)), group=str(d.get("group") or "Other"))

    def to_dict(self) -> dict:
        return asdict(self)


def total_kwh(appliances) -> float:
    return sum(a.kwh for a in appliances)


def by_group(appliances) -> dict:
    out = {}
    for a in appliances:
        out[a.group] = out.get(a.group, 0) + a.kwh
    return dict(sorted(out.items(), key=lambda kv: -kv[1]))

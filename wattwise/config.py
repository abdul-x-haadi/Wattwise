"""Paths, constants and small shared helpers."""
import datetime as dt
import json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
LOCAL_PROFILE = ROOT / ".wattwise" / "profile.json"

APP_NAME = "WattWise"
TAGLINE = "Smarter Energy. Lower Bills."
POSITIONING = "Your household's daily electricity game plan."

# Pakistan has no daylight saving, so a fixed offset is exact and needs no tz database.
PKT = dt.timezone(dt.timedelta(hours=5), "PKT")

GROUPS = ["Cooling", "Fans", "Lighting", "Refrigeration", "Water heating", "Heating",
          "Pump", "Laundry", "Kitchen", "Electronics", "Other"]


def now_pkt() -> dt.datetime:
    return dt.datetime.now(PKT)


@lru_cache(maxsize=None)
def load_json(name: str):
    """Read a bundled data file. Treat the result as read-only: it is cached."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def nice_date(value) -> str:
    if isinstance(value, str):
        value = dt.date.fromisoformat(value)
    return f"{value.day} {value:%b %Y}"

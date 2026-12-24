"""Published load-shed windows. Everything here is a *schedule*, never a live outage status."""
import datetime as dt
from dataclasses import dataclass

from wattwise.config import PKT, load_json

DAY = 1440


@dataclass(frozen=True)
class Window:
    """A daily window in minutes from midnight. ``end`` may exceed 1440 when it crosses midnight."""
    start: int
    end: int

    @property
    def minutes(self) -> int:
        return self.end - self.start

    @property
    def label(self) -> str:
        return f"{clock(self.start)} to {clock(self.end)}"


def to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    value = int(h) * 60 + int(m)
    if not (0 <= int(m) < 60 and 0 <= value <= DAY):
        raise ValueError(f"Not a valid time: {hhmm}")
    return value


def clock(minutes: int) -> str:
    minutes %= DAY
    h, m = divmod(minutes, 60)
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def duration(minutes: int) -> str:
    h, m = divmod(int(minutes), 60)
    return " ".join(p for p in (f"{h} h" if h else "", f"{m} min" if m or not h else "") if p)


def parse_slot(slot: str) -> Window:
    a, b = (to_minutes(x) for x in slot.split("-"))
    if a == b:
        raise ValueError("A window cannot start and end at the same time")
    return Window(a, b if b > a else b + DAY)


def parse_slots(slots) -> list[Window]:
    return sorted((parse_slot(s) for s in slots), key=lambda w: w.start)


def split_at_midnight(windows) -> list[Window]:
    """Pieces that all lie within 0..1440, merged where they touch or overlap."""
    parts = []
    for w in windows:
        s, e = w.start % DAY, w.start % DAY + w.minutes
        parts += [(s, e)] if e <= DAY else [(s, DAY), (0, e - DAY)]
    merged = []
    for s, e in sorted(parts):
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [Window(s, e) for s, e in merged]


def outage_minutes(windows) -> int:
    return sum(w.minutes for w in split_at_midnight(windows))


def powered_windows(windows) -> list[Window]:
    """Daily windows outside the published ones; the overnight stretch is joined up."""
    busy = split_at_midnight(windows)
    if not busy:
        return [Window(0, DAY)]
    free, cursor = [], 0
    for w in busy:
        if w.start > cursor:
            free.append(Window(cursor, w.start))
        cursor = w.end
    if cursor < DAY:
        free.append(Window(cursor, DAY))
    if len(free) > 1 and free[0].start == 0 and free[-1].end == DAY:
        first, last = free.pop(0), free.pop()
        free.append(Window(last.start, DAY + first.end))
    return free


def current_and_next(windows, now: dt.datetime):
    """(window the schedule covers right now or None, next window start as datetime or None, that Window)."""
    if not windows:
        return None, None, None
    minute = now.hour * 60 + now.minute
    current = next((w for w in windows if (minute - w.start) % DAY < w.minutes), None)
    nxt = min(windows, key=lambda w: ((w.start - minute - 1) % DAY))
    wait = (nxt.start - minute - 1) % DAY + 1
    return current, now.replace(second=0, microsecond=0) + dt.timedelta(minutes=wait), nxt


# --- Official dataset -----------------------------------------------------------------------

def official() -> dict:
    return load_json("ke_schedule.json")


def feeder_key(f: dict) -> str:
    return f"{f['grid']}|{f['feeder']}"


def grids() -> list[str]:
    return sorted({f["grid"] for f in official()["feeders"]})


def feeders(grid: str | None = None) -> list[dict]:
    return [f for f in official()["feeders"] if grid in (None, f["grid"])]


def find_feeder(key: str | None) -> dict | None:
    return next((f for f in official()["feeders"] if feeder_key(f) == key), None) if key else None


# --- Calendar export ------------------------------------------------------------------------

def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    """RFC 5545 allows at most 75 octets per line; continuation lines start with a space."""
    out, current = [], ""
    for ch in line:
        if len((current + ch).encode()) > 74:
            out.append(current)
            current = " "
        current += ch
    return "\r\n".join(out + [current])


def build_ics(events, first_day: dt.date, days: int, remind_minutes: int, now: dt.datetime) -> str:
    """Daily repeating events. ``events`` is a list of (title, description, Window)."""
    fmt = "%Y%m%dT%H%M%SZ"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//WattWise//Power Plan//EN", "CALSCALE:GREGORIAN"]
    midnight = dt.datetime.combine(first_day, dt.time(), PKT)
    for i, (title, description, w) in enumerate(events):
        start = midnight + dt.timedelta(minutes=w.start)
        end = start + dt.timedelta(minutes=w.minutes)
        lines += ["BEGIN:VEVENT", f"UID:wattwise-{first_day:%Y%m%d}-{i}-{w.start}@wattwise.app",
                  f"DTSTAMP:{now.astimezone(dt.timezone.utc).strftime(fmt)}",
                  f"DTSTART:{start.astimezone(dt.timezone.utc).strftime(fmt)}",
                  f"DTEND:{end.astimezone(dt.timezone.utc).strftime(fmt)}",
                  f"RRULE:FREQ=DAILY;COUNT={days}", f"SUMMARY:{_esc(title)}", f"DESCRIPTION:{_esc(description)}"]
        if remind_minutes:
            lines += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_esc(title)}", f"TRIGGER:-PT{remind_minutes}M", "END:VALARM"]
        lines.append("END:VEVENT")
    return "\r\n".join(_fold(x) for x in lines + ["END:VCALENDAR"]) + "\r\n"

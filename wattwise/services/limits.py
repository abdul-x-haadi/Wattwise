"""Limit Guard: progress of the billing cycle against a unit threshold."""
import calendar
import datetime as dt
from dataclasses import dataclass


@dataclass(frozen=True)
class LimitStatus:
    used: float
    threshold: float
    days_elapsed: int
    days_total: int
    projected: float
    level: str  # none | safe | watch | risk | over

    @property
    def days_left(self) -> int:
        return self.days_total - self.days_elapsed

    @property
    def remaining(self) -> float:
        return max(0.0, self.threshold - self.used)

    @property
    def daily_allowance(self) -> float:
        return self.remaining / self.days_left if self.days_left else 0.0

    @property
    def daily_average(self) -> float:
        return self.used / self.days_elapsed

    @property
    def progress(self) -> float:
        return self.used / self.threshold


def _start_in(year, month, day):
    return dt.date(year, month, min(day, calendar.monthrange(year, month)[1]))


def cycle_bounds(today: dt.date, start_day: int) -> tuple[dt.date, dt.date]:
    """(first day of the current cycle, first day of the next one)."""
    start = _start_in(today.year, today.month, start_day)
    if today < start:
        y, m = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
        return _start_in(y, m, start_day), start
    y, m = (today.year, today.month + 1) if today.month < 12 else (today.year + 1, 1)
    return start, _start_in(y, m, start_day)


def check_limit(used: float, threshold: float, today: dt.date, start_day: int) -> LimitStatus:
    if threshold <= 0:
        raise ValueError("Threshold must be above zero")
    start, end = cycle_bounds(today, start_day)
    elapsed, total = (today - start).days + 1, (end - start).days
    projected = used / elapsed * total
    if used <= 0:
        level = "none"
    elif used > threshold:
        level = "over"
    elif projected > threshold:
        level = "risk"
    elif used >= 0.8 * threshold or projected >= 0.9 * threshold:
        level = "watch"
    else:
        level = "safe"
    return LimitStatus(used, threshold, elapsed, total, projected, level)


def from_profile(limit: dict, today: dt.date) -> LimitStatus | None:
    """Status as of the day the reading was taken, or None if there is no reading for this cycle."""
    if not limit.get("used") or not limit.get("used_on"):
        return None
    read_on = min(dt.date.fromisoformat(limit["used_on"]), today)
    if read_on < cycle_bounds(today, limit["cycle_day"])[0]:
        return None
    return check_limit(limit["used"], limit["threshold"], read_on, limit["cycle_day"])

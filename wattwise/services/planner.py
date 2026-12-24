"""Power Window Planner: place appliance jobs outside published load-shed windows."""
from dataclasses import dataclass

from wattwise.services.schedule import DAY, Window, clock, duration, powered_windows, split_at_midnight

STEP = 5


@dataclass(frozen=True)
class Task:
    name: str
    watts: float
    minutes: int
    earliest: int   # minutes from midnight
    latest: int     # must finish by; if <= earliest the range runs past midnight

    @property
    def span(self) -> tuple[int, int]:
        end = self.latest if self.latest > self.earliest else self.latest + DAY
        return self.earliest, end


@dataclass(frozen=True)
class Placement:
    task: Task
    window: Window | None
    status: str  # fits | moved | impossible
    reason: str


def _overlap(start, end, windows) -> int:
    """Minutes of [start, end) covered by daily windows; the range may run past midnight."""
    total = 0
    for w in split_at_midnight(windows):
        for shift in (-DAY, 0, DAY):
            total += max(0, min(end, w.end + shift) - max(start, w.start + shift))
    return total


def _peak_load(start, end, placed) -> float:
    """Highest combined wattage of already placed jobs during [start, end)."""
    marks = {start} | {s for w, _ in placed for s in (w.start + d for d in (-DAY, 0, DAY)) if start <= s < end}
    return max(sum(watts for w, watts in placed
                   if any(w.start + d <= m < w.end + d for d in (-DAY, 0, DAY))) for m in marks)


def _best(task, lo, hi, blocked, avoid, placed, load_limit, anchor):
    best = None
    for start in range(lo, hi - task.minutes + 1, STEP):
        end = start + task.minutes
        if _overlap(start, end, blocked):
            continue
        if placed and load_limit and _peak_load(start, end, placed) + task.watts > load_limit:
            continue
        distance = abs(start - anchor)
        score = (_overlap(start, end, avoid), min(distance, DAY - distance) if hi - lo >= DAY else distance)
        if best is None or score < best[0]:
            best = (score, start)
    return best and Window(best[1] % DAY, best[1] % DAY + task.minutes)


def plan(tasks, outages, buffer=10, avoid=(), load_limit=None) -> list[Placement]:
    """Place the hardest jobs first (least slack), then return results in the original order.

    ``buffer`` keeps jobs clear of each published window, because K-Electric says times may vary slightly.
    ``avoid`` holds windows to stay out of when possible (Time-of-Use peak hours).
    """
    blocked = [Window(w.start - buffer, w.end + buffer) for w in outages]
    order = sorted(range(len(tasks)), key=lambda i: (tasks[i].span[1] - tasks[i].span[0]) - tasks[i].minutes)
    placed, results = [], {}
    longest = max((w.minutes for w in powered_windows(blocked)), default=0)
    for i in order:
        task = tasks[i]
        lo, hi = task.span
        window = _best(task, lo, hi, blocked, avoid, placed, load_limit, lo)
        if window:
            status = "fits"
            reason = f"Inside your preferred {clock(lo)} to {clock(hi)}"
            reason += " and clear of published load-shedding." if outages else "."
        else:
            window = _best(task, 0, 2 * DAY, blocked, avoid, placed, load_limit, lo)
            if window:
                status = "moved"
                reason = f"No clear {duration(task.minutes)} stretch between {clock(lo)} and {clock(hi)}. This is the nearest one."
            else:
                status = "impossible"
                reason = (f"Needs {duration(task.minutes)}, but the longest powered stretch is {duration(longest)}. Split it into shorter runs."
                          if task.minutes > longest else "It would push the combined load above your sanctioned load. Shorten or drop another job.")
        if window:
            placed.append((window, task.watts))
        results[i] = Placement(task, window, status, reason)
    return [results[i] for i in range(len(tasks))]

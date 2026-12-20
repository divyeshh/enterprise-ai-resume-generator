from collections.abc import Iterable
from datetime import date


def calculate_experience_years(
    employment: Iterable[dict],
    as_of: date | None = None,
) -> float:
    intervals: list[tuple[date, date]] = []
    today = as_of or date.today()
    for entry in employment:
        start = entry.get("start_date")
        end = entry.get("end_date")
        if not start:
            continue
        start_date = (
            start
            if isinstance(start, date)
            else date.fromisoformat(str(start))
        )
        if entry.get("is_current") or not end:
            end_date = today
        else:
            end_date = end if isinstance(end, date) else date.fromisoformat(str(end))
        if end_date >= start_date:
            intervals.append((start_date, end_date))

    if not intervals:
        return 0.0
    intervals.sort()
    merged: list[tuple[date, date]] = []
    for start, end in intervals:
        if not merged or start > merged[-1][1]:
            merged.append((start, end))
        elif end > merged[-1][1]:
            merged[-1] = (merged[-1][0], end)

    days = sum((end - start).days for start, end in merged)
    return round(days / 365.25, 1)

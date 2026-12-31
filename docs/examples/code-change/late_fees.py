"""Late fees for the tool library, in cents. Nobody pays for a day on which the library is closed."""
from datetime import timedelta

FEE_PER_DAY = 50
MAX_FEE = 1000


def days_late(due, returned):
    """The old rule: count every day after the due date."""
    return max((returned - due).days, 0)


def open_days_late(due, returned):
    """The new rule: count the days after the due date, but no Saturday and no Sunday."""
    days = (due + timedelta(days=n) for n in range(1, days_late(due, returned) + 1))
    return sum(day.weekday() < 5 for day in days)


def fee(due, returned):
    return min(open_days_late(due, returned) * FEE_PER_DAY, MAX_FEE)

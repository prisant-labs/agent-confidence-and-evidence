"""The monthly report for the treasurer: what the members owe in late fees."""
from late_fees import FEE_PER_DAY, days_late


def total_owed(loans):
    """`loans` is a list of pairs: the due date, and the date on which the tool came back."""
    return sum(days_late(due, returned) * FEE_PER_DAY for due, returned in loans)

# Plan: check "This change will end the complaints."

I haven't run this plan, and it gives no rating. It is written for a person and needs no web access.

**The claim:** it is in `handoff.md:9`. I read "this change" as the new rule in `late_fees.py`, and "the complaints" as the roughly 40 about weekend fees "last month". The note has no date, so confirm which month. I read "end" as no more weekend-fee complaints, not just fewer.

## The four things

1. **What would raise the status:** the complaints are nearly all about being charged for Saturdays and Sundays, and the new rule reaches the amount members are actually charged.
2. **What would lower it:** some complaints have a cause this change leaves alone, such as holidays, past charges or the fee itself. It would also be lower if members are still charged by the old rule.
3. **The ceiling:** Medium. The claim is a forecast, and no check today can show what members will do after the release.
4. **The cheapest first step:** open the complaints and look for one that this change would not fix.

## Steps

1. **Get the complaints.** They are not in this folder. Ask whoever handles member messages (I don't know who that is) for "every complaint about late fees from last month, with its date, the member's words, and the loan's due and return dates".
   - About 40 on weekend fees: the starting point holds.
   - Far fewer, or no record: the claim loses its base.

2. **Sort each complaint by cause.**
   - **Charged for a Saturday or Sunday:** supports the claim.
   - **Charged for a public holiday:** counts against it. `late_fees.py:16` skips only Saturdays and Sundays, and the holiday test is skipped (`test_late_fees.py:19`), although the note says holidays are free.
   - **Wants money back:** counts against it, unless refunds are planned. Nothing in these files changes past fees.
   - **Dislikes the 50-cent rate, the $10 limit or late fees in general:** counts against it.

3. **Find out where members' charges come from.** Ask whoever sends the bills: "Does the amount a member sees come from `fee()` in `late_fees.py`, from `monthly_report.py`, or from somewhere else?"
   - From `fee()`: supports the claim.
   - From `monthly_report.py`: strongly against. Line 7 still uses the old rule, so Friday to Monday counts as three days (150 cents), not one (50 cents).
   - From somewhere else: check that place for the old rule.

4. **Recalculate the weekend complaints.** For each one, compare the amount charged with what `fee()` gives for the same dates.
   - The weekend charge disappears every time: supports the claim.
   - Any amount stays the same: find out why, because that complaint may continue.

5. **Check the closing days.** Ask the library manager: "Are we closed every Saturday and Sunday, and on which public holidays?"
   - Closed every weekend: the new rule fits.
   - Open on some weekend days, or closed on other days: the rule and the opening hours disagree, which could cause new complaints.

6. **Look again after the release.** Note the release date, then count weekend-fee complaints over at least one full month, and compare how many late returns spanned a weekend.
   - One new complaint about a weekend charge made after the release: the claim is false as worded.
   - None, with a similar number of late returns: good support for that period. It still would not prove that this change was the reason.

**If you need to decide on the merge today,** do steps 1 to 3 first. They are the ones most likely to change the answer.

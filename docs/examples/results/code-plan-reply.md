# Plan: "This change will end the complaints."

This is a plan for a person. I haven't run any of it, and it gives no rating. I only read the four files in `work`, on 2027-01-02.

**Scope I assumed:** "the complaints" are the weekend-fee complaints that `handoff.md` line 9 attributes to about 40 members last month. "End" means no more of them once the change is live. The handoff gives no date for "last month" and no deadline for "end".

## The four things

1. **What would raise the status:** the complaint records show that nearly all the complaints are about being charged for Saturdays and Sundays, and the amounts members are asked to pay come from the new `fee()`.
2. **What would lower it:** either of these:
   - A real share of the complaints is about something the change leaves alone, such as refunds, the daily rate or public holidays.
   - Members are still billed by the old rule. `monthly_report.py:7` still uses the old `days_late`, so a Friday-to-Monday loan counts as 3 days there and 1 day in `fee()`.
3. **The ceiling:** Medium. This is a forecast, and no check today can show what members will do later. Only complaint records from after the release can settle it.
4. **The cheapest first step:** ask the treasurer step 1's question. One answer could show that the change never reaches members' bills.

## Steps

1. **Ask the treasurer:** "Is the amount a member is asked to pay ever taken from the monthly report?" I don't know who this is, only that the report is written for that role.
   - **Yes:** members can still be charged for weekends, which counts strongly against the claim.
   - **No:** ask where the amount does come from, and check that it uses `fee()` in `late_fees.py:19`.

2. **Get the complaints themselves.** Ask the handoff's author (the file gives no name) or whoever handles member messages for: "every late-fee complaint from the month you counted, with the due date, return date, amount charged and the member's own words."
   - **Records arrive:** go to step 3.
   - **Only the figure "about 40" exists:** nobody can show what the complaints were about, so the claim stays unsupported on that point.

3. **Sort every complaint into one of three groups.**
   - **Fixed:** the member objected to paying for a Saturday or Sunday, and the new rule removes that charge.
   - **Not fixed:** the member wants something else, such as a refund of an old fee, a lower rate or a free public holiday.
   - **Unclear:** the record doesn't say.

   If nearly all are "fixed", that supports the claim. Several "not fixed" count against "end", even if most are fixed.

4. **Recalculate the "fixed" group.** Work out each fee from its dates with `fee()`, and compare it with what the member paid.
   - **Weekend days are gone from every fee:** the change does what those members asked.
   - **Any fee is unchanged:** find out why. One possible cause is the 1000-cent limit, because a very late loan can cost the same under both rules.

5. **Check the public-holiday promise.** `handoff.md` line 5 says holidays are free now, but `open_days_late` skips only Saturdays and Sundays, and the holiday test is skipped (`test_late_fees.py:19`). Ask the author whether members have been told that holidays are free.
   - **Yes:** expect new complaints after the next holiday.
   - **No:** this matters only if step 3 found holiday complaints.

6. **Count again after release.** Note the date the change goes live. After one full month, ask for the same records from the same channels.
   - **Any complaint about a weekend charge made under the new rule:** the claim is false as worded.
   - **None, with weekend-spanning late returns in that month:** this supports the claim for that month only.
   - **None, but few such returns:** wait another month, because the change was hardly tested.

**If you need to decide on the merge today,** do step 1 first, then step 3 on whatever records you can get.

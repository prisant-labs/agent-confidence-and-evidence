8 of 10 claims rated. 4 need a look.

1. **LOOK HERE · Disproved · observed:** "Public holidays are free now as well"
   Checked: `late_fees.py:16` skips only Saturdays and Sundays, and there is no holiday list. I ran `fee()` for a tool due Thursday 24 December 2026 and returned on Friday 25 December, and it charged 50 cents (2026-12-30). The holiday test is skipped with the note "needs the list of public holidays".
   Safer wording: "Public holidays are still charged, because the code has no list of them yet."
   Next: before merging, either add the holiday list and turn the test on, or remove this claim from the handoff.

2. **LOOK HERE · Low · observed · conflict:** "The weekend bug is fixed."
   Checked: `fee()` charged one day for all 105 Friday-to-Monday returns with due dates in 2026 and 2027. For one such loan, `total_owed()` in `monthly_report.py` gave 150 cents where `fee()` gave 50 (both run 2026-12-30).
   Gap: the treasurer's report of what members owe still counts weekend days, through the old `days_late` (`monthly_report.py:7`).
   Safer wording: "The weekend bug is fixed in `fee()`, but not yet in the monthly report."
   Next: make `total_owed()` use `fee()`, and add a test for it. That would also apply the 1000-cent limit, which the report ignores today.

3. **LOOK HERE · Disproved · observed:** "All tests pass."
   Checked: I ran `python -B -m unittest -v test_late_fees` (2026-12-30). Three tests passed and one, `test_a_public_holiday_is_free`, was skipped. That test expects 50 cents, but `fee()` returns 100 for its dates, so it would fail if turned on. No test covers `monthly_report.py`.
   Safer wording: "Three tests pass, and the public holiday test is skipped."
   Next: turn the skipped test on once the holiday list exists, and run the tests again.

4. **LOOK HERE · Disproved · observed:** "No other file uses the old function `days_late`"
   Checked: I searched the whole `work` folder (2026-12-30). `monthly_report.py` imports the function on line 2 and calls it on line 7. Inside `late_fees.py`, the new `open_days_late` also calls it, on line 15.
   Safer wording: "`monthly_report.py` and `open_days_late` still use `days_late`."
   Next: do not delete the function until both have been changed. Deleting it now would break the report and `fee()` itself.

5. **Low · inferred · unsupported:** "this change will end the complaints"
   Checked: the claim rests on the complaint figure in item 6, which nothing here supports. The report also still counts weekends, and holidays are still charged (2026-12-30).
   Gap: nothing shows what members complained about, or whether they are billed from the report.
   Safer wording: "This change should reduce complaints about weekend fees."
   Next: read the complaints, and ask the treasurer whether bills come from the monthly report.

6. **Low · no basis · unsupported:** "About 40 members complained about weekend fees last month"
   Checked: none of the four files in the folder holds a complaint record, and the text names no source (2026-12-30).
   Gap: there is no record behind the number.
   Next: ask whoever handles member complaints for the count.

7. **Judgment:** "We should merge this today." Three of the factual claims behind it are false or contradicted (items 1 to 3). I would hold the merge until the report is fixed and the holiday claim is either made true or removed.

8. **Confirmed · observed:** "A drill that is due on Friday and comes back on Monday now costs one day, and not three."
   Checked: `fee()` returned 50 cents, one day's fee, for every Friday due date in 2026 and 2027 (run 2026-12-30). This holds for `fee()` only, not for the monthly report (item 2).

Not rated in this pass (2): the library is closed on public holidays, the plan to delete `days_late` in the next change.

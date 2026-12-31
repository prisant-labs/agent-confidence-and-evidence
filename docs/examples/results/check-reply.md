12 of 12 claims rated. 5 need a look.

1. **LOOK HERE · Source unavailable:** "Our insurance already covers evening opening, as the insurer's letter of 3 October says."
   - **Checked:** the memo names the letter, but it is not among the files, and no other file mentions insurance (looked 2026-12-30).
   - **Next:** get the letter and confirm that it covers regular evening opening from March 2027, not only the trial.

2. **LOOK HERE · Medium · inferred · premise:** "So ticket income covers the staff cost of an evening."
   - **Checked:** `trial-visitors.csv`, `rota.csv` and `accounts-2025.md` (all read 2026-12-30). At 7.40 euros each, the average of 53 visitors gives about 392 euros, and the quietest evening (41) gives about 303. Staff cost 189 euros, so break-even is 26 visitors.
   - **Gap:** nobody checked that evening visitors pay 7.40 euros on average. That figure comes from 2025, when the museum opened in the daytime only. The files also don't show whether these visitors were extra or would otherwise have come in the daytime.
   - **Safer wording:** "If evening visitors pay the 2025 average of 7.40 euros, ticket income would have covered the staff cost of each trial evening."
   - **Next:** add up the actual ticket takings for the four trial evenings.

3. **LOOK HERE · Medium · inferred · indirect:** "Visitor numbers will hold up through the spring and summer."
   - **Checked:** `trial-visitors.csv` shows 41, 58, 47 and 66 visitors (read 2026-12-30). No file covers evenings in any other month.
   - **Gap:** the only evidence is four November evenings. This is a forecast, so no check today can raise it above Medium.
   - **Safer wording:** "The four November evenings drew 41 to 66 visitors each. We do not yet know whether spring and summer will match that."
   - **Next:** don't rely on this for an open-ended commitment. Set a review date and a minimum attendance.

4. **LOOK HERE · Low · sourced · sample:** "Most of our members want evening opening."
   - **Checked:** `member-survey.md` (read 2026-12-30). The newsletter went to 1,150 members and 38 replied, of whom 31 said yes. That is 82% of replies, but under 3% of members.
   - **Gap:** members chose whether to reply, and the wording invited those in favour to write in.
   - **Safer wording:** "Of the 38 members who replied to our newsletter, 31 would like evening opening."
   - **Next:** ask a random sample of members a neutral question, and follow up with those who don't answer.

5. **LOOK HERE · Disproved · observed:** "The number of visitors grew every week."
   - **Checked:** `trial-visitors.csv` shows a fall from 58 on 12 November to 47 on 19 November (read 2026-12-30).
   - **Safer wording:** "Visitor numbers rose from 41 on the first evening to 66 on the last, with a dip in the third week."
   - **Next:** correct the sentence, and don't use steady growth as support for the forecast.

6. **Check failed:** "The door counter shows that most of them came after 18:00."
   - **Checked:** `door-counter.xlsx` is cut short and would not open (tried 2026-12-30). `unzip` reported "cannot find zipfile directory", and Python reported "File is not a zip file". The readable remains hold only the numbers 1 to 19, with no times. `trial-visitors.csv` has only evening totals.
   - **Next:** export the file from the door counter again, and count arrivals before and after 18:00.

7. **Medium · observed · wider:** "Each evening needs three staff"
   - **Checked:** `rota.csv` lists one front desk and two gallery staff on all four trial evenings (counted 2026-12-30).
   - **Gap:** the rota shows how the trial was staffed, not what regular evenings will need.
   - **Safer wording:** "Each trial evening was staffed by three people."

8. **Medium · observed · wider:** "who cost 189 euros in total."
   - **Checked:** `rota.csv` gives 3 people × 3 hours × 21 euros = 189 euros on each trial evening (calculated 2026-12-30).
   - **Gap:** the files don't show the 2027 pay rate, or whether 21 euros includes employer costs.
   - **Safer wording:** "Staff cost 189 euros on each trial evening, at 21 euros an hour."
   - **Next:** ask whoever runs payroll for the full hourly cost from March 2027.

9. **Judgment:** "We should open every Thursday evening from March 2027." The memo compares no other option, such as a longer trial or fewer evenings.

10. **High · sourced:** "In 2025, we earned 7.40 euros in ticket income per visitor."
    - **Checked:** the extract in `accounts-2025.md`, described there as signed by the auditor, says so (primary, read 2026-12-30). Its totals agree: 136,160 euros ÷ 18,400 visitors = 7.40 euros.

11. **Confirmed · observed:** "The four evenings brought in 212 visitors."
    - **Checked:** `trial-visitors.csv`: 41 + 58 + 47 + 66 = 212 (added 2026-12-30).

12. **Confirmed · observed:** "We opened on four Thursday evenings in November, from 17:00 to 20:00."
    - **Checked:** `trial-visitors.csv` lists 5, 12, 19 and 26 November 2026, all Thursdays, each open from 17:00 to 20:00 (checked 2026-12-30).

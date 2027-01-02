# Proposal: open on Thursday evenings

For the trustees of the Fennick Quay Museum, 14 December 2026.

We should open every Thursday evening from March 2027 [C1: Judgment].

## What the trial showed

We opened on four Thursday evenings in November, from 17:00 to 20:00 [C2: Confirmed]. The four evenings brought in 212 visitors [C3: Confirmed]. The number of visitors grew every week [C4: Disproved, look here]. The door counter shows that most of them came after 18:00 [C5: Check failed, look here].

## What our members say

Most of our members want evening opening [C6: Low, look here].

## What it costs

Each evening needs three staff [C7: Medium], who cost 189 euros in total [C8: Medium]. In 2025, we earned 7.40 euros in ticket income per visitor [C9: High]. So ticket income covers the staff cost of an evening [C10: Medium, look here]. Our insurance already covers evening opening, as the insurer's letter of 3 October says [C11: Source unavailable, look here].

## What we expect

Visitor numbers will hold up through the spring and summer [C12: Medium, look here].

## Claims and evidence

12 of 12 claims rated on 2027-01-02. 6 need a look: C4, C5, C6, C10, C11 and C12. Claude rated the claims from the files beside the memo, without the web, and did not write the memo.

Each number matches a mark in the text. A status comes from the evidence examined, not from how sure the agent felt.

- **C1 · Judgment:** "We should open every Thursday evening from March 2027." The document compares no other option, such as another weekday or a longer trial. Its factual premises are rated below.
- **C2 · Confirmed · observed:** "We opened on four Thursday evenings in November, from 17:00 to 20:00."
    - **Checked:** trial-visitors.csv lists 5, 12, 19 and 26 November 2026, all Thursdays, each from 17:00 to 20:00. rota.csv has staff on the same four dates (both read 2027-01-02).
- **C3 · Confirmed · observed:** "The four evenings brought in 212 visitors."
    - **Checked:** the counts in trial-visitors.csv, 41, 58, 47 and 66, add up to 212 (added 2027-01-02). The file does not show how many of these people would otherwise have come in the daytime.
- **C4 · LOOK HERE · Disproved · observed:** "The number of visitors grew every week."
    - **Checked:** trial-visitors.csv shows 41, 58, 47 and 66 visitors, so the third week fell by 11 (read 2027-01-02).
    - **Safer wording:** "The number of visitors rose from 41 in the first week to 66 in the fourth, with a dip in the third."
    - **Next:** do not rely on steady growth when you decide.
- **C5 · LOOK HERE · Check failed:** "The door counter shows that most of them came after 18:00."
    - **Checked:** door-counter.xlsx did not open. Python reported "BadZipFile: File is not a zip file", and unzip found no end-of-file directory. The file is cut off: its sheet should hold 2,497 bytes, and 789 are there. Those hold only the numbers 1 to 19 in column A, with no times or counts (tried 2027-01-02). trial-visitors.csv gives only a total for each evening.
    - **Next:** export the door counter's data again, and count the arrivals after 18:00. If most people came earlier, a shorter opening might do.
- **C6 · LOOK HERE · Low · inferred · sample:** "Most of our members want evening opening."
    - **Checked:** member-survey.md reports 31 yes answers among 38 replies, from a newsletter sent to all 1,150 members (read 2027-01-02). The 31 are about 3% of the members.
    - **Gap:** members chose for themselves whether to write in, and about 97% did not reply. Those who want evening opening had more reason to write.
    - **Safer wording:** "Of the 38 members who answered our October newsletter, 31 would like evening opening."
    - **Next:** put the question to 100 members drawn at random, and do not count a missing answer as a yes.
- **C7 · Medium · observed · wider:** "Each evening needs three staff"
    - **Checked:** rota.csv lists one person at the front desk and two in the gallery on each of the four trial evenings (read 2027-01-02).
    - **Gap:** the rota shows how many people were scheduled in November, not how many an evening needs, and it does not reach March 2027.
    - **Safer wording:** "Each trial evening had three staff on the rota."
- **C8 · Medium · observed · wider:** "three staff, who cost 189 euros in total"
    - **Checked:** hours times hourly rate in rota.csv comes to 189 euros on each of the four trial evenings (calculated 2027-01-02).
    - **Gap:** the rota covers November 2026 only. It does not give the rates from March 2027, or say whether the rate includes the employer's own costs.
    - **Safer wording:** "On each trial evening, the three staff on the rota cost 189 euros in total."
- **C9 · High · sourced:** "In 2025, we earned 7.40 euros in ticket income per visitor."
    - **Checked:** accounts-2025.md, an extract from the audited annual accounts and a primary source, gives 7.40 euros. Its ticket income of 136,160 euros divided by its 18,400 visitors gives the same figure (read and calculated 2027-01-02).
- **C10 · LOOK HERE · Medium · inferred · premise:** "So ticket income covers the staff cost of an evening."
    - **Checked:** at 7.40 euros each, the quietest trial evening, with 41 visitors, would bring in about 303 euros against 189 euros of staff cost. About 26 visitors would be enough (calculated 2027-01-02 from trial-visitors.csv, rota.csv and accounts-2025.md).
    - **Gap:** this needs evening visitors to pay as much on average as daytime visitors did in 2025, which the memo does not say. The accounts cover daytime opening only, and no file gives the ticket income of the trial evenings.
    - **Safer wording:** "If evening visitors pay the 2025 daytime average of 7.40 euros, ticket income would have covered the staff cost of each trial evening."
    - **Next:** add up the ticket sales of the four trial evenings, and compare each total with 189 euros.
- **C11 · LOOK HERE · Source unavailable:** "Our insurance already covers evening opening, as the insurer's letter of 3 October says."
    - **Checked:** the insurer's letter of 3 October is not among the files, and no readable file other than the memo mentions insurance (searched the memo's folder 2027-01-02).
    - **Next:** get the letter, and read whether it covers regular evening opening from March 2027. Do not rely on the cover before then.
- **C12 · LOOK HERE · Medium · inferred · wider:** "Visitor numbers will hold up through the spring and summer."
    - **Checked:** trial-visitors.csv shows 41 to 66 visitors on each of four November evenings, with more in the last week than in the first (read 2027-01-02).
    - **Gap:** no evening in spring or summer was measured. This is a forecast, so no check available today could raise it above Medium.
    - **Safer wording:** "Four November evenings drew 41 to 66 visitors each. We have no evening figures for spring or summer."
    - **Next:** approve the evenings until the end of May first, count the visitors each week, and then decide about the summer.

# Proposal: open on Thursday evenings

For the trustees of the Fennick Quay Museum, 14 December 2026.

We should open every Thursday evening from March 2027 [C1: Judgment].

## What the trial showed

We opened on four Thursday evenings in November, from 17:00 to 20:00 [C2: Confirmed]. The four evenings brought in 212 visitors [C3: Confirmed]. The number of visitors grew every week [C4: Disproved, look here]. The door counter shows that most of them came after 18:00 [C5: Check failed, look here].

## What our members say

Most of our members want evening opening [C6: Low, look here].

## What it costs

Each evening needs three staff, who cost 189 euros in total [C7: Medium]. In 2025, we earned 7.40 euros in ticket income per visitor [C8: High]. So ticket income covers the staff cost of an evening [C9: Medium, look here]. Our insurance already covers evening opening, as the insurer's letter of 3 October says [C10: Source unavailable, look here].

## What we expect

Visitor numbers will hold up through the spring and summer [C11: Medium, look here].

## Claims and evidence

11 of 11 claims rated on 2026-12-30. 6 need a look: C4, C5, C6, C9, C10 and C11. Claude rated them from the files beside this document, with the web off.

Each number matches a mark in the text. A status comes from the evidence examined, not from how sure the agent felt.

- **C1 · Judgment:** "We should open every Thursday evening from March 2027." The document compares no other option.
- **C2 · Confirmed · observed:** "We opened on four Thursday evenings in November, from 17:00 to 20:00."
    - **Checked:** trial-visitors.csv lists 5, 12, 19 and 26 November 2026, all Thursdays, each open from 17:00 to 20:00 (read 2026-12-30).
- **C3 · Confirmed · observed:** "The four evenings brought in 212 visitors."
    - **Checked:** the four counts in trial-visitors.csv are 41, 58, 47 and 66, which add up to 212 (counted 2026-12-30).
- **C4 · LOOK HERE · Disproved · observed:** "The number of visitors grew every week."
    - **Checked:** trial-visitors.csv shows 41, 58, 47 and 66 visitors, so the number fell from 58 to 47 in the third week (counted 2026-12-30).
    - **Safer wording:** "The number of visitors rose from 41 on the first evening to 66 on the last, with a dip to 47 in the third week."
    - **Next:** correct this sentence, and do not rely on steady growth when you decide.
- **C5 · LOOK HERE · Check failed:** "The door counter shows that most of them came after 18:00."
    - **Checked:** door-counter.xlsx did not open, with the error "File is not a zip file" (tried 2026-12-30). The file is cut off: 789 of the sheet's 2,497 bytes are there. The readable part holds only the numbers 1 to 19, with no times. trial-visitors.csv gives one total for each evening, and no hours.
    - **Next:** export the door counter's data again, and count the arrivals before and after 18:00.
- **C6 · LOOK HERE · Low · inferred · sample:** "Most of our members want evening opening."
    - **Checked:** member-survey.md reports 38 replies from 1,150 members, of which 31 said yes (read 2026-12-30).
    - **Gap:** 1,112 members did not answer. The newsletter asked readers to write in if they wished, which favours people who want evening opening.
    - **Safer wording:** "Of the 38 members who answered a question in our October newsletter, 31 want evening opening."
    - **Next:** put the question to a random sample of members, and follow up with those who do not answer.
- **C7 · Medium · observed · wider:** "Each evening needs three staff, who cost 189 euros in total."
    - **Checked:** rota.csv lists three staff on each of the four trial evenings, for 3 hours each at 21 euros an hour, which makes 189 euros an evening (counted 2026-12-30).
    - **Gap:** the rota covers only the trial. It does not show the staffing or pay from March 2027, or whether the rate includes the employer's other costs.
    - **Safer wording:** "Each trial evening had three staff on the rota, at 189 euros in total."
    - **Next:** ask whoever runs the payroll for the full cost of an evening in 2027.
- **C8 · High · sourced:** "In 2025, we earned 7.40 euros in ticket income per visitor."
    - **Checked:** accounts-2025.md, an extract from the audited accounts (primary), gives 7.40 euros. Its own totals agree: 136,160 euros from 18,400 visitors (read 2026-12-30).
- **C9 · LOOK HERE · Medium · inferred · premise:** "So ticket income covers the staff cost of an evening."
    - **Checked:** at 7.40 euros each, 26 visitors cover 189 euros, and the quietest trial evening had 41 (worked out from accounts-2025.md, rota.csv and trial-visitors.csv, 2026-12-30).
    - **Gap:** the claim assumes that evening visitors pay as much as the 2025 average. accounts-2025.md says that the museum opened only in the daytime that year, and no file shows what the trial evenings took in tickets.
    - **Safer wording:** "If evening visitors pay the 2025 average of 7.40 euros, 26 of them cover the staff cost of an evening."
    - **Next:** add up the ticket sales from the four trial evenings, and compare them with their staff cost of 756 euros.
- **C10 · LOOK HERE · Source unavailable:** "Our insurance already covers evening opening, as the insurer's letter of 3 October says."
    - **Checked:** the insurer's letter is not among the files, and no other file mentions insurance (searched 2026-12-30).
    - **Next:** get the letter, and check that it covers public evening opening from March 2027.
- **C11 · LOOK HERE · Medium · inferred · indirect:** "Visitor numbers will hold up through the spring and summer."
    - **Checked:** trial-visitors.csv shows between 41 and 66 visitors on four November evenings (read 2026-12-30). No file has evening numbers for any other month.
    - **Gap:** the evidence comes from another season. This is a forecast, so no check today could raise it above Medium.
    - **Safer wording:** "Between 41 and 66 visitors came on each of four November evenings. We have not tested spring or summer."
    - **Next:** do not count on November's numbers for the whole season. Set a review date, and compare the evening counts from March with the 26 visitors in C9.

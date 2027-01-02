# What the plugin gives you: two worked examples

| Example | It shows |
|---|---|
| [A memo for a decision](#a-memo-for-a-decision) | All three skills on one page of text, and all eight statuses |
| [A coding agent's report](#a-coding-agents-report) | `check` on "it is done", and a plan by `investigate` |

**Everything in the texts is invented. The replies are real.** Each request on this page ran once, in Claude Code with the model `claude-opus-5-6`, no personal settings and the web off. Nobody edited what came back. The two requests for `check` ran on 2026-12-30. After that, `check` got one more sentence, which tells it to ask before it runs anything that changes files. The requests for `annotate` and `investigate` ran on 2027-01-02, after a change to both skills. We wrote the texts with mistakes in them. So the examples show what a reply looks like, and they do not show how often a reply is right. [How we test](../how-we-test.md) covers that question, and the answer is not known yet.

## A memo for a decision

A museum wants to open on Thursday evenings, and somebody has written a memo about it for the trustees. The memo sounds sure of itself. We wrote it so that every status could appear.

### The memo and its sources

[The memo](evening-opening/memo.md) fits on one page. These files lie beside it:

| File | What it holds |
|---|---|
| [trial-visitors.csv](evening-opening/trial-visitors.csv) | The visitors on four trial evenings |
| [rota.csv](evening-opening/rota.csv) | Who worked on those evenings, and at what rate |
| [member-survey.md](evening-opening/member-survey.md) | The replies to a question in the newsletter |
| [accounts-2025.md](evening-opening/accounts-2025.md) | An extract from the yearly accounts |
| `door-counter.xlsx` | The arrivals by time. We damaged this file on purpose, so it does not open |

The memo also names a letter from the insurer. We left the letter out on purpose.

### `check`: which claims need a look?

The request was `/agent-confidence-and-evidence:check memo.md --no-web`. This is a shortened view of [the full reply](results/check-reply.md):

| What the memo says | Status | Why |
|---|---|---|
| "Our insurance already covers evening opening" | **Source unavailable**, look here | The letter is not among the files |
| "So ticket income covers the staff cost of an evening" | **Medium**, look here | It assumes that evening visitors pay as much as daytime visitors did in 2025 |
| "Visitor numbers will hold up through the spring and summer" | **Medium**, look here | The only evidence is four evenings in November |
| "Most of our members want evening opening" | **Low**, look here | 31 members said yes, out of 1,150, and keen members are the likeliest to write in |
| "The number of visitors grew every week" | **Disproved**, look here | It fell from 58 to 47 in the third week |
| "The door counter shows that most of them came after 18:00" | **Check failed** | The file is damaged |
| "Each evening needs three staff, who cost 189 euros in total" | **Medium** | True of the trial, but nobody checked the pay for 2027 |
| "We should open every Thursday evening from March 2027" | **Judgment** | It is a recommendation, and the memo compares no other option |
| "In 2025, we earned 7.40 euros in ticket income per visitor" | **High** | The signed accounts say so |
| "The four evenings brought in 212 visitors" | **Confirmed** | The four counts add up to 212 |

The full reply rates 12 claims. It lists the cost of staff as two claims, and it also confirms the dates and hours of the trial.

**How to use it.** Start with the claims marked "look here", because the decision hangs on them. The line "Next" says what to do about each one. Here, a trustee would ask for the insurer's letter and for the real ticket sales of the four evenings.

### `annotate`: the same memo, with marks

The request was `/agent-confidence-and-evidence:annotate memo.md --no-web`. The skill wrote [a marked copy](results/memo.annotated.md) and left the memo alone. Two sentences from the copy:

> The four evenings brought in 212 visitors [C3: Confirmed]. The number of visitors grew every week [C4: Disproved, look here].

The reason for each mark stands at the end of the copy, under the same number:

> - **C4 · LOOK HERE · Disproved · observed:** "The number of visitors grew every week."
>     - **Checked:** trial-visitors.csv shows 41, 58, 47 and 66 visitors, so the third week fell by 11 (read 2027-01-02).
>     - **Safer wording:** "The number of visitors rose from 41 in the first week to 66 in the fourth, with a dip in the third."
>     - **Next:** do not rely on steady growth when you decide.

**How to use it.** Send the copy when readers should see the evidence beside the text. The skill does not correct mistakes, so correct the memo yourself first. Read [its reply in the chat](results/annotate-reply.md) too. Here it warns that the copy repeats survey replies, yearly totals and other figures that the memo leaves out.

### `investigate`: one claim in depth

The request was:

```text
/agent-confidence-and-evidence:investigate "Most of our members want evening opening." --no-web The claim is in memo.md. The trustees decide on evening opening with it.
```

[The reply](results/investigate-reply.md) again rates the claim Low. It adds what you need to settle the matter:

- **What the evidence supports:** 38 members replied, and 31 of them said yes.
- **What would raise the rating:** an answer from members drawn at random. For example, at least 115 of 200 must say yes.
- **What to do before the decision:** do not tell the trustees that most members want this.

**How to use it.** Take the one claim that worries you most. Low does not mean false. The reply says that "nothing shows that most members do not want it", because 97% of them did not answer.

## A coding agent's report

A coding agent has changed how a tool library charges late fees, and reports that the work is ready. [The report](code-change/handoff.md) is five short paragraphs. Beside it lie [the changed code](code-change/late_fees.py), [its tests](code-change/test_late_fees.py) and [a monthly report for the treasurer](code-change/monthly_report.py) that the agent never mentions.

### `check`: is it really done?

The request was `/agent-confidence-and-evidence:check handoff.md --no-web`. This is a shortened view of [the full reply](results/code-check-reply.md):

| What the report says | Status | Why |
|---|---|---|
| "Public holidays are free now as well" | **Disproved**, look here | The code skips only Saturdays and Sundays. A loan over a holiday was still charged |
| "The weekend bug is fixed." | **Low**, look here | `fee()` is right now, but the treasurer's report still counts weekends |
| "All tests pass." | **Disproved**, look here | Three passed, and the holiday test was skipped. It would fail if it ran |
| "No other file uses the old function `days_late`" | **Disproved**, look here | The monthly report uses it, and so does the new code |
| "this change will end the complaints" | **Low** | Nothing shows what the members complained about |
| "About 40 members complained about weekend fees last month" | **Low** | No file holds a record of complaints |
| "We should merge this today." | **Judgment** | It is a recommendation, and three of the claims behind it do not hold |
| "A drill that is due on Friday and comes back on Monday now costs one day, and not three." | **Confirmed** | The agent ran the code for every Friday of two years |

The agent ran the code and the tests itself, and did not take the report's word for them.

**How to use it.** Send the claims marked "look here" back to the coding agent before you merge. One of them would have done harm: deleting `days_late` now would break the monthly report and the new code.

One status is open to debate. A test run with a skipped test ends in "OK", so some people would call "All tests pass" true. The reason beside the status tells you what happened, so you can decide for yourself.

### `investigate --plan`: how could we find out?

Nobody can check today whether the complaints will end. So the request asks for a plan:

```text
/agent-confidence-and-evidence:investigate "This change will end the complaints." --plan --no-web The claim is in handoff.md.
```

[The reply](results/code-plan-reply.md) gives no rating. It has six steps for a person, and says what each result would mean. These points stand out:

- **The cheapest first step:** ask the treasurer whether the members' bills come from the monthly report, which still uses the old rule.
- **The ceiling:** Medium, because the claim is about the future.
- **The step after the release:** count the complaints again after one full month.

**How to use it.** Do the first steps yourself, or hand them to someone. Add `--for agent` if another agent will do the work.

## Two runs can differ

`check` and `annotate` read the same memo in separate sessions. Both found 12 claims, and they agreed on the status of every one. They did not agree on everything else:

- `annotate` marked the claim about the door counter "look here", and `check` did not. The rules leave room there, because it is not plain that the decision hangs on that claim.
- `check` called the survey claim "sourced", and `annotate` called it "inferred". Both words say how a claim is known. Neither changed the status here.

On 2026-12-30, we also followed the steps below in a session with many other plugins and personal settings. That run of `check` marked the same five claims "look here" as the published reply. It rated "cost 189 euros in total" as High, where our first run said Medium. The other statuses were the same. That reply is not published here.

So treat a reply as a careful second reader, and not as a measurement.

## Try it yourself

1. Copy the folder `evening-opening` to a place outside this repository, so that our replies do not lie beside the memo.
2. Start Claude Code in that copy, with the path of this repository in place of `PATH`:

   ```text
   claude --plugin-dir "PATH"
   ```

3. Type `/agent-confidence-and-evidence:check memo.md --no-web`.
4. Compare your reply with [ours](results/check-reply.md).

The same steps work for the folder `code-change`, with `handoff.md` in place of `memo.md`. [Your first check](../getting-started.md) explains each step in more detail.

Your reply will differ in its wording, and it may differ in some ratings. [The guide](../guide.md#what-it-costs) says how long each run took and what it cost.

[The status guide](status-guide.md) explains each status on one page.

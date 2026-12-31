# What the plugin gives you: one worked example

A museum wants to open on Thursday evenings, and somebody has written a memo about it for the trustees. The memo sounds sure of itself. This page shows what the three skills say about it.

**The museum, the memo and all its numbers are invented. The replies are real.** Each skill ran once on 2026-12-30, in Claude Code with the model `claude-opus-5-6`, no personal settings and the web off. Nobody edited what came back. We wrote the memo so that every status could appear. So this example shows what a reply looks like, and it does not show how often a reply is right. [How we test](../how-we-test.md) covers that question, and the answer is not known yet.

## The memo and its sources

[The memo](evening-opening/memo.md) fits on one page. These files lie beside it:

| File | What it holds |
|---|---|
| [trial-visitors.csv](evening-opening/trial-visitors.csv) | The visitors on four trial evenings |
| [rota.csv](evening-opening/rota.csv) | Who worked on those evenings, and at what rate |
| [member-survey.md](evening-opening/member-survey.md) | The replies to a question in the newsletter |
| [accounts-2025.md](evening-opening/accounts-2025.md) | An extract from the yearly accounts |
| `door-counter.xlsx` | The arrivals by time. We damaged this file on purpose, so it does not open |

The memo also names a letter from the insurer. We left the letter out on purpose.

## `check`: which claims need a look?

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

## `annotate`: the same memo, with marks

The request was `/agent-confidence-and-evidence:annotate memo.md --no-web`. The skill wrote [a marked copy](results/memo.annotated.md) and left the memo alone. Two sentences from the copy:

> The four evenings brought in 212 visitors [C3: Confirmed]. The number of visitors grew every week [C4: Disproved, look here].

The reason for each mark stands at the end of the copy, under the same number:

> - **C4 · LOOK HERE · Disproved · observed:** "The number of visitors grew every week."
>     - **Checked:** trial-visitors.csv shows 41, 58, 47 and 66 visitors, so the number fell from 58 to 47 in the third week (counted 2026-12-30).
>     - **Safer wording:** "The number of visitors rose from 41 on the first evening to 66 on the last, with a dip to 47 in the third week."
>     - **Next:** correct this sentence, and do not rely on steady growth when you decide.

**How to use it.** Send the copy when readers should see the evidence beside the text. The skill does not correct mistakes, so correct the memo yourself first. Read [its reply in the chat](results/annotate-reply.md) too. Here it warns that the copy repeats pay rates and other details that the memo leaves out.

## `investigate`: one claim in depth

The request was:

```text
/agent-confidence-and-evidence:investigate "Most of our members want evening opening." --no-web The claim is in memo.md. The trustees decide on evening opening with it.
```

[The reply](results/investigate-reply.md) again rates the claim Low. It adds what you need to settle the matter:

- **What the evidence supports:** 38 members replied, and 31 of them said yes.
- **What would raise the rating:** a neutral question to at least 100 members drawn at random. At least 61 of the 100 must say yes.
- **What to do before the decision:** do not treat the sentence as proof that most members agree.

**How to use it.** Take the one claim that worries you most. Low does not mean false. The reply says that the claim "may still be true", because nobody knows what the other members want.

## Two runs can differ

`check` and `annotate` read the same memo in separate sessions. They agreed on the status of every claim, but not on everything else:

- `check` counted 12 claims, and `annotate` counted 11. Only `check` split the sentence about staff in two.
- `annotate` marked the claim about the door counter "look here", and `check` did not. The rules leave room there, because it is not plain that the decision hangs on that claim.
- `check` called the survey claim "sourced", and `annotate` called it "inferred". Both words say how a claim is known. Neither changed the status here.

So treat a reply as a careful second reader, and not as a measurement.

## Try it yourself

1. Copy the folder `evening-opening` to a place outside this repository, so that the skill cannot find our replies.
2. Start Claude Code in that copy, with the path of this repository in place of `PATH`:

   ```text
   claude --plugin-dir PATH
   ```

3. Type `/agent-confidence-and-evidence:check memo.md --no-web`.

Your reply will differ in its wording, and it may differ in some ratings. Our three runs together would have cost 0.90 dollars at the prices for developers.

[The status guide](status-guide.md) explains each status on one page.

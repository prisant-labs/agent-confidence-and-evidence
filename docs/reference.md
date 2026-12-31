# Reference

This page lists what each skill accepts, what it returns and what it writes. [The confidence rules](../references/confidence.md) decide how a status is picked. The three `SKILL.md` files decide how each skill behaves. If this page differs from one of them, this page is wrong.

| Skill | Its instructions |
|---|---|
| `check` | [`skills/check/SKILL.md`](../skills/check/SKILL.md) |
| `annotate` | [`skills/annotate/SKILL.md`](../skills/annotate/SKILL.md) |
| `investigate` | [`skills/investigate/SKILL.md`](../skills/investigate/SKILL.md) |

## Names and starting

| | `check` | `annotate` | `investigate` |
|---|---|---|---|
| Claude Code | `/agent-confidence-and-evidence:check` | `/agent-confidence-and-evidence:annotate` | `/agent-confidence-and-evidence:investigate` |
| Codex | `$agent-confidence-and-evidence:check` | `$agent-confidence-and-evidence:annotate` | `$agent-confidence-and-evidence:investigate` |
| The agent may start it unasked | Yes, on a question such as "how sure are you?" | Yes, on a request for confidence marks | No |
| Input | A file, pasted text, or the last answer | A Markdown file, or a document from the conversation | One claim, or its number |
| Output | A reply | A new file and a reply | A reply |
| Writes a file | Never | Yes, the copy | Never |

## Options

| Option | `check` | `annotate` | `investigate` | Effect |
|---|---|---|---|---|
| `--top N` | Yes | Yes | - | Rates at most N of the picked claims, the most consequential ones |
| `--all` | Yes | Yes | - | Rates every claim it lists, and skips the picking |
| `--deep` | Yes | Yes | - | Looks for several independent sources for each claim |
| `--no-web` | Yes | Yes | Yes | Uses no web search and no web page |
| `--fresh` | Yes | Yes | Yes | Hands the work to a new agent without this conversation |
| `--plan` | - | - | Yes | Writes a plan, and does not run it |
| `--for human`, `--for agent` | - | - | Yes | Says who will carry out the plan. The default is a person |

- Plain words count too in `check` and `annotate`: "just the top three" means `--top 3`.
- `check` and `annotate` treat a request that names the stakes or the audience as `--deep`.
- `--top` together with `--all` leads to a question. So does an N that is not a whole number above zero.
- `--for` without `--plan` writes a plan, and the reply says so.
- Words inside the text or the claim are never options.

## Which claims are picked

Without `--all`, `check` and `annotate` pick these claims:

1. the conclusion or the stated decision
2. every claim that the conclusion depends on
3. the strongest remaining factual claim of each main section
4. for an outside or senior audience, also headline figures, comparisons and quoted statements

If you point at particular claims, only those are picked, even with `--all`. A compound claim is split first. What was found and not rated is listed as "Not rated in this pass".

## Status, basis and gap

Every rated claim has one status. Some also have a basis and a gap.

| Status | Basis | Gap | Can carry "Look here" |
|---|---|---|---|
| Confirmed | Yes | - | No |
| Disproved | Yes | - | Yes |
| High | Yes | - | No |
| Medium | Yes | Yes | Yes, if the decision turns on the gap |
| Low | Yes | Yes | Yes |
| Judgment | - | - | No |
| Source unavailable | - | - | Yes |
| Check failed | - | - | Yes |

- **Basis,** one of: `observed`, `sourced`, `inferred`, `recalled`, `no basis`.
- **Gap,** one of: `conflict`, `sample`, `stale`, `secondhand`, `single`, `indirect`, `wider`, `premise`, `unsupported`.
- **"Look here"** needs two things: a decision depends on the claim, and the evidence does not carry it.

[The status guide](examples/status-guide.md) explains each word with an example. The order in which the rules are tried stands under ["How to pick the status"](../references/confidence.md#how-to-pick-the-status).

## The reply of `check`

```text
4 of 6 claims rated. 2 need a look.

1. LOOK HERE · Status · basis · gap: "the claim in its exact words"
   Checked: what was opened, ran or was counted, and the date
   Gap: what is missing
   Safer wording: the narrowest wording that the evidence supports
   Next: the cheapest step that could change the rating
...
Not rated in this pass (2): each claim in a few words
```

A line that has nothing to say is left out, but "Next" always stands beside LOOK HERE. The order is fixed, with the most consequential claim first inside each group:

1. claims marked LOOK HERE
2. other claims that are Disproved, Low, Source unavailable or Check failed
3. other claims with a gap
4. judgments
5. claims with no gap

The numbers follow this order, so claim 2 is the second in the list, and not the second in the text. The typography can vary between runs: our example replies use bold text.

## The copy that `annotate` writes

**The name.** `plan.md` becomes `plan.annotated.md` in the same folder. If that name is taken, the skill uses `plan.annotated-2.md`, and so on. It never overwrites a file.

**The mark.** A mark holds a number and a status, and sometimes a warning:

```text
[C1: Medium]
[C2: Low, look here]
```

- The numbers follow the order of the text.
- A repeated claim keeps its number.
- A claim in a heading or a code block has its mark on a line of its own below.
- Front matter, comments and tables of contents get no mark.

**The section.** "Claims and evidence" stands at the end. It holds a summary line and one entry for each number:

```markdown
- **C2 · LOOK HERE · Low · inferred · conflict:** "The claim at its first mark."
    - **Checked:** ...
    - **Gap:** ...
    - **Safer wording:** ...
    - **Next:** ...
```

Apart from the marks and this section, the copy matches the original. [Decision record 0005](internal/decisions/0005-mark-claims-with-a-number-and-a-status.md) fixes this format and gives the reasons.

`C2` always means an entry in a copy. A bare `2` means a claim in the latest reply of `check`. They can be different claims.

## The reply of `investigate`

```text
[LOOK HERE ·] Status · basis · gap: "the exact claim"
Checked: what was opened, ran or was counted, where it is, and the date
Against: the evidence against it, or where the agent looked and found none
Gap: what is missing
Narrowest wording: the most that the evidence supports
Would change it: what would raise the status, and what would lower it
Before acting: beside LOOK HERE only
```

A compound claim gets one block for each part. A Judgment gets no block. The skill lists the facts that it rests on, and asks which one to investigate.

A plan always says four things: what would raise the status, what would lower it, the highest status that a check today could reach, and the cheapest first step.

## What each skill reads

| Skill | Files of the plugin |
|---|---|
| `check` | `references/confidence.md` |
| `annotate` | `references/confidence.md`, and four sections of `skills/check/SKILL.md` |
| `investigate` | `references/confidence.md` |

The paths are relative, so the folders of the plugin must stay together. A skill that cannot open a file that it needs says so and stops.

## Hosts

| | Claude Code | Codex |
|---|---|---|
| Tried with | 2.1.358 | One small trial of each skill on Windows, on 2026-12-28 |
| Manifest | `.claude-plugin/plugin.json` | The same file |
| How to load it | `claude --plugin-dir PATH`, for one session | Through a local marketplace that you set up yourself. This repository does not hold one yet |
| `--fresh` | Starts an ordinary subagent | Starts an agent with `fork_turns` set to `none`, or `fork_context` to `false` |

The names and descriptions of `check` and `annotate` are always in the agent's view. They hold about 500 characters, which we estimate at 110 to 165 tokens. `investigate` is not in the list that Claude Code keeps in view.

## Limits

- **Nothing here is measured yet.** The statuses follow rules. How often they are right is what [the first test](how-we-test.md) asks.
- **The rules are instructions to a model.** No program enforces them. Two runs can differ.
- **The rating covers what the agent opened.** It is no statement about anything else.
- **`annotate` accepts only Markdown.**

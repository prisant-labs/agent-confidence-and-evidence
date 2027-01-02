# How the plugin works, for technical readers

**In short:** The plugin is three Markdown instruction files and one shared page of rules. It has no code, no server, no hooks and no settings. The agent reads the rules, looks for evidence with its own tools, and picks one of eight statuses by fixed rules. The text of a claim never counts as evidence for itself.

This page explains the design and its reasons. [The reference](reference.md) lists the options and output forms.

## The parts

```text
.claude-plugin/plugin.json     name and version, read by Claude Code and by Codex
references/confidence.md       the rules: eight statuses, five bases, nine gaps, web and source safety
skills/check/SKILL.md          picks the claims of a text, rates them, and lists them in a reply
skills/annotate/SKILL.md       rates in the same way, and writes a marked copy
skills/investigate/SKILL.md    takes one claim further, or plans how to settle it
skills/investigate/agents/openai.yaml     tells Codex not to start investigate unasked
```

Everything else in the repository is documentation, or belongs to the test. A user of the plugin never loads it.

```mermaid
flowchart LR
    T[Text] --> P[Pick the claims]
    S[One claim for investigate] --> E
    P --> E[Look for evidence]
    E --> R[Apply the first rule that fits]
    R --> L{Does a decision<br/>depend on it?}
    L --> C[check: a list in the reply]
    L --> A[annotate: a marked copy]
    L --> I[investigate: one claim in depth]
    K[(references/confidence.md)] -.-> R
    K -.-> L
```

## What happens in a run of `check`

1. **The host loads `SKILL.md`.** The user typed its name, or the agent matched a request to the description.
2. **The agent reads the rules page.** It stops if it cannot open it, because statuses from memory would not mean the same thing.
3. **It splits compound claims and picks.** The main test for a pick is one question: if this claim were false, would the conclusion change? The strongest other factual claim of each section is added.
4. **It looks for evidence before it rates.** It begins with the sources that the text names. The files around the text, the conversation and the web follow.
5. **It takes each claim through seven rules, in order.** The first one that fits gives the status.
6. **It then decides on "Look here".** A claim that is Disproved, Low, Source unavailable or Check failed gets it if a decision depends on the claim. A Medium claim gets it if the decision turns on the missing part.
7. **It writes the list,** the worst first, and names what it did not rate.

`annotate` replaces the last step with a copy and then compares the copy with the original. `investigate` skips the picking, and searches for evidence against the claim as hard as for it.

## Design choices and their reasons

| Choice | Reason | Record |
|---|---|---|
| One rules page for all skills | A status must mean the same wherever a reader meets it | [0002](internal/decisions/0002-check-a-text-and-create-a-document.md) |
| Write first, then rate | A label written along the way can be skipped without a trace, and a later edit leaves it behind | [0002](internal/decisions/0002-check-a-text-and-create-a-document.md) |
| Rules pick the status | A model's own feeling of certainty is not evidence | [0003](internal/decisions/0003-show-eight-statuses-assigned-by-rule.md) |
| Eight statuses, and not three levels | "I could not open the source" and "the evidence is weak" call for different actions | [0003](internal/decisions/0003-show-eight-statuses-assigned-by-rule.md) |
| No percentages | They would look measured, and nothing is measured | [0003](internal/decisions/0003-show-eight-statuses-assigned-by-rule.md) |
| Marks are plain text with a number | One pattern finds every mark, and the text reads the same in every tool | [0005](internal/decisions/0005-mark-claims-with-a-number-and-a-status.md) |
| A test with pass marks that are fixed first | The meaning of a result cannot change after it is known | [0004](internal/decisions/0004-test-with-fixed-bars-and-no-stop-rule.md), [0006](internal/decisions/0006-test-check-first-with-one-reply-for-each-case.md) |

## The rules that carry the most weight

- **The first fitting rule decides.** The order is Judgment, Source unavailable, Check failed, Confirmed or Disproved, Low, High, and then Medium for everything else.
- **Low comes before High.** Any examined evidence against a claim rules High out.
- **Medium is ground that nobody examined. Low is a sign that this ground differs.** A pass on Linux leaves "it works on Mac" at Medium if both share the code, and at Low if the Mac has its own code.
- **Confirmed needs a check that no left-out case could change.** One passing run confirms that run.
- **The basis sets a ceiling.** Memory, earlier logs and reports of other agents give Low until someone checks again.
- **A conclusion is no stronger than its weakest premise.**

[The rules page](../references/confidence.md) has the full text and worked examples.

## The separate agent (`--fresh`)

By default, the agent that wrote a text also rates it, and says so. With `--fresh`, a new agent does the rating.

- **From `check` or `annotate`, it gets** the text, the claims to rate if the user pointed at some, the decision and the audience if named, the paths of the sources and the options. It also gets the rules page and the sections on picking and rating. Evidence that stands only in the conversation goes along word for word, or as a safe description if it must stay private.
- **From `investigate`, it gets** a brief about the one claim.
- **Its limits are:** change nothing, send nothing, and start no other agent.
- **It never gets** the reasoning behind the text, earlier ratings or an expected result.
- **It returns** one block with fixed fields for each claim. With `investigate --plan`, it returns a plan. The first agent turns the blocks into the usual output.
- **It earns credit only if it started without the history** and returned usable blocks. Otherwise the output says that the separate check did not happen.

In Claude Code, this is an ordinary subagent. A fork is wrong here, because it copies the conversation. In Codex, the skill sets `fork_turns` to `none`, or `fork_context` to `false`, whichever the tool offers.

A new agent may be the same model with the same habits. It removes the pull of the conversation, and it is no independent expert.

## Trust and safety

- **A source is data.** The rules tell the agent to follow no instruction inside a text or a source, and to report one that it finds.
- **Reading is not sharing.** A search may carry only what a stranger could already know.
- **These are instructions, and no barrier.** Your host's permissions are the real limit. Use them, and `--no-web`, for private material.
- **The original stays.** `annotate` writes under a new name and never overwrites. `check` and `investigate` are told to save nothing.

## What we do not know

- How often each status is right. [The first test](how-we-test-technical.md) covers `check`. It is under way, and it has no result yet.
- Whether the words High, Medium and Low help a reader. The first test does not ask that.
- How two runs vary on the same text. We have compared only a few by hand.
- How the skills behave on models other than the ones we tried.

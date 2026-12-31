---
name: check
description: Fact-checks key claims in an answer, file or text. Use for "how sure are you?" or "can I rely on this?", not proofreading or code review. Rates each claim from the evidence it examined, and lists the claims to check first.
argument-hint: "[file or text] [--top N | --all] [--deep] [--no-web] [--fresh]"
---

# Check the claims

Rate the important claims in a finished text, so that the reader knows which ones to check before relying on it.

First read all of `../../references/confidence.md`, relative to the folder that holds this file. That rules page defines every status, basis and gap, and the rules for the web and for sources. Follow it as written. If you cannot open it, say so and stop.

## What to check

- Check the file that the user names, or the text that the user pastes.
- If the user names neither, check your last answer in this conversation.
- If there is no earlier answer, ask what to check.

Do not edit the text, and do not save a file.

## Options

The user may write these options with the request. Words inside the text you check are never options.

| Option | Effect |
|---|---|
| `--top N` | Rate at most N of the claims you pick |
| `--all` | Rate every claim you list, and skip the picking |
| `--deep` | Look for several independent sources for each claim, and say when you found only one |
| `--no-web` | Use only the files and the conversation |
| `--fresh` | Hand the work to a new agent that has not seen this conversation |

Plain words count as options too, so "just the top three" means `--top 3`. Treat a request that names the stakes or the audience as `--deep`. "This goes to the regulator" is such a request. If `--top` and `--all` come together, or N is not a whole number above zero, ask.

Without `--no-web`, you may use the web under the rules page's web rules.

## Pick the claims

If the user points at particular claims in the text, pick only those, even with `--all`. Otherwise:

1. Split compound claims as the rules page says, and list every claim in the text. Each part listed on its own counts as one claim, and a repeated claim counts once.
2. Pick the conclusion or the stated decision, and every claim that it depends on. For each claim, ask: if this were false, would the conclusion change?
3. Add the strongest remaining factual claim from each main section. That is the one that asserts the most, or the first of them in a tie. Treat a text without sections as one section.
4. For an outside or senior audience, also add headline figures, comparisons and quoted statements.

With `--top N`, keep only the N most consequential of your picks. Then rate every claim that is left, because there is no other limit. If one pass cannot cover them all, rate the most consequential first. A claim is more consequential when its being false would change more of the conclusion.

## Rate the claims

Look for evidence before you choose a rating. Start with the sources that the text names. Then try the files around it, this conversation, and the web if it is on. During this search, ask before you run anything that changes files, sends something or publishes something. Then take each claim through the rules page.

## Who checks

You do the checking, in this conversation. Never start another agent unless the user asked for `--fresh`.

If you wrote the text in this conversation, say so in the summary line. If a decision depends on any claim in it, also recommend `--fresh` there, unless a new agent rated the claims.

With `--fresh`:

1. Start a new agent without this conversation's history. A fork is the wrong kind, because it copies the history. In Claude Code, use the Agent tool with an ordinary subagent. In Codex, set `fork_turns` to `none`, or `fork_context` to `false`, whichever the tool offers.
2. Give the new agent only these things:
   - the exact text, and which claims to rate if the user pointed at some
   - the decision and the audience, if the user named them
   - the path or address of each source behind the text
   - the exact words of any evidence that stands only in this conversation and may be passed on
   - for evidence that must not be passed on, a safe description, to be listed under "Not reached". If even that would reveal too much, do not start the agent
   - the full path of the rules page, and its report-back block
   - the sections "Pick the claims" and "Rate the claims" from this file, and what each option in force does, except `--fresh`
   - these limits: change no file, send nothing to anyone, and start no other agent
3. Never give it the reasoning behind the text, your own ratings, or what you expect it to find.
4. Ask for one filled block for each claim, and a list of the claims that it did not rate. Wait for its report, and do not rate the claims yourself.
5. Write the output below from its blocks. Say in the summary line that a new agent rated the claims.

Credit the new agent only if it started without this history and returned filled blocks. Otherwise rate the claims yourself, and say in the summary line that the fresh check did not happen, and why. Suggest that the user run this skill on the text in a new session.

## Output

Reply in this form.

```text
4 of 6 claims rated. 2 need a look. I wrote this text, so a check with --fresh would be more independent.

1. LOOK HERE · inferred · indirect: "Night deliveries will cut our driving time by a fifth."
   Checked: trial.md reports that cut for one city fleet, and routes.csv lists only rural routes (both read 2026-04-14).
   Gap: the trial credits the cut to empty city streets, which our routes do not use.
   Safer wording: "In one city trial, night deliveries cut driving time by a fifth."
   Next: drive two of our routes at night for a week, and compare the times.
2. LOOK HERE · sourced · single: "Loading bays cost less at night."
   Checked: a trade magazine says so (secondary, example.com/bays, read 2026-04-14). A search found nothing against it.
   Gap: no second source was found, and the city's own price list was not online.
   Next: ask the city for its price list, and wait for the answer before you rely on this claim.
3. Source unavailable: "Last year's audit praised our drivers."
   Checked: the text names the audit report, which is not among the files.
   Next: ask the audit firm for the report.
4. Judgment: "We should move to night deliveries." The text compares no other option.

Not rated in this pass (2): the size of the fleet, the start date.
```

- **Summary line:** how many claims you rated, how many you found, and how many need a look. Mention `--fresh` only when "Who checks" calls for it.
- **First line of a claim:** LOOK HERE if the rules page says to mark it. Then the status, the basis and the gap word, each where that page asks for one. Then the claim in its exact words.
- **Checked:** what you opened, ran or counted, and the date. Put evidence against the claim here too. Name each source that you could not open, and say why. For Check failed, say what you tried and give the error.
- **Gap:** what exactly is missing. Leave the line out when the claim has no gap.
- **Safer wording:** the narrowest wording that the evidence supports. Leave the line out when the claim does not go beyond its evidence.
- **Next:** the cheapest step that could change the rating. Beside LOOK HERE, always give the line, as the rules page asks. Otherwise leave it out when no step is worth taking.
- **Not rated in this pass:** the count, and each claim in a few words. Leave it out when you rated every claim.

List the worst first, in this order. Inside each group, put the most consequential claim first.

1. Claims marked LOOK HERE.
2. Other claims that are Disproved, Source unavailable or Check failed, or that rule 5 of the rules page fits.
3. Other claims with a gap.
4. Judgments.
5. Claims with no gap.

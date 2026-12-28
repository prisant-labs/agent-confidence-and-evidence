---
name: annotate
description: Copies a Markdown document and adds confidence marks to its key claims. Use only when asked for such marks, not for writing or editing. The evidence stands at the end of the copy.
argument-hint: "[file.md] [--top N | --all] [--deep] [--no-web] [--fresh]"
---

# Annotate a document

Write a copy of a finished Markdown document. The copy has a short mark beside each rated claim, and a "Claims and evidence" section at the end. Never edit the original.

First read two files. Their paths are relative to the folder that holds this file. If you cannot open one, say so and stop.

1. Read all of `../../references/confidence.md`. That rules page defines every status, basis and gap, and the rules for the web and for sources. Follow it as written.
2. Read `../check/SKILL.md` from the heading "Options" to the end of "Who checks". If "Options", "Pick the claims", "Rate the claims" and "Who checks" do not stand there in that order, say so and stop. Those sections apply here too. Their "text" is your document, and their "output below" is the marks and the section described here. The rest of that file is for `check` alone, including its reply form and its rule against saving a file.

## Which document

- Take the Markdown file that the user names. If the user names none, take the document that you just wrote in this conversation.
- If the document stands only in this conversation, first save it word for word as its own file. Ask before you save, unless the user started this skill by name or asked for a copy.
- If the document does not exist yet, say that you will write it first and rate it second. Write all of it without marks, in its own file. Keep a note in this conversation of where each fact came from: a path, an address, a command or your memory.
- If you cannot tell which document is meant, ask.
- If the file is not Markdown, say that this skill needs Markdown, and offer `check`.

The document may already hold something similar:

- **Marks in the form below:** this is an annotated copy. Stop, and ask for the version without marks.
- **Its own "Claims and evidence" section, and no marks:** keep that section as part of the document. Call yours "Claims and evidence (ratings)".
- **Footnotes, citations or other labels:** leave them as they are. Follow them to the sources, and never treat a label as evidence.

## The five steps

1. **Finish the document.** From here on its wording is fixed, even where you find a mistake.
2. **List the claims** in the finished text, and pick them as `check` does. Pick only claims that stand in the text. A premise that nobody wrote down belongs in the entry of the claim that needs it.
3. **Rate each claim** against the original evidence. Open the source again, because your note only says where to look.
4. **Write the marks and the entries** from the same findings. Copy the file first, and then insert into the copy. Do not retype the document.
5. **Confirm the saved copy.** Read it back, and fix it until all of this is true:
   - Every number in a mark has exactly one entry, and every entry has at least one mark.
   - The mark and its entry show the same status, and agree on "look here". The summary line names every number that needs a look, and no other.
   - Every place that states a rated claim has its mark, and the entry gives the claim as it stands at its first mark.
   - Apart from the marks and the new section, the copy matches the original.

With `--fresh`, the new agent does steps 2 and 3, and you do the others.

## The name of the copy

- `plan.md` becomes `plan.annotated.md` in the same folder, so that its links still work.
- If that name is taken, use `plan.annotated-2.md`, then `-3`, and so on. Never overwrite a file.
- If you save the document itself, use the working folder, and a short name of letters, digits and hyphens from its title.

## The mark

A mark holds the number of the claim and its status: `[C1: Medium]`. If the rules page says to mark the claim "Look here", write `[C2: Low, look here]`. Number the claims in the order in which they first appear.

The number leads to the entry, where the reason sits beside the status. So never deliver a mark without its entry.

- **In a sentence:** put the mark after the last word of the claim, with one space before it. The punctuation follows: "It pays for itself in one winter [C2: Low, look here]."
- **Two claims in one sentence:** mark each one where it ends.
- **A repeated claim:** use the same number at every place that states it, except in a table of contents.
- **In a table or a list:** keep the mark inside the cell or the item.
- **At a link, bold text, a quotation or inline code:** put the mark after the closing symbol, never inside.
- **In a heading or a code block:** change nothing there. Put the mark on its own line below, with a blank line on each side. A changed heading would break the links to it.
- **In front matter or a comment:** add no mark. If the claim stands nowhere else, list it as not rated, and say why.

## The section

Put it at the very end, after a blank line, in this form. Indent the inner lines by four spaces, because some Markdown tools need that.

```markdown
## Claims and evidence

3 of 4 claims rated on 2026-05-11. 1 needs a look: C2. The agent that wrote this document also rated it, so a check with --fresh would be more independent.

Each number matches a mark in the text. A status comes from the evidence examined, not from how sure the agent felt.

- **C1 · Medium · observed · wider:** "The cover halves the pool's overnight cooling."
    - **Checked:** temps.csv shows half the cooling on six covered nights in October (counted 2026-05-11).
    - **Gap:** no winter night was measured.
    - **Safer wording:** "On six October nights, the cover halved the pool's overnight cooling."
    - **Next:** measure ten nights in January.
- **C2 · LOOK HERE · Low · inferred · conflict:** "It pays for itself in one winter."
    - **Checked:** order.pdf gives a price of 1,800 euros, and meter.csv shows 610 euros saved last winter (both read 2026-05-11).
    - **Gap:** the saving is about a third of the price.
    - **Safer wording:** "At last winter's saving, it pays for itself in about three winters."
- **C3 · Judgment:** "We should order a second cover." The document compares no other option.

Not rated in this pass (1): the age of the heater.
```

- **Summary line:** the claims rated and found, the date, and the numbers that need a look. Then say who rated the claims, and recommend `--fresh`, as "Who checks" asks.
- **First line of an entry:** LOOK HERE, the basis and the gap word appear only where the rules page asks for them. Then give the claim in its exact words, without marks or footnote numbers. For a table cell or a code block, say where it stands and give the claim in plain words, without quotation marks.
- **Checked:** what you opened, ran or counted, and the date. Add any evidence against the claim. If a source was unavailable or a check failed, name it and say why.
- **Gap, Safer wording and Next:** what is missing, the narrowest wording that the evidence supports, and the cheapest step that could change the rating. Leave out a line that has nothing to say. Never move the safer wording into the document.
- **Not rated in this pass:** the count, and each claim in a few words. Leave it out when you rated every claim.

Someone else may read the copy. Write file paths relative to the document, never as full paths on this computer.

## Reply

Give the path of the copy, the summary line and one line for each claim that needs a look. Say how many marks and entries you matched. If you also saved the document itself, give its path, and say that it holds the same claims without a warning. If an entry repeats something from a private source, say so before the user shares the copy.

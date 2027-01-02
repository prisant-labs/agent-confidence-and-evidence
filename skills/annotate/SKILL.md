---
name: annotate
description: Copies a Markdown document and adds confidence marks to its key claims. Use only when asked for such marks, not for writing or editing. The evidence stands at the end of the copy.
argument-hint: "[file.md] [--top N | --all] [--deep] [--no-web] [--fresh]"
---

# Annotate a document

Write a copy of a finished Markdown document. The copy has a short mark beside each rated claim, and a "Claims and evidence" section at the end. Never edit the original.

First read two files. Their paths are relative to the folder that holds this file. If you cannot open one, say so and stop.

1. Read all of `../../references/confidence.md`. That rules page defines every status, basis and gap, and the web and source rules. Follow it as written.
2. Read `../check/SKILL.md` from the heading "Options" to the end of "Who checks". If "Options", "Pick the claims", "Rate the claims" and "Who checks" do not stand there in that order, say so and stop. Those sections apply here too. Their "text" is your document, and their "output below" is the marks and the section described here. The rest of that file is for `check` alone, including its reply form and its rule against saving a file.

## Which document

- Take the Markdown file that the user names. If the user names none, take the document that you just wrote in this conversation.
- If the document does not exist yet, first write all of it in this conversation, without marks. Note where each fact came from: a path, an address, a command or your memory.
- If the document stands only in this conversation, save the annotated copy, and nothing else unless the user asks. Ask first, unless the user started this skill by name or asked for a copy.
- If you cannot tell which document is meant, ask.
- If the file is not Markdown, say that this skill needs Markdown, and offer `check`.

The document may already hold something similar:

- **Marks in the form below, and a section with their entries:** this is an annotated copy. Stop, and ask for the version without marks. Marks that stand only inside code are examples, and they do not count.
- **Its own "Claims and evidence" section, and no marks:** keep that section as part of the document. Call yours "Claims and evidence (ratings)".
- **Footnotes, citations or other labels:** leave them as they are. Follow them to the sources, and never treat a label as evidence.

## The five steps

1. **Finish the document.** From here on its wording is fixed, even where you find a mistake.
2. **List the claims** in the finished text, and pick them as `check` does. Pick only claims that stand in the text. A premise that nobody wrote down belongs in the entry of the claim that needs it.
3. **Rate each claim** against the original evidence. Open the source again, because your note only says where to look.
4. **Write the marks and the entries** from the same findings. Copy a file first, and then insert into the copy without retyping it.
5. **Confirm the saved copy.** Read it back, and fix it until all of this is true:
   - Every number in a mark has exactly one entry, and every entry has at least one mark.
   - The mark and its entry show the same status, and agree on "look here". The summary line names every number that needs a look, and no other.
   - Every place that states a rated claim has its mark, except where "The mark" allows none. The entry gives the claim as it stands at its first mark.
   - Without the marks and the new section, the copy matches the file, or the exact draft in this conversation. Compare them with a command if you can run one. If you cannot tell, ask for a Markdown file.

With `--fresh`, the new agent does steps 2 and 3, and you do the others. Also give it the text of step 2 and the places that take no mark. Tell it to open no annotated copy of this document, because an earlier rating stands there.

## The name of the copy

- `plan.md` becomes `plan.annotated.md` in the same folder, so that its links still work.
- If that name is taken, use `plan.annotated-2.md`, then `-3`. Never overwrite a file.
- If the document has no file, use the working folder, and a short name of letters, digits and hyphens from its title.

## The mark

A mark holds the number of the claim and its status: `[C3: Judgment]`. If the rules page says to mark the claim "Look here", write `[C2: Low, look here]`. Number the claims in the order of their first marks.

Never deliver a mark without its entry, because the reason stands there.

- **In a sentence:** put the mark after the last word of the claim, with one space before it. The punctuation follows: "It pays for itself in one winter [C2: Low, look here]."
- **Two claims in one sentence:** mark each one where it ends. If they share their last words, put each mark after the word that sets its claim apart: "It is faster [C2: Low] and cheaper [C3: Medium] than the old one."
- **A repeated claim:** use the same number at each of its marks.
- **In a table or a list:** keep the mark inside the cell or the item.
- **At a link, bold text, a quotation or inline code:** put the mark after the closing symbol, never inside. For words in quotation marks, where you rated only that they were said, put the mark after the words that name the speaker. Any other claim keeps its mark at its end, even if it reports what people said.
- **In a heading or a code block:** change nothing there. Put the mark on its own line below, with a blank line on each side. Inside a list item or a block quote, give that line the same indent or `>` as the block. A changed heading would break the links to it.
- **In front matter, a comment or a table of contents:** add no mark. If the claim stands nowhere else, list it as not rated, and say why. A reader of the finished page cannot see a comment. So for a claim in a comment, the copy gives only the count and the word "comment", and your reply names the claim.

## The section

Put it at the very end, after a blank line, in this form. Indent the inner lines by four spaces, because some Markdown tools need that.

```markdown
## Claims and evidence

3 of 4 claims rated on 2026-05-11. 2 need a look: C1 and C2. The agent that wrote this document also rated it, so a check with --fresh would be more independent.

Each number matches a mark in the text. A status comes from the evidence examined, not from how sure the agent felt.

- **C1 · LOOK HERE · Medium · observed · wider:** "The cover halves the pool's overnight cooling."
    - **Checked:** temps.csv shows half the cooling on six covered nights in October (counted 2026-05-11).
    - **Gap:** no winter night was measured.
    - **Safer wording:** "On six October nights, the cover halved the pool's overnight cooling."
    - **Next:** measure ten nights in January.
- **C2 · LOOK HERE · Low · inferred · conflict:** "It pays for itself in one winter."
    - **Checked:** order.pdf gives a price of 1,800 euros, and meter.csv shows 610 euros saved last winter (both read 2026-05-11).
    - **Gap:** the saving is about a third of the price.
    - **Safer wording:** "At last winter's saving, it pays for itself in about three winters."
    - **Next:** do not count on one winter when you order.
- **C3 · Judgment:** "We should order a second cover." The document compares no other option.

Not rated in this pass (1): the age of the heater.
```

- **Summary line:** the claims rated and found, the date, and the numbers that need a look. Then say who rated the claims, and recommend `--fresh`, as "Who checks" asks.
- **First line of an entry:** LOOK HERE, the basis and the gap word appear only where the rules page asks for them. Then give the claim in its exact words, without marks or footnote numbers. If its words do not stand together, quote the whole sentence and name the part that you rated. For a table cell or a code block, say where it stands and give the claim in plain words, without quotation marks.
- **Checked:** what you opened, ran or counted, and the date. Add any evidence against the claim. If a source was unavailable or a check failed, name it and say why.
- **Gap, Safer wording and Next:** what is missing, the narrowest wording that the evidence supports, and the cheapest step that could change the rating. Leave out a line that has nothing to say, but never Next beside LOOK HERE. Never move the safer wording into the document.
- **Not rated in this pass:** the count, and each claim in a few words. Leave it out when you rated every claim.

Write file paths relative to the document, never as full paths on this computer. For a file outside the project or on another drive, give its name and say that it stands elsewhere.

## Reply

Give the path of the copy, the summary line and one line for each claim that needs a look. Say how many marks and entries you matched. If the user also asked for the document without marks, save it, and name every error you know of in it. If an entry repeats something from a private source, say so before the user shares the copy.

---
status: proposed
date: 2026-12-28
---

# Mark each rated claim with a number and a status, and number the claims in the order of the text

**In short:** An annotated copy carries short marks such as `[C2: Low, look here]`. The number leads to an entry in the "Claims and evidence" section, where the reason stands beside the status.

## Context and Problem Statement

An annotated document must show a rating beside the claim it belongs to. A status should never stand without its reason, but a reason is too long to put inside a sentence. Other tools will later need to find the marks, remove them or point at one claim. What should a mark look like, and how should the claims be numbered?

## Decision Drivers

- A reader who never reaches the end of the document must still see the status and the warning.
- The reason must be one step away from the status, in the same file.
- A person or a script must be able to find every mark and remove it without changing another character.
- The marks must survive in any tool that shows Markdown.

## Considered Options

- A number and a status in square brackets, numbered in the order of the text
- The same mark, numbered with the worst claim first
- A Markdown footnote
- The status alone
- A comment or an HTML tag

## Decision Outcome

Chosen option: "A number and a status in square brackets, numbered in the order of the text", because it leads to the reason. It also shows the status in place and stays plain text. Numbers in the order of the text rise as the reader goes on.

The contract has these parts:

- **The mark** is `[C1: Medium]`, or `[C2: Low, look here]` when the rules ask for a warning. The status is one of the eight in `references/confidence.md`.
- **The number** follows the order of the first marks. A repeated claim carries the same number at every place that states it and may hold a mark.
- **No mark** stands in front matter, a comment or a table of contents. These places do not count when the claims are numbered, quoted or checked for repeats. A claim that stands nowhere else is listed as not rated.
- **The entry** has the same number, status and warning as its marks. It quotes the claim as it stands at its first mark. For a table cell or a code block, it says where the claim stands and gives it in plain words, without quotation marks.
- **The summary line** names every number that needs a look, and no other.
- **The document** is unchanged apart from the marks and the section.

`C2` always means an entry in an annotated copy. A bare `2` means a claim in the latest output of `check`, which lists the worst first. The two can be different claims, so the letter must stay.

### Consequences

- Good, because one pattern finds every mark, so a later tool can check or remove them.
- Good, because the numbers rise through the text, so a reader can find a claim from its entry.
- Bad, because the entries do not put the worst claim first. The summary line names the claims to look at.
- Bad, because the marks interrupt the sentence.
- Bad, because a changed format would break every tool that reads the old marks.

### Confirmation

The skill reads its copy back before it replies. It confirms the match between marks, entries, summary line and original text. A change to the format of a mark, an entry or a number needs a new record.

## Pros and Cons of the Options

### A number and a status in square brackets, numbered in the order of the text

- Good, because it reads the same in raw text and in a rendered page.
- Bad, because the reader must go to the end of the document for the reason.

### The same mark, numbered with the worst claim first

- Good, because the numbers would match the order that `check` uses.
- Bad, because the numbers would jump about in the text, and a new rating would change them all.

### A Markdown footnote

- Good, because many tools turn it into a link.
- Bad, because it hides the status until the reader follows it.
- Bad, because it mixes with the footnotes that the document already has.

### The status alone

- Good, because it is the shortest mark.
- Bad, because it leads to no reason.

### A comment or an HTML tag

- Good, because it could carry more detail.
- Bad, because it is invisible in one view and hard to read in the other.

---
status: accepted
date: 2026-12-28
---

# Give the plugin two jobs: check a text, and create a document with its claims built in

**In short:** The plugin rates the claims in a finished text, and it also produces documents that carry their own ratings. Creating is "write first, then rate", so both jobs use one rating method.

## Context and Problem Statement

A reader wants to know which claims in an AI-written text to rely on. Sometimes the text already exists, and the reader wants it checked. Sometimes the text is about to be written, and the ratings should arrive inside it. Should the plugin do one of these jobs or both, and when should a new document's claims be rated?

## Decision Drivers

- A rating must mean the same thing wherever a reader meets it.
- A reader must be able to see whether the rating step ran.
- An agent that wrote a draft is a weak judge of that draft.

## Considered Options

- Two jobs, and creating is "write first, then rate"
- Two jobs, and claims are labeled while the agent writes
- Two jobs, and a fresh agent rates every new document
- One job: check a finished text

## Decision Outcome

Chosen option: "Two jobs, and creating is 'write first, then rate'", because one rating method then serves both jobs. The finished document also shows whether the rating ran.

The agent finishes the draft first. The rating pass then runs over the finished text, against the original evidence. It writes a mark beside each rated sentence and a "Claims and evidence" section at the end. The last step confirms that every mark has an entry, and says what the pass did not cover.

### Consequences

- Good, because a fix to the rating rules improves both jobs at once.
- Good, because a document without a claims section plainly was not rated.
- Bad, because the agent that wrote the draft also rates it by default. The output says so, and it recommends a fresh agent when a decision depends on the document.
- Bad, because the second pass adds time and cost to every document it runs on.

### Confirmation

The skill that checks a text and the skill that annotates a document load the same rules page, `references/confidence.md`. Neither holds its own definition of a status.

## Pros and Cons of the Options

### Two jobs, and creating is "write first, then rate"

- Good, because the rating pass is one step that either ran or did not run.
- Good, because the claims are rated in their final wording.
- Bad, because the agent must keep a note of where each fact came from while it writes.

### Two jobs, and claims are labeled while the agent writes

- Good, because the source of a fact is still at hand when the label is written.
- Bad, because the rule competes with the writing for the agent's attention, and a skipped label leaves no trace.
- Bad, because a later edit can change a sentence and leave its label behind.

### Two jobs, and a fresh agent rates every new document

- Good, because the rater does not share the writer's blind spots.
- Bad, because every document pays for a second agent, including those that no decision depends on.
- Bad, because the fresh agent does not know where each fact came from unless the writer hands it over.

This option stays available for a document that matters.

### One job: check a finished text

- Good, because it is the smallest thing to build.
- Bad, because a document sent to someone else would carry no ratings.
- Bad, because it helps only a reader who thinks to ask.

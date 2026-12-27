---
status: accepted
date: 2026-12-27
---

# Record decisions as MADR files

**In short:** Decisions about how this project is built are written down as short Markdown files in this folder, in the MADR 4.0.0 format.

## Context and Problem Statement

People and coding agents both change this project. Neither can tell a deliberate choice from an accident unless the reason is written down. Where and how should decisions be recorded?

## Decision Drivers

- An agent must find the decisions without being told where they are.
- A record must show the options that were turned down, so that they are not proposed again.
- Records must live with the code and need no other service.

## Considered Options

- MADR files in the repository
- An issue for each decision
- No records

## Decision Outcome

Chosen option: "MADR files in the repository", because it is the only option that keeps the reasons beside the code and in a fixed shape.

### Consequences

- Good, because an agent reads the same records as a person.
- Bad, because a record takes a few minutes to write.

### Confirmation

A change to how the project is built arrives with a record, or names the record it follows.

## Pros and Cons of the Options

### MADR files in the repository

- Good, because the records have the same history and backups as the code.
- Bad, because nobody is reminded to write one.

### An issue for each decision

- Good, because a discussion can happen in the same place.
- Bad, because a clone does not carry the issues.

### No records

- Good, because it costs nothing now.
- Bad, because settled questions come back.

## More Information

The format is described at https://adr.github.io/madr/.

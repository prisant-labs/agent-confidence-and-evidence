# Decision records

One file for each decision about how this project is built, in the [MADR 4.0.0](https://adr.github.io/madr/) format. [The first record](0001-use-madr.md) says why.

## What goes here

- A choice that shapes the project and is hard to undo.
- A choice between real options, where someone would later ask why.
- A choice that looks like a mistake and is not one.

A small choice that is easy to undo does not need a record.

## File names

Use the next free number and a short title: `0002-use-sqlite.md`.

## The life of a record

A record starts as `proposed` and becomes `accepted` or `rejected`. An accepted record is history, so do not rewrite it. When a decision changes, write a new record, and mark the old one `superseded by ADR-0002`, with the new record's number. A decision that no longer applies and has no replacement is `deprecated`.

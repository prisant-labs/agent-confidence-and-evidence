# Decision records

One file for each decision about how this project is built, in the [MADR 4.0.0](https://adr.github.io/madr/) format. [The first record](0001-use-madr.md) says why.

## The records

| Record | The decision | Status |
|---|---|---|
| [0001](0001-use-madr.md) | Record decisions as MADR files | Accepted |
| [0002](0002-check-a-text-and-create-a-document.md) | Give the plugin two jobs: check a text, and create a document with its claims built in | Accepted |
| [0003](0003-show-eight-statuses-assigned-by-rule.md) | Show eight statuses, assigned by rule from the evidence examined | Accepted |
| [0004](0004-test-with-fixed-bars-and-no-stop-rule.md) | Test with fixed bars and fixed readings, and no rule that stops the project | Accepted |
| [0005](0005-mark-claims-with-a-number-and-a-status.md) | Mark each rated claim with a number and a status, in the order of the text | Accepted |
| [0006](0006-test-check-first-with-one-reply-for-each-case.md) | Test `check` first, with one reply for each case | Accepted |

## What goes here

- A choice that shapes the project and is hard to undo.
- A choice between real options, where someone would later ask why.
- A choice that looks like a mistake and is not one.

A small choice that is easy to undo does not need a record.

## File names

Use the next free number and a short title: `0002-use-sqlite.md`.

## The life of a record

A record starts as `proposed` and becomes `accepted` or `rejected`. An accepted record is history, so do not rewrite it. When a decision changes, write a new record, and mark the old one `superseded by ADR-0002`, with the new record's number. ADR is short for "architecture decision record". A decision that no longer applies and has no replacement is `deprecated`.

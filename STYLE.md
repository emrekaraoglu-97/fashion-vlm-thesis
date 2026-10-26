# Conventions for this repo

Notes to myself so the writing and the code stay consistent over the next
few months. Nothing here is special; it is just the set of habits I want to
keep.

## Prose

Plain English, short sentences, say the thing directly. No throat-clearing
openers like "In this section we will explore".

Paragraphs by default. A list only when the items really are a list (a set
of datasets, steps to follow in order). Headings stay plain. No emoji.

Keep the vocabulary ordinary. Words like "leverage", "robust", "seamless",
"comprehensive", "holistic" and "cutting-edge" add nothing; pick the plain
word instead. One adjective at most.

Do not end a document by summarising it. "Next steps" only when there really
are some that were not mentioned.

"I" for decisions I made, "we" for things agreed with the supervisor. The
thesis chapters can be more formal but should still read easily.

When something is uncertain, say so once. Do not hedge every sentence.

Commas, full stops and parentheses before dashes.

## Reading notes

What problem the paper attacks, the method in two or three sentences, what
they showed with real numbers, why it matters for this thesis, one line on
what to cite it for. If it is not relevant, say so.

## Code

Python, standard library first; add a dependency only when it saves real
work.

Comments explain why, not what. No comment above an obvious line. No
docstring on every function; one where the behaviour is not obvious from
the name. Ordinary variable names (`rows`, `path`, `record`). No section
banner comments. Type hints where they help, not everywhere.

No try/except that swallows an error to print a friendly message; let it
crash. Scripts take inputs as arguments or a small config at the top. Short
progress prints: `wrote 4,812 rows to train.jsonl`.

## Commit messages

One lowercase line saying what changed and, if not obvious, why. No trailing
full stop. Example: `split polyvore by outfit id instead of item id`.

## Run logs

Date, exact command, config, what happened, what I concluded. Lab notebook,
not report. "This didn't work and I don't know why yet" is a fine entry.

# How things get written in this repo

This applies to every note, every README, every commit message, every code comment
and every line of thesis text. The point is that someone reading any of it should
feel like a person sat down and wrote it, not that a tool produced it.

## Prose

Write in plain English. Short sentences are fine. Say the thing directly.

Do not use filler openers like "In this section we will explore" or "It is
important to note that". Just say what you want to say.

Avoid the words and phrases that make text read as machine generated: delve,
leverage, robust, seamless, cutting-edge, state-of-the-art (unless quoting a
paper that uses it), "a testament to", "in the realm of", "it's worth noting",
"navigate", "landscape", "tapestry", "harness", "unlock", "elevate", "crucial",
"pivotal", "comprehensive", "holistic", "streamline", "foster", "empower".

Do not stack adjectives. One is usually enough, zero is often better.

Prefer paragraphs over bullet lists. Use a list only when the items really are a
list (a set of datasets, a set of steps someone will follow in order). Never
make a list of one-line bullets each starting with a bold phrase followed by a
colon. That pattern is the clearest tell of generated text.

Keep headings plain. No emoji anywhere.

Do not end a document with a summary paragraph that repeats what was already
said. Do not end with "Next steps" unless there genuinely are next steps that
have not been mentioned.

Use "I" when describing decisions I made and "we" when describing work done
with the supervisor. Do not hide behind passive voice to sound academic; the
thesis chapters can be more formal but should still be readable.

When something is uncertain, say so in one sentence. Do not hedge every
sentence.

Dashes: prefer commas, full stops or parentheses. An occasional dash is fine.
Three in a paragraph is not.

## Reading notes

A reading note answers: what problem does the paper attack, what is the method
in two or three sentences, what did they show, and why it matters for this
thesis. Add a line about what to cite it for. If the paper is not actually
relevant, say that too.

## Code

Python, standard library first. Add a dependency only when it saves real work.

Comments explain why, not what. A comment like `# load the data` above
`data = load(path)` is noise and should not exist. A comment explaining why a
particular dataset's image ids need zero padding is useful.

No docstring on every function. Put one on a function when its behaviour is not
obvious from the name and signature.

Variable names are ordinary words. `rows`, `path`, `record`, `out`. Not
`processed_data_dictionary`.

No "Section 1: Imports" banner comments. No type hints on every single
parameter for the sake of it; use them where they help the reader.

No try/except that swallows an error and prints a friendly message. Let it
crash, the traceback is more useful.

Scripts take their inputs as command line arguments or a small config at the
top of the file. No argparse descriptions that read like marketing.

Print statements for progress are fine. Keep them short: `wrote 4,812 rows to
train.jsonl`.

## Commit messages

One line saying what changed and, if not obvious, why. Lowercase, no trailing
full stop. Example: `split polyvore by outfit id instead of item id`.

## Run logs and experiment notes

When an experiment is run, the note records the date, the exact command, the
config, what happened, and what I concluded. Written like a lab notebook entry,
not a report. It is fine to write "this didn't work and I don't know why yet".

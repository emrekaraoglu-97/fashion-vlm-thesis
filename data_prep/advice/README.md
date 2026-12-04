# Styling advice data

This task is synthetic from the start: there is no public dataset of stylist
conversations worth training on (the inventory has the details; the closest
things are 3k GPT-3.5 rows in fashion-style-instruct and the unlicensed
FashionRec dialogues). So the data comes from the teacher model, and the only
thing that keeps it honest is controlling what the teacher is asked.

`seeds.py` holds the lists the scenarios are built from: occasions, each with
the dress codes that make sense for it, climates, budgets, owned items,
practical constraints, and how the customer writes. `make_scenarios.py`
samples them into a JSONL of scenarios, one per future dialogue, and prints the
distribution so skew can be seen before anything is generated. Running it with
a different seed gives a different set, which is how the held-out scenarios
for evaluation are kept apart from training (seed 1 for training, seed 2 for
the development set; the 300 evaluation scenarios are written by hand, not
sampled, see the protocol notes).

```
python3 make_scenarios.py --n 2000 --seed 1 --out ../../datasets/processed/advice/scenarios_train.jsonl
python3 make_scenarios.py --n 300 --seed 2 --out ../../datasets/processed/advice/scenarios_val.jsonl
```

A scenario also fixes what the customer tells the stylist. `says_first` is
the facts that go into the first message, between one and six depending on
how the customer writes (a terse customer gives one or two), and
`says_later` is at most one more fact that comes up later in the dialogue,
in about four dialogues out of ten. The teacher is shown those facts and
nothing else from the scenario, so the stylist it writes cannot know more
than the customer has said; the rest of the scenario stays in the row for
the record. `seeds.customer_only` is the list the teacher job checks the
finished dialogue against. The reason for all of this is in
`../teacher/prompts.md`, section 4, with the prompt itself.

Climates are not sampled freely: `seeds.climates_ruled_out` keeps a winter
wedding out of hot weather and a beach holiday out of snow.

Things I decided and may revisit: one in six dialogues gets a photo of an
owned item; two to four turns; the customer's statements about themselves are
limited to a short neutral list and the stylist is told not to go beyond them.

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

The teacher prompt that turns a scenario into a dialogue is in
`../teacher/prompts.md`, section 4. That step waits on the decision about
which model is allowed as the teacher.

```
python3 make_scenarios.py --n 2000 --seed 1 --out ../../datasets/processed/advice/scenarios_seed1.jsonl
```

Things I decided and may revisit: one in six dialogues gets a photo of an
owned item; two to four turns; the customer's statements about themselves are
limited to a short neutral list and the stylist is told not to go beyond them.

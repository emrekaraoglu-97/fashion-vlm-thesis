# Work log

Short dated entries. What was done, what was decided, what is stuck.

## 18 Oct 2026

Set up the repo. Read the seven papers and wrote notes. Built the dataset
inventory by checking every source live rather than trusting the guideline's
table. Wrote the evaluation protocol draft, the training setup notes, the
JSONL validator, the milestone plan and the email draft for Meysam.

Decisions: ms-swift for training; LoRA on the LLM only to start; teacher,
judge and student from three different model families; splits by product or
outfit id; the five task names are vqa, compat, style, advice, sizefit.

## 19 Oct 2026

Found that the sandbox I work in cannot reach Hugging Face, S3, UCSD or
Zenodo, only package registries and GitHub, so downloads have to run on my
Mac. The Mac is Apple Silicon, so training has to happen elsewhere.

Wrote the converters that do not need the real data to be present:

- `data_prep/sizefit/`: 25 hand-written charts for 20 invented brands, a
  lookup rule with eight reason codes and 43 unit tests, a generator. Ran it:
  3,000 train, 300 val, 600 test rows split by brand, plus 400 balanced edge
  cases from test brands. Every answer recomputed by the rule, no number in
  any answer that is not in the chart or question.
- `data_prep/polyvore/`: converter for compatibility (rating rows, explanation
  to be added by the teacher) and fill-in-the-blank rows. Formats confirmed
  from the original repo's loader code. Fixture passes the validator. The HF
  parquet schema is unknown until downloaded; `parquet_to_images.py` has an
  `--inspect` flag for that.
- `data_prep/fashionpedia/`: closed VQA from attribute labels. Parts (necklines,
  sleeves, collars) are separate annotations in Fashionpedia, so they are
  attached to their garment by box containment. Negatives are weighted by
  co-occurrence. The final 294-attribute list could not be fetched, so the
  script reads it at runtime and warns about anything it has no phrasing for.
- `data_prep/advice/`: seed lists and a scenario sampler; dress codes are tied
  to occasions after the first run produced "cocktail" for a day of errands.
- `data_prep/teacher/prompts.md`: the prompts for every step that needs a model.
- `datasets/download.py`: for the Mac, with provenance files per dataset.

Stuck on: folder access on the Mac (dialog timed out), the GPU question, and
which teacher model is allowed. None of today's work depended on those.

Next: run `datasets/download.py --all-small` on the Mac, then the Polyvore
and Fashionpedia converters on real data, look at a few hundred rows, and
build the gold sets.

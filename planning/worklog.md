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

## 26 Oct 2026

The Polyvore splits arrived from the ungated mirror `owj0421/polyvore-outfits`
in its refactored layout, no metadata, no images. Wrote
`data_prep/polyvore/refactored_to_original.py` to rewrite it into the
original layout so `to_jsonl.py` keeps one input format, and made
`to_jsonl.py` run without `polyvore_item_metadata.json` (prompts with images
only, `meta.titles_available: false`). Fixture output unchanged.

Checks on the real data: outfit counts and item counts match the paper
exactly (disjoint 16,995 / 3,000 / 15,145 outfits, 152,785 items;
nondisjoint 53,306 / 5,000 / 10,000, 251,008 items). FITB labels agree with
the prefix rule on all 103,446 questions. Every negative compatibility row
in the mirror has a stray empty token in front, dropped by the converter.
One negative in disjoint test is identical to a positive outfit.

Built `datasets/processed/compat/{disjoint,nondisjoint}/` with seed 0,
105,426 rows, all pass the validator with `--no-image-check`. The 4-item
cap keeps only 31 to 43 percent of questions because the median outfit has
five items; a cap of 8 would keep 97 percent at up to 11 images per FITB
prompt. Counts and the cap table are in the polyvore README.

Decision: cap raised to 8 items. Regenerated both split types with
`--max-items-per-outfit 8`; that keeps 97 to 98 percent of the questions
(disjoint test 29,538 compat and 14,769 FITB rows). The cost is up to 8
images in a compat prompt and 11 in a FITB prompt, so the per-image
resolution has to be kept low in training (product photos on white
backgrounds tolerate 256 visual tokens each; that is about 3k tokens for the
worst FITB prompt and fits a 4096 context). Recorded in training notes.
Still waiting on the gated repo for titles and the 251,008 images, which go
to `datasets/processed/polyvore_outfits/images/` (symlink) so the paths in
the rows resolve.

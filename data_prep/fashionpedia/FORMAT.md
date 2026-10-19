# Fashionpedia annotation format

Checked on 19 October 2026 from the sandbox. GitHub raw files were reachable;
S3, Hugging Face, arXiv and the `fashionpedia.github.io` site were not. So
everything below comes from the `cvdfoundation/fashionpedia` README, the
`KMnP/fashionpedia-api` repo (its `data/sample.json`, `fashionpedia/fp.py` and
the demo notebook), the source of the project page in the `fashionpedia/home`
repo, and the label map in `tensorflow/tpu`. I have not opened the real
`instances_attributes_train2020.json` yet. Anything that only the real file
can confirm is marked as such.

## Files

From the official README (https://github.com/cvdfoundation/fashionpedia):

```
images/train2020.zip
images/val_test2020.zip
annotations/instances_attributes_train2020.json   detection + per-mask attributes
annotations/instances_attributes_val2020.json
annotations/info_test2020.json                    test images only, no labels
annotations/attributes_train2020.json             image-level attributes only
annotations/attributes_val2020.json
```

all under `https://s3.amazonaws.com/ifashionist-dataset/`. The
`instances_attributes_*` files are the ones the VQA converter uses; the
`attributes_*` files are the same attributes merged per image, without the
garment they belong to, which is useless for "what is the neckline of the
dress".

## Structure of `instances_attributes_*.json`

COCO with two extra things: an `attributes` list next to `categories`, and
an `attribute_ids` list on every annotation. Quoted from the README:

```
{
 "info": info,
 "categories": [category],
 "attributes": [attribute],
 "images": [image],
 "annotations": [annotation],
 "licenses": [license]
}

category{
  "id" : int,
  "name" : str,
  "supercategory" : str,  # parent of this label
  "level": int,           # levels in the taxonomy
  "taxonomy_id": string,
}

attribute{  same five fields as category  }

image{
  "id" : int, "width" : int, "height" : int, "file_name" : str,
  "license" : int, "time_captured": string, "original_url": string,
  "isstatic": int, "kaggle_id": str,
}

annotation{
  "id" : int,
  "image_id" : int,
  "category_id" : int,
  "attribute_ids": [int],
  "segmentation" : [polygon] or [rle]
  "bbox" : [x,y,width,height], # int
  "area" : int
  "iscrowd": int (1 or 0)
}
```

Real records from `data/sample.json` in the API repo (an early 2019 sample,
two images, twelve annotations; the sample has no `bbox` or `license` fields,
the README says the release does):

```
{"id": 9813, "width": 618, "height": 1000, "file_name": "000000009813.jpg"}

{"image_id": 9813, "category_id": 10, "id": 18, "iscrowd": 0, "area": 118902.0,
 "attribute_ids": [147, 156, 113, 115, 125, 263, 137],
 "segmentation": [[182, 186, 168, 188, 144, 193, ...]]}

{"image_id": 9813, "category_id": 32, "id": 19, "attribute_ids": [198], ...}
{"image_id": 9813, "category_id": 35, "id": 21, "attribute_ids": [186], ...}
```

File names are COCO style, twelve digits zero padded. `attribute_ids` can be
empty (both shoes in the sample have none). Segmentation is a list of
polygons for most masks; the README says RLE is also possible.

Two things in that sample shape the converter.

Garment parts are separate annotations, not fields of the garment. The dress
above (category 10) is one annotation; its neckline (category 35) and its two
sleeves (category 32) are three more, and nothing links them to the dress
except that their masks lie inside it. The neckline type (`186: plunging
(neckline)`) is on the neckline part, not on the dress. So "what is the
neckline of the dress" needs the part attached to the garment, which the
converter does by bounding box containment.

The dress carries both `147: knee (length)` and `156: wrist-length`, and
both have supercategory `length`. The one `length` supercategory mixes hem
lengths and sleeve lengths, so the converter splits it by attribute name
before asking "what is the length".

## Categories

The final list is 46 categories (27 main apparel, 19 parts), confirmed by the
label map in `tensorflow/tpu/models/official/detection/projects/fashionpedia/dataset/fashionpedia_label_map.csv`
(1-indexed there because TensorFlow reserves 0 for background; the JSON is
0-indexed as far as I can tell from the 2019 sample, where `shirt, blouse`
is id 0):

```
shirt, blouse | top, t-shirt, sweatshirt | sweater | cardigan | jacket | vest |
pants | shorts | skirt | coat | dress | jumpsuit | cape | glasses | hat |
headband, head covering, hair accessory | tie | glove | watch | belt |
leg warmer | tights, stockings | sock | shoe | bag, wallet | scarf | umbrella |
hood | collar | lapel | epaulette | sleeve | pocket | neckline | buckle |
zipper | applique | bead | bow | flower | fringe | ribbon | rivet | ruffle |
sequin | tassel
```

The 2019 sample had 48 (`earmuffs` and `garment belt` were dropped), so ids
shifted between the sample and the release. Category supercategories in the
sample: `upperbody`, `lowerbody`, `wholebody`, `head`, `neck`, `arms and
hands`, `waist`, `legs and feet`, `others` for main apparel, and `garment
parts`, `closures`, `decorations` for parts. The converter treats the last
three as parts and everything else as a garment or accessory it can ask
about.

## Attributes

I could not get the final list of 294 attributes. The 2019 sample ships 320
and its `info.description` says "Please refer to the whole dataset for the
final version of categories and attributes", so names and ids below are
indicative only. The converter therefore reads categories and attributes
from the JSON at run time, groups attributes by their `supercategory`, and
prints any supercategory it has no phrasing for so I can check it on the
real file.

Attribute supercategories in the sample, with counts and examples:

| supercategory | n | level | examples |
|---|---|---|---|
| nickname | 149 | 1 | polo (shirt), hoodie, blazer, biker (jacket), jeans, cargo (pants), skater (skirt), trench (coat), wrap (dress), peter pan (collar), notched (lapel), set-in sleeve, puff (sleeve), patch (pocket) |
| silhouette | 25 | 1 | asymmetrical, symmetrical, peplum, fit and flare, a-line, pencil, straight, wide leg, high low, tight (fit), loose (fit), oversized |
| waistline | 6 | 1 | empire waistline, dropped waistline, high waist, normal waist, low waist, basque (wasitline) [sic] |
| length | 14 | 1 | hem: hip (length), micro (length), mini (length), above-the-knee (length), knee (length), below the knee (length), midi, maxi (length), floor (length). sleeve: sleeveless, short (length), elbow-length, three quarter (length), wrist-length |
| neckline type | 25 | 1 | collarless, crew (neck), round (neck), v-neck, scoop (neck), square (neckline), sweetheart (neckline), boat (neck), halter (neck), turtle (neck), cowl (neck), off-the-shoulder, one shoulder, plunging (neckline) |
| opening type | 9 | 1 | single breasted, double breasted, lace up, wrapping, zip-up, fly (opening), chained (opening), buckled (opening), toggled (opening) |
| knit | 8 | 2 | fleecy, chenille, jersey, plush, rib, interlock, terry, net |
| crochet | 2 | 2 | lace, fishnet |
| woven | 28 | 2 | flannel, canvas, denim, chambray, corduroy, velvet, velveteen, velour, crepe, poplin, gingham, tweed, linen, chiffon, satin, jacquard, brocade, tulle |
| non-woven | 1 | 2 | neoprene |
| non-textile material type | 10 | 1 | plastic, rubber, metal, straw, feather, gem, bone, ivory, fur, wood |
| leather | 4 | 2 | suede, shearling, crocodile, snakeskin |
| textile finishing, manufacturing techniques | 17 | 1 | burnout, distressed, embossed, frayed, printed, ruched, quilted, pleat, gathering, smocking, tiered, cutout, cut-off, slit, perforated, cropped, lining |
| textile pattern | 16 | 1 | plain (pattern), abstract, camouflage, check, dot, fair isle, floral, geometric, paisley, stripe, houndstooth (pattern), herringbone (pattern), chevron, argyle, toile de jouy, plant |
| animal | 6 | 2 | leopard, snakeskin (pattern), cheetah, peacock, zebra, giraffe |

Level 2 supercategories are leaves of a level 1 parent that is not itself in
the list: knit, crochet, woven and non-woven are textile materials, leather
sits under non-textile materials, animal sits under textile pattern. The
converter folds them into `material` and `pattern` question groups.

Names with a parenthesis carry the noun they qualify, `crew (neck)`, `knee
(length)`, `tight (fit)`. Names with commas are merged synonyms, `velvet,
velveteen, velour`, `jacquard, brocade`, `dolman (sleeve), batwing (sleeve)`.
The converter keeps the raw name in `meta` and uses a cleaned form in the
text.

## License

From `data_license.html` in the `fashionpedia/home` repo: annotations,
ontology and website are CC BY 4.0; the software is BSD; the images are not
owned by Fashionpedia and come under the terms of Flickr, Unsplash, Burst,
Freestocks, Kaboompics and Pexels, with the user taking responsibility.

## What to check on the real file

When `instances_attributes_train2020.json` is downloaded, run the converter
once and look at the printed list of attribute supercategories. Things that
may differ from the sample: the supercategory names (the converter warns on
any it does not know), whether sleeve lengths still share the `length`
supercategory with hem lengths (the converter splits by a name list and
warns if a `length` attribute is in neither list), whether `bbox` is present
on every annotation (the converter falls back to the polygon extent), and
whether category ids start at 0.

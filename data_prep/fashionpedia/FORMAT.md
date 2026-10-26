# Fashionpedia annotation format

First written on 19 October 2026 from what GitHub exposed (the
`cvdfoundation/fashionpedia` README, the `KMnP/fashionpedia-api` repo with its
2019 `data/sample.json`, the project page source and the label map in
`tensorflow/tpu`), because S3, Hugging Face and the project site were not
reachable. Rewritten on 26 October 2026 after the real
`instances_attributes_train2020.json` and `instances_attributes_val2020.json`
were downloaded. The category and attribute sections below are read from the
real files; the counts are over both files together.

## Files

From the official README (https://github.com/cvdfoundation/fashionpedia):

```
images/train2020.zip
images/val_test2020.zip
annotations/instances_attributes_train2020.json   detection + per-mask attributes, 542 MB
annotations/instances_attributes_val2020.json     14.5 MB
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
an `attribute_ids` list on every annotation. The train file has 45,623
images and 333,401 annotations, the val file 1,158 images and 8,781
annotations, both with the same 46 categories and 294 attributes. `info`
says version 1.0, created 2020-01-21, contributor "iMaterialist Fashion
Competition group".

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
  "bbox" : [x,y,width,height], # float in the file
  "area" : int
  "iscrowd": int (1 or 0)
}
```

Real records from the val file:

```
{"id": 13297, "width": 771, "height": 1024, "file_name": "e14733841b04c64e75789a91fbe549b3.jpg",
 "license": 3, "time_captured": "March-August, 2018",
 "original_url": "http://farm3.staticflickr.com/2908/33675201796_d5dfe329da_n.jpg",
 "isstatic": 1, "kaggle_id": "e14733841b04c64e75789a91fbe549b3"}

{"image_id": 17039, "category_id": 31, "attribute_ids": [160, 204],
 "bbox": [391.0, 460.0, 75.0, 193.0], "area": 7657, "iscrowd": 0, "id": 0, "segmentation": [...]}
```

File names are md5-style hashes with `.jpg`, the same string as `kaggle_id`,
not the zero-padded COCO numbers the 2019 sample had. Image ids run from
2,083 to 23,348 in the val file and overlap that range in train, so the
file name, not the id, is what to join on if the two files are ever mixed.
`bbox` is present on every annotation (the converter's polygon fallback is
not needed), `iscrowd` is 0 everywhere, no annotation references an
attribute id that is missing from the list, and every image has at least
one annotation. 5,259 of the 8,781 val annotations carry attributes; the
rest are accessories and decorations, which have none.

The annotation above is a sleeve (category 31) with `wrist-length` (160) and
`set-in sleeve` (204). Garment parts are separate annotations, not fields
of the garment, and nothing links a sleeve or neckline to its dress except
that its mask lies inside the dress's. So "what is the neckline of the
dress" needs the part attached to the garment, which the converter does by
bounding box containment.

## Categories

46 categories, ids from 0, 27 main apparel and 19 parts, matching the label
map in `tensorflow/tpu` (1-indexed there). Masks and masks with at least
one attribute, over train and val:

| id | name | supercategory | masks | with attributes |
|---|---|---|---|---|
| 0 | shirt, blouse | upperbody | 6,263 | 6,238 |
| 1 | top, t-shirt, sweatshirt | upperbody | 17,025 | 16,922 |
| 2 | sweater | upperbody | 1,515 | 1,506 |
| 3 | cardigan | upperbody | 1,119 | 1,118 |
| 4 | jacket | upperbody | 8,016 | 8,013 |
| 5 | vest | upperbody | 741 | 741 |
| 6 | pants | lowerbody | 12,728 | 12,728 |
| 7 | shorts | lowerbody | 2,862 | 2,859 |
| 8 | skirt | lowerbody | 5,208 | 5,207 |
| 9 | coat | wholebody | 3,228 | 3,226 |
| 10 | dress | wholebody | 19,247 | 19,243 |
| 11 | jumpsuit | wholebody | 943 | 943 |
| 12 | cape | wholebody | 157 | 157 |
| 13 | glasses | head | 4,985 | 0 |
| 14 | hat | head | 2,592 | 0 |
| 15 | headband, head covering, hair accessory | head | 3,579 | 0 |
| 16 | tie | neck | 1,460 | 0 |
| 17 | glove | arms and hands | 1,416 | 0 |
| 18 | watch | arms and hands | 3,473 | 0 |
| 19 | belt | waist | 7,015 | 0 |
| 20 | leg warmer | legs and feet | 126 | 0 |
| 21 | tights, stockings | legs and feet | 4,448 | 0 |
| 22 | sock | legs and feet | 2,669 | 0 |
| 23 | shoe | legs and feet | 47,940 | 0 |
| 24 | bag, wallet | others | 7,431 | 0 |
| 25 | scarf | others | 1,422 | 0 |
| 26 | umbrella | others | 140 | 0 |
| 27 | hood | garment parts | 1,258 | 2 |
| 28 | collar | garment parts | 10,377 | 8,907 |
| 29 | lapel | garment parts | 6,107 | 5,316 |
| 30 | epaulette | garment parts | 888 | 0 |
| 31 | sleeve | garment parts | 60,890 | 60,135 |
| 32 | pocket | garment parts | 27,720 | 26,963 |
| 33 | neckline | garment parts | 35,187 | 31,338 |
| 34 | buckle | closures | 3,367 | 0 |
| 35 | zipper | closures | 8,185 | 82 |
| 36 | applique | decorations | 3,590 | 1 |
| 37 | bead | decorations | 5,191 | 10 |
| 38 | bow | decorations | 534 | 0 |
| 39 | flower | decorations | 1,404 | 1 |
| 40 | fringe | decorations | 618 | 1 |
| 41 | ribbon | decorations | 283 | 0 |
| 42 | rivet | decorations | 5,036 | 0 |
| 43 | ruffle | decorations | 2,483 | 12 |
| 44 | sequin | decorations | 942 | 0 |
| 45 | tassel | decorations | 374 | 0 |

The thing to notice is the right-hand column: attributes sit on the
thirteen main garments (ids 0 to 12) and on five parts (collar, lapel,
sleeve, pocket, neckline). Accessories have no attributes at all, so there
is no "what material is the bag" or "what colour are the shoes" to be had
from this file; the shoes are 47,940 masks with nothing on them. Category
supercategories are `upperbody`, `lowerbody`, `wholebody`, `head`, `neck`,
`arms and hands`, `waist`, `legs and feet`, `others` for main apparel and
`garment parts`, `closures`, `decorations` for parts. The converter treats
the last three as parts and everything else as a garment.

## Attributes

294 attributes in eleven supercategories. The 2019 sample had 320 in
fifteen; the release dropped the whole textile material family (`knit`,
`crochet`, `woven`, `non-woven`, ids 235 to 280 are simply unused) and
`straw` (id 284), and added one absence label to each of four groups,
`above-the-hip (length)`, `washed`, `cartoon`, `letters, numbers`, and the
`(a)` suffix on four finishing attributes that share a name with a
decoration category. Labels are counts over train and val together.

| supercategory | n | level | labels | note |
|---|---|---|---|---|
| nickname | 153 | 1 | 146,265 | garment and part styles, listed by host below |
| silhouette | 25 | 1 | 136,629 | symmetry, fit and shape in one group |
| length | 15 | 1 | 125,613 | ten hem lengths and five sleeve lengths in one group |
| textile finishing, manufacturing techniques | 21 | 1 | 81,263 | 39,484 are the absence label |
| textile pattern | 18 | 1 | 77,826 | 60,016 are `plain` |
| non-textile material type | 10 | 1 | 73,776 | 67,632 are the absence label |
| waistline | 7 | 1 | 62,188 | 19,466 are the absence label |
| opening type | 10 | 1 | 45,875 | 4,592 are the absence label |
| neckline type | 25 | 1 | 32,025 | almost all on neckline parts |
| animal | 6 | 2 | 611 | child of textile pattern |
| leather | 4 | 2 | 205 | child of non-textile material type |

The full lists, with counts. Nicknames by the garment or part they appear
on (the ids run in blocks, which is how the ontology is laid out):

tops (ids 0 to 16): classic (t-shirt) (5,607), polo (shirt) (200), undershirt (585), henley (shirt) (84), ringer (t-shirt) (83), raglan (t-shirt) (178), rugby (shirt) (96), sailor (shirt) (219), crop (top) (1,151), halter (top) (380), camisole (1,087), tank (top) (2,260), peasant (top) (248), tube (top) (493), tunic (top) (425), smock (top) (90), hoodie (421)

jackets (17 to 35): blazer (2,967), pea (jacket) (50), puffer (jacket) (161), biker (jacket) (1,080), trucker (jacket) (462), bomber (jacket) (331), anorak (24), safari (jacket) (85), mao (jacket) (3), nehru (jacket) (12), norfolk (jacket) (126), classic military (jacket) (45), track (jacket) (254), windbreaker (84), chanel (jacket) (87), bolero (99), tuxedo (jacket) (425), varsity (jacket) (98), crop (jacket) (129)

pants (36 to 49): jeans (3,873), sweatpants (119), leggings (1,877), hip-huggers (pants) (107), cargo (pants) (69), culottes (184), capri (pants) (186), harem (pants) (56), sailor (pants) (308), jodhpur (85), peg (pants) (280), camo (pants) (25), track (pants) (34), crop (pants) (358)

shorts (50 to 61): short (shorts) (1,640), booty (shorts) (20), bermuda (shorts) (205), cargo (shorts) (25), trunks (45), boardshorts (20), skort (5), roll-up (shorts) (208), tie-up (shorts) (73), culotte (shorts) (52), lounge (shorts) (169), bloomers (5)

skirts (62 to 78): tutu (skirt) (62), kilt (13), wrap (skirt) (43), skater (skirt) (373), cargo (skirt) (9), hobble (skirt) (341), sheath (skirt) (1,766), ball gown (skirt) (128), gypsy (skirt) (75), rah-rah (skirt) (178), prairie (skirt) (41), flamenco (skirt) (2), accordion (skirt) (97), sarong (skirt) (12), tulip (skirt) (34), dirndl (skirt) (464), godet (skirt) (21)

coats (79 to 94): blanket (coat) (471), parka (135), trench (coat) (205), pea (coat) (242), shearling (coat) (57), teddy bear (coat) (183), puffer (coat) (71), duster (coat) (74), raincoat (13), kimono (71), robe (28), dress (coat ) (40), duffle (coat) (37), wrap (coat) (150), military (coat) (77), swing (coat) (36)

dresses (95 to 113): halter (dress) (622), wrap (dress) (142), chemise (dress) (56), slip (dress) (503), cheongsams (15), jumper (dress) (312), shift (dress) (1,574), sheath (dress) (2,127), shirt (dress) (535), sundress (232), kaftan (126), bodycon (dress) (1,193), nightgown (71), gown (5,349), sweater (dress) (415), tea (dress) (67), blouson (dress) (189), tunic (dress) (939), skater (dress) (1,301)

collars (161 to 173): asymmetric (collar) (44), regular (collar) (1,488), shirt (collar) (5,144), polo (collar) (182), chelsea (collar) (39), banded (collar) (785), mandarin (collar) (204), peter pan (collar) (223), bow (collar) (97), stand-away (collar) (445), jabot (collar) (8), sailor (collar) (17), oversized (collar) (251)

lapels (174 to 178): notched (lapel) (2,681), peak (lapel) (724), shawl (lapel) (720), napoleon (lapel) (804), oversized (lapel) (463)

sleeves (204 to 216): set-in sleeve (39,850), dropped-shoulder sleeve (3,229), raglan (sleeve) (1,923), cap (sleeve) (2,841), tulip (sleeve) (248), puff (sleeve) (1,004), bell (sleeve) (613), circular flounce (sleeve) (484), poet (sleeve) (359), dolman (sleeve), batwing (sleeve) (1,015), bishop (sleeve) (575), leg of mutton (sleeve) (336), kimono (sleeve) (624)

pockets (217 to 224): cargo (pocket) (239), patch (pocket) (5,195), welt (pocket) (5,516), kangaroo (pocket) (558), seam (pocket) (850), slash (pocket) (4,425), curved (pocket) (5,191), flap (pocket) (5,397)

The other supercategories:

silhouette (114 to 138): asymmetrical (2,277), symmetrical (62,059), peplum (226), circle (1,508), flare (1,202), fit and flare (3,468), trumpet (792), mermaid (687), balloon (174), bell (969), bell bottom (45), bootcut (273), peg (944), pencil (3,671), straight (7,037), a-line (4,212), tent (468), baggy (84), wide leg (623), high low (681), curved (fit) (123), tight (fit) (13,910), regular (fit) (25,299), loose (fit) (5,208), oversized (689)

waistline (139 to 145): empire waistline (415), dropped waistline (963), high waist (11,836), normal waist (25,619), low waist (3,739), basque (wasitline) (150) [sic], no waistline (19,466)

length (146 to 160): above-the-hip (length) (17,950), hip (length) (10,253), micro (length) (3,294), mini (length) (9,881), above-the-knee (length) (4,237), knee (length) (2,728), below the knee (length) (1,558), midi (2,337), maxi (length) (9,632), floor (length) (5,457), sleeveless (315), short (length) (13,446), elbow-length (3,265), three quarter (length) (6,311), wrist-length (34,949)

neckline type (179 to 203): collarless (895), asymmetric (neckline) (952), crew (neck) (821), round (neck) (6,005), v-neck (3,212), surplice (neck) (475), oval (neck) (3,233), u-neck (1,042), sweetheart (neckline) (1,800), queen anne (neck) (341), boat (neck) (1,853), scoop (neck) (2,910), square (neckline) (708), plunging (neckline) (995), keyhole (neck) (122), halter (neck) (637), crossover (neck) (104), choker (neck) (117), high (neck) (816), turtle (neck) (681), cowl (neck) (236), straight across (neck) (2,504), illusion (neck) (256), off-the-shoulder (604), one shoulder (706)

opening type (225 to 234): single breasted (12,406), double breasted (663), lace up (365), wrapping (994), zip-up (17,352), fly (opening) (9,327), chained (opening) (19), buckled (opening) (95), toggled (opening) (62), no opening (4,592)

non-textile material type (281 to 295, 284 unused): plastic (3,162), rubber (197), metal (1,153), feather (45), gem (820), bone (2), ivory (1), fur (759), wood (5), no non-textile material (67,632)

leather (290 to 293): suede (88), shearling (76), crocodile (25), snakeskin (16)

textile finishing, manufacturing techniques (296 to 316): burnout (485), distressed (889), washed (4,041), embossed (89), frayed (521), printed (8,133), ruched (1,394), quilted (247), pleat (2,418), gathering (4,932), smocking (159), tiered (561), cutout (777), slit (1,003), perforated (185), lining (10,318), applique(a) (2,222), bead(a) (2,048), rivet(a) (810), sequin(a) (547), no special manufacturing technique (39,484)

textile pattern (317 to 332, 339, 340): plain (pattern) (60,016), abstract (1,559), cartoon (916), letters, numbers (1,683), camouflage (154), check (2,329), dot (1,103), fair isle (365), floral (3,704), geometric (1,298), paisley (322), stripe (3,076), houndstooth (pattern) (103), herringbone (pattern) (82), chevron (195), argyle (116), toile de jouy (367), plant (438)

animal (333 to 338): leopard (217), snakeskin (pattern) (104), cheetah (140), peacock (31), zebra (75), giraffe (44)

Three things about these lists shape the converter, over and above what
the 2019 sample already showed.

The non-textile materials are on garments, not accessories: `plastic` is
on 1,454 training dresses and `metal` on 574 jackets. They mean buttons,
rivets, sequins and trim, so "what is the dress made of" is the wrong
question; the converter asks what non-fabric material is on the garment.
With the textile family gone there is no material label at all for a plain
cotton dress except the absence label.

Each of `waistline`, `opening type`, `non-textile material type` and
`textile finishing` has an explicit "nothing here" label; for material it
is 92% of all labels and for finishing nearly half. These are never asked
about directly but they make a garment a safe source of negatives.

The `silhouette` group holds three unrelated things: symmetry (two labels,
`symmetrical` on 62,059 garments), fit (the four `(fit)` labels plus
`oversized` and `baggy`) and the shape names. A garment typically carries
one of each, so the converter splits them into three groups.

Names with a parenthesis carry the noun they qualify, `crew (neck)`, `knee
(length)`, `tight (fit)`; the `(a)` on `applique(a)` and its three
neighbours marks the finishing attribute as distinct from the decoration
category of the same name. Names with commas are merged synonyms, `dolman
(sleeve), batwing (sleeve)`, except `letters, numbers`, which is one label.
`basque (wasitline)` and `dress (coat )` are typos in the release. The
converter keeps the raw name in `meta` and uses a cleaned form in the text.

## License

From `data_license.html` in the `fashionpedia/home` repo: annotations,
ontology and website are CC BY 4.0; the software is BSD; the images are not
owned by Fashionpedia and come under the terms of Flickr, Unsplash, Burst,
Freestocks, Kaboompics and Pexels, with the user taking responsibility.

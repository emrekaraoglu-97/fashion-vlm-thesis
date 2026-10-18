# Building Vision-Language Models on Solid Foundations with Masked Distillation (SF-CLIP)

Sepehr Sameni (University of Bern, work partly done at Adobe Research), Kushal Kafle, Hao Tan, Simon Jenni (Adobe Research). CVPR 2024, pages 14216 to 14226.

PDF not downloaded: curl to openaccess.thecvf.com is blocked by the proxy. Read through WebFetch on the CVF open-access PDF URL on 2026-10-18. I did not find an arxiv version.

## The problem

CLIP-style models trained only with a contrastive loss on noisy alt-text end up with "bag of words" text representations and weak local image features. They are bad at dense tasks like segmentation, bad at compositional distinctions (which object has which attribute), and bad in any language other than English. Fixing this with extra self-supervised losses (SLIP, MaskCLIP) roughly doubles training cost.

## The method

Keep the standard contrastive loss and add masked feature distillation from frozen single-modality teachers. The student image encoder is trained to reconstruct the per-token features of a frozen vision teacher (SAM-H/16 and DINOv2-L/14) for masked and unmasked tokens, through a learned linear projection. The student text encoder does the same against a frozen multilingual LLM (XGLM-1.7B). The text encoder also does not learn its own word embeddings; it projects the frozen teacher's embeddings, which is how it inherits multilinguality from an English-dominated training set. To keep cost down, the distillation losses run on a random subset of each batch only. The two distillation weights are both set to 1. Training is a ViT-B/16 on YFCC15M for 25 epochs at batch size 4096, plus a CC12M variant (LaSF-CLIP) on top of LaCLIP's rewritten captions.

## What they showed

On the 20-dataset ImageNet-in-the-Wild zero-shot average, SF-CLIP gets 42.1 against 34.0 for plain CLIP, 37.8 for SLIP and 40.1 for MaskCLIP, all trained on YFCC15M. ImageNet zero-shot is 45.2 against 44.5 for MaskCLIP. On CC12M, LaSF-CLIP reaches 53.6 zero-shot ImageNet against 48.4 for LaCLIP. Retrieval on Flickr30K and COCO is about level with MaskCLIP on YFCC15M and well ahead of LaCLIP on CC12M (Flickr30K image-to-text R@1 71.8 vs 63.9). The dense results are where the gap is largest: zero-shot segmentation mIoU 25.9 on Pascal-Context against 13.5 for CLIP, and linear segmentation on VOC 69.4 against 32.4. On SugarCREPE (compositionality) SF-CLIP gets 71.2 against 68.9 for CLIP on YFCC15M, though on CC12M plain CLIP is slightly ahead. Multilingual retrieval on XTD10 goes from near zero for CLIP to usable (Spanish R@5 48.7 vs 23.3, Russian 32.5 vs 1.1). Training time is 1.2 times plain CLIP with batch subsampling, compared with 1.75 for MaskCLIP and 2.67 for SLIP. The ablations say the text teacher and inherited embeddings are what give multilinguality, the image teacher helps everything, and text masking helps consistently while image masking is mixed on ViT-B.

## Why it matters here

Loosely relevant. It is a paper about pretraining the encoder, and I will not be pretraining anything. What it is useful for is the diagnosis. The "bag of words" and weak-fine-detail problems in CLIP-style encoders are exactly what a fashion model runs into when it has to tell a crew neck from a V-neck or say which item in an outfit is the striped one. If the fashion VQA results show those failures, this paper (and the SugarCREPE benchmark it uses) gives me a way to describe them. It also backs the general point that frozen strong teachers can be reused rather than retrained, which is the same spirit as keeping the Qwen2.5-VL vision tower frozen under LoRA.

Cite this for: the limitations of contrastive-only CLIP training (compositionality, local features, non-English text), and the idea of distilling from frozen unimodal foundation models into a VLM at low extra cost.

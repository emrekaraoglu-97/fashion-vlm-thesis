# sizefit_test

12 rows drawn at random (seed 0) from the 600 rows that every model has answered. Models: base, base_hint, seed0.

## Row 41

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Ondra Studio boxy tee
> Sizes: letter sizes. Measurements in cm.
> Size | Chest | Waist
> XS | 80-85 | 64-69
> S | 86-91 | 70-75
> M | 92-97 | 76-81
> L | 98-104 | 82-88
> XL | 105-111 | 89-95
> XXL | 112-118 | 96-102
> Fit note: relaxed fit, size down if you want a fitted look.
> 
> Customer: I'm normally an XXL in tops. Which size should I go for?

**reference**

> XXL is the right choice. Your usual XXL appears on this chart unchanged, and the cut is relaxed, so only go below the XXL if you want it fitted.

**base**

> Based on your normal XXL size in tops, you might consider going with an XXL for the Ondra Studio boxy tee. However, since this is a relaxed fit, you may want to opt for a slightly smaller size if you prefer a more fitted look. Would you like to provide your chest and waist measurements so we can determine the exact size that would be most comfortable for you?

**base_hint**

> Go with the XL.

**seed0**

> I'd recommend the XXL. The chart lists XXL as is, and the fit is relaxed by design, so size down only for a fitted look.

## Row 223

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Quill & Harrow dress shirt
> Sizes: chest in cm. Measurements in cm.
> Size | Chest | Waist
> 96 | 94-97 | 82-85
> 100 | 98-101 | 86-89
> 104 | 102-105 | 90-93
> 108 | 106-109 | 94-97
> 112 | 110-114 | 98-102
> 116 | 115-119 | 103-107
> 120 | 120-124 | 108-112
> Fit note: runs large, we recommend sizing down.
> 
> Customer: I'm 5'9 tall. I normally wear a 120. Can you tell me what size to get?

**reference**

> Size 116 is the right choice. Size 120 is right there on the chart, but the chart says it runs large, which means the size 116 rather than the size 120.

**base**

> Based on your height of 5'9" and the provided size chart, you typically wear a size 120. However, considering the fit note that recommends sizing down, it's likely that you would need to go down one size. Therefore, I would recommend trying a size 116, which is the next smaller size in the chart. Please provide your measurements so we can ensure the perfect fit.

**base_hint**

> Go with the L. Please provide your waist measurement so we can confirm if it fits well.

**seed0**

> I'd recommend the size 116. The chart lists size 120 as is, but the fit note says this style runs large, so go one size down to the size 116.

## Row 265

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Wrenfield blazer
> Sizes: UK numeric. Measurements in cm.
> Size | Bust | Waist | Hips | US equivalent
> 6 | 80-83 | 62-65 | 86-89 | 2
> 8 | 84-87 | 66-69 | 90-93 | 4
> 10 | 88-91 | 70-73 | 94-97 | 6
> 12 | 92-96 | 74-78 | 98-102 | 8
> 14 | 97-101 | 79-83 | 103-107 | 10
> 16 | 102-107 | 84-89 | 108-113 | 12
> 18 | 108-113 | 90-95 | 114-119 | 14
> Fit note: runs large, we recommend sizing down.
> 
> Customer: Bust: 106 cm. For reference I'm 156 cm. What size do you think I need?

**reference**

> Go with the UK 14. On the chart, UK 16 covers bust 102-107 cm, which matches your 106 cm, but because it runs large the UK 16 would be loose, so take the UK 14.

**base**

> Based on your bust measurement of 106 cm, which is approximately 42 inches, and considering the fit note that recommends sizing down, I would suggest starting with size 10. However, since the fit note indicates that it runs large, you might want to consider sizing down to size 8 or even 6 if possible. Please provide your waist and hip measurements so we can get a more accurate recommendation.

**base_hint**

> Go with the 14.

**seed0**

> I'd recommend the UK 14. The chart puts a bust of 106 cm in UK 16 (102-107 cm), but because it runs large the UK 16 would be loose, so take the UK 14.

## Row 310

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Wrenfield blazer
> Sizes: UK numeric. Measurements in cm.
> Size | Bust | Waist | Hips | US equivalent
> 6 | 80-83 | 62-65 | 86-89 | 2
> 8 | 84-87 | 66-69 | 90-93 | 4
> 10 | 88-91 | 70-73 | 94-97 | 6
> 12 | 92-96 | 74-78 | 98-102 | 8
> 14 | 97-101 | 79-83 | 103-107 | 10
> 16 | 102-107 | 84-89 | 108-113 | 12
> 18 | 108-113 | 90-95 | 114-119 | 14
> Fit note: runs large, we recommend sizing down.
> 
> Customer: Measurements: bust 85 cm, waist 71 cm. I'm 4'11". Which size is right for me?

**reference**

> UK 8 is the right choice. Your bust (85 cm) matches UK 8 (84-87 cm) while your waist (71 cm) matches UK 10 (70-73 cm), which puts you between sizes; the chart says it runs large, so go down to the UK 8.

**base**

> Based on your measurements of 85 cm bust and 71 cm waist, which is approximately 28.5 inches and 28 inches respectively, and considering the fit note that recommends sizing down, I would suggest starting with size 8. This size has a bust range of 84-87 cm (33.1-34.2 inches) and a waist range of 66-69 cm (25.9-27.2 inches), which fits your measurements well. However, since the fit note suggests sizing down, you might want to consider trying a size 6 next time you visit the store.

**base_hint**

> Go with the 10.

**seed0**

> I'd recommend the UK 8. Your bust (85 cm) matches UK 8 (84-87 cm) but your waist (71 cm) matches UK 10 (70-73 cm), so you are between sizes, and since the style runs large the smaller UK 8 is the one to take.

## Row 366

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Ondra Studio boxy tee
> Sizes: letter sizes. Measurements in cm.
> Size | Chest | Waist
> XS | 80-85 | 64-69
> S | 86-91 | 70-75
> M | 92-97 | 76-81
> L | 98-104 | 82-88
> XL | 105-111 | 89-95
> XXL | 112-118 | 96-102
> Fit note: relaxed fit, size down if you want a fitted look.
> 
> Customer: My measurements are chest 91 cm and waist 71 cm. I'd like it to fit close to the body rather than loose. Which size would you recommend?

**reference**

> Go with the XS. On the chart, S covers chest 86-91 and waist 70-75 cm, which matches your 91 and 71 cm, but since the fit is relaxed and you want it fitted, the chart's advice is to go down to the XS.

**base**

> Based on your measurements of 91 cm chest and 71 cm waist, I would recommend the S size. This will provide a closer fit to your body while still maintaining the relaxed fit typical of the Ondra Studio boxy tee. If you prefer a more fitted look, you might consider going up to the M size. Please let me know if you need any further assistance!

**base_hint**

> Go with the S.

**seed0**

> I'd recommend the S. Your chest (91 cm) matches S (86-91 cm) but your waist (71 cm) matches M (76-81 cm), so you are between sizes, and since the fit is relaxed the smaller size will give you the closer fit you want.

## Row 394

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Quill & Harrow dress shirt
> Sizes: chest in cm. Measurements in cm.
> Size | Chest | Waist
> 96 | 94-97 | 82-85
> 100 | 98-101 | 86-89
> 104 | 102-105 | 90-93
> 108 | 106-109 | 94-97
> 112 | 110-114 | 98-102
> 116 | 115-119 | 103-107
> 120 | 120-124 | 108-112
> Fit note: runs large, we recommend sizing down.
> 
> Customer: My usual shirt size is 96. Which size is right for me?

**reference**

> This one is not a good fit in any size the chart offers. Your usual size puts you at size 96, but the chart says this style runs large and size 96 is the smallest size listed, so there is nothing to size down to.

**base**

> Based on your usual shirt size of 96, I would recommend going down to size 94-97. However, since the fit note suggests that the shirts run large, it might be best to go even smaller than recommended. Could you please provide your waist measurement so we can ensure the perfect fit?

**base_hint**

> Go with the S. Please provide your waist measurement so we can confirm if it fits well.

**seed0**

> I'd recommend the size 96. The chart lists size 96 as is, and the fit note says it runs large, so go one size down to the size 96.

## Row 414

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Quill & Harrow dress shirt
> Sizes: chest in cm. Measurements in cm.
> Size | Chest | Waist
> 96 | 94-97 | 82-85
> 100 | 98-101 | 86-89
> 104 | 102-105 | 90-93
> 108 | 106-109 | 94-97
> 112 | 110-114 | 98-102
> 116 | 115-119 | 103-107
> 120 | 120-124 | 108-112
> Fit note: runs large, we recommend sizing down.
> 
> Customer: What size do you think I need?

**reference**

> Could you tell me your usual size in chest sizes in cm, or your chest and waist in cm? Then I can check it against the chart.

**base**

> Based on the provided size chart and fit note, it seems that you might be looking for a dress shirt that fits comfortably but is slightly larger than your usual size. Given the fit note recommending to size down, let's consider the following:
> 
> - If you typically wear a size 100 (Chest: 98-101 cm, Waist: 86-89 cm), you might want to go with a size 96 (Chest: 94-97 cm, Waist: 82-85 cm) or even a size 98 (Chest: 98-101 cm, Waist: 86-89 cm).
> 
> To ensure the best fit, please provide your actual measurements so we can confirm the exact size needed.

**base_hint**

> Based on the provided information, it seems like the customer is looking for a dress shirt that fits comfortably but may be a bit loose. Given the fit note recommending to size down, let's start by considering the closest sizes available in the chart:
> 
> - **Size 100**: Chest 98-101 cm, Waist 86-89 cm
> - **Size 104**: Chest 102-105 cm, Waist 90-93 cm
> 
> Since the customer's measurements are not provided, we cannot determine if these sizes will fit perfectly. However, based on the fit note, it would be prudent to suggest a size that is slightly smaller than the recommended size in the chart. Therefore, I would recommend going with the **Size 100** as it is the closest size available and aligns with the recommendation to size down. 
> 
> Please provide your chest and waist measurements so we can confirm if this size fits well or if a different size might be more suitable.

**seed0**

> Could you tell me your usual size in chest sizes in cm, or your chest and waist in cm? Then I can check it against the chart.

## Row 430

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Quill & Harrow dress shirt
> Sizes: chest in cm. Measurements in cm.
> Size | Chest | Waist
> 96 | 94-97 | 82-85
> 100 | 98-101 | 86-89
> 104 | 102-105 | 90-93
> 108 | 106-109 | 94-97
> 112 | 110-114 | 98-102
> 116 | 115-119 | 103-107
> 120 | 120-124 | 108-112
> Fit note: runs large, we recommend sizing down.
> 
> Customer: My usual shirt size is 108. What size should I order?

**reference**

> Go with the size 104. The chart lists size 108 as is, but the chart says it runs large, which means the size 104 rather than the size 108.

**base**

> Based on your usual shirt size of 108, which corresponds to a chest measurement of 106-109 cm, we recommend ordering a size that is one size smaller than your usual size. Therefore, you should order a size 104, which will have a chest measurement of 102-105 cm. This size is recommended because it fits within the range of 106-109 cm, but considering the fit note, we suggest going down by one size.

**base_hint**

> Go with the S. Please provide your chest and waist measurements.

**seed0**

> I'd recommend the size 106. The chart lists size 108 as is, but the fit note says this style runs large, so go one size down to the size 106.

## Row 488

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Marlo Quince shirt dress
> Sizes: UK numeric. Measurements in cm.
> Size | Bust | Waist | Hips | EU equivalent
> 6 | 78-81 | 60-63 | 84-87 | 34
> 8 | 82-85 | 64-67 | 88-91 | 36
> 10 | 86-89 | 68-71 | 92-95 | 38
> 12 | 90-94 | 72-76 | 96-100 | 40
> 14 | 95-99 | 77-81 | 101-105 | 42
> 16 | 100-105 | 82-87 | 106-111 | 44
> 18 | 106-111 | 88-93 | 112-117 | 46
> Fit note: runs true to size.
> 
> Customer: I wear a UK 8 or a UK 10 in most dresses. Bra size 30B. What size do you think I need?

**reference**

> I'd recommend the UK 10. Both UK 8 and UK 10 are on the chart, next to each other, so you are between sizes, and with nothing on the chart saying otherwise I'd take the UK 10.

**base**

> Based on your measurements and the fit note that the dress runs true to size, I would recommend the UK 8 Marlo Quince shirt dress. This size fits within your usual range and should be comfortable. If you have any specific measurements that you'd like to check, please provide them so we can ensure it's the perfect fit.

**base_hint**

> Go with the 8. Please provide your bust, waist, and hips measurements so we can confirm if this is the right size for you.

**seed0**

> UK 10 is the right choice. The chart has your UK 8 and UK 10 as neighbouring sizes, so you are between sizes, and with nothing on the chart saying otherwise I'd take the UK 10.

## Row 497

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Marlo Quince shirt dress
> Sizes: UK numeric. Measurements in cm.
> Size | Bust | Waist | Hips | EU equivalent
> 6 | 78-81 | 60-63 | 84-87 | 34
> 8 | 82-85 | 64-67 | 88-91 | 36
> 10 | 86-89 | 68-71 | 92-95 | 38
> 12 | 90-94 | 72-76 | 96-100 | 40
> 14 | 95-99 | 77-81 | 101-105 | 42
> 16 | 100-105 | 82-87 | 106-111 | 44
> 18 | 106-111 | 88-93 | 112-117 | 46
> Fit note: runs true to size.
> 
> Customer: I'm normally a UK 22. Which size is right for me?

**reference**

> This one is not a good fit in any size the chart offers. The largest size listed is UK 18, which is below your usual UK 22.

**base**

> Based on your usual size of UK 22, which corresponds to a size 18 in the Marlo Quince shirt dress, I would recommend size 18. However, if you have any specific measurements that can help us determine the exact fit, please provide them so we can ensure the best possible fit.

**base_hint**

> Go with the 18.

**seed0**

> This one is not a good fit in any size the chart offers. The largest size listed is UK 18, which is below your usual UK 22.

## Row 523

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Oriel Atelier evening gown
> Sizes: EU numeric. Measurements in cm.
> Size | Bust | Waist | Hips | UK equivalent
> 34 | 80-83 | 60-63 | 86-89 | 6
> 36 | 84-87 | 64-67 | 90-93 | 8
> 38 | 88-91 | 68-71 | 94-97 | 10
> 40 | 92-95 | 72-75 | 98-101 | 12
> 42 | 96-100 | 76-80 | 102-106 | 14
> 44 | 101-105 | 81-85 | 107-111 | 16
> 46 | 106-110 | 86-90 | 112-116 | 18
> Fit note: runs small, we recommend sizing up.
> 
> Customer: My waist is 60 cm and my hips are 88 cm. What size do you think I need?

**reference**

> EU 36 is the right choice. The chart puts a waist of 60 cm and hips of 88 cm in EU 34 (60-63 and 86-89 cm), but because it runs small the EU 34 would be tight, so take the EU 36.

**base**

> Based on your measurements of 60 cm waist and 88 cm hips, it seems like you're looking for a size that fits comfortably but might be a bit snug. Given the fit note that recommends sizing up, I would suggest trying a size 38. This size has a bust of 88-91 cm, waist of 68-71 cm, and hips of 94-97 cm, which should provide a good fit without being too tight. If you find this size too snug, you can always go up to size 40 or 42.

**base_hint**

> Go with the 38.

**seed0**

> I'd recommend the EU 36. Your waist (60 cm) matches EU 34 (60-63 cm) but your hips (88 cm) match EU 36 (90-93 cm), so you are between sizes, and since the style runs small the larger EU 36 is the one.

## Row 597

**system**

> You are the sizing assistant for an online clothing shop. Recommend a size using only the size chart and fit note you are given, and ask for measurements when they are not enough to decide.

**user**

> Size chart for Oriel Atelier evening gown
> Sizes: EU numeric. Measurements in cm.
> Size | Bust | Waist | Hips | UK equivalent
> 34 | 80-83 | 60-63 | 86-89 | 6
> 36 | 84-87 | 64-67 | 90-93 | 8
> 38 | 88-91 | 68-71 | 94-97 | 10
> 40 | 92-95 | 72-75 | 98-101 | 12
> 42 | 96-100 | 76-80 | 102-106 | 14
> 44 | 101-105 | 81-85 | 107-111 | 16
> 46 | 106-110 | 86-90 | 112-116 | 18
> Fit note: runs small, we recommend sizing up.
> 
> Customer: Measurements: bust 107 cm, waist 87 cm, hips 112 cm. I'm 151 cm tall. Which size is right for me?

**reference**

> I would not recommend this item in any of the listed sizes. Your measurements put you at EU 46, and since the chart says it runs small you would need one size up, which this chart does not have.

**base**

> Based on your measurements of 107 cm bust, 87 cm waist, and 112 cm hips, and considering the fit note that recommends sizing up, I would suggest trying the size 44. This size fits within your measurements and aligns with the recommendation to size up. Please try it on to ensure it fits well.

**base_hint**

> Go with the 44.

**seed0**

> I'd recommend the EU 46. Your bust (107 cm) matches EU 46 (106-110 cm) while your waist (87 cm) and hips (112 cm) match EU 46 (waist 86-90 and hips 112-116 cm), so you are between sizes, and since the style runs small the larger EU 46 is the one.

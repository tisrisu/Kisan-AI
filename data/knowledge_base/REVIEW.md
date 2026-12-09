# Knowledge base review

Nothing in `medications.json` goes to farmers until a plant pathologist (KVK or state agricultural university) has checked it and signed below. Every entry has `verified: false` until then.

## Sources used

| Key | Document | Link |
|-----|----------|------|
| Rice IPM | NCIPM, DPPQS and NIPHM, Integrated Pest Management Package for Rice, 2014. Disease table on PDF page 27 (printed page 18). | https://www.niphm.gov.in/IPMPackages/Rice.pdf |
| Wheat IPM | NIPHM, AESA based IPM - Wheat. Rust row on PDF page 29. No year in the extracted text. | https://www.niphm.gov.in/IPMPackages/Wheat.pdf |
| Potato IPM | NIPHM, AESA based IPM - Potato, 2014. Early blight on PDF page 29 (printed 17), late blight continues on PDF page 30 (printed 18). | https://www.niphm.gov.in/IPMPackages/Potato.pdf |
| TNAU brown spot | TNAU Agritech Portal, rice brown spot management | https://agritech.tnau.ac.in/crop_protection/rice_diseases/another%20methods_rice_2.html |
| TNAU tungro | TNAU Agritech Portal, rice tungro management | https://agritech.tnau.ac.in/crop_protection/rice_diseases/another%20methods_rice_4.html |

The rice IPM package has no entry for brown spot or tungro, so those two come from TNAU. TNAU is a state university page, not a national package. The reviewer should confirm they are fine for the target states.

Doses are copied as written in the source. They have not been converted to per-litre amounts. A farmer with a 15-litre knapsack sprayer needs a per-tank figure; that conversion should be done or approved by the reviewer, not guessed.

## Questions for the reviewer

Each of these is also in the entry's `review_note` field.

1. **Validamycin 3% L (sheath blight).** The rice package prints the dose as 2000 g/ha, 2000 ml/ha and 200 g/ha at different stages. The file uses 2000 ml/ha. Which is right?
2. **Mancozeb (brown spot).** TNAU gives "Mancozeb 500 g" for the main field with no formulation and no area. Per acre or per ha, and which formulation?
3. **Late blight (potato).** In the potato package the late blight fungicide list runs onto PDF page 30, where the layout puts it next to the labels for leaf curl, spider mites and leaf miner. The products (cymoxanil, dimethomorph, metalaxyl) are late blight fungicides, so the file treats them as late blight. Please confirm.
4. **Metalaxyl-M 4% + Mancozeb 64% WP.** The source prints "@ 025% 1 Kg/ acre". The file uses 1 kg per acre.
5. **Spray intervals for wheat rusts and early blight mancozeb.** The sources do not give one. Should the app show an interval?

## Left out on purpose

- **Bacterial leaf blight: no chemical entry.** Both sources recommend streptomycin sulphate 9% + tetracycline hydrochloride 1% SP at 100-150 ppm. A 2021 draft order from the Ministry of Agriculture proposed a full ban on these antibiotics in agriculture from 1 January 2024. I did not find the final gazette notification, so the ban's final status is unconfirmed. Until the reviewer or CIB&RC confirms either way, this disease has no entry in `medications.json`. The non-chemical advice from both sources (reduce nitrogen and apply it in more split doses, avoid clipping seedling tips, avoid flooding, remove weed hosts) goes in with the cultural-practices task in PLAN.md. There is no field for it in `diseases.json` yet.
- **Tungro: carbofuran 3G and phorate 10G.** TNAU lists them for nursery and early field use. Both are highly hazardous granules and their registration status for rice should be checked before adding.
- **Brown spot: edifenphos.** Listed by TNAU and by the rice package (for blast at flowering). Check current registration before adding.
- **Wheat rusts: zineb and mancozeb at "6-8 Kg in 300 l of water/acre".** That rate is about ten times the usual mancozeb rate and looks like a typo in the source. Left out until confirmed.
- **Thiophanate methyl (wheat rusts), and the remaining potato fungicides** (captan, copper oxychloride, propineb, zineb, hexaconazole, fenamidone, famoxadone, mandipropamid, cyazofamid, azoxystrobin and others). Left out to keep the list short. Two to four options per disease is enough for the app.

## Not checked yet

- **CIB&RC major-uses list.** No entry has been checked against the CIB&RC major-uses list for its crop and disease. PLAN.md requires that check.
- **Translations.** The Hindi, Telugu and Tamil fields are transliterated product names. A native speaker should check them.

## Prevention tips

The `prevention` lists in `diseases.json` cover cultural practices and resistant varieties for all 12 classes. They follow the cultural-control advice in the IPM packages and TNAU Agritech pages listed above, but were written in plain language for farmers and are not quoted line by line, so they have no page references. The reviewer should read every line. Points to confirm:

- No variety names are given; the tips send farmers to the local KVK instead. The reviewer may want to name resistant varieties per zone.
- Late blight: the 10 to 15 day gap between haulm cutting and digging.
- Yellow rust: the December to February scouting window fits the northern plains and hills; check it for other zones.

## Sign-off

| Reviewer | Institution | Date | Entries changed |
|----------|-------------|------|-----------------|
|          |             |      |                 |

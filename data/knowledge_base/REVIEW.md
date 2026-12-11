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
| CIB&RC fungicides | CIB&RC, Major uses of pesticides: fungicides, as on 30.09.2026 | https://ppqs.gov.in/sites/default/files/Fungicide%20MUP%20%20as%20on%2030.09.2026.pdf |
| CIB&RC insecticides | CIB&RC, Major uses of pesticides: insecticides, as on 30.09.2026 | https://ppqs.gov.in/sites/default/files/MUP%20%28insecticide%29%20%2030.09.2026.pdf |

The rice IPM package has no entry for brown spot or tungro, so those two come from TNAU. TNAU is a state university page, not a national package. The reviewer should confirm they are fine for the target states.

Doses are copied as written in the source. They have not been converted to per-litre amounts. A farmer with a 15-litre knapsack sprayer needs a per-tank figure; that conversion should be done or approved by the reviewer, not guessed.

## Questions for the reviewer

Each of these is also in the entry's `review_note` field.

1. **Validamycin 3% L (sheath blight).** The rice package prints the dose as 2000 g/ha, 2000 ml/ha and 200 g/ha at different stages. CIB&RC lists 2000 per ha in 750 l of water, so the file keeps 2000 ml/ha. Please confirm the unit.
2. **Brown spot has no chemical entry now.** TNAU's "Mancozeb 500 g" is not a CIB&RC use: Mancozeb 75% WP is registered on paddy for blast only. Registered brown spot products include Mancozeb 50% + Thiophanate methyl 25% WG (1500 g/ha), Metiram 70% WG (1500-2000 g/ha) and Edifenphos 50% EC (500-600 ml/ha). Which, if any, should be added?
3. **Late blight (potato).** In the potato package the late blight fungicide list runs onto PDF page 30, beside the labels for leaf curl, spider mites and leaf miner. CIB&RC registers all four products (mancozeb, cymoxanil + mancozeb, metalaxyl-M + mancozeb, dimethomorph) for potato late blight, which supports the reading. Please confirm.
4. **Cymoxanil 8% + Mancozeb 64% WP.** The source gives 600-800 g/acre. The CIB&RC label is 1500 g/ha, about 600 g/acre. Cut the range to 600 g/acre?
5. **Spray intervals.** For chlorothalonil, cymoxanil + mancozeb, metalaxyl-M + mancozeb and dimethomorph, the source's "second spray after N days" equals the CIB&RC waiting period before harvest (14, 10, 24 and 16 days). It may be copied from that column and not be a spray interval. The wheat rust and early blight mancozeb entries give no interval. What should the app show?
6. **Wheat rusts.** Propiconazole 25% EC matches the label dose (500 ml/ha, about 200 ml/acre), but the label water volume is 750 l/ha, about 300 l/acre, not the source's 200 l/acre. Tebuconazole 25% EC from the wheat package is not in the CIB&RC list; the yellow rust entry now uses the registered 25% WG label and brown rust has no tebuconazole entry. Triadimefon 25% WP (1 kg/ha) and Mancozeb 75% WP (1.5-2 kg/ha) are also registered for brown rust if a second option is wanted.
7. **Propiconazole 25% EC (sheath blight).** The rice package gives 750 ml/ha; the file now uses the 500 ml/ha CIB&RC label. Please confirm.

## Left out on purpose

- **Bacterial leaf blight: no chemical entry.** Both sources recommend streptomycin sulphate 9% + tetracycline hydrochloride 1% SP at 100-150 ppm. A 2021 draft order from the Ministry of Agriculture proposed a full ban on these antibiotics in agriculture from 1 January 2024. I did not find the final gazette notification, so the ban's final status is unconfirmed. Until the reviewer or CIB&RC confirms either way, this disease has no entry in `medications.json`. The non-chemical advice from both sources (reduce nitrogen and apply it in more split doses, avoid clipping seedling tips, avoid flooding, remove weed hosts) goes in with the cultural-practices task in PLAN.md. There is no field for it in `diseases.json` yet.
- **Tungro: carbofuran 3G and phorate 10G.** TNAU lists them for nursery and early field use. Both are highly hazardous granules and their registration status for rice should be checked before adding.
- **Brown spot: edifenphos.** Listed by TNAU and by the rice package (for blast at flowering). Check current registration before adding.
- **Wheat rusts: zineb and mancozeb at "6-8 Kg in 300 l of water/acre".** That rate is about ten times the usual mancozeb rate and looks like a typo in the source. Left out until confirmed.
- **Thiophanate methyl (wheat rusts), and the remaining potato fungicides** (captan, copper oxychloride, propineb, zineb, hexaconazole, fenamidone, famoxadone, mandipropamid, cyazofamid, azoxystrobin and others). Left out to keep the list short. Two to four options per disease is enough for the app.

## CIB&RC check

Every entry was checked against the CIB&RC major-uses lists dated 30.09.2026 (fungicides and insecticides, linked above) for its crop and disease. Each entry's `review_note` gives the label dose per ha and the waiting period before harvest. Changes made from the check:

- Removed Mancozeb for rice brown spot (old id 4): not registered for that disease.
- Removed Tebuconazole 25% EC for wheat brown rust (old id 13): no such formulation, and no single-ingredient tebuconazole is registered for brown rust.
- Tebuconazole for wheat yellow rust (id 11) now uses the registered 25% WG label, 750 g/ha.
- Propiconazole for sheath blight (id 7) now uses the label dose, 500 ml/ha.

All other entries match the label dose within the unit conversion (1 acre = 0.405 ha).

## Not checked yet

- **Translations.** The Hindi, Telugu and Tamil fields are transliterated product names. A native speaker should check them.
- **Disease descriptions.** `description_translations` in `diseases.json` (shown on the results page under "What it looks like") were translated without a native speaker. They need the same check.

## Prevention tips

The `prevention` lists in `diseases.json` cover cultural practices and resistant varieties for all 12 classes. They follow the cultural-control advice in the IPM packages and TNAU Agritech pages listed above, but were written in plain language for farmers and are not quoted line by line, so they have no page references. The reviewer should read every line. Points to confirm:

- No variety names are given; the tips send farmers to the local KVK instead. The reviewer may want to name resistant varieties per zone.
- Late blight: the 10 to 15 day gap between haulm cutting and digging.
- Yellow rust: the December to February scouting window fits the northern plains and hills; check it for other zones.

## Sign-off

| Reviewer | Institution | Date | Entries changed |
|----------|-------------|------|-----------------|
|          |             |      |                 |

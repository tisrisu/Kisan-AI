# Test results

Model: `models/base/best_model.pth` (EfficientNet-B0, 224px, 12 classes, image only). The weights are not in the repo. The files here are what `python -m ml.train` and `python -m ml.evaluate` wrote next to it on 10 Dec 2026:

- `eval_test.json`: precision, recall and confusion matrix on the held-out test split.
- `training_history.json`: loss, accuracy and macro F1 per epoch. Best epoch 18 (val accuracy 98.2%, val macro F1 0.977).
- `classes.json`: the class order the checkpoint was trained with.

## Test split, per crop

The test split is 1,838 images from the same datasets as training, split by source photo.

| Crop | Test images | Correct | Accuracy |
|---|---|---|---|
| Rice | 791 | 770 | 97.3% |
| Wheat | 250 | 243 | 97.2% |
| Potato | 797 | 790 | 99.1% |
| All | 1,838 | 1,803 | 98.1% |

Only one image was given a disease from the wrong crop (a wheat yellow rust leaf called rice tungro).

## Per class

| Class | Test images | Recall | Precision |
|---|---|---|---|
| rice_blast | 149 | 98.7% | 94.8% |
| rice_bacterial_leaf_blight | 81 | 93.8% | 92.7% |
| rice_brown_spot | 92 | 91.3% | 96.6% |
| rice_sheath_blight | 134 | 100% | 100% |
| rice_tungro | 149 | 96.6% | 97.3% |
| rice_healthy | 186 | 99.5% | 99.5% |
| wheat_yellow_rust | 68 | 98.5% | 98.5% |
| wheat_brown_rust | 75 | 93.3% | 98.6% |
| wheat_healthy | 107 | 99.1% | 96.4% |
| potato_early_blight | 220 | 98.2% | 99.1% |
| potato_late_blight | 280 | 98.9% | 98.6% |
| potato_healthy | 297 | 100% | 99.7% |

Weakest spots: rice brown spot (5 of 92 called blast), rice bacterial leaf blight, and wheat brown rust (4 of 75 called healthy).

## What these numbers do not show

- Test images come from the same datasets as the training images, so these scores are an upper bound. None of the data is from Indian farmers' phones. The field test set in `docs/PLAN.md` (Phase 2) has not been collected yet, and it decides whether the model ships.
- Potato comes from one dataset (Tanzania). A model trained on one source often drops on photos taken elsewhere.
- Wheat has the least data (about 1,150 training images). Most brown rust (256 of 342) and healthy (339 of 499) images come from the IARI set, and yellow rust comes only from the Holeta and JIC sets. The model may partly be telling the datasets apart instead of the diseases.

## App check, 10 Dec 2026

Run by hand against the local servers, opened through the PC's network address (as a phone on the same Wi-Fi would):

- Crop and district lists load from the API (10 crops, 30 districts).
- A wheat photo sent as HD-2967, Amritsar came back as wheat brown rust with 98% confidence and opened the results page.
- The Hindi switch translates the disease name, treatment and prevention tips.
- "Yes, it was right" saves feedback; the check shows as answered under My checks.
- `/`, `/diagnose`, `/history` and `/about` load. Lint: 0 errors. Backend tests: 12 passed.

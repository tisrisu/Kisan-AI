# KisanAI: review and plan

Written December 2026 after a full read of the repo. Part 1 is the review of the idea and the code. Part 2 is the phased plan to get from here to a working app.

**Status (December 2026): v1 is complete as a local app.** Phases 0 to 5 are done on the Dev side, and a fresh clone runs with `docker compose up --build`. What is left is Owner work (field accuracy, a phone click-through, reviewing feedback, the reviewer sign-off) and Phase 6, the field trial. Part 1 below describes the code as it was before the rebuild.

Owners in Part 2:

- **Owner**: decisions, pushing to the remote, downloading data and checking licences, training runs on your GPU if that is where they happen, field testing, and anything that touches real farmers.
- **Dev**: writing and changing code, scripts, tests and docs, running local checks, committing each step with a plain message, and reporting what passed and what did not.

---

## Decisions (December 2026)

- **v1 crops:** rice, wheat, potato.
- **Audience:** real farmers. Because of that, the medication gate (below) and the field test set are not optional.
- **Training:** on the laptop (RTX 4050, 6 GB). Kaggle is the fallback.
- **Verification:** Dev drafts and cross-checks against official sources. A human expert signs off before launch. You help during testing.

### v1 class list

Leaf photos only. Grain and ear diseases (Karnal bunt, loose smut) can't be diagnosed from a leaf photo, so they are out. Each crop gets its own Healthy class so the crop filter stays clean.

| id | Crop | Class |
|----|------|-------|
| 0 | Rice | Blast |
| 1 | Rice | Bacterial leaf blight |
| 2 | Rice | Brown spot |
| 3 | Rice | Sheath blight |
| 4 | Rice | Tungro |
| 5 | Rice | Healthy |
| 6 | Wheat | Yellow (stripe) rust |
| 7 | Wheat | Brown (leaf) rust |
| 8 | Wheat | Healthy |
| 9 | Potato | Early blight |
| 10 | Potato | Late blight |
| 11 | Potato | Healthy |

Add a class only when there are at least a few hundred field images for it. Wheat powdery mildew and septoria are the next candidates once more data exists.

### Datasets

All of these are CC BY 4.0. That licence allows commercial use, but the source has to be credited in the app's About page. Download everything into `data/raw/<dataset>/` (git-ignored).

**Rice** (all field photos from Bangladesh, which has similar varieties and conditions to eastern India):

- RiceLeafDisease-BD5 (2,545 images: blast, sheath blight, tungro, healthy, narrow brown spot): https://data.mendeley.com/datasets/sjkptpgv79
- RiceLeafBD (1,555 images: bacterial leaf blight, brown spot, tungro, healthy): https://data.mendeley.com/datasets/kx9rx8p2mz
- Rice Leaf Bacterial and Fungal Disease (1,701 originals: covers all of the rice classes above). Use the originals only, not the 5,188 augmented copies: https://data.mendeley.com/datasets/hx6f852hw4

**Wheat** (weakest crop for data):

- John Innes Centre, 999 images (yellow rust, brown rust, septoria, mildew, healthy): https://zenodo.org/records/7573133. The full 19,172-image set is available on request from the author listed on that page. **Owner**: send that request. It is the biggest single improvement available for wheat.
- Wheat Leaf Dataset, Holeta farm, Ethiopia (208 stripe rust, 102 healthy, 97 septoria; field photos): https://data.mendeley.com/datasets/wgd66f8n6h
- IARI leaf rust field images, India (368 rust, 491 control): https://data.mendeley.com/datasets/th422bg4yd
- Wheat_Rust_HLSS, Maharashtra field images (stripe, leaf and stem rust, healthy): https://ieee-dataport.org/documents/wheatrusthlss. This needs an IEEE DataPort subscription. Use it only if you have access.

Checked and not used: the CGIAR/Zindi wheat rust set (876 images, no licence published), WFD2020 (no licence or official download found), and the Kaggle, gts.ai and Roboflow mirrors (licence not traceable to the original authors). Together the usable sets give roughly 2,200 wheat images, against about 5,800 for rice. If the John Innes request fails and wheat accuracy on the field test set stays low, swap wheat for tomato. The fallback tomato source is the Bangladesh field set at https://data.mendeley.com/datasets/bpfd9cns5g/2 (731 images, 6 diseases plus healthy).

**Potato:**

- Irish Potato Imagery Dataset, Tanzania smallholder farms (about 58,700 images: early blight, late blight, healthy; 7.2 GB): https://zenodo.org/records/8286529. Subsample it so potato does not drown out the other two crops.

**Rules for using them:**

- Split by source photo, not by augmented copy. Several of these datasets ship augmented duplicates, and those leak between train and test.
- None of this data is from Indian farmers' phones. The field test set (Phase 2) is what decides whether the model ships.

### How medication data and labels get verified

Entries can be checked against published sources by the dev. That is not the same as an expert signing off, and for farmers it has to be.

1. **Dev** rebuilds `medications.json` for the 12 classes. It uses only these sources:
   - the NCIPM/NIPHM IPM packages (rice: https://www.niphm.gov.in/IPMPackages/Rice.pdf; wheat and potato from the same series);
   - the ICAR crop institutes' packages of practices: IIRR (rice), IIWBR (wheat), CPRI (potato).

   Every entry has `source` and `page` fields. An entry is cut if its chemical is not on the CIB&RC approved list for that crop and that disease. That list is the "major uses" document on ppqs.gov.in.
2. **Dev** adds non-chemical steps (cultural and resistant varieties) from the same packages. These go first in the UI.
3. **Owner** find one reviewer: a plant pathologist at the nearest KVK or state agricultural university. KVKs do this kind of advisory work, and a short emailed spreadsheet is usually enough. Nothing ships to farmers until that review is done and recorded in `data/knowledge_base/REVIEW.md` (who reviewed it, when, and what they changed).
4. **Disease labels:** the dataset labels come from the dataset authors. For the field test set, the same reviewer (or you, using the IPM packages' symptom photos as reference) labels each photo. Dev flags images where the model and the label disagree, for a second look.

### Training setup

The laptop is enough for v1. EfficientNet-B0 or MobileNetV3 at 224px with mixed precision fits in 6 GB at batch size 32-64. Roughly 15k training images should train in about an hour or two.

The installed torch is the CPU build (`2.12.0+cpu`), so it has to be replaced with a CUDA build. Do this in a virtual environment.

**Fallback:** use Kaggle Notebooks rather than Colab. Kaggle gives a free weekly GPU quota, sessions survive longer, and datasets can be attached without re-uploading 7 GB every time. Free Colab disconnects too often for long runs.

---

## Part 1: Review

### 1.1 Where the project actually is

The UI looks finished, but most of it runs on hard-coded data. Under that, the pieces do not connect:

- There is no trained model. `models/base/best_model.pth` does not exist, and there is no training data or data prep script.
- When the model is missing, the stack returns fake answers at three separate layers, and nobody can tell from the outside:
  - `InferenceEngine` runs on random weights and labels the result `fusion_base`.
  - `MLService` returns Rice Blast at 94.2% when anything fails.
  - The frontend shows `DEMO_RESULT` when the API is down.
- The feedback buttons on the results page do nothing (`// In production, this would call the API`). History and dashboard numbers are constants in the page files.
- The fine-tuning loop exists only as separate parts that do not line up. Feedback never becomes training data, Celery is not installed, and `ml/finetune.py` writes full model copies to `models/district_<id>/`. Inference looks for LoRA adapters in `models/lora_adapters/<id>/`.
- Docker Compose points at two Dockerfiles that do not exist.

So the honest starting point is a good-looking prototype with no working core. The plan treats it that way.

### 1.2 Ideation: changes I would make before writing more code

These are suggestions. Please mark each one accept, reject or change, and Part 2 will be adjusted to match.

Owner's answers (December 2026): all accepted, with these notes.

- 3: accepted for v1. Owner idea for later: compare the farmer's symptom text with stored disease descriptions and raise confidence when they agree. Parked until there are verified photos with symptom text to test it on (see Still open).
- 4: smaller backbone accepted (EfficientNet-B0 at 224px, already built).
- 5: the owner cannot collect field photos for now. Use any openly licensed field photos that can be found; until then the threshold rests on the held-out split.

**1. Make the disease list fit data that exists.**
The 38 classes in `diseases.json` are a mix: five rice diseases, cotton, wheat, groundnut and chili diseases, plus some PlantVillage tomato, potato and corn classes. PlantVillage, the obvious public dataset, has no rice, cotton, wheat, chili or groundnut images. The model can only learn classes it has images for.
Suggestion: for v1, pick 3 to 4 crops that have usable public images. Tomato, potato and corn come from PlantVillage. Rice comes from the public rice leaf disease sets. Cut the class list down to those crops. Add more crops only when there is data for them.

**2. Drop the severity head for v1.**
No public dataset has Mild/Moderate/Severe labels, and the training code expects `severity_label` on every record. Training on invented labels gives a confident-looking number with no meaning behind it, and farmers would act on it.
Options:
- (a) remove severity for v1, and show "affected area" later once there are labelled photos;
- (b) estimate it from lesion area with a simple segmentation step;
- (c) hand-label a few hundred images.

I recommend (a) now and (c) once field photos come in.

**3. Start image-only, and use context as a filter rather than model input.**
There is no paired photo + symptom text data. Generating text from the label teaches the model to read the answer out of the text. The mBERT branch also adds about 700 MB and a lot of CPU time per request. The district embedding (30 districts, no per-district images) has nothing to learn from.
Suggestion for v1:
- a plain image classifier;
- the farmer's crop choice used to mask out diseases that do not affect that crop (`affected_crops` is already in the knowledge base);
- season used only to rank close calls;
- symptom text stored with each submission, so it can be used for training later.

The fusion model can come back in a later phase once real paired data exists.

**4. Use a smaller backbone.**
EfficientNet-B4 at 380px is slow on CPU. It also downloads weights at construction time, which happens inside the request path. Something like EfficientNet-B0 or MobileNetV3 at 224px is enough for leaf images and can run on a cheap server or later on-device.

**5. Plan for field photos, not lab photos.**
PlantVillage images are single leaves on plain backgrounds. Models trained only on them usually lose a lot of accuracy on real field photos.
Suggestion:
- mix in a field dataset such as PlantDoc where the classes overlap;
- use heavy augmentation;
- most important, keep a small test set of real photos (even 100 to 200, taken by you or contacts) and judge the model only on that.

**6. Replace the "Unknown" class with a confidence threshold.**
The model cannot learn an "Unknown" class without examples of unknown things. Below a confidence cut-off, the app should say it is not sure and suggest contacting the local KVK. "Healthy" stays a real class.

**7. Treat medication advice as a safety issue.**
`medications.json` covers only 14 of 38 diseases, has no sources, and gives chemical dosages.
Suggestions:
- every entry cites a source, such as ICAR, a state agricultural university package of practices, or the label approved by CIB&RC;
- diseases with no vetted entry show only general advice and a KVK referral;
- the result screen carries a short disclaimer.

This needs you or someone with agronomy background to review the data. It is not a code task.

**8. Per-district LoRA is premature. Make it a later phase.**
Fine-tuning a separate adapter per district needs a steady flow of verified photos per district, and there are none yet.
For v1:
- collect feedback;
- periodically retrain one global model on the verified field data;
- add district adapters only if per-district accuracy clearly differs.

**9. Keep farmer identity simple.**
Done: checks work without an account, keyed by an anonymous device id. Farmers can also make an account with mobile number and a 4-digit PIN (no SMS), and then checks are saved under their name on any phone. The account page shows the profile and a summary of checks. OTP by SMS can come later if PIN resets become a problem. Either way, decide what happens to uploaded photos: how long they are kept, and whether they are used for training. Tell users in plain words.

**10. Cut infra until it is needed.**
SQLite and local disk are fine until there are real users. Drop MinIO and Celery from v1. Retraining can be a script you run by hand. Docker and Postgres come in the deploy phase.

**11. Low-bandwidth use.**
Farmers will often be on slow mobile data. Resize and compress the photo in the browser before upload (about 1024px, JPEG), and keep the results page light. This matters more than animations.

### 1.3 Code issues found

Grouped by area. Each one is mapped to a phase in Part 2.

**Repo hygiene**

- Tracked files that `.gitignore` is meant to exclude:
  - a real user upload in `data/uploads/`;
  - `models/lora_adapters/adapter_model.safetensors`;
  - `test_leaf.jpg`.
- `models/lora_adapters/README.md` is the empty PEFT template.
- The adapter in `models/lora_adapters/` sits at the folder root, so inference never loads it. Inference only looks in `<district_id>/` subfolders.
- README documents a finetune CLI that does not exist, and `GET /history` without the `{farmer_id}` part.

**ML**

- `ml/inference.py`:
  - runs on random weights when there is no checkpoint;
  - `strict=False` hides checkpoint mismatches;
  - calls `PeftModel.from_pretrained` on the shared base model for every district load, which wraps it again each time, so adapters stack and leak between districts.
- `ml/finetune.py`:
  - does a full fine-tune instead of training an adapter;
  - saves to a path inference never reads;
  - the validation split inherits training augmentation from `random_split`;
  - has no CLI.
- `ml/train.py` expects fields (severity, symptom text, district) that no real dataset has.
- The pretrained backbone download happens inside model construction.

**Backend**

- `MLService` returns a fake Rice Blast result on any failure.
- The precautions and prevention tips are the same generic list for every disease; `disease_id` is ignored.
- Inference runs synchronously inside an `async` route, so one request blocks the whole server.
- The upload filename comes from the client and is joined into a path without sanitising.
- On a DB error the route still returns success, with ids of 0.
- District and crop DB ids (1-based) are passed straight in as embedding indices.
- `/feedback` counts every feedback toward the fine-tune threshold, not only verified feedback, and never triggers anything.
- `/history` makes one query per row (N+1).
- There is no endpoint to fetch a diagnosis by id, so a results link cannot be reopened or shared.
- `/health` imports `redis`, which is not installed.
- `main.py` builds an `MLService` in lifespan that nothing uses.
- `DEBUG=True` by default, which turns on SQL echo.
- `.env` and the SQLite path depend on the working directory.
- No migrations.
- `datetime.utcnow` is used throughout; it is deprecated.
- Startup logs use emojis.
- No tests.

**Frontend**

- Feedback buttons are not wired to the API.
- History and dashboard are hard-coded.
- Districts and crops come from demo constants rather than `/districts` and `/crops`.
- Any API error silently routes to the demo result.
- The results page only works straight after a diagnosis, because it reads `sessionStorage` and nothing else.
- The image is uploaded at full size.
- `node_modules` is not installed, so lint has not been run. It may show more.

**Infra**

- The Dockerfiles are missing.
- There is no Celery worker service.
- `./data` is mounted read-only with an uploads volume nested inside it.
- The MinIO variables are defined but the code never reads them.

---

## Part 2: Phased plan

Each phase ends in something that runs and can be checked. Do not start a phase until the previous one's "done when" is true. Tick boxes as you go.

### Phase 0: Decisions and cleanup

Goal: agree on the scope, and get the repo into a clean state.

- [x] **Owner**: go through 1.2 and mark each suggestion accept, reject or change. (Crops, datasets and the training machine are already decided above.)
- [x] **Owner**: email the John Innes Centre for the full wheat set. Done December 2026; waiting for a reply.
- [ ] **Owner**: find the KVK or SAU reviewer. Not available for now; medication entries stay `verified: false` until then.
- [x] **Owner**: set up a Python venv on the laptop with the CUDA build of torch.
- [x] **Dev**: untrack the files listed under repo hygiene (`git rm --cached ...`).
- [x] **Dev**: tidy `.gitignore` and the README so it describes what really runs. Remove the empty adapter README and the stray adapter from the repo (the weights file stays on disk, ignored).
- [x] **Dev**: rewrite `diseases.json` to the 12-class list above. Trim `crops.json` to rice, wheat and potato varieties. Remap `medications.json` to the new ids, with `source: null` and `verified: false` on every entry. Streptomycin for bacterial leaf blight was dropped: antibiotic use on crops is being phased out in India, so confirm with CIB&RC before adding anything back.
- [x] **Dev**: rebuild `medications.json` from the official sources. 19 entries over 8 diseases, each with `source`, `source_pdf_page` (null for the TNAU web pages), `review_note` and `verified: false`. Rice, wheat and potato come from the NIPHM IPM packages. Brown spot and tungro come from TNAU Agritech, because the rice package does not cover them. Tungro has leafhopper control only. Bacterial leaf blight still has no entry, because both sources give streptomycin + tetracycline and the ban status is unconfirmed. Open questions and left-out products are in `data/knowledge_base/REVIEW.md`.
- [x] **Dev**: check every `medications.json` entry against the CIB&RC major-uses list for its crop and disease. Done against the 30.09.2026 lists; two entries removed, two doses changed, details in `data/knowledge_base/REVIEW.md`.
- [x] **Dev**: add a field for non-chemical advice (cultural practices, resistant varieties) to `diseases.json` and fill it from the same sources, starting with bacterial leaf blight. Show it before the chemicals in the results page.
  - Filled as a `prevention` list for all 12 classes, English only. Points for the reviewer are in `REVIEW.md`. Showing it first is Phase 3 work.
- [ ] **Dev**: convert source doses to per-litre or per-15-litre-tank amounts once the reviewer approves the method.

**Done when** the class list is final and the repo has no data or weights tracked by mistake.

### Phase 1: An honest backend

Goal: the API runs, never fakes a result, and has tests.

- [x] **Dev**: remove the fake result paths in `MLService` and `InferenceEngine`.
  - A missing model gives a clear 503.
  - Checkpoints load with `strict=True`.
- [x] **Dev**: run inference in a thread pool. Load the model once at startup and drop the duplicate service.
- [x] **Dev**: sanitise upload filenames. Return a real error when the DB write fails.
- [x] **Dev**: add `GET /diagnoses/{id}`. Fix the history N+1. Remove the redis import from `/health`.
- [x] **Dev**: build precautions and prevention tips per disease from the knowledge base, not a shared generic list.
  - Precautions are spray-safety lines, shown only when the disease has medications.
  - Prevention tips come from a `prevention` list in `diseases.json`, empty until that data is sourced (Phase 0 non-chemical advice).
- [x] **Dev**: config:
  - make the `.env` and SQLite paths independent of the working directory;
  - set `DEBUG` to off by default;
  - replace `datetime.utcnow`.
- [x] **Dev**: add a pytest suite for the routes. It uses a temp SQLite DB and a stub model, so it runs without weights.
  - Run it from `backend/` with `pytest`.
- [x] **Owner**: run the tests locally.

**Done when** `pytest` passes, and with no model present `/diagnose` returns 503 instead of Rice Blast.

### Phase 2: Data and a baseline model

Goal: a real trained model, measured on real photos.

- [x] **Owner**: download the datasets listed under Decisions into `data/raw/` (git-ignored).
- [ ] **Owner**: start collecting the field test set: real photos, one folder per class, labelled by someone who knows the diseases. Deferred for now: until it exists, the threshold is picked on the held-out test split, which comes from the same datasets as training and so gives an optimistic number.
- [x] **Dev**: write `ml/prepare_data.py`. It maps dataset labels to our class ids, makes stratified train/val/test splits, and writes manifest files.
- [x] **Dev**: simplify the model to image-only with a small backbone. Move the pretrained download out of the request path. Keep the fusion code in a separate module for later.
- [x] **Dev**: update `ml/train.py` to the new manifests. Make the val set use eval transforms. Save the class list next to the checkpoint.
- [x] **Dev**: write `ml/evaluate.py`. It reports per-class precision/recall and a confusion matrix, on the held-out split and on the field set separately.
- [x] **Owner**: run training on the laptop GPU (Kaggle if it runs out of memory). Share the eval output.

How to run it:

```
python -m ml.prepare_data     # reads data/raw/ and data/field/, writes data/manifests/
python -m ml.train            # writes models/base/best_model.pth
python -m ml.evaluate         # test split and field set, writes models/base/eval_*.json
```

Notes on what was built:

- Dataset folders go in `data/raw/<name>/`, using the names in `ml/datasets.json`. Field photos go in `data/field/<class slug>/`, with slugs from `ml/classes.py`.
- `prepare_data` stops and lists any folder it cannot map to a class. Add an alias or a skip entry to `ml/datasets.json` and rerun. The IARI wheat set's "control" folder is mapped to wheat healthy: the dataset description says control leaves are the healthy plants grown alongside the rust plots, and its "diseased" folder is leaf (brown) rust.
- The model is EfficientNet-B0 at 224px, image only. The fusion model's training code moved to `ml/fusion_train.py`. The old full fine-tune script and its Celery task were removed in Phase 5; `ml/retrain.py` replaces them.
- The new model has no severity output. The API now returns `severity: null` and the UI hides the meter. Severity can come back once there is labelled data for it.
- Data actually used: potato comes from three of the Hugging Face parquet shards of the Tanzania set (about 1.3 GB, roughly 9,800 images) instead of the 7.2 GB Zenodo download; same images and licence. The John Innes wheat photos come in one flat folder with the label in the file name, so they were sorted into class folders by name before `prepare_data`. Mendeley files sit behind a browser check and have to be downloaded by hand.
- After dropping 863 exact duplicates, the split is 8,530 train / 1,840 val / 1,838 test images over the 12 classes. Wheat is the smallest crop (about 1,650 images).
- Some source photos are up to 6000x4000, so training decodes JPEGs at reduced scale; that cut an epoch from about 400 s to about 190 s on the laptop GPU.
- `evaluate` reports results for all classes and "within crop" (only the photo's crop's classes allowed), to show what crop masking would gain.
- [x] **Dev**: pick the confidence threshold from the eval results, and add crop-based masking in inference.

First results (held-out test split, 1,838 photos, best epoch 18 of an early-stopped run, val macro F1 0.977):

- Accuracy 98.1% over all 12 classes, 98.2% when only the photo's crop is allowed.
- Weakest classes: rice bacterial leaf blight (F1 0.93), rice brown spot (0.94, mostly mistaken for blast) and wheat brown rust (0.96, sometimes called healthy).
- Inference now limits predictions to the crop variety the farmer picked. With no or an unknown crop id, all 12 classes are allowed.
- Threshold: 70%. Below it the API sets `low_confidence: true` (setting `CONFIDENCE_THRESHOLD`). On the test split, within crop, that answers 98.2% of photos at 98.8% accuracy. These numbers come from the same datasets as training, so field accuracy will be lower; recheck the threshold on field photos.
- The UI does not use `low_confidence` yet (Phase 3).
- [ ] **Owner**: decide whether field accuracy is good enough to show users.

**Done when** there is a checkpoint, a written eval on field photos, and a chosen threshold.

### Phase 3: Frontend on real data

Goal: every screen shows real data or a clear error.

- [x] **Dev**: remove all demo constants and silent fallbacks. Show real loading and error states.
- [x] **Dev**: load districts and crops from the API. Filter the crop list to the v1 crops.
- [x] **Dev**: resize and compress the photo in the browser before upload.
- [x] **Dev**: make the results page fetch by id, so links work after a reload.
- [x] **Dev**: wire the feedback buttons. On "wrong", let the farmer pick the correct disease or "don't know".
- [x] **Dev**: build history from the API, using the anonymous device id. Show real dashboard numbers or remove the dashboard.
- [x] **Dev**: show the low-confidence message, the medication disclaimer and the KVK referral.
- [x] **Dev**: fix lint errors. Check that every new string has HI/TE/TA entries.
- [x] **Owner**: get the translations checked by native speakers. Owner accepted the current text for now (December 2026); recheck before the field trial.
- [ ] **Owner**: click through the app on a phone.

**Done when** a full diagnose, results, feedback and history round trip works in the browser against the real API.

### Phase 4: Feedback into retraining

Goal: verified field photos improve the model.

- [x] **Dev**: add a verified flag to feedback, set by a reviewer, separate from the farmer's answer. Only verified items count toward retraining.
- [x] **Dev**: add a small reviewer page or script to verify or correct submitted labels. Done as `backend/review.py`.
- [x] **Dev**: write `ml/export_feedback.py`. It turns verified submissions into a training manifest.
- [x] **Dev**: retraining script: base data plus verified field data. Always eval on the field set and refuse to replace the live model if accuracy drops. Done as `ml/retrain.py`; it holds back a fixed 20% of verified feedback as field check data and also checks the test split.
- [ ] **Owner**: do the reviewing, run retraining when there is enough new data.
- [ ] Optional, later: per-district LoRA adapters, if eval shows clear per-district gaps. This needs a correct adapter path and a fix for the adapter stacking: `PeftModel.from_pretrained` wraps the shared base model in place, so each district load changes the model every other request uses.

**Done when** one retraining cycle has run end to end and its eval is recorded.

### Phase 5: Packaging and deploy

Goal: anyone can run it with one command, and it can go on a server.

- [x] **Dev**: write the backend and frontend Dockerfiles. Trim the compose file to what v1 uses (backend, frontend, Postgres). Fix the volume layout. Done: the backend image is built from the repo root with CPU-only torch, and the model folder is mounted read-only. A diagnosis, feedback, history and `review.py list` were checked against Postgres.
- [x] **Dev**: add Alembic migrations, and replace `create_all` outside tests. Done: `backend/migrations/`, with `0001` as the baseline. Startup runs `upgrade head`. A database made by the old `create_all` code gets its missing columns added and is stamped `0001`; this was checked on SQLite and Postgres.
- [x] **Dev**: write a CI workflow that runs lint, pytest and the frontend build. Done as `.github/workflows/ci.yml`. It also checks that the migrations match the models. It runs on every push and is green on GitHub.
- [x] **Owner**: choose hosting. Decided December 2026: local only for now. A fresh clone runs with `docker compose up --build`, and the GitHub repo and CI are set up.
- [x] **Dev**: write a short deploy section in the README. Done: "Putting it on a server" (now in `docs/LATER_PLANS.md`) covers a Caddy reverse proxy, the firewall, updates and backups. The frontend now takes `NEXT_PUBLIC_API_URL` as a build arg, so the page and the API can share one HTTPS domain. Not yet tried on a real server.
- [x] **Dev**: limits for a hosted copy. Done: at most 30 checks per client address per hour (429 after that), and request bodies over 11 MB are refused (413) before they are read. The results page warns when a dose has not been reviewed (`verified: false` in `medications.json`), which today is every dose. Photos are already shrunk to 1024px in the browser before upload.
- [x] **Dev**: make a fresh clone work and lock a demo copy. Done: the trained model ships in the repo (16 MB). Setting `DEMO_PASSWORD` makes the API refuse calls without it, and the web app asks for it once per browser. Checks older than a year (`RETENTION_DAYS`) are deleted daily with their photos, and the check form and About page say so.
- [ ] **Owner**: deploy. Not for now; the app runs locally. Earlier decision, December 2026: a private demo first (unlisted link, login or shared password), no public launch until the reviewer, the field trial and the consent text are done. Reasons in `docs/LATER_PLANS.md`.

**Done when** `docker compose up` brings up a working app from a clean clone, and CI is green.

### Phase 6: Field trial and polish

Goal: real users, real feedback.

- [ ] **Owner**: before the trial, confirm the reviewer sign-off in `data/knowledge_base/REVIEW.md`. Also confirm the consent text and data retention policy (India's DPDP Act 2023 applies to farmers' photos and any phone numbers).
- [ ] **Owner**: run a small trial with a handful of farmers or a KVK contact. Collect the photos (with consent) and the complaints.
- [ ] **Dev**: fix whatever the trial turns up. Check performance on slow connections and accessibility.
- [ ] **Owner and Dev**: decide on v2: more crops, the severity estimate, symptom text in the model, offline/on-device.

---

## Still open

1. Who is the KVK or SAU reviewer? Not available for now. This blocks public launch, not the build or a demo. The field trial is also deferred.
2. Full wheat dataset: the reply came in December 2026. The full set (over 19,000 labelled photos, mostly Septoria, no licence conditions per the author; paper doi:10.1111/ppa.13684) is on the EBI BioImage Archive under "Septoria". Parked for v2. Using it means downloading it, mapping its labels in `ml/datasets.json`, and deciding whether Septoria becomes a new wheat class (new knowledge base entry, treatments, translations and a retrain) or only its rust and healthy photos are added. Confirm the licence on the archive page before training on it.
3. Symptom text matching (1.2, item 3). Worth trying once verified feedback with symptom text exists, so it can be measured. Meanwhile the result page shows the disease description ("What it looks like") in all four languages, so the farmer can compare it with the plant. The Hindi, Telugu and Tamil descriptions need a native-speaker check.

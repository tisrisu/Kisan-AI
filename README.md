# KisanAI

Crop disease checks for farmers in India. A farmer picks a crop, district and season, takes a photo of a leaf, and gets the most likely disease, how sure the model is, what to do about it and how to prevent it next season. The app works in English, Hindi, Telugu and Tamil.

## Status

v1 is complete as a local app. It runs end to end on your own machine, but it is not ready for farmers yet:

- The model has only been tested on images from public datasets, not on photos from Indian farms. See `docs/results/README.md`.
- The treatment advice is drafted from the NIPHM IPM packages and still needs sign-off from a plant pathologist (`data/knowledge_base/REVIEW.md`).
- It is meant to run on your own machine (or a home or office network) as a private demo. It is not put on a public server on purpose; the reasons are in `docs/LATER_PLANS.md`.

The plan, by phase, is in `docs/PLAN.md`.

## What v1 covers

Three crops, 12 classes, leaf photos only:

| Crop | Classes |
|---|---|
| Rice | blast, bacterial leaf blight, brown spot, sheath blight, tungro, healthy |
| Wheat | yellow (stripe) rust, brown (leaf) rust, healthy |
| Potato | early blight, late blight, healthy |

The model is an EfficientNet-B0 image classifier at 224 px. Its prediction is limited to the classes of the crop the farmer picked. When the top answer is below 70% confidence, the results page warns that the answer is not certain and asks for another photo. On the held-out test split it gets 98.1% right (rice 97.3%, wheat 97.2%, potato 99.1%); that number is optimistic for the reasons given in `docs/results/README.md`.

Symptom text, district and season are stored with each check but not used by the model yet.

## How a check works

1. The diagnose page (`frontend/src/app/diagnose/page.js`) shrinks the photo in the browser and posts it to `POST /api/v1/diagnose` with the crop, district, season and optional symptom text.
2. The backend (`backend/app/api/routes/diagnosis.py`) saves the photo, runs the model through `MLService`, adds names, treatments and prevention tips from `data/knowledge_base/`, and stores the check.
3. The results page (`/results/<id>`) loads the check with `GET /api/v1/diagnoses/<id>` and asks the farmer whether the answer was right. That answer is saved with `POST /api/v1/feedback`.
4. A reviewer looks at the photo and confirms the label or rejects the photo with `backend/review.py` (run from `backend/`: `python review.py list`, `verify FEEDBACK_ID DISEASE_ID`, `reject FEEDBACK_ID`). Only verified labels will be used for retraining.
5. Past checks are listed on `/history`. Without an account they are tied to a random id kept in the browser. With an account they are tied to the farmer.

If no trained model is found, `/diagnose` returns 503 and the page says the service is not ready. It does not make up a result.

## Accounts

Optional. A farmer signs up with a mobile number and a 4-digit PIN; no SMS is sent. The account page shows the profile (name, village, district, main crop), a summary of past checks, and sign out. Five wrong PINs in a row lock the account for 15 minutes. PINs are stored as salted PBKDF2 hashes and sessions as hashed tokens.

## Repo layout

```
backend/            FastAPI app, async SQLAlchemy, SQLite by default
  app/api/routes/   auth, diagnosis, feedback, history and lookup endpoints
  app/services/     model loading and inference, PIN and session helpers
  review.py         command-line review of farmer feedback
  tests/            pytest suite (stub model, temp database)
frontend/           Next.js 15 app router, plain JavaScript and CSS
  src/app/          home, diagnose, results, history, account, about
  src/lib/          API client and translations
ml/                 data prep, training, evaluation, inference
data/knowledge_base/  diseases, treatments, crops and districts (JSON)
docs/               plan and model test results
```

## Running it locally

Needs Python 3.13 and Node 20 or newer. From the repo root:

```
python -m venv .venv
.venv\Scripts\activate            # or: source .venv/bin/activate
pip install -r backend/requirements.txt
pip install -r ml/requirements.txt
```

The trained model (`models/base/best_model.pth`, 16 MB) is in the repo, so there is nothing to download. Start the two servers in separate terminals:

```
cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
cd frontend && npm install && npm run dev
```

Open http://localhost:3000. API docs are at http://localhost:8000/docs. To try it from a phone on the same Wi-Fi, open `http://<your PC's address>:3000`; the frontend calls the API on the same host at port 8000.

The database (`backend/kisanai.db`) is created and filled from `data/knowledge_base/` on first start. Edits to the JSON files only show up after deleting the database.

The schema is managed with Alembic (`backend/migrations/`), and the API applies pending migrations on startup. After changing `backend/app/models/models.py`, write a migration from `backend/`:

```
alembic revision --autogenerate -m "add field X"
```

Read the generated file before committing it; autogenerate misses some changes, such as renamed columns.

On Windows, set `PYTHONIOENCODING=utf-8` before printing knowledge base text in a console, or the Indic scripts fail to print.

## Running it with Docker

The simplest way after a fresh clone; it needs only Docker. Runs the API, the web app and a Postgres database. The model in `models/base/` is mounted into the API container.

```
cp .env.example .env              # then set a real POSTGRES_PASSWORD
docker compose up --build
```

The web app is on http://localhost:3000 and the API on http://localhost:8000. The database is filled from `data/knowledge_base/` on first start and kept in the `postgres_data` volume, so JSON edits need `docker compose down -v` first (this deletes all stored checks). Uploaded photos are kept in the `uploads` volume. To review feedback inside the stack:

```
docker compose exec backend python review.py list
```

The stack uses about 400 MB of RAM when idle, and the images take about 2.5 GB of disk. To update, `git pull` and run `docker compose up -d --build` again; migrations run when the API starts. Back up the database with:

```
docker compose exec postgres pg_dump -U kisanai kisanai > backup.sql
```

### Showing it to testers

Testers on the same Wi-Fi open `http://<your PC's address>:3000`. To keep others on that network out, set `DEMO_PASSWORD` in `.env` (or `backend/.env` when running without Docker) and restart the API. The web app then asks for the password once per browser, and the API refuses calls without it. Leave it empty to keep the app open.

The password travels as plain text on the local network, since there is no HTTPS. Use a throwaway one, not a password you use anywhere else.

## Stored data

Each check keeps the photo, the answer and any feedback. The API deletes checks older than one year once a day (`RETENTION_DAYS`, default 365; 0 turns this off), photo files included. The About page and the check form tell farmers this. Accounts and their profile stay until deleted by hand.

## Tests and checks

```
cd backend && python -m pytest -q
cd frontend && npm run lint
```

The backend tests use a stub model and a temporary database, so they do not need the weights. There are no frontend tests yet.

## Training

The datasets, their licences and the class list are in `docs/PLAN.md`. Download them into `data/raw/<dataset>/` as described in `ml/datasets.json`, then:

```
python -m ml.prepare_data     # builds train/val/test manifests in data/manifests/
python -m ml.train            # writes models/base/best_model.pth
python -m ml.evaluate         # writes eval_*.json next to the checkpoint
python -m ml.export_feedback  # verified feedback photos -> data/manifests/feedback.json
python -m ml.retrain          # retrain with them; replaces the live model only if not worse
```

Training on a 6 GB laptop GPU takes about an hour. Copy the eval files to `docs/results/` when a new model replaces the old one.

## API

| Method | Path | What it does |
|---|---|---|
| POST | `/api/v1/diagnose` | Run a check (multipart: `image`, `crop_variety_id`, `district_id`, `season`, `symptom_text`, `device_id`) |
| GET | `/api/v1/diagnoses/{id}` | One saved check |
| POST | `/api/v1/feedback` | Was the answer right, and if not, what was it |
| GET | `/api/v1/history` | Past checks for an account or a `device_id` |
| GET | `/api/v1/crops`, `/districts`, `/diseases` | Lookup lists |
| POST | `/api/v1/auth/register`, `/auth/login`, `/auth/logout` | Accounts |
| GET, PUT | `/api/v1/me` | Profile |
| GET | `/api/v1/me/summary` | Check counts for the account page |
| GET | `/api/v1/health` | Whether the model is loaded |
| GET | `/api/v1/demo-check` | Whether the demo password (if set) was sent right |

## Data sources

Training images: Mendeley Data rice and wheat sets from Bangladesh, Ethiopia and India, the John Innes Centre wheat set, and the Tanzania potato set (all CC BY 4.0, listed in `docs/PLAN.md` and on the About page). Treatments: NIPHM IPM packages and TNAU crop protection pages.

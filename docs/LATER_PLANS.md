# KisanAI: deploying for free, and later plans

Goal: put KisanAI online without paying anything. This file lists the free options checked in December 2026, what each one costs you in effort and limits, and what would still need money later. Free tiers change often; check each provider's own page before signing up.

## Decision (December 2026): private demo first, no public launch yet

Updated December 2026: for now KisanAI runs only on our own machines. Anyone who clones the repo can run it with `docker compose up --build` (see the README). For a demo on a home or office network, set `DEMO_PASSWORD` so only invited testers can use it. The hosting options below stay here for later. It will not be put online for farmers in general yet, for these reasons:

1. **The medicine doses are not reviewed.** No KVK or SAU expert has checked them. A wrong dose shown to a farmer can damage a crop or harm the person spraying. The results page now warns that the doses are unreviewed, but a warning is not a substitute for the review.
2. **Accuracy in real fields is unknown.** The 98% figures come from test photos taken out of the same datasets the model was trained on. Photos taken in a field (mixed light, several leaves, soil and hands in the frame) will score lower, and nobody has measured how much lower. That needs the field trial.
3. **Consent is only a short note.** Once strangers upload photos and phone numbers, the DPDP Act 2023 applies. The app now deletes checks after one year and says so on the check form and the About page, but the consent text has not been checked by anyone who knows the law.
4. **Wheat is weaker than rice and potato.** It is trained on about 1,000 images. The full John Innes set has been requested and has not arrived.

Public launch waits for: reviewer sign-off on doses, a small field trial with a real accuracy number, and a checked consent text.

## What the app needs to run

- About 400 MB of RAM when idle and more while a check runs (PyTorch on CPU). Plan for at least 2 GB.
- About 2.5 GB of disk for the Docker images, plus space for uploaded photos.
- A Postgres database (SQLite also works for a single machine).
- HTTPS, so phones can upload photos and the page can later be installed as an app.
- The model file `models/base/best_model.pth`, which is in the repo.

## Option A (recommended): Oracle Cloud Always Free

One free ARM virtual machine runs the whole `docker compose` stack: API, web app and Postgres, as described in the README.

- **What is free:** Ampere A1 machines, now 2 OCPU and 12 GB RAM in total (cut from 4 OCPU and 24 GB in mid-2026), plus 200 GB of block storage. That is plenty for KisanAI.
- **Catches:**
  - Sign-up asks for a credit or debit card to verify identity. An Always Free account is not charged unless you upgrade it yourself. Do not click "Upgrade to Pay As You Go".
  - Stay within the limits. Machines over the free allowance are stopped and later deleted.
  - Oracle may reclaim free machines that sit almost idle for a week. Some light traffic or a cron job avoids this.
  - Popular regions (Mumbai, Hyderabad) are sometimes "out of capacity" for A1 machines. Retry later or pick the other Indian region.
  - The machine is ARM (aarch64). The backend Dockerfile installs CPU-only torch; check that the build works on ARM before relying on it.
- **Domain:** use a free subdomain from DuckDNS (for example `kisanai.duckdns.org`) and point it at the machine's IP. Caddy then gets an HTTPS certificate for it with no further setup.
- **Steps:** create the account, create an Ubuntu A1 machine, open ports 80 and 443 in the Oracle security list *and* on the machine, then follow "Putting it on a server" below.

### Putting it on a server

Any Linux machine with Docker works.

1. Clone the repo.
2. `cp .env.example .env`, set a strong `POSTGRES_PASSWORD`, and set `NEXT_PUBLIC_API_URL=/api/v1`.
3. `docker compose up -d --build`.
4. Put a reverse proxy in front that serves HTTPS and sends `/api/` to port 8000 and everything else to port 3000. With [Caddy](https://caddyserver.com), which fetches the certificate itself, the whole `Caddyfile` is:

   ```
   kisanai.example.com {
       handle /api/* {
           reverse_proxy localhost:8000
       }
       handle {
           reverse_proxy localhost:3000
       }
   }
   ```

5. Block ports 3000 and 8000 in the firewall so only the proxy is reachable from outside.

Behind a proxy every request reaches the API from the proxy's address, so the per-address check limit needs uvicorn's `--proxy-headers` before this is used.

## Option B: split across free services

Use this if Oracle sign-up fails. It needs more changes to the code and has more limits.

| Part | Service | Free limit | Catch |
|---|---|---|---|
| Web app | Vercel Hobby | Enough for a small project | Non-commercial use only |
| API + model | Hugging Face Spaces, CPU Basic (Docker) | 2 vCPU, 16 GB RAM | Sleeps after 48 hours without visits, so the first check after that is slow. Disk is wiped on restart. Free Docker Spaces may now need a paid plan; check first. |
| Database | Neon Free | 1 GB per project | Enough for years of check records, not for photos |
| Photos | Not solved | | Spaces disk is wiped on restart, so uploaded photos would be lost. Needs a free object store (for example Cloudflare R2's free allowance, which asks for a card) or keeping photos out of scope. |

Code changes this option needs: allow the Vercel domain in the API's CORS settings, set `DATABASE_URL` to Neon, and store uploads somewhere other than the local disk.

## Option C: your own PC with Cloudflare Tunnel

Run `docker compose up` on your own computer and expose it with Cloudflare Tunnel, which is free and gives HTTPS without opening ports on your router.

- Good for demos, showing a KVK contact, or a short trial.
- The site is only up while the PC is on and connected.
- A quick tunnel gives a random `trycloudflare.com` address each time. A fixed address needs a domain added to Cloudflare.

## Secrets to set, whichever option you pick

- `POSTGRES_PASSWORD` in `.env` (Options A and C) or the Neon connection string (Option B). Make it long and random, for example from `openssl rand -hex 24`.
- `NEXT_PUBLIC_API_URL=/api/v1` when the web app and API share one domain behind Caddy (Options A and C).
- Never commit `.env`. It is already git-ignored.
- The app has no other secret key today. Login tokens are random values stored hashed.

## Deploy checklist

1. Pick an option above. Option A is the default.
2. Create the free accounts (Oracle, DuckDNS).
3. Create the machine and install Docker and Caddy.
4. Clone the repo (the model comes with it).
5. Set `.env` as above.
6. `docker compose up -d --build`.
7. Set up the Caddyfile for the DuckDNS domain.
8. Firewall: allow only SSH, 80 and 443. Docker publishes ports past `ufw`, so bind the app ports to `127.0.0.1` in `docker-compose.yml` (Dev task, not done yet).
9. Run one check from a phone over mobile data.
10. Set up a backup: a daily `pg_dump` cron job, with copies kept off the server (for example in a private Google Drive or GitHub repo).

## Turning it into an app, for free

- **Installable web app (PWA): free.** Add a web manifest and icons so farmers can use "Add to home screen". About half a day of Dev work. Needs HTTPS, which every option above gives.
- **Google Play Store: not free.** A Play developer account costs a one-time USD 25. Wrapping the site (Trusted Web Activity or Capacitor) is free after that. Leave this until the PWA has real users.
- **Apple App Store: not free.** USD 99 a year. Not planned.

## What would cost money later

None of these are needed for a first launch.

| Item | Cost | When it becomes worth it |
|---|---|---|
| Own domain (`.in`) | About ₹500–900 a year | When sharing a DuckDNS address with farmers or partners looks untrustworthy |
| Play Store listing | USD 25 once | When farmers ask for it in the store |
| Paid server | About ₹500–1,500 a month | If the free machine is too slow, gets reclaimed, or traffic grows |
| SMS OTP login | Per message | Only if phone-number login is added; the app uses a PIN today |
| Photo storage beyond free limits | Small, per GB | After many thousands of checks |
| GPU for retraining | Free on Kaggle or Colab within their quotas | Retraining can keep running on the laptop GPU for now |

If you are a student, the GitHub Student Developer Pack includes a free domain for a year and cloud credits, which would remove most of the costs above.

## Later plans (not deployment)

These are tracked in `docs/PLAN.md`; listed here so the whole picture is in one place.

- Reviewer sign-off on medicines and doses before real farmers use it (blocks launch).
- Native-speaker check of Hindi, Telugu and Tamil text.
- Consent text and data retention policy under the DPDP Act 2023.
- Small field trial with a KVK contact, then fixes from it.
- Symptom text matching to adjust confidence, once there are verified photos with symptom text to test on.
- v2: more crops, severity estimate, symptom text in the model, offline use on the phone.

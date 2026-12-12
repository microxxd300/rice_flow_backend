# RiceFlow Backend

[![CI](https://github.com/microxxd300/rice_flow_backend/actions/workflows/ci.yml/badge.svg)](https://github.com/microxxd300/rice_flow_backend/actions/workflows/ci.yml)
[![CodeQL](https://github.com/microxxd300/rice_flow_backend/actions/workflows/codeql.yml/badge.svg)](https://github.com/microxxd300/rice_flow_backend/actions/workflows/codeql.yml)

Django REST Framework API for RiceFlow, a rice farming assistant for Panabo City. It serves the RiceFlow mobile app and admin dashboard: farms, environmental scans, variety recommendations (RSI scoring + K-Means), planting guides, crop progress, yield prediction (Linear Regression), and an AI chat.

Endpoint details: [API_REFERENCE.md](API_REFERENCE.md). Demo steps: [API_DEMO_GUIDE.md](API_DEMO_GUIDE.md). Capstone checklist (what was done and how to demo it): [docs/CAPSTONE.md](docs/CAPSTONE.md).

## Live system

| Part | URL |
|---|---|
| Landing page and APK download | https://riceflow.me |
| Admin website | https://admin.riceflow.me |
| Backend API | https://api.riceflow.me/api/ (health check: `/api/health/`) |
| Android app (APK, latest release) | https://github.com/microxxd300/rice_flow_frontend_app/releases/latest |

Related repositories: [mobile app](https://github.com/microxxd300/rice_flow_frontend_app), [admin website](https://github.com/microxxd300/rice_flow_admin), [landing page](https://github.com/microxxd300/riceflow-landing).

## Features

| Module | App | What it does |
|---|---|---|
| Accounts | `apps/accounts` | Farmer sign-up with a 6-digit email code, login with JWT (rotation and blacklist), forgot password by email code, change password, admin and validator accounts created by an admin with an emailed temporary password that must be changed on first login |
| Farms | `apps/farms` | Farm registration with a map pin, check that the pin is inside Panabo City, land data (soil, elevation, flooding) for the pin |
| Environmental scans | `apps/environmental` | Weather and land readings saved per farm |
| Rice varieties | `apps/varieties` | Catalog of rice varieties with traits and seed data |
| Recommendations | `apps/recommendations` | Rice Suitability Index (RSI) scoring, K-Means cluster labels, and a plain-language reason for each variety's fit |
| Planting guides | `apps/guides` | PalayCheck-based step-by-step guides per growth stage |
| Crop progress | `apps/progress` | Farm cycles, growth stages, harvest and yield records |
| Yield prediction | `apps/predictions` | Linear Regression yield estimate per farm |
| Problem advice | `apps/advice` | Booklet-based cards for pests, diseases and other field problems |
| AI chat | `apps/ai` | GeoRice AI chat (Gemini) grounded on the farmer's farm and the PhilRice booklets, with a daily limit per farmer |
| Activity log and notices | `apps/activity` | Log of staff and farmer actions with filters, staff and farmer notifications with read/unread state, daily due-date notices (`send_due_notices`) |

## System requirements

| To run | Needs |
|---|---|
| Backend locally | Python 3.13, PostgreSQL 16 (or the Supabase database), Git. Redis 7 is optional. |
| Full stack with Docker | Docker Desktop (or Docker Engine) with Compose v2, 4 GB RAM free |
| Mobile app | Android 7.0 or newer, internet connection, location permission for the farm pin |
| Admin website | A current Chrome, Edge or Firefox |

## Environment variables

Copy `.env.example` to `.env` and fill in your own values. Never commit `.env`.

| Variable | Required | Purpose |
|---|---|---|
| `SECRET_KEY` | Yes | Django secret key |
| `DEBUG` | Yes | `True` for local development only; `False` in production |
| `ALLOWED_HOSTS` | Yes | Host names the API answers to |
| `CSRF_TRUSTED_ORIGINS` | Production | `https://` origins for forms and the Django admin |
| `DJANGO_ADMIN_URL` | No | Path of the Django admin (default `admin/`) |
| `CORS_ALLOWED_ORIGINS` | Production | Browser origins allowed to call the API, such as the admin website |
| `DATABASE_URL` | Yes | PostgreSQL connection string |
| `REDIS_URL` | No | Redis cache; empty uses the in-memory cache |
| `NUM_PROXIES` | No | Proxies in front of Django, used to find the client IP for rate limits |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | No | Supabase project, if the database is hosted there |
| `PANABO_LAT`, `PANABO_LON` | Yes | Center of Panabo City |
| `GEMINI_API_KEY` | For AI chat | Gemini key from https://aistudio.google.com |
| `GEMINI_FILE_SEARCH_STORE`, `BOOKLETS_DIR` | No | Booklet search for the AI chat (`python manage.py load_booklets`) |
| `AI_CHAT_DAILY_LIMIT` | No | AI answers per farmer per day (default 15) |
| `YIELD_TRAINING_CSV` | No | Harvest data for the yield model; empty uses synthetic data |
| `RESEND_API_KEY` | For email | Sends sign-up, password and account emails from noreply@riceflow.me; empty with `DEBUG=True` prints emails to the console |

## Team

RiceFlow is the capstone project of the Institute of Computing, Davao del Norte State College (DNSC), Panabo City, Davao del Norte, for the degree Bachelor of Science in Information Technology.

| Name | Role |
|---|---|
| Chenybabes Dalogdug | Systems Analyst |
| Kurt Lumpayao | System Developer |
| Laiza Pueblo | Documentarian |
| Jonilyn Dabalos | Project Adviser |

## Test accounts

The live system has one designated test account for each role. Their emails and passwords are given in the LMS submission, not in this repository.

| Role | Signs in to | Can do |
|---|---|---|
| Admin | Admin website | Everything: dashboard, farm map, farms, users, varieties, suitability rules, data import, activity log |
| Validator (agriculturist) | Admin website | Dashboard, farm map, farms, corrects varieties, views the suitability rules; no user management, data import or activity log |
| Farmer | Mobile app | Sample farm with a crop in progress: recommendations, guides, progress, yield prediction, AI chat |

## Local setup

```bash
python -m venv venv
venv\Scripts\activate            # Windows (macOS/Linux: source venv/bin/activate)
pip install -r requirements-dev.txt
copy .env.example .env           # then fill in your own values
python manage.py migrate
python manage.py load_seed_data      # rice varieties, growth stages, fertilizer schedule, pests and diseases
python manage.py load_land_data      # land cover and buildings for farm pins (git-ignored .npz files)
python manage.py load_openlandmap    # soil data for farm pins (git-ignored .npz file)
python manage.py createsuperuser     # first admin account
python manage.py runserver
```

The API is then at http://127.0.0.1:8000/api/.

Run the same checks as CI before opening a pull request:

```bash
ruff check .
python manage.py makemigrations --check --dry-run
python manage.py test
```

## Run the full stack with Docker

Runs the admin frontend (nginx), this backend (gunicorn), PostgreSQL, and Redis. Clone [rice_flow_admin](https://github.com/microxxd300/rice_flow_admin) next to this repo first.

```bash
copy .env.docker.example .env.docker   # set SECRET_KEY, POSTGRES_PASSWORD, and the same password in DATABASE_URL
docker compose up --build -d --wait
```

Open http://localhost:8080. Only that port is published: nginx serves the React app and proxies `/api`, `/admin`, and `/static` to Django. The backend, database, and Redis are reachable only inside the Compose network. On start, the backend runs `migrate` and `collectstatic`, then gunicorn.

| Command | What it does |
|---|---|
| `docker compose ps` | Container status and health |
| `docker compose logs -f backend` | Follow backend logs |
| `docker compose down` | Stop the stack (database data is kept) |
| `docker compose down -v` | Stop and delete the database volume |

## Branching strategy

| Branch | Purpose | Protected |
|---|---|---|
| `main` | Production code. Every merge deploys. | Yes |
| `develop` | Integration and staging. Features merge here first. | Yes |
| `feature/<name>` | New work, branched from `develop` | No |
| `fix/<name>` | Bug fixes, branched from `develop` | No |
| `hotfix/<name>` | Urgent production fixes, branched from `main`, merged into `main` and `develop` | No |

**Rules for `main` and `develop`:** changes arrive only through pull requests, each PR needs at least 1 approval and passing CI, and direct commits and force pushes are blocked.

**Flow:**

1. `git switch develop && git pull`
2. `git switch -c feature/<name>`
3. Commit using Conventional Commits, push, and open a PR into `develop`
4. When `develop` is ready to release, open a PR from `develop` into `main`
5. After merging to `main`, tag the release: `git tag v1.2.0 && git push origin v1.2.0`

**Commit messages** follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `docs:`, `test:`, `chore:`, `refactor:`, `ci:`. Example: `fix(farms): reject pins outside Panabo`.

**Releases** use [semantic version](https://semver.org/) tags: `vMAJOR.MINOR.PATCH` (for example `v1.0.0`).

## CI/CD

| Workflow | Runs on | What it does |
|---|---|---|
| [CI](.github/workflows/ci.yml) | Every push and PR | ruff, missing-migration check, tests on Postgres + Redis, coverage report, `check --deploy`, pip-audit, gitleaks |
| [CodeQL](.github/workflows/codeql.yml) | Pushes to `main`/`develop`, PRs, weekly | Static security analysis |
| [CD](.github/workflows/cd.yml) | After CI passes on `main` | Builds the Docker image, pushes it to GHCR, deploys it to the Azure VM over SSH (see [deploy/](deploy/README.md)), waits for `/api/health/` to report the new commit |
| [Dependabot](.github/dependabot.yml) | Weekly | Update PRs for pip, Docker, and GitHub Actions |

Secrets (`SECRET_KEY`, `DATABASE_URL`, `GEMINI_API_KEY`, Supabase keys) live in `.env` locally and in the host's environment settings in production. They are never committed.

# MunchBox

AI-powered restaurant inventory management with Bayesian demand forecasting and receipt OCR.

**Live:** [munchbox.live](https://www.munchbox.live)

## Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 16 + React 19 + TypeScript + Tailwind CSS 4 |
| Backend | FastAPI (Python) + SQLAlchemy + Alembic |
| Forecasting | Bayesian Time Series Model (PyMC + PyTensor) |
| OCR Pipeline | PaddleOCR (PP-OCRv5) + watchdog file watcher |
| Database | MySQL 8.0 |
| Auth | JWT (HS256) |
| Infra | Docker Compose + Nginx + Let's Encrypt |
| Package Managers | npm (frontend), pip/venv (backend) |

## System Architecture

```
                          +-------------------------+
                          |   Browser               |
                          |   munchbox.live         |
                          +----------+--------------+
                                     |
                          +----------v--------------+
                          |   Nginx (443 / 80)      |
                          |   munchbox.live         |
                          +----------+--------------+
                                     |
               +---------------------+---------------------+
               |                     |                     |
    +----------v----------+  +-------v-------+  +---------v--------+
    |  Frontend           |  |  Backend API  |  |  Intake API      |
    |  Next.js (Docker)   |  |  FastAPI :8001|  |  FastAPI (Docker)|
    |  /                  |  |  /api/*       |  |  /receive        |
    +---------------------+  +-------+-------+  |  /menu/list      |
                                     |          +---------+--------+
                     +---------------+               |
                     |               |               |
          +----------v----+  +-------v-------+       |
          | Bayesian      |  |   MySQL 8.0   <-------+
          | Forecast      |  |   (Docker)    |
          | PyMC + APSched|  +---------------+
          +---------------+

  Scanner (Raspberry Pi / PC):
    scans/incoming/ → PaddleOCR → CSV → Intake API → MySQL
```

## Project Structure

```
Munchbox/
  backend/                    FastAPI API (port 8001)
    app/
      main.py                 App factory: lifespan, CORS, /api/health
      api/routes/             Routers: auth, restaurant, ingredient, menu, sale,
                              report, predict, staff, data_import
      core/                   Settings (pydantic-settings) + JWT / password hashing
      db/                     SQLAlchemy engine, session, Base
      models/                 ORM models
      schemas/                Pydantic request/response schemas
      forecasting/            Bayesian demand model (PyMC) + lazy loader
      services/scheduler.py   APScheduler — auto-runs forecasts, re-syncs from DB
    alembic/                  Schema migrations
    scripts/                  Dev utilities (dummy data generator)
    tests/                    pytest suite (81 tests, needs MySQL)
    Dockerfile
  frontend/                   Next.js 16 app (port 3000)
    src/
      app/                    Route segments (dashboard, predict, reports, ...)
      components/
        layout/               Sidebar, providers, toasts, notifications
        modals/               Add / edit / delete dialogs, CSV import
        tables/               Row components
        filters/              Popovers for sorting / filtering
        reports/              Charts + KPI cards
      lib/                    API client (axios), shared schemas
    Dockerfile
  intake/                     External POS / scanner API (port 8002)
    app/
      main.py                 Mounts routes at /intake/* (ALB) and / (legacy nginx)
      api/sales.py            /receive, /menu/list, /health
      auth.py                 X-API-Key check
      db/ models/
    Dockerfile
  deploy/
    aws/munchbox-stack.yaml   CloudFormation: VPC, ALB, Auto Scaling, RDS, Secrets Manager, ECR
    linode/                   Production compose + nginx for munchbox.live
    local/nginx.conf          Local reverse proxy (mirrors the ALB routing)
  docs/                       Architecture & AWS deployment notes
  docker-compose.yml          One-command local stack
```

## Features

### Inventory Management
- Ingredient CRUD with stock tracking (decimal quantities + units)
- Category filtering, soft-delete (`is_active`)
- Full audit log via `ingredient_history` (every stock change with staff attribution)
- Manual stock update UI with action type tracking

### Menu & Recipe
- Menu items with type and price
- Recipe builder: link ingredients + amounts per menu item
- Bulk CSV import for menus and recipes
- Soft-delete with `is_active` flag

### Sales & Reports
- Manual sale recording with date override
- POS intake via `/receive` API (external systems POST sale items)
- Sales trend chart + category pie chart (Recharts)
- KPI cards: revenue, top items, daily totals
- Date-range filtered reports

### Bayesian Demand Forecasting
- Per-ingredient forecasts with mean, upper bound (95th), lower bound (5th)
- Configurable forecast window (days ahead) and frequency
- APScheduler runs forecasts automatically at a set time of day
- `predict_set` groups each run — historical sets browsable in UI
- Urgency score + status per ingredient (stock ≥ expected = ok)
- Forecast accuracy tracking: compares predictions against actual sales

### Receipt OCR Intake
- Watchdog monitors `scans/incoming/` for new images
- PaddleOCR extracts text; fuzzy-matches items against recipe list
- Outputs structured CSV → sends to Intake API → recorded in MySQL
- Supports 106 languages (Thai, English, etc.), `.jpg/.png/.pdf`
- Arduino trigger script (`sketch_apr8a.ino`) for physical scanner button

### Staff & Auth
- JWT-based auth (email + password → HS256 token)
- Staff PIN login for tablet/kiosk mode
- Permission levels on `user` (admin) and role on `staff`
- Manager PIN gate for sensitive operations

## Auth Flow

```
User logs in (/api/login)
  → JWT issued: {userId, username, restaurantId, permission, role}
  → All protected routes call decode_token() as a FastAPI Depends
  → restaurantId scopes all queries — no cross-restaurant data leakage

Staff login (/staff-login)
  → PIN-based, returns staff role
  → staff role in the JWT guards manager-only actions
```

## Forecast Flow

```
Manual trigger or APScheduler fires
  → /api/predict/generate
  → Queries active ingredients for restaurant
  → run_forecast_job() per ingredient (PyMC Bayesian model)
    → Reads sale_data × recipe for historical demand
    → Returns mean + 95th/5th percentile per day
  → Results saved to predict table (prediction_type=1: daily, 2: summary)
  → PredictSet row records model version + run timestamp
  → Frontend polls /api/predict/report for latest forecast
```

## Database Schema (12 migrations)

**Core tables:**
- `user` — admin accounts with `restaurant_id` foreign key
- `restaurant_info` — name, package, prediction schedule settings
- `ingredient` — stock items with decimal quantities
- `ingredient_history` — full audit log of every stock change
- `menu` — dish catalog with price and type
- `recipe` — many-to-many menu ↔ ingredient with amounts
- `sale_data` — timestamped sale records (menu_id + amount)
- `staff` — kitchen/service staff with role and PIN
- `predict` — daily forecast rows (type 1) + summaries (type 2)
- `predict_set` — one row per forecast run (model version + timestamp)

## Development

### Whole stack with Docker (recommended)

```bash
docker compose up --build        # http://localhost:8088
```

MySQL, backend, intake, frontend and an nginx proxy start together; tables are
created automatically. The proxy routes `/api/*` → backend, `/intake/*` → intake
and everything else → frontend, exactly like the AWS load balancer.

### Running services individually

```bash
# Backend (port 8001) — Python 3.11
cd backend
cp .env.example .env               # then edit DATABASE_URL / JWT_SECRET
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8001 --reload

# Frontend (port 3000)
cd frontend
echo "NEXT_PUBLIC_API_URL=http://localhost:8001/api" > .env.local
npm install && npm run dev

# Intake (port 8002)
cd intake
cp .env.example .env
pip install -r requirements.txt
uvicorn app.main:app --port 8002
```

### Tests

```bash
cd backend
pip install -r requirements-test.txt
DATABASE_URL=mysql+pymysql://root:root@127.0.0.1:3306/munchbox_test JWT_SECRET=test pytest
```

### Configuration

| Variable | Service | Default | Purpose |
|---|---|---|---|
| `DATABASE_URL` | backend, intake | — | SQLAlchemy URL (`mysql+pymysql://...`) |
| `JWT_SECRET` | backend | — | HS256 signing key |
| `AUTO_CREATE_TABLES` | backend | `false` | Create missing tables at start-up |
| `SCHEDULER_ENABLED` | backend | `true` | Run the forecast scheduler on this instance (only one instance should) |
| `SCHEDULER_SYNC_MINUTES` | backend | `5` | How often the scheduler re-reads schedules from the DB |
| `CORS_ORIGINS` | backend | `*` | Comma-separated allowed origins |
| `MUNCHBOX_DEVICE` | backend | `CLOUD` | `LOCAL` also writes forecast plots to disk |
| `INTAKE_API_KEY` | intake | — | Expected `X-API-Key` header |
| `NEXT_PUBLIC_API_URL` | frontend (build) | `/api` | API base URL incl. `/api`; default = same origin `/api` |

## Deployment

### AWS (CloudFormation) — `deploy/aws/`

One template builds the full highly-available stack: a two-AZ VPC, an
Application Load Balancer with path routing, an Auto Scaling web tier
(CPU target tracking), a single self-healing scheduler worker, RDS MySQL
Multi-AZ, Secrets Manager for all credentials, ECR and CloudWatch Logs.
A one-shot builder instance clones this repository, builds the three images
and pushes them to ECR. See [docs/aws-deployment.md](docs/aws-deployment.md).

### Linode (munchbox.live) — `deploy/linode/`

GitHub Actions (`.github/workflows/ci-cd.yml`) tests every push, and on `main`
builds images to Docker Hub and redeploys the Linode server
(nginx + Let's Encrypt + Docker Compose, timezone Asia/Bangkok).

## Key Conventions

- **Auth:** `decode_token` Depends on every protected route; `restaurantId` from JWT scopes all queries
- **DB:** SQLAlchemy ORM with `SessionLocal`; raw SQL only in complex forecast accuracy queries
- **Soft delete:** `is_active = 0` on ingredient and menu — never hard-delete
- **Forecasting:** `app.forecasting.run_forecast_job` lazily imports the PyMC model so the API starts fast
- **Passwords:** bcrypt-hashed; legacy plain-text rows are upgraded on next login
- **Timezone:** All datetimes stored UTC; scheduler and display convert to Asia/Bangkok
- **Intake auth:** API key via `X-API-Key` header (`intake/app/auth.py`)
- **Rate limiting:** Nginx limits `/api/*` to 30 req/min, general to 60 req/min per IP

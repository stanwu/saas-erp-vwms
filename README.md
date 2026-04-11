# VWMS — Virtual Warehouse Management System

**虛擬倉儲管理系統** | FastAPI + SQLAlchemy + Bootstrap 5.3

---

## Features

- **Multi-tier Warehouses** — region warehouses with sub micro-warehouses (`parent_id` self-ref)
- **Virtual Stock Pools** — aggregate inventory across selected warehouses without duplicating stock records
- **Loan System (借調)** — borrow/return stock between warehouses with tracking and overdue alerts
- **3PL Consignment** — manage partner-consigned inventory with line-level tracking and settlement
- **Role-based Access** — `admin` / `warehouse_manager` / `staff` / `partner`
- **Bilingual UI** — `zh_TW` / `en`, toggle in navbar

---

## Quick Start

### Local Development

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env   # edit as needed

uvicorn app.main:app --reload
```

Visit `http://localhost:8000/login` and log in with the default admin credentials set in `.env`.

### Docker

```bash
docker compose up --build
```

App available at `http://localhost:8002`.

---

## Environment Variables

See `.env.example` for all supported variables (prefixed `VWMS_`).

| Variable | Default | Description |
|---|---|---|
| `VWMS_SECRET_KEY` | `dev-secret-key` | Session signing key |
| `VWMS_CSRF_SECRET` | `dev-csrf-secret` | CSRF token secret |
| `VWMS_DATABASE_URL` | `sqlite:///./erp_vwms.db` | Database URL |
| `VWMS_ADMIN_USERNAME` | `admin` | Bootstrap admin username |
| `VWMS_ADMIN_PASSWORD` | `admin@12345` | Bootstrap admin password |
| `VWMS_DEFAULT_LANG` | `zh_TW` | Default UI language |

---

## Architecture

```
app/
├── main.py           — FastAPI app + router wiring
├── models.py         — SQLAlchemy models (12 tables)
├── services.py       — Business logic (TODO stubs — phase 2)
├── dependencies.py   — Auth, CSRF, flash, template context
├── i18n.py           — Bilingual dict + t() translator
├── bootstrap.py      — DB init + seed admin user
├── routers/          — 11 route modules
└── templates/        — Jinja2 + Bootstrap 5.3 HTML
```

---

## Modules

| Module | Path | Description |
|---|---|---|
| Auth | `/login` | Session login/logout + language toggle |
| Dashboard | `/dashboard` | KPI cards, overdue loans, low stock alerts |
| Warehouses | `/warehouses` | Multi-tier warehouse CRUD |
| Virtual Warehouses | `/virtual-warehouses` | Virtual pool CRUD + member management |
| Products | `/products` | Product & category management |
| Stock | `/stock` | Cross-warehouse stock view |
| Movements | `/movements` | Inventory movement log |
| Loans | `/loans` | Borrow/return system |
| Partners | `/partners` | 3PL partner management |
| Consignments | `/consignments` | Consignment tracking |
| Users | `/users` | User management (admin only) |

---

## Status

**Phase 1 (complete):** Full UI scaffold — all routes, templates, and models are wired up. Router handlers return empty stub data so all pages render without errors.

**Phase 2 (next):** Implement business logic in `services.py` and all router handlers (marked `# TODO: implement`).

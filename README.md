# ERP VWMS - Virtual Warehouse Management System

[Download Latest Release ZIP](https://github.com/stanwu/saas-erp-vwms/releases/latest)

[![Download Release](https://img.shields.io/badge/Download-Latest%20Release-0ea5e9)](https://github.com/stanwu/saas-erp-vwms/releases/latest)
[![GitHub Release](https://img.shields.io/github/v/release/stanwu/saas-erp-vwms)](https://github.com/stanwu/saas-erp-vwms/releases/latest)
[![Demo Data Included](https://img.shields.io/badge/Demo%20Data-Included-16a34a)](https://github.com/stanwu/saas-erp-vwms/releases/latest)
[![Ready to Try](https://img.shields.io/badge/Ready%20to%20Try-Zip%20Includes%20Sample%20Data-f59e0b)](https://github.com/stanwu/saas-erp-vwms/releases/latest)

A lightweight virtual warehouse management system built with **FastAPI + SQLite**. It manages multi-tier warehouses, virtual stock pools, cross-warehouse stock views, stock movements, inter-warehouse loans, 3PL consignment inventory, and role-based access for warehouse teams and partners.

This project was substantially implemented and documented with Codex.

[![Status: WIP](https://img.shields.io/badge/status-WIP-orange)](https://github.com/stanwu/saas-erp-vwms)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.116-green)](https://fastapi.tiangolo.com/)

---

## Features

| Module | Features |
|------|------|
| Warehouse Management | Multi-tier regional and micro warehouse CRUD, parent-child warehouse structure, capacity and active status |
| Virtual Stock Pools | Pool member management, stock aggregation across physical warehouses, no duplicate stock records |
| Product Management | SKU master data, categories, unit, cost, reorder point, expiration warning days, expiration date, custom storage method |
| Stock View | Cross-warehouse stock levels, virtual pool stock totals, warehouse/category/search filtering, low-stock detection |
| Movement Log | Inbound, outbound, adjustments, transfers, loan movements, and consignment movements with stock-level synchronization |
| Stock Loans | Borrow, partial return, full return, cancel, overdue alerts, source and destination warehouse tracking |
| 3PL Partners | Partner master data for 3PL, supplier, or hybrid logistics partners |
| Consignments | Consignment header and line tracking, consigned and consumed quantity, settlement and cancellation flows |
| User Management | Session auth, CSRF protection, admin / warehouse manager / staff / partner roles |
| Bilingual UI | Traditional Chinese and English interface with session-based language switching |

---

## Screenshots

### Login

Secure session login with CSRF-protected form handling.

![Login Page](docs/screenshots/01_login.png)

### Dashboard

Operational overview for active products, movement volume, low-stock alerts, active loans, overdue loans, and recent movements.

![Dashboard](docs/screenshots/02_dashboard.png)

### Warehouse Management

Browse top-level and child warehouses, locations, capacity, active status, and hierarchy.

![Warehouses](docs/screenshots/03_warehouses_list.png)

### Warehouse Detail

Inspect a warehouse profile, child warehouses, and stock held in that warehouse.

![Warehouse Detail](docs/screenshots/04_warehouse_detail.png)

### Virtual Stock Pools

Manage virtual warehouse pools that aggregate stock across selected member warehouses.

![Virtual Warehouses](docs/screenshots/05_virtual_warehouses_list.png)

### Virtual Pool Detail

Review pool membership and aggregated product quantities without duplicating inventory records.

![Virtual Warehouse Detail](docs/screenshots/06_virtual_warehouse_detail.png)

### Product Management

Manage SKU master data with category, unit, cost, reorder point, expiration controls, and custom storage method.

![Product List](docs/screenshots/07_products_list.png)

### Create Product

Create items with operational fields, including expiration warning days, expiration date, and user-defined storage handling.

![Create Product](docs/screenshots/08_product_new.png)

### Product Detail

Review product metadata, expiration status, storage method, stock by warehouse, and recent movement history.

![Product Detail](docs/screenshots/09_product_detail.png)

### Stock View

Search and filter stock by warehouse or virtual pool, with low-stock visibility across the network.

![Stock View](docs/screenshots/10_stock_view.png)

### Movement Log

Audit stock changes from manual operations, transfers, loan flows, and consignment workflows.

![Movements](docs/screenshots/11_movements_list.png)

### Stock Loans

Track inter-warehouse borrowing across active, partial returned, fully returned, cancelled, and overdue states.

![Stock Loans](docs/screenshots/12_loans_list.png)

### Loan Detail

Review loan source, destination, quantity borrowed, returned quantity, expected return date, and available actions.

![Loan Detail](docs/screenshots/13_loan_detail.png)

### 3PL Partners

Maintain 3PL, supplier, and hybrid partner records with contact details.

![Partners](docs/screenshots/14_partners_list.png)

### Consignments

Track 3PL consignment headers, partner, warehouse, line count, status, and creation date.

![Consignments](docs/screenshots/15_consignments_list.png)

### Consignment Detail

Manage consignment lines, consigned quantity, consumed quantity, remaining quantity, settlement, and cancellation.

![Consignment Detail](docs/screenshots/16_consignment_detail.png)

### User Management

Admins can manage users, roles, active status, assigned warehouse, and assigned partner.

![Users](docs/screenshots/17_users_list.png)

---

## Quick Start

### Requirements

- Python 3.12+
- Docker (optional)

### Installation

```bash
git clone https://github.com/stanwu/saas-erp-vwms.git
cd saas-erp-vwms

python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open your browser and go to **http://localhost:8000/login**

### Docker Compose

```bash
docker compose up -d
```

The application will be available at **http://localhost:8002/login**.

### Default Accounts

| Username | Password | Role |
|------|------|------|
| `admin` | `admin@12345` | Admin |
| `manager` | `password` | Warehouse Manager |
| `central_manager` | `password` | Warehouse Manager |
| `staff` | `password` | Staff |
| `partner` | `password` | 3PL Partner |
| `supplier_partner` | `password` | Partner |

> **Important:** Change default passwords before using the system with real data.

### Optional Demo Data

```bash
.venv/bin/python scripts/seed_demo_data.py
```

This populates the local database with demo warehouses, virtual pools, products, stock levels, inventory movements, stock loans, partners, and consignments used in the README screenshots.

### Release Zip

GitHub Releases can attach a product-only zip bundle built by CI. The release package excludes repository engineering files such as `.git`, tests, and local tooling, and includes a seeded `erp_vwms.db` so first-time users immediately see demo warehouse operations after launch.

### Environment Variables

| Variable | Default | Description |
|------|--------|------|
| `VWMS_APP_NAME` | `ERP VWMS` | Application display name |
| `VWMS_SECRET_KEY` | `dev-secret-key-change-in-prod` | Session encryption key, must be changed in production |
| `VWMS_CSRF_SECRET` | `csrf-secret-change-in-prod` | CSRF signing key, must be changed in production |
| `VWMS_DATABASE_URL` | `sqlite:///./erp_vwms.db` | Database connection string |
| `VWMS_ADMIN_USERNAME` | `admin` | Initial admin username |
| `VWMS_ADMIN_PASSWORD` | `admin@12345` | Initial admin password |
| `VWMS_SEED_DEMO_DATA` | `true` | Seed demo data on startup |
| `VWMS_ENV` | `development` | Runtime environment |

---

## Demo Data Coverage

The seeded demo dataset is designed so every major module has meaningful records to inspect:

| Area | Demo Coverage |
|------|------|
| Warehouses | 6 warehouses, including regional warehouses and micro warehouses |
| Virtual Pools | 3 pools with 9 member relationships |
| Products | 6 products across 4 categories, including normal, expiring-soon, and expired examples |
| Stock Levels | 30 stock rows across products and warehouses |
| Movements | 19 movements covering inbound, outbound, adjustments, transfers, loans, and consignments |
| Stock Loans | 4 loans covering active, partial returned, fully returned, and cancelled statuses |
| Partners | 3 partners covering 3PL, supplier, and hybrid partner types |
| Consignments | 2 consignments with 4 lines covering active and settled statuses |
| Users | 6 users across admin, warehouse manager, staff, and partner roles |

---

## Architecture

```
saas-erp-vwms/
├── app/
│   ├── main.py                    # FastAPI app entry point
│   ├── config.py                  # Settings (VWMS_* env vars)
│   ├── database.py                # SQLAlchemy engine, Base, sessions
│   ├── models.py                  # ORM models
│   ├── security.py                # Password hashing (bcrypt)
│   ├── dependencies.py            # Auth, CSRF, flash messages
│   ├── services.py                # Business logic layer
│   ├── bootstrap.py               # DB init + initial seed
│   ├── demo_seed.py               # Demo data factory
│   ├── i18n.py                    # Bilingual translations
│   ├── routers/                   # One router per domain module
│   │   ├── auth.py
│   │   ├── dashboard.py
│   │   ├── warehouses.py
│   │   ├── virtual_warehouses.py
│   │   ├── products.py
│   │   ├── stock.py
│   │   ├── movements.py
│   │   ├── loans.py
│   │   ├── partners.py
│   │   ├── consignments.py
│   │   └── users.py
│   ├── static/
│   │   └── styles.css
│   └── templates/                 # Jinja2 HTML templates
├── docs/
│   └── screenshots/               # README screenshots
├── scripts/
│   ├── build_release_bundle.py
│   ├── check_sensitive_data.py
│   ├── seed_demo_data.py
│   └── mysql_to_sqlite.pl
├── tests/
│   ├── __init__.py
│   └── test_placeholder.py
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .github/workflows/release-bundle.yml
├── .pre-commit-config.yaml
└── LICENSE
```

---

## Workflow

### Warehouse Setup

1. Create top-level regional warehouses such as north, central, or south hubs.
2. Add micro warehouses as child warehouses through the parent warehouse field.
3. Assign warehouse managers to the warehouses they operate.

### Virtual Pool Setup

1. Create a virtual warehouse pool for a business region or service network.
2. Add physical member warehouses to the pool.
3. Open the pool detail page to review aggregated stock by SKU.

### Product and Stock Setup

1. Create categories and product master records.
2. Set reorder points, expiration warning days, expiration dates, and custom storage methods.
3. Use movements to receive, issue, transfer, or adjust stock.
4. Use the stock view to check warehouse-level or virtual-pool inventory.

### Loan Operations

1. Create a stock loan from one warehouse to another.
2. Record partial or full returns from the loan detail screen.
3. Monitor overdue loans from the dashboard.
4. Cancel only active loans that have no returns.

### 3PL Consignment Operations

1. Create a partner record for the 3PL or supplier.
2. Create a consignment header for the partner and warehouse.
3. Add product lines to record consigned stock.
4. Settle active consignments to consume remaining quantities and record outbound movements.

---

## Data Model

### Core Tables

| Table | Purpose |
|-------|---------|
| `users` | Login accounts, role, assigned warehouse, assigned partner |
| `categories` | Product categories |
| `products` | SKU master data, expiry warning, expiration date, storage method |
| `warehouses` | Physical warehouse hierarchy through `parent_id` |
| `stock_levels` | Product quantity by warehouse |
| `inventory_movements` | Auditable stock movement log |

### VWMS-Specific Tables

| Table | Purpose |
|-------|---------|
| `virtual_warehouses` | Named virtual stock pools |
| `virtual_warehouse_members` | Physical warehouse membership in virtual pools |
| `stock_loans` | Inter-warehouse borrowing and return tracking |
| `partners` | 3PL, supplier, and hybrid partner master |
| `consignments` | 3PL consignment headers |
| `consignment_lines` | Product lines and consumed quantity for consignments |

---

## Development

### Tests

```bash
.venv/bin/python -m pytest
```

### Release Bundle

```bash
.venv/bin/python scripts/build_release_bundle.py
```

The generated zip is written to `dist/`.

### Screenshot Capture

Screenshots in this README were captured after login with local headless Chrome:

```bash
VWMS_SCREENSHOT_BASE=http://127.0.0.1:8000 /path/to/python-with-playwright scripts/screenshot.py
```

The script verifies that each protected page is authenticated before capture so screenshots do not accidentally show the login page.

---

## License

MIT License. See [LICENSE](LICENSE).

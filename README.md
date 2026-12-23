# StockGuard

StockGuard is a Django-based inventory system that stops small retailers from overselling and warns them before items run out.

## The problem

Shops that sell in store and online often track stock in spreadsheets or separate tools. That leads to three recurring problems:

- **Overselling:** two customers buy the last item at the same moment.
- **Stock-outs:** popular items run out before anyone notices.
- **No history:** nobody can explain why a stock count changed.

StockGuard keeps one reliable stock count, rejects orders that would push stock below zero, warns staff when an item is running low, and records every change.

## Status

| Feature | Status |
|---|---|
| Products, warehouses, stock levels, orders, stock movements (Django admin) | Done |
| Order service with row locking and duplicate protection | Done |
| Order API (`POST /api/orders/`) | Done |
| CI: ruff, pytest and GitHub Actions on PostgreSQL | Done |
| Low-stock alerts (`check_low_stock` command) | Done |
| Staff dashboard with menu, pie chart and bar chart | Done |
| API authentication (one token per client) | Done |
| Deployment | Planned (next) |
| Screenshots, architecture diagram, demo video | Planned |

## Tech stack

- Python 3.12
- Django 6.1 and Django REST Framework
- PostgreSQL 17
- pytest, pytest-django and ruff
- GitHub Actions

## How it works

### Data model

| Model | Purpose |
|---|---|
| `Product` | A sellable item with a SKU and a reorder level |
| `Warehouse` | A place that holds stock |
| `StockLevel` | Quantity of one product in one warehouse (one row per pair, never negative) |
| `Order` | A customer order, identified by a unique `reference` |
| `StockMovement` | An audit record for every stock change |
| `LowStockAlert` | A warning raised when a stock level reaches its product's reorder level |

### Design decisions

- **Row locking:** `place_order` locks the stock row with `select_for_update` inside a transaction. Concurrent orders for the same item run one after another, so they cannot both take the last unit.
- **Idempotent orders:** each order has a unique `reference`. The service checks for an existing order after taking the lock, so a repeated request returns the original order and reduces stock only once.
- **Audit trail:** the order, the stock change and the `StockMovement` are written in one transaction, so all three succeed or none do.
- **One open alert per item:** a partial unique constraint allows only one unresolved `LowStockAlert` per stock level, so overlapping checks cannot create duplicates. An alert is resolved automatically when stock recovers, and a later drop opens a new one.
- **Authenticated API:** the order view requires a token (`Authorization: Token <key>`). Each client gets its own token, which can be revoked by deleting it in the admin. A staff session alone does not authenticate API calls.
- **Database constraints:** a unique constraint on product and warehouse, a positive-quantity check on orders, and unsigned quantity fields back up the application code.

## Getting started (Windows, PowerShell)

### Prerequisites

- Python 3.12 (`py -3.12 --version`)
- PostgreSQL 14 or newer, running locally
- Git

### Setup

```powershell
git clone https://github.com/sabanak/stockguard.git
cd stockguard
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

### Create the database

```powershell
& "C:\Program Files\PostgreSQL\17\bin\psql.exe" -U postgres
```

```sql
CREATE USER stockguard WITH PASSWORD 'stockguard';
CREATE DATABASE stockguard OWNER stockguard;
ALTER USER stockguard CREATEDB;
\q
```

`CREATEDB` is needed because pytest creates its own test database. These credentials are for local development only.

### Configure the environment

Copy `.env.example` to `.env` and fill it in:

```
SECRET_KEY='generate-your-own'
DEBUG=True
DB_NAME=stockguard
DB_USER=stockguard
DB_PASSWORD=stockguard
DB_HOST=localhost
DB_PORT=5432
```

Generate a secret key with:

```powershell
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Never commit `.env`.

### Run it

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Open `http://127.0.0.1:8000/admin` and add a warehouse, a product and a stock level.

## API

### `POST /api/orders/`

Places an order and reduces stock.

Every request needs a token in the `Authorization` header:

```
Authorization: Token <your-token>
```

Create a user and a token for each client in the admin (**Tokens**) or with `python manage.py drf_create_token <username>`. Requests without a valid token get `401 Unauthorized`.

Request:

```json
{
  "reference": "ORD-1001",
  "product_id": 1,
  "warehouse_id": 1,
  "quantity": 2
}
```

| Status | Meaning |
|---|---|
| `201 Created` | New order placed, stock reduced |
| `200 OK` | This `reference` was already processed, stock unchanged |
| `409 Conflict` | Not enough stock |
| `404 Not Found` | No stock record for that product and warehouse |
| `400 Bad Request` | Invalid input, for example a quantity of 0 |
| `401 Unauthorized` | Missing or invalid token |

A repeated `reference` returns the original order, even if the second request had different details.

Example:

```powershell
$token = "paste-your-token-here"
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/orders/ -ContentType "application/json" -Headers @{Authorization="Token $token"} -Body '{"reference":"ORD-1001","product_id":1,"warehouse_id":1,"quantity":2}'
```

## Low-stock alerts

A stock level is **low** when its quantity is at or below the product's reorder level. The `check_low_stock` command compares every stock level with its reorder level:

```powershell
python manage.py check_low_stock
```

```
Opened 1 alert(s), resolved 0.
```

- It opens one alert for each low item that has no open alert.
- It resolves open alerts for items whose stock has recovered.
- Running it again changes nothing, so it is safe to schedule.

Alerts appear in the Django admin under **Low stock alerts** and on the dashboard. To check automatically, run the command on a schedule (see [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md)).

## Dashboard

Staff open `/dashboard/` (login required) to see the state of the stock at a glance:

- **Menu:** a sidebar that jumps to Overview, Charts, Alerts and All stock, shows the number of open alerts, and links to Products, Stock levels, Orders and the admin.
- **Summary:** counters for stock lines, items that are low right now, and open alerts.
- **Pie chart:** the share of stock lines that are healthy and the share that are low.
- **Bar chart:** the eight stock lines closest to running out, showing quantity against the reorder level. Red bars are at or below their reorder level.
- **Open alerts:** a table of unresolved alerts with the quantity when each was raised.
- **All stock levels:** every product and warehouse with a LOW STOCK or HEALTHY badge.

The page reloads every 10 seconds and follows the system's light or dark mode. Anonymous visitors are redirected to the admin login. The badges and charts are calculated live, while the open alerts table updates whenever `check_low_stock` runs.

## Testing and quality

```powershell
pytest              # run all tests
ruff check .        # lint
ruff format --check .
```

The test suite covers the order service, the order API (including authentication), the alert check and the dashboard. It includes a concurrency test: 100 simultaneous orders for 10 units must produce exactly 10 successful orders and leave stock at zero. This test needs PostgreSQL, because SQLite does not provide the same row locking.

GitHub Actions runs ruff and pytest on every push to `main` and every pull request, against a PostgreSQL service container.

## Project structure

```
stockguard/
├── .github/workflows/ci.yml   # lint and test on every PR
├── config/                    # Django settings and root URLs
├── inventory/
│   ├── management/commands/
│   │   └── check_low_stock.py # opens and resolves low-stock alerts
│   ├── models.py              # data model
│   ├── services.py            # place_order: locking, idempotency, audit
│   ├── alerts.py              # low-stock check logic
│   ├── dashboard.py           # staff dashboard view
│   ├── templates/inventory/
│   │   └── dashboard.html     # dashboard page
│   ├── views.py               # order API view
│   ├── urls.py                # API routes
│   ├── admin.py
│   ├── conftest.py            # shared test fixtures
│   └── test_*.py              # tests
├── docs/DEVELOPMENT.md        # workflow, Git commands, troubleshooting
├── .env.example
├── pyproject.toml             # ruff settings
├── pytest.ini
└── requirements.txt
```

## Known limitations

- API tokens do not expire. Revoke one by deleting it in the admin, and serve the API over HTTPS.
- The bar chart shows only the eight riskiest stock lines. The table lists all of them.
- Charts are drawn with CSS, so they have no tooltips or zoom.
- Alerts are created when `check_low_stock` runs, not the moment stock drops.
- The dashboard reloads the page every 10 seconds. It is not a live push.
- Single-currency, single-tenant, with no payments or invoicing.

## Roadmap

1. Deployment: production settings, hosting and a scheduled stock check
2. Architecture diagram, screenshots and a short demo video

Further ideas: sales channel integrations (for example Shopify), reorder suggestions from sales history, and live updates with Django Channels.

## Contributing and development

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for the daily workflow, Git commands and troubleshooting.
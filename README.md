# StockGuard

StockGuard is a Django-based inventory system that stops small retailers from overselling and warns them before items run out.

## The problem

Shops that sell in store and online often track stock in spreadsheets or separate tools. That leads to three recurring problems:

- **Overselling:** two customers buy the last item at the same moment.
- **Stock-outs:** popular items run out before anyone notices.
- **No history:** nobody can explain why a stock count changed.

StockGuard keeps one reliable stock count, rejects orders that would push stock below zero, warns staff when an item is running low, and records every change.

## Features

| Feature | Status |
|---|---|
| Products, warehouses, stock levels, orders, stock movements (Django admin) | Done |
| Order service with row locking and duplicate protection | Done |
| Order API (`POST /api/orders/`) | Done |
| CI: ruff, pytest and GitHub Actions on PostgreSQL | Done |
| Low-stock alerts (`check_low_stock` command) | Done |
| Staff dashboard with menu, pie chart and bar chart | Done |
| Staff web app: New order, Products, Stock levels, Orders (partial loading) | Done |
| Order references unique per client | Done |
| Audit trail: every stock change has a reason and a user, and orders and movements are read-only in the admin | Done |
| Receive stock page: deliveries add stock safely and are recorded | Done |
| API authentication (one token per client) | Done |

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
| `Order` | A customer order, placed by a client (the API user or staff member) with a `reference` that is unique per client |
| `Delivery` | Stock received by a staff member, with a `reference` that is unique per user |
| `StockMovement` | An audit record for every stock change, with a reason (sale, delivery or correction) and the user responsible |
| `LowStockAlert` | A warning raised when a stock level reaches its product's reorder level |

### Design decisions

- **Row locking:** `place_order` locks the stock row with `select_for_update` inside a transaction. Concurrent orders for the same item run one after another, so they cannot both take the last unit.
- **Idempotent orders:** each order has a `reference` that is unique per client, enforced by a database constraint on client and reference. The service checks for an existing order after taking the lock, so a repeated request from the same client returns the original order and reduces stock only once. Two clients can use the same reference without affecting each other, and a same-moment clash on different stock lines is caught and answered with the winning order instead of an error.
- **Audit trail:** the order, the stock change and the `StockMovement` are written in one transaction, so all three succeed or none do. A manual quantity change in the admin is saved as a correction movement with the difference and the admin user. Orders and movements cannot be added, edited or deleted in the admin, and a stock level that has movements cannot be deleted.
- **One open alert per item:** a partial unique constraint allows only one unresolved `LowStockAlert` per stock level, so overlapping checks cannot create duplicates. An alert is resolved automatically when stock recovers, and a later drop opens a new one.
- **Idempotent deliveries:** each delivery has a reference that is unique per user, enforced by a database constraint, and the stock row is locked while it is added. A repeated submit never adds the stock twice, and simultaneous deliveries add up exactly.
- **Authenticated API:** the order view requires a token (`Authorization: Token <key>`). Each client gets its own token, which can be revoked by deleting it in the admin. A staff session alone does not authenticate API calls.
- **Database constraints:** a unique constraint on product and warehouse, a positive-quantity check on orders, and unsigned quantity fields back up the application code.

## Who does what

- **Staff** sign in with an account that has the staff flag. They use the staff web app (dashboard, New order, Receive stock, Products, Stock levels, Orders) and the admin site, where they manage products, warehouses and stock levels.
- **API clients** are accounts created for programs, such as a till or a website, each with its own token. They can only send orders to the order API.
- **The system** applies the same rules to every order. The `check_low_stock` command opens and resolves alerts when someone runs it.

There are no separate staff roles: any staff member can use the staff pages, and what they can do in the admin depends on the permissions they are given.

A **client** is the account that placed an order. A movement's **user** is the account responsible for that change to the stock number.

| What happened | Order's client | Movement reason | Movement's user |
|---|---|---|---|
| An API client sends an order with its token | that client | Sale | that client |
| A staff member uses New order | that staff member | Sale | that staff member |
| A staff member records a delivery on Receive stock | none | Delivery | that staff member |
| An admin changes a quantity in the admin | none | Correction | that admin |

```mermaid
flowchart TD
    staff["Staff<br/>people with a staff login"] --> admin["Admin site"]
    staff --> web["Staff web app"]
    client["API clients<br/>programs with a token"] --> api["Order API"]
    web --> order["place_order"]
    api --> order
    admin --> levels[("Stock levels")]
    admin --> moves[("Movements")]
    order --> levels
    order --> orders[("Orders")]
    order --> moves
    web --> receive["receive_stock"]
    receive --> levels
    receive --> deliveries[("Deliveries")]
    receive --> moves
    check["check_low_stock<br/>run by hand"] --> alerts[("Alerts")]
```

What happens when an order arrives:

```mermaid
flowchart TD
    start["Order arrives<br/>stock row is locked"] --> used{"Reference already used<br/>by this client?"}
    used -- yes --> earlier["Earlier order returned (200)<br/>stock unchanged"]
    used -- no --> enough{"Enough stock?"}
    enough -- no --> rejected["Rejected (409)<br/>nothing changes"]
    enough -- yes --> placed["Order placed (201)<br/>stock reduced, movement written"]
```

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

References are unique per client. A repeated `reference` from the same client returns that client's original order, even if the second request had different details.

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
- Running it again changes nothing.

Alerts appear in the Django admin under **Low stock alerts** and on the dashboard.

## Dashboard

Staff open `/dashboard/` (login required) to see the state of the stock at a glance:

- **Menu:** a sidebar that jumps to Overview, Charts, Alerts and All stock, shows the number of open alerts, and links to Products, Stock levels, Orders and the admin.
- **Summary:** counters for stock lines, items that are low right now, and open alerts.
- **Pie chart:** the share of stock lines that are healthy and the share that are low.
- **Bar chart:** the eight stock lines closest to running out, showing quantity against the reorder level. Red bars are at or below their reorder level.
- **Open alerts:** a table of unresolved alerts with the quantity when each was raised.
- **All stock levels:** every product and warehouse with a LOW STOCK or HEALTHY badge.

The page reloads every 10 seconds and follows the system's light or dark mode. Anonymous visitors are redirected to the admin login. The badges and charts are calculated live, while the open alerts table updates whenever `check_low_stock` runs.

## Staff web app

Staff sign in with their admin account and use the same layout and menu throughout:

- **Dashboard:** `/dashboard/`, described above.
- **New order:** `/orders/new/` places an order through the same `place_order` service as the API. Each form carries a unique reference, so a double click or refresh cannot place the order twice.
- **Receive stock:** `/receive/` adds delivered stock to a stock line. Each delivery has its own record and a unique reference, so a double click or refresh cannot add it twice.
- **Products, Stock levels, Orders:** `/products/`, `/stock/` and `/orders/` list the records, each with an **Open in admin** button.

Clicking a menu item loads only the page content and swaps it in, so the menu stays put and the browser's back button still works. The server sends a content-only fragment when the request carries the header `X-Partial: 1`, and the full page otherwise, so every page also works without JavaScript. The dashboard and list pages refresh themselves in the background, and the order form submits in the background and updates in place.

## Configuration

Values that could change live in one place, the `STOCKGUARD` block in `config/settings.py`, and each can be overridden with an environment variable. The code reads them through `inventory/config.py` and never falls back to a hidden default: a missing option raises an error.

| Option | Environment variable | Default | Used for |
|---|---|---|---|
| `SITE_NAME` | `STOCKGUARD_SITE_NAME` | `StockGuard` | Name in the menu and page titles |
| `CHART_ROWS` | `STOCKGUARD_CHART_ROWS` | `8` | Stock lines shown in the bar chart |
| `ORDER_LIST_LIMIT` | `STOCKGUARD_ORDER_LIST_LIMIT` | `100` | Orders listed on the Orders page |
| `RECENT_ORDERS` | `STOCKGUARD_RECENT_ORDERS` | `5` | Orders listed under New order |
| `DASHBOARD_REFRESH_SECONDS` | `STOCKGUARD_DASHBOARD_REFRESH_SECONDS` | `10` | How often the dashboard refreshes |
| `LIST_REFRESH_SECONDS` | `STOCKGUARD_LIST_REFRESH_SECONDS` | `30` | How often the record pages refresh |
| `REFERENCE_PREFIX` | `STOCKGUARD_REFERENCE_PREFIX` | `WEB` | Prefix of references made by New order |
| `REFERENCE_LENGTH` | `STOCKGUARD_REFERENCE_LENGTH` | `12` | Length of the random part of a reference |
| `DELIVERY_REFERENCE_PREFIX` | `STOCKGUARD_DELIVERY_REFERENCE_PREFIX` | `RCV` | Prefix of references made by Receive stock |
| `RECENT_DELIVERIES` | `STOCKGUARD_RECENT_DELIVERIES` | `5` | Deliveries listed under Receive stock |

Links are never typed into the code. Python builds them with `reverse()` and templates with `{% url %}`, and a test fails if application code contains a typed link. Percentages, bar widths and status labels are calculated in the views, not in the templates.

## Testing and quality

```powershell
pytest              # run all tests
ruff check .        # lint
ruff format --check .
```

The test suite covers the order service, the order API (including authentication), the alert check, the dashboard, the staff pages, the audit trail, deliveries and the configuration options. The shared fixtures generate unique names and users, and the API tests derive their quantities and totals from the starting stock. It includes a concurrency test: 100 simultaneous orders for 10 units must produce exactly 10 successful orders and leave stock at zero. This test needs PostgreSQL, because SQLite does not provide the same row locking.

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
│   ├── orders_ui.py           # New order page
│   ├── deliveries_ui.py       # Receive stock page
│   ├── lists.py               # Products, Stock levels and Orders pages
│   ├── forms.py               # order form
│   ├── pages.py               # full page or content-only fragment
│   ├── config.py              # reads options from settings
│   ├── status.py              # low/healthy status and percentages
│   ├── templates/inventory/   # base layout, pages and fragments
│   ├── views.py               # order API view
│   ├── urls.py                # API routes
│   ├── admin.py               # admin pages; orders and movements are read-only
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
- The partial loading script has no automated browser tests. The server side is tested.
- Orders cannot be cancelled or returned.
- Stock quantities can still be edited directly in the admin. Each edit is recorded as a correction, and the Receive stock page is the way to record a delivery.
- Stock movements can be viewed in the admin only, not in the staff web app.
- Orders and movements from before the audit trail have no recorded user.
- Alerts are created when `check_low_stock` runs, not the moment stock drops.
- The dashboard reloads the page every 10 seconds. It is not a live push.
- Single-currency, single-tenant, with no payments or invoicing.

## Contributing and development

See [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) for the daily workflow, Git commands and troubleshooting.
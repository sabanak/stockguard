# Development guide

How to work on StockGuard day to day: commands, Git workflow and fixes for problems already met on this project.

## Daily workflow

Every change goes through a short branch and a pull request, even when working alone.

```powershell
git switch main
git pull
git switch -c short-branch-name
# make changes
ruff check . --fix
ruff format .
pytest
git status
git add .
git commit -m "Clear message in the imperative"
git push -u origin short-branch-name
```

Then:

1. Open the pull request link that `git push` prints.
2. Check the **Files changed** tab. `.env`, `.venv` and `db.sqlite3` must never appear there.
3. Wait for the CI check to turn green. Do not merge on red.
4. Click **Merge pull request**, **Confirm merge**, then **Delete branch**.
5. Update your copy:

```powershell
git switch main
git pull
```

### Branch names

Short and descriptive, in lowercase with hyphens: `add-order-api`, `fix-ci`, `add-low-stock-alerts`.

### Commit messages

One line, imperative, specific: `Add order service with row locking`, not `changes` or `fixed stuff`.

## Git command reference

### Starting

```powershell
git clone https://github.com/sabanak/stockguard.git   # copy the repo
cd stockguard
git status                                            # what changed?
git branch                                            # list branches
git branch --show-current                             # which branch am I on?
```

### Branches

```powershell
git switch -c new-branch        # create and switch
git switch main                 # switch to an existing branch
git branch -d old-branch        # delete a merged branch
git branch -D old-branch        # force-delete (loses unmerged work)
git push origin --delete old-branch   # delete on GitHub
```

A branch cannot be deleted while it is checked out. Switch to `main` first.

### Saving work

```powershell
git add .                       # stage everything
git add path\to\file.py         # stage one file
git commit -m "Message"         # save a snapshot
git push -u origin branch-name  # first push of a branch
git push                        # later pushes
git pull                        # get the latest changes
```

### Looking around

```powershell
git log --oneline -5            # last 5 commits
git log --oneline main..branch  # commits a branch has beyond main
git diff                        # unstaged changes
git diff main branch --stat     # files that differ between two branches
git show --stat HEAD            # files in the latest commit
git ls-files                    # files Git tracks
git check-ignore -v file        # is this file ignored, and by which rule?
```

### Undoing things

```powershell
git restore file.py             # discard unsaved changes to a file
git restore --staged file.py    # unstage a file, keep the changes
git reset --soft HEAD~1         # undo the last commit, keep the changes
git stash                       # set changes aside temporarily
git stash pop                   # bring them back
```

### Stop tracking a file but keep it on disk

```powershell
git rm -r --cached .vscode
git commit -m "Stop tracking .vscode"
```

Also make sure the path is listed in `.gitignore`. Adding it there alone does not untrack a file that is already committed.

## Project commands

```powershell
.venv\Scripts\activate                 # activate the virtual environment
python manage.py runserver             # start the dev server
python manage.py makemigrations        # create migrations after model changes
python manage.py migrate               # apply migrations
python manage.py createsuperuser       # create an admin user
python manage.py check_low_stock       # open and resolve low-stock alerts
python manage.py drf_create_token NAME # create an API token for a user
python manage.py check                 # Django system check
python manage.py makemigrations --check --dry-run   # fail if a migration is missing
pytest -v                              # tests, verbose
ruff check . --fix                     # lint and auto-fix
ruff format .                          # format
```

Save dependencies after installing a package. In PowerShell, use this form, because the plain `>` redirect writes UTF-16 and breaks `pip install -r`:

```powershell
cmd /c "pip freeze > requirements.txt"
```

Commit new migration files together with the model change that created them.

## Low-stock alerts

`LowStockAlert` records a warning for a stock level whose quantity is at or below its product's reorder level. The logic lives in `inventory/alerts.py` and the command in `inventory/management/commands/check_low_stock.py`.

Try it by hand:

1. In the admin, set a stock quantity at or below the product's reorder level.
2. Run `python manage.py check_low_stock` and expect `Opened 1 alert(s), resolved 0.`
3. Run it again and expect `Opened 0 alert(s), resolved 0.`
4. Raise the quantity, run it once more and expect `resolved 1`.

## Dashboard

The page is served by `inventory/dashboard.py` and the template `inventory/templates/inventory/dashboard.html`, at `/dashboard/`. It needs a staff login, so sign in at `/admin` first.

The view sends these values to the template:

| Name | Meaning |
|---|---|
| `stock_levels` | Every stock level, each with an `is_low` flag |
| `alerts` | Open (unresolved) low-stock alerts |
| `low_count` | Stock lines at or below their reorder level |
| `healthy_count` | Stock lines above their reorder level |
| `chart_items` | The eight stock lines with the smallest margin above their reorder level |
| `chart_max` | The largest quantity or reorder level among the chart items, used to scale the bars |

The charts use only CSS, so there is no JavaScript library to maintain. The pie chart is a conic gradient, and the bar widths are calculated in the template with `widthratio`.

## Audit trail

Every change to a stock quantity creates a `StockMovement` with a signed `change`, a `reason` and the `user` responsible.

| Reason | Created by | User |
|---|---|---|
| `sale` | `place_order`, in the same transaction as the order | the account that placed the order |
| `delivery` | `receive_stock`, in the same transaction as the delivery record | the staff member who received it |
| `correction` | `StockLevelAdmin.save_model`, when a quantity is changed or a stock line is added in the admin | the admin user |

- The admin records a correction only when the quantity actually changes, using the difference. A new stock line records its opening quantity.
- `Order`, `Delivery` and `StockMovement` use `ReadOnlyAdmin`, so they cannot be added, changed or deleted in the admin. Their pages are view-only.
- `StockMovement.stock` is protected, so a stock level that has movements cannot be deleted.
- Movements created before the audit trail have the reason `sale` and no user.

To add a new reason: add it to `StockMovement.Reason`, create a migration, set it where the stock change happens, and add a test in `test_audit.py`.

## Rules for application code

- **No typed links.** Use `reverse("name")` in Python and `{% url 'name' %}` in templates. `test_no_hardcoded_links.py` fails if a link such as `/admin/` is typed into application code.
- **No tunable values in logic.** Read them with `option("NAME")` from `inventory/config.py`. To add one, add it to the `STOCKGUARD` block in `config/settings.py` with an environment variable, document it in the README table, and add a test in `test_config.py`.
- **Calculations belong in views.** Templates display values. Percentages, widths and status labels are computed in the view, with the status logic in `inventory/status.py`.
- **Dates use Django's locale formats,** such as `SHORT_DATETIME_FORMAT`, not typed patterns.
- **Every stock change is recorded.** Code that changes a quantity creates a `StockMovement` with a reason and the responsible user in the same transaction. Never update `StockLevel.quantity` without one.

## Staff pages and partial loading

`inventory/base.html` holds the layout, all styles and the navigation script. Page templates extend `{{ base_template }}`, which the `render_page` helper in `inventory/pages.py` sets:

- A normal request gets `base.html`, so the full page renders.
- A request with the header `X-Partial: 1` gets `_partial.html`, so only the page content is returned, together with an `X-Title` header for the browser tab and `Vary: X-Partial` so caches keep the two apart.

To add a page: write a view that calls `render_page`, add a template that extends `base_template`, add the route in `config/urls.py`, and add a menu link with the `data-nav` attribute so the script loads it in place. A `data-refresh="N"` attribute on the page's outer element makes it refresh every N seconds.

The order and delivery forms are separate fragments, `_order_panel.html` and `_delivery_panel.html`. The script in `base.html` submits any element marked `data-panel` in the background and shows the button's `data-busy` text while it waits. A background `POST` with `X-Partial: 1` returns just that panel.

## API authentication

The order API uses DRF token authentication. `OrderView` sets `authentication_classes` and `permission_classes` explicitly, and `REST_FRAMEWORK` in `config/settings.py` sets the same defaults for any new view.

Create a client token:

1. In `/admin`, add a user for the client (no staff rights needed).
2. Open **Tokens**, add one for that user, or run `python manage.py drf_create_token <username>`.
3. The client sends `Authorization: Token <key>` with every request.

To revoke access, delete the token in the admin. Tokens do not expire, so only serve the API over HTTPS.

## Verifying that everything works

Run this after any significant change, and before a demo.

### Automated checks

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
ruff check .
ruff format --check .
pytest -v
```

Expected: no issues, no changes detected, all files formatted, and every test passing.

### Manual walk-through

Start the server with `python manage.py runserver`, then:

1. **Data:** in `/admin`, make sure a warehouse, a product (reorder level 3) and a stock level (quantity 10) exist.
2. **Order:** `POST /api/orders/` with a valid `Authorization: Token <key>` header and a new `reference` returns `201`, and the stock quantity drops in the admin.
3. **Duplicate:** send the same `reference` again. It returns `200` and stock does not change.
4. **Too many:** order more than is in stock. It returns `409` and stock does not change.
5. **Bad input:** a quantity of `0` returns `400`, and an unknown `product_id` returns `404`.
6. **Audit:** the admin shows one `Order` and one `StockMovement` for the successful order.
7. **Low stock:** order until quantity is at or below the reorder level. On the dashboard (`/dashboard/`) the row shows **LOW** after the next refresh.
8. **Alert:** run `python manage.py check_low_stock`. It prints `Opened 1 alert(s), resolved 0.` and the alert appears on the dashboard. Running it again opens nothing new.
9. **Recovery:** raise the quantity in the admin and run `check_low_stock`. It reports `resolved 1` and the alert disappears from the dashboard.
10. **Access:** open `/dashboard/` in a private window while signed out. It redirects to the admin login.
11. **CI:** the latest run on `main` in the **Actions** tab has a green tick.
12. **Token:** the same request without the header, or with a wrong key, returns `401` and stock does not change.
13. **Menu:** click Overview, Charts, Alerts and All stock in the sidebar. The page scrolls to each section.
14. **Pie chart:** lower a stock level to its reorder level. A red slice appears and the legend counts update.
15. **Bar chart:** the lowest item appears first with a red bar, and the line marks its reorder level.
16. **Layout:** narrow the browser window. The sidebar shrinks to icons and the charts stack.
17. **References per client:** send the same `reference` with two different tokens. Both return `201` and both orders exist. Repeating it with the first token returns `200` and stock does not change.
18. **New order page:** place an order. The message appears without a page reload, stock in the dropdown drops, and the order shows under Recent orders.
19. **Menu:** click Products, Stock levels and Orders. The content swaps without a flash, the URL and highlight change, and the back button returns to the previous page.
20. **Background refresh:** change a stock quantity in the admin. The dashboard updates within 10 seconds without a reload.
21. **Correction:** under Stock movements in the admin, the change from step 20 appears with the reason Correction, the difference and your username.
22. **Sale:** place an order from New order or the API. A Sale movement appears with the account that placed it.
23. **Read-only:** Orders and Stock movements have no Add button, and an opened row has no Save or Delete button.
24. **History is protected:** deleting a stock level that has movements is refused.
25. **Receive stock:** receive a quantity. The message appears without a reload, the stock goes up, and the delivery shows under Recent deliveries.
26. **Delivery movement:** under Stock movements in the admin, a Delivery row appears with your username, and Deliveries is read-only.

## Secrets

- `SECRET_KEY` and database settings live in `.env`, which is ignored by Git.
- `.env.example` is committed and holds placeholders only.
- If a real secret is ever committed, treat it as leaked: generate a new one. Deleting it in a later commit does not remove it from history.
- CI uses a throwaway `SECRET_KEY` defined in `.github/workflows/ci.yml`. It is not a real secret.
- API tokens are credentials. Keep them out of chats, commits and screenshots, store them in a variable when testing (`$token = "..."`), and delete any token that has been exposed.

## CI

The workflow in `.github/workflows/ci.yml` runs on pushes to `main` and on pull requests:

1. Install dependencies from `requirements.txt`
2. `ruff check .`
3. `ruff format --check .`
4. `pytest` against a PostgreSQL service container

Reproduce it locally before pushing:

```powershell
pip install -r requirements.txt
ruff check .
ruff format --check .
pytest
```

When a run fails, open the run on the **Actions** tab, expand the step with the red cross and read the last lines.

## Not covered by automated tests

Known gaps, so nobody assumes they are verified:

- The navigation and form scripts in `base.html` (menu swapping, back button, background refresh, order form swap) have no browser tests. Known weaknesses: a slow refresh can overwrite a page you have since navigated to, and an error response could be swapped into the form.
- The same-moment duplicate (same client and reference, different stock lines) is tested by making the duplicate check miss once, not by a real parallel race.
- Two overlapping runs of `check_low_stock`.
- The setup steps in the README on a clean machine.
- Dark mode, small screens and screen readers, which were only checked by eye.

## Troubleshooting

### `git push` returns 403

The account signed in on this computer is not the owner of the repo. Open **Credential Manager**, then **Windows Credentials**, remove the `git:https://github.com` entry and push again. Sign in as the repo owner in the browser window.

### `could not create work tree dir ... Permission denied` on clone

The target folder is not writable for your user. Clone into a folder you own, for example `D:\dev`.

### `Rename from '.git/....lock' to '.git/...' failed`

Another program has a Git file open. Usually VS Code's background Git, antivirus scanning, or a sync tool.

1. Answer `n` at the prompt.
2. Close VS Code and other terminals.
3. With no Git command running, remove stale locks:
   ```powershell
   Remove-Item .git\HEAD.lock, .git\index.lock, .git\config.lock -ErrorAction SilentlyContinue
   ```
4. Exclude the project folder from antivirus real-time scanning and turn off `git.autofetch` in VS Code.

A push that printed `* [new branch] ...` before the error did reach GitHub. Only the local bookkeeping failed.

### `requirements.txt` shows as binary on GitHub

It was saved as UTF-16 by a PowerShell redirect. Recreate it with `cmd /c "pip freeze > requirements.txt"`.

### Ruff reports `E501` in `config/settings.py`

The root `pyproject.toml` must contain:

```toml
[tool.ruff.lint.per-file-ignores]
"**/settings.py" = ["E501"]
```

Make sure no second `pyproject.toml` or a `ruff.toml` overrides it.

### pytest crashes with an `INTERNALERROR` in `_pytest`

The Python install is too old for the pytest version. Use Python 3.12 or newer:

```powershell
deactivate
Remove-Item -Recurse -Force .venv
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On Windows, `python` runs the version on your PATH, while `py -3.12` selects a specific installed version.

### `permission denied to create database` when running pytest

Give the database user the right to create test databases:

```sql
ALTER USER stockguard CREATEDB;
```

### `connection refused` from Django

PostgreSQL is not running or `DB_PORT` is wrong. Check the service with `Get-Service *postgres*` and the port in `postgresql.conf`.

### `Unknown command: 'check_low_stock'`

Django cannot find the command. Check that the file is at `inventory/management/commands/check_low_stock.py` and that both the `management` and `commands` folders contain an empty `__init__.py`.

### `ImportError: cannot import name 'dashboard'`

`config/urls.py` imports a function that Python cannot find. The usual cause is an empty or unsaved `inventory/dashboard.py`. Check it with `Get-Content inventory\dashboard.py`, paste the view back in and save with `Ctrl+S`. Because Django loads `urls.py` on every request, this error makes every API test fail, not just the dashboard ones.

### `TemplateDoesNotExist: inventory/dashboard.html`

The template must be at `inventory/templates/inventory/dashboard.html`, which means a `templates` folder in the app and a second `inventory` folder inside it.

### `401` with "Authentication credentials were not provided"

The header must read `Authorization: Token <key>`, including the word `Token` and a space. A bare key is treated as no credentials. A staff login in the browser does not authenticate API calls.

### `ruff format --check` fails but the diff looks identical

The difference is invisible, usually line endings or a trailing newline in a pasted file. Run `ruff format .` and commit. A `.gitattributes` file containing `* text=auto eol=lf` keeps line endings consistent.

### Charts are empty or the pie is all one colour

The charts need at least one stock line. With none, the dashboard shows "nothing to chart". An all-green pie means no stock line is at or below its reorder level.

### Dashboard test fails on `HEALTHY` or `LOW STOCK`

The tests check the labels in the template. If you change the badge wording in `dashboard.html`, update `test_dashboard.py` to match.

### `NOT NULL constraint failed` on `reason`

The migration that adds `reason` and `user` was not applied (run `python manage.py migrate`), or code created a `StockMovement` without a reason. Every movement needs one.

### An order or movement cannot be edited in the admin

That is deliberate: both are read-only so the audit trail cannot be changed by hand. Stock quantities are changed on the stock level, which records a correction.

### `KeyError` for a `STOCKGUARD` option

`config/settings.py` is missing the `STOCKGUARD` block, or an option was added to the code without adding it to the block. Every option the code reads must exist there.

### `test_no_hardcoded_links` fails

The failure lists the files that contain a typed link. Replace it with `reverse()` in Python or `{% url %}` in a template.

### The menu reloads the whole page instead of swapping content

The navigation script did not run or the link lacks `data-nav`. Open the browser console for a script error, and check that the link in `base.html` has the `data-nav` attribute. The page still works, it just loads in full.

### A page looks unstyled

All styles live in `base.html`. Check that the file was replaced and that the page's template extends `base_template`.

### `NoReverseMatch` for `products`, `stock`, `orders`, `order-new` or `receive-stock`

The route is missing or named differently in `config/urls.py`. The menu uses these names.

### `IntegrityError` on `reference` after pulling the client change

The migration that makes references unique per client was not applied. Run `python manage.py migrate`.

### Checkout fails because `.vscode/settings.json` would be overwritten

Move the local copy aside, switch branches, then move it back:

```powershell
Move-Item .vscode\settings.json $env:TEMP\vscode-settings-backup.json
```

## Pull request checklist

- [ ] Branch is up to date with `main`
- [ ] `ruff check .`, `ruff format --check .` and `pytest` pass locally
- [ ] `python manage.py makemigrations --check --dry-run` reports no changes
- [ ] New or changed behaviour has a test
- [ ] No secrets, `.env`, `.venv` or `db.sqlite3` in **Files changed**
- [ ] README status table and project structure updated
- [ ] Dashboard opened in the browser (light and dark mode) after any template change
- [ ] CI is green before merging
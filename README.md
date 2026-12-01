# SP Enterprises – Live Business Management System
**MKT322 – Advanced Business Intelligence · CA 2 · Lovely Professional University**
MySQL + Python (Streamlit) management system built on the CA 1 coal-trading dataset (Bihar & Jharkhand).

## Features
| Module | What it does |
|---|---|
| Management Dashboard | The original CA 1 analytics dashboard (KPIs, filters, Plotly charts), now reading live from MySQL |
| Sales Management | Full CRUD on sales + payment record; live auto-calculated totals; search & filters |
| Customer / Supplier / Coal Inventory / Transportation | Full CRUD on each master table, safe-delete protection, performance charts |
| Payment Management | Filter collections, record/update payments with validation |
| Reports & Analytics | Live findings, customer/profit/collection reports, CSV export |

Every write is a single MySQL transaction, validated first, then the cache is cleared and the page reruns, so changes show instantly in every module and in the dashboard.

## Database design (normalised from the 37-column CA 1 file)
`customers`, `suppliers`, `transporters`, `coal_products` (masters) → `sales` (FKs to all four) → `payments` (1:1 with sales, FK, ON DELETE CASCADE).
`v_sales_clean` is a view exposing the **original 37 CA 1 column names**, which is why the CA 1 dashboard works unchanged. See `schema.sql`.
Imported: 1,200 sales, 60 customers, 15 suppliers, 12 transporters, 5 coal products. The CA 1 `sales_clean` table is never modified.

Data notes: the CSV's rupee symbol is stored as `?` and amounts use Indian grouping (`?3,39,900`); the importer strips both. Dates (`dd-mm-yyyy`) become DATE columns. 18 missing delivery dates (all Cancelled orders) and 321 missing payment dates (all Pending/Overdue/Cancelled) are kept as NULL, not filled.
**Additional design choices not in the data:** `coal_id` surrogate key; no stock-on-hand ledger exists in the data, so "Coal Inventory" manages the product catalogue and volumes traded.

## Project structure
```
app.py                 navigation entry point        schema.sql      MySQL schema + view
dashboard.py           CA 1 dashboard (preserved)    import_data.py  clean + import + verify
db.py  config.py       connection, cached loaders    crud.py         all create/update/delete
ui.py  utils.py        UI helpers / formatting       validators.py   validation + calculations
pages/                 modules 1-7                   tests/          unit tests
data/                  original CSV (unchanged)      .streamlit/secrets.toml.example
```

## Run locally on Windows with PyCharm
1. Install **Python 3.10+** and **MySQL Server 8.x** (keep the root password you choose).
2. PyCharm → *File ▸ Open* → select this folder. *Settings ▸ Project ▸ Python Interpreter ▸ Add ▸ Virtualenv*.
3. In the PyCharm **Terminal**: `pip install -r requirements.txt`
4. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and enter your MySQL password. (Create the folder in PyCharm if needed.)
5. Create the database once (Workbench or `mysql -u root -p`): `CREATE DATABASE sp_enterprises;`
6. Check the data (no DB needed): `python import_data.py --dry-run`
7. Import: `python import_data.py` – prints before/after row counts and a MySQL-vs-CSV comparison. Re-running never duplicates rows. `python import_data.py --verify` re-compares at any time.
8. Start the app: `streamlit run app.py` → opens http://localhost:8501.
9. Optional tests: `python tests/test_validators.py`.

## Deploy on Streamlit Community Cloud
Community Cloud cannot reach MySQL on your laptop, so you need a **cloud-hosted MySQL** (e.g. Aiven, TiDB Cloud, Railway – check each provider's current free-tier terms).
1. Create a MySQL service; note host, port, user, password, database name (and CA certificate if required).
2. Run the import against it: put those values in your local `secrets.toml`, then `python import_data.py`.
3. Push to GitHub: `git init`, `git add .`, `git commit -m "SP Enterprises CA2"`, create an empty GitHub repo, `git remote add origin <url>`, `git push -u origin main`. `.gitignore` keeps `secrets.toml` out.
4. On share.streamlit.io: *New app* → choose repo/branch → main file `app.py`.
5. *Advanced settings ▸ Secrets*: paste the `[mysql]` block from your secrets file. Deploy.
6. Copy the live URL into your submission and test Add / Edit / Delete on the live site.

## Security
Credentials live only in `secrets.toml` / Streamlit Secrets (git-ignored). All SQL uses bound parameters.

## Limitations
No user login/roles; payments are one summary record per sale (as in the data); the CA 1 data counts cancelled orders' full value as outstanding – preserved as is.

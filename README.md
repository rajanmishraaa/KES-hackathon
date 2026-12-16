# SecondServe Backend

FastAPI + SQLite backend for **SecondServe**, a surplus food rescue platform.

## Project Structure

```text
app/
  __init__.py
  db.py        # SQLite connection, schema, UTC/IST helpers, atomic hold expiry
  main.py      # FastAPI app and endpoints
  schemas.py   # Pydantic request/response models
seed.py        # Seeds 2 donors, 2 claimers, and 5 listings
tests/
  test_secondserve.py
requirements.txt
```

## Setup & Run

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload
```

## Environment Variables

- `HOLD_SECONDS` (default: `900` — 15 minutes): Maximum hold duration in seconds for a reserved claim.
- `SECONDSERVE_DB_PATH` (default: `secondserve.db`): Path to the SQLite database file.

## API Endpoints

- `POST /listings` — Create a surplus food listing (timestamps stored in UTC, returned in IST `+05:30`).
- `GET /listings` — List unexpired listings with remaining stock, sorted by `expires_at` ascending. Supports `diet` and `exclude_allergens` (comma-separated) query parameters.
- `POST /claims` — Atomically reserve portions (`UPDATE ... WHERE remaining >= qty AND expires_at > now`) and generate a one-time `pickup_code`. Returns `409` if stock is insufficient or listing expired.
- `POST /claims/verify` — Verify a `pickup_code` for a donor's listing; works once and only while `reserved`.
- `GET /stats` — Returns `meals_saved`, `meals_recovered_from_no_shows`, and `top_donors`.

## Running Tests

```powershell
.\venv\Scripts\pytest.exe -v
```

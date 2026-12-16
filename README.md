# SecondServe

Campus surplus food noticeboard built with FastAPI, SQLite, and plain HTML/CSS/JavaScript.

## Project Structure

```text
app/
  __init__.py
  db.py          # SQLite WAL connection, schema, UTC/IST helpers, atomic hold expiry
  main.py        # FastAPI app, REST endpoints, static UI serving
  parser.py      # Gemini 3.8 Flash structured extraction + 8s timeout + regex/empty fallback
  schemas.py     # Pydantic request/response models
  static/
    index.html   # 3-tab campus noticeboard UI (Find food, Donate food, Impact)
    styles.css   # Off-white paper style, deep green accent, responsive mobile layout
    app.js       # 5s live feed polling, 1s countdowns, demo user switcher
seed.py          # Seeds 2 donors, 2 claimers, and 5 future-dated listings
tests/
  conftest.py
  test_secondserve.py
requirements.txt
.env.example
```

## Setup and Run

1. Activate the virtual environment and install dependencies:
   ```powershell
   .\venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Configure `.env` (already ignored by `.gitignore`):
   ```env
   GEMINI_API_KEY=your_key_here
   GEMINI_MODEL=gemini-3.8-flash
   HOLD_SECONDS=900
   ```
   If `GEMINI_API_KEY` is blank or the Gemini call fails/times out (8s), the app falls back to the built-in regex/empty parser so donors can always post.
3. Seed sample data (2 donors, 2 claimers, 5 listings):
   ```powershell
   python seed.py
   ```
4. Start the server:
   ```powershell
   uvicorn app.main:app --reload
   ```
   Open `http://127.0.0.1:8000` in your browser.

## Run Tests

```powershell
.\venv\Scripts\pytest.exe -v
```

## 2-Minute Demo Script

1. **Setup for fast no-show demo (optional):** Set `HOLD_SECONDS=15` in `.env`, run `python seed.py`, and start `uvicorn app.main:app`.
2. **Find food (Claimer view):** Keep active user on `Aarav Sharma (claimer)`. Point out the sorted noticeboard feed (IST expiry times, live countdowns, 5-second refresh). Filter by `Veg` and check `Dairy` under Exclude allergens to show allergen-safe filtering (and unknown-allergen hiding).
3. **Reserve & pickup code:** Reserve 2 portions of an item. Highlight the generated 6-character `pickup_code` and the live `Hold: MM:SS` countdown under **Your reservations**.
4. **Donate food & AI extraction:** Switch active user to `Green Leaf Bistro (donor)` and open **Donate food**. Type `"40 veg thalis at Hall B, good till 4 pm"`, click **Extract details**, review/edit the populated fields, and click **Post listing**.
5. **Verify code:** Enter Aarav's `pickup_code` in **Verify pickup code** and click **Verify code** (show that a second attempt fails and another donor cannot verify it).
6. **No-Show Rescue & Impact:** Reserve another item as a claimer and let the 15-second hold expire; watch the portions automatically return to the feed. Open **Impact** to show **Meals saved**, **Meals recovered from no-shows**, and **Top donors**.

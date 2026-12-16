# SecondServe

Community surplus food sharing app connecting restaurants, bakeries, caterers, event halls, offices, and households with nearby NGOs, shelters, workers, students, and neighbours. Built with FastAPI, SQLite, and plain HTML/CSS/JavaScript.

## Project Structure

```text
app/
  __init__.py
  chat.py        # Groq openai/gpt-oss-120b assistant with live SQLite context + fallback
  db.py          # SQLite WAL connection, schema, UTC/IST helpers, atomic hold expiry
  main.py        # FastAPI app, REST endpoints, static UI serving
  parser.py      # Gemini / Groq structured extraction + 8s timeout + regex/empty fallback
  schemas.py     # Pydantic request/response models
  static/
    index.html   # Role-based UI (Claimer & Donor dashboards, bottom-right assistant)
    styles.css   # Vibrant food-market styling, responsive layout, scroll-aware header
    app.js       # 5s live feed polling, 1s countdowns, in-place DOM updates, demo switcher
    images/      # Local AI-generated food photography, logo, and covered container fallback
seed.py          # Seeds 2 donors, 2 claimers, and 5 future-dated listings across city locations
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
   GEMINI_API_KEY=
   GEMINI_MODEL=gemini-3.8-flash
   GROQ_API_KEY=your_groq_key_here
   GROQ_MODEL=openai/gpt-oss-120b
   GROQ_CHAT_MODEL=openai/gpt-oss-120b
   HOLD_SECONDS=900
   ```
   The parser uses Gemini if `GEMINI_API_KEY` is set, otherwise Groq if `GROQ_API_KEY` is set, and falls back to the built-in regex/empty parser on failure or timeout (8s) so donors can always post. The bottom-right **Ask SecondServe** assistant uses `GROQ_API_KEY` with `openai/gpt-oss-120b` (and falls back to live listing summaries if unconfigured).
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
2. **Find food (Claimer view):** Keep active user on `Asha Shelter Network (claimer)`. Point out **Ending soon** and **All available food** (IST expiry times, live countdowns, 5-second refresh). Filter by `Veg` and check `Nuts & peanuts` under Exclude allergens to show allergen-safe filtering (hiding cashews, peanuts, and unknown allergens).
3. **Reserve & pickup coupon:** Reserve 2 portions of an item. Highlight the celebration banner, generated 6-character `pickup_code`, and the live `Hold: MM:SS` countdown under **My reservations** (with in-page **Cancel reservation** support).
4. **Post food & AI extraction (Donor view):** Switch active user to `Spice Garden Restaurant (donor)` and open **Post food**. Type `"40 veg thalis at Bandra West, good till 6 pm"`, click **Extract details**, review/edit the populated fields, and click **Post listing**.
5. **Verify pickup:** Open **Verify pickup**, enter Asha Shelter Network's `pickup_code`, and click **Verify code** (show that a second attempt fails and another donor cannot verify it).
6. **No-Show Rescue & Impact:** Reserve another item as a claimer and let the 15-second hold expire; watch the portions automatically return to the feed. Switch back to a claimer and open **Impact** to show **Meals saved**, **Meals recovered from no-shows**, and **Top donors**.

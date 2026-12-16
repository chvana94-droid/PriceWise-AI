# Predictive Decision Support for E-Commerce Price Drops

**Application Name:** PriceWise AI  
**Tagline:** Predict. Track. Save.  
**Domain:** Artificial Intelligence and Machine Learning  

> **Data Honesty Notice:** PriceWise AI uses synthetic demonstration price data generated for training and demonstration — not live marketplace prices. All prices are displayed in Indian Rupees (₹).

## Build Status (Stages 1–10 Complete)
- **Stages 1–3:** Project structure, Flask application factory, `₹` formatting, 18-product catalogue + unique local images, 8 SQLite ORM tables, 13,140-row synthetic dataset, CSV importer (`actual_import`), and interactive historical charts.
- **Stages 4–6:** Leakage-free ML feature engineering, chronological training/evaluation (`best_model_h7/15/30.joblib`), 7/15/30-day predictions with confidence intervals & fallback, interactive forecast charts, and transparent rule-based buying recommendations.
- **Stage 7:** User authentication (register/login/logout/profile) with Werkzeug password hashing, CSRF protection, login rate-limiting, per-user Wishlist with AJAX heart toggle & non-AJAX fallback, target-price tracking, and potential INR savings.
- **Stage 8:** Price Alerts CRUD & per-alert trigger preferences (`TARGET_REACHED`, `ACTUAL_DROP`, `PREDICTED_DROP`), TLS SMTP email service with separate templates, duplicate prevention (`dedupe_key`, `last_notified_price`) & `SENT`/`FAILED`/`SKIPPED` logging, APScheduler background checks, Profile test-email button, and web Demo Price-Change Simulator.
- **Stage 9:** Side-by-side Product Comparison (`/compare`), interactive INR Savings Calculator (`/calculator`), Price Drop & Sale Calendar (`/calendar`), and expanded Executive KPI + ML Analytics Dashboard (`/dashboard`).
- **Stage 10:** End-to-end integration tests across all stages using isolated in-memory SQLite and mocked SMTP.

## Dataset & Real CSV Import
> Synthetic demonstration data generated for training and demo; not real marketplace prices.

To import authorized real historical price data in INR without modifying code:
```powershell
python -m app.price_sources.csv_import path\to\your_real_prices.csv
```
Required columns: `date` (`YYYY-MM-DD`), `price_inr` (`> 0`), and either `product_id` or `sku` (optional: `discount_pct`, `seller`, `demand_indicator`). Imported rows are tagged `data_source='actual_import'`.

## Email Alerts & `.env` Configuration (Stage 8)
Copy `.env.example` to `.env` (never commit `.env` to Git):
- Set `SECRET_KEY` to a random string.
- Set `SMTP_HOST=smtp.gmail.com`, `SMTP_PORT=587`, `SMTP_USERNAME`, and a Gmail App Password in `SMTP_PASSWORD`.
- If SMTP credentials are omitted, PriceWise AI runs safely and logs alert notifications as `SKIPPED` instead of crashing.
- Use `/alerts` -> **Demo Price-Change Simulator** to test `TARGET_REACHED`, `ACTUAL_DROP`, and `PREDICTED_DROP` (clearly labeled as ML estimates) without modifying live feeds, and use `/auth/profile` -> **Send Test Email** to verify SMTP delivery.

## Image Attributions
All 18 product illustrations (`app/static/images/products/1.jpg`–`18.jpg` and `fallback.jpg`) were generated locally using Python Pillow (`scripts/generate_product_images.py`) so every product has a distinct, copyright-clear visual that loads reliably offline during evaluation.

## Windows Setup & Run (PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
# If PowerShell blocks script activation in this session, run:
# Set-ExecutionPolicy -Scope Process Bypass
pip install -r requirements.txt
python run.py
```

### Windows Command Prompt (`cmd`) alternative
```cmd
python -m venv venv
venv\Scripts\activate.bat
pip install -r requirements.txt
python run.py
```

Open `http://127.0.0.1:5000` in your browser.

## Running Automated Tests
All automated tests run against an isolated in-memory SQLite database (`TestingConfig`) with mocked SMTP (never modifying `instance/pricewise.db` or sending real emails):
```powershell
pytest -v
```

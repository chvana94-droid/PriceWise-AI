# Predictive Decision Support for E-Commerce Price Drops

**Application Name:** PriceWise AI  
**Tagline:** Predict. Track. Save.  
**Domain:** Artificial Intelligence and Machine Learning  

> **Data Honesty Notice:** PriceWise AI uses synthetic demonstration price data generated for training and demonstration — not live marketplace prices. All prices are displayed in Indian Rupees (₹).

## Current Build Status (Stage 3)
- **Stage 1:** Project structure, Flask app factory, Indian Rupee (`₹`) formatter, SVG branding, responsive design system, Home & About pages, and Stage 1 tests.
- **Stage 2:** 18-product demo catalogue across all 15 categories, 18 unique locally generated product images, searchable/filterable/sortable/paginated Catalogue page, Product Details page, and `/api/products`.
- **Stage 3:** All 8 SQLAlchemy ORM models (`instance/pricewise.db`), 730-day synthetic dataset generator (`data/generate_dataset.py`, 13,140 rows), pluggable `app/price_sources/` interface with working real-data CSV importer (`python -m app.price_sources.csv_import path.csv`), live `PriceHistory`-computed catalogue metrics, interactive Chart.js historical charts (`7D`/`30D`/`90D`/`6M`/`1Y`), `/api/products/<id>/history`, and the **Historical Price Analysis** page (`/history`).

## Dataset & Real CSV Import
> Synthetic demonstration data generated for training and demo; not real marketplace prices.

To import authorized real historical price data in INR without modifying code:
```powershell
python -m app.price_sources.csv_import path\to\your_real_prices.csv
```
Required columns: `date` (`YYYY-MM-DD`), `price_inr` (`> 0`), and either `product_id` or `sku` (optional: `discount_pct`, `seller`, `demand_indicator`). Imported rows are tagged `data_source='actual_import'`.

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
```powershell
pytest -v
```

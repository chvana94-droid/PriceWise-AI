# Predictive Decision Support for E-Commerce Price Drops

**Application Name:** PriceWise AI  
**Tagline:** Predict. Track. Save.  
**Domain:** Artificial Intelligence and Machine Learning  

> **Data Honesty Notice:** PriceWise AI uses synthetic demonstration price data generated for training and demonstration — not live marketplace prices. All prices are displayed in Indian Rupees (₹).

## Current Build Status (Stage 5)
- **Stage 1–4:** Project structure, Flask factory, `₹` formatting, 18-product catalogue + unique images, 8 SQLite ORM tables, 13,140-row synthetic dataset, CSV importer, Chart.js history views, leakage-safe ML training & evaluation (`best_model_h7/15/30.joblib`).
- **Stage 5:** Inference & fallback engine (`app/ml/predict.py`), CLI forecast runner (`scripts/run_predictions.py`), `Prediction` SQLite storage, `/api/products/<id>/forecast`, catalogue prediction chips + **"Biggest Predicted Drop (%)"** sort, combined Historical (solid blue) + ML Forecast (dashed purple + shaded uncertainty band) chart, and Actual-vs-Predicted test evaluation charts.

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

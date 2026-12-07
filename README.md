# Predictive Decision Support for E-Commerce Price Drops

**Application Name:** PriceWise AI  
**Tagline:** Predict. Track. Save.  
**Domain:** Artificial Intelligence and Machine Learning  

> **Data Honesty Notice:** PriceWise AI uses synthetic demonstration price data generated for training and demonstration — not live marketplace prices. All prices are displayed in Indian Rupees (₹).

## Current Build Status (Stage 2)
- **Stage 1:** Project structure, Flask app factory, Indian Rupee (`₹`) formatter, SVG branding, responsive design system, Home & About pages, and Stage 1 tests.
- **Stage 2:** 18-product demo catalogue across all 15 categories, 18 unique locally generated product images, searchable/filterable/sortable/paginated Catalogue page, Product Details page with related products, and `/api/products` JSON endpoint.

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

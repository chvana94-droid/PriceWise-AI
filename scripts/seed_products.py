"""Catalogue definition and database seeder for PriceWise AI (18 demo products).

Running `python scripts/seed_products.py` initializes tables if missing, seeds the
18 Product rows, and loads 730 days of synthetic PriceHistory per product (13,140 rows).
"""

from pathlib import Path
import sys

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


# 18 realistic Indian e-commerce demo products across all 15 required categories.
CATALOGUE_PRODUCTS = [
    {
        "id": 1,
        "sku": "PW-SM-001",
        "name": "Samsung Galaxy S24 5G (128GB, Onyx Black)",
        "brand": "Samsung",
        "category": "Smartphones",
        "image_path": "images/products/1.jpg",
        "description": (
            "6.2-inch Dynamic AMOLED 2X 120Hz display, 50MP triple camera system, "
            "and flagship AI photography tools. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.6,
        "popularity_sample": 95,
        "temp_current_price": 64999,
        "temp_previous_price": 74999,
        "temp_min_price": 59999,
        "temp_max_price": 79999,
        "temp_avg_price": 68450,
    },
    {
        "id": 2,
        "sku": "PW-SM-002",
        "name": "Redmi Note 13 Pro 5G (256GB, Arctic White)",
        "brand": "Xiaomi",
        "category": "Smartphones",
        "image_path": "images/products/2.jpg",
        "description": (
            "1.5K CrystalRes AMOLED display, 200MP OIS camera, Snapdragon 7s Gen 2, "
            "and 67W turbo charging. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.4,
        "popularity_sample": 91,
        "temp_current_price": 24999,
        "temp_previous_price": 28999,
        "temp_min_price": 22999,
        "temp_max_price": 30999,
        "temp_avg_price": 26490,
    },
    {
        "id": 3,
        "sku": "PW-LP-003",
        "name": "Lenovo IdeaPad Slim 5 (Intel Core i5, 16GB/512GB SSD)",
        "brand": "Lenovo",
        "category": "Laptops",
        "image_path": "images/products/3.jpg",
        "description": (
            "14-inch WUXGA IPS anti-glare display, Intel Core i5 13th Gen, 16GB RAM, "
            "and backlit keyboard for coding and study. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.5,
        "popularity_sample": 88,
        "temp_current_price": 56990,
        "temp_previous_price": 67990,
        "temp_min_price": 53990,
        "temp_max_price": 71990,
        "temp_avg_price": 61200,
    },
    {
        "id": 4,
        "sku": "PW-LP-004",
        "name": "Apple MacBook Air M2 (13.6-inch, 8GB/256GB SSD)",
        "brand": "Apple",
        "category": "Laptops",
        "image_path": "images/products/4.jpg",
        "description": (
            "Liquid Retina display, Apple M2 8-core chip, silent fanless chassis, "
            "and up to 18 hours battery life. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.8,
        "popularity_sample": 97,
        "temp_current_price": 89900,
        "temp_previous_price": 99900,
        "temp_min_price": 84900,
        "temp_max_price": 114900,
        "temp_avg_price": 96400,
    },
    {
        "id": 5,
        "sku": "PW-HP-005",
        "name": "Sony WH-1000XM5 Wireless Noise Cancelling Headphones",
        "brand": "Sony",
        "category": "Headphones",
        "image_path": "images/products/5.jpg",
        "description": (
            "Industry-leading multi-microphone ANC, 30-hour battery life, multipoint "
            "Bluetooth pairing, and LDAC Hi-Res audio. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.7,
        "popularity_sample": 93,
        "temp_current_price": 26990,
        "temp_previous_price": 29990,
        "temp_min_price": 23990,
        "temp_max_price": 34990,
        "temp_avg_price": 28450,
    },
    {
        "id": 6,
        "sku": "PW-HP-006",
        "name": "boAt Rockerz 550 Over-Ear Bluetooth Headphones",
        "brand": "boAt",
        "category": "Headphones",
        "image_path": "images/products/6.jpg",
        "description": (
            "50mm dynamic drivers, physical noise isolation, 20-hour playback, and "
            "dual connectivity modes. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.2,
        "popularity_sample": 84,
        "temp_current_price": 1799,
        "temp_previous_price": 2499,
        "temp_min_price": 1499,
        "temp_max_price": 2999,
        "temp_avg_price": 1999,
    },
    {
        "id": 7,
        "sku": "PW-TB-007",
        "name": "Samsung Galaxy Tab S9 FE (10.9-inch, 128GB Wi-Fi)",
        "brand": "Samsung",
        "category": "Tablets",
        "image_path": "images/products/7.jpg",
        "description": (
            "90Hz display with bundled S Pen, IP68 water resistance, and Exynos 1380 "
            "chipset for digital notes and reading. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.5,
        "popularity_sample": 81,
        "temp_current_price": 32999,
        "temp_previous_price": 36999,
        "temp_min_price": 29999,
        "temp_max_price": 39999,
        "temp_avg_price": 34800,
    },
    {
        "id": 8,
        "sku": "PW-CM-008",
        "name": "Canon EOS R50 Mirrorless Camera (RF-S 18-45mm Kit)",
        "brand": "Canon",
        "category": "Cameras",
        "image_path": "images/products/8.jpg",
        "description": (
            "24.2MP APS-C CMOS sensor, 4K oversampled video, Dual Pixel CMOS AF II, "
            "and compact travel body. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.7,
        "popularity_sample": 76,
        "temp_current_price": 63490,
        "temp_previous_price": 71990,
        "temp_min_price": 59990,
        "temp_max_price": 75995,
        "temp_avg_price": 66900,
    },
    {
        "id": 9,
        "sku": "PW-SW-009",
        "name": "Amazfit GTR 4 AMOLED GPS Smartwatch",
        "brand": "Amazfit",
        "category": "Smartwatches",
        "image_path": "images/products/9.jpg",
        "description": (
            "1.43-inch AMOLED display, dual-band GPS tracking, Bluetooth calling, and "
            "14-day battery autonomy. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.4,
        "popularity_sample": 79,
        "temp_current_price": 13999,
        "temp_previous_price": 16999,
        "temp_min_price": 12499,
        "temp_max_price": 18999,
        "temp_avg_price": 15250,
    },
    {
        "id": 10,
        "sku": "PW-WD-010",
        "name": "Fabindia Cotton Embroidered A-Line Midi Dress",
        "brand": "Fabindia",
        "category": "Women's Dresses",
        "image_path": "images/products/10.jpg",
        "description": (
            "Breathable handloom-inspired cotton fabric with delicate floral embroidery "
            "for everyday and festive wear. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.3,
        "popularity_sample": 74,
        "temp_current_price": 2499,
        "temp_previous_price": 3299,
        "temp_min_price": 1999,
        "temp_max_price": 3599,
        "temp_avg_price": 2740,
    },
    {
        "id": 11,
        "sku": "PW-MC-011",
        "name": "Allen Solly Slim Fit Casual Linen Blend Shirt",
        "brand": "Allen Solly",
        "category": "Men's Clothing",
        "image_path": "images/products/11.jpg",
        "description": (
            "Lightweight cotton-linen shirt tailored for smart-casual office and "
            "weekend comfort. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.2,
        "popularity_sample": 72,
        "temp_current_price": 1649,
        "temp_previous_price": 2299,
        "temp_min_price": 1399,
        "temp_max_price": 2499,
        "temp_avg_price": 1890,
    },
    {
        "id": 12,
        "sku": "PW-SF-012",
        "name": "Nike Revolution 7 Road Running Shoes",
        "brand": "Nike",
        "category": "Shoes & Footwear",
        "image_path": "images/products/12.jpg",
        "description": (
            "Cushioned foam midsole, breathable mesh upper, and generative traction "
            "outsole for daily runs. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.5,
        "popularity_sample": 86,
        "temp_current_price": 3495,
        "temp_previous_price": 4295,
        "temp_min_price": 2995,
        "temp_max_price": 4695,
        "temp_avg_price": 3790,
    },
    {
        "id": 13,
        "sku": "PW-HB-013",
        "name": "Lavie Beech Structured Tote Handbag",
        "brand": "Lavie",
        "category": "Handbags",
        "image_path": "images/products/13.jpg",
        "description": (
            "Pebble-textured faux leather tote with spacious zip compartments and "
            "dual shoulder straps. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.3,
        "popularity_sample": 70,
        "temp_current_price": 1899,
        "temp_previous_price": 2999,
        "temp_min_price": 1599,
        "temp_max_price": 3499,
        "temp_avg_price": 2250,
    },
    {
        "id": 14,
        "sku": "PW-HA-014",
        "name": "Philips Digital Air Fryer HD9252/90 (4.1L)",
        "brand": "Philips",
        "category": "Home Appliances",
        "image_path": "images/products/14.jpg",
        "description": (
            "Rapid Air technology, 7 preset digital touch programs, and dishwasher-safe "
            "basket for low-oil cooking. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.6,
        "popularity_sample": 89,
        "temp_current_price": 8499,
        "temp_previous_price": 10995,
        "temp_min_price": 7699,
        "temp_max_price": 11995,
        "temp_avg_price": 9350,
    },
    {
        "id": 15,
        "sku": "PW-GM-015",
        "name": "Sony PlayStation 5 Slim Disc Console (1TB)",
        "brand": "Sony",
        "category": "Gaming",
        "image_path": "images/products/15.jpg",
        "description": (
            "Ultra-high-speed 1TB NVMe SSD, 4K 120Hz ray-tracing graphics, and "
            "DualSense haptic wireless controller. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.9,
        "popularity_sample": 98,
        "temp_current_price": 49990,
        "temp_previous_price": 54990,
        "temp_min_price": 44990,
        "temp_max_price": 54990,
        "temp_avg_price": 51800,
    },
    {
        "id": 16,
        "sku": "PW-SP-016",
        "name": "Yonex Astrox Attack 9 Graphite Badminton Racquet",
        "brand": "Yonex",
        "category": "Sports",
        "image_path": "images/products/16.jpg",
        "description": (
            "Lightweight isometric graphite frame engineered for fast head-heavy "
            "smashes and court control. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.4,
        "popularity_sample": 75,
        "temp_current_price": 2199,
        "temp_previous_price": 2890,
        "temp_min_price": 1899,
        "temp_max_price": 3190,
        "temp_avg_price": 2450,
    },
    {
        "id": 17,
        "sku": "PW-BT-017",
        "name": "Minimalist 10% Niacinamide + Zinc Face Serum (30ml)",
        "brand": "Minimalist",
        "category": "Beauty",
        "image_path": "images/products/17.jpg",
        "description": (
            "Fragrance-free daily clarifying serum formulated to balance excess sebum "
            "and refine skin texture. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.5,
        "popularity_sample": 90,
        "temp_current_price": 569,
        "temp_previous_price": 599,
        "temp_min_price": 499,
        "temp_max_price": 649,
        "temp_avg_price": 575,
    },
    {
        "id": 18,
        "sku": "PW-TV-018",
        "name": "LG 43-inch UR7500 4K Ultra HD WebOS Smart TV",
        "brand": "LG",
        "category": "Televisions",
        "image_path": "images/products/18.jpg",
        "description": (
            "a5 AI Processor 4K Gen6, HDR10 Pro, AI Sound, and WebOS smart streaming "
            "platform. Synthetic demo catalogue entry."
        ),
        "rating_sample": 4.5,
        "popularity_sample": 85,
        "temp_current_price": 31990,
        "temp_previous_price": 44990,
        "temp_min_price": 28990,
        "temp_max_price": 47990,
        "temp_avg_price": 35400,
    },
]


def build_stage2_product_view(raw):
    """Convert raw metadata into a clean display dictionary with temporary Stage 2 pricing."""
    current = raw["temp_current_price"]
    previous = raw["temp_previous_price"]
    discount_pct = round(((previous - current) / previous) * 100) if previous > current else 0
    change_pct = round(((current - previous) / previous) * 100, 1) if previous > 0 else 0.0

    return {
        "id": raw["id"],
        "sku": raw["sku"],
        "name": raw["name"],
        "brand": raw["brand"],
        "category": raw["category"],
        "image_path": raw["image_path"],
        "description": raw["description"],
        "rating_sample": raw["rating_sample"],
        "popularity_sample": raw["popularity_sample"],
        "current_price": current,
        "previous_price": previous,
        "discount_pct": discount_pct,
        "change_pct": change_pct,
        "min_price": raw["temp_min_price"],
        "max_price": raw["temp_max_price"],
        "avg_price": raw["temp_avg_price"],
        "data_source_label": "Temporary Demo Seed (Stage 2)",
    }


def get_stage2_catalogue():
    """Return all 18 formatted Stage 2 demo products."""
    return [build_stage2_product_view(item) for item in CATALOGUE_PRODUCTS]


def seed_database(include_price_history=True):
    """Seed all 18 products (and optionally 730-day PriceHistory) into SQLite."""
    from app import create_app
    from app.extensions import db
    from app.models import PriceHistory, Product
    from app.price_sources.synthetic import SyntheticPriceSource

    app = create_app()
    with app.app_context():
        db.create_all()
        products_added = 0
        for item in CATALOGUE_PRODUCTS:
            existing = db.session.get(Product, item["id"])
            if existing is None:
                db.session.add(
                    Product(
                        id=item["id"],
                        sku=item["sku"],
                        name=item["name"],
                        brand=item["brand"],
                        category=item["category"],
                        image_path=item["image_path"],
                        description=item["description"],
                        rating_sample=item["rating_sample"],
                        popularity_sample=item["popularity_sample"],
                        is_active=True,
                    )
                )
                products_added += 1
        db.session.commit()

        history_added = 0
        if include_price_history:
            existing_count = PriceHistory.query.count()
            if existing_count == 0:
                records = SyntheticPriceSource().fetch_records()
                db.session.bulk_insert_mappings(PriceHistory, records)
                db.session.commit()
                history_added = len(records)

        return {
            "products_added": products_added,
            "total_products": Product.query.count(),
            "history_added": history_added,
            "total_history": PriceHistory.query.count(),
        }


if __name__ == "__main__":
    summary = seed_database(include_price_history=True)
    print(
        f"Seeded SQLite database: products={summary['total_products']} "
        f"(+{summary['products_added']}), price_history={summary['total_history']} "
        f"(+{summary['history_added']})"
    )

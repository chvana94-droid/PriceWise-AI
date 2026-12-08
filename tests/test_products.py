"""Stage 2 verification tests: catalogue metadata, unique images, filters, sorts, pagination, and API."""

from pathlib import Path

from app.services.catalog_service import get_product_by_id
from app.utils import format_inr
from scripts.seed_products import CATALOGUE_PRODUCTS


REQUIRED_CATEGORIES = {
    "Smartphones",
    "Laptops",
    "Headphones",
    "Tablets",
    "Cameras",
    "Smartwatches",
    "Women's Dresses",
    "Men's Clothing",
    "Shoes & Footwear",
    "Handbags",
    "Home Appliances",
    "Gaming",
    "Sports",
    "Beauty",
    "Televisions",
}


def test_catalogue_has_18_products_across_all_15_categories():
    """Verify at least 15 products (18 built) covering every required category."""
    assert len(CATALOGUE_PRODUCTS) == 18
    present_categories = {p["category"] for p in CATALOGUE_PRODUCTS}
    assert present_categories == REQUIRED_CATEGORIES


def test_every_product_has_a_unique_local_image():
    """Verify all 18 products reference distinct existing image files on disk."""
    static_root = Path(__file__).resolve().parent.parent / "app" / "static"
    seen_paths = set()
    for product in CATALOGUE_PRODUCTS:
        rel_path = product["image_path"]
        assert rel_path not in seen_paths, f"Duplicate image path: {rel_path}"
        seen_paths.add(rel_path)
        full_path = static_root / rel_path
        assert full_path.is_file(), f"Missing product image: {full_path}"
        assert full_path.stat().st_size > 1000
    assert (static_root / "images" / "products" / "fallback.jpg").is_file()


def test_catalogue_page_pagination_and_filters(client):
    """Verify catalogue page renders, paginates (9 per page), and filters correctly."""
    page1 = client.get("/catalogue?page=1")
    assert page1.status_code == 200
    html1 = page1.get_data(as_text=True)
    assert "Showing <strong>1–9</strong> of" in html1
    assert "<strong>18</strong> demo products" in html1

    page2 = client.get("/catalogue?page=2")
    assert page2.status_code == 200
    assert "Showing <strong>10–18</strong> of" in page2.get_data(as_text=True)

    # Search filter
    search_resp = client.get("/catalogue?q=MacBook")
    assert search_resp.status_code == 200
    search_html = search_resp.get_data(as_text=True)
    assert "Apple MacBook Air M2" in search_html
    assert "Showing <strong>1–1</strong> of" in search_html

    # Category + brand + price filters
    filtered_resp = client.get("/catalogue?category=Smartphones&brand=Samsung&min_price=50000&max_price=80000")
    assert filtered_resp.status_code == 200
    filtered_html = filtered_resp.get_data(as_text=True)
    assert "Samsung Galaxy S24 5G" in filtered_html
    assert "Redmi Note 13 Pro" not in filtered_html


def test_catalogue_empty_state_and_invalid_price_range(client):
    """Invalid min>max shows warning; unmatched search shows friendly empty state."""
    bad_range = client.get("/catalogue?min_price=50000&max_price=10000")
    assert bad_range.status_code == 200
    assert "Minimum price cannot exceed maximum price." in bad_range.get_data(as_text=True)

    empty_resp = client.get("/catalogue?q=NonExistentProductXYZ")
    assert empty_resp.status_code == 200
    assert "No demo products matched your filters" in empty_resp.get_data(as_text=True)


def test_api_products_filtering_and_all_sorts(client):
    """Verify /api/products supports filtering, all sort keys, and validation errors."""
    # Price ascending sort
    asc_resp = client.get("/api/products?sort=price_asc&per_page=18")
    assert asc_resp.status_code == 200
    prices_asc = [p["current_price"] for p in asc_resp.get_json()["products"]]
    assert prices_asc == sorted(prices_asc)

    # Price descending sort
    desc_resp = client.get("/api/products?sort=price_desc&per_page=18")
    assert desc_resp.status_code == 200
    prices_desc = [p["current_price"] for p in desc_resp.get_json()["products"]]
    assert prices_desc == sorted(prices_desc, reverse=True)

    # Discount descending sort
    disc_resp = client.get("/api/products?sort=discount_desc&per_page=18")
    assert disc_resp.status_code == 200
    discounts = [p["discount_pct"] for p in disc_resp.get_json()["products"]]
    assert discounts == sorted(discounts, reverse=True)

    # Rating descending sort
    rate_resp = client.get("/api/products?sort=rating_desc&per_page=18")
    assert rate_resp.status_code == 200
    ratings = [p["rating_sample"] for p in rate_resp.get_json()["products"]]
    assert ratings == sorted(ratings, reverse=True)

    # Popularity descending sort
    pop_resp = client.get("/api/products?sort=popularity&per_page=18")
    assert pop_resp.status_code == 200
    pops = [p["popularity_sample"] for p in pop_resp.get_json()["products"]]
    assert pops == sorted(pops, reverse=True)

    # Invalid numeric price filter returns 400 JSON
    bad_api = client.get("/api/products?min_price=-100")
    assert bad_api.status_code == 400
    assert "error" in bad_api.get_json()


def test_product_detail_and_not_found(app, client):
    """Product details page shows computed INR stats, sample badges, and related items; 404 when missing."""
    with app.app_context():
        computed_product = get_product_by_id(1)
        expected_inr = format_inr(computed_product["current_price"])

    detail_resp = client.get("/products/1")
    assert detail_resp.status_code == 200
    html = detail_resp.get_data(as_text=True)
    assert "Samsung Galaxy S24 5G" in html
    assert expected_inr in html
    assert "(Sample rating)" in html
    assert "Related Demo Products" in html

    missing_resp = client.get("/products/999")
    assert missing_resp.status_code == 404

    api_detail = client.get("/api/products/1")
    assert api_detail.status_code == 200
    assert api_detail.get_json()["product"]["sku"] == "PW-SM-001"

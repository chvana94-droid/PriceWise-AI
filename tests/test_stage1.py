"""Stage 1 verification tests: routes, INR formatting, branding, and currency guard."""

import re
from pathlib import Path

from app.utils import format_inr


def test_all_stage1_routes_respond_200(client):
    """Every public page linked in navbar returns 200; protected pages redirect to login."""
    public_routes = [
        "/",
        "/about",
        "/catalogue",
        "/products/1",
        "/dashboard",
        "/history",
        "/compare",
        "/calculator",
        "/calendar",
        "/auth/login",
        "/auth/register",
        "/api/health",
    ]
    for path in public_routes:
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"

    for protected_path in ["/wishlist", "/alerts", "/auth/profile"]:
        resp = client.get(protected_path)
        assert resp.status_code == 302
        assert "/auth/login" in resp.headers["Location"]


def test_home_and_about_branding(client):
    """Home and About pages must include exact required titles and data honesty text."""
    home_html = client.get("/").get_data(as_text=True)
    assert "PriceWise" in home_html
    assert "Predict. Track. Save." in home_html
    assert "₹" in home_html
    assert "Synthetic Demo Data" in home_html

    about_html = client.get("/about").get_data(as_text=True)
    assert "Predictive Decision Support for E-Commerce Price Drops" in about_html
    assert "federated learning" not in about_html.lower()


def test_error_handlers(client):
    """Unknown HTML routes return 404 page; unknown /api/ routes return 404 JSON."""
    html_resp = client.get("/does-not-exist")
    assert html_resp.status_code == 404
    assert "Page Not Found" in html_resp.get_data(as_text=True)

    api_resp = client.get("/api/does-not-exist")
    assert api_resp.status_code == 404
    assert api_resp.get_json()["status"] == 404


def test_format_inr_helper():
    """Verify Indian digit grouping and edge cases in format_inr."""
    assert format_inr(0) == "₹0"
    assert format_inr(999) == "₹999"
    assert format_inr(1299) == "₹1,299"
    assert format_inr(124999) == "₹1,24,999"
    assert format_inr(12345678) == "₹1,23,45,678"
    assert format_inr(-5000) == "-₹5,000"
    assert format_inr(1249.5, include_decimals=True) == "₹1,249.50"
    assert format_inr(None) == "—"


def test_no_usd_or_dollar_in_templates_or_static():
    """Fail if $, USD, or dollar appears anywhere in templates or static text assets."""
    project_root = Path(__file__).resolve().parent.parent
    scan_dirs = [project_root / "app" / "templates", project_root / "app" / "static"]
    text_exts = {".html", ".css", ".js", ".svg", ".txt"}

    violations = []
    for base in scan_dirs:
        for file_path in base.rglob("*"):
            if file_path.is_file() and file_path.suffix.lower() in text_exts:
                content = file_path.read_text(encoding="utf-8")
                if "$" in content or re.search(r"\b(usd|dollar|dollars)\b", content, re.I):
                    violations.append(str(file_path.relative_to(project_root)))

    assert not violations, f"Disallowed currency references found in: {violations}"

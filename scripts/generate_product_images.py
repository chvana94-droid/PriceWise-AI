"""Generate unique, category-tailored product images locally using Pillow.

Each of the 18 demo products gets its own distinct JPEG illustration in
`app/static/images/products/<id>.jpg` plus `fallback.jpg`. Generating images
locally avoids hotlinking or broken network assets during evaluation demos.
"""

from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from scripts.seed_products import CATALOGUE_PRODUCTS


# Distinct accent palettes per category so every product card looks clean and varied.
CATEGORY_THEMES = {
    "Smartphones": ("#EFF6FF", "#2563EB", "#1E3A8A"),
    "Laptops": ("#F5F3FF", "#7C3AED", "#4C1D95"),
    "Headphones": ("#ECFEFF", "#0891B2", "#164E63"),
    "Tablets": ("#EEF2FF", "#4F46E5", "#312E81"),
    "Cameras": ("#F8FAFC", "#334155", "#0F172A"),
    "Smartwatches": ("#ECFDF5", "#059669", "#064E3B"),
    "Women's Dresses": ("#FDF2F8", "#DB2777", "#831843"),
    "Men's Clothing": ("#F0F9FF", "#0284C7", "#0C4A6E"),
    "Shoes & Footwear": ("#FFF7ED", "#EA580C", "#7C2D12"),
    "Handbags": ("#FEF2F2", "#E11D48", "#881337"),
    "Home Appliances": ("#F0FDF4", "#16A34A", "#14532D"),
    "Gaming": ("#F5F3FF", "#6D28D9", "#2E1065"),
    "Sports": ("#FEFCE8", "#CA8A04", "#713F12"),
    "Beauty": ("#FAF5FF", "#9333EA", "#581C87"),
    "Televisions": ("#EFF6FF", "#1D4ED8", "#172554"),
}


def load_font(size, bold=False):
    """Load a clean TrueType font available on Windows, falling back to default."""
    candidates = (
        ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"]
        if bold
        else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"]
    )
    for font_path in candidates:
        if Path(font_path).exists():
            return ImageFont.truetype(font_path, size=size)
    return ImageFont.load_default()


def draw_product_silhouette(draw, category, primary, dark, product_id):
    """Draw a clean, recognizable minimalist illustration for each product category."""
    cx, cy = 400, 255
    # Subtle circular backdrop
    draw.ellipse((cx - 125, cy - 125, cx + 125, cy + 125), fill="#FFFFFF", outline=primary, width=3)

    if category == "Smartphones":
        # Sleek phone silhouette (varied camera layout for product 1 vs 2)
        draw.rounded_rectangle((cx - 52, cy - 95, cx + 52, cy + 95), radius=18, fill=dark, outline=primary, width=4)
        draw.rounded_rectangle((cx - 44, cy - 82, cx + 44, cy + 82), radius=12, fill="#E2E8F0")
        if product_id == 1:
            for offset in (-58, -36, -14):
                draw.ellipse((cx - 34, cy + offset, cx - 18, cy + offset + 16), fill=dark)
        else:
            draw.rounded_rectangle((cx - 34, cy - 68, cx + 8, cy - 26), radius=8, fill=dark)
            draw.ellipse((cx - 28, cy - 62, cx - 8, cy - 42), fill=primary)
    elif category == "Laptops":
        # Open ultrabook silhouette
        draw.rounded_rectangle((cx - 95, cy - 70, cx + 95, cy + 35), radius=10, fill=dark, outline=primary, width=3)
        draw.rounded_rectangle((cx - 84, cy - 60, cx + 84, cy + 25), radius=6, fill="#DBEAFE" if product_id == 3 else "#EDE9FE")
        draw.polygon([(cx - 115, cy + 40), (cx + 115, cy + 40), (cx + 100, cy + 62), (cx - 100, cy + 62)], fill=primary)
    elif category == "Headphones":
        # Over-ear headphones arc + earcups
        draw.arc((cx - 72, cy - 80, cx + 72, cy + 50), start=180, end=360, fill=dark, width=10)
        draw.rounded_rectangle((cx - 86, cy - 10, cx - 48, cy + 65), radius=16, fill=primary, outline=dark, width=3)
        draw.rounded_rectangle((cx + 48, cy - 10, cx + 86, cy + 65), radius=16, fill=primary, outline=dark, width=3)
    elif category == "Tablets":
        draw.rounded_rectangle((cx - 80, cy - 60, cx + 80, cy + 60), radius=14, fill=dark, outline=primary, width=3)
        draw.rounded_rectangle((cx - 68, cy - 48, cx + 68, cy + 48), radius=8, fill="#E0E7FF")
        draw.line((cx - 45, cy + 75, cx + 55, cy + 75), fill=primary, width=6)
    elif category == "Cameras":
        draw.rounded_rectangle((cx - 82, cy - 45, cx + 82, cy + 60), radius=14, fill=dark)
        draw.rectangle((cx - 28, cy - 66, cx + 28, cy - 45), fill=primary)
        draw.ellipse((cx - 42, cy - 28, cx + 42, cy + 52), fill="#475569", outline="#FFFFFF", width=5)
        draw.ellipse((cx - 22, cy - 8, cx + 22, cy + 32), fill=primary)
    elif category == "Smartwatches":
        draw.rounded_rectangle((cx - 26, cy - 95, cx + 26, cy + 95), radius=10, fill=primary)
        draw.ellipse((cx - 52, cy - 52, cx + 52, cy + 52), fill=dark, outline="#FFFFFF", width=4)
        draw.line((cx, cy, cx, cy - 28), fill="#34D399", width=4)
        draw.line((cx, cy, cx + 22, cy + 10), fill="#FFFFFF", width=4)
    elif category == "Women's Dresses":
        draw.polygon([(cx - 34, cy - 75), (cx + 34, cy - 75), (cx + 22, cy - 15), (cx + 76, cy + 82), (cx - 76, cy + 82), (cx - 22, cy - 15)], fill=primary, outline=dark, width=3)
    elif category == "Men's Clothing":
        draw.polygon([(cx - 70, cy - 55), (cx - 26, cy - 75), (cx + 26, cy - 75), (cx + 70, cy - 55), (cx + 92, cy - 10), (cx + 55, cy + 8), (cx + 55, cy + 82), (cx - 55, cy + 82), (cx - 55, cy + 8), (cx - 92, cy - 10)], fill=primary, outline=dark, width=3)
    elif category == "Shoes & Footwear":
        draw.polygon([(cx - 85, cy + 45), (cx - 75, cy - 25), (cx - 25, cy - 25), (cx + 10, cy + 12), (cx + 88, cy + 25), (cx + 88, cy + 55), (cx - 85, cy + 55)], fill=primary, outline=dark, width=3)
        draw.rectangle((cx - 85, cy + 45, cx + 88, cy + 60), fill=dark)
    elif category == "Handbags":
        draw.arc((cx - 36, cy - 82, cx + 36, cy - 18), start=180, end=360, fill=dark, width=7)
        draw.polygon([(cx - 68, cy - 36), (cx + 68, cy - 36), (cx + 82, cy + 72), (cx - 82, cy + 72)], fill=primary, outline=dark, width=3)
    elif category == "Home Appliances":
        draw.rounded_rectangle((cx - 58, cy - 72, cx + 58, cy + 72), radius=24, fill=dark, outline=primary, width=4)
        draw.rounded_rectangle((cx - 42, cy + 5, cx + 42, cy + 58), radius=12, fill=primary)
        draw.ellipse((cx - 18, cy - 48, cx + 18, cy - 12), fill="#BBF7D0")
    elif category == "Gaming":
        draw.rounded_rectangle((cx - 85, cy - 35, cx + 85, cy + 45), radius=34, fill=dark, outline=primary, width=4)
        draw.ellipse((cx - 55, cy - 10, cx - 25, cy + 20), fill=primary)
        draw.ellipse((cx + 25, cy - 10, cx + 55, cy + 20), fill="#FFFFFF")
    elif category == "Sports":
        draw.ellipse((cx - 42, cy - 85, cx + 42, cy + 15), fill="#FEF9C3", outline=primary, width=6)
        draw.line((cx, cy + 15, cx, cy + 92), fill=dark, width=10)
    elif category == "Beauty":
        draw.rounded_rectangle((cx - 34, cy - 30, cx + 34, cy + 78), radius=14, fill=primary, outline=dark, width=3)
        draw.rectangle((cx - 14, cy - 68, cx + 14, cy - 30), fill=dark)
        draw.rounded_rectangle((cx - 24, cy + 2, cx + 24, cy + 48), radius=6, fill="#FFFFFF")
    elif category == "Televisions":
        draw.rounded_rectangle((cx - 100, cy - 62, cx + 100, cy + 48), radius=8, fill=dark, outline=primary, width=4)
        draw.rectangle((cx - 90, cy - 52, cx + 90, cy + 38), fill="#DBEAFE")
        draw.line((cx - 45, cy + 48, cx - 60, cy + 74), fill=dark, width=6)
        draw.line((cx + 45, cy + 48, cx + 60, cy + 74), fill=dark, width=6)


def generate_image(product, out_path):
    """Create a 800x520 JPEG product visual tailored to the product metadata."""
    bg_hex, primary_hex, dark_hex = CATEGORY_THEMES.get(
        product["category"], ("#F8FAFC", "#2563EB", "#0F172A")
    )

    img = Image.new("RGB", (800, 520), bg_hex)
    draw = ImageDraw.Draw(img)

    # Subtle decorative top & bottom accents
    draw.rectangle((0, 0, 800, 10), fill=primary_hex)
    draw.rounded_rectangle((28, 28, 772, 492), radius=24, outline="#CBD5E1", width=2)

    # Category pill top-left
    font_small = load_font(18, bold=True)
    font_title = load_font(26, bold=True)
    font_sub = load_font(19, bold=False)

    draw.rounded_rectangle((50, 48, 280, 88), radius=18, fill=primary_hex)
    draw.text((68, 57), product["category"][:22], fill="#FFFFFF", font=font_small)

    # SKU top-right
    draw.text((625, 57), product["sku"], fill="#475569", font=font_small)

    # Central custom silhouette
    draw_product_silhouette(draw, product["category"], primary_hex, dark_hex, product["id"])

    # Brand & shortened product title at bottom
    short_name = product["name"] if len(product["name"]) <= 44 else product["name"][:41] + "..."
    draw.text((52, 405), f"{product['brand']} • Demo Product #{product['id']}", fill=primary_hex, font=font_sub)
    draw.text((52, 434), short_name, fill=dark_hex, font=font_title)

    img.save(out_path, format="JPEG", quality=92)


def generate_fallback(out_path):
    """Create a fallback image in case any product image fails to load."""
    img = Image.new("RGB", (800, 520), "#F1F5F9")
    draw = ImageDraw.Draw(img)
    font = load_font(28, bold=True)
    draw.rounded_rectangle((30, 30, 770, 490), radius=24, outline="#94A3B8", width=3)
    draw.text((220, 240), "PriceWise AI Demo Product", fill="#334155", font=font)
    img.save(out_path, format="JPEG", quality=90)


def main():
    out_dir = BASE_DIR / "app" / "static" / "images" / "products"
    out_dir.mkdir(parents=True, exist_ok=True)
    for product in CATALOGUE_PRODUCTS:
        target = out_dir / f"{product['id']}.jpg"
        generate_image(product, target)
    generate_fallback(out_dir / "fallback.jpg")
    print(f"Generated {len(CATALOGUE_PRODUCTS)} unique product images + fallback.jpg in {out_dir.as_posix()}")


if __name__ == "__main__":
    main()

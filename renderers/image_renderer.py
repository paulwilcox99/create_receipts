import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# Candidate monospace font paths on common Linux/Mac systems
MONO_FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeMono.ttf",
    "/System/Library/Fonts/Courier New.ttf",
    "/Library/Fonts/Courier New.ttf",
]

SANS_FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
]

SANS_BOLD_FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
]


def _load_font(paths: list, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in paths:
        try:
            return ImageFont.truetype(path, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


def _add_noise(img: Image.Image, intensity: int = 8) -> Image.Image:
    """Add subtle gaussian noise to make the image feel more realistic."""
    import random as _random
    pixels = img.load()
    width, height = img.size
    for _ in range(width * height // 10):
        x = _random.randint(0, width - 1)
        y = _random.randint(0, height - 1)
        r, g, b = pixels[x, y][:3]
        delta = _random.randint(-intensity, intensity)
        pixels[x, y] = (
            max(0, min(255, r + delta)),
            max(0, min(255, g + delta)),
            max(0, min(255, b + delta)),
        )
    return img


def _render_thermal(d: dict, filepath: Path) -> None:
    """Narrow thermal-printer style receipt."""
    width = 380
    bg_color = (255, 254, 240)  # cream
    text_color = (20, 20, 20)
    margin = 18
    line_height = 18

    font_sm = _load_font(MONO_FONT_PATHS, 13)
    font_md = _load_font(MONO_FONT_PATHS, 15)
    font_lg = _load_font(MONO_FONT_PATHS, 18)

    # Calculate required height
    items = d.get("items", [])
    num_lines = (
        8                  # header block
        + len(items) + 2  # items + headers
        + 6               # totals
        + 4               # payment
        + 3               # footer
    )
    height = num_lines * line_height + 80
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    y = 20

    def center_text(text, font, color=text_color):
        nonlocal y
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, y), text, font=font, fill=color)
        y += line_height + 2

    def left_text(text, font, color=text_color):
        nonlocal y
        draw.text((margin, y), text, font=font, fill=color)
        y += line_height

    def divider(char="-"):
        nonlocal y
        chars_wide = (width - 2 * margin) // 8
        draw.text((margin, y), char * chars_wide, font=font_sm, fill=(150, 150, 150))
        y += line_height

    def item_row(qty, name, price):
        nonlocal y
        line_total = qty * price
        price_str = f"${line_total:.2f}"
        qty_str = f"{qty}x"
        available = width - 2 * margin
        price_bbox = draw.textbbox((0, 0), price_str, font=font_sm)
        price_w = price_bbox[2] - price_bbox[0]
        draw.text((margin, y), f"{qty_str} {name}", font=font_sm, fill=text_color)
        draw.text((width - margin - price_w, y), price_str, font=font_sm, fill=text_color)
        y += line_height

    def total_row(label, amount, bold=False):
        nonlocal y
        font = font_md if bold else font_sm
        amount_str = f"${amount:.2f}"
        bbox = draw.textbbox((0, 0), amount_str, font=font)
        aw = bbox[2] - bbox[0]
        draw.text((margin, y), label, font=font, fill=text_color)
        draw.text((width - margin - aw, y), amount_str, font=font, fill=text_color)
        y += line_height + (2 if bold else 0)

    # Header
    center_text(d.get("vendor_name", "MERCHANT"), font_lg)
    center_text(d.get("address", ""), font_sm)
    center_text(d.get("city_state_zip", ""), font_sm)
    center_text(d.get("phone", ""), font_sm)
    divider("=")
    left_text(f"Date: {d.get('date', '')}  {d.get('timestamp', '')}", font_sm)
    divider()

    # Items header
    left_text("QTY  ITEM                        PRICE", font_sm)
    divider()

    for item in items:
        item_row(item.get("qty", 1), item.get("name", "Item"), item.get("price", 0.0))

    divider()
    total_row("Subtotal:", d.get("subtotal", 0.0))
    tax_pct = d.get("tax_rate", 0.0) * 100
    total_row(f"Tax ({tax_pct:.2f}%):", d.get("tax", 0.0))
    divider("=")
    total_row("TOTAL:", d.get("total", 0.0), bold=True)
    divider()

    # Payment
    payment = d.get("payment_method", "Card")
    last4 = d.get("last4", "****")
    center_text(f"{payment} ending {last4}", font_sm)
    if d.get("auth_code"):
        center_text(f"Auth: {d['auth_code']}", font_sm)
    divider()

    # Thank you
    center_text(d.get("thank_you", "Thank you!"), font_sm, color=(80, 80, 80))

    # Trim to actual content
    img = img.crop((0, 0, width, y + 20))
    img = _add_noise(img)
    filepath.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(filepath), "JPEG", quality=85)


def _render_modern(d: dict, filepath: Path) -> None:
    """Clean modern receipt with dark header bar."""
    width = 420
    bg_color = (255, 255, 255)
    header_color = (30, 30, 50)
    text_color = (40, 40, 40)
    accent_color = (70, 130, 180)
    margin = 24
    line_height = 20

    font_sm = _load_font(SANS_FONT_PATHS, 13)
    font_md = _load_font(SANS_FONT_PATHS, 15)
    font_lg = _load_font(SANS_BOLD_FONT_PATHS, 22)
    font_bold = _load_font(SANS_BOLD_FONT_PATHS, 15)

    items = d.get("items", [])
    num_lines = 10 + len(items) + 8
    height = num_lines * line_height + 100
    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Dark header bar
    header_h = 70
    draw.rectangle([(0, 0), (width, header_h)], fill=header_color)
    bbox = draw.textbbox((0, 0), d.get("vendor_name", "MERCHANT"), font=font_lg)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text(((width - tw) // 2, (header_h - th) // 2), d.get("vendor_name", "MERCHANT"), font=font_lg, fill=(255, 255, 255))

    y = header_h + 16

    def center_text(text, font, color=text_color):
        nonlocal y
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        draw.text(((width - tw) // 2, y), text, font=font, fill=color)
        y += line_height

    def left_right(left, right, font=font_sm, color=text_color):
        nonlocal y
        rbbox = draw.textbbox((0, 0), right, font=font)
        rw = rbbox[2] - rbbox[0]
        draw.text((margin, y), left, font=font, fill=color)
        draw.text((width - margin - rw, y), right, font=font, fill=color)
        y += line_height

    def divider_line(color=(220, 220, 220)):
        nonlocal y
        draw.line([(margin, y), (width - margin, y)], fill=color, width=1)
        y += 8

    # Subheader info
    center_text(d.get("address", ""), font_sm, color=(100, 100, 100))
    center_text(d.get("city_state_zip", ""), font_sm, color=(100, 100, 100))
    center_text(d.get("phone", ""), font_sm, color=(100, 100, 100))
    y += 6
    divider_line()

    # Date
    date_str = d.get("date", "")
    time_str = d.get("timestamp", "")
    center_text(f"{date_str}  {time_str}", font_sm, color=(120, 120, 120))
    y += 4
    divider_line()

    # Items
    left_right("ITEM", "PRICE", font=font_bold, color=accent_color)
    divider_line(color=(200, 230, 255))
    for item in items:
        qty = item.get("qty", 1)
        name = item.get("name", "Item")
        price = item.get("price", 0.0)
        label = f"{qty}× {name}" if qty > 1 else name
        left_right(label, f"${qty * price:.2f}")

    y += 4
    divider_line()

    # Totals
    tax_pct = d.get("tax_rate", 0.0) * 100
    left_right("Subtotal", f"${d.get('subtotal', 0.0):.2f}")
    left_right(f"Tax ({tax_pct:.2f}%)", f"${d.get('tax', 0.0):.2f}")
    divider_line(color=(30, 30, 50))
    left_right("TOTAL", f"${d.get('total', 0.0):.2f}", font=font_bold, color=header_color)
    y += 8

    # Payment
    divider_line()
    payment = d.get("payment_method", "Card")
    last4 = d.get("last4", "****")
    center_text(f"{payment} ···· {last4}", font_sm, color=(100, 100, 100))
    if d.get("auth_code"):
        center_text(f"Auth: {d['auth_code']}", font_sm, color=(150, 150, 150))
    y += 4
    divider_line()

    # Thank you
    center_text(d.get("thank_you", "Thank you!"), font_md, color=accent_color)

    # Trim and add subtle drop-shadow effect
    img = img.crop((0, 0, width, y + 20))
    filepath.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(filepath), "JPEG", quality=92)


def _render_restaurant_check(d: dict, filepath: Path) -> None:
    """Aged paper restaurant-check style with slight rotation."""
    width = 400
    bg_color = (255, 248, 231)  # aged paper
    text_color = (30, 20, 10)
    margin = 20
    line_height = 19

    font_sm = _load_font(MONO_FONT_PATHS, 13)
    font_md = _load_font(MONO_FONT_PATHS, 16)
    font_lg = _load_font(MONO_FONT_PATHS, 20)

    items = d.get("items", [])
    num_lines = 10 + len(items) + 8
    height = num_lines * line_height + 80

    # Extra canvas for rotation bleed
    canvas_w = width + 40
    canvas_h = height + 40
    img = Image.new("RGB", (canvas_w, canvas_h), (240, 238, 228))  # slightly darker bg
    receipt = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(receipt)

    y = 20

    def center_text(text, font, color=text_color):
        nonlocal y
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        # Slight random offset for realism
        offset = random.randint(-2, 2)
        draw.text(((width - tw) // 2 + offset, y), text, font=font, fill=color)
        y += line_height + 1

    def left_text(text, font, color=text_color, jitter=True):
        nonlocal y
        x = margin + (random.randint(0, 3) if jitter else 0)
        draw.text((x, y), text, font=font, fill=color)
        y += line_height

    def divider(char="-"):
        nonlocal y
        chars_wide = (width - 2 * margin) // 8
        x = margin + random.randint(0, 2)
        draw.text((x, y), char * chars_wide, font=font_sm, fill=(160, 140, 100))
        y += line_height

    def item_row(qty, name, price):
        nonlocal y
        line_total = qty * price
        price_str = f"${line_total:.2f}"
        bbox = draw.textbbox((0, 0), price_str, font=font_sm)
        pw = bbox[2] - bbox[0]
        x = margin + random.randint(0, 2)
        draw.text((x, y), f"{qty}  {name}", font=font_sm, fill=text_color)
        draw.text((width - margin - pw, y), price_str, font=font_sm, fill=text_color)
        y += line_height

    def total_row(label, amount, bold=False):
        nonlocal y
        font = font_md if bold else font_sm
        amount_str = f"${amount:.2f}"
        bbox = draw.textbbox((0, 0), amount_str, font=font)
        aw = bbox[2] - bbox[0]
        x = margin + random.randint(0, 2)
        draw.text((x, y), label, font=font, fill=text_color)
        draw.text((width - margin - aw, y), amount_str, font=font, fill=text_color)
        y += line_height + (3 if bold else 0)

    # Header
    center_text(d.get("vendor_name", "RESTAURANT"), font_lg)
    center_text(d.get("address", ""), font_sm)
    center_text(d.get("city_state_zip", ""), font_sm)
    center_text(d.get("phone", ""), font_sm)
    divider("=")
    left_text(f"Date: {d.get('date', '')}  Server: Table {random.randint(1, 20)}", font_sm)
    left_text(f"Time:  {d.get('timestamp', '')}", font_sm)
    divider()

    # Items
    for item in items:
        item_row(item.get("qty", 1), item.get("name", "Item"), item.get("price", 0.0))

    divider()
    tax_pct = d.get("tax_rate", 0.0) * 100
    total_row("Subtotal", d.get("subtotal", 0.0))
    total_row(f"Tax ({tax_pct:.1f}%)", d.get("tax", 0.0))
    divider("=")
    total_row("TOTAL", d.get("total", 0.0), bold=True)
    divider()

    # Payment
    payment = d.get("payment_method", "Card")
    last4 = d.get("last4", "****")
    center_text(f"{payment} ending in {last4}", font_sm, color=(80, 60, 30))
    if d.get("auth_code"):
        center_text(f"Auth# {d['auth_code']}", font_sm, color=(100, 80, 50))
    divider()
    center_text(d.get("thank_you", "Thank you!"), font_sm, color=(100, 80, 50))

    # Crop receipt to content
    receipt = receipt.crop((0, 0, width, y + 20))
    receipt = _add_noise(receipt, intensity=12)

    # Paste onto canvas with slight rotation
    img = Image.new("RGB", (receipt.width + 40, receipt.height + 40), (220, 215, 200))
    img.paste(receipt, (20, 20))
    img = img.rotate(1.5, resample=Image.BICUBIC, expand=False, fillcolor=(220, 215, 200))

    filepath.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(filepath), "JPEG", quality=88)


def render(receipt_data: dict, filepath: Path, style: str = "thermal") -> None:
    """Render a receipt image. Style: thermal | modern | restaurant_check."""
    if style == "modern":
        _render_modern(receipt_data, filepath)
    elif style == "restaurant_check":
        _render_restaurant_check(receipt_data, filepath)
    else:
        _render_thermal(receipt_data, filepath)

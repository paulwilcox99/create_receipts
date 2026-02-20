from pathlib import Path


def render(receipt_data: dict, filepath: Path) -> None:
    """Render a receipt as a plain-text ASCII file with box-drawing borders."""
    d = receipt_data
    width = 48

    def hr(char="─"):
        return "├" + char * (width - 2) + "┤"

    def top():
        return "┌" + "─" * (width - 2) + "┐"

    def bot():
        return "└" + "─" * (width - 2) + "┘"

    def row(text, align="center"):
        inner = width - 2
        if align == "center":
            padded = text.center(inner)
        elif align == "left":
            padded = text.ljust(inner)
        elif align == "right":
            padded = text.rjust(inner)
        else:
            padded = text.ljust(inner)
        # Truncate if too long
        if len(padded) > inner:
            padded = padded[:inner]
        return "│" + padded + "│"

    def item_row(qty, name, price):
        price_str = f"${price * qty:.2f}"
        qty_str = f"{qty}x"
        name_width = width - 2 - len(qty_str) - 1 - len(price_str) - 1
        name_trunc = name[:name_width].ljust(name_width)
        return "│" + qty_str + " " + name_trunc + " " + price_str + "│"

    def total_row(label, amount):
        amount_str = f"${amount:.2f}"
        label_width = width - 2 - len(amount_str)
        return "│" + label.ljust(label_width) + amount_str + "│"

    lines = []
    lines.append(top())
    lines.append(row(""))
    lines.append(row(d.get("vendor_name", "MERCHANT"), "center"))
    lines.append(row(d.get("address", ""), "center"))
    lines.append(row(d.get("city_state_zip", ""), "center"))
    lines.append(row(d.get("phone", ""), "center"))
    lines.append(row(""))
    lines.append(hr())
    lines.append(row(f"Date: {d.get('date', '')}  Time: {d.get('timestamp', '')}", "left"))
    lines.append(hr())
    lines.append(row(f"{'QTY':<4} {'ITEM':<28} {'PRICE':>8}", "left"))
    lines.append(hr())

    for item in d.get("items", []):
        lines.append(item_row(item.get("qty", 1), item.get("name", "Item"), item.get("price", 0.0)))

    lines.append(hr())
    lines.append(total_row("  Subtotal:", d.get("subtotal", 0.0)))
    tax_pct = d.get("tax_rate", 0.0) * 100
    lines.append(total_row(f"  Tax ({tax_pct:.2f}%):", d.get("tax", 0.0)))
    lines.append(hr("═"))
    lines.append(total_row("  TOTAL:", d.get("total", 0.0)))
    lines.append(hr())
    lines.append(row(""))
    payment = d.get("payment_method", "Card")
    last4 = d.get("last4", "****")
    lines.append(row(f"{payment} ending in {last4}", "center"))
    auth = d.get("auth_code", "")
    txn = d.get("transaction_id", "")
    if auth:
        lines.append(row(f"Auth: {auth}", "center"))
    if txn:
        lines.append(row(f"Txn: {txn}", "center"))
    lines.append(row(""))
    thank_you = d.get("thank_you", "Thank you for your business!")
    # Word-wrap thank you message
    words = thank_you.split()
    current_line = ""
    for word in words:
        if len(current_line) + len(word) + 1 <= (width - 4):
            current_line = current_line + " " + word if current_line else word
        else:
            lines.append(row(current_line, "center"))
            current_line = word
    if current_line:
        lines.append(row(current_line, "center"))
    lines.append(row(""))
    lines.append(bot())

    filepath.parent.mkdir(parents=True, exist_ok=True)
    filepath.write_text("\n".join(lines), encoding="utf-8")

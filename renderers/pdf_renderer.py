from pathlib import Path

from fpdf import FPDF


class ReceiptPDF(FPDF):
    def __init__(self, vendor_name: str):
        super().__init__()
        self.vendor_name = vendor_name

    def header(self):
        self.set_font("Helvetica", "B", 18)
        self.cell(0, 10, self.vendor_name, align="C", new_x="LMARGIN", new_y="NEXT")
        self.set_font("Helvetica", "", 8)
        self.set_draw_color(180, 180, 180)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(2)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, "Thank you for your business", align="C")


def render(receipt_data: dict, filepath: Path) -> None:
    """Render a receipt as a PDF using fpdf2."""
    d = receipt_data

    pdf = ReceiptPDF(vendor_name=d.get("vendor_name", "Merchant"))
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Merchant info block
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(80, 80, 80)
    pdf.cell(0, 6, d.get("address", ""), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, d.get("city_state_zip", ""), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 6, d.get("phone", ""), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Date / time
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(100, 100, 100)
    date_str = d.get("date", "")
    time_str = d.get("timestamp", "")
    pdf.cell(0, 6, f"Date: {date_str}   Time: {time_str}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    # Items table header
    pdf.set_fill_color(50, 50, 50)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9)
    col_qty = 15
    col_item = 115
    col_price = 30
    pdf.cell(col_qty, 7, "QTY", border=0, fill=True, align="C")
    pdf.cell(col_item, 7, "ITEM", border=0, fill=True)
    pdf.cell(col_price, 7, "PRICE", border=0, fill=True, align="R", new_x="LMARGIN", new_y="NEXT")

    # Items rows
    pdf.set_text_color(30, 30, 30)
    pdf.set_font("Helvetica", "", 9)
    fill = False
    for item in d.get("items", []):
        qty = item.get("qty", 1)
        name = item.get("name", "Item")
        unit_price = item.get("price", 0.0)
        line_total = qty * unit_price
        pdf.set_fill_color(245, 245, 245)
        pdf.cell(col_qty, 6, str(qty), border="B", fill=fill, align="C")
        pdf.cell(col_item, 6, name, border="B", fill=fill)
        pdf.cell(col_price, 6, f"${line_total:.2f}", border="B", fill=fill, align="R", new_x="LMARGIN", new_y="NEXT")
        fill = not fill

    pdf.ln(4)

    # Totals block (right-aligned)
    right_col_label = 130
    right_col_amount = 30

    def total_line(label, amount, bold=False):
        style = "B" if bold else ""
        pdf.set_font("Helvetica", style, 10)
        pdf.cell(right_col_label, 6, label, align="R")
        pdf.cell(right_col_amount, 6, f"${amount:.2f}", align="R", new_x="LMARGIN", new_y="NEXT")

    subtotal = d.get("subtotal", 0.0)
    tax = d.get("tax", 0.0)
    total = d.get("total", 0.0)
    tax_rate = d.get("tax_rate", 0.0) * 100

    total_line("Subtotal:", subtotal)
    total_line(f"Tax ({tax_rate:.2f}%):", tax)
    pdf.set_draw_color(80, 80, 80)
    x_start = pdf.l_margin + right_col_label
    pdf.line(x_start, pdf.get_y(), x_start + right_col_amount, pdf.get_y())
    total_line("TOTAL:", total, bold=True)
    pdf.ln(6)

    # Payment info
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(80, 80, 80)
    payment = d.get("payment_method", "Card")
    last4 = d.get("last4", "****")
    auth = d.get("auth_code", "")
    txn = d.get("transaction_id", "")
    pdf.cell(0, 5, f"Payment: {payment} ending in {last4}", new_x="LMARGIN", new_y="NEXT")
    if auth:
        pdf.cell(0, 5, f"Auth Code: {auth}", new_x="LMARGIN", new_y="NEXT")
    if txn:
        pdf.cell(0, 5, f"Transaction ID: {txn}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    # Thank you
    thank_you = d.get("thank_you", "Thank you for your business!")
    pdf.set_font("Helvetica", "I", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 6, thank_you, align="C", new_x="LMARGIN", new_y="NEXT")

    filepath.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(filepath))

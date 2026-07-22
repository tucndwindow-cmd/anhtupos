from __future__ import annotations

import os
import secrets
import string
from pathlib import Path

from database import get_connection, get_products


def generate_barcode_value(prefix="AT"):
    """Sinh mã nội bộ ngắn, chỉ gồm chữ/số để máy quét đọc ổn định."""
    alphabet = string.digits
    return prefix + "".join(secrets.choice(alphabet) for _ in range(10))


def ensure_product_barcode(product_id: int) -> str:
    conn = get_connection()
    try:
        row = conn.execute("SELECT barcode FROM products WHERE id=?", (product_id,)).fetchone()
        if not row:
            raise ValueError("Không tìm thấy sản phẩm.")
        current = str(row["barcode"] or "").strip()
        if current:
            return current
        for _ in range(20):
            value = generate_barcode_value()
            exists = conn.execute("SELECT 1 FROM products WHERE barcode=?", (value,)).fetchone()
            if not exists:
                conn.execute("UPDATE products SET barcode=? WHERE id=?", (value, product_id))
                conn.commit()
                return value
        raise RuntimeError("Không thể tạo mã vạch duy nhất.")
    finally:
        conn.close()


def assign_missing_barcodes() -> int:
    count = 0
    for product in get_products(limit=999999):
        if not str(product.get("barcode") or "").strip():
            ensure_product_barcode(int(product["id"]))
            count += 1
    return count


def build_label_pdf(items, output_path: str, mode="barcode", columns=3):
    """Tạo PDF tem A4. items: [{product, quantity}]."""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        from reportlab.graphics.barcode import code128
        from reportlab.lib.utils import ImageReader
        import qrcode
    except Exception as exc:
        raise RuntimeError("Thiếu thư viện tạo tem. Hãy chạy: py -m pip install reportlab qrcode python-barcode") from exc

    if not items:
        raise ValueError("Chưa chọn sản phẩm để in tem.")

    columns = max(2, min(int(columns), 4))
    page_w, page_h = A4
    margin_x = 20
    margin_y = 22
    gap = 6
    label_w = (page_w - margin_x * 2 - gap * (columns - 1)) / columns
    label_h = 92
    rows_per_page = int((page_h - margin_y * 2) // (label_h + gap))

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(output_path, pagesize=A4)
    index = 0

    expanded = []
    for item in items:
        product = item["product"]
        qty = max(1, int(item.get("quantity", 1)))
        barcode_value = str(product.get("barcode") or "").strip()
        if not barcode_value:
            barcode_value = ensure_product_barcode(int(product["id"]))
            product = dict(product)
            product["barcode"] = barcode_value
        expanded.extend([product] * qty)

    for product in expanded:
        slot = index % (columns * rows_per_page)
        if index > 0 and slot == 0:
            c.showPage()

        row = slot // columns
        col = slot % columns
        x = margin_x + col * (label_w + gap)
        y = page_h - margin_y - (row + 1) * label_h - row * gap

        c.roundRect(x, y, label_w, label_h, 5, stroke=1, fill=0)
        name = str(product.get("name") or "")[:30]
        sku = str(product.get("sku") or "")
        value = str(product.get("barcode") or "")
        price = float(product.get("selling_price") or 0)

        c.setFont("Helvetica-Bold", 8.5)
        c.drawCentredString(x + label_w / 2, y + label_h - 13, name)
        c.setFont("Helvetica", 7)
        c.drawString(x + 6, y + label_h - 25, f"SKU: {sku}")

        if mode == "qr":
            qr = qrcode.QRCode(version=1, box_size=3, border=1)
            qr.add_data(value)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            c.drawImage(ImageReader(img), x + 8, y + 15, 48, 48, preserveAspectRatio=True, mask="auto")
            c.setFont("Helvetica", 6.5)
            c.drawString(x + 60, y + 34, value[:22])
        else:
            barcode = code128.Code128(value, barHeight=34, barWidth=0.72, humanReadable=True)
            barcode.drawOn(c, x + 7, y + 17)

        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(x + label_w - 6, y + 6, f"{price:,.0f} d")
        index += 1

    c.save()
    return output_path


def print_pdf_windows(path: str):
    if os.name != "nt":
        raise RuntimeError("Lệnh in trực tiếp chỉ hỗ trợ Windows.")
    os.startfile(str(path), "print")

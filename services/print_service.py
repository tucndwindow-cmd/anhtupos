from __future__ import annotations

import os
import tempfile
import textwrap
from pathlib import Path
from typing import Any, Mapping, Sequence

from database import get_settings, get_sale_items


def _money(value: Any) -> str:
    try: return f"{float(value):,.0f}đ"
    except Exception: return "0đ"


def _safe_text(value: Any) -> str: return str(value or "")


def list_windows_printers() -> list[str]:
    try:
        import win32print
        flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        return sorted({str(row[2]) for row in win32print.EnumPrinters(flags) if len(row) > 2 and row[2]})
    except Exception:
        return []


def _fonts(size: int, bold: bool = False):
    from PIL import ImageFont
    try: return ImageFont.truetype("arialbd.ttf" if bold else "arial.ttf", size)
    except Exception: return ImageFont.load_default()


def build_receipt_image(invoice: Mapping[str, Any], items: Sequence[Mapping[str, Any]] | None = None, settings: Mapping[str, Any] | None = None):
    """Render receipt independently from Windows printing so layout can be smoke-tested."""
    from PIL import Image, ImageDraw
    if items is None: items = get_sale_items(invoice["id"])
    settings = dict(settings or get_settings())
    paper = str(settings.get("receipt_paper_size") or "80mm")
    width = 576 if paper == "80mm" else 384
    margin = 18
    font = _fonts(22 if width == 576 else 18)
    small = _fonts(19 if width == 576 else 16)
    bold = _fonts(25 if width == 576 else 20, True)
    title = _fonts(30 if width == 576 else 24, True)
    # Dynamic canvas: account for wrapped product names so long receipts are never truncated.
    name_chars = 31 if width == 576 else 22
    wrapped_line_count = sum(max(1, len(textwrap.wrap(_safe_text(item.get("product_name")), width=name_chars))) for item in items)
    estimated = 760 + len(items) * 58 + wrapped_line_count * 25
    img = Image.new("RGB", (width, estimated), "white")
    draw = ImageDraw.Draw(img)
    y = 18

    def center(text: str, fnt=font, gap=8):
        nonlocal y
        text = _safe_text(text)
        box = draw.textbbox((0, 0), text, font=fnt); tw = box[2] - box[0]
        draw.text(((width - tw)//2, y), text, fill="black", font=fnt); y += (box[3]-box[1]) + gap

    def rule():
        nonlocal y
        y += 5; draw.line((margin, y, width-margin, y), fill="black", width=1); y += 10

    logo_path = _safe_text(settings.get("receipt_logo_path"))
    if logo_path and os.path.isfile(logo_path):
        try:
            logo = Image.open(logo_path).convert("RGBA"); logo.thumbnail((int(width*.42), 90))
            img.paste(logo, ((width-logo.width)//2, y), logo); y += logo.height + 8
        except Exception: pass

    center(_safe_text(settings.get("store_name") or "AN TU POS").upper(), title)
    if settings.get("address"): center(settings["address"], small, 5)
    if settings.get("phone"): center("ĐT: " + _safe_text(settings["phone"]), small, 5)
    rule(); center("HÓA ĐƠN BÁN HÀNG", bold, 6)
    center(_safe_text(invoice.get("invoice_number")), font, 4)
    center(_safe_text(invoice.get("created_at")), small, 8)
    for text in [f"Khách: {_safe_text(invoice.get('customer_name') or 'Khách lẻ')}", f"Thanh toán: {_safe_text(invoice.get('payment_method') or '')}"]:
        draw.text((margin, y), text, font=small, fill="black"); y += 26
    rule()
    total_qty = 0.0
    for item in items:
        name = _safe_text(item.get("product_name")); qty = float(item.get("quantity") or 0); total_qty += qty
        unit = _safe_text(item.get("sale_unit")); subtotal = _money(item.get("subtotal"))
        wrapped = textwrap.wrap(name, width=name_chars) or [""]
        for line in wrapped:
            draw.text((margin, y), line, font=small, fill="black"); y += 23
        detail = f"{qty:g} {unit}  x  {_money(item.get('unit_price', 0))}"
        draw.text((margin+10, y), detail, font=small, fill="black")
        box = draw.textbbox((0,0), subtotal, font=small)
        draw.text((width-margin-(box[2]-box[0]), y), subtotal, font=small, fill="black"); y += 29
    rule()
    draw.text((margin, y), f"Tổng SL: {total_qty:g}", font=small, fill="black"); y += 30

    def amount(label, value, fnt=small):
        nonlocal y
        val = _money(value); draw.text((margin, y), label, font=fnt, fill="black")
        box=draw.textbbox((0,0), val, font=fnt); draw.text((width-margin-(box[2]-box[0]), y), val, font=fnt, fill="black"); y += 30

    original=float(invoice.get("original_amount") or 0); discount=float(invoice.get("discount_amount") or 0)
    if original > 0 and discount > 0: amount("Tiền hàng:", original); amount("Giảm giá:", discount)
    amount("PHẢI THU:", invoice.get("total_amount",0), bold)
    if invoice.get("paid_amount") is not None: amount("Khách đưa:", invoice.get("paid_amount",0))
    if float(invoice.get("change_amount") or 0) > 0: amount("Tiền thừa:", invoice.get("change_amount",0))
    debt = max(0.0, float(invoice.get("total_amount") or 0)-float(invoice.get("paid_amount") or 0))
    if debt > 0: amount("Còn nợ:", debt, bold)

    qr_template = _safe_text(settings.get("receipt_qr_data"))
    qr_data = qr_template
    if qr_template:
        try:
            qr_data = qr_template.format(
                amount=int(round(float(invoice.get("total_amount") or 0))),
                invoice=_safe_text(invoice.get("invoice_number")),
                customer=_safe_text(invoice.get("customer_name") or "Khách lẻ"),
            )
        except (KeyError, ValueError, IndexError):
            qr_data = qr_template
    if qr_data:
        try:
            import qrcode
            qr=qrcode.QRCode(version=1, box_size=4, border=1); qr.add_data(qr_data); qr.make(fit=True)
            qimg=qr.make_image(fill_color="black", back_color="white").convert("RGB"); qimg.thumbnail((145,145))
            img.paste(qimg, ((width-qimg.width)//2, y)); y += qimg.height + 4
            center(_safe_text(settings.get("receipt_qr_caption") or "Quét mã để chuyển khoản"), small, 7)
        except Exception: pass
    center(settings.get("receipt_footer") or "Cảm ơn quý khách!", small, 8)
    return img.crop((0, 0, width, min(y+24, img.height)))


def print_invoice(invoice: Mapping[str, Any], items: Sequence[Mapping[str, Any]] | None = None) -> None:
    try:
        from PIL import ImageWin
        import win32print, win32ui
    except Exception as exc:
        raise RuntimeError("Chưa cài đủ thư viện in hóa đơn. Hãy cài: py -m pip install pillow pywin32") from exc
    settings=get_settings(); img=build_receipt_image(invoice, items, settings)
    path=os.path.join(tempfile.gettempdir(), "antu_pos_receipt.bmp"); img.save(path)
    printer_name=_safe_text(settings.get("receipt_printer_name")) or win32print.GetDefaultPrinter()
    available=list_windows_printers()
    if available and printer_name not in available: raise RuntimeError(f"Không tìm thấy máy in đã cấu hình: {printer_name}")
    hdc=win32ui.CreateDC(); hdc.CreatePrinterDC(printer_name)
    try:
        printable_width=hdc.GetDeviceCaps(8); ratio=min(printable_width/img.size[0],1.0)
        nw=int(img.size[0]*ratio); nh=int(img.size[1]*ratio); x=(printable_width-nw)//2
        hdc.StartDoc("ANTU POS Receipt"); hdc.StartPage(); ImageWin.Dib(img).draw(hdc.GetHandleOutput(),(x,0,x+nw,nh)); hdc.EndPage(); hdc.EndDoc()
    finally: hdc.DeleteDC()


def save_test_receipt_preview(target_path: str | None = None) -> str:
    """Create a PNG preview without requiring a Windows printer."""
    invoice={"invoice_number":"IN-THU-ANTU-POS","created_at":"Bản xem trước","customer_name":"Khách hàng mẫu","payment_method":"Tiền mặt","original_amount":150000,"discount_amount":10000,"total_amount":140000,"paid_amount":200000,"change_amount":60000}
    items=[{"product_name":"Sản phẩm mẫu tên dài để kiểm tra tự xuống dòng trên giấy nhiệt","quantity":2,"sale_unit":"Gói","unit_price":50000,"subtotal":100000},{"product_name":"Sản phẩm thứ hai","quantity":1,"sale_unit":"Hộp","unit_price":50000,"subtotal":50000}]
    img = build_receipt_image(invoice, items, get_settings())
    path = Path(target_path) if target_path else Path(tempfile.gettempdir()) / "antu_pos_receipt_preview.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    img.save(tmp, format="PNG")
    os.replace(tmp, path)
    return str(path)


def print_test_receipt() -> None:
    invoice={"invoice_number":"IN-THU-ANTU-POS","created_at":"Bản in thử","customer_name":"Khách hàng mẫu","payment_method":"Tiền mặt","original_amount":150000,"discount_amount":10000,"total_amount":140000,"paid_amount":200000,"change_amount":60000}
    items=[{"product_name":"Sản phẩm mẫu tên dài để kiểm tra tự xuống dòng trên giấy nhiệt","quantity":2,"sale_unit":"Gói","unit_price":50000,"subtotal":100000},{"product_name":"Sản phẩm thứ hai","quantity":1,"sale_unit":"Hộp","unit_price":50000,"subtotal":50000}]
    print_invoice(invoice, items)

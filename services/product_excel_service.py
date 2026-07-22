from __future__ import annotations

import csv
import os
import re
import unicodedata
from typing import Any, Dict, Iterable, List, Tuple

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from services.product_service import create_product, list_products, save_product


EXPORT_HEADERS = [
    ("name", "Tên sản phẩm"),
    ("sku", "Mã hàng / SKU"),
    ("barcode", "Mã vạch"),
    ("category", "Nhóm hàng / Danh mục"),
    ("unit", "Đơn vị tính"),
    ("cost_price", "Giá nhập"),
    ("selling_price", "Giá bán"),
    ("stock", "Tồn kho"),
    ("min_stock", "Tồn tối thiểu"),
    ("is_active", "Trạng thái"),
]


def _plain(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9]+", "", text)


ALIASES = {
    "name": ["tensanpham", "tenhanghoa", "tenhang", "productname", "itemname"],
    "sku": ["mahangsku", "mahang", "masanpham", "sku", "productcode", "itemcode"],
    "barcode": ["mavach", "barcode", "barcodeno"],
    "category": ["nhomhangdanhmuc", "nhomhang", "danhmuc", "category", "productgroup"],
    "unit": ["donvitinh", "dvt", "unit"],
    "cost_price": ["gianhap", "giavon", "costprice", "purchaseprice"],
    "selling_price": ["giaban", "retailprice", "sellingprice", "price"],
    "stock": ["tonkho", "soluongton", "ton", "onhand", "inventory"],
    "min_stock": ["tontoithieu", "dinhmuctonitnhat", "minstock", "minimumstock"],
    "is_active": ["trangthai", "status", "dangkinhdoanh"],
}
ALIAS_TO_KEY = {alias: key for key, aliases in ALIASES.items() for alias in aliases}


def _number(value: Any, default: float = 0) -> float:
    if value is None or value == "":
        return default
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace("₫", "").replace("đ", "").replace(" ", "")
    # Common Vietnamese thousands separator.
    if text.count(",") == 1 and text.count(".") == 0:
        left, right = text.split(",")
        text = left + ("." + right if len(right) <= 2 else right)
    else:
        text = text.replace(",", "")
    try:
        return float(text)
    except Exception:
        return default


def _active(value: Any) -> int:
    normalized = _plain(value)
    if normalized in {"0", "false", "ngungban", "ngungkinhdoanh", "inactive", "disabled"}:
        return 0
    return 1


def export_products(path: str, products: Iterable[Dict[str, Any]]) -> int:
    wb = Workbook()
    ws = wb.active
    ws.title = "Danh sách sản phẩm"
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(EXPORT_HEADERS))}1"

    fill = PatternFill("solid", fgColor="DCEAFE")
    for col, (_key, label) in enumerate(EXPORT_HEADERS, 1):
        cell = ws.cell(1, col, label)
        cell.font = Font(bold=True, color="0F172A")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center")

    count = 0
    for row, product in enumerate(products, 2):
        count += 1
        for col, (key, _label) in enumerate(EXPORT_HEADERS, 1):
            value = product.get(key, "")
            if key == "is_active":
                value = "Đang bán" if int(value or 0) == 1 else "Ngừng bán"
            ws.cell(row, col, value)

    widths = [32, 18, 18, 23, 15, 16, 16, 14, 16, 16]
    for index, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(index)].width = width
    ws.row_dimensions[1].height = 28
    wb.save(path)
    return count


def create_import_template(path: str) -> None:
    export_products(path, [])


def _read_rows(path: str) -> Tuple[List[str], List[List[Any]]]:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".csv":
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.reader(handle))
        if not rows:
            return [], []
        return [str(x or "") for x in rows[0]], rows[1:]

    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return [], []
    return [str(x or "") for x in rows[0]], [list(row) for row in rows[1:]]


def import_products(path: str, update_duplicates: bool = True) -> Dict[str, Any]:
    headers, rows = _read_rows(path)
    mapped: Dict[int, str] = {}
    for index, header in enumerate(headers):
        key = ALIAS_TO_KEY.get(_plain(header))
        if key and key not in mapped.values():
            mapped[index] = key

    if "name" not in mapped.values():
        raise ValueError("Không tìm thấy cột Tên sản phẩm/Tên hàng hóa trong file.")

    existing = list_products("", limit=100000)
    by_sku = {_plain(x.get("sku")): x for x in existing if _plain(x.get("sku"))}
    by_barcode = {_plain(x.get("barcode")): x for x in existing if _plain(x.get("barcode"))}
    by_name = {_plain(x.get("name")): x for x in existing if _plain(x.get("name"))}

    result = {"created": 0, "updated": 0, "skipped": 0, "errors": []}
    for excel_row, values in enumerate(rows, 2):
        raw = {key: (values[index] if index < len(values) else None) for index, key in mapped.items()}
        name = str(raw.get("name") or "").strip()
        if not name:
            if any(value not in (None, "") for value in values):
                result["errors"].append(f"Dòng {excel_row}: thiếu tên sản phẩm")
            continue

        data = {
            "name": name,
            "sku": str(raw.get("sku") or "").strip(),
            "barcode": str(raw.get("barcode") or "").strip(),
            "category": str(raw.get("category") or "Khác").strip() or "Khác",
            "unit": str(raw.get("unit") or "cái").strip() or "cái",
            "cost_price": _number(raw.get("cost_price")),
            "selling_price": _number(raw.get("selling_price")),
            "stock": _number(raw.get("stock")),
            "min_stock": _number(raw.get("min_stock"), 5),
            "is_active": _active(raw.get("is_active")),
        }

        match = None
        if _plain(data["sku"]):
            match = by_sku.get(_plain(data["sku"]))
        if match is None and _plain(data["barcode"]):
            match = by_barcode.get(_plain(data["barcode"]))
        if match is None:
            match = by_name.get(_plain(data["name"]))

        try:
            if match:
                if update_duplicates:
                    merged = dict(match)
                    merged.update(data)
                    save_product(match["id"], merged)
                    result["updated"] += 1
                else:
                    result["skipped"] += 1
            else:
                create_product(data)
                result["created"] += 1
                new_key = {"id": None, **data}
                if _plain(data["sku"]): by_sku[_plain(data["sku"])] = new_key
                if _plain(data["barcode"]): by_barcode[_plain(data["barcode"])] = new_key
                by_name[_plain(data["name"])] = new_key
        except Exception as exc:
            result["errors"].append(f"Dòng {excel_row}: {exc}")
    return result

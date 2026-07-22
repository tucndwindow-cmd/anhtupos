from database import (
    get_products, count_products, get_product_summary,
    add_product, update_product, delete_product,
)


DEFAULT_PRODUCT = {
    "name": "",
    "sku": "",
    "category": "Khác",
    "cost_price": 0,
    "selling_price": 0,
    "stock": 0,
    "min_stock": 5,
    "barcode": "",
    "unit": "cái",
    "unit2_name": "",
    "unit2_qty": 0,
    "unit2_price": 0,
    "unit3_name": "",
    "unit3_qty": 0,
    "unit3_price": 0,
    "image_url": "",
    "is_active": 1,
}


def list_products(keyword="", limit=100, offset=0):
    return get_products(search=keyword, limit=limit, offset=offset)


def product_count(keyword=""):
    return count_products(search=keyword)


def product_summary(keyword=""):
    return get_product_summary(search=keyword)


def normalize_product(data):
    item = dict(DEFAULT_PRODUCT)
    item.update(data or {})

    for key in [
        "cost_price", "selling_price", "stock", "min_stock",
        "unit2_qty", "unit2_price", "unit3_qty", "unit3_price",
    ]:
        try:
            item[key] = float(item.get(key, 0) or 0)
        except Exception:
            item[key] = 0

    item["is_active"] = 1 if item.get("is_active", 1) else 0
    return item


def create_product(data):
    add_product(normalize_product(data))


def save_product(product_id, data):
    update_product(product_id, normalize_product(data))


def remove_product(product_id):
    delete_product(product_id)

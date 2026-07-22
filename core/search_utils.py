"""Tiện ích tìm kiếm tiếng Việt dùng chung cho ANTU POS."""
from __future__ import annotations

import re
import unicodedata

_SPACE_RE = re.compile(r"\s+")
_NON_WORD_RE = re.compile(r"[^0-9a-z\s]+")


def normalize_search_text(value: object) -> str:
    """Chuẩn hóa chuỗi để tìm không dấu, không phân biệt hoa/thường.

    Giữ chữ và số, đổi đ/Đ thành d, loại dấu tiếng Việt và gom khoảng trắng.
    Hàm thuần, ổn định để có thể đăng ký làm SQLite deterministic function.
    """
    text = str(value or "").strip().lower().replace("đ", "d")
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    text = _NON_WORD_RE.sub(" ", text)
    return _SPACE_RE.sub(" ", text).strip()


def search_tokens(value: object) -> list[str]:
    return [token for token in normalize_search_text(value).split(" ") if token]

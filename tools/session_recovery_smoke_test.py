from __future__ import annotations

import json
import os
import tempfile
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="antu_session_") as tmp:
        os.environ["LOCALAPPDATA"] = tmp
        from core import session_recovery as sr

        assert sr.mark_app_started() is False
        first = json.loads(sr.SESSION_STATE_FILE.read_text(encoding="utf-8"))
        assert first["status"] == "running"

        # Simulate a second start without a clean shutdown.
        assert sr.mark_app_started() is True
        assert sr.previous_run_was_unclean() is True

        cart = [{
            "product_id": 7,
            "product_name": "Sản phẩm thử",
            "quantity": 2,
            "sale_unit": "cái",
            "stock_ratio": 1,
            "unit_price": 15000,
            "cost_price": 9000,
            "subtotal": 30000,
            "product_data": {"non_serializable": object()},
            "units": [{"name": "cái", "ratio": 1}],
        }]
        sr.save_sales_draft(cart, {"id": 3, "name": "Khách thử"})
        draft = sr.load_sales_draft()
        assert draft and draft["cart"][0]["product_id"] == 7
        assert "product_data" not in draft["cart"][0]
        assert "units" not in draft["cart"][0]
        assert draft["customer"]["id"] == 3

        # Verify the file is valid and no temporary write remains.
        json.loads(sr.SALES_DRAFT_FILE.read_text(encoding="utf-8"))
        assert not Path(str(sr.SALES_DRAFT_FILE) + ".tmp").exists()

        sr.clear_sales_draft()
        assert sr.load_sales_draft() is None
        sr.mark_app_closed_cleanly()
        closed = json.loads(sr.SESSION_STATE_FILE.read_text(encoding="utf-8"))
        assert closed["status"] == "closed"

    print("SESSION_RECOVERY_PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

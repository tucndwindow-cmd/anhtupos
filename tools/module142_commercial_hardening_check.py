from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import license as licensing

FIXTURE_KEY = 'ANTU1.eyJjdXN0b21lciI6IkNvbW1lcmNpYWwgUUEiLCJleHBpcmVzX2F0IjoiMjAyNy0wNy0yMSIsImlzc3VlZF9hdCI6IjIwMjYtMDctMjEiLCJtYWNoaW5lX2lkIjoiVEVTVE1BQ0hJTkUxNDIiLCJub3RlIjoiTW9kdWxlMTQyIGZpeHR1cmUiLCJwaG9uZSI6IiIsInBsYW4iOiJ5ZWFyIiwicGxhbl9sYWJlbCI6IjEgbsSDbSIsInByb2R1Y3QiOiJBTiBUVSBQT1MgUHJvZmVzc2lvbmFsIiwic2VyaWFsIjoiTEstMjAyNjA3MjEtVEVTVDE0MiIsInZlcnNpb24iOjF9.QcHKJRJYFTVvFdPkEdQ3DvAK7tkqaqFWRUVL9rIqxv1nbZmfbs1Ce1VT0OMeBt0wPEEMH30G4cCKUmvmCki_iyFKO0u6Xyf1N8NBWrklNDAIqspih_mLWsCcJKum7zfmxpk9gfpeJO-OHJQPTumsgs204XF3LOURB6qpxgCpepbx4ANRzvP-t55D97F4qHf_ChW3H0X9Ciz3Yhg1TuspzC5SZb0s7KvUEOFIA45CkP_m2z0op6t-0cE3PtaJ45gZuYlbeUPEdHsMRxFvuz9FH0Pl-97tEJahySIpacIeK1L6V8NxrfGczpsTS3xfptUJH51Sq9YPAtox5Vv8s8h5zw'


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> None:
    info = json.loads((ROOT / "version.json").read_text(encoding="utf-8"))
    require(info.get("module") == "Module142", "Metadata module chưa đúng")
    require(info.get("version") == "3.1.1", "Metadata version chưa đúng")

    payload = licensing._decode_rsa_key(FIXTURE_KEY)
    require(payload is not None, "Không xác minh được key RSA chuẩn")
    require(payload.get("machine_id") == "TESTMACHINE142", "Machine ID trong key sai")

    altered = FIXTURE_KEY[:-1] + ("A" if FIXTURE_KEY[-1] != "A" else "B")
    require(licensing._decode_rsa_key(altered) is None, "Key bị sửa vẫn được chấp nhận")

    try:
        licensing.generate_license("TESTMACHINE142", "YEARLY")
    except RuntimeError:
        pass
    else:
        raise AssertionError("Trình tạo key HMAC vẫn hoạt động trong bản khách hàng")

    forbidden = [p for p in ROOT.rglob("private_key.pem") if "__pycache__" not in p.parts]
    require(not forbidden, f"Phát hiện private key trong gói khách hàng: {forbidden}")

    source = (ROOT / "license.py").read_text(encoding="utf-8")
    require("_windows_machine_material" in source, "Chưa có Machine ID gắn với Windows/phần cứng")
    require("Preserve an existing installation ID" in source, "Thiếu cơ chế tương thích khi nâng cấp")

    print("MODULE142_COMMERCIAL_HARDENING_PASS")


if __name__ == "__main__":
    main()

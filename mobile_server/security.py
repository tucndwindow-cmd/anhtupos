import json, secrets
from pathlib import Path

CONFIG_PATH = Path(__file__).with_name("mobile_config.json")

def load_config():
    if CONFIG_PATH.exists():
        data=json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    else:
        data={}
    data.setdefault("enabled", True)
    data.setdefault("host", "0.0.0.0")
    data.setdefault("port", 8765)
    data.setdefault("max_devices", 5)
    data.setdefault("allow_legacy_token", False)
    # api_token chỉ giữ để tương thích các bản Mobile cũ. Module149+ dùng device token riêng.
    if not data.get("api_token") or data.get("api_token") == "CHANGE_ON_FIRST_RUN":
        data["api_token"]=secrets.token_urlsafe(24)
    CONFIG_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return data

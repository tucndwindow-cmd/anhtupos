from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
auth = (ROOT / "services" / "auth_service.py").read_text(encoding="utf-8")
login = (ROOT / "ui" / "login_dialog.py").read_text(encoding="utf-8")
app = (ROOT / "core" / "app.py").read_text(encoding="utf-8")

problems = []
for rel in ["services/auth_service.py", "ui/change_password_dialog.py", "ui/login_dialog.py", "core/app.py"]:
    try:
        ast.parse((ROOT / rel).read_text(encoding="utf-8"), filename=rel)
    except SyntaxError as exc:
        problems.append(f"Lỗi cú pháp {rel}: {exc}")

checks = {
    "PBKDF2 salted password hashing": "pbkdf2_hmac" in auth and "os.urandom" in auth,
    "constant-time password comparison": "hmac.compare_digest" in auth,
    "legacy SHA256 migration": "needs_upgrade" in auth and "_legacy_sha256" in auth,
    "default password must be changed": "must_change_password" in auth and "ChangePasswordDialog" in app,
    "login password is not prefilled": 'self.password.setText("admin123")' not in login,
    "minimum password policy": "ít nhất 8 ký tự" in auth,
}
for name, ok in checks.items():
    if not ok:
        problems.append(name)

if problems:
    print("=== AUTH SECURITY CHECK FAILED ===")
    for item in problems:
        print("-", item)
    sys.exit(1)
print("=== AUTH SECURITY CHECK PASS ===")

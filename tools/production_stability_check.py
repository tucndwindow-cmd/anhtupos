from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
bad=[]

db=(ROOT/"database.py").read_text(encoding="utf-8",errors="ignore")
err=(ROOT/"core"/"error_handler.py").read_text(encoding="utf-8",errors="ignore")

for token in ["timeout=15.0", "PRAGMA busy_timeout = 15000", "PRAGMA foreign_keys = ON"]:
    if token not in db:
        bad.append("database.py thiếu " + token)

for token in ["RotatingFileHandler", "maxBytes=2 * 1024 * 1024", "backupCount=5"]:
    if token not in err:
        bad.append("error_handler.py thiếu " + token)

if bad:
    print("=== PRODUCTION STABILITY CHECK FAILED ===")
    for x in bad: print("-",x)
    sys.exit(1)

print("=== PRODUCTION STABILITY CHECK PASS ===")

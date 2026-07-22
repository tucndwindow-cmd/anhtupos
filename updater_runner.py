from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from core.updater import install_package_now, log_update, save_installed_version, write_json, UPDATE_STATE_FILE
from core.paths import UPDATE_DIR


def _is_windows() -> bool:
    return os.name == "nt"


def _wait_old_process(old_pid: int | None, seconds: int = 90) -> None:
    if not old_pid:
        return
    log_update(f"Đợi phần mềm cũ thoát, PID={old_pid}")
    for _ in range(seconds):
        try:
            if _is_windows():
                out = subprocess.run(
                    ["tasklist", "/FI", f"PID eq {old_pid}"],
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
                if str(old_pid) not in out.stdout:
                    return
            else:
                os.kill(old_pid, 0)
        except Exception:
            return
        time.sleep(1)
    log_update("Hết thời gian chờ app cũ thoát, vẫn tiếp tục thử cập nhật.")


def _restart_app(target_dir: Path) -> None:
    exe_candidates = [
        target_dir / "AN TU POS.exe",
        target_dir / "ANTU POS.exe",
        target_dir / "main.exe",
    ]
    for exe in exe_candidates:
        if exe.exists():
            subprocess.Popen([str(exe)], cwd=str(target_dir))
            log_update(f"Đã mở lại app bằng exe: {exe}")
            return
    main_py = target_dir / "main.py"
    if main_py.exists():
        subprocess.Popen([sys.executable, str(main_py)], cwd=str(target_dir))
        log_update(f"Đã mở lại app bằng Python: {main_py}")


def main():
    if len(sys.argv) < 2:
        return

    plan_path = Path(sys.argv[1])
    old_pid = int(sys.argv[2]) if len(sys.argv) >= 3 and sys.argv[2].isdigit() else None

    try:
        _wait_old_process(old_pid)

        with open(plan_path, "r", encoding="utf-8") as f:
            plan = json.load(f)

        package = Path(plan["package"])
        target_dir = Path(plan["target_dir"])
        manifest = plan.get("manifest") or {}
        install_package_now(package, target_dir, manifest=manifest)
        if manifest:
            save_installed_version(manifest)
        write_json(UPDATE_DIR / "last_update_result.json", {
            "ok": True,
            "version": plan.get("version"),
            "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "package": str(package),
        })

        try:
            plan_path.unlink(missing_ok=True)
        except Exception:
            pass

        _restart_app(target_dir)
    except Exception as exc:
        log_update(f"LỖI CẬP NHẬT: {exc}")
        try:
            write_json(UPDATE_DIR / "last_update_result.json", {
                "ok": False,
                "error": f"{type(exc).__name__}: {exc}",
                "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            })
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from urllib.parse import urlparse
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Any

from core.paths import (
    APP_DATA_DIR,
    BASE_DIR,
    BACKUP_DIR,
    LOCAL_VERSION_FILE,
    LOG_DIR,
    UPDATE_DIR,
    VERSION_FILE,
    ensure_app_dirs,
    )
from core.backup_manager import create_verified_backup



UPDATE_CONFIG_FILE = BASE_DIR / "update_config.json"
UPDATE_LOG_FILE = LOG_DIR / "updater.log"
DEFAULT_CONFIG = {
    "enabled": False,
    "manifest_url": "",
    "manifest_urls": [],
    "channel": "stable",
    "check_on_start": True,
    "timeout_seconds": 15,
    "resume_download": True,
    "keep_program_backups": 3,
    "require_https": True,
}


ALLOWED_CHANNELS = {"stable", "beta"}
MAX_UPDATE_SIZE_BYTES = 500 * 1024 * 1024
PROTECTED_NAMES = {"antu_pos.db", "license.key", "machine.id"}
PROTECTED_DIRS = {"data", "backups", "backup", "logs", "license", "update"}
UPDATE_STATE_FILE = UPDATE_DIR / "update_state.json"
STARTUP_CONFIRM_FILE = UPDATE_DIR / "startup_confirm.json"



def log_update(message: str) -> None:
    """Ghi log cập nhật vào AppData, không làm dừng phần mềm nếu ghi log lỗi."""
    try:
        ensure_app_dirs()
        with open(UPDATE_LOG_FILE, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
    except Exception:
        pass


def _parse_version(v: str) -> tuple:
    """So sánh version kiểu 2.0.22, 2.0.22-beta vẫn ổn ở mức cơ bản."""
    parts = []
    for p in str(v).replace("-", ".").replace("_", ".").split("."):
        if p == "":
            continue
        try:
            parts.append(int(p))
        except Exception:
            parts.append(p)
    return tuple(parts) or (0,)


def read_json(path: Path, default: Any = None) -> Any:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def get_current_version() -> dict:
    """Ưu tiên version trong thư mục chương trình, sau đó tới AppData."""
    version = read_json(VERSION_FILE, None)
    if not version:
        version = read_json(LOCAL_VERSION_FILE, None)
    return version or {"version": "0.0.0"}


def save_installed_version(version_info: dict) -> None:
    """Lưu dấu version đã cài vào AppData để tra cứu sau cập nhật."""
    current = get_current_version()
    data = dict(current)
    data.update(version_info or {})
    data["installed_at"] = datetime.now().isoformat(timespec="seconds")
    write_json(LOCAL_VERSION_FILE, data)


def get_update_config() -> dict:
    if not UPDATE_CONFIG_FILE.exists():
        write_json(UPDATE_CONFIG_FILE, DEFAULT_CONFIG)
        return dict(DEFAULT_CONFIG)
    cfg = read_json(UPDATE_CONFIG_FILE, {}) or {}
    merged = dict(DEFAULT_CONFIG)
    merged.update(cfg)
    return merged


def load_manifest(manifest_url: str) -> dict:
    if not manifest_url:
        raise ValueError("Chưa cấu hình manifest_url trong update_config.json")

    # Cho phép test bằng file local: C:/.../manifest.json hoặc file:///C:/...
    if manifest_url.startswith("file://"):
        local_path = Path(manifest_url.replace("file://", ""))
        return read_json(local_path, {}) or {}

    p = Path(manifest_url)
    if p.exists():
        return read_json(p, {}) or {}

    timeout = int(get_update_config().get("timeout_seconds", 15) or 15)
    with urllib.request.urlopen(manifest_url, timeout=timeout) as response:
        raw = response.read().decode("utf-8")
        return json.loads(raw)


def _manifest_matches_channel(manifest: dict, channel: str) -> bool:
    manifest_channel = str(manifest.get("channel", "stable") or "stable")
    return manifest_channel == str(channel or "stable")



def validate_manifest(manifest: dict, expected_channel: str | None = None) -> dict:
    """Kiểm tra manifest trước khi hiển thị/tải/cài update."""
    if not isinstance(manifest, dict):
        raise ValueError("Manifest cập nhật không hợp lệ.")

    app = str(manifest.get("app", "AN TU POS") or "AN TU POS").strip()
    if app.upper() != "AN TU POS":
        raise ValueError("Manifest không dành cho AN TU POS.")

    version = str(manifest.get("version", "") or "").strip()
    if not version or not re.fullmatch(r"\d+\.\d+\.\d+(?:[-._][A-Za-z0-9]+)?", version):
        raise ValueError("Manifest có version không hợp lệ.")

    channel = str(manifest.get("channel", "stable") or "stable").strip().lower()
    if channel not in ALLOWED_CHANNELS:
        raise ValueError("Kênh cập nhật không hợp lệ.")
    if expected_channel and channel != str(expected_channel).strip().lower():
        raise ValueError("Manifest không đúng kênh cập nhật đã chọn.")

    package_url = str(manifest.get("package_url") or manifest.get("url") or "").strip()
    if not package_url:
        raise ValueError("Manifest không có package_url.")

    sha256 = str(manifest.get("sha256", "") or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha256):
        raise ValueError("Manifest thiếu SHA256 hợp lệ.")

    normalized = dict(manifest)
    normalized["app"] = "AN TU POS"
    normalized["version"] = version
    normalized["channel"] = channel
    normalized["package_url"] = package_url
    normalized["sha256"] = sha256
    return normalized


def _safe_zip_members(z: zipfile.ZipFile) -> list[zipfile.ZipInfo]:
    """Chặn path traversal, symlink và file dữ liệu nhạy cảm trong gói update."""
    members = []
    for info in z.infolist():
        name = info.filename.replace("\\", "/")
        path = Path(name)
        if not name or name.startswith("/") or ".." in path.parts:
            raise ValueError(f"Gói cập nhật chứa đường dẫn không an toàn: {name}")
        if path.drive or re.match(r"^[A-Za-z]:", name):
            raise ValueError(f"Gói cập nhật chứa đường dẫn tuyệt đối: {name}")

        # Unix symlink bit.
        mode = (info.external_attr >> 16) & 0o170000
        if mode == 0o120000:
            raise ValueError(f"Gói cập nhật chứa symbolic link không được phép: {name}")

        lower_parts = {part.lower() for part in path.parts}
        if path.name.lower() in PROTECTED_NAMES or lower_parts.intersection(PROTECTED_DIRS):
            raise ValueError(f"Gói cập nhật cố ghi vào vùng dữ liệu được bảo vệ: {name}")
        members.append(info)
    return members


def validate_update_package(package_path: Path, manifest: dict | None = None) -> dict:
    package_path = Path(package_path)
    if not package_path.exists() or package_path.stat().st_size <= 0:
        raise ValueError("File cập nhật không tồn tại hoặc bị rỗng.")
    if package_path.stat().st_size > MAX_UPDATE_SIZE_BYTES:
        raise ValueError("Gói cập nhật vượt quá giới hạn 500MB.")
    if package_path.suffix.lower() != ".zip":
        raise ValueError("Gói cập nhật phải là file ZIP.")

    with zipfile.ZipFile(package_path, "r") as z:
        members = _safe_zip_members(z)
        total_uncompressed = sum(max(0, x.file_size) for x in members)
        if total_uncompressed > 1024 * 1024 * 1024:
            raise ValueError("Gói cập nhật giải nén vượt quá giới hạn 1GB.")
        bad = z.testzip()
        if bad:
            raise ValueError(f"Gói ZIP bị lỗi tại file: {bad}")
        files = [x.filename for x in members if not x.is_dir()]
        if not files:
            raise ValueError("Gói cập nhật không có file chương trình.")

        version_candidates = [x for x in members if Path(x.filename).name.lower() == "version.json"]
        package_version = ""
        if version_candidates:
            with z.open(version_candidates[0]) as f:
                package_version = str(json.loads(f.read().decode("utf-8")).get("version", "") or "")

    actual_sha = _sha256(package_path)
    if manifest:
        expected = str(manifest.get("version", "") or "")
        if package_version and package_version != expected:
            raise ValueError(
                f"Version trong gói ({package_version}) không khớp manifest ({expected})."
            )
        expected_sha = str(manifest.get("sha256", "") or "").lower()
        if expected_sha and actual_sha.lower() != expected_sha:
            raise ValueError("SHA256 của gói cập nhật không khớp manifest.")

    return {
        "path": str(package_path),
        "size": package_path.stat().st_size,
        "sha256": actual_sha,
        "file_count": len(files),
        "package_version": package_version,
    }


def _safe_extract_zip(package_path: Path, destination: Path) -> None:
    with zipfile.ZipFile(package_path, "r") as z:
        members = _safe_zip_members(z)
        root = destination.resolve()
        for info in members:
            target = (destination / info.filename).resolve()
            if root != target and root not in target.parents:
                raise ValueError(f"Đường dẫn giải nén vượt ngoài thư mục tạm: {info.filename}")
        z.extractall(destination, members=members)

def _configured_manifest_urls(cfg: dict) -> list[str]:
    urls: list[str] = []
    primary = str(cfg.get("manifest_url", "") or "").strip()
    if primary:
        urls.append(primary)
    for value in cfg.get("manifest_urls", []) or []:
        value = str(value or "").strip()
        if value and value not in urls:
            urls.append(value)
    return urls


def _require_secure_url(url: str, cfg: dict, label: str) -> None:
    if not cfg.get("require_https", True):
        return
    if url.startswith("file://") or Path(url).exists():
        return
    parsed = urlparse(url)
    if parsed.scheme.lower() != "https":
        raise ValueError(f"{label} phải dùng HTTPS trong chế độ production.")


def _load_first_available_manifest(cfg: dict) -> tuple[dict, str]:
    urls = _configured_manifest_urls(cfg)
    if not urls:
        raise ValueError("Chưa cấu hình manifest_url hoặc manifest_urls trong update_config.json")
    errors = []
    for url in urls:
        try:
            _require_secure_url(url, cfg, "Manifest URL")
            manifest = validate_manifest(load_manifest(url), expected_channel=cfg.get("channel", "stable"))
            _require_secure_url(manifest.get("package_url", ""), cfg, "Package URL")
            return manifest, url
        except Exception as exc:
            errors.append(f"{url}: {type(exc).__name__}: {exc}")
            log_update(f"Manifest server failed: {errors[-1]}")
    raise RuntimeError("Không kết nối được máy chủ cập nhật. " + " | ".join(errors))


def check_for_update() -> dict:
    cfg = get_update_config()
    current = get_current_version()

    result = {
        "available": False,
        "enabled": bool(cfg.get("enabled")),
        "current_version": current.get("version", "0.0.0"),
        "latest_version": None,
        "manifest": None,
        "manifest_source": None,
        "message": "",
    }

    if not cfg.get("enabled"):
        result["message"] = "Tự động cập nhật đang tắt."
        return result

    manifest, manifest_source = _load_first_available_manifest(cfg)
    result["manifest"] = manifest
    result["manifest_source"] = manifest_source

    latest = manifest.get("version")
    result["latest_version"] = latest

    if not latest:
        result["message"] = "Manifest không có trường version."
        return result

    if _parse_version(latest) > _parse_version(result["current_version"]):
        result["available"] = True
        result["message"] = "Có phiên bản mới."
    else:
        result["message"] = "Bạn đang dùng phiên bản mới nhất."

    return result


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _download_http_resumable(url: str, target: Path, timeout: int) -> None:
    """Tải HTTP có tiếp tục file .part khi máy mất mạng hoặc app bị đóng."""
    part = target.with_suffix(target.suffix + ".part")
    existing = part.stat().st_size if part.exists() else 0
    headers = {"User-Agent": "AN-TU-POS-Updater"}
    if existing > 0:
        headers["Range"] = f"bytes={existing}-"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            status = int(getattr(response, "status", 200) or 200)
            # Máy chủ không hỗ trợ Range: tải lại từ đầu để tránh file ghép sai.
            if existing and status != 206:
                existing = 0
                part.unlink(missing_ok=True)
            mode = "ab" if existing and status == 206 else "wb"
            total = existing
            with open(part, mode) as out:
                while True:
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > MAX_UPDATE_SIZE_BYTES:
                        raise ValueError("Gói cập nhật vượt quá giới hạn 500MB.")
                    out.write(chunk)
                    out.flush()
            part.replace(target)
    except Exception:
        # Giữ .part để lần sau tiếp tục, không đổi tên thành gói hoàn chỉnh.
        raise


def download_update(manifest: dict) -> Path:
    ensure_app_dirs()
    UPDATE_DIR.mkdir(parents=True, exist_ok=True)
    manifest = validate_manifest(manifest)

    package_url = manifest.get("package_url") or manifest.get("url")
    if not package_url:
        raise ValueError("Manifest không có package_url.")

    safe_version = str(manifest.get("version", "new")).replace("/", "_").replace("\\", "_")
    target = UPDATE_DIR / f"update_{safe_version}.zip"
    log_update(f"Bắt đầu tải gói cập nhật: {package_url}")
    write_json(UPDATE_STATE_FILE, {"stage": "downloading", "version": safe_version, "url": package_url, "started_at": datetime.now().isoformat(timespec="seconds")})

    try:
        if package_url.startswith("file://"):
            src = Path(package_url.replace("file://", ""))
            shutil.copy2(str(src), str(target))
        else:
            p = Path(package_url)
            if p.exists():
                shutil.copy2(str(p), str(target))
            else:
                timeout = int(get_update_config().get("timeout_seconds", 15) or 15)
                _download_http_resumable(package_url, target, timeout)

        expected = manifest.get("sha256")
        if expected:
            actual = _sha256(target)
            if actual.lower() != str(expected).lower():
                target.unlink(missing_ok=True)
                target.with_suffix(target.suffix + ".part").unlink(missing_ok=True)
                raise ValueError("File cập nhật không đúng mã SHA256, đã hủy cập nhật.")

        package_info = validate_update_package(target, manifest)
        write_json(UPDATE_STATE_FILE, {"stage": "downloaded", "version": safe_version, "package": str(target), "sha256": package_info["sha256"], "finished_at": datetime.now().isoformat(timespec="seconds")})
        log_update(f"Đã tải và xác minh gói cập nhật: {package_info}")
        return target
    except Exception as exc:
        write_json(UPDATE_STATE_FILE, {"stage": "download_interrupted", "version": safe_version, "error": f"{type(exc).__name__}: {exc}", "part_file": str(target.with_suffix(target.suffix + ".part")), "updated_at": datetime.now().isoformat(timespec="seconds")})
        raise

def prepare_and_run_update(manifest: dict, package_path: Path) -> None:
    """Backup DB, xác minh gói, ghi kế hoạch và chạy updater riêng."""
    manifest = validate_manifest(manifest)
    package_info = validate_update_package(package_path, manifest)
    backup_path = create_verified_backup("before_update")
    log_update(f"Backup trước cập nhật đã kiểm tra hợp lệ: {backup_path}")

    plan = {
        "package": str(package_path),
        "target_dir": str(BASE_DIR),
        "version": manifest.get("version"),
        "manifest": manifest,
        "notes": manifest.get("notes", []),
        "old_pid": os.getpid(),
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "database_backup": str(backup_path),
        "package_sha256": package_info["sha256"],
        "package_size": package_info["size"],
    }
    plan_path = UPDATE_DIR / "pending_update.json"
    write_json(plan_path, plan)
    write_json(UPDATE_STATE_FILE, {"stage": "ready_to_install", "version": manifest.get("version"), "plan": str(plan_path), "program_dir": str(BASE_DIR), "created_at": datetime.now().isoformat(timespec="seconds")})

    updater_exe = BASE_DIR / "ANTU Updater.exe"
    runner = BASE_DIR / "updater_runner.py"

    log_update(f"Khởi chạy updater riêng với plan: {plan_path}")
    if getattr(sys, "frozen", False):
        if not updater_exe.exists():
            raise FileNotFoundError("Không tìm thấy ANTU Updater.exe trong bản cài.")
        command = [str(updater_exe), str(plan_path), str(os.getpid())]
    else:
        if not runner.exists():
            raise FileNotFoundError("Không tìm thấy updater_runner.py")
        command = [sys.executable, str(runner), str(plan_path), str(os.getpid())]

    if getattr(sys, "frozen", False) and os.name == "nt":
        import ctypes
        params = subprocess.list2cmdline(command[1:])
        result = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", command[0], params, str(BASE_DIR), 1
        )
        if int(result) <= 32:
            raise PermissionError("Không thể cấp quyền quản trị cho trình cập nhật.")
    else:
        subprocess.Popen(command, cwd=str(BASE_DIR), close_fds=True)


def _copy_program_backup(target_dir: Path) -> Path:
    backup_root = BACKUP_DIR / "program_files"
    backup_root.mkdir(parents=True, exist_ok=True)
    target = backup_root / f"program_before_update_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    skip_dirs = {"__pycache__", ".git", "build", "dist"}
    skip_names = {"antu_pos.db"}
    target.mkdir(parents=True, exist_ok=True)
    for src in target_dir.rglob("*"):
        rel = src.relative_to(target_dir)
        if any(part in skip_dirs for part in rel.parts):
            continue
        if src.name in skip_names:
            continue
        dst = target / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                shutil.copy2(src, dst)
            except PermissionError:
                # File đang khóa thì bỏ qua, updater vẫn tiếp tục với các file còn lại.
                log_update(f"Bỏ qua file đang khóa khi backup chương trình: {src}")
    return target


def _prune_program_backups(keep: int | None = None) -> None:
    keep = int(keep or get_update_config().get("keep_program_backups", 3) or 3)
    root = BACKUP_DIR / "program_files"
    if not root.exists():
        return
    backups = sorted((p for p in root.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in backups[max(1, keep):]:
        shutil.rmtree(old, ignore_errors=True)


def rollback_program_files(program_backup: Path, target_dir: Path) -> None:
    """Khôi phục file chương trình; tuyệt đối không đụng database/AppData."""
    program_backup = Path(program_backup)
    target_dir = Path(target_dir)
    if not program_backup.exists():
        raise FileNotFoundError(f"Không tìm thấy bản sao chương trình: {program_backup}")
    for src in program_backup.rglob("*"):
        rel = src.relative_to(program_backup)
        dst = target_dir / rel
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def confirm_update_startup() -> None:
    """Đánh dấu bản cập nhật đã khởi động thành công sau migrations."""
    state = read_json(UPDATE_STATE_FILE, {}) or {}
    if state.get("stage") not in {"installed_waiting_startup", "installed"}:
        return
    data = {"ok": True, "version": get_current_version().get("version"), "confirmed_at": datetime.now().isoformat(timespec="seconds")}
    write_json(STARTUP_CONFIRM_FILE, data)
    state.update({"stage": "startup_confirmed", "startup_confirmed_at": data["confirmed_at"]})
    write_json(UPDATE_STATE_FILE, state)
    log_update(f"Bản cập nhật đã khởi động thành công: {data['version']}")


def install_package_now(package_path: Path, target_dir: Path, manifest: dict | None = None) -> None:
    """Cài update an toàn, tự rollback file chương trình nếu ghi đè thất bại."""
    ensure_app_dirs()
    package_info = validate_update_package(package_path, manifest)
    log_update(f"Bắt đầu cài cập nhật: {package_info} vào {target_dir}")
    program_backup = _copy_program_backup(target_dir)
    write_json(UPDATE_STATE_FILE, {"stage": "installing", "program_backup": str(program_backup), "target_dir": str(target_dir), "version": (manifest or {}).get("version"), "started_at": datetime.now().isoformat(timespec="seconds")})
    log_update(f"Backup file chương trình trước khi ghi đè: {program_backup}")

    temp_dir = UPDATE_DIR / "extracting"
    if temp_dir.exists():
        shutil.rmtree(temp_dir, ignore_errors=True)
    temp_dir.mkdir(parents=True, exist_ok=True)

    _safe_extract_zip(package_path, temp_dir)

    # Nếu zip chứa 1 thư mục gốc, dùng thư mục đó làm source.
    children = [p for p in temp_dir.iterdir()]
    source_dir = children[0] if len(children) == 1 and children[0].is_dir() else temp_dir

    skip_names = {"antu_pos.db", "license.key", "machine.id"}
    skip_dirs = {"backups", "backup", "data", "update", "logs", "license", "__pycache__"}

    copied = 0
    try:
        for src in source_dir.rglob("*"):
            rel = src.relative_to(source_dir)
            if any(part.lower() in skip_dirs for part in rel.parts):
                continue
            if src.name.lower() in skip_names:
                continue
            dst = target_dir / rel
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                copied += 1

        installed_version = read_json(target_dir / "version.json", {}).get("version", "unknown")
        if manifest and installed_version != manifest.get("version"):
            raise RuntimeError(
                f"Version sau cập nhật ({installed_version}) không khớp manifest ({manifest.get('version')})."
            )
        save_installed_version({"version": installed_version})
        write_json(UPDATE_STATE_FILE, {"stage": "installed_waiting_startup", "program_backup": str(program_backup), "target_dir": str(target_dir), "version": installed_version, "copied_files": copied, "installed_at": datetime.now().isoformat(timespec="seconds")})
        _prune_program_backups()
        log_update(f"Cài cập nhật hoàn tất. Số file đã ghi: {copied}")
    except Exception as exc:
        log_update(f"Cài update lỗi, bắt đầu rollback chương trình: {exc}")
        rollback_program_files(program_backup, target_dir)
        write_json(UPDATE_STATE_FILE, {"stage": "rolled_back", "program_backup": str(program_backup), "target_dir": str(target_dir), "error": f"{type(exc).__name__}: {exc}", "rolled_back_at": datetime.now().isoformat(timespec="seconds")})
        log_update("Rollback file chương trình hoàn tất.")
        raise
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

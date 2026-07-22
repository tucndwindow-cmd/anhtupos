from __future__ import annotations
import json, os
from datetime import datetime
from database import get_connection, get_vietnam_time

try:
    from database import APP_DIR
except Exception:
    APP_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.getcwd()), "AN TU POS")
LOG_DIR = os.path.join(APP_DIR, "logs")
ACTIVITY_FILE = os.path.join(LOG_DIR, "activity.log")
MAX_SIZE = 5 * 1024 * 1024
MAX_FILES = 3

def _ensure_dir(): os.makedirs(LOG_DIR, exist_ok=True)
def rotate_logs():
    _ensure_dir()
    if not os.path.exists(ACTIVITY_FILE) or os.path.getsize(ACTIVITY_FILE) < MAX_SIZE: return
    oldest=os.path.join(LOG_DIR,f"activity_{MAX_FILES}.log")
    if os.path.exists(oldest): os.remove(oldest)
    for i in range(MAX_FILES-1,0,-1):
        src=os.path.join(LOG_DIR,f"activity_{i}.log"); dst=os.path.join(LOG_DIR,f"activity_{i+1}.log")
        if os.path.exists(src): os.rename(src,dst)
    os.rename(ACTIVITY_FILE,os.path.join(LOG_DIR,"activity_1.log"))

def _safe_json(value):
    if value in (None, ""): return ""
    if isinstance(value, str): return value
    return json.dumps(value, ensure_ascii=False, default=str, sort_keys=True)

def log_activity(action, detail="", category="system", entity_type="", entity_id="", before=None, after=None, success=True):
    """Ghi audit vào DB và file. Tương thích API log_activity cũ."""
    try:
        from services.auth_service import current_user
        user=current_user(); uid=user.id; username=user.username; role=user.role
    except Exception:
        uid=0; username="system"; role="system"
    created=get_vietnam_time().strftime("%Y-%m-%d %H:%M:%S")
    conn=get_connection()
    try:
        conn.execute("""INSERT INTO activity_logs(action,detail,user_id,username,role,category,entity_type,entity_id,before_data,after_data,success,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (str(action),str(detail),uid,username,role,str(category),str(entity_type),str(entity_id),_safe_json(before),_safe_json(after),1 if success else 0,created))
        conn.commit()
    finally: conn.close()
    _ensure_dir(); rotate_logs(); now=datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    with open(ACTIVITY_FILE,"a",encoding="utf-8") as f: f.write(f"[{now}] [{username}] [{category}] {action}: {detail}\n")

def read_audit_logs(
    limit=1000,
    keyword="",
    username="",
    category="",
    start_date="",
    end_date="",
    success=None,
):
    conn = get_connection()
    try:
        where = ["1=1"]
        params = []
        if keyword:
            where.append(
                "(action LIKE ? OR detail LIKE ? OR entity_id LIKE ? "
                "OR before_data LIKE ? OR after_data LIKE ?)"
            )
            kw = f"%{keyword.strip()}%"
            params += [kw, kw, kw, kw, kw]
        if username:
            where.append("username=?")
            params.append(username)
        if category:
            where.append("category=?")
            params.append(category)
        if start_date:
            where.append("date(created_at)>=date(?)")
            params.append(start_date)
        if end_date:
            where.append("date(created_at)<=date(?)")
            params.append(end_date)
        if success is not None:
            where.append("success=?")
            params.append(1 if bool(success) else 0)
        params.append(int(limit))
        sql = (
            "SELECT * FROM activity_logs WHERE "
            + " AND ".join(where)
            + " ORDER BY id DESC LIMIT ?"
        )
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()

def audit_users():
    conn=get_connection()
    try: return [r[0] for r in conn.execute("SELECT DISTINCT username FROM activity_logs WHERE COALESCE(username,'')<>'' ORDER BY username").fetchall()]
    finally: conn.close()

def audit_categories():
    conn=get_connection()
    try: return [r[0] for r in conn.execute("SELECT DISTINCT category FROM activity_logs WHERE COALESCE(category,'')<>'' ORDER BY category").fetchall()]
    finally: conn.close()

def read_activity_logs(limit=1000, keyword=""):
    rows=read_audit_logs(limit,keyword)
    return [f"[{r.get('created_at','')}] [{r.get('username') or 'system'}] {r.get('action','')}: {r.get('detail','')}" for r in rows]

def clear_activity_logs():
    from services.auth_service import has_permission
    if not has_permission("clear_activity"): raise PermissionError("Chỉ Admin mới được dọn nhật ký hoạt động.")
    conn=get_connection()
    try: conn.execute("DELETE FROM activity_logs"); conn.commit()
    finally: conn.close()
    _ensure_dir(); open(ACTIVITY_FILE,"w",encoding="utf-8").close()

def export_activity_logs(
    path,
    keyword="",
    username="",
    category="",
    start_date="",
    end_date="",
    success=None,
):
    rows = read_audit_logs(
        100000, keyword, username, category,
        start_date, end_date, success,
    )
    with open(path, "w", encoding="utf-8-sig") as f:
        f.write("Nhật ký hoạt động AN TU POS V2\n")
        f.write(
            f"Xuất lúc: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}\n"
            + "=" * 120 + "\n"
        )
        for r in reversed(rows):
            status = "THÀNH CÔNG" if int(r.get("success", 1) or 0) else "THẤT BẠI"
            f.write(
                f"[{r.get('created_at','')}] "
                f"[{r.get('username','')}/{r.get('role','')}] "
                f"[{r.get('category','')}] [{status}] "
                f"{r.get('action','')}: {r.get('detail','')} | "
                f"{r.get('entity_type','')}#{r.get('entity_id','')}\n"
            )
    return path


def export_activity_logs_excel(
    path,
    keyword="",
    username="",
    category="",
    start_date="",
    end_date="",
    success=None,
):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    rows = read_audit_logs(
        100000, keyword, username, category,
        start_date, end_date, success,
    )

    wb = Workbook()
    ws = wb.active
    ws.title = "Nhat ky"

    headers = [
        "STT", "Thời gian", "Người dùng", "Vai trò", "Nhóm",
        "Trạng thái", "Thao tác", "Loại đối tượng", "Mã đối tượng",
        "Chi tiết", "Dữ liệu trước", "Dữ liệu sau",
    ]

    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=len(headers))
    ws.cell(1, 1, "NHẬT KÝ HOẠT ĐỘNG AN TU POS")
    ws.cell(1, 1).font = Font(size=16, bold=True, color="FFFFFF")
    ws.cell(1, 1).fill = PatternFill("solid", fgColor="17365D")
    ws.cell(1, 1).alignment = Alignment(horizontal="center")
    ws.row_dimensions[1].height = 30

    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=len(headers))
    ws.cell(
        2, 1,
        f"Xuất lúc: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')} | "
        f"Số bản ghi: {len(rows):,}",
    )
    ws.cell(2, 1).font = Font(italic=True, color="64748B")

    thin = Side(style="thin", color="CBD5E1")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    for col, header in enumerate(headers, 1):
        cell = ws.cell(4, col, header)
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DBEAFE")
        cell.border = border
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    for index, row in enumerate(reversed(rows), 1):
        values = [
            index,
            row.get("created_at", ""),
            row.get("username", "") or "system",
            row.get("role", ""),
            row.get("category", ""),
            "Thành công" if int(row.get("success", 1) or 0) else "Thất bại",
            row.get("action", ""),
            row.get("entity_type", ""),
            row.get("entity_id", ""),
            row.get("detail", ""),
            row.get("before_data", ""),
            row.get("after_data", ""),
        ]
        excel_row = 4 + index
        for col, value in enumerate(values, 1):
            cell = ws.cell(excel_row, col, value)
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if col == 6 and value == "Thất bại":
                cell.font = Font(color="B91C1C", bold=True)

    widths = [8, 21, 18, 18, 16, 14, 25, 18, 18, 45, 45, 45]
    for col, width in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(col)].width = width
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = f"A4:L{max(4, ws.max_row)}"
    ws.sheet_view.showGridLines = False

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path

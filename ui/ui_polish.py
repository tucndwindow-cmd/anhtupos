from __future__ import annotations

"""Small UI polish helpers for AN TU POS.

Module 31 does not change business logic or database. It only normalizes widget
spacing/heights after a page is created so screens remain readable on Windows
with 125%-150% display scaling.
"""

from PySide6.QtCore import Qt, QTimer, QObject, QEvent
from PySide6.QtGui import QFontMetrics
from pathlib import Path
import sys
from PySide6.QtWidgets import (
    QWidget, QLineEdit, QComboBox, QPushButton, QTableWidget, QLabel, QFrame,
    QHeaderView, QTextEdit, QAbstractItemView, QSpinBox, QDoubleSpinBox, QDialogButtonBox,
    QCheckBox, QRadioButton, QListWidget, QTreeWidget, QFormLayout, QBoxLayout,
    QGridLayout, QLayout, QDialog, QApplication, QMessageBox, QScrollArea,
    QTabWidget, QAbstractButton
)


def _resource_path(relative_path: str) -> str:
    """Return a PyInstaller-safe resource path for Qt stylesheets."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return (base / relative_path).resolve().as_posix()


def _is_inside_table(widget: QWidget) -> bool:
    parent = widget.parentWidget()
    while parent is not None:
        if isinstance(parent, QTableWidget):
            return True
        parent = parent.parentWidget()
    return False


def polish_combo_box(combo: QComboBox) -> None:
    """Keep combo text readable and always show a visible down arrow."""
    combo.setMinimumHeight(max(40, combo.minimumHeight()))
    combo.setMaxVisibleItems(12)
    combo.setFocusPolicy(Qt.StrongFocus)

    metrics = QFontMetrics(combo.font())
    candidates = [combo.currentText()]
    candidates.extend(combo.itemText(i) for i in range(combo.count()))
    natural = max(
        (metrics.horizontalAdvance(text or "") for text in candidates),
        default=60,
    ) + 58
    if _is_inside_table(combo):
        natural = min(max(natural, 100), 160)
    else:
        natural = min(max(natural, 132), 300)
    combo.setMinimumWidth(max(combo.minimumWidth(), natural))

    arrow = _resource_path("assets/icons/chevron_down.svg")
    current = combo.styleSheet() or ""
    marker = "MODULE124_COMBO_ARROW_FIX"
    if marker not in current:
        combo.setStyleSheet(
            current
            + f"""
            /* {marker} */
            QComboBox {{
                padding-left: 11px;
                padding-right: 40px;
                color: #172033;
            }}
            QComboBox::drop-down {{
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 34px;
                border-left: 1px solid #E2E8F0;
                background: transparent;
            }}
            QComboBox::down-arrow {{
                image: url("{arrow}");
                width: 14px;
                height: 14px;
            }}
            QComboBox:disabled {{
                color: #64748B;
            }}
            """
        )

    if combo.isEditable() and combo.lineEdit() is not None:
        edit = combo.lineEdit()
        edit.setMinimumWidth(0)
        edit.setTextMargins(2, 0, 4, 0)
        if edit.text() and not combo.toolTip():
            combo.setToolTip(edit.text())
    elif combo.currentText() and not combo.toolTip():
        combo.setToolTip(combo.currentText())


def apply_widget_polish(root: QWidget) -> None:
    """Apply safe visual defaults to all child widgets of a page/window."""
    if root is None:
        return

    for edit in root.findChildren(QLineEdit):
        if edit.minimumHeight() < 40:
            edit.setMinimumHeight(40)
        edit.setClearButtonEnabled(True)

    for combo in root.findChildren(QComboBox):
        polish_combo_box(combo)

    for text in root.findChildren(QTextEdit):
        if text.minimumHeight() < 72:
            text.setMinimumHeight(72)

    for btn in root.findChildren(QPushButton):
        if btn.minimumHeight() < 38:
            btn.setMinimumHeight(38)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFocusPolicy(Qt.StrongFocus)
        if btn.toolTip().strip() == "" and btn.text().strip():
            btn.setToolTip(btn.text().strip())
        _apply_semantic_button_role(btn)
        # Đảm bảo nút đủ rộng theo nội dung, nhưng không làm vỡ bố cục bảng.
        if btn.text().strip() and btn.maximumWidth() > 120:
            natural = QFontMetrics(btn.font()).horizontalAdvance(btn.text().strip()) + 34
            btn.setMinimumWidth(max(btn.minimumWidth(), min(natural, 210)))

    for check in root.findChildren(QCheckBox):
        check.setMinimumHeight(max(30, check.minimumHeight()))
        check.setCursor(Qt.PointingHandCursor)
        check.setFocusPolicy(Qt.StrongFocus)

    for radio in root.findChildren(QRadioButton):
        radio.setMinimumHeight(max(30, radio.minimumHeight()))
        radio.setCursor(Qt.PointingHandCursor)
        radio.setFocusPolicy(Qt.StrongFocus)

    for view in [*root.findChildren(QListWidget), *root.findChildren(QTreeWidget)]:
        view.setAlternatingRowColors(True)
        view.setFocusPolicy(Qt.StrongFocus)

    for label in root.findChildren(QLabel):
        # Prevent inherited QWidget backgrounds from painting gray strips behind text.
        # Keep labels that intentionally define their own background (badges/cards).
        label_style = label.styleSheet() or ""
        if "background" not in label_style.lower():
            label.setAttribute(Qt.WA_StyledBackground, False)
            label.setAutoFillBackground(False)
            label.setStyleSheet(
                label_style + "; background:transparent; border:none;"
            )
        raw_text = label.text().strip()
        text = raw_text.lower()
        if not label.objectName() and text:
            if text in {"sản phẩm", "khách hàng", "nhà cung cấp", "công nợ", "báo cáo", "cài đặt", "nhân viên", "kho hàng", "hóa đơn", "nhập hàng", "bán hàng", "sổ quỹ", "chốt ca", "nhật ký"}:
                label.setObjectName("sectionTitle")
        # Cho phép nhãn mô tả dài xuống dòng thay vì bị cắt trên màn hình 125%-150%.
        if len(raw_text) >= 42 and not label.wordWrap():
            label.setWordWrap(True)
        label.setTextInteractionFlags(Qt.TextSelectableByMouse if len(raw_text) >= 24 else Qt.NoTextInteraction)

    for frame in root.findChildren(QFrame):
        if frame.frameShape() == QFrame.StyledPanel and not frame.objectName():
            frame.setObjectName("contentCard")

    for table in root.findChildren(QTableWidget):
        polish_table(table)



def _apply_semantic_button_role(btn: QPushButton) -> None:
    """Gán vai trò màu sắc thống nhất theo hành động, không đổi logic nút."""
    text = btn.text().strip().lower()
    if not text or btn.objectName() in {"primary", "secondary", "neutral", "danger", "dangerPrimary", "success", "warning", "link"}:
        return
    if any(word in text for word in ("xóa", "huỷ dữ liệu", "khôi phục cài đặt gốc")):
        btn.setObjectName("dangerPrimary" if "khôi phục" in text else "danger")
    elif any(word in text for word in ("lưu", "thêm", "thanh toán", "hoàn tất", "xác nhận", "nhập hàng")):
        btn.setObjectName("primary")
    elif any(word in text for word in ("xuất", "in ", "in lại", "sửa", "lịch sử", "chi tiết", "xem")):
        btn.setObjectName("secondary")
    elif any(word in text for word in ("làm mới", "reset điểm", "trả nợ")):
        btn.setObjectName("warning" if "reset" in text else "secondary")
    elif any(word in text for word in ("đóng", "hủy", "quay lại", "bỏ qua")):
        btn.setObjectName("neutral")
    btn.style().unpolish(btn)
    btn.style().polish(btn)

def polish_table(table: QTableWidget) -> None:
    table.setAlternatingRowColors(True)
    table.setWordWrap(False)
    table.setTextElideMode(Qt.ElideRight)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(46)
    table.verticalHeader().setMinimumSectionSize(42)
    table.horizontalHeader().setMinimumHeight(44)
    table.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    table.setShowGrid(True)
    table.setSortingEnabled(False)

    header = table.horizontalHeader()
    if header is not None:
        header.setStretchLastSection(False)
        # MODULE55: chỉ xử lý cột chưa được page cấu hình.
        # Không ép cột cuối Stretch vì có thể là cột thao tác/QSpinBox.
        for i in range(table.columnCount()):
            if header.sectionResizeMode(i) == QHeaderView.Interactive:
                header.setSectionResizeMode(i, QHeaderView.ResizeToContents)


DIALOG_READABILITY_STYLE = r"""
/* MODULE47_COMMERCIAL_DIALOGS */
QDialog {
    background: #F8FAFC;
    color: #0F172A;
}
QDialog QLabel {
    color: #0F172A;
    font-size: 14px;
    font-weight: 700;
}
QDialog QLabel#title,
QDialog QLabel#dialogTitle {
    color: #0F172A;
    font-size: 20px;
    font-weight: 900;
}
QDialog QLabel#muted,
QDialog QLabel#sub,
QDialog QLabel#hint {
    color: #64748B;
    font-size: 12px;
    font-weight: 700;
}
QDialog QLineEdit,
QDialog QTextEdit,
QDialog QComboBox,
QDialog QSpinBox,
QDialog QDoubleSpinBox,
QDialog QDateEdit {
    background: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 10px;
    padding: 9px 11px;
    min-height: 34px;
    font-size: 14px;
    selection-background-color: #2563EB;
    selection-color: #FFFFFF;
}
QDialog QLineEdit:focus,
QDialog QTextEdit:focus,
QDialog QComboBox:focus,
QDialog QSpinBox:focus,
QDialog QDoubleSpinBox:focus,
QDialog QDateEdit:focus {
    border: 1px solid #2563EB;
}
QDialog QComboBox::drop-down {
    border-left: 1px solid #E2E8F0;
    width: 30px;
}
QDialog QFrame#dialogCard {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
}
QDialog QPushButton,
QDialog QDialogButtonBox QPushButton {
    background: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
    border-radius: 10px;
    padding: 9px 16px;
    min-width: 104px;
    min-height: 36px;
    font-size: 14px;
    font-weight: 900;
}
QDialog QPushButton:hover,
QDialog QDialogButtonBox QPushButton:hover {
    background: #1D4ED8;
    color: #FFFFFF;
}
QDialog QPushButton#secondary,
QDialog QPushButton#done {
    background: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
}
QDialog QPushButton#danger {
    background: #FEE2E2;
    color: #B91C1C;
    border: 1px solid #FECACA;
}
QDialog QPushButton:disabled,
QDialog QDialogButtonBox QPushButton:disabled {
    background: #CBD5E1;
    color: #475569;
    border: 1px solid #94A3B8;
}
"""


def _button_role(btn: QPushButton) -> str:
    """Return a stable visual role for a dialog button."""
    name = (btn.objectName() or "").strip()
    if name in {"primary", "secondary", "neutral", "danger", "dangerPrimary", "success", "warning", "link"}:
        return name
    text = btn.text().strip().lower()
    if any(word in text for word in ("xóa", "khôi phục cài đặt gốc", "hủy dữ liệu")):
        return "danger"
    if any(word in text for word in ("lưu", "thêm", "xác nhận", "thanh toán", "hoàn tất", "kích hoạt", "cập nhật")):
        return "primary"
    if any(word in text for word in ("đóng", "hủy", "quay lại", "bỏ qua", "không")):
        return "neutral"
    if any(word in text for word in ("sửa", "xem", "chi tiết", "lịch sử", "in", "xuất", "chọn file")):
        return "secondary"
    return "primary"


def _dialog_button_style(role: str) -> str:
    palettes = {
        "primary": ("#2563EB", "#FFFFFF", "#1D4ED8", "#1D4ED8"),
        "secondary": ("#FFFFFF", "#0F172A", "#CBD5E1", "#EFF6FF"),
        "neutral": ("#F8FAFC", "#334155", "#CBD5E1", "#E2E8F0"),
        "danger": ("#DC2626", "#FFFFFF", "#B91C1C", "#B91C1C"),
        "dangerPrimary": ("#B91C1C", "#FFFFFF", "#991B1B", "#991B1B"),
        "success": ("#059669", "#FFFFFF", "#047857", "#047857"),
        "warning": ("#D97706", "#FFFFFF", "#B45309", "#B45309"),
        "link": ("transparent", "#2563EB", "transparent", "#EFF6FF"),
    }
    bg, fg, border, hover = palettes.get(role, palettes["primary"])
    return f"""
        QPushButton {{
            background-color: {bg}; color: {fg}; border: 1px solid {border};
            border-radius: 10px; padding: 8px 16px; min-width: 104px;
            min-height: 38px; font-size: 14px; font-weight: 800;
        }}
        QPushButton:hover {{ background-color: {hover}; color: {fg}; }}
        QPushButton:pressed {{ padding-top: 10px; padding-bottom: 6px; }}
        QPushButton:focus {{ border: 2px solid #60A5FA; }}
        QPushButton:disabled {{
            background-color: #E2E8F0; color: #64748B; border: 1px solid #CBD5E1;
        }}
    """


def _normalize_dialog_layouts(dialog: QWidget) -> None:
    """Normalize margins, spacing and form alignment without changing business logic."""
    for layout in dialog.findChildren(QLayout):
        margins = layout.contentsMargins()
        if margins.left() < 12 or margins.top() < 10:
            layout.setContentsMargins(max(16, margins.left()), max(12, margins.top()),
                                      max(16, margins.right()), max(12, margins.bottom()))
        if layout.spacing() < 8:
            layout.setSpacing(10)
    for form in dialog.findChildren(QFormLayout):
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        form.setFormAlignment(Qt.AlignTop)
        form.setHorizontalSpacing(max(16, form.horizontalSpacing()))
        form.setVerticalSpacing(max(12, form.verticalSpacing()))
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)


def _apply_dialog_readability_now(dialog: QWidget) -> None:
    if dialog is None:
        return
    current = dialog.styleSheet() or ""
    if "MODULE70_DIALOG_FORM_SYSTEM" not in current:
        dialog.setStyleSheet(current + "\n/* MODULE70_DIALOG_FORM_SYSTEM */\n" + DIALOG_READABILITY_STYLE)

    _normalize_dialog_layouts(dialog)

    # Avoid tiny fixed dialogs on 125%-150% Windows scaling, but preserve deliberately compact prompts.
    if isinstance(dialog, QDialog):
        dialog.setMinimumWidth(max(dialog.minimumWidth(), min(460, dialog.width() or 460)))
        dialog.setMinimumHeight(max(dialog.minimumHeight(), min(240, dialog.height() or 240)))

    for edit in dialog.findChildren(QLineEdit):
        edit.setMinimumHeight(max(40, edit.minimumHeight()))
        edit.setClearButtonEnabled(True)
        edit.setFocusPolicy(Qt.StrongFocus)

    for text in dialog.findChildren(QTextEdit):
        text.setMinimumHeight(max(84, text.minimumHeight()))
        text.setFocusPolicy(Qt.StrongFocus)

    for combo in dialog.findChildren(QComboBox):
        polish_combo_box(combo)

    for spin in [*dialog.findChildren(QSpinBox), *dialog.findChildren(QDoubleSpinBox)]:
        spin.setMinimumHeight(max(40, spin.minimumHeight()))
        spin.setFocusPolicy(Qt.StrongFocus)

    for label in dialog.findChildren(QLabel):
        label.setWordWrap(True)
        if label.text().strip() and not label.toolTip():
            label.setToolTip(label.text().strip())

    buttons = dialog.findChildren(QPushButton)
    for btn in buttons:
        role = _button_role(btn)
        if not btn.objectName():
            btn.setObjectName(role)
        btn.setStyleSheet(_dialog_button_style(role))
        btn.setMinimumHeight(max(40, btn.minimumHeight()))
        btn.setMinimumWidth(max(104, btn.minimumWidth()))
        btn.setCursor(Qt.PointingHandCursor)
        btn.setFocusPolicy(Qt.StrongFocus)
        if btn.text().strip() and not btn.toolTip():
            btn.setToolTip(btn.text().strip())

    # Keep action buttons aligned and separated from form fields.
    for box in dialog.findChildren(QDialogButtonBox):
        box.setCenterButtons(False)
        for btn in box.buttons():
            role = _button_role(btn)
            btn.setObjectName(role)
            btn.setStyleSheet(_dialog_button_style(role))
            btn.setMinimumSize(104, 40)


def apply_dialog_readability(dialog: QWidget) -> None:
    """Apply the commercial dialog/form system now and once again after construction.

    Several dialogs call this helper before their controls are created. The deferred
    pass guarantees that every field and action button receives the same geometry,
    contrast and focus behavior.
    """
    if dialog is None:
        return
    _apply_dialog_readability_now(dialog)
    QTimer.singleShot(0, lambda d=dialog: _apply_dialog_readability_now(d) if d is not None else None)


# MODULE123_FINAL_UI_POLISH
ACTION_HEADERS = {"thao tác", "tác vụ", "lựa chọn", "xử lý", "chức năng"}


def _action_column(table: QTableWidget) -> int | None:
    for col in range(table.columnCount()):
        item = table.horizontalHeaderItem(col)
        title = item.text().strip().lower() if item else ""
        if title in ACTION_HEADERS:
            return col
    return None


def _natural_action_width(table: QTableWidget, action_col: int) -> int:
    width = 150
    sample_rows = min(table.rowCount(), 40)
    for row in range(sample_rows):
        widget = table.cellWidget(row, action_col)
        if widget is None:
            continue
        widget.ensurePolished()
        hint = widget.sizeHint().width()
        layout = widget.layout()
        if layout is not None:
            buttons = widget.findChildren(QAbstractButton)
            if buttons:
                margins = layout.contentsMargins()
                hint = margins.left() + margins.right() + max(0, len(buttons) - 1) * max(6, layout.spacing())
                hint += sum(max(btn.minimumWidth(), btn.sizeHint().width()) for btn in buttons)
        width = max(width, hint + 12)
    return max(150, min(width, 420))


def polish_action_table(table: QTableWidget) -> None:
    """Keep the right action column and every row action visible at 125%-150% DPI."""
    if table is None or table.columnCount() <= 0:
        return
    polish_table(table)
    table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    table.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    table.setTextElideMode(Qt.ElideRight)
    table.setCornerButtonEnabled(False)
    table.setFocusPolicy(Qt.StrongFocus)

    header = table.horizontalHeader()
    header.setStretchLastSection(False)
    header.setMinimumHeight(max(46, header.minimumHeight()))
    header.setSectionsClickable(True)

    action_col = _action_column(table)
    if action_col is not None:
        width = _natural_action_width(table, action_col)
        header.setSectionResizeMode(action_col, QHeaderView.Fixed)
        table.setColumnWidth(action_col, width)
        table.verticalHeader().setDefaultSectionSize(max(58, table.verticalHeader().defaultSectionSize()))
        table.verticalHeader().setMinimumSectionSize(max(54, table.verticalHeader().minimumSectionSize()))
        for row in range(table.rowCount()):
            widget = table.cellWidget(row, action_col)
            needed = 56
            if widget is not None:
                widget.ensurePolished()
                needed = max(needed, widget.sizeHint().height() + 6, widget.minimumHeight() + 4)
                widget.setMinimumHeight(max(widget.minimumHeight(), needed - 4))
            table.setRowHeight(row, max(table.rowHeight(row), needed))

        # Make one meaningful text column absorb remaining space without hiding actions.
        preferred = ("tên sản phẩm", "tên khách hàng", "tên nhà cung cấp", "đối tượng", "diễn giải", "chi tiết", "nội dung")
        stretch_col = None
        for col in range(table.columnCount()):
            if col == action_col:
                continue
            item = table.horizontalHeaderItem(col)
            title = item.text().strip().lower() if item else ""
            if title in preferred:
                stretch_col = col
                break
        if stretch_col is not None:
            header.setSectionResizeMode(stretch_col, QHeaderView.Stretch)

    table.viewport().update()
    table.updateGeometry()


def polish_dialog_geometry(dialog: QDialog) -> None:
    if dialog is None:
        return
    _apply_dialog_readability_now(dialog)
    dialog.setSizeGripEnabled(True)

    layout = dialog.layout()
    if layout is not None:
        margins = layout.contentsMargins()
        layout.setContentsMargins(max(18, margins.left()), max(16, margins.top()),
                                  max(18, margins.right()), max(16, margins.bottom()))
        layout.setSpacing(max(10, layout.spacing()))

    for label in dialog.findChildren(QLabel):
        label.setWordWrap(True)
        label.setMinimumHeight(max(label.minimumHeight(), label.sizeHint().height()))
        label.setSizePolicy(label.sizePolicy().horizontalPolicy(), label.sizePolicy().verticalPolicy())

    for table in dialog.findChildren(QTableWidget):
        polish_action_table(table)

    for tabs in dialog.findChildren(QTabWidget):
        tabs.setDocumentMode(True)
        tabs.setUsesScrollButtons(True)

    # Fit the dialog to the active screen while keeping all bottom buttons reachable.
    app = QApplication.instance()
    screen = dialog.screen() or (app.primaryScreen() if app else None)
    if screen is not None:
        area = screen.availableGeometry()
        max_w = max(560, int(area.width() * 0.92))
        max_h = max(420, int(area.height() * 0.90))
        hint = dialog.sizeHint()
        target_w = min(max_w, max(dialog.width(), dialog.minimumWidth(), min(hint.width() + 24, max_w)))
        target_h = min(max_h, max(dialog.height(), dialog.minimumHeight(), min(hint.height() + 24, max_h)))
        dialog.resize(target_w, target_h)
        dialog.setMaximumSize(max_w, max_h)

    if isinstance(dialog, QMessageBox):
        dialog.setMinimumWidth(max(dialog.minimumWidth(), 540))
        for label in dialog.findChildren(QLabel):
            label.setWordWrap(True)
            label.setMinimumWidth(min(500, max(360, label.sizeHint().width())))
        for btn in dialog.findChildren(QPushButton):
            btn.setMinimumSize(max(112, btn.minimumWidth()), max(40, btn.minimumHeight()))


class GlobalUiPolishFilter(QObject):
    """Polish every page, popup and table when it becomes visible or resized."""
    def eventFilter(self, watched, event):
        try:
            et = event.type()
            if et in (QEvent.Show, QEvent.Polish, QEvent.Resize):
                if isinstance(watched, QDialog):
                    if not watched.property("_antu_polish_pending"):
                        watched.setProperty("_antu_polish_pending", True)
                        QTimer.singleShot(0, lambda w=watched: self._polish_dialog(w))
                elif isinstance(watched, QTableWidget):
                    if not watched.property("_antu_table_pending"):
                        watched.setProperty("_antu_table_pending", True)
                        QTimer.singleShot(0, lambda w=watched: self._polish_table(w))
        except RuntimeError:
            pass
        return False

    @staticmethod
    def _polish_dialog(dialog):
        try:
            dialog.setProperty("_antu_polish_pending", False)
            polish_dialog_geometry(dialog)
        except RuntimeError:
            pass

    @staticmethod
    def _polish_table(table):
        try:
            table.setProperty("_antu_table_pending", False)
            polish_action_table(table)
        except RuntimeError:
            pass


def install_global_ui_polish(app: QApplication):
    """Install once at application startup and retain the filter for app lifetime."""
    if app is None:
        return None
    existing = getattr(app, "_antu_global_ui_polish_filter", None)
    if existing is not None:
        return existing
    filter_obj = GlobalUiPolishFilter(app)
    app.installEventFilter(filter_obj)
    app._antu_global_ui_polish_filter = filter_obj
    return filter_obj

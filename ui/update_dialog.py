from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QMessageBox,
    QApplication,
)

from core.updater import download_update, prepare_and_run_update
from ui.ui_polish import apply_dialog_readability


class UpdateDialog(QDialog):
    def __init__(self, update_info: dict, parent=None):
        super().__init__(parent)
        apply_dialog_readability(self)
        self.update_info = update_info
        self.manifest = update_info.get("manifest") or {}
        self.setWindowTitle("Cập nhật ANTU POS")
        self.setMinimumWidth(560)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        title = QLabel("CÓ PHIÊN BẢN MỚI")
        title.setObjectName("UpdateTitle")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        current = self.update_info.get("current_version", "")
        latest = self.update_info.get("latest_version", "")
        layout.addWidget(QLabel(f"Phiên bản hiện tại: {current}"))
        layout.addWidget(QLabel(f"Phiên bản mới: {latest}"))
        layout.addWidget(QLabel(
            "Gói cập nhật sẽ được kiểm tra SHA256, kiểm tra ZIP và tự backup dữ liệu trước khi cài."
        ))

        notes = self.manifest.get("notes", [])
        note_box = QTextEdit()
        note_box.setReadOnly(True)
        note_box.setMinimumHeight(150)
        if isinstance(notes, list):
            note_box.setText("\n".join(f"• {x}" for x in notes))
        else:
            note_box.setText(str(notes))
        layout.addWidget(note_box)

        self.status = QLabel("")
        self.status.setObjectName("subtitle")
        layout.addWidget(self.status)

        buttons = QHBoxLayout()
        self.update_btn = QPushButton("Cập nhật ngay")
        self.update_btn.setObjectName("PrimaryButton")
        later_btn = QPushButton("Để sau")
        later_btn.clicked.connect(self.reject)
        self.update_btn.clicked.connect(self.do_update)
        buttons.addWidget(self.update_btn)
        buttons.addWidget(later_btn)
        layout.addLayout(buttons)

    def do_update(self):
        try:
            self.update_btn.setEnabled(False)
            self.update_btn.setText("Đang tải cập nhật...")
            self.status.setText("Đang tải gói cập nhật, vui lòng không tắt máy...")
            QApplication.processEvents()
            package = download_update(self.manifest)
            self.status.setText("Đã tải xong. Đang chuẩn bị cài đặt...")
            QApplication.processEvents()
            QMessageBox.information(
                self,
                "Đã tải cập nhật",
                "Phần mềm sẽ đóng lại để cài bản mới. Dữ liệu bán hàng đã được sao lưu an toàn.",
            )
            prepare_and_run_update(self.manifest, package)
            QApplication.quit()
        except Exception as e:
            self.update_btn.setEnabled(True)
            self.update_btn.setText("Cập nhật ngay")
            self.status.setText("")
            QMessageBox.critical(self, "Lỗi cập nhật", str(e))

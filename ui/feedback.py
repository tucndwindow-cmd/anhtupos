"""Premium, non-blocking UI feedback components for ANTU POS.

The helpers in this module are presentation-only. They never change business
state and can safely fall back to standard Qt dialogs when the main window is
not available.
"""
from __future__ import annotations

from contextlib import contextmanager
from typing import Optional

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QTimer, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


_TOAST_META = {
    "success": ("✓", "Thành công"),
    "warning": ("!", "Cảnh báo"),
    "error": ("×", "Có lỗi"),
    "info": ("i", "Thông báo"),
}


class Toast(QFrame):
    """Small non-modal notification anchored to its parent window."""

    def __init__(self, parent: QWidget, message: str, kind: str = "info", duration: int = 3200):
        super().__init__(parent)
        self.kind = kind if kind in _TOAST_META else "info"
        self.duration = max(1200, int(duration))
        self.setObjectName("premiumToast")
        self.setProperty("kind", self.kind)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setWindowFlags(Qt.Widget | Qt.FramelessWindowHint)

        icon_text, default_title = _TOAST_META[self.kind]
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 12, 12)
        layout.setSpacing(10)

        icon = QLabel(icon_text)
        icon.setObjectName("toastIcon")
        icon.setAlignment(Qt.AlignCenter)
        icon.setFixedSize(28, 28)
        layout.addWidget(icon)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(1)
        title = QLabel(default_title)
        title.setObjectName("toastTitle")
        body = QLabel(str(message))
        body.setObjectName("toastBody")
        body.setWordWrap(True)
        body.setMaximumWidth(370)
        text_layout.addWidget(title)
        text_layout.addWidget(body)
        layout.addLayout(text_layout, 1)

        close_button = QPushButton("×")
        close_button.setObjectName("toastClose")
        close_button.setFixedSize(28, 28)
        close_button.clicked.connect(self.dismiss)
        layout.addWidget(close_button, 0, Qt.AlignTop)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(15, 23, 42, 55))
        self.setGraphicsEffect(shadow)
        self.adjustSize()

        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(180)
        self._fade.setEasingCurve(QEasingCurve.OutCubic)
        self._fade.finished.connect(self._finish_fade)
        QTimer.singleShot(self.duration, self.dismiss)

    def showEvent(self, event):
        super().showEvent(event)
        self.setWindowOpacity(0.0)
        self._fade.stop()
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()

    def dismiss(self):
        if not self.isVisible():
            return
        self._fade.stop()
        self._fade.setStartValue(self.windowOpacity())
        self._fade.setEndValue(0.0)
        self._fade.start()

    def _finish_fade(self):
        if self.windowOpacity() <= 0.01:
            self.hide()
            self.deleteLater()


class ToastManager:
    def __init__(self, parent: QWidget):
        self.parent = parent
        self._toasts: list[Toast] = []

    def show(self, message: str, kind: str = "info", duration: int = 3200) -> Toast:
        self._toasts = [toast for toast in self._toasts if toast.isVisible()]
        toast = Toast(self.parent, message, kind, duration)
        toast.destroyed.connect(lambda *_: self.reposition())
        self._toasts.append(toast)
        toast.show()
        toast.raise_()
        self.reposition()
        return toast

    def reposition(self):
        visible = [toast for toast in self._toasts if toast.isVisible()]
        self._toasts = visible
        margin = 18
        gap = 10
        bottom = self.parent.height() - margin
        for toast in reversed(visible):
            toast.adjustSize()
            x = max(margin, self.parent.width() - toast.width() - margin)
            y = max(margin, bottom - toast.height())
            toast.move(x, y)
            bottom = y - gap


class ConfirmDialog(QDialog):
    """Consistent confirmation dialog with clear destructive-action styling."""

    def __init__(
        self,
        parent: Optional[QWidget],
        title: str,
        message: str,
        confirm_text: str = "Xác nhận",
        cancel_text: str = "Hủy",
        destructive: bool = False,
    ):
        super().__init__(parent)
        self.setObjectName("premiumConfirmDialog")
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(430)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(16)

        heading = QLabel(title)
        heading.setObjectName("confirmTitle")
        body = QLabel(message)
        body.setObjectName("confirmBody")
        body.setWordWrap(True)
        root.addWidget(heading)
        root.addWidget(body)

        buttons = QDialogButtonBox()
        cancel = buttons.addButton(cancel_text, QDialogButtonBox.RejectRole)
        confirm = buttons.addButton(confirm_text, QDialogButtonBox.AcceptRole)
        cancel.setObjectName("secondary")
        confirm.setObjectName("dangerPrimary" if destructive else "primary")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    @classmethod
    def ask(cls, parent, title: str, message: str, **kwargs) -> bool:
        return cls(parent, title, message, **kwargs).exec() == QDialog.Accepted


class LoadingOverlay(QFrame):
    """Modal-looking overlay that blocks duplicate actions while work executes."""

    def __init__(self, parent: QWidget, text: str = "Đang xử lý…"):
        super().__init__(parent)
        self.setObjectName("loadingOverlay")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.StrongFocus)

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignCenter)
        card = QFrame()
        card.setObjectName("loadingCard")
        card_layout = QHBoxLayout(card)
        card_layout.setContentsMargins(22, 18, 22, 18)
        card_layout.setSpacing(12)
        spinner = QLabel("◌")
        spinner.setObjectName("loadingSpinner")
        message = QLabel(text)
        message.setObjectName("loadingText")
        card_layout.addWidget(spinner)
        card_layout.addWidget(message)
        root.addWidget(card)

        self._rotation_chars = ["◌", "◔", "◑", "◕", "●", "◕", "◑", "◔"]
        self._rotation_index = 0
        self._spinner = spinner
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(90)
        self._sync_geometry()
        self.show()
        self.raise_()
        QApplication.processEvents()

    def _tick(self):
        self._rotation_index = (self._rotation_index + 1) % len(self._rotation_chars)
        self._spinner.setText(self._rotation_chars[self._rotation_index])

    def _sync_geometry(self):
        self.setGeometry(self.parentWidget().rect())

    def finish(self):
        self._timer.stop()
        self.hide()
        self.deleteLater()
        QApplication.processEvents()


@contextmanager
def busy_overlay(parent: QWidget, text: str = "Đang xử lý…"):
    overlay = LoadingOverlay(parent, text)
    QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        yield overlay
    finally:
        QApplication.restoreOverrideCursor()
        overlay.finish()

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class PlaceholderPage(QWidget):
    def __init__(self, title):
        super().__init__()
        self.title = title
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 30, 30, 30)
        label = QLabel(f"{title}\n\nModule này sẽ được chuyển từ V1 sang PySide6 ở bước tiếp theo.")
        label.setStyleSheet("font-size:22px; font-weight:700; color:#111827;")
        layout.addWidget(label)
        layout.addStretch()

from datetime import datetime
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame
from services.auth_service import current_user

PAGE_HEADERS = {
    "Tổng quan": (
        "Tổng quan kinh doanh",
        "Số liệu hôm nay và xu hướng doanh thu 7 ngày gần nhất",
    ),
    "Bán hàng": (
        "Bán hàng",
        "Tìm sản phẩm, quét mã vạch và tạo hóa đơn nhanh",
    ),
    "Hóa đơn": (
        "Hóa đơn",
        "Tra cứu hóa đơn, in lại và xuất dữ liệu bán hàng",
    ),
    "Chốt ca": (
        "Chốt ca bán hàng",
        "Mở ca, đóng ca, đối chiếu tiền mặt và doanh thu theo nhân viên",
    ),
    "Sản phẩm": (
        "Sản phẩm",
        "Quản lý danh mục, giá bán, tồn kho và trạng thái kinh doanh",
    ),
    "Kho hàng": (
        "Kho hàng",
        "Mã vạch đa đơn vị, kiểm kê, nhật ký kho và dự báo nhập hàng",
    ),
    "In tem mã vạch": (
        "In tem mã vạch / QR",
        "Chọn sản phẩm, nhập số lượng tem và xuất PDF A4 để in",
    ),
    "Nhập hàng": (
        "Nhập hàng",
        "Tạo phiếu nhập, cập nhật tồn kho và giá nhập sản phẩm",
    ),
    "Lịch sử nhập": (
        "Lịch sử nhập hàng",
        "Xem chi tiết, xóa phiếu nhập và hoàn lại tồn kho",
    ),
    "Khách hàng": (
        "Khách hàng",
        "CRM khách hàng, hạng thành viên, điểm tích lũy và lịch sử mua hàng",
    ),
    "Nhà cung cấp": (
        "Nhà cung cấp",
        "Hồ sơ nhà cung cấp, lịch sử nhập hàng, công nợ và nhắc thanh toán",
    ),
    "Công nợ": (
        "Công nợ",
        "Theo dõi nợ khách hàng và công nợ nhà cung cấp, hỗ trợ thanh toán từng phần",
    ),
    "Sổ quỹ": (
        "Sổ quỹ thu chi",
        "Theo dõi tiền vào, tiền ra và số dư quỹ; các khoản thu/chi từ công nợ được ghi nhận tự động",
    ),
    "Báo cáo": (
        "Báo cáo",
        "Phân tích lợi nhuận theo sản phẩm, danh mục, thời gian và hiệu quả tồn kho",
    ),
    "Phân tích BI": (
        "Phân tích kinh doanh thông minh",
        "KPI, dự báo doanh thu, ABC sản phẩm, phân khúc khách hàng và cảnh báo quản trị",
    ),
    "Sổ kế toán HKD": (
        "Sổ kế toán hộ kinh doanh",
        "Lập, khóa kỳ và xuất mẫu S1a-HKD / S2a-HKD từ dữ liệu bán hàng",
    ),
    "Nhật ký": (
        "Nhật ký hoạt động & truy vết",
        "Theo dõi ai làm • làm gì • lúc nào • dữ liệu nào bị tác động",
    ),
    "Nhân viên": (
        "Nhân viên & phân quyền",
        "Tạo tài khoản và phân quyền Admin / Bán hàng / Kho",
    ),
    "Cài đặt": (
        "Cài đặt",
        "Quản trị cửa hàng, sao lưu và hệ thống",
    ),
}



class Topbar(QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(78)
        self.setObjectName("topbar")
        self.setStyleSheet("""
            QWidget#topbar {
                background:#FFFFFF;
                border-bottom:1px solid #E4EAF2;
            }
            QLabel#title {
                color:#172033; font-size:20px; font-weight:900;
            }
            QLabel#subtitle {
                color:#7A8799; font-size:12px; font-weight:600;
            }
            QFrame#dateChip, QFrame#userChip {
                background:#FFFFFF; border:1px solid #DCE4EE; border-radius:9px;
            }
            QLabel#dateIcon {
                color:#4D5E74; font-size:15px; font-weight:900;
            }
            QLabel#clock {
                color:#46566B; font-size:12px; font-weight:800;
            }
            QLabel#avatar {
                background:#0B63E6; color:#FFFFFF; border-radius:17px;
                font-size:14px; font-weight:900;
            }
            QLabel#username {
                color:#172033; font-size:12px; font-weight:900;
            }
            QLabel#role {
                color:#7A8799; font-size:10px; font-weight:700;
            }
        """)
        initial_title, initial_subtitle = PAGE_HEADERS["Tổng quan"]
        self.title_label = QLabel(initial_title)
        self.title_label.setObjectName("title")
        self.subtitle_label = QLabel(initial_subtitle)
        self.subtitle_label.setObjectName("subtitle")
        self.clock = QLabel("")
        self.clock.setObjectName("clock")
        self._build()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _build(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(24, 10, 20, 10)
        layout.setSpacing(12)

        titles = QVBoxLayout()
        titles.setSpacing(3)
        titles.addWidget(self.title_label)
        titles.addWidget(self.subtitle_label)
        layout.addLayout(titles)
        layout.addStretch()

        date_chip = QFrame()
        self.date_chip = date_chip
        date_chip.setObjectName("dateChip")
        date_layout = QHBoxLayout(date_chip)
        date_layout.setContentsMargins(11, 7, 11, 7)
        date_layout.setSpacing(7)
        date_icon = QLabel("▣")
        date_icon.setObjectName("dateIcon")
        date_layout.addWidget(date_icon)
        date_layout.addWidget(self.clock)
        layout.addWidget(date_chip)

        chip = QFrame()
        self.user_chip = chip
        chip.setObjectName("userChip")
        chip_layout = QHBoxLayout(chip)
        chip_layout.setContentsMargins(8, 6, 11, 6)
        chip_layout.setSpacing(9)

        user = current_user()
        avatar = QLabel((user.username[:1] or "A").upper())
        avatar.setObjectName("avatar")
        avatar.setFixedSize(34, 34)
        avatar.setAlignment(Qt.AlignCenter)
        chip_layout.addWidget(avatar)

        user_box = QVBoxLayout()
        user_box.setSpacing(0)
        username = QLabel(user.username)
        username.setObjectName("username")
        role = QLabel(user.role_label)
        role.setObjectName("role")
        user_box.addWidget(username)
        user_box.addWidget(role)
        chip_layout.addLayout(user_box)
        layout.addWidget(chip)

    def set_compact(self, compact: bool):
        """Giữ topbar không tràn tại 1366x768 và scale 125%-150%."""
        self.setFixedHeight(68 if compact else 78)
        self.subtitle_label.setVisible(not compact)
        if hasattr(self, "date_chip"):
            self.date_chip.setVisible(not compact)

    def set_title(self, page_name):
        display_title, display_subtitle = PAGE_HEADERS.get(
            page_name,
            (page_name, "Quản lý vận hành AN TU POS"),
        )
        self.title_label.setText(display_title)
        self.subtitle_label.setText(display_subtitle)

    def _tick(self):
        self.clock.setText(datetime.now().strftime("%d/%m/%Y  •  %H:%M"))

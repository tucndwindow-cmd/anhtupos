from __future__ import annotations

from PySide6.QtCore import QDate, Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QLinearGradient
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QDateEdit, QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QFileDialog, QMessageBox, QAbstractItemView,
)

from services.report_service import (
    money, products_report_rows, sales_detail_rows, revenue_report_rows,
    best_selling_rows, low_stock_rows, slow_moving_rows,
    customer_sales_rows, payment_method_rows, report_summary,
    export_rows_excel, staff_sales_rows, debt_overview_rows,
    cashflow_rows, returns_report_rows, profit_by_product_rows,
    profit_by_category_rows, hourly_sales_rows, monthly_sales_rows,
    inventory_value_by_category_rows, management_snapshot,
)


MONEY_HEADERS = {
    "Giá vốn", "Giá bán", "Giá trị tồn", "Đơn giá", "Thành tiền",
    "Doanh thu", "Lợi nhuận", "Công nợ còn lại", "Tổng thu",
    "Tổng chi", "Dòng tiền ròng", "Tiền hoàn", "Giá trị đơn TB",
}


class TrendChart(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.setMinimumHeight(190)

    def set_rows(self, rows):
        self.rows = rows or []
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        values = [float(row.get("Doanh thu", 0) or 0) for row in self.rows]
        labels = [
            str(row.get("Ngày", row.get("Tháng", row.get("Khung giờ", ""))))
            for row in self.rows
        ]
        if not values or max(values, default=0) <= 0:
            painter.setPen(QColor("#94A3B8"))
            painter.drawText(self.rect(), Qt.AlignCenter, "Chưa có dữ liệu biểu đồ")
            return

        chart = QRectF(self.rect()).adjusted(48, 12, -18, -30)
        maximum = max(values) * 1.12
        for index in range(4):
            ratio = index / 3
            y = chart.bottom() - chart.height() * ratio
            painter.setPen(QPen(QColor("#E5EAF1"), 1, Qt.DashLine))
            painter.drawLine(QPointF(chart.left(), y), QPointF(chart.right(), y))

        step = chart.width() / max(1, len(values) - 1)
        points = [
            QPointF(
                chart.left() + index * step,
                chart.bottom() - chart.height() * value / maximum,
            )
            for index, value in enumerate(values)
        ]

        area = QPainterPath(points[0])
        for point in points[1:]:
            area.lineTo(point)
        area.lineTo(points[-1].x(), chart.bottom())
        area.lineTo(points[0].x(), chart.bottom())
        area.closeSubpath()
        gradient = QLinearGradient(0, chart.top(), 0, chart.bottom())
        gradient.setColorAt(0, QColor(37, 99, 235, 70))
        gradient.setColorAt(1, QColor(37, 99, 235, 3))
        painter.fillPath(area, gradient)

        line = QPainterPath(points[0])
        for point in points[1:]:
            line.lineTo(point)
        painter.setPen(QPen(QColor("#2563EB"), 2.4))
        painter.drawPath(line)

        visible_step = max(1, len(labels) // 7)
        for index, point in enumerate(points):
            painter.setPen(QPen(QColor("#FFFFFF"), 2))
            painter.setBrush(QColor("#2563EB"))
            painter.drawEllipse(point, 4, 4)
            if index % visible_step == 0 or index == len(points) - 1:
                painter.setPen(QColor("#64748B"))
                painter.drawText(
                    QRectF(point.x() - 34, chart.bottom() + 7, 68, 16),
                    Qt.AlignCenter,
                    labels[index][-8:],
                )


class StatCard(QFrame):
    def __init__(self, title, color):
        super().__init__()
        self.setMinimumHeight(84)
        self.setStyleSheet(f"""
            QFrame {{
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:13px;
                border-left:5px solid {color};
            }}
            QLabel#title {{
                color:#64748B; font-size:11px; font-weight:900; border:none;
            }}
            QLabel#value {{
                color:#172033; font-size:19px; font-weight:900; border:none;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 11, 14, 11)
        title_label = QLabel(title)
        title_label.setObjectName("title")
        self.value_label = QLabel("0")
        self.value_label.setObjectName("value")
        layout.addWidget(title_label)
        layout.addWidget(self.value_label)


class ReportsPage(QWidget):
    def __init__(self):
        super().__init__()
        self.rows = []
        self.summary = {}
        self.report_type = "profit_product"
        self.setObjectName("reportsPro")
        self.setStyleSheet("""
            QWidget#reportsPro { background:#F5F7FB; color:#0F172A; }
            QFrame#filterCard, QFrame#chartCard, QFrame#tableCard {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px;
            }
            QComboBox, QDateEdit {
                background:#FFFFFF; color:#0F172A; border:1px solid #CBD5E1;
                border-radius:9px; padding:7px 10px; min-height:34px;
            }
            QPushButton {
                min-height:38px; border-radius:9px; padding:8px 13px;
                font-size:12px; font-weight:900;
            }
            QPushButton#primary { background:#2563EB; color:#FFFFFF; border:1px solid #1D4ED8; }
            QPushButton#success { background:#059669; color:#FFFFFF; border:1px solid #047857; }
            QPushButton#secondary { background:#FFFFFF; color:#334155; border:1px solid #CBD5E1; }
            QTableWidget {
                background:#FFFFFF; color:#0F172A; border:none;
                alternate-background-color:#F8FAFC; gridline-color:#E2E8F0;
                selection-background-color:#DBEAFE; selection-color:#0F172A;
            }
            QHeaderView::section {
                background:#EFF6FF; color:#334155; padding:10px 7px;
                border:none; border-bottom:1px solid #CBD5E1; font-weight:900;
            }
            QLabel#hint { color:#64748B; font-size:11px; font-weight:700; }
            QLabel#chartTitle { color:#172033; font-size:14px; font-weight:900; }
        """)
        self._build()
        self.load_report()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 18)
        root.setSpacing(11)

        filter_card = QFrame()
        filter_card.setObjectName("filterCard")
        filter_layout = QHBoxLayout(filter_card)
        filter_layout.setContentsMargins(14, 12, 14, 12)
        filter_layout.setSpacing(9)

        self.report_combo = QComboBox()
        self.report_combo.setMinimumWidth(260)
        reports = [
            ("Lợi nhuận theo sản phẩm", "profit_product"),
            ("Lợi nhuận theo danh mục", "profit_category"),
            ("Doanh thu theo khung giờ", "hourly"),
            ("Doanh thu theo tháng", "monthly"),
            ("Doanh thu theo ngày", "revenue"),
            ("Chi tiết hóa đơn bán hàng", "sales"),
            ("Sản phẩm bán chạy", "best_selling"),
            ("Doanh thu theo khách hàng", "customer_sales"),
            ("Doanh thu theo nhân viên", "staff_sales"),
            ("Doanh thu theo hình thức thanh toán", "payment_method"),
            ("Giá trị tồn theo danh mục", "inventory_category"),
            ("Hàng sắp hết", "low_stock"),
            ("Hàng tồn lâu / chưa bán", "slow_moving"),
            ("Danh sách sản phẩm", "products"),
            ("Tổng hợp công nợ", "debt_overview"),
            ("Dòng tiền thu - chi", "cashflow"),
            ("Trả hàng và hoàn tiền", "returns"),
        ]
        for label, key in reports:
            self.report_combo.addItem(label, key)
        self.report_combo.currentIndexChanged.connect(self.load_report)
        filter_layout.addWidget(self.report_combo, 1)

        self.from_date = QDateEdit(QDate.currentDate().addMonths(-1))
        self.from_date.setCalendarPopup(True)
        self.from_date.setDisplayFormat("dd/MM/yyyy")
        self.to_date = QDateEdit(QDate.currentDate())
        self.to_date.setCalendarPopup(True)
        self.to_date.setDisplayFormat("dd/MM/yyyy")

        filter_layout.addWidget(QLabel("Từ"))
        filter_layout.addWidget(self.from_date)
        filter_layout.addWidget(QLabel("Đến"))
        filter_layout.addWidget(self.to_date)

        load_btn = QPushButton("Xem báo cáo")
        load_btn.setObjectName("primary")
        load_btn.clicked.connect(self.load_report)
        filter_layout.addWidget(load_btn)

        excel_btn = QPushButton("Xuất Excel")
        excel_btn.setObjectName("success")
        excel_btn.clicked.connect(self.export_excel)
        filter_layout.addWidget(excel_btn)
        root.addWidget(filter_card)

        stats = QHBoxLayout()
        stats.setSpacing(10)
        self.card_orders = StatCard("Số hóa đơn / dòng", "#2563EB")
        self.card_revenue = StatCard("Doanh thu / giá trị", "#059669")
        self.card_profit = StatCard("Lợi nhuận / dòng tiền", "#7C3AED")
        self.card_margin = StatCard("Biên lợi nhuận", "#F59E0B")
        for card in (
            self.card_orders, self.card_revenue,
            self.card_profit, self.card_margin,
        ):
            stats.addWidget(card)
        root.addLayout(stats)

        chart_card = QFrame()
        chart_card.setObjectName("chartCard")
        chart_layout = QVBoxLayout(chart_card)
        chart_layout.setContentsMargins(14, 12, 14, 10)
        chart_title = QLabel("Xu hướng doanh thu")
        chart_title.setObjectName("chartTitle")
        self.chart_hint = QLabel("Biểu đồ theo dữ liệu báo cáo hiện tại")
        self.chart_hint.setObjectName("hint")
        self.chart = TrendChart()
        chart_layout.addWidget(chart_title)
        chart_layout.addWidget(self.chart_hint)
        chart_layout.addWidget(self.chart)
        root.addWidget(chart_card)

        table_card = QFrame()
        table_card.setObjectName("tableCard")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(0, 0, 0, 0)

        table_top = QHBoxLayout()
        table_top.setContentsMargins(14, 10, 14, 8)
        self.result_label = QLabel("0 dòng")
        self.result_label.setObjectName("hint")
        table_top.addWidget(self.result_label)
        table_top.addStretch()
        table_layout.addLayout(table_top)

        self.table = QTableWidget(0, 1)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(46)
        table_layout.addWidget(self.table)
        root.addWidget(table_card, 1)

    def _period(self):
        return (
            self.from_date.date().toString("yyyy-MM-dd"),
            self.to_date.date().toString("yyyy-MM-dd"),
        )

    def load_report(self):
        try:
            self.report_type = self.report_combo.currentData() or "profit_product"
            start, end = self._period()
            report = self.report_type

            if report == "profit_product":
                self.rows = profit_by_product_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "profit_category":
                self.rows = profit_by_category_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "hourly":
                self.rows = hourly_sales_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "monthly":
                self.rows = monthly_sales_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "products":
                self.rows = products_report_rows()
                self.summary = report_summary(self.rows)
            elif report == "revenue":
                self.rows = revenue_report_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "best_selling":
                self.rows = best_selling_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "low_stock":
                self.rows = low_stock_rows()
                self.summary = report_summary(self.rows)
            elif report == "slow_moving":
                self.rows = slow_moving_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "customer_sales":
                self.rows = customer_sales_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "payment_method":
                self.rows = payment_method_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "staff_sales":
                self.rows = staff_sales_rows(start, end)
                self.summary = report_summary(self.rows)
            elif report == "inventory_category":
                self.rows = inventory_value_by_category_rows()
                self.summary = report_summary(self.rows)
            elif report == "debt_overview":
                self.rows = debt_overview_rows()
                self.summary = {
                    "Tổng dòng": len(self.rows),
                    "Tổng công nợ": sum(
                        float(r.get("Công nợ còn lại", 0) or 0)
                        for r in self.rows
                    ),
                }
            elif report == "cashflow":
                self.rows = cashflow_rows(start, end)
                self.summary = {
                    "Tổng dòng": len(self.rows),
                    "Tổng thu": sum(float(r.get("Tổng thu", 0) or 0) for r in self.rows),
                    "Tổng chi": sum(float(r.get("Tổng chi", 0) or 0) for r in self.rows),
                    "Dòng tiền ròng": sum(float(r.get("Dòng tiền ròng", 0) or 0) for r in self.rows),
                }
            elif report == "returns":
                self.rows = returns_report_rows(start, end)
                self.summary = {
                    "Tổng dòng": len(self.rows),
                    "Tổng tiền hoàn": sum(
                        float(r.get("Tiền hoàn", 0) or 0)
                        for r in self.rows
                    ),
                }
            else:
                self.rows, self.summary = sales_detail_rows(start, end)

            self.render_summary()
            self.render_table()
            self.render_chart()
        except Exception as exc:
            QMessageBox.critical(self, "Không tải được báo cáo", str(exc))

    def render_summary(self):
        start, end = self._period()
        snapshot = management_snapshot(start, end)
        count = self.summary.get(
            "Tổng số hóa đơn",
            self.summary.get(
                "Tổng dòng sản phẩm",
                self.summary.get("Tổng dòng", len(self.rows)),
            ),
        )
        revenue = self.summary.get(
            "Tổng doanh thu",
            self.summary.get(
                "Tổng giá trị tồn",
                self.summary.get(
                    "Tổng thu",
                    self.summary.get("Tổng công nợ", 0),
                ),
            ),
        )
        profit = self.summary.get(
            "Tổng lợi nhuận",
            self.summary.get(
                "Dòng tiền ròng",
                self.summary.get("Tổng tiền hoàn", self.summary.get("Tổng chi", 0)),
            ),
        )

        self.card_orders.value_label.setText(f"{float(count or 0):,.0f}")
        self.card_revenue.value_label.setText(money(revenue))
        self.card_profit.value_label.setText(money(profit))
        self.card_margin.value_label.setText(f"{snapshot['margin']:.1f}%")

    def render_chart(self):
        if self.report_type == "monthly":
            chart_rows = self.rows
            hint = "Doanh thu theo tháng"
        elif self.report_type == "hourly":
            chart_rows = self.rows
            hint = "Doanh thu theo khung giờ"
        else:
            start, end = self._period()
            chart_rows = list(reversed(revenue_report_rows(start, end)))
            hint = "Doanh thu theo ngày trong kỳ"
        self.chart_hint.setText(hint)
        self.chart.set_rows(chart_rows)

    def render_table(self):
        self.result_label.setText(f"{len(self.rows):,} dòng")
        if not self.rows:
            self.table.setColumnCount(1)
            self.table.setHorizontalHeaderLabels(["Thông báo"])
            self.table.setRowCount(1)
            self.table.setItem(0, 0, QTableWidgetItem("Không có dữ liệu"))
            self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
            return

        headers = list(self.rows[0].keys())
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(self.rows))

        for row_index, row in enumerate(self.rows):
            for col, header in enumerate(headers):
                value = row.get(header, "")
                if header in MONEY_HEADERS:
                    value = money(value)
                elif header == "Biên lợi nhuận (%)":
                    value = f"{float(value or 0):.1f}%"
                item = QTableWidgetItem(str(value))
                if header in MONEY_HEADERS or header == "Biên lợi nhuận (%)":
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                elif header in {
                    "STT", "Số lượng", "Số lượng bán", "Số hóa đơn",
                    "Tồn kho", "Tồn tối thiểu", "Số sản phẩm", "Sắp hết",
                }:
                    item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row_index, col, item)

        header_view = self.table.horizontalHeader()
        header_view.setMinimumHeight(44)
        for col, header in enumerate(headers):
            if header in {
                "Tên sản phẩm", "Khách hàng", "Danh mục",
                "Gợi ý", "Diễn giải", "Chi tiết",
            }:
                header_view.setSectionResizeMode(col, QHeaderView.Stretch)
            else:
                header_view.setSectionResizeMode(col, QHeaderView.ResizeToContents)

    def export_excel(self):
        if not self.rows:
            QMessageBox.information(self, "Thông báo", "Không có dữ liệu để xuất.")
            return
        label = self.report_combo.currentText()
        start, end = self._period()
        default_name = f"bao_cao_{self.report_type}_{start}_{end}.xlsx"
        path, _ = QFileDialog.getSaveFileName(
            self, "Xuất báo cáo Excel", default_name, "Excel (*.xlsx)"
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        try:
            export_rows_excel(
                self.rows,
                path,
                label.upper(),
                f"Kỳ báo cáo: {start} đến {end}",
                self.summary,
            )
            QMessageBox.information(
                self, "Xuất thành công", f"Đã tạo file:\n{path}"
            )
        except Exception as exc:
            QMessageBox.critical(self, "Không xuất được Excel", str(exc))

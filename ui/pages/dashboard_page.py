from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QPointF, QTimer, Signal
from PySide6.QtGui import (
    QColor, QPainter, QPen, QBrush, QPainterPath, QLinearGradient,
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QPushButton,
    QGridLayout, QSizePolicy,
)

from services.dashboard_service import get_dashboard_summary, money


class KPIWidget(QFrame):
    def __init__(self, icon, title, color):
        super().__init__()
        self.color = color
        self.setObjectName("kpiCard")
        self.setMinimumHeight(96)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet(f"""
            QFrame#kpiCard {{
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px;
            }}
            QLabel {{ border:none; background:transparent; }}
            QLabel#kpiIcon {{
                background:{color}18; color:{color}; border-radius:9px;
                font-size:18px; font-weight:900;
            }}
            QLabel#kpiTitle {{
                color:#64748B; font-size:11px; font-weight:900;
            }}
            QLabel#kpiValue {{
                color:#172033; font-size:21px; font-weight:900;
            }}
            QLabel#kpiChange {{
                font-size:10px; font-weight:900;
            }}
            QLabel#kpiNote {{
                color:#94A3B8; font-size:10px; font-weight:600;
            }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 9, 13, 9)
        layout.setSpacing(4)

        top = QHBoxLayout()
        icon_label = QLabel(icon)
        icon_label.setObjectName("kpiIcon")
        icon_label.setFixedSize(36, 36)
        icon_label.setAlignment(Qt.AlignCenter)
        title_label = QLabel(title.upper())
        title_label.setObjectName("kpiTitle")
        top.addWidget(icon_label)
        top.addWidget(title_label)
        top.addStretch()
        layout.addLayout(top)

        self.value_label = QLabel("0")
        self.value_label.setObjectName("kpiValue")
        layout.addWidget(self.value_label)

        bottom = QHBoxLayout()
        self.change_label = QLabel("• 0%")
        self.change_label.setObjectName("kpiChange")
        self.note_label = QLabel("so với hôm qua")
        self.note_label.setObjectName("kpiNote")
        bottom.addWidget(self.change_label)
        bottom.addWidget(self.note_label)
        bottom.addStretch()
        layout.addLayout(bottom)

    def set_data(self, value, change=None, note="so với hôm qua"):
        self.value_label.setText(str(value))
        self.note_label.setText(note)
        if change is None:
            self.change_label.setText("•")
            self.change_label.setStyleSheet("color:#64748B;")
            return
        direction = change.get("direction", "flat")
        percent = abs(float(change.get("percent", 0) or 0))
        symbol = "▲" if direction == "up" else "▼" if direction == "down" else "•"
        color = "#059669" if direction == "up" else "#DC2626" if direction == "down" else "#64748B"
        self.change_label.setText(f"{symbol} {percent:.1f}%")
        self.change_label.setStyleSheet(f"color:{color};")


class Panel(QFrame):
    def __init__(self, title, subtitle=""):
        super().__init__()
        self.setObjectName("proPanel")
        self.setStyleSheet("""
            QFrame#proPanel {
                background:#FFFFFF; border:1px solid #E2E8F0; border-radius:14px;
            }
            QLabel#panelTitle {
                color:#172033; font-size:14px; font-weight:900; border:none;
            }
            QLabel#panelSub {
                color:#94A3B8; font-size:10px; font-weight:600; border:none;
            }
        """)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(15, 13, 15, 13)
        self.body.setSpacing(8)
        title_label = QLabel(title)
        title_label.setObjectName("panelTitle")
        self.body.addWidget(title_label)
        if subtitle:
            subtitle_label = QLabel(subtitle)
            subtitle_label.setObjectName("panelSub")
            self.body.addWidget(subtitle_label)


class AreaLineChart(QWidget):
    def __init__(self):
        super().__init__()
        self.data = []
        self.empty_text = "Chưa có dữ liệu doanh thu"
        self.setMinimumHeight(185)

    def set_data(self, data, empty_text=None):
        self.data = data or []
        if empty_text:
            self.empty_text = empty_text
        self.update()

    @staticmethod
    def compact(value):
        value = float(value or 0)
        if value >= 1_000_000:
            return f"{value / 1_000_000:.1f}tr"
        if value >= 1_000:
            return f"{value / 1_000:.0f}k"
        return f"{value:.0f}"

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        chart = QRectF(self.rect()).adjusted(48, 18, -18, -34)
        values = [float(item.get("revenue", 0) or 0) for item in self.data]
        labels = [str(item.get("label", "")) for item in self.data]
        if not values or max(values, default=0) <= 0:
            painter.setPen(QColor("#94A3B8"))
            painter.drawText(self.rect(), Qt.AlignCenter, self.empty_text)
            return

        maximum = max(values) * 1.15
        for index in range(5):
            ratio = index / 4
            y = chart.bottom() - chart.height() * ratio
            painter.setPen(QPen(QColor("#E8EDF4"), 1, Qt.DashLine))
            painter.drawLine(QPointF(chart.left(), y), QPointF(chart.right(), y))
            painter.setPen(QColor("#94A3B8"))
            painter.drawText(
                QRectF(0, y - 8, chart.left() - 7, 16),
                Qt.AlignRight | Qt.AlignVCenter,
                self.compact(maximum * ratio),
            )

        step = chart.width() / max(1, len(values) - 1)
        points = [
            QPointF(
                chart.left() + index * step,
                chart.bottom() - chart.height() * value / maximum,
            )
            for index, value in enumerate(values)
        ]

        area_path = QPainterPath(points[0])
        for point in points[1:]:
            area_path.lineTo(point)
        area_path.lineTo(points[-1].x(), chart.bottom())
        area_path.lineTo(points[0].x(), chart.bottom())
        area_path.closeSubpath()
        gradient = QLinearGradient(0, chart.top(), 0, chart.bottom())
        gradient.setColorAt(0, QColor(37, 99, 235, 80))
        gradient.setColorAt(1, QColor(37, 99, 235, 3))
        painter.fillPath(area_path, gradient)

        line_path = QPainterPath(points[0])
        for point in points[1:]:
            line_path.lineTo(point)
        painter.setPen(QPen(QColor("#2563EB"), 2.6))
        painter.drawPath(line_path)

        for index, point in enumerate(points):
            painter.setPen(QPen(QColor("#FFFFFF"), 2))
            painter.setBrush(QColor("#2563EB"))
            painter.drawEllipse(point, 4.5, 4.5)
            painter.setPen(QColor("#64748B"))
            painter.drawText(
                QRectF(point.x() - 28, chart.bottom() + 7, 56, 17),
                Qt.AlignCenter,
                labels[index],
            )


class DonutChart(QWidget):
    COLORS = ["#2563EB", "#059669", "#F59E0B", "#7C3AED", "#0EA5E9"]

    def __init__(self):
        super().__init__()
        self.data = []
        self.setMinimumHeight(160)

    def set_data(self, data):
        self.data = data or []
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        total = sum(float(item.get("amount", 0) or 0) for item in self.data)
        if total <= 0:
            painter.setPen(QColor("#94A3B8"))
            painter.drawText(self.rect(), Qt.AlignCenter, "Chưa có dữ liệu thanh toán")
            return

        available_width = max(120.0, float(self.width()))
        available_height = max(120.0, float(self.height()))
        side = min(available_height - 24, available_width * 0.36)
        side = max(96.0, side)
        circle = QRectF(
            12,
            max(12.0, (available_height - side) / 2),
            side,
            side,
        )
        start_angle = 90 * 16
        for index, item in enumerate(self.data[:5]):
            amount = float(item.get("amount", 0) or 0)
            span = -int(amount / total * 360 * 16)
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(self.COLORS[index % len(self.COLORS)]))
            painter.drawPie(circle, start_angle, span)
            start_angle += span

        inner = circle.adjusted(side * 0.28, side * 0.28, -side * 0.28, -side * 0.28)
        painter.setBrush(QColor("#FFFFFF"))
        painter.drawEllipse(inner)
        painter.setPen(QColor("#172033"))
        painter.drawText(inner, Qt.AlignCenter, self._compact(total))

        legend_x = circle.right() + 14
        legend_y = max(
            14.0,
            (self.height() - min(len(self.data[:5]), 5) * 27) / 2,
        )
        for index, item in enumerate(self.data[:5]):
            color = QColor(self.COLORS[index % len(self.COLORS)])
            painter.setPen(Qt.NoPen)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(legend_x, legend_y + index * 27, 10, 10), 2, 2)
            painter.setPen(QColor("#475569"))
            percent = float(item.get("amount", 0) or 0) / total * 100
            painter.drawText(
                QRectF(
                    legend_x + 16,
                    legend_y - 5 + index * 27,
                    max(60.0, self.width() - legend_x - 20),
                    20,
                ),
                Qt.AlignLeft | Qt.AlignVCenter,
                f"{item.get('label','')}: {percent:.0f}%",
            )

    @staticmethod
    def _compact(value):
        value = float(value or 0)
        if value >= 1_000_000:
            return f"{value / 1_000_000:.1f}tr"
        if value >= 1_000:
            return f"{value / 1_000:.0f}k"
        return f"{value:.0f}"


class DashboardPage(QWidget):
    title = "Tổng quan"
    page_requested = Signal(str)

    def __init__(self):
        super().__init__()
        self.summary = {}
        self.setObjectName("dashboardPro")
        self.setStyleSheet("""
            QWidget#dashboardPro { background:#F5F7FB; }
            QLabel#updated {
                color:#94A3B8; font-size:10px; font-weight:700;
            }
            QPushButton#refresh {
                background:#FFFFFF; color:#334155; border:1px solid #CBD5E1;
                border-radius:8px; padding:7px 12px; font-weight:900;
            }
            QPushButton#refresh:hover { background:#EFF6FF; color:#2563EB; }
            QPushButton#quick {
                background:#F8FAFC; color:#334155; border:1px solid #E2E8F0;
                border-radius:9px; padding:9px 11px; font-weight:900; text-align:left;
            }
            QPushButton#quick:hover {
                background:#EFF6FF; color:#1D4ED8; border-color:#93C5FD;
            }
            QPushButton#rangeButton {
                background:#FFFFFF; color:#64748B; border:1px solid #CBD5E1;
                border-radius:7px; padding:5px 10px; font-size:10px; font-weight:900;
            }
            QPushButton#rangeButton:checked {
                background:#2563EB; color:#FFFFFF; border-color:#2563EB;
            }
            QLabel#rowMain { color:#334155; font-size:11px; font-weight:800; }
            QLabel#rowMeta { color:#94A3B8; font-size:10px; font-weight:600; }
            QLabel#alertBad { color:#DC2626; font-size:11px; font-weight:900; }
            QLabel#alertWarn { color:#D97706; font-size:11px; font-weight:900; }
            QLabel#alertGood { color:#059669; font-size:11px; font-weight:900; }
        """)
        self._build()
        self.refresh_data()
        self.auto_timer = QTimer(self)
        self.auto_timer.timeout.connect(self.refresh_data)
        self.auto_timer.start(30000)

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 12)
        root.setSpacing(8)

        toolbar = QHBoxLayout()
        self.updated_label = QLabel("Đang cập nhật...")
        self.updated_label.setObjectName("updated")
        toolbar.addWidget(self.updated_label)
        toolbar.addStretch()
        refresh = QPushButton("↻  Làm mới")
        refresh.setObjectName("refresh")
        refresh.clicked.connect(self.refresh_data)
        toolbar.addWidget(refresh)
        root.addLayout(toolbar)

        kpis = QGridLayout()
        kpis.setHorizontalSpacing(10)
        kpis.setVerticalSpacing(7)
        self.kpi_revenue = KPIWidget("₫", "Doanh thu hôm nay", "#2563EB")
        self.kpi_profit = KPIWidget("↗", "Lợi nhuận hôm nay", "#059669")
        self.kpi_orders = KPIWidget("▤", "Hóa đơn hôm nay", "#7C3AED")
        self.kpi_average = KPIWidget("Ø", "Giá trị đơn TB", "#F59E0B")
        self.kpi_items = KPIWidget("▦", "Sản phẩm bán ra", "#0EA5E9")
        self.kpi_debt = KPIWidget("↔", "Công nợ còn lại", "#DC2626")
        for index, card in enumerate([
            self.kpi_revenue, self.kpi_profit, self.kpi_orders,
            self.kpi_average, self.kpi_items, self.kpi_debt,
        ]):
            kpis.addWidget(card, index // 3, index % 3)
        root.addLayout(kpis)

        middle = QHBoxLayout()
        middle.setSpacing(8)

        revenue_panel = Panel("Xu hướng doanh thu", "Tự động cập nhật mỗi 30 giây")
        range_row = QHBoxLayout()
        range_row.addStretch()
        self.range_7 = QPushButton("7 ngày")
        self.range_30 = QPushButton("30 ngày")
        for button in (self.range_7, self.range_30):
            button.setCheckable(True)
            button.setObjectName("rangeButton")
            range_row.addWidget(button)
        self.range_7.setChecked(True)
        self.range_7.clicked.connect(lambda: self._set_chart_range(7))
        self.range_30.clicked.connect(lambda: self._set_chart_range(30))
        revenue_panel.body.addLayout(range_row)
        self.revenue_chart = AreaLineChart()
        revenue_panel.body.addWidget(self.revenue_chart, 1)
        middle.addWidget(revenue_panel, 2)

        payment_panel = Panel("Phương thức thanh toán", "Tỷ trọng doanh thu 7 ngày")
        payment_panel.setMinimumHeight(220)
        payment_panel.setMaximumHeight(245)
        self.payment_chart = DonutChart()
        payment_panel.body.addWidget(self.payment_chart, 1)
        middle.addWidget(payment_panel, 1)
        root.addLayout(middle, 1)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)

        self.top_panel = Panel("Sản phẩm bán chạy", "Top 6 trong 30 ngày")
        bottom.addWidget(self.top_panel, 1)

        self.alert_panel = Panel("Cảnh báo vận hành", "Các mục cần chú ý")
        bottom.addWidget(self.alert_panel, 1)

        self.activity_panel = Panel("Hoạt động gần đây", "Nhật ký mới nhất")
        self.activity_panel.setMinimumHeight(190)
        self.activity_panel.setMaximumHeight(225)
        bottom.addWidget(self.activity_panel, 1)
        root.addLayout(bottom, 1)

        quick_panel = Panel("Thao tác nhanh")
        quick_grid = QHBoxLayout()
        for text, page_key in [
            ("＋ Bán hàng", "sales"),
            ("＋ Nhập hàng", "purchases"),
            ("＋ Sản phẩm", "products"),
            ("＋ Khách hàng", "customers"),
            ("▥ Báo cáo", "reports"),
            ("⚙ Cài đặt", "settings"),
        ]:
            button = QPushButton(text)
            button.setObjectName("quick")
            button.clicked.connect(
                lambda checked=False, key=page_key: self.page_requested.emit(key)
            )
            quick_grid.addWidget(button)
        quick_panel.body.addLayout(quick_grid)
        root.addWidget(quick_panel)

    @staticmethod
    def _clear_panel(panel):
        while panel.body.count() > 2:
            item = panel.body.takeAt(2)
            widget = item.widget()
            if widget:
                widget.deleteLater()
            child = item.layout()
            if child:
                while child.count():
                    sub = child.takeAt(0)
                    if sub.widget():
                        sub.widget().deleteLater()

    @staticmethod
    def _info_row(main_text, meta_text="", color="#334155"):
        row = QFrame()
        row.setStyleSheet(
            "QFrame{background:transparent;border:none;border-bottom:1px solid #F1F5F9;}"
        )
        layout = QHBoxLayout(row)
        layout.setContentsMargins(2, 3, 2, 3)
        layout.setSpacing(8)
        row.setMinimumHeight(27)
        row.setMaximumHeight(31)
        main = QLabel(main_text)
        main.setObjectName("rowMain")
        main.setStyleSheet(f"color:{color};")
        main.setTextFormat(Qt.PlainText)
        main.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        meta = QLabel(meta_text)
        meta.setObjectName("rowMeta")
        meta.setTextFormat(Qt.PlainText)
        meta.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        meta.setMinimumWidth(78)
        layout.addWidget(main, 1)
        layout.addWidget(meta)
        return row

    def refresh_data(self):
        try:
            self.summary = get_dashboard_summary()
            self.render()
            self.updated_label.setText(
                f"Cập nhật lúc {self.summary.get('updated_at','')} • tự động 30 giây"
            )
        except Exception as exc:
            self.updated_label.setText(f"Không thể cập nhật Dashboard: {exc}")


    def _set_chart_range(self, days):
        days = 30 if int(days) == 30 else 7
        self.range_7.blockSignals(True)
        self.range_30.blockSignals(True)
        self.range_7.setChecked(days == 7)
        self.range_30.setChecked(days == 30)
        self.range_7.blockSignals(False)
        self.range_30.blockSignals(False)
        key = "monthly_revenue" if days == 30 else "weekly_revenue"
        self.revenue_chart.set_data(
            self.summary.get(key, []),
            f"Chưa có doanh thu {days} ngày gần nhất",
        )

    def render(self):
        s = self.summary
        self.kpi_revenue.set_data(money(s.get("revenue")), s.get("revenue_change"))
        self.kpi_profit.set_data(money(s.get("profit")), s.get("profit_change"))
        self.kpi_orders.set_data(f"{int(s.get('orders',0)):,}", s.get("orders_change"))
        self.kpi_average.set_data(money(s.get("average_order")), s.get("average_order_change"))
        self.kpi_items.set_data(
            f"{float(s.get('items_sold',0)):g}",
            None,
            "số lượng bán hôm nay",
        )
        self.kpi_debt.set_data(
            money(s.get("debt_amount")),
            None,
            f"{int(s.get('debt_count',0))} khoản đang mở",
        )

        self._set_chart_range(30 if self.range_30.isChecked() else 7)
        self.payment_chart.set_data(s.get("payment_mix", []))

        self._clear_panel(self.top_panel)
        top_products = s.get("top_products", [])
        if not top_products:
            self.top_panel.body.addWidget(
                self._info_row("Chưa có dữ liệu bán hàng", "")
            )
        else:
            for index, item in enumerate(top_products, 1):
                self.top_panel.body.addWidget(
                    self._info_row(
                        f"{index}. {item.get('product_name','')}",
                        f"{float(item.get('qty',0)):g} • {money(item.get('amount',0))}",
                    )
                )
        self.top_panel.body.addStretch()

        self._clear_panel(self.alert_panel)
        if int(s.get("low_stock_count", 0)) > 0:
            self.alert_panel.body.addWidget(
                self._info_row(
                    f"⚠ {int(s['low_stock_count'])} sản phẩm sắp hết",
                    "Mở Kho hàng",
                    "#DC2626",
                )
            )
        else:
            self.alert_panel.body.addWidget(
                self._info_row("✓ Tồn kho đang ổn định", "", "#059669")
            )
        if int(s.get("debt_count", 0)) > 0:
            self.alert_panel.body.addWidget(
                self._info_row(
                    f"⚠ {int(s['debt_count'])} khoản công nợ",
                    money(s.get("debt_amount")),
                    "#D97706",
                )
            )
        else:
            self.alert_panel.body.addWidget(
                self._info_row("✓ Không có công nợ đang mở", "", "#059669")
            )
        for item in s.get("low_stock", [])[:3]:
            self.alert_panel.body.addWidget(
                self._info_row(
                    item.get("name", ""),
                    f"Tồn {float(item.get('stock',0)):g} / Mức {float(item.get('min_stock',0)):g}",
                    "#475569",
                )
            )
        self.alert_panel.body.addStretch()

        self._clear_panel(self.activity_panel)
        activities = s.get("recent_activity", [])
        if not activities:
            self.activity_panel.body.addWidget(
                self._info_row("Chưa có hoạt động gần đây", "")
            )
        else:
            for item in activities[:5]:
                status = "✓" if int(item.get("success", 1) or 0) else "✕"
                time_text = str(item.get("created_at", ""))[-8:-3]
                self.activity_panel.body.addWidget(
                    self._info_row(
                        f"{status} {item.get('action','')}",
                        f"{time_text} • {item.get('username') or 'system'}",
                        "#334155" if status == "✓" else "#DC2626",
                    )
                )
        self.activity_panel.body.addStretch()

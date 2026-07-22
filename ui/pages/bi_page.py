from __future__ import annotations

from PySide6.QtCore import Qt, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QPainterPath, QLinearGradient
from PySide6.QtWidgets import (
    QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QLabel,QPushButton,QComboBox,
    QFrame,QTableWidget,QTableWidgetItem,QHeaderView,QTabWidget,QAbstractItemView,
    QFileDialog,QMessageBox
)
from services.bi_service import executive_snapshot,daily_trend,product_abc,customer_segments,business_forecast,risk_alerts
from services.report_service import export_rows_excel


def money(value):
    try:return f"{float(value or 0):,.0f} đ"
    except Exception:return '0 đ'


class KpiCard(QFrame):
    def __init__(self,title,color):
        super().__init__(); self.setMinimumHeight(92)
        self.setStyleSheet(f"QFrame{{background:#fff;border:1px solid #E2E8F0;border-radius:14px;border-left:5px solid {color};}} QLabel{{border:none;}}")
        lay=QVBoxLayout(self); lay.setContentsMargins(14,11,14,11)
        t=QLabel(title); t.setStyleSheet('color:#64748B;font-size:11px;font-weight:900;')
        self.value=QLabel('0'); self.value.setStyleSheet('color:#172033;font-size:20px;font-weight:900;')
        self.change=QLabel(''); self.change.setStyleSheet('font-size:10px;font-weight:800;color:#64748B;')
        lay.addWidget(t); lay.addWidget(self.value); lay.addWidget(self.change)
    def set_data(self,value,change=None):
        self.value.setText(str(value))
        if change is None:self.change.setText('');return
        pct=float(change.get('percent',0) or 0); sign='▲' if pct>0 else '▼' if pct<0 else '•'; color='#059669' if pct>0 else '#DC2626' if pct<0 else '#64748B'
        self.change.setText(f'{sign} {abs(pct):.1f}% so với kỳ trước'); self.change.setStyleSheet(f'font-size:10px;font-weight:900;color:{color};')


class BiChart(QWidget):
    def __init__(self):super().__init__();self.rows=[];self.forecast=[];self.setMinimumHeight(260)
    def set_data(self,rows,forecast):self.rows=rows or [];self.forecast=forecast or [];self.update()
    def paintEvent(self,event):
        p=QPainter(self);p.setRenderHint(QPainter.Antialiasing); rect=QRectF(self.rect()).adjusted(45,15,-15,-30)
        values=[float(r.get('revenue',0) or 0) for r in self.rows]; fvals=[float(r.get('forecast_revenue',0) or 0) for r in self.forecast]
        allv=values+fvals
        if not allv or max(allv)<=0:p.setPen(QColor('#94A3B8'));p.drawText(self.rect(),Qt.AlignCenter,'Chưa có dữ liệu phân tích');return
        maximum=max(allv)*1.12
        for i in range(4):
            y=rect.bottom()-rect.height()*i/3;p.setPen(QPen(QColor('#E5EAF1'),1,Qt.DashLine));p.drawLine(QPointF(rect.left(),y),QPointF(rect.right(),y))
        total=max(2,len(allv)); step=rect.width()/(total-1)
        def point(i,v):return QPointF(rect.left()+i*step,rect.bottom()-rect.height()*v/maximum)
        if values:
            pts=[point(i,v) for i,v in enumerate(values)]; area=QPainterPath(pts[0]); [area.lineTo(x) for x in pts[1:]]; area.lineTo(pts[-1].x(),rect.bottom());area.lineTo(pts[0].x(),rect.bottom());area.closeSubpath();g=QLinearGradient(0,rect.top(),0,rect.bottom());g.setColorAt(0,QColor(37,99,235,75));g.setColorAt(1,QColor(37,99,235,2));p.fillPath(area,g);line=QPainterPath(pts[0]);[line.lineTo(x) for x in pts[1:]];p.setPen(QPen(QColor('#2563EB'),2.5));p.drawPath(line)
        if fvals:
            offset=len(values)-1 if values else 0; pts=[]
            if values:pts.append(point(offset,values[-1]))
            pts += [point(offset+i+1,v) for i,v in enumerate(fvals)]
            line=QPainterPath(pts[0]);[line.lineTo(x) for x in pts[1:]];p.setPen(QPen(QColor('#F59E0B'),2.4,Qt.DashLine));p.drawPath(line)
        p.setPen(QColor('#64748B'));p.drawText(QRectF(rect.left(),rect.bottom()+6,140,18),Qt.AlignLeft,'Lịch sử');p.setPen(QColor('#D97706'));p.drawText(QRectF(rect.right()-140,rect.bottom()+6,140,18),Qt.AlignRight,'Dự báo 14 ngày')


class BIPage(QWidget):
    title='Phân tích BI'
    def __init__(self):
        super().__init__();self.snapshot={};self.product_rows=[];self.customer_rows=[];self.setObjectName('biPage');self.setStyleSheet("""
        QWidget#biPage{background:#F5F7FB;color:#0F172A;} QFrame#card{background:#FFFFFF;border:1px solid #E2E8F0;border-radius:14px;}
        QComboBox{background:#fff;border:1px solid #CBD5E1;border-radius:9px;padding:7px 10px;min-height:34px;} QPushButton{min-height:38px;border-radius:9px;padding:8px 14px;font-weight:900;}
        QPushButton#primary{background:#2563EB;color:white;border:1px solid #1D4ED8;} QPushButton#success{background:#059669;color:white;border:1px solid #047857;}
        QTableWidget{background:white;border:none;gridline-color:#E2E8F0;alternate-background-color:#F8FAFC;} QHeaderView::section{background:#EFF6FF;color:#334155;padding:10px 7px;border:none;font-weight:900;}
        """);self._build();self.refresh_data()
    def _build(self):
        root=QVBoxLayout(self);root.setContentsMargins(18,14,18,18);root.setSpacing(11)
        bar=QHBoxLayout();bar.addWidget(QLabel('Kỳ phân tích'))
        self.period=QComboBox();self.period.addItem('30 ngày',30);self.period.addItem('60 ngày',60);self.period.addItem('90 ngày',90);self.period.addItem('365 ngày',365);bar.addWidget(self.period);bar.addStretch()
        btn=QPushButton('Phân tích lại');btn.setObjectName('primary');btn.clicked.connect(self.refresh_data);bar.addWidget(btn)
        export=QPushButton('Xuất dữ liệu BI');export.setObjectName('success');export.clicked.connect(self.export_excel);bar.addWidget(export);root.addLayout(bar)
        grid=QGridLayout();grid.setSpacing(10)
        self.cards=[KpiCard('Doanh thu','#2563EB'),KpiCard('Lợi nhuận','#059669'),KpiCard('Biên lợi nhuận','#7C3AED'),KpiCard('Giá trị đơn TB','#F59E0B'),KpiCard('Phải thu','#DC2626'),KpiCard('Giá trị tồn kho','#0EA5E9')]
        for i,c in enumerate(self.cards):grid.addWidget(c,i//3,i%3)
        root.addLayout(grid)
        chart_card=QFrame();chart_card.setObjectName('card');cl=QVBoxLayout(chart_card);title=QLabel('Xu hướng kinh doanh & dự báo');title.setStyleSheet('font-size:14px;font-weight:900;');cl.addWidget(title);self.chart=BiChart();cl.addWidget(self.chart);root.addWidget(chart_card)
        tabs=QTabWidget();self.product_table=QTableWidget();self.customer_table=QTableWidget();self.alert_table=QTableWidget();tabs.addTab(self.product_table,'Phân tích ABC sản phẩm');tabs.addTab(self.customer_table,'Phân khúc khách hàng');tabs.addTab(self.alert_table,'Cảnh báo quản trị');root.addWidget(tabs,1)
    def refresh_data(self):
        days=int(self.period.currentData() or 30);self.snapshot=executive_snapshot(days);trend=daily_trend(days);forecast=business_forecast(min(max(days,30),365),14);self.product_rows=product_abc(max(days,90));self.customer_rows=customer_segments(max(days,365));alerts=risk_alerts(days)
        s=self.snapshot;c=s['changes'];self.cards[0].set_data(money(s['current']['revenue']),c['revenue']);self.cards[1].set_data(money(s['current']['profit']),c['profit']);self.cards[2].set_data(f"{s['current']['margin']:.1f}%",c['margin']);self.cards[3].set_data(money(s['current']['average_order']),c['average_order']);self.cards[4].set_data(money(s['receivable']));self.cards[5].set_data(money(s['inventory_cost']));self.chart.set_data(trend,forecast);self._render_product();self._render_customer();self._render_alerts(alerts)
    def _setup(self,table,headers,rows):
        table.setColumnCount(len(headers));table.setHorizontalHeaderLabels(headers);table.setRowCount(len(rows));table.setAlternatingRowColors(True);table.setEditTriggers(QAbstractItemView.NoEditTriggers);table.verticalHeader().setVisible(False)
        for r,vals in enumerate(rows):
            for c,v in enumerate(vals):table.setItem(r,c,QTableWidgetItem(str(v)))
        h=table.horizontalHeader();
        for c in range(len(headers)):h.setSectionResizeMode(c,QHeaderView.ResizeToContents)
        if headers:h.setSectionResizeMode(0,QHeaderView.Stretch)
    def _render_product(self):
        rows=[[r.get('product_name',''),r.get('sku',''),f"{float(r.get('quantity',0)):g}",money(r.get('revenue')),money(r.get('profit')),f"{float(r.get('share_percent',0)):.1f}%",r.get('abc_class','')] for r in self.product_rows]
        self._setup(self.product_table,['Sản phẩm','SKU','SL bán','Doanh thu','Lợi nhuận','Tỷ trọng','Nhóm ABC'],rows)
    def _render_customer(self):
        rows=[[r.get('customer_name',''),r.get('customer_code',''),r.get('frequency',0),money(r.get('monetary')),money(r.get('profit')),r.get('recency_days',0),r.get('segment','')] for r in self.customer_rows]
        self._setup(self.customer_table,['Khách hàng','Mã KH','Số đơn','Doanh thu','Lợi nhuận','Ngày chưa mua','Phân khúc'],rows)
    def _render_alerts(self,alerts):
        self._setup(self.alert_table,['Mức độ','Cảnh báo','Chi tiết'],[[a.get('level',''),a.get('title',''),a.get('detail','')] for a in alerts])
    def export_excel(self):
        path,_=QFileDialog.getSaveFileName(self,'Xuất dữ liệu BI','phan_tich_bi.xlsx','Excel (*.xlsx)')
        if not path:return
        if not path.lower().endswith('.xlsx'):path+='.xlsx'
        rows=[{'Sản phẩm':r.get('product_name',''),'SKU':r.get('sku',''),'Số lượng bán':r.get('quantity',0),'Doanh thu':r.get('revenue',0),'Lợi nhuận':r.get('profit',0),'Tỷ trọng (%)':r.get('share_percent',0),'Nhóm ABC':r.get('abc_class','')} for r in self.product_rows]
        try:export_rows_excel(rows,path,'PHÂN TÍCH BI - ABC SẢN PHẨM',f"Kỳ {self.snapshot.get('period',{}).get('start','')} đến {self.snapshot.get('period',{}).get('end','')}",{});QMessageBox.information(self,'Thành công',f'Đã xuất file:\n{path}')
        except Exception as exc:QMessageBox.critical(self,'Không xuất được',str(exc))

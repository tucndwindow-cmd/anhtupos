from __future__ import annotations

import sys
from datetime import datetime
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication, QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QHeaderView
)
from mobile_server.pairing import list_devices, revoke_device, restore_device, remove_device


def fmt_time(value):
    try:
        return datetime.fromtimestamp(int(value)).strftime('%d/%m/%Y %H:%M')
    except Exception:
        return '-'

class DeviceManager(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('ANTU POS - Quản lý thiết bị Mobile')
        self.resize(920, 520)
        layout=QVBoxLayout(self)
        title=QLabel('THIẾT BỊ ĐÃ KẾT NỐI')
        title.setStyleSheet('font-size:20px;font-weight:800;color:#0F5CBD;padding:6px')
        layout.addWidget(title)
        note=QLabel('Thu hồi thiết bị thất lạc hoặc không còn sử dụng. Thiết bị bị thu hồi phải quét QR lại mới kết nối được.')
        note.setWordWrap(True); layout.addWidget(note)
        self.table=QTableWidget(0,8)
        self.table.setHorizontalHeaderLabels(['ID','Tên thiết bị','Nền tảng','Phiên bản','IP gần nhất','Ghép lúc','Hoạt động','Trạng thái'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        layout.addWidget(self.table)
        buttons=QHBoxLayout()
        for text, fn in [('Làm mới',self.refresh),('Thu hồi',self.revoke),('Khôi phục',self.restore),('Xóa thiết bị',self.remove)]:
            b=QPushButton(text); b.clicked.connect(fn); b.setMinimumHeight(40); buttons.addWidget(b)
        buttons.addStretch(1)
        close=QPushButton('Đóng'); close.clicked.connect(self.accept); close.setMinimumHeight(40); buttons.addWidget(close)
        layout.addLayout(buttons)
        self.refresh()
        self.timer=QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(15000)

    def selected_id(self):
        row=self.table.currentRow()
        return self.table.item(row,0).text() if row>=0 and self.table.item(row,0) else ''

    def refresh(self):
        items=list_devices(); self.table.setRowCount(len(items))
        for r,item in enumerate(items):
            values=[item.get('id',''),item.get('name',''),item.get('platform',''),item.get('app_version',''),item.get('last_ip',''),fmt_time(item.get('paired_at')),fmt_time(item.get('last_seen')),'Đã thu hồi' if item.get('revoked') else 'Đang hoạt động']
            for c,value in enumerate(values):
                cell=QTableWidgetItem(str(value));
                if c==7 and item.get('revoked'): cell.setForeground(Qt.red)
                self.table.setItem(r,c,cell)

    def revoke(self):
        i=self.selected_id()
        if not i: return QMessageBox.information(self,'ANTU POS','Hãy chọn một thiết bị.')
        if revoke_device(i): self.refresh()
    def restore(self):
        i=self.selected_id()
        if not i: return QMessageBox.information(self,'ANTU POS','Hãy chọn một thiết bị.')
        if restore_device(i): self.refresh()
    def remove(self):
        i=self.selected_id()
        if not i: return QMessageBox.information(self,'ANTU POS','Hãy chọn một thiết bị.')
        if QMessageBox.question(self,'Xác nhận','Xóa thiết bị khỏi danh sách? Thiết bị phải quét QR lại.') == QMessageBox.Yes:
            if remove_device(i): self.refresh()

if __name__=='__main__':
    app=QApplication.instance() or QApplication(sys.argv)
    DeviceManager().exec()

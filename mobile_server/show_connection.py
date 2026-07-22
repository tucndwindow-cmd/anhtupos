import json
import sys
from datetime import datetime
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QLabel, QPushButton
import qrcode
from mobile_server.service import connection_info
from mobile_server.pairing import create_pair_code

info = connection_info()
code, expires_at = create_pair_code()
payload = json.dumps({
    'type': 'antu-pos-pairing',
    'version': 2,
    'host': info.base_url,
    'pairing_token': code,
    'expires_at': expires_at,
    'desktop_version': '3.1.6',
}, ensure_ascii=False)

app = QApplication.instance() or QApplication(sys.argv)
dlg = QDialog(); dlg.setWindowTitle('ANTU POS - Kết nối điện thoại'); dlg.resize(430, 590)
layout = QVBoxLayout(dlg); layout.setContentsMargins(24,20,24,20); layout.setSpacing(12)
title = QLabel('KẾT NỐI ĐIỆN THOẠI MỘT CHẠM'); title.setAlignment(Qt.AlignCenter)
title.setStyleSheet('font-size:19px;font-weight:800;color:#0F5CBD;padding:8px'); layout.addWidget(title)
subtitle=QLabel('Mở ANTU POS Mobile và quét mã QR bên dưới'); subtitle.setAlignment(Qt.AlignCenter); layout.addWidget(subtitle)
img = qrcode.make(payload).convert('RGB'); data = img.tobytes('raw','RGB')
qimg = QImage(data, img.width, img.height, img.width*3, QImage.Format_RGB888)
qr = QLabel(); qr.setAlignment(Qt.AlignCenter); qr.setPixmap(QPixmap.fromImage(qimg).scaled(330,330,Qt.KeepAspectRatio,Qt.SmoothTransformation)); layout.addWidget(qr)
countdown=QLabel(); countdown.setAlignment(Qt.AlignCenter); countdown.setStyleSheet('font-weight:700;color:#C56A00'); layout.addWidget(countdown)
info_label = QLabel(f'Máy chủ: {info.base_url}\nTrạng thái: {"Đang bật" if info.enabled else "Đang tắt"}\nDesktop: Module147 v3.1.6')
info_label.setAlignment(Qt.AlignCenter); info_label.setStyleSheet('font-size:14px;color:#334155;padding:8px'); layout.addWidget(info_label)
note = QLabel('Mã chỉ dùng một lần và tự hết hạn sau 5 phút.\nĐiện thoại và máy tính phải cùng mạng Wi-Fi.')
note.setWordWrap(True); note.setAlignment(Qt.AlignCenter); layout.addWidget(note)
btn=QPushButton('Đóng'); btn.clicked.connect(dlg.accept); btn.setMinimumHeight(44); layout.addWidget(btn)

def tick():
    import time
    left=max(0, expires_at-int(time.time()))
    countdown.setText(f'Mã QR còn hiệu lực: {left//60:02d}:{left%60:02d}')
    if left<=0:
        countdown.setText('Mã QR đã hết hạn - đóng cửa sổ và tạo mã mới')
        qr.setEnabled(False)

timer=QTimer(dlg); timer.timeout.connect(tick); timer.start(1000); tick(); dlg.exec()

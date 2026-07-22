from __future__ import annotations
import sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from services.print_service import build_receipt_image

def main():
    invoice={"invoice_number":"HD-137","created_at":"2026-07-21","customer_name":"Khách thử","payment_method":"Chuyển khoản","total_amount":123456,"paid_amount":123456}
    long_name="Sản phẩm đặc sản vùng miền tên rất dài cần xuống nhiều dòng " * 4
    items=[{"product_name":long_name+str(i),"quantity":1,"sale_unit":"Gói","unit_price":123456,"subtotal":123456} for i in range(120)]
    for paper,width in (("58mm",384),("80mm",576)):
        img=build_receipt_image(invoice,items,{"store_name":"TỔNG KHO ANH TÚ","receipt_paper_size":paper,"receipt_qr_data":"PAY|{invoice}|{amount}","receipt_qr_caption":"Quét mã thanh toán"})
        assert img.width==width
        assert img.height>10000, img.size
        out=Path(tempfile.gettempdir())/f"module137_{paper}.png"; img.save(out); assert out.stat().st_size>1000
    print("MODULE137_RECEIPT_DESIGNER_PASS")
if __name__=='__main__': main()

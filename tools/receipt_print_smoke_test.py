from __future__ import annotations
import tempfile, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from services.print_service import build_receipt_image

def main():
    invoice={"invoice_number":"TEST-84","created_at":"2026-07-10","customer_name":"Khách thử","payment_method":"Tiền mặt","original_amount":250000,"discount_amount":10000,"total_amount":240000,"paid_amount":300000,"change_amount":60000}
    items=[{"product_name":f"Sản phẩm kiểm thử tên rất dài số {i} để xác nhận tự xuống dòng", "quantity":2,"sale_unit":"Gói","unit_price":50000,"subtotal":100000} for i in range(80)]
    for paper, width in (("58mm",384),("80mm",576)):
        img=build_receipt_image(invoice,items,{"store_name":"TỔNG KHO ANH TÚ","receipt_paper_size":paper,"receipt_footer":"Cảm ơn quý khách!"})
        assert img.width==width and img.height>1600, (paper,img.size)
        out=Path(tempfile.gettempdir())/f"antu_receipt_{paper}.bmp"; img.save(out); assert out.exists()
    print("=== RECEIPT PRINT SMOKE TEST PASS ===")
if __name__=='__main__': main()

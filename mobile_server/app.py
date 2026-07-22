from __future__ import annotations

import time
import json
import threading
from pathlib import Path
from typing import Optional
from fastapi import FastAPI, Header, HTTPException, Depends, Request
from pydantic import BaseModel, Field
from services import sales_service, dashboard_service
from services.auth_service import login
from .security import load_config
from .pairing import consume_pair_code, validate_device_token
from core.paths import app_data_dir

CONFIG=load_config()
_IDEMPOTENCY_LOCK = threading.Lock()
_IDEMPOTENCY_FILE = Path(app_data_dir()) / 'mobile_checkout_results.json'

def _load_checkout_results() -> dict:
    try:
        data=json.loads(_IDEMPOTENCY_FILE.read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def _save_checkout_results(data: dict) -> None:
    _IDEMPOTENCY_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp=_IDEMPOTENCY_FILE.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    tmp.replace(_IDEMPOTENCY_FILE)
app=FastAPI(title='AN TU POS Mobile API', version='3.1.6', docs_url=None, redoc_url=None)


def require_token(request: Request, x_antu_token: str = Header(default='')):
    if not CONFIG.get('enabled', True):
        raise HTTPException(503, 'Kết nối điện thoại đang tắt')
    legacy = str(CONFIG.get('api_token', ''))
    allow_legacy = bool(CONFIG.get('allow_legacy_token', False))
    if allow_legacy and x_antu_token and x_antu_token == legacy:
        return {'legacy': True, 'name': 'Legacy device'}
    device = validate_device_token(x_antu_token, request.client.host if request.client else '')
    if not device:
        raise HTTPException(401, 'Thiết bị chưa được ghép nối hoặc đã bị thu hồi quyền truy cập')
    return device


class PairBody(BaseModel):
    code: str
    device_name: str = 'ANTU POS Android'
    device_id: str = ''
    platform: str = 'Android'
    app_version: str = ''

class LoginBody(BaseModel):
    username: str
    password: str

class CartLine(BaseModel):
    product_id: int
    quantity: float = Field(gt=0)
    sale_unit: str = ''
    stock_ratio: float = Field(default=1, gt=0)
    unit_price: Optional[float] = Field(default=None, ge=0)

class CheckoutBody(BaseModel):
    items: list[CartLine]
    discount_amount: float = Field(default=0, ge=0)
    payment_method: str = 'cash'
    paid_amount: Optional[float] = Field(default=None, ge=0)
    note: str = ''
    client_request_id: str = ''


def _revision() -> str:
    """Revision nhẹ để Mobile chỉ tải lại khi dữ liệu thay đổi."""
    try:
        from database import get_connection
        conn = get_connection()
        try:
            parts=[]
            for table in ('products','invoices','sale_items','customers','customer_debts'):
                try:
                    row=conn.execute(f'SELECT COUNT(*) AS c, COALESCE(MAX(id),0) AS m FROM {table}').fetchone()
                    parts.extend([str(row['c'] if hasattr(row,'keys') else row[0]), str(row['m'] if hasattr(row,'keys') else row[1])])
                except Exception:
                    parts.extend(['0','0'])
            return '-'.join(parts)
        finally:
            try:
                conn.close()
            except Exception:
                pass
    except Exception:
        return str(int(time.time() // 10))


@app.get('/health')
def health():
    return {'ok': True, 'name':'AN TU POS', 'api_version':'3.1.6', 'protocol':2, 'revision':_revision()}

@app.post('/api/v1/pair')
def pair(body: PairBody, request: Request):
    if not CONFIG.get('enabled', True):
        raise HTTPException(503, 'Kết nối điện thoại đang tắt')
    token, reason=consume_pair_code(
        body.code, body.device_name,
        device_id=body.device_id, platform=body.platform, app_version=body.app_version,
        remote_ip=request.client.host if request.client else '',
        max_devices=int(CONFIG.get('max_devices', 5)),
    )
    if not token:
        messages={
            'expired':'Mã QR đã hết hạn. Hãy tạo mã mới trên máy tính.',
            'rate_limited':'Quét sai quá nhiều lần. Hãy chờ 1 phút rồi thử lại.',
            'device_limit':'Đã đạt giới hạn thiết bị. Hãy mở Quản lý thiết bị trên Desktop để thu hồi thiết bị cũ.',
        }
        raise HTTPException(401 if reason != 'device_limit' else 409, messages.get(reason, 'Mã QR không hợp lệ hoặc đã được sử dụng.'))
    return {'ok': True, 'paired': True, 'name': 'AN TU POS', 'api_version': '3.1.6', 'protocol':3, 'device_token':token}

@app.get('/api/v1/sync/status')
def sync_status(device: dict=Depends(require_token)):
    return {'ok':True, 'revision':_revision(), 'server_time':int(time.time()), 'device': {'id':device.get('id',''), 'name':device.get('name','')}}

@app.get('/api/v1/device/me')
def device_me(device: dict=Depends(require_token)):
    return {'ok': True, 'device': device}


@app.post('/auth/login')
def auth_login(body: LoginBody, _: bool=Depends(require_token)):
    user=login(body.username, body.password)
    if not user:
        raise HTTPException(401, 'Sai tài khoản hoặc mật khẩu')
    return {'id':user.id,'username':user.username,'role':user.role,'role_label':user.role_label}

@app.get('/products')
def products(q: str='', limit: int=100, _: bool=Depends(require_token)):
    limit=max(1,min(limit,500))
    items=sales_service.search_products(q, limit)
    return {'items': items, 'count':len(items), 'revision':_revision()}

@app.get('/products/barcode/{code}')
def barcode(code: str, _: bool=Depends(require_token)):
    product=sales_service.find_product_by_barcode(code)
    if not product: raise HTTPException(404,'Không tìm thấy sản phẩm')
    return product

@app.get('/dashboard')
def dashboard(_: bool=Depends(require_token)):
    getter=getattr(dashboard_service,'get_dashboard_summary',None) or getattr(dashboard_service,'get_summary',None)
    result=getter() if getter else {'ok':True}
    if isinstance(result, dict): result['revision']=_revision()
    return result

@app.get('/invoices')
def invoices(q: str='', limit:int=50, _: bool=Depends(require_token)):
    from database import search_invoices
    return {'items':search_invoices(q)[:max(1,min(limit,200))], 'revision':_revision()}

@app.post('/checkout')
def checkout(body: CheckoutBody, _: bool=Depends(require_token)):
    request_id=body.client_request_id.strip()
    if request_id:
        with _IDEMPOTENCY_LOCK:
            previous=_load_checkout_results().get(request_id)
        if isinstance(previous, dict):
            return previous
    products={int(p['id']):p for p in sales_service.search_products('',5000)}
    cart=[]
    for line in body.items:
        p=products.get(line.product_id)
        if not p: raise HTTPException(404,f'Sản phẩm ID {line.product_id} không tồn tại hoặc đã ngừng bán')
        price=float(line.unit_price if line.unit_price is not None else p.get('selling_price',0) or 0)
        cart.append({'product_id':line.product_id,'product_name':p.get('name',''),'sku':p.get('sku',''),
          'quantity':line.quantity,'sale_unit':line.sale_unit or p.get('unit','cái'),'stock_ratio':line.stock_ratio,
          'unit_price':price,'cost_price':float(p.get('cost_price',0) or 0),'subtotal':line.quantity*price})
    original=sum(i['subtotal'] for i in cart); total=max(0,original-body.discount_amount)
    cost=sum(i['cost_price']*i['quantity']*i['stock_ratio'] for i in cart)
    paid=body.paid_amount if body.paid_amount is not None else total
    try:
        no, inv=sales_service.create_invoice(cart,total,cost,payment_method=body.payment_method,note=body.note,
          original_amount=original,discount_amount=body.discount_amount,paid_amount=paid,change_amount=max(0,paid-total))
        result={'ok':True,'invoice_number':no,'invoice':inv,'revision':_revision(),'client_request_id':request_id}
        if request_id:
            with _IDEMPOTENCY_LOCK:
                history=_load_checkout_results()
                history[request_id]=result
                if len(history)>1000:
                    history=dict(list(history.items())[-1000:])
                _save_checkout_results(history)
        return result
    except ValueError as e:
        raise HTTPException(400,str(e))

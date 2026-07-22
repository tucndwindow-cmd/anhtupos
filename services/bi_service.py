from __future__ import annotations

from datetime import datetime, timedelta
from database import get_connection


def _safe_float(value):
    try:
        return float(value or 0)
    except Exception:
        return 0.0


def _date_range(days=30):
    days = max(7, int(days or 30))
    end = datetime.now().date()
    start = end - timedelta(days=days - 1)
    return start.isoformat(), end.isoformat(), days


def executive_snapshot(days=30):
    start, end, days = _date_range(days)
    previous_end = datetime.fromisoformat(start).date() - timedelta(days=1)
    previous_start = previous_end - timedelta(days=days - 1)
    conn = get_connection()
    try:
        def period_metrics(date_from, date_to):
            row = conn.execute(
                """
                SELECT COUNT(*) AS orders,
                       COALESCE(SUM(total_amount-COALESCE(returned_amount,0)),0) AS revenue,
                       COALESCE(SUM(profit),0) AS profit,
                       COUNT(DISTINCT COALESCE(customer_id, customer_name)) AS customers
                FROM sales
                WHERE date(created_at) BETWEEN date(?) AND date(?)
                  AND lower(COALESCE(status,'completed')) NOT IN
                      ('cancelled','deleted','draft','held','pending')
                """,
                (str(date_from), str(date_to)),
            ).fetchone()
            orders = int(row['orders'] or 0)
            revenue = _safe_float(row['revenue'])
            profit = _safe_float(row['profit'])
            return {
                'orders': orders,
                'revenue': revenue,
                'profit': profit,
                'customers': int(row['customers'] or 0),
                'average_order': revenue / orders if orders else 0.0,
                'margin': profit * 100.0 / revenue if revenue else 0.0,
            }

        current = period_metrics(start, end)
        previous = period_metrics(previous_start.isoformat(), previous_end.isoformat())

        def delta(key):
            old = _safe_float(previous.get(key))
            new = _safe_float(current.get(key))
            if abs(old) < 1e-9:
                pct = 100.0 if new > 0 else 0.0
            else:
                pct = (new-old)*100.0/abs(old)
            return {'value': new, 'previous': old, 'percent': pct}

        inventory = conn.execute(
            """
            SELECT COALESCE(SUM(stock*cost_price),0) AS cost_value,
                   COALESCE(SUM(stock*selling_price),0) AS retail_value,
                   COALESCE(SUM(CASE WHEN stock<=min_stock THEN 1 ELSE 0 END),0) AS low_count
            FROM products WHERE COALESCE(is_active,1)=1
            """
        ).fetchone()
        debt = conn.execute(
            """
            SELECT COALESCE((SELECT SUM(remaining_amount) FROM customer_debts),0) AS receivable,
                   COALESCE((SELECT SUM(remaining_amount) FROM supplier_debts),0) AS payable
            """
        ).fetchone()
        return {
            'period': {'start':start,'end':end,'days':days},
            'current': current,
            'previous': previous,
            'changes': {k:delta(k) for k in ('revenue','profit','orders','customers','average_order','margin')},
            'inventory_cost': _safe_float(inventory['cost_value']),
            'inventory_retail': _safe_float(inventory['retail_value']),
            'low_stock_count': int(inventory['low_count'] or 0),
            'receivable': _safe_float(debt['receivable']),
            'payable': _safe_float(debt['payable']),
        }
    finally:
        conn.close()


def daily_trend(days=30):
    start, end, days = _date_range(days)
    conn=get_connection()
    try:
        rows = conn.execute(
            """
            SELECT date(created_at) AS day,
                   COUNT(*) AS orders,
                   COALESCE(SUM(total_amount-COALESCE(returned_amount,0)),0) AS revenue,
                   COALESCE(SUM(profit),0) AS profit
            FROM sales
            WHERE date(created_at) BETWEEN date(?) AND date(?)
              AND lower(COALESCE(status,'completed')) NOT IN
                  ('cancelled','deleted','draft','held','pending')
            GROUP BY date(created_at) ORDER BY day
            """,(start,end)).fetchall()
        values={str(r['day']):dict(r) for r in rows}
        result=[]
        cursor=datetime.fromisoformat(start).date()
        for _ in range(days):
            key=cursor.isoformat(); row=values.get(key,{})
            result.append({'date':key,'label':cursor.strftime('%d/%m'),'orders':int(row.get('orders',0) or 0),'revenue':_safe_float(row.get('revenue')),'profit':_safe_float(row.get('profit'))})
            cursor += timedelta(days=1)
        return result
    finally: conn.close()


def product_abc(days=90):
    start,end,_=_date_range(days)
    conn=get_connection()
    try:
        rows=[dict(r) for r in conn.execute(
            """
            SELECT COALESCE(si.product_name,'Sản phẩm') AS product_name,
                   COALESCE(si.sku,'') AS sku,
                   COALESCE(SUM(si.quantity),0) AS quantity,
                   COALESCE(SUM(si.subtotal),0) AS revenue,
                   COALESCE(SUM(si.subtotal-si.quantity*si.cost_price),0) AS profit
            FROM sale_items si JOIN sales s ON s.id=si.sale_id
            WHERE date(s.created_at) BETWEEN date(?) AND date(?)
              AND lower(COALESCE(s.status,'completed')) NOT IN
                  ('cancelled','deleted','draft','held','pending')
            GROUP BY si.product_id,si.product_name,si.sku ORDER BY revenue DESC
            """,(start,end)).fetchall()]
        total=sum(_safe_float(r['revenue']) for r in rows); cumulative=0.0
        for row in rows:
            cumulative += _safe_float(row['revenue'])
            ratio=cumulative*100.0/total if total else 0.0
            row['share_percent']=_safe_float(row['revenue'])*100.0/total if total else 0.0
            row['cumulative_percent']=ratio
            row['abc_class']='A' if ratio<=80 else 'B' if ratio<=95 else 'C'
        return rows
    finally: conn.close()


def customer_segments(days=365):
    start,end,_=_date_range(days)
    conn=get_connection()
    try:
        rows=[dict(r) for r in conn.execute(
            """
            SELECT COALESCE(c.customer_code,'') AS customer_code,
                   COALESCE(c.name,s.customer_name,'Khách lẻ') AS customer_name,
                   COUNT(s.id) AS frequency,
                   MAX(s.created_at) AS last_purchase,
                   COALESCE(SUM(s.total_amount-COALESCE(s.returned_amount,0)),0) AS monetary,
                   COALESCE(SUM(s.profit),0) AS profit
            FROM sales s LEFT JOIN customers c ON c.id=s.customer_id
            WHERE date(s.created_at) BETWEEN date(?) AND date(?)
              AND lower(COALESCE(s.status,'completed')) NOT IN
                  ('cancelled','deleted','draft','held','pending')
            GROUP BY COALESCE(c.id,s.customer_name)
            ORDER BY monetary DESC
            """,(start,end)).fetchall()]
        today=datetime.now().date()
        for row in rows:
            try: recency=(today-datetime.fromisoformat(str(row['last_purchase'])[:10]).date()).days
            except Exception: recency=9999
            freq=int(row['frequency'] or 0); money=_safe_float(row['monetary'])
            if recency<=30 and freq>=5 and money>=20_000_000: segment='VIP trung thành'
            elif recency<=45 and freq>=3: segment='Khách trung thành'
            elif recency<=30: segment='Khách mới/đang hoạt động'
            elif recency<=90: segment='Có nguy cơ rời bỏ'
            else: segment='Ngủ quên'
            row['recency_days']=recency; row['segment']=segment
        return rows
    finally: conn.close()


def business_forecast(days_history=90, days_forecast=14):
    trend=daily_trend(days_history)
    values=[_safe_float(r['revenue']) for r in trend]
    if not values: return []
    window=min(14,len(values)); average=sum(values[-window:])/window
    weighted=sum((i+1)*v for i,v in enumerate(values[-window:])) / sum(range(1,window+1))
    base=(average+weighted)/2.0
    forecast=[]; start=datetime.now().date()+timedelta(days=1)
    for i in range(max(1,int(days_forecast))):
        day=start+timedelta(days=i)
        factor=1.08 if day.weekday()>=5 else 1.0
        forecast.append({'date':day.isoformat(),'label':day.strftime('%d/%m'),'forecast_revenue':base*factor})
    return forecast


def risk_alerts(days=30):
    snapshot=executive_snapshot(days)
    alerts=[]
    ch=snapshot['changes']
    if ch['revenue']['percent'] < -10: alerts.append({'level':'danger','title':'Doanh thu giảm','detail':f"Giảm {abs(ch['revenue']['percent']):.1f}% so với kỳ trước"})
    if ch['profit']['percent'] < -10: alerts.append({'level':'danger','title':'Lợi nhuận giảm','detail':f"Giảm {abs(ch['profit']['percent']):.1f}% so với kỳ trước"})
    if snapshot['current']['margin'] < 10 and snapshot['current']['revenue']>0: alerts.append({'level':'warning','title':'Biên lợi nhuận thấp','detail':f"Chỉ còn {snapshot['current']['margin']:.1f}%"})
    if snapshot['low_stock_count']>0: alerts.append({'level':'warning','title':'Tồn kho cần chú ý','detail':f"{snapshot['low_stock_count']} sản phẩm sắp hết/hết"})
    if snapshot['receivable']>0: alerts.append({'level':'info','title':'Công nợ phải thu','detail':f"Đang còn {snapshot['receivable']:,.0f} đ"})
    if not alerts: alerts.append({'level':'good','title':'Hoạt động ổn định','detail':'Chưa phát hiện chỉ số bất thường nổi bật'})
    return alerts

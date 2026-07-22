import socket
import uvicorn
from mobile_server.security import load_config
from mobile_server.pairing import create_pair_code

def local_ip():
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try: s.connect(('8.8.8.8',80)); return s.getsockname()[0]
    except Exception: return '127.0.0.1'
    finally: s.close()

if __name__=='__main__':
    c=load_config()
    print('='*62)
    print('AN TU POS - KET NOI DIEN THOAI')
    print(f"Dia chi: http://{local_ip()}:{c['port']}")
    pair_code, expires_at = create_pair_code()
    print(f"Ma ghep noi mot lan: {pair_code}")
    print('Ma co hieu luc 5 phut. Khong dung api_token cu de ghep noi.')
    print('Chi chia se ma nay cho thiet bi tin cay trong cung Wi-Fi.')
    print('='*62)
    uvicorn.run('mobile_server.app:app',host=c['host'],port=int(c['port']),reload=False)

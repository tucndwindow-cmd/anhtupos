import socket
import uvicorn
from mobile_server.security import load_config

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
    print(f"Ma ket noi: {c['api_token']}")
    print('Chi chia se ma nay cho thiet bi tin cay trong cung Wi-Fi.')
    print('='*62)
    uvicorn.run('mobile_server.app:app',host=c['host'],port=int(c['port']),reload=False)

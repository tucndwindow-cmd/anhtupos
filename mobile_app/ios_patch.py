from pathlib import Path
import plistlib

plist_path = Path('ios/Runner/Info.plist')
if not plist_path.exists():
    raise SystemExit('[LOI] Khong tim thay ios/Runner/Info.plist. Hay chay flutter create . --platforms=ios')

with plist_path.open('rb') as f:
    data = plistlib.load(f)

data['CFBundleDisplayName'] = 'AN TU POS'
data['NSCameraUsageDescription'] = 'AN TU POS cần sử dụng camera để quét mã vạch sản phẩm.'
data['NSLocalNetworkUsageDescription'] = 'AN TU POS cần truy cập mạng Wi-Fi nội bộ để kết nối với máy tính bán hàng.'
data['NSBonjourServices'] = ['_http._tcp', '_antu-pos._tcp']
# LAN server currently uses HTTP. Restrict exception to local networking instead of allowing arbitrary web traffic.
data['NSAppTransportSecurity'] = {
    'NSAllowsLocalNetworking': True,
    'NSAllowsArbitraryLoads': False,
}

with plist_path.open('wb') as f:
    plistlib.dump(data, f, sort_keys=False)
print('[OK] Da cap nhat Info.plist cho iPhone.')

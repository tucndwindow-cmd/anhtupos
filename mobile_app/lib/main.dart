import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:intl/intl.dart';
import 'package:mobile_scanner/mobile_scanner.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() => runApp(const AntuMobile());

const appVersion = '3.1.6-mobile.60';
const brand = Color(0xFF0F5CBD);
const navy = Color(0xFF0B1F3A);
const canvas = Color(0xFFF3F6FB);
final money = NumberFormat.currency(locale: 'vi_VN', symbol: '₫', decimalDigits: 0);

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});
  final String message;
  final int? statusCode;
  @override
  String toString() => message;
}

class ApiClient {
  ApiClient(this.host, this.token);
  final String host;
  final String token;

  Map<String, String> get headers => {
        if (token.trim().isNotEmpty) 'X-ANTU-Token': token.trim(),
        'Content-Type': 'application/json; charset=utf-8',
      };

  Uri uri(String path, [Map<String, String>? query]) {
    var base = host.trim();
    if (base.isEmpty) throw const ApiException('Chưa có địa chỉ máy tính.');
    if (!base.startsWith('http://') && !base.startsWith('https://')) base = 'http://$base';
    base = base.replaceAll(RegExp(r'/+$'), '');
    try {
      return Uri.parse('$base$path').replace(queryParameters: query);
    } on FormatException {
      throw const ApiException('Địa chỉ máy tính không hợp lệ.');
    }
  }

  dynamic decode(http.Response response) {
    final body = response.bodyBytes.isEmpty ? '{}' : utf8.decode(response.bodyBytes);
    dynamic data;
    try {
      data = jsonDecode(body);
    } catch (_) {
      throw ApiException('Máy tính trả về dữ liệu không hợp lệ.', statusCode: response.statusCode);
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final detail = data is Map ? data['detail'] : null;
      throw ApiException(detail?.toString() ?? 'Lỗi máy chủ ${response.statusCode}', statusCode: response.statusCode);
    }
    return data;
  }

  Future<dynamic> get(String path, [Map<String, String>? query, Duration timeout = const Duration(seconds: 12)]) async {
    Object? lastError;
    for (var attempt = 0; attempt < 3; attempt++) {
      try {
        return decode(await http.get(uri(path, query), headers: headers).timeout(timeout));
      } on TimeoutException catch (e) {
        lastError = e;
      } on http.ClientException catch (e) {
        lastError = e;
      }
      if (attempt < 2) await Future.delayed(Duration(milliseconds: 350 * (attempt + 1)));
    }
    if (lastError is http.ClientException) {
      throw ApiException('Không thể truy cập máy tính: ${lastError.message}');
    }
    throw const ApiException('Không nhận được phản hồi. Kiểm tra Wi-Fi và ANTU POS trên máy tính.');
  }

  Future<dynamic> post(String path, Map<String, dynamic> body) async {
    Object? lastError;
    // POST checkout an toàn để thử lại vì Desktop dùng client_request_id chống tạo trùng hóa đơn.
    for (var attempt = 0; attempt < 2; attempt++) {
      try {
        return decode(await http.post(uri(path), headers: headers, body: jsonEncode(body)).timeout(const Duration(seconds: 20)));
      } on TimeoutException catch (e) {
        lastError = e;
      } on http.ClientException catch (e) {
        lastError = e;
      }
      if (attempt == 0) await Future.delayed(const Duration(milliseconds: 500));
    }
    if (lastError is http.ClientException) {
      throw ApiException('Không thể truy cập máy tính: ${lastError.message}');
    }
    throw const ApiException('Máy tính phản hồi quá chậm. Đơn hàng được giữ trong hàng đợi ngoại tuyến.');
  }
}


class OfflineStore {
  static const _productsKey = 'offline_products_v1';
  static const _dashboardKey = 'offline_dashboard_v1';
  static const _invoicesKey = 'offline_invoices_v1';
  static const _queueKey = 'offline_checkout_queue_v1';

  Future<void> saveProducts(List<Map<String, dynamic>> items) => _save(_productsKey, items);
  Future<void> saveDashboard(Map<String, dynamic> data) => _save(_dashboardKey, data);
  Future<void> saveInvoices(List<Map<String, dynamic>> items) => _save(_invoicesKey, items);

  Future<List<Map<String, dynamic>>> loadProducts() async => _loadList(_productsKey);
  Future<List<Map<String, dynamic>>> loadInvoices() async => _loadList(_invoicesKey);
  Future<Map<String, dynamic>?> loadDashboard() async {
    final value = await _load(_dashboardKey);
    return value is Map ? Map<String, dynamic>.from(value) : null;
  }

  Future<void> enqueueCheckout(Map<String, dynamic> body) async {
    final queue = await pendingCheckouts();
    queue.add(body);
    await _save(_queueKey, queue);
  }

  Future<List<Map<String, dynamic>>> pendingCheckouts() async => _loadList(_queueKey);
  Future<int> pendingCount() async => (await pendingCheckouts()).length;

  Future<int> flush(ApiClient api) async {
    final queue = await pendingCheckouts();
    if (queue.isEmpty) return 0;
    final remaining = <Map<String, dynamic>>[];
    var sent = 0;
    for (var i = 0; i < queue.length; i++) {
      final order = queue[i];
      try {
        await api.post('/checkout', order);
        sent += 1;
      } on ApiException catch (e) {
        // Lỗi nghiệp vụ 4xx không nên lặp vô hạn; giữ lại để người dùng xử lý.
        remaining.add(order..['last_error'] = e.message);
        remaining.addAll(queue.skip(i + 1));
        break;
      } catch (_) {
        remaining.add(order);
        remaining.addAll(queue.skip(i + 1));
        break;
      }
    }
    await _save(_queueKey, remaining);
    return sent;
  }

  Future<void> _save(String key, dynamic value) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(key, jsonEncode(value));
  }

  Future<dynamic> _load(String key) async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(key);
    if (raw == null || raw.isEmpty) return null;
    try { return jsonDecode(raw); } catch (_) { return null; }
  }

  Future<List<Map<String, dynamic>>> _loadList(String key) async {
    final value = await _load(key);
    if (value is! List) return [];
    return value.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
  }
}

final offlineStore = OfflineStore();

class ConnectionMonitor extends ChangeNotifier {
  ConnectionMonitor(this.api);
  final ApiClient api;
  Timer? _timer;
  bool online = true;
  bool reconnecting = false;
  String revision = '';
  DateTime? lastSync;
  int pendingOrders = 0;

  void start() {
    _timer?.cancel();
    _timer = Timer.periodic(const Duration(seconds: 5), (_) => check());
    check();
  }

  Future<void> check() async {
    if (reconnecting) return;
    reconnecting = true;
    try {
      final data = Map<String, dynamic>.from(await api.get('/api/v1/sync/status', null, const Duration(seconds: 4)));
      final next = '${data['revision'] ?? ''}';
      final changed = next.isNotEmpty && next != revision;
      online = true;
      await offlineStore.flush(api);
      pendingOrders = await offlineStore.pendingCount();
      revision = next;
      lastSync = DateTime.now();
      reconnecting = false;
      notifyListeners();
      if (changed) syncEvents.add(next);
    } catch (_) {
      online = false;
      pendingOrders = await offlineStore.pendingCount();
      reconnecting = false;
      notifyListeners();
    }
  }

  void disposeMonitor() { _timer?.cancel(); }
  static final StreamController<String> syncEvents = StreamController<String>.broadcast();
}

class AntuMobile extends StatelessWidget {
  const AntuMobile({super.key});
  @override
  Widget build(BuildContext context) {
    final scheme = ColorScheme.fromSeed(seedColor: brand, brightness: Brightness.light);
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'ANTU POS Mobile',
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: scheme,
        scaffoldBackgroundColor: canvas,
        fontFamily: 'Roboto',
        appBarTheme: const AppBarTheme(backgroundColor: Colors.white, foregroundColor: navy, elevation: 0, centerTitle: false),
        cardTheme: CardThemeData(color: Colors.white, elevation: 0, margin: EdgeInsets.zero, shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18), side: const BorderSide(color: Color(0xFFE4EAF2)))),
        inputDecorationTheme: InputDecorationTheme(filled: true, fillColor: Colors.white, border: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: Color(0xFFD8E0EA))), enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(14), borderSide: const BorderSide(color: Color(0xFFD8E0EA))), contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15)),
        navigationBarTheme: const NavigationBarThemeData(backgroundColor: Colors.white, indicatorColor: Color(0xFFDCEBFF), height: 72),
      ),
      home: const BootstrapPage(),
    );
  }
}

class BootstrapPage extends StatefulWidget {
  const BootstrapPage({super.key});
  @override
  State<BootstrapPage> createState() => _BootstrapPageState();
}

class _BootstrapPageState extends State<BootstrapPage> {
  @override
  void initState() { super.initState(); _open(); }
  Future<void> _open() async {
    final prefs = await SharedPreferences.getInstance();
    final host = prefs.getString('host') ?? '';
    final token = prefs.getString('token') ?? '';
    if (!mounted) return;
    Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => host.isEmpty || token.isEmpty ? const ConnectPage() : LoginPage(ApiClient(host, token))));
  }
  @override
  Widget build(BuildContext context) => const Scaffold(body: Center(child: CircularProgressIndicator()));
}

class ConnectPage extends StatefulWidget {
  const ConnectPage({super.key});
  @override
  State<ConnectPage> createState() => _ConnectPageState();
}

class _ConnectPageState extends State<ConnectPage> {
  final host = TextEditingController();
  final token = TextEditingController();
  bool busy = false;
  String message = '';

  Future<void> scanQr() async {
    final value = await Navigator.push<String>(context, MaterialPageRoute(builder: (_) => const ScannerPage(title: 'Quét QR kết nối máy tính')));
    if (value == null || value.isEmpty) return;
    try {
      final decoded = jsonDecode(value);
      if (decoded is! Map || decoded['type'] != 'antu-pos-pairing') throw const FormatException();
      host.text = '${decoded['host'] ?? ''}';
      token.text = '${decoded['token'] ?? decoded['pairing_token'] ?? ''}';
      await connect();
    } catch (_) {
      setState(() => message = 'Mã QR không phải mã kết nối ANTU POS.');
    }
  }

  Future<void> connect() async {
    FocusScope.of(context).unfocus();
    setState(() { busy = true; message = 'Đang tìm máy tính...'; });
    try {
      final normalizedHost = host.text.trim().replaceAll(RegExp(r'/+$'), '');
      final connectionToken = token.text.trim();
      if (normalizedHost.isEmpty || connectionToken.isEmpty) throw const ApiException('Hãy nhập địa chỉ dạng http://IP:8765 và mã ghép nối một lần đang còn hạn.');
      final publicApi = ApiClient(normalizedHost, '');
      final health = Map<String, dynamic>.from(
        await publicApi.get('/health', null, const Duration(seconds: 8)),
      );
      if (health['ok'] != true) {
        throw const ApiException('Máy tính có phản hồi nhưng Mobile Server chưa sẵn sàng.');
      }
      final protocol = int.tryParse('${health['protocol'] ?? 0}') ?? 0;
      if (protocol < 2) {
        throw ApiException('Mobile Server quá cũ (protocol $protocol). Hãy chạy server của Module160.');
      }
      if (mounted) {
        setState(() => message = 'Đã tìm thấy ${health['name'] ?? 'ANTU POS'} • protocol $protocol. Đang ghép nối...');
      }
      final prefs = await SharedPreferences.getInstance();
      var deviceId = prefs.getString('device_id') ?? '';
      if (deviceId.isEmpty) {
        deviceId = '${DateTime.now().microsecondsSinceEpoch}-${Random.secure().nextInt(1 << 31)}';
        await prefs.setString('device_id', deviceId);
      }
      final pairResult = Map<String, dynamic>.from(await publicApi.post('/api/v1/pair', {
        'code': connectionToken,
        'device_name': 'ANTU POS Android',
        'device_id': deviceId,
        'platform': 'Android',
        'app_version': appVersion,
      }));
      final deviceToken = '${pairResult['device_token'] ?? connectionToken}';
      await prefs.setString('host', normalizedHost);
      await prefs.setString('token', deviceToken);
      if (!mounted) return;
      Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => LoginPage(ApiClient(normalizedHost, deviceToken))));
    } catch (e) {
      if (mounted) {
        final text = '$e';
        final lower = text.toLowerCase();
        String friendly = text;
        if (lower.contains('cleartext')) {
          friendly = 'Android đang chặn kết nối HTTP nội bộ. Hãy build lại Module160 để bật LAN HTTP.';
        } else if (lower.contains('failed host lookup')) {
          friendly = 'Không tìm thấy địa chỉ máy tính. Chỉ nhập IP nội bộ, ví dụ http://192.168.1.10:8765.';
        } else if (lower.contains('connection refused')) {
          friendly = 'Đã tới đúng máy tính nhưng cổng 8765 chưa mở. Hãy chạy START_MOBILE_SERVER.bat.';
        } else if (lower.contains('timed out') || lower.contains('timeout') || lower.contains('network is unreachable')) {
          friendly = 'Điện thoại không tới được máy tính. Kiểm tra cùng Wi-Fi, tắt VPN/4G và mở Windows Firewall cổng 8765.';
        }
        setState(() => message = friendly);
      }
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(child: ListView(padding: const EdgeInsets.all(22), children: [
      const SizedBox(height: 24),
      Container(width: 82, height: 82, decoration: BoxDecoration(color: brand, borderRadius: BorderRadius.circular(24)), child: const Icon(Icons.point_of_sale_rounded, color: Colors.white, size: 44)),
      const SizedBox(height: 22),
      Text('Kết nối ANTU POS', style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800, color: navy)),
      const SizedBox(height: 8),
      const Text('Quét mã QR trên phần mềm máy tính để kết nối tự động. Không cần nhập IP hay cổng.', style: TextStyle(color: Color(0xFF5E6B7A), height: 1.5)),
      const SizedBox(height: 28),
      SizedBox(height: 56, child: FilledButton.icon(onPressed: busy ? null : scanQr, icon: const Icon(Icons.qr_code_scanner_rounded), label: const Text('QUÉT QR KẾT NỐI', style: TextStyle(fontWeight: FontWeight.w700)))),
      const Padding(padding: EdgeInsets.symmetric(vertical: 22), child: Row(children: [Expanded(child: Divider()), Padding(padding: EdgeInsets.symmetric(horizontal: 12), child: Text('hoặc nhập thủ công', style: TextStyle(color: Colors.grey))), Expanded(child: Divider())])),
      TextField(controller: host, keyboardType: TextInputType.url, decoration: const InputDecoration(labelText: 'Địa chỉ máy tính', hintText: 'http://192.168.1.10:8765', prefixIcon: Icon(Icons.computer))),
      const SizedBox(height: 12),
      TextField(controller: token, obscureText: true, decoration: const InputDecoration(labelText: 'Mã kết nối', prefixIcon: Icon(Icons.key_rounded))),
      const SizedBox(height: 16),
      OutlinedButton.icon(onPressed: busy ? null : connect, icon: const Icon(Icons.wifi_rounded), label: Text(busy ? 'ĐANG KẾT NỐI...' : 'KẾT NỐI THỦ CÔNG')),
      if (message.isNotEmpty) Container(margin: const EdgeInsets.only(top: 18), padding: const EdgeInsets.all(14), decoration: BoxDecoration(color: const Color(0xFFFFF4E5), borderRadius: BorderRadius.circular(14)), child: Text(message, style: const TextStyle(color: Color(0xFF7A4B00)))),
      const SizedBox(height: 20),
      const Text('ANTU POS Mobile • Đồng bộ với Desktop v3.1.6', textAlign: TextAlign.center, style: TextStyle(color: Colors.grey, fontSize: 12)),
    ])),
  );
}

class LoginPage extends StatefulWidget {
  const LoginPage(this.api, {super.key});
  final ApiClient api;
  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final username = TextEditingController(text: 'admin');
  final password = TextEditingController();
  bool busy = false, obscure = true;
  String message = '';

  Future<void> submit() async {
    setState(() { busy = true; message = ''; });
    try {
      final user = Map<String, dynamic>.from(await widget.api.post('/auth/login', {'username': username.text.trim(), 'password': password.text}));
      if (!mounted) return;
      Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => HomePage(widget.api, user)));
    } catch (e) { if (mounted) { final text='$e'; setState(() => message = text.contains('Failed host lookup') || text.contains('Connection refused') || text.contains('timed out') ? 'Không truy cập được máy tính. Hãy kiểm tra Mobile Server, cùng Wi-Fi, IP:8765 và Windows Firewall. Chi tiết: $text' : text); } }
    finally { if (mounted) setState(() => busy = false); }
  }

  Future<void> changeServer() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('host'); await prefs.remove('token');
    if (!mounted) return;
    Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => const ConnectPage()));
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    body: SafeArea(child: ListView(padding: const EdgeInsets.all(24), children: [
      Align(alignment: Alignment.topRight, child: IconButton.filledTonal(onPressed: changeServer, icon: const Icon(Icons.settings_ethernet_rounded), tooltip: 'Đổi máy tính')),
      const SizedBox(height: 22),
      Container(width: 76, height: 76, decoration: BoxDecoration(color: brand, borderRadius: BorderRadius.circular(22)), child: const Icon(Icons.storefront_rounded, color: Colors.white, size: 42)),
      const SizedBox(height: 22),
      Text('Chào mừng trở lại', style: Theme.of(context).textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800, color: navy)),
      const SizedBox(height: 8),
      const Text('Đăng nhập bằng tài khoản nhân viên trên ANTU POS Desktop.', style: TextStyle(color: Color(0xFF617083))),
      const SizedBox(height: 30),
      TextField(controller: username, textInputAction: TextInputAction.next, decoration: const InputDecoration(labelText: 'Tên đăng nhập', prefixIcon: Icon(Icons.person_outline_rounded))),
      const SizedBox(height: 14),
      TextField(controller: password, obscureText: obscure, onSubmitted: (_) => submit(), decoration: InputDecoration(labelText: 'Mật khẩu', prefixIcon: const Icon(Icons.lock_outline_rounded), suffixIcon: IconButton(onPressed: () => setState(() => obscure = !obscure), icon: Icon(obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined)))),
      const SizedBox(height: 20),
      SizedBox(height: 54, child: FilledButton(onPressed: busy ? null : submit, child: Text(busy ? 'ĐANG ĐĂNG NHẬP...' : 'ĐĂNG NHẬP', style: const TextStyle(fontWeight: FontWeight.w700)))),
      if (message.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 16), child: Text(message, style: TextStyle(color: Theme.of(context).colorScheme.error))),
    ])),
  );
}

class CartItem {
  CartItem(this.product, {this.quantity = 1});
  final Map<String, dynamic> product;
  double quantity;
  double get price => double.tryParse('${product['selling_price'] ?? 0}') ?? 0;
  double get subtotal => price * quantity;
}

class HomePage extends StatefulWidget {
  const HomePage(this.api, this.user, {super.key});
  final ApiClient api;
  final Map<String, dynamic> user;
  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  int index = 0;
  final Map<int, CartItem> cart = {};
  late final ConnectionMonitor monitor;

  @override
  void initState() { super.initState(); monitor = ConnectionMonitor(widget.api)..start(); }
  @override
  void dispose() { monitor.disposeMonitor(); monitor.dispose(); super.dispose(); }

  void addProduct(Map<String, dynamic> product) {
    final id = int.parse('${product['id']}');
    setState(() => cart.update(id, (item) { item.quantity += 1; return item; }, ifAbsent: () => CartItem(product)));
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(duration: const Duration(milliseconds: 700), behavior: SnackBarBehavior.floating, content: Text('Đã thêm ${product['name']}')));
  }

  @override
  Widget build(BuildContext context) {
    final pages = [DashboardTab(widget.api, () => setState(() => index = 1)), ProductsTab(widget.api, addProduct), CartTab(widget.api, cart, () => setState(() {})), InvoicesTab(widget.api), SettingsTab(widget.api, widget.user)];
    final titles = ['Tổng quan', 'Bán hàng', 'Giỏ hàng', 'Hóa đơn', 'Cài đặt'];
    final count = cart.values.fold<double>(0, (s, i) => s + i.quantity);
    return Scaffold(
      appBar: AppBar(title: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [Text(titles[index], style: const TextStyle(fontWeight: FontWeight.w800)), Text('ANTU POS Desktop v3.1.6', style: Theme.of(context).textTheme.bodySmall?.copyWith(color: Colors.grey))]), actions: [AnimatedBuilder(animation: monitor, builder: (_,__) => Padding(padding: const EdgeInsets.only(right: 8), child: Chip(avatar: Icon(Icons.circle,size:10,color:monitor.online?const Color(0xFF20A464):Colors.orange),label:Text(monitor.online?(monitor.pendingOrders>0?'Chờ đồng bộ ${monitor.pendingOrders}':'Đã kết nối'):'Ngoại tuyến ${monitor.pendingOrders>0?'• ${monitor.pendingOrders} đơn':''}',style:const TextStyle(fontSize:11))))), Padding(padding: const EdgeInsets.only(right: 14), child: CircleAvatar(backgroundColor: const Color(0xFFE5F0FF), child: Text('${widget.user['username'] ?? 'A'}'.substring(0,1).toUpperCase(), style: const TextStyle(fontWeight: FontWeight.bold, color: brand))))]),
      body: IndexedStack(index: index, children: pages),
      bottomNavigationBar: NavigationBar(selectedIndex: index, onDestinationSelected: (v) => setState(() => index = v), destinations: [
        const NavigationDestination(icon: Icon(Icons.dashboard_outlined), selectedIcon: Icon(Icons.dashboard_rounded), label: 'Tổng quan'),
        const NavigationDestination(icon: Icon(Icons.point_of_sale_outlined), selectedIcon: Icon(Icons.point_of_sale_rounded), label: 'Bán hàng'),
        NavigationDestination(icon: Badge(isLabelVisible: count > 0, label: Text(count.toStringAsFixed(0)), child: const Icon(Icons.shopping_cart_outlined)), selectedIcon: const Icon(Icons.shopping_cart_rounded), label: 'Giỏ hàng'),
        const NavigationDestination(icon: Icon(Icons.receipt_long_outlined), selectedIcon: Icon(Icons.receipt_long_rounded), label: 'Hóa đơn'),
        const NavigationDestination(icon: Icon(Icons.more_horiz), selectedIcon: Icon(Icons.settings_rounded), label: 'Thêm'),
      ]),
    );
  }
}

class DashboardTab extends StatefulWidget {
  const DashboardTab(this.api, this.openSales, {super.key});
  final ApiClient api;
  final VoidCallback openSales;
  @override
  State<DashboardTab> createState() => _DashboardTabState();
}

class _DashboardTabState extends State<DashboardTab> {
  Map<String, dynamic>? data;
  String error = '';
  StreamSubscription<String>? syncSub;
  @override void initState() { super.initState(); load(); syncSub=ConnectionMonitor.syncEvents.stream.listen((_)=>load()); }
  @override void dispose(){syncSub?.cancel();super.dispose();}
  Future<void> load() async { try { final v = Map<String, dynamic>.from(await widget.api.get('/dashboard')); await offlineStore.saveDashboard(v); if (mounted) setState(() { data=v; error=''; }); } catch(e) { final cached=await offlineStore.loadDashboard(); if(mounted) setState(() { if(cached!=null)data=cached; error=cached==null?'$e':'Đang hiển thị dữ liệu gần nhất trên điện thoại'; }); } }
  dynamic pick(List<String> keys, [dynamic fallback = 0]) {
    for (final k in keys) {
      if (data?.containsKey(k) == true) {
        return data![k];
      }
    }
    return fallback;
  }
  @override
  Widget build(BuildContext context) {
    if (data == null && error.isEmpty) return const Center(child: CircularProgressIndicator());
    final revenue = num.tryParse('${pick(['today_revenue','revenue_today','revenue'])}') ?? 0;
    final profit = num.tryParse('${pick(['today_profit','profit_today','profit'])}') ?? 0;
    final invoices = pick(['today_invoice_count','invoice_count_today','invoice_count','orders_today']);
    final lowStock = pick(['low_stock_count','low_stock']);
    return RefreshIndicator(onRefresh: load, child: ListView(padding: const EdgeInsets.fromLTRB(16, 12, 16, 24), children: [
      Container(padding: const EdgeInsets.all(20), decoration: BoxDecoration(gradient: const LinearGradient(colors: [Color(0xFF0F5CBD), Color(0xFF3386E8)]), borderRadius: BorderRadius.circular(22)), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [const Text('DOANH THU HÔM NAY', style: TextStyle(color: Colors.white70, fontWeight: FontWeight.w700, letterSpacing: .7)), const SizedBox(height: 8), Text(money.format(revenue), style: const TextStyle(color: Colors.white, fontSize: 30, fontWeight: FontWeight.w900)), const SizedBox(height: 18), FilledButton.icon(style: FilledButton.styleFrom(backgroundColor: Colors.white, foregroundColor: brand), onPressed: widget.openSales, icon: const Icon(Icons.add_shopping_cart_rounded), label: const Text('TẠO ĐƠN MỚI'))])),
      if (error.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 12), child: Text(error, style: TextStyle(color: Theme.of(context).colorScheme.error))),
      const SizedBox(height: 14),
      GridView.count(crossAxisCount: 2, shrinkWrap: true, physics: const NeverScrollableScrollPhysics(), mainAxisSpacing: 12, crossAxisSpacing: 12, childAspectRatio: 1.25, children: [
        MetricCard('Lợi nhuận', money.format(profit), Icons.trending_up_rounded, const Color(0xFFE8F7EF), const Color(0xFF168554)),
        MetricCard('Hóa đơn', '$invoices', Icons.receipt_long_rounded, const Color(0xFFFFF3E4), const Color(0xFFCC7100)),
        MetricCard('Sắp hết hàng', '$lowStock', Icons.inventory_2_rounded, const Color(0xFFFFEDEE), const Color(0xFFC93A45)),
        const MetricCard('Kết nối', 'Ổn định', Icons.cloud_done_rounded, Color(0xFFE9F2FF), brand),
      ]),
      const SizedBox(height: 18),
      const SectionTitle('Truy cập nhanh'),
      const SizedBox(height: 10),
      Card(child: Column(children: [QuickRow(Icons.qr_code_scanner_rounded, 'Quét mã bán hàng', 'Dùng camera tìm sản phẩm nhanh', widget.openSales), const Divider(height:1), QuickRow(Icons.receipt_long_rounded, 'Theo dõi hóa đơn', 'Kiểm tra giao dịch gần nhất', (){}), const Divider(height:1), QuickRow(Icons.sync_rounded, 'Đồng bộ dữ liệu', 'Dữ liệu lấy trực tiếp từ máy tính', load)])),
    ]));
  }
}

class MetricCard extends StatelessWidget {
  const MetricCard(this.title,this.value,this.icon,this.bg,this.fg,{super.key});
  final String title,value; final IconData icon; final Color bg,fg;
  @override Widget build(BuildContext context)=>Card(child:Padding(padding:const EdgeInsets.all(15),child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[Container(padding:const EdgeInsets.all(9),decoration:BoxDecoration(color:bg,borderRadius:BorderRadius.circular(12)),child:Icon(icon,color:fg)),const Spacer(),Text(value,maxLines:1,overflow:TextOverflow.ellipsis,style:const TextStyle(fontSize:18,fontWeight:FontWeight.w800,color:navy)),const SizedBox(height:3),Text(title,style:const TextStyle(color:Color(0xFF687586),fontSize:12))])));
}
class SectionTitle extends StatelessWidget { const SectionTitle(this.text,{super.key}); final String text; @override Widget build(BuildContext context)=>Text(text,style:const TextStyle(fontSize:17,fontWeight:FontWeight.w800,color:navy)); }
class QuickRow extends StatelessWidget { const QuickRow(this.icon,this.title,this.subtitle,this.tap,{super.key}); final IconData icon; final String title,subtitle; final VoidCallback tap; @override Widget build(BuildContext context)=>ListTile(onTap:tap,leading:Container(padding:const EdgeInsets.all(10),decoration:BoxDecoration(color:const Color(0xFFEAF2FD),borderRadius:BorderRadius.circular(12)),child:Icon(icon,color:brand)),title:Text(title,style:const TextStyle(fontWeight:FontWeight.w700)),subtitle:Text(subtitle),trailing:const Icon(Icons.chevron_right_rounded)); }

class ProductsTab extends StatefulWidget {
  const ProductsTab(this.api,this.onAdd,{super.key}); final ApiClient api; final void Function(Map<String,dynamic>) onAdd;
  @override State<ProductsTab> createState()=>_ProductsTabState();
}
class _ProductsTabState extends State<ProductsTab>{
  final search=TextEditingController(); List<Map<String,dynamic>> items=[]; bool busy=false; Timer? debounce; StreamSubscription<String>? syncSub;
  @override void initState(){super.initState();load();syncSub=ConnectionMonitor.syncEvents.stream.listen((_)=>load(search.text));} @override void dispose(){syncSub?.cancel();debounce?.cancel();search.dispose();super.dispose();}
  Future<void> load([String q=''])async{setState(()=>busy=true);try{final d=await widget.api.get('/products',{'q':q,'limit':'300'});final fresh=List<Map<String,dynamic>>.from(d['items']??[]);if(q.trim().isEmpty)await offlineStore.saveProducts(fresh);if(mounted)setState(()=>items=fresh);}catch(e){final cached=await offlineStore.loadProducts();final needle=q.trim().toLowerCase();final filtered=needle.isEmpty?cached:cached.where((p)=>('${p['name']??''} ${p['sku']??''} ${p['barcode']??''}').toLowerCase().contains(needle)).toList();if(mounted){setState(()=>items=filtered);ScaffoldMessenger.of(context).showSnackBar(SnackBar(content:Text(filtered.isEmpty?'$e':'Đang dùng danh sách sản phẩm đã lưu trên điện thoại')));}}finally{if(mounted)setState(()=>busy=false);}}
  Future<void> scan()async{final code=await Navigator.push<String>(context,MaterialPageRoute(builder:(_)=>const ScannerPage(title:'Quét mã vạch sản phẩm')));if(code==null||code.isEmpty)return;try{widget.onAdd(Map<String,dynamic>.from(await widget.api.get('/products/barcode/${Uri.encodeComponent(code)}')));}catch(e){final cached=await offlineStore.loadProducts();Map<String,dynamic>? found;for(final p in cached){if('${p['barcode']??''}'==code||'${p['sku']??''}'==code){found=p;break;}}if(found!=null){widget.onAdd(found);}else if(mounted){ScaffoldMessenger.of(context).showSnackBar(SnackBar(content:Text('$e')));}}}
  @override Widget build(BuildContext context)=>Column(children:[Padding(padding:const EdgeInsets.fromLTRB(14,10,14,8),child:Row(children:[Expanded(child:TextField(controller:search,onChanged:(v){debounce?.cancel();debounce=Timer(const Duration(milliseconds:350),()=>load(v));},decoration:const InputDecoration(hintText:'Tên, SKU hoặc mã vạch',prefixIcon:Icon(Icons.search_rounded)))),const SizedBox(width:8),SizedBox(width:52,height:52,child:IconButton.filled(onPressed:scan,icon:const Icon(Icons.qr_code_scanner_rounded)))])),if(busy)const LinearProgressIndicator(),Expanded(child:RefreshIndicator(onRefresh:()=>load(search.text),child:items.isEmpty?ListView(children:const[Padding(padding:EdgeInsets.only(top:90),child:Center(child:Text('Không có sản phẩm phù hợp')))]):ListView.builder(padding:const EdgeInsets.fromLTRB(14,6,14,20),itemCount:items.length,itemBuilder:(_,i){final p=items[i];final stock=num.tryParse('${p['stock']??0}')??0;return Padding(padding:const EdgeInsets.only(bottom:10),child:Card(child:ListTile(contentPadding:const EdgeInsets.all(12),leading:Container(width:48,height:48,decoration:BoxDecoration(color:const Color(0xFFEAF2FD),borderRadius:BorderRadius.circular(14)),child:const Icon(Icons.inventory_2_outlined,color:brand)),title:Text('${p['name']??''}',maxLines:2,overflow:TextOverflow.ellipsis,style:const TextStyle(fontWeight:FontWeight.w700)),subtitle:Padding(padding:const EdgeInsets.only(top:5),child:Text('SKU ${p['sku']??'—'}  •  Tồn $stock ${p['unit']??''}')),trailing:Column(mainAxisAlignment:MainAxisAlignment.center,crossAxisAlignment:CrossAxisAlignment.end,children:[Text(money.format(num.tryParse('${p['selling_price']??0}')??0),style:const TextStyle(fontWeight:FontWeight.w800,color:brand)),const SizedBox(height:4),Icon(stock>0?Icons.add_circle_rounded:Icons.block,color:stock>0?brand:Colors.grey)]),onTap:stock<=0?null:()=>widget.onAdd(p))));}))) ]);
}

class ScannerPage extends StatefulWidget {
  const ScannerPage({required this.title, super.key});
  final String title;
  @override State<ScannerPage> createState() => _ScannerPageState();
}

class _ScannerPageState extends State<ScannerPage> with WidgetsBindingObserver {
  final MobileScannerController controller = MobileScannerController(
    facing: CameraFacing.back,
    detectionSpeed: DetectionSpeed.noDuplicates,
    formats: const [BarcodeFormat.qrCode, BarcodeFormat.code128, BarcodeFormat.ean13, BarcodeFormat.ean8],
  );
  bool returned = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) controller.start();
    if (state == AppLifecycleState.inactive || state == AppLifecycleState.paused) controller.stop();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    backgroundColor: Colors.black,
    appBar: AppBar(title: Text(widget.title)),
    body: Stack(children: [
      MobileScanner(
        controller: controller,
        onDetect: (capture) {
          if (returned) return;
          for (final barcode in capture.barcodes) {
            final value = barcode.rawValue;
            if (value != null && value.trim().isNotEmpty) {
              returned = true;
              controller.stop();
              Navigator.pop(context, value);
              return;
            }
          }
        },
        errorBuilder: (context, error, child) => Center(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(mainAxisSize: MainAxisSize.min, children: [
              const Icon(Icons.no_photography_outlined, color: Colors.white, size: 64),
              const SizedBox(height: 16),
              const Text('Không thể khởi động camera', style: TextStyle(color: Colors.white, fontSize: 20, fontWeight: FontWeight.bold)),
              const SizedBox(height: 10),
              Text('${error.errorDetails?.message ?? error.errorCode}', textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70)),
              const SizedBox(height: 18),
              FilledButton.icon(onPressed: () async { await controller.stop(); await controller.start(); }, icon: const Icon(Icons.refresh), label: const Text('THỬ LẠI')),
            ]),
          ),
        ),
      ),
      Center(child: Container(width:260,height:260,decoration:BoxDecoration(border:Border.all(color:Colors.white,width:3),borderRadius:BorderRadius.circular(24)))),
      const Positioned(left:20,right:20,bottom:36,child:Text('Đưa mã vào giữa khung để quét tự động',textAlign:TextAlign.center,style:TextStyle(color:Colors.white,fontSize:15,fontWeight:FontWeight.w600))),
    ]),
  );
}

class CartTab extends StatefulWidget { const CartTab(this.api,this.cart,this.onChanged,{super.key});final ApiClient api;final Map<int,CartItem> cart;final VoidCallback onChanged;@override State<CartTab> createState()=>_CartTabState(); }
class _CartTabState extends State<CartTab>{bool busy=false;double discount=0;String paymentMethod='cash';double get original=>widget.cart.values.fold(0,(s,i)=>s+i.subtotal);double get total=>(original-discount).clamp(0,double.infinity);void changed(){setState((){});widget.onChanged();}
  Future<void> checkout()async{
    if(widget.cart.isEmpty)return;
    setState(()=>busy=true);
    final paidTotal=total;
    final requestId='android-${DateTime.now().microsecondsSinceEpoch}-${Random().nextInt(1<<32)}';
    final body=<String,dynamic>{
      'client_request_id':requestId,
      'items':widget.cart.values.map((i)=>{'product_id':i.product['id'],'quantity':i.quantity,'sale_unit':i.product['unit']??'','stock_ratio':1,'unit_price':i.price}).toList(),
      'discount_amount':discount,'payment_method':paymentMethod,'paid_amount':total,
      'note':'Bán từ ANTU POS Mobile v$appVersion'
    };
    try{
      final result=await widget.api.post('/checkout',body);
      final no=result['invoice_number']??'';
      widget.cart.clear();discount=0;changed();
      if(!mounted)return;
      await showDialog(context:context,builder:(_)=>AlertDialog(icon:const Icon(Icons.check_circle_rounded,color:Color(0xFF168554),size:54),title:const Text('Thanh toán thành công'),content:Text('Hóa đơn: $no\nTổng tiền: ${money.format(paidTotal)}',textAlign:TextAlign.center),actions:[FilledButton(onPressed:()=>Navigator.pop(context),child:const Text('HOÀN TẤT'))]));
    }on ApiException catch(e){
      if(e.statusCode==null){
        await offlineStore.enqueueCheckout(body);
        widget.cart.clear();discount=0;changed();
        if(!mounted)return;
        await showDialog(context:context,builder:(_)=>AlertDialog(icon:const Icon(Icons.cloud_off_rounded,color:Colors.orange,size:52),title:const Text('Đã lưu đơn ngoại tuyến'),content:Text('Đơn ${money.format(paidTotal)} được lưu an toàn trên điện thoại và sẽ tự đồng bộ khi kết nối lại máy tính.',textAlign:TextAlign.center),actions:[FilledButton(onPressed:()=>Navigator.pop(context),child:const Text('ĐÃ HIỂU'))]));
      }else if(mounted){ScaffoldMessenger.of(context).showSnackBar(SnackBar(content:Text('$e')));}
    }catch(e){if(mounted)ScaffoldMessenger.of(context).showSnackBar(SnackBar(content:Text('$e')));}
    finally{if(mounted)setState(()=>busy=false);}
  }
  @override Widget build(BuildContext context){if(widget.cart.isEmpty)return const Center(child:Column(mainAxisSize:MainAxisSize.min,children:[Icon(Icons.shopping_cart_outlined,size:72,color:Colors.grey),SizedBox(height:14),Text('Giỏ hàng đang trống',style:TextStyle(fontSize:18,fontWeight:FontWeight.w700)),SizedBox(height:5),Text('Chọn sản phẩm tại mục Bán hàng') ]));return Column(children:[Expanded(child:ListView.builder(padding:const EdgeInsets.all(14),itemCount:widget.cart.length,itemBuilder:(_,idx){final e=widget.cart.entries.elementAt(idx),i=e.value;return Padding(padding:const EdgeInsets.only(bottom:10),child:Card(child:Padding(padding:const EdgeInsets.all(14),child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[Row(children:[Expanded(child:Text('${i.product['name']}',style:const TextStyle(fontWeight:FontWeight.w800))),IconButton(onPressed:(){widget.cart.remove(e.key);changed();},icon:const Icon(Icons.delete_outline_rounded,color:Colors.red))]),Text('${money.format(i.price)} / ${i.product['unit']??''}',style:const TextStyle(color:Colors.grey)),const SizedBox(height:10),Row(children:[IconButton.filledTonal(onPressed:(){i.quantity-=1;if(i.quantity<=0)widget.cart.remove(e.key);changed();},icon:const Icon(Icons.remove)),Padding(padding:const EdgeInsets.symmetric(horizontal:16),child:Text(i.quantity.toStringAsFixed(i.quantity%1==0?0:2),style:const TextStyle(fontWeight:FontWeight.w800))),IconButton.filledTonal(onPressed:(){i.quantity+=1;changed();},icon:const Icon(Icons.add)),const Spacer(),Text(money.format(i.subtotal),style:const TextStyle(fontSize:17,fontWeight:FontWeight.w900,color:brand))])]))));})),Container(decoration:const BoxDecoration(color:Colors.white,border:Border(top:BorderSide(color:Color(0xFFE0E6EE)))),padding:const EdgeInsets.fromLTRB(16,12,16,18),child:SafeArea(top:false,child:Column(children:[DropdownButtonFormField<String>(initialValue:paymentMethod,decoration:const InputDecoration(labelText:'Phương thức thanh toán'),items:const[DropdownMenuItem(value:'cash',child:Text('Tiền mặt')),DropdownMenuItem(value:'bank',child:Text('Chuyển khoản')),DropdownMenuItem(value:'card',child:Text('Thẻ'))],onChanged:(v)=>setState(()=>paymentMethod=v??'cash')),const SizedBox(height:10),TextFormField(initialValue:'0',keyboardType:TextInputType.number,decoration:const InputDecoration(labelText:'Giảm giá'),onChanged:(v)=>setState(()=>discount=double.tryParse(v.replaceAll(',',''))??0)),const SizedBox(height:12),Row(mainAxisAlignment:MainAxisAlignment.spaceBetween,children:[const Text('TỔNG THANH TOÁN',style:TextStyle(fontWeight:FontWeight.w700)),Text(money.format(total),style:const TextStyle(fontSize:22,fontWeight:FontWeight.w900,color:brand))]),const SizedBox(height:12),SizedBox(width:double.infinity,height:54,child:FilledButton.icon(onPressed:busy?null:checkout,icon:const Icon(Icons.check_circle_rounded),label:Text(busy?'ĐANG XỬ LÝ...':'THANH TOÁN',style:const TextStyle(fontWeight:FontWeight.w800))))])))]);}
}

class InvoicesTab extends StatefulWidget {
  const InvoicesTab(this.api, {super.key});
  final ApiClient api;
  @override
  State<InvoicesTab> createState() => _InvoicesTabState();
}

class _InvoicesTabState extends State<InvoicesTab> {
  final search = TextEditingController();
  List<Map<String, dynamic>> items = [];
  bool busy = false;
  StreamSubscription<String>? syncSub;

  @override
  void initState() {
    super.initState();
    load();
    syncSub=ConnectionMonitor.syncEvents.stream.listen((_)=>load());
  }
  @override void dispose(){syncSub?.cancel();search.dispose();super.dispose();}

  Future<void> load() async {
    setState(() => busy = true);
    try {
      final data = await widget.api.get('/invoices', {'q': search.text, 'limit': '100'});
      final fresh=List<Map<String, dynamic>>.from(data['items'] ?? []);
      if(search.text.trim().isEmpty)await offlineStore.saveInvoices(fresh);
      if (mounted) { setState(() => items = fresh); }
    } catch (e) {
      final cached=await offlineStore.loadInvoices();
      final q=search.text.trim().toLowerCase();
      final filtered=q.isEmpty?cached:cached.where((i)=>('${i['invoice_number']??i['number']??i['code']??''}').toLowerCase().contains(q)).toList();
      if (mounted) {
        setState(() => items=filtered);
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(filtered.isEmpty?'$e':'Đang hiển thị hóa đơn đã lưu trên điện thoại')));
      }
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Column(
        children: [
          Padding(
            padding: const EdgeInsets.all(14),
            child: TextField(
              controller: search,
              onSubmitted: (_) => load(),
              decoration: InputDecoration(
                hintText: 'Tìm số hóa đơn',
                prefixIcon: const Icon(Icons.search_rounded),
                suffixIcon: IconButton(onPressed: load, icon: const Icon(Icons.refresh_rounded)),
              ),
            ),
          ),
          if (busy) const LinearProgressIndicator(),
          Expanded(
            child: RefreshIndicator(
              onRefresh: load,
              child: ListView.builder(
                padding: const EdgeInsets.fromLTRB(14, 6, 14, 20),
                itemCount: items.length,
                itemBuilder: (_, i) {
                  final invoice = items[i];
                  final number = invoice['invoice_number'] ?? invoice['number'] ?? invoice['code'] ?? '';
                  final total = invoice['total_amount'] ?? invoice['total'] ?? 0;
                  final date = invoice['created_at'] ?? invoice['date'] ?? '';
                  return Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: Card(
                      child: ListTile(
                        contentPadding: const EdgeInsets.all(14),
                        leading: Container(
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: const Color(0xFFEAF2FD),
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: const Icon(Icons.receipt_long_rounded, color: brand),
                        ),
                        title: Text('$number', style: const TextStyle(fontWeight: FontWeight.w800)),
                        subtitle: Text('$date'),
                        trailing: Text(
                          money.format(num.tryParse('$total') ?? 0),
                          style: const TextStyle(fontWeight: FontWeight.w900, color: brand),
                        ),
                      ),
                    ),
                  );
                },
              ),
            ),
          ),
        ],
      );
}

class SettingsTab extends StatelessWidget { const SettingsTab(this.api,this.user,{super.key});final ApiClient api;final Map<String,dynamic> user;Future<void> disconnect(BuildContext context)async{final p=await SharedPreferences.getInstance();await p.remove('host');await p.remove('token');if(!context.mounted)return;Navigator.pushAndRemoveUntil(context,MaterialPageRoute(builder:(_)=>const ConnectPage()),(_)=>false);} @override Widget build(BuildContext context)=>ListView(padding:const EdgeInsets.all(16),children:[Card(child:Padding(padding:const EdgeInsets.all(18),child:Row(children:[const CircleAvatar(radius:28,backgroundColor:Color(0xFFE5F0FF),child:Icon(Icons.person_rounded,color:brand,size:30)),const SizedBox(width:14),Expanded(child:Column(crossAxisAlignment:CrossAxisAlignment.start,children:[Text('${user['username']??''}',style:const TextStyle(fontSize:18,fontWeight:FontWeight.w800)),Text('${user['role_label']??user['role']??'Nhân viên'}',style:const TextStyle(color:Colors.grey))]))]))),const SizedBox(height:14),Card(child:Column(children:[const ListTile(leading:Icon(Icons.desktop_windows_rounded,color:brand),title:Text('Máy tính đang kết nối',style:TextStyle(fontWeight:FontWeight.w700)),subtitle:Text('ANTU POS Desktop v3.1.6'),trailing:Icon(Icons.circle,color:Color(0xFF20A464),size:12)),const Divider(height:1),ListTile(leading:const Icon(Icons.link_off_rounded,color:Colors.red),title:const Text('Ngắt kết nối máy tính'),trailing:const Icon(Icons.chevron_right),onTap:()=>disconnect(context))])),const SizedBox(height:14),Card(child:const Column(children:[ListTile(leading:Icon(Icons.security_rounded,color:brand),title:Text('Kết nối an toàn'),subtitle:Text('Token riêng trong mạng nội bộ')),Divider(height:1),ListTile(leading:Icon(Icons.info_outline_rounded,color:brand),title:Text('Phiên bản ứng dụng'),subtitle:Text('ANTU POS Mobile $appVersion'))])),const SizedBox(height:22),const Text('Ứng dụng lưu bộ nhớ đệm và hàng đợi đơn hàng an toàn trên điện thoại. Khi có Wi-Fi, dữ liệu tự đồng bộ về ANTU POS Desktop.',textAlign:TextAlign.center,style:TextStyle(color:Colors.grey,fontSize:12,height:1.5))]); }

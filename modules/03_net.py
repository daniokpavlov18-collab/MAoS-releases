# -*- coding: utf-8 -*-
# MAoS · модуль «net» — MicroSIP, пинг, сканер сети.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.


# ── MicroSIP watcher ──────────────────────────────────────────────────
class MicroSIPWatcher(QObject):
    incoming = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._active = False
        self._last   = ""

    def start(self): self._active = True
    def stop(self):  self._active = False

    def _get_wm_text(self, hwnd):
        buf = ctypes.create_unicode_buffer(512)
        ctypes.windll.user32.SendMessageW(hwnd, 0x000D, 512, buf)
        return buf.value

    def _find_call_window(self):
        result = []
        try:
            import win32gui
            # MicroSIP может показывать окно с разными заголовками в зависимости от версии/языка
            TITLES = ["\u0412\u0445\u043e\u0434\u044f\u0449\u0438\u0439 \u0432\u044b\u0437\u043e\u0432",  # Входящий вызов
                      "Incoming call", "Incoming Call", "MicroSIP", "microsip"]
            all_wins = []
            def cb(hwnd, _):
                if not win32gui.IsWindowVisible(hwnd):
                    return
                title = win32gui.GetWindowText(hwnd)
                if title:
                    all_wins.append(title)
                if any(t.lower() in title.lower() for t in TITLES):
                    result.append(hwnd)
            win32gui.EnumWindows(cb, None)
        except Exception as e:
            pass
        return result

    def _extract_num_from_text(self, text):
        """Извлекает номер звонящего (магазина) из SIP-текста окна MicroSIP."""
        if not text:
            return None

        # Приоритет 1: номер в угловых скобках — <77787@...>
        # Это поле From/Display — номер звонящего
        m = re.search(r'<(\+?\d+)@', text)
        if m:
            return m.group(1)

        # Приоритет 2: первый номер@домен в строке (до первого Кому/To)
        # Берём только до строки "Кому:" чтобы не захватить наш номер
        from_part = text.split('\n')[0] if '\n' in text else text
        m = re.search(r'(\+?\d+)@', from_part)
        if m:
            return m.group(1)

        return None

    @staticmethod
    def is_mobile(num):
        """Звонок с сотового, а не из магазина: «+7…», «7…», «8…», «9…» длиной от 10 цифр.
        Номера магазинов — 4–6 цифр, их не трогаем, даже если начинаются на 7 или 9."""
        n = str(num or "").strip()
        digits = re.sub(r"\D", "", n)
        return n.startswith("+") or (len(digits) >= 10 and digits[:1] in "789")

    def _get_shop_num(self, hwnd):
        try:
            import win32gui
            # Сначала пробуем заголовок самого окна
            title = win32gui.GetWindowText(hwnd)
            num = self._extract_num_from_text(title)
            if num:
                return num

            # Перебираем дочерние элементы — ищем Static-лейблы с номером
            texts = []
            def cb(child, _):
                nonlocal num
                if num:
                    return
                cls  = win32gui.GetClassName(child)
                text = win32gui.GetWindowText(child)
                if not text:
                    text = self._get_wm_text(child)
                if text:
                    texts.append((cls, text))
                # Пропускаем кнопки с одиночными символами и известные лейблы
                skip = {'Voicemail', 'Microphone Level', 'Speaker Level',
                        'Линия ON/OFF', 'Выключить микрофон', 'Выключить динамики',
                        'Удержание', 'Перевод звонка', 'Завершить', 'Вызов',
                        'Видеовызов', 'Сообщение'}
                if text in skip or (len(text) == 1 and not text.isdigit()):
                    return
                candidate = self._extract_num_from_text(text)
                if candidate:
                    num = candidate

            win32gui.EnumChildWindows(hwnd, cb, None)
            return num
        except Exception as e:
            return None

    def run(self):
        try:
            import win32gui
        except ImportError:
            return
        while self._active:
            try:
                hwnds = self._find_call_window()
                if hwnds:
                    num = self._get_shop_num(hwnds[0])
                    # Если окно есть но номер ещё не прогрузился — повторяем до 5 раз
                    if num is None:
                        for _ in range(5):
                            time.sleep(0.3)
                            num = self._get_shop_num(hwnds[0])
                            if num:
                                break
                    if num and num != self._last:
                        self._last = num
                        if self.is_mobile(num):
                            logging.info("Входящий с сотового %s… — в MAoS не подставляю", num[:4])
                        else:
                            self.incoming.emit(num)
                else:
                    self._last = ""
            except Exception as e:
                pass
            time.sleep(1)

class MicroSIPThread(_SafeThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        self.worker.run()

# ── Пинг ──────────────────────────────────────────────────────────────
class PingWorker(QObject):
    line_int = pyqtSignal(str)
    line_ext = pyqtSignal(str)
    done     = pyqtSignal(bool, bool)

    def __init__(self, internal_host, shop_num, continuous=False, single_host=False):
        super().__init__()
        self.internal_host = internal_host
        self.shop_num      = shop_num
        self.continuous    = continuous
        self.single_host   = single_host
        self.external_ip   = None
        self._stop         = False
        self._proc_int     = None
        self._proc_ext     = None
        self._ok_int       = False
        self._ok_ext       = False

    def stop(self):
        self._stop = True
        for p in (self._proc_int, self._proc_ext):
            if p:
                try: p.kill(); p.communicate(timeout=2)
                except Exception: pass

    def _do_ping(self, host, sig, is_int):
        try:
            args = (["ping", "-t", host] if self.continuous
                    else ["ping", "-n", "4", "-w", str(RUNTIME_SETTINGS["ping_timeout_ms"]), host])
            proc = subprocess.Popen(
                args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                creationflags=NO_WINDOW
            )
            if is_int: self._proc_int = proc
            else:      self._proc_ext = proc
            lines_buf = []
            def reader():
                for raw in proc.stdout:
                    lines_buf.append(raw)
            t = threading.Thread(target=reader, daemon=True)
            t.start()
            while t.is_alive() or lines_buf:
                if lines_buf:
                    raw  = lines_buf.pop(0)
                    line = raw.decode("cp866", errors="replace").rstrip()
                    if "TTL=" in line.upper():
                        if is_int: self._ok_int = True
                        else:      self._ok_ext = True
                    sig.emit(line)
                else:
                    time.sleep(0.05)
                if self._stop:
                    try: proc.kill()
                    except Exception: pass
                    t.join(timeout=2)
                    while lines_buf:
                        sig.emit(lines_buf.pop(0).decode("cp866", errors="replace").rstrip())
                    break
            proc.wait(timeout=3)
        except Exception as e:
            sig.emit("Error: " + str(e))
        return self._ok_int if is_int else self._ok_ext

    def run(self):
        int_ok = ext_ok = False
        try:
            if self.single_host:
                int_ok = self._do_ping(self.internal_host, self.line_int, True)
            else:
                ext_ip = get_external_ip(self.shop_num)
                self.external_ip = ext_ip
                if ext_ip:
                    ex = concurrent.futures.ThreadPoolExecutor(max_workers=2)
                    fi = ex.submit(self._do_ping, self.internal_host, self.line_int, True)
                    fe = ex.submit(self._do_ping, ext_ip, self.line_ext, False)
                    int_ok = fi.result(); ext_ok = fe.result()
                    ex.shutdown(wait=False)
                else:
                    self.line_ext.emit("⚠️ Внешний IP не найден")
                    int_ok = self._do_ping(self.internal_host, self.line_int, True)
        except Exception as e:
            logging.error("PingWorker.run: %s\n%s", e, traceback.format_exc())
        finally:
            self.done.emit(int_ok, ext_ok)

class PingThread(_SafeThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        self.worker.run()

# ── Сканер ────────────────────────────────────────────────────────────
# ── Сетевые помощники сканера ───────────────────────────────────────────
def _icmp_ping_win(ip, timeout_ms=600):
    """Пинг системным вызовом Windows (IcmpSendEcho) — без запуска ping.exe.
    -> True / False, или None, если вызов недоступен (не Windows и т. п.)."""
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        ip_h = ctypes.windll.iphlpapi
        class _IPOPT(ctypes.Structure):
            _fields_ = [("Ttl", ctypes.c_ubyte), ("Tos", ctypes.c_ubyte), ("Flags", ctypes.c_ubyte),
                        ("OptionsSize", ctypes.c_ubyte), ("OptionsData", ctypes.c_void_p)]
        class _REPLY(ctypes.Structure):
            _fields_ = [("Address", ctypes.c_ulong), ("Status", ctypes.c_ulong), ("RoundTripTime", ctypes.c_ulong),
                        ("DataSize", ctypes.c_ushort), ("Reserved", ctypes.c_ushort), ("Data", ctypes.c_void_p),
                        ("Options", _IPOPT)]
        ip_h.IcmpCreateFile.restype = wintypes.HANDLE
        ip_h.IcmpSendEcho.argtypes = [wintypes.HANDLE, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ushort,
                                      ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
        ip_h.IcmpSendEcho.restype = ctypes.c_ulong
        ip_h.IcmpCloseHandle.argtypes = [wintypes.HANDLE]
        handle = ip_h.IcmpCreateFile()
        if not handle or handle == wintypes.HANDLE(-1).value:
            return None
        try:
            addr = struct.unpack("<I", socket.inet_aton(ip))[0]     # адрес в сетевом порядке байт
            data = b"MAoS-scan-32-bytes-payload......"
            buf = ctypes.create_string_buffer(ctypes.sizeof(_REPLY) + len(data) + 8)
            n = ip_h.IcmpSendEcho(handle, addr, data, len(data), None, buf, len(buf), int(timeout_ms))
            if n == 0:
                return False
            return _REPLY.from_buffer_copy(buf.raw[:ctypes.sizeof(_REPLY)]).Status == 0
        finally:
            ip_h.IcmpCloseHandle(handle)
    except Exception:
        return None


def scan_ping(ip, tries=2, timeout_ms=600):
    """Жив ли адрес: системный ICMP; если недоступен — ping.exe."""
    for _ in range(tries):
        r = _icmp_ping_win(ip, timeout_ms)
        if r is None:                                     # запасной путь — ping.exe
            try:
                p = subprocess.run(["ping", "-n" if sys.platform == "win32" else "-c", "1",
                                    "-w" if sys.platform == "win32" else "-W",
                                    str(timeout_ms) if sys.platform == "win32" else "1", ip],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                   timeout=3, creationflags=NO_WINDOW)
                r = p.returncode == 0
            except Exception:
                r = False
        if r:
            return True
    return False


def _fmt_mac(raw6):
    return ":".join("%02X" % b for b in raw6)


def _mac_sendarp(ip):
    """MAC через ARP (SendARP) — только для устройств в той же подсети, что и этот ПК."""
    if sys.platform != "win32":
        return ""
    try:
        import ctypes
        mac = (ctypes.c_ubyte * 8)()
        ln = ctypes.c_ulong(8)
        dst = struct.unpack("<I", socket.inet_aton(ip))[0]
        if ctypes.windll.iphlpapi.SendARP(dst, 0, ctypes.byref(mac), ctypes.byref(ln)) == 0 and ln.value >= 6:
            raw = bytes(mac[:6])
            if any(raw):
                return _fmt_mac(raw)
    except Exception:
        pass
    return ""


def _nbstat_parse(data):
    """Ответ NetBIOS Node Status → MAC (Unit ID) или ""."""
    try:
        i = 12                                            # заголовок
        while data[i] != 0:                               # имя запроса (длина-метки)
            i += data[i] + 1
        i += 1 + 2 + 2 + 4 + 2                            # конец имени, тип, класс, TTL, длина данных
        n = data[i]; i += 1
        i += n * 18                                       # таблица имён: 15 + суффикс + 2 байта флагов
        raw = data[i:i + 6]
        if len(raw) == 6 and any(raw):
            return _fmt_mac(raw)
    except Exception:
        pass
    return ""


def _mac_netbios(ip, timeout=0.8):
    """MAC через запрос NetBIOS Node Status (UDP 137): отвечают компьютеры Windows и часть
    принтеров, в том числе через роутер (в отличие от ARP)."""
    q = (struct.pack(">HHHHHH", 0x4D41, 0x0000, 1, 0, 0, 0)
         + b"\x20" + b"CK" + b"AA" * 15 + b"\x00" + struct.pack(">HH", 0x0021, 0x0001))
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.settimeout(timeout)
        s.sendto(q, (ip, 137))
        data, _ = s.recvfrom(2048)
        return _nbstat_parse(data)
    except Exception:
        return ""
    finally:
        s.close()


def scan_get_mac(ip):
    return _mac_sendarp(ip) or _mac_netbios(ip)


def _tcp_open(ip, port, timeout=0.8):
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except Exception:
        return False


class ScanWorker(QObject):
    found  = pyqtSignal(str, str, str, str, bool)
    mac    = pyqtSignal(str, str)                         # (ip, MAC) — приходит после found
    status = pyqtSignal(str)
    done   = pyqtSignal()

    def __init__(self, host, start=1, end=254):
        super().__init__()
        self.host    = host
        self.start_n = start
        self.end_n   = end
        self._stop   = False
        self._lock = threading.Lock()
        self._checked = self._found = 0
        self._total = 0

    def stop(self): self._stop = True

    def _web_info(self, ip):
        """-> (url, заголовок) первого ответившего веб-интерфейса (80, затем 443) или ("", "")."""
        open80, open443 = _tcp_open(ip, 80), _tcp_open(ip, 443)
        for scheme, port, is_open in (("http", 80, open80), ("https", 443, open443)):
            if not is_open or self._stop:
                continue
            url = "%s://%s" % (scheme, ip)
            web_title = ""
            ctx = ssl.create_default_context()
            ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
            # Пробуем несколько страниц — Canon часто перенаправляет на /index.html
            for check_path in ("", "/index.html", "/top.html"):
                try:
                    req = urllib.request.Request(url + check_path, headers={"User-Agent": "Mozilla/5.0"})
                    with urllib.request.urlopen(req, timeout=2.5,
                                                context=ctx if scheme == "https" else None) as resp:
                        html_content = resp.read(32768).decode("utf-8", errors="replace")
                except Exception:
                    continue
                html_low = html_content.lower()
                si, ei = html_low.find("<title>"), html_low.find("</title>")
                if si != -1 and ei != -1:
                    web_title = html_content[si + 7:ei].strip()[:60]
                # Сначала исключаем DVR/видеорегистраторы — они не Canon
                dvr_kw = ("web viewer", "webviewer", "hikvision", "dahua", "xmeye", "realmonitor", "videoplayer",
                          "videoplaytool", "ipcam", "nvr", "dvr", "netcam", "rpc2", "logsystem")
                if any(k in html_low for k in dvr_kw):
                    if web_title:
                        break
                    continue
                # Строгие Canon-признаки (не встречаются у DVR)
                if any(k in html_low for k in ("canon", "imagerunner", "imageclass", "pixma", "maxify", "ciggws.net")):
                    web_title = "Canon"
                    break
                if web_title:
                    break
            return url, web_title or "%s (порт %d)" % (ip, port)
        return "", ""

    def _check(self, ip):
        try:
            if self._stop or not scan_ping(ip):
                return
            # всё про найденное устройство — одновременно; медленное имя в DNS не держит строку
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
                f_name = ex.submit(_get_hostname, ip)
                f_web = ex.submit(self._web_info, ip)
                f_ssh = ex.submit(_tcp_open, ip, 22)
                f_mac = ex.submit(scan_get_mac, ip)
                def res(f, default, t):
                    try:
                        return f.result(timeout=t)
                    except Exception:
                        return default
                name = res(f_name, "", 2.5)
                web, web_title = res(f_web, ("", ""), 9)
                ssh_open = res(f_ssh, False, 2)
                if self._stop:
                    return
                with self._lock:
                    self._found += 1
                self.found.emit(ip, name, web, web_title, ssh_open)
                mac = res(f_mac, "", 2)
                if mac and not self._stop:
                    self.mac.emit(ip, mac)
        finally:
            with self._lock:
                self._checked += 1
                n, f = self._checked, self._found
            if not self._stop and (n % 8 == 0 or n == self._total):
                self.status.emit("Проверено %d из %d · найдено %d" % (n, self._total, f))

    def run(self):
        try:
            self.status.emit("...")
            try:
                ip = socket.gethostbyname(self.host)
                subnet = ".".join(ip.split(".")[:3])
            except socket.gaierror:
                self.status.emit("⚠️ Не удалось определить IP"); return
            ips = ["%s.%d" % (subnet, i) for i in range(self.start_n, self.end_n + 1)]
            self._total = len(ips)
            self.status.emit("Сканирую %s.%d–%d…" % (subnet, self.start_n, self.end_n))
            with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
                futs = [ex.submit(self._check, i) for i in ips]
                for f in concurrent.futures.as_completed(futs):
                    if self._stop:
                        ex.shutdown(wait=False, cancel_futures=True); break
                    try: f.result()
                    except Exception: pass
            if not self._stop:
                self.status.emit("Готово: проверено %d адресов, найдено %d" % (self._total, self._found))
        except Exception as e:
            logging.error(traceback.format_exc())
            self.status.emit("Error: " + str(e))
        finally:
            self.done.emit()

class ScanThread(_SafeThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        try: self.worker.run()
        except Exception as e: logging.error("ScanThread: %s", e)

# ── Helpers ───────────────────────────────────────────────────────────
def lbl(text, style="", wrap=False):
    w = QLabel(text)
    if style: w.setStyleSheet(style)
    if wrap:  w.setWordWrap(True)
    return w

# ── RTSP Viewer ──────────────────────────────────────────────────────

# Типы регистраторов и варианты RTSP-адресов (пары «основной поток, дополнительный»).
# Прошивки разных лет понимают разное — при подключении варианты перебираются
# на первом канале, и запоминается тот, что сработал (dvr_probe_stream).
DVR_TYPES = {
    "HiWatch / Hikvision": {"channels": 16, "cands": [
        ("rtsp://{user}:{pwd}@{host}:554/Streaming/Channels/{ch:02d}01",
         "rtsp://{user}:{pwd}@{host}:554/Streaming/Channels/{ch:02d}02"),
        ("rtsp://{user}:{pwd}@{host}:554/Streaming/Channels/{ch}01",
         "rtsp://{user}:{pwd}@{host}:554/Streaming/Channels/{ch}02"),
        ("rtsp://{user}:{pwd}@{host}:554/h264/ch{ch}/main/av_stream",
         "rtsp://{user}:{pwd}@{host}:554/h264/ch{ch}/sub/av_stream"),
    ]},
    "Dahua": {"channels": 16, "cands": [
        ("rtsp://{user}:{pwd}@{host}:554/cam/realmonitor?channel={ch}&subtype=0",
         "rtsp://{user}:{pwd}@{host}:554/cam/realmonitor?channel={ch}&subtype=1"),
    ]},
    # XiongMai (веб «NETSurveillance WEB» или новый «Web Viewer», прошивки V4.xx.R11…, приложение XMEye):
    # логин и пароль — прямо в пути, и прошивка сравнивает их КАК ЕСТЬ, без расшифровки %-кодов,
    # поэтому сначала пробуем пароль без кодирования ({pwd_raw}), потом закодированный
    "XM / NETSurveillance": {"channels": 16, "cands": [
        ("rtsp://{host}:554/user={user_raw}&password={pwd_raw}&channel={ch}&stream=0.sdp?real_stream",
         "rtsp://{host}:554/user={user_raw}&password={pwd_raw}&channel={ch}&stream=1.sdp?real_stream"),
        ("rtsp://{host}:554/user={user_raw}&password={pwd_raw}&channel={ch}&stream=0.sdp",
         "rtsp://{host}:554/user={user_raw}&password={pwd_raw}&channel={ch}&stream=1.sdp"),
        ("rtsp://{user}:{pwd}@{host}:554/user={user_raw}&password={pwd_raw}&channel={ch}&stream=0.sdp",
         "rtsp://{user}:{pwd}@{host}:554/user={user_raw}&password={pwd_raw}&channel={ch}&stream=1.sdp"),
        ("rtsp://{user}:{pwd}@{host}:554/live/ch{chz:02d}_0",
         "rtsp://{user}:{pwd}@{host}:554/live/ch{chz:02d}_1"),
        ("rtsp://{host}:554/user={user}&password={pwd}&channel={ch}&stream=0.sdp?real_stream",
         "rtsp://{host}:554/user={user}&password={pwd}&channel={ch}&stream=1.sdp?real_stream"),
        ("rtsp://{host}:554/user={user}_password={pwd}_channel={ch}_stream=0.sdp",
         "rtsp://{host}:554/user={user}_password={pwd}_channel={ch}_stream=1.sdp"),
        ("rtsp://{user}:{pwd}@{host}:554/cam/realmonitor?channel={ch}&subtype=0",
         "rtsp://{user}:{pwd}@{host}:554/cam/realmonitor?channel={ch}&subtype=1"),
    ]},
}
# Прочие китайские (страница входа «Web Viewer» и т. п.): форматы TVT, Uniview и распространённые общие
DVR_TYPES["Другой китайский (TVT, Uniview…)"] = {"channels": 16, "cands": [
    ("rtsp://{user}:{pwd}@{host}:554/chID={ch}&streamType=main&linkType=tcp",
     "rtsp://{user}:{pwd}@{host}:554/chID={ch}&streamType=sub&linkType=tcp"),
    ("rtsp://{user}:{pwd}@{host}:554/unicast/c{ch}/s0/live",
     "rtsp://{user}:{pwd}@{host}:554/unicast/c{ch}/s1/live"),
    ("rtsp://{user}:{pwd}@{host}:554/ch{ch:02d}/0",
     "rtsp://{user}:{pwd}@{host}:554/ch{ch:02d}/1"),
    ("rtsp://{user}:{pwd}@{host}:554/live/ch{ch}/main",
     "rtsp://{user}:{pwd}@{host}:554/live/ch{ch}/sub"),
]}
for _v in DVR_TYPES.values():
    _v["url_main"], _v["url_sub"] = _v["cands"][0]
DVR_TYPE_ALIASES = {"Китайский (Dahua/XM)": "Dahua"}      # старое название из прошлых версий
# служебные порты, по которым тип можно узнать, даже если веб-страница ничего не говорит
# 8000 сюда не входит: он открыт у многих производителей, не только у Hikvision
DVR_VENDOR_PORTS = [(34567, "XM / NETSurveillance"), (37777, "Dahua")]


def dvr_type_key(name):
    name = DVR_TYPE_ALIASES.get(name, name)
    return name if name in DVR_TYPES else "HiWatch / Hikvision"


def dvr_format_url(tpl, host, port, user, pwd, ch):
    """{user}/{pwd} — закодированные (для user:pwd@), {user_raw}/{pwd_raw} — как есть
    (для XM, где логин и пароль в пути), {ch} — номер канала с 1, {chz} — с 0."""
    import urllib.parse as _up
    return tpl.format(user=_up.quote(user or "", safe=""), pwd=_up.quote(pwd or "", safe=""),
                      user_raw=user or "", pwd_raw=pwd or "", host=host, ch=ch, chz=ch - 1
                      ).replace(":554/", ":%s/" % (port or "554"))


def _dvr_port_open(host, port, timeout=1.5):
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


DVR_PRESETS_FILE = os.path.join(BASE_DIR, "dvr_presets.json")


def detect_dvr_type(host, timeout=3):
    """Определяет производителя регистратора. -> ключ DVR_TYPES или None.
    Все проверки (страница на 80/443/8080 и служебные порты) идут одновременно,
    поэтому определение занимает не дольше ~timeout секунд.
    1) явные признаки на веб-странице (NETSurveillance → XM, Dahua, Hikvision, TVT/Uniview);
       общие слова вроде «dvr», «nvr», «web» НЕ учитываются — они есть почти у всех;
    2) если страница ничего не сказала — однозначные служебные порты (34567 XM, 37777 Dahua)."""
    import urllib.request, ssl as _ssl, concurrent.futures as _cf
    ctx = _ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = _ssl.CERT_NONE
    signs = [
        ("XM / NETSurveillance", ("netsurveillance", "xmeye", "xiongmai", "net surveillance", "cloud id", "xmcloud")),
        ("Dahua", ("dahua", "/rpc2", "rpc2_login", "dhvideowhmode", "jsbase", "web service</title>", "loginvalidate")),
        ("HiWatch / Hikvision", ("hikvision", "hiwatch", "doc/page/login", "isapi", "webcomponents", "hikconnect")),
        ("Другой китайский (TVT, Uniview…)", ("tvt", "nvms", "uniview", "unv ", "streamtype=")),
    ]

    def page(scheme, port):
        try:
            req = urllib.request.Request("%s://%s:%d/" % (scheme, host, port), headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx if scheme == "https" else None) as resp:
                return resp.read(16384).decode("utf-8", errors="replace").lower() + "\n" + str(resp.headers).lower()
        except Exception:
            return ""

    with _cf.ThreadPoolExecutor(max_workers=5) as ex:
        pages = [ex.submit(page, s, p) for s, p in (("http", 80), ("https", 443), ("http", 8080))]
        ports = [(key, ex.submit(_dvr_port_open, host, port, min(1.5, timeout))) for port, key in DVR_VENDOR_PORTS]
        for f in pages:
            text = f.result()
            for key, kws in signs:
                if text and any(k in text for k in kws):
                    return key
        for key, f in ports:
            if f.result():
                return key
    return None
def _dvr_probe_reason(err):
    e = (err or "").lower()
    if "401" in e or "unauthorized" in e:
        return "auth", "регистратор не принял логин или пароль (ошибка 401)"
    if "404" in e or "not found" in e or "454" in e or "session not found" in e:
        return "path", "регистратор не знает такого адреса потока"
    if "refused" in e:
        return "refused", "регистратор отказал в подключении по RTSP"
    if "timed out" in e or "timeout" in e:
        return "timeout", "регистратор не отвечает по RTSP"
    return "other", (err or "неизвестная ошибка").strip().splitlines()[-1][:120] if err else "неизвестная ошибка"


DVR_CMP_W, DVR_CMP_H = 64, 36
DVR_UNRELIABLE = "~кадр без ключевого"      # отметка: по такому кадру нельзя утверждать «каналы разные»


DVR_PROBE_BUDGET = 35.0        # сек — общий лимит подбора формата; дальше подключаемся лучшим найденным
DVR_RTSP_IO_TIMEOUT_US = 4000000   # сетевой таймаут внутри ffmpeg: молчащий регистратор не держит дольше 4 с


def _dvr_grab_small(ff, url, timeout=6, keyframe=True, fallback_timeout=4):
    """Один кадр потока в виде маленькой серой картинки DVR_CMP_W×DVR_CMP_H.
    keyframe=True — только ключевой (опорный) кадр: первые кадры после подключения посреди
    серии «изменений» бывают серой кашей, у каждого подключения своей, и сравнивать их
    бессмысленно. Если ключевого не дождались — повторяем без этого условия.
    -> (байты или None, текст ошибки)."""
    need = DVR_CMP_W * DVR_CMP_H
    tries = ((True, timeout), (False, fallback_timeout)) if keyframe else ((False, timeout),)
    err = ""
    for only_key, tmo in tries:
        if tmo <= 0.5:
            break
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-rtsp_transport", "tcp",
               "-timeout", str(DVR_RTSP_IO_TIMEOUT_US),
               "-analyzeduration", "1000000", "-probesize", "1000000"]
        if only_key:
            cmd += ["-skip_frame", "nokey"]
        cmd += ["-i", url, "-frames:v", "1", "-vf", "scale=%d:%d" % (DVR_CMP_W, DVR_CMP_H),
                "-f", "rawvideo", "-pix_fmt", "gray", "-"]
        try:
            r = subprocess.run(cmd, capture_output=True, timeout=tmo, creationflags=NO_WINDOW)
            if r.returncode == 0 and len(r.stdout or b"") >= need:
                # кадр без ожидания ключевого может оказаться «кашей» — помечаем его ненадёжным
                return r.stdout[:need], ("" if (only_key or not keyframe) else DVR_UNRELIABLE)
            err = (r.stderr or b"").decode("utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            err = "timed out"
        except Exception as e:
            err = str(e)
        if "401" in err or "404" in err or "refused" in err.lower() or "timed out" in err.lower() \
                or "timeout" in err.lower():
            break                  # отказ или молчание — дело не в ключевом кадре, повторять незачем
    return None, err


def _dvr_pool(f):
    """64×36 → 32×18 (среднее по квадратам 2×2): мелкие артефакты сжатия не мешают сравнению."""
    w, h = DVR_CMP_W, DVR_CMP_H
    return [(f[y * w + x] + f[y * w + x + 1] + f[(y + 1) * w + x] + f[(y + 1) * w + x + 1]) / 4.0
            for y in range(0, h - 1, 2) for x in range(0, w - 1, 2)]


def dvr_similarity(a, b):
    """Сходство кадров -1…1 (корреляция «геометрии» сцены). У одной камеры высокое, даже
    если по кадру ходят люди или меняется экспозиция; однотонные кадры сравниваются по яркости."""
    pa, pb = _dvr_pool(a), _dvr_pool(b)
    n = min(len(pa), len(pb))
    ma, mb = sum(pa[:n]) / n, sum(pb[:n]) / n
    da = [x - ma for x in pa[:n]]
    db = [y - mb for y in pb[:n]]
    va, vb = sum(x * x for x in da), sum(y * y for y in db)
    if va < 1e-6 or vb < 1e-6:
        return 1.0 if abs(ma - mb) <= 8 else 0.0
    return sum(x * y for x, y in zip(da, db)) / (va * vb) ** 0.5


def _dvr_frames_differ(a, b, same_corr=0.5):
    """Разные ли это камеры (см. dvr_similarity)."""
    if not a or not b:
        return True
    return dvr_similarity(a, b) < same_corr
# ── ONVIF: спросить у регистратора адреса потоков всех каналов ───────────
DVR_ONVIF_PORTS = (80, 8899, 8000, 8080, 2000)


def _onvif_call(url, body, user, pwd, timeout=4):
    """SOAP-запрос ONVIF (с WS-Security digest, а при отказе — без него). -> корень XML или None."""
    import urllib.request, base64, hashlib, datetime as _dt
    import xml.etree.ElementTree as ET

    def envelope(secure):
        head = ""
        if secure and user:
            nonce = os.urandom(16)
            created = _dt.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z")
            digest = base64.b64encode(hashlib.sha1(nonce + created.encode() + (pwd or "").encode()).digest()).decode()
            head = ('<Security s:mustUnderstand="1" xmlns="http://docs.oasis-open.org/wss/2004/01/'
                    'oasis-200401-wss-wssecurity-secext-1.0.xsd"><UsernameToken><Username>%s</Username>'
                    '<Password Type="http://docs.oasis-open.org/wss/2004/01/oasis-200401-wss-username-token-'
                    'profile-1.0#PasswordDigest">%s</Password><Nonce EncodingType="http://docs.oasis-open.org/wss/'
                    '2004/01/oasis-200401-wss-soap-message-security-1.0#Base64Binary">%s</Nonce><Created xmlns="http://'
                    'docs.oasis-open.org/wss/2004/01/oasis-200401-wss-wssecurity-utility-1.0.xsd">%s</Created>'
                    '</UsernameToken></Security>' % (_xml_escape(user), digest, base64.b64encode(nonce).decode(), created))
        return ('<?xml version="1.0" encoding="UTF-8"?><s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope">'
                '<s:Header>%s</s:Header><s:Body>%s</s:Body></s:Envelope>' % (head, body)).encode("utf-8")
    for secure in (True, False):
        try:
            req = urllib.request.Request(url, data=envelope(secure),
                                         headers={"Content-Type": "application/soap+xml; charset=utf-8"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                root = ET.fromstring(r.read())
            if not any(el.tag.endswith("Fault") for el in root.iter()):
                return root
        except Exception:
            continue
    return None


def _xml_escape(s):
    return (s or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _xml_find(root, name):
    return [el for el in root.iter() if el.tag.split("}")[-1] == name]


def _onvif_rehost(uri, host, port, user=None, pwd=None):
    """Адреса из ONVIF часто содержат внутренний IP регистратора — меняем на наш адрес
    (магазины видны через проброс портов) и при надобности добавляем логин:пароль."""
    import urllib.parse as up
    p = up.urlsplit(uri)
    cred = ""
    if user is not None:
        cred = "%s:%s@" % (up.quote(user, safe=""), up.quote(pwd or "", safe=""))
    netloc = "%s%s:%s" % (cred, host, port or p.port or 554)
    return up.urlunsplit((p.scheme or "rtsp", netloc, p.path, p.query, p.fragment))


def dvr_onvif_streams(host, user, pwd, rtsp_port="554", ports=DVR_ONVIF_PORTS):
    """-> список пар (основной, дополнительный) RTSP-адресов по каналам или []."""
    import urllib.parse as up
    cap_body = ('<GetCapabilities xmlns="http://www.onvif.org/ver10/device/wsdl">'
                '<Category>Media</Category></GetCapabilities>')
    for oport in ports:
        dev = "http://%s:%d/onvif/device_service" % (host, oport)
        root = _onvif_call(dev, cap_body, user, pwd, timeout=3)
        if root is None:
            continue
        media = None
        for x in _xml_find(root, "XAddr"):
            if x.text and "media" in x.text.lower():
                media = x.text.strip()
                break
        if not media:
            media = dev
        mp = up.urlsplit(media)
        media = up.urlunsplit(("http", "%s:%d" % (host, oport), mp.path or "/onvif/media_service", mp.query, ""))
        prof_root = _onvif_call(media, '<GetProfiles xmlns="http://www.onvif.org/ver10/media/wsdl"/>', user, pwd)
        if prof_root is None:
            continue
        groups, order = {}, []
        for prof in _xml_find(prof_root, "Profiles"):
            token = prof.get("token")
            src_el = [e for e in prof.iter() if e.tag.split("}")[-1] == "SourceToken"]
            source = src_el[0].text if src_el and src_el[0].text else token
            w = [e for e in prof.iter() if e.tag.split("}")[-1] == "Width"]
            width = int(w[0].text) if w and (w[0].text or "").isdigit() else 0
            if source not in groups:
                groups[source] = []
                order.append(source)
            groups[source].append((width, token))
        streams = []
        for source in order:
            profs = sorted(groups[source], reverse=True)
            uris = []
            for _w, token in (profs[0], profs[-1]):
                body = ('<GetStreamUri xmlns="http://www.onvif.org/ver10/media/wsdl"><StreamSetup>'
                        '<Stream xmlns="http://www.onvif.org/ver10/schema">RTP-Unicast</Stream>'
                        '<Transport xmlns="http://www.onvif.org/ver10/schema"><Protocol>RTSP</Protocol></Transport>'
                        '</StreamSetup><ProfileToken>%s</ProfileToken></GetStreamUri>' % _xml_escape(token))
                r = _onvif_call(media, body, user, pwd)
                u = [e.text for e in (_xml_find(r, "Uri") if r is not None else []) if e.text]
                uris.append(_onvif_rehost(u[0].strip(), host, rtsp_port, user, pwd) if u else None)
            if uris[0]:
                streams.append((uris[0], uris[1] or uris[0]))
        if streams:
            return streams
    return []


# Если тип по странице не понять (обычно «безымянные» китайские), сначала пробуем то,
# что им чаще всего подходит; формат Hikvision с нулём в номере канала — в конце.
DVR_GENERIC_ORDER = [("XM / NETSurveillance", 0), ("XM / NETSurveillance", 1), ("HiWatch / Hikvision", 1),
                     ("Dahua", 0), ("XM / NETSurveillance", 2), ("XM / NETSurveillance", 3),
                     ("Другой китайский (TVT, Uniview…)", 0), ("Другой китайский (TVT, Uniview…)", 1),
                     ("HiWatch / Hikvision", 0)]


DVR_LAST_FRAMES = []        # [(адрес, [(канал, кадр)…])] — что сравнивалось при подборе (для журнала)


def _dvr_check_channels(ff, ex, tpl, host, port, user, pwd, ch=1, deadline=None):
    """Различает ли адрес каналы. -> (исход, кадр канала 1, ошибка, отметка для журнала).
    «distinct» — каналы разные; «same» — везде одна картинка; «unknown» — сравнить не с чем
    (ответил только канал 1); «fail» — нет даже канала 1.
    Кадры каналов 1–3 берутся одновременно (ключевые); один повтор для канала 2, если не ответили
    ни 2, ни 3. Всё укладывается в deadline (time.monotonic()), чтобы подбор не тянулся минутами."""
    deadline = deadline or (time.monotonic() + 15)
    left = lambda: deadline - time.monotonic()
    url = lambda c: dvr_format_url(tpl, host, port, user, pwd, c)
    tmo = max(1.0, min(6.0, left()))
    jobs = {c: ex.submit(_dvr_grab_small, ff, url(c), tmo, True, min(4.0, max(0.0, left() - tmo)))
            for c in (ch, ch + 1, ch + 2)}
    got = {c: j.result() for c, j in jobs.items()}
    f1, e1 = got[ch]
    if f1 is None:
        return "fail", None, e1, "к%d нет" % ch
    unreliable = e1 == DVR_UNRELIABLE
    others = {c: got[c][0] for c in (ch + 1, ch + 2)}
    for c in (ch + 1, ch + 2):
        unreliable |= others[c] is not None and got[c][1] == DVR_UNRELIABLE
    if all(f is None for f in others.values()) and left() > 3:
        time.sleep(0.4)                     # регистратор мог не принять несколько подключений сразу
        f, e = _dvr_grab_small(ff, url(ch + 1), min(5.0, left()), True, 0)
        others[ch + 1] = f
        unreliable |= f is not None and e == DVR_UNRELIABLE
    seen = [(c, f) for c, f in sorted(others.items()) if f is not None]
    mark = "к%d ✓ " % ch + " ".join("к%d %s" % (c, "✓" if f is not None else "—") for c, f in sorted(others.items()))
    if seen:
        mark += " | сходство с к%d: " % ch + ", ".join("к%d %.2f" % (c, dvr_similarity(f1, f)) for c, f in seen)
    DVR_LAST_FRAMES.append(("%s" % _dvr_mask(url(ch), user, pwd), [(ch, f1)] + seen))
    del DVR_LAST_FRAMES[:-6]
    if not seen:
        return "unknown", f1, "", mark
    if any(_dvr_frames_differ(f1, f) for _c, f in seen):
        if unreliable:
            return "unknown", f1, "", mark + " | кадры без ключевого — не надёжно"
        return "distinct", f1, "", mark
    return "same", f1, "", mark


def _dvr_mask(url, user, pwd):
    """Адрес для журнала — без пароля."""
    import urllib.parse as up
    for s in {pwd or "", up.quote(pwd or "", safe="")}:
        if s:
            url = url.replace(s, "***")
    return url


def dvr_probe_stream(host, port, user, pwd, vendor=None, ch=1, prefer=None, progress=None, verified=False,
                     log=None, preferred_type=None, budget=DVR_PROBE_BUDGET, dvrip_ports=None, dvrip_pre=None):
    """Подбирает рабочий адрес потока. -> (тип, вариант, "" | "same" | "unverified") или (None, None, причина).
    1) запомненный и проверенный формат — сразу (с проверкой, что каналы разные);
    2) быстрый отсев: открывается ли поток канала 1 — по 3 формата одновременно, по ≤5 с;
    3) у открывшихся — сравнение каналов; первый с «каналы разные» и есть ответ;
    4) если время осталось — ONVIF. Всё вместе — не дольше budget секунд; когда время вышло,
       подключаемся лучшим найденным, а не ждём дальше.
    Порядок: запомненный → выбранный в списке тип → определённый по странице → остальные."""
    import concurrent.futures as _cf
    t0 = time.monotonic()
    deadline = t0 + budget
    left = lambda: deadline - time.monotonic()
    port = port or "554"
    say = progress or (lambda t: None)
    jlog = log if log is not None else []

    def note(name, url, result):
        jlog.append("%-34s %s\n      %s" % (name, result, _dvr_mask(url, user, pwd)))
    xm = "XM / NETSurveillance"
    dports = tuple(int(x) for x in (dvrip_ports or DVRIP_PORTS))
    dvrip_tried = [dvrip_pre is not None]
    dvrip_why = [dvrip_pre[1] if dvrip_pre else ""]

    def try_dvrip(ports=dports):
        if dvrip_pre is not None:                   # уже пробовали параллельно — второй вход не нужен
            return dvrip_pre[0], dvrip_pre[1]
        dvrip_tried[0] = True
        say("пробую протокол XM (DVRIP) на портах %s…" % ", ".join(map(str, ports)))
        p_d, info, why = dvr_dvrip_probe(host, user, pwd, ports=ports, log=jlog)
        dvrip_why[0] = why
        return p_d, why
    # запомненный DVRIP — сразу
    if prefer and prefer[0] == "DVRIP" and verified and dvrip_pre is None:
        pp = int(prefer[1])
        p_d, _why = try_dvrip((pp,) + tuple(x for x in dports if x != pp) if pp in dports else dports)
        if p_d:
            jlog.append("подбор занял %.1f с" % (time.monotonic() - t0))
            return "DVRIP", p_d, ""
        if "XM ответил" in (_why or ""):           # XM на месте, но вход не принят — не повторяем попытки
            return None, None, "по протоколу XM (DVRIP) %s" % _why
    rtsp_open = _dvr_port_open(host, port, timeout=2.5)
    # XM без RTSP (частый случай: 554 закрыт, проброшен 8000) — сразу их собственный протокол
    if not rtsp_open or vendor == xm or preferred_type == xm:
        p_d, why = try_dvrip()
        if p_d:
            jlog.append("подбор занял %.1f с" % (time.monotonic() - t0))
            return "DVRIP", p_d, ""
        if not rtsp_open:
            return None, None, ("порт RTSP %s закрыт, а по протоколу XM (DVRIP) не вышло: %s. Проверь логин и пароль, "
                                "что регистратор включён и что проброшен порт %s" % (
                                    port, why, " или ".join(map(str, dports))))
    ff = _find_ffmpeg()
    if not ff:
        return None, None, "не найден ffmpeg"
    if prefer and prefer[0] == "ONVIF" and isinstance(prefer[1], list) and prefer[1] and verified:
        say("проверяю запомненные адреса ONVIF…")
        f1, _err = _dvr_grab_small(ff, prefer[1][0][1])
        if f1 is not None:
            return "ONVIF", prefer[1], ""
    ok_prefer = prefer and prefer[0] in DVR_TYPES and isinstance(prefer[1], int) \
        and prefer[1] < len(DVR_TYPES[prefer[0]]["cands"])
    if ok_prefer and verified:
        say("проверяю запомненный формат…")
        sub_tpl = DVR_TYPES[prefer[0]]["cands"][prefer[1]][1]
        # каналы уже сравнивались при первом подключении — сейчас достаточно, что поток открывается
        f1, _err = _dvr_grab_small(ff, dvr_format_url(sub_tpl, host, port, user, pwd, ch), 5.0, keyframe=False)
        if f1 is not None:
            note("запомнено: %s, вар. %d" % (prefer[0], prefer[1] + 1),
                 dvr_format_url(sub_tpl, host, port, user, pwd, ch), "открывается — беру сразу")
            jlog.append("подбор занял %.1f с" % (time.monotonic() - t0))
            return prefer[0], prefer[1], ""
        with _cf.ThreadPoolExecutor(max_workers=3) as ex:
            res, _f1, _err, mark = _dvr_check_channels(ff, ex, sub_tpl, host, port, user, pwd, ch,
                                                       deadline=time.monotonic() + 12)
        note("запомнено: %s, вар. %d" % (prefer[0], prefer[1] + 1), dvr_format_url(sub_tpl, host, port, user, pwd, ch),
             {"distinct": "OK, каналы разные", "same": "на всех каналах одна картинка — забываю",
              "unknown": "проверить различие каналов не удалось — подбираю заново", "fail": "не отвечает"}[res] + "  [%s]" % mark)
        if res == "distinct":
            return prefer[0], prefer[1], ""
        ok_prefer = res != "fail"           # «одна картинка»/«не проверено» — всё же кандидат, но не первый
    # порядок перебора
    order = []
    if ok_prefer:
        order.append(tuple(prefer))
    for v in (preferred_type, vendor):
        if v in DVR_TYPES:
            order += [(v, i) for i in range(len(DVR_TYPES[v]["cands"]))]
    if vendor not in DVR_TYPES:
        order += DVR_GENERIC_ORDER
    for v in DVR_TYPES:
        order += [(v, i) for i in range(len(DVR_TYPES[v]["cands"]))]
    seen_set, uniq = set(), []
    for x in order:
        if x not in seen_set:
            seen_set.add(x); uniq.append(x)
    # тройками: быстро проверяем, открывается ли канал 1, и сразу сравниваем каналы у открывшихся;
    # нашёлся формат с разными каналами — готово, остальные форматы не трогаем
    opened, worst = [], None
    fallback = unverified = None
    rank = {"auth": 4, "path": 3, "refused": 2, "timeout": 1, "other": 0}

    def quick(vi):
        v, i = vi
        if left() < 2:
            return vi, None, "timed out"
        url = dvr_format_url(DVR_TYPES[v]["cands"][i][1], host, port, user, pwd, ch)
        f, err = _dvr_grab_small(ff, url, min(5.0, left()), keyframe=False)
        return vi, f, err
    with _cf.ThreadPoolExecutor(max_workers=3) as ex:
        for k in range(0, len(uniq), 3):
            if left() < 4:
                jlog.append("время подбора вышло — беру лучшее из найденного")
                break
            batch = uniq[k:k + 3]
            say("проверяю форматы %d–%d из %d…" % (k + 1, k + len(batch), len(uniq)))
            fresh = []
            for (v, i), f, err in ex.map(quick, batch):
                u1 = dvr_format_url(DVR_TYPES[v]["cands"][i][1], host, port, user, pwd, ch)
                if f is not None:
                    fresh.append((v, i)); opened.append((v, i))
                    note("%s, вар. %d" % (v, i + 1), u1, "открывается")
                else:
                    kind, text = _dvr_probe_reason(err)
                    note("%s, вар. %d" % (v, i + 1), u1, "нет: %s" % text)
                    if worst is None or rank[kind] > rank[worst[0]]:
                        worst = (kind, text)
            for v, i in fresh:
                if left() < 4:
                    break
                say("сравниваю каналы: %s, вариант %d…" % (v, i + 1))
                sub_tpl = DVR_TYPES[v]["cands"][i][1]
                res, f1, err, mark = _dvr_check_channels(ff, ex, sub_tpl, host, port, user, pwd, ch,
                                                         deadline=min(deadline, time.monotonic() + 12))
                u1 = dvr_format_url(sub_tpl, host, port, user, pwd, ch)
                if res == "distinct":
                    note("%s, вар. %d" % (v, i + 1), u1, "OK — каналы разные  [%s]" % mark)
                    jlog.append("подбор занял %.1f с" % (time.monotonic() - t0))
                    return v, i, ""
                if res == "same":
                    note("%s, вар. %d" % (v, i + 1), u1, "видео есть, но на всех каналах одна картинка  [%s]" % mark)
                    fallback = fallback or (v, i)
                else:
                    note("%s, вар. %d" % (v, i + 1), u1, "видео есть, различие каналов проверить не удалось  [%s]" % mark)
                    unverified = unverified or (v, i)
    if not unverified and not fallback and opened:
        unverified = opened[0]                 # время вышло до проверки — но поток открывался
    # ONVIF — если осталось время и подходящего формата так и нет
    if left() > 10:
        say("спрашиваю адреса каналов у регистратора (ONVIF)…")
        streams = dvr_onvif_streams(host, user, pwd, port)
        jlog.append("ONVIF: %s" % (("получено каналов: %d" % len(streams)) if streams else
                                   "регистратор не ответил (порты %s)" % ", ".join(map(str, DVR_ONVIF_PORTS))))
        if streams and left() > 4:
            g1, _e = _dvr_grab_small(ff, streams[0][1], min(6.0, left()))
            rest = [g for g in (_dvr_grab_small(ff, s[1], min(6.0, left()))[0] for s in streams[1:3]) if g is not None]
            if g1 is not None and (not rest or any(_dvr_frames_differ(g1, g) for g in rest)):
                return "ONVIF", [list(s) for s in streams], ""
    # RTSP ничего не дал — последняя попытка: протокол XM (вдруг это XM с неизвестным форматом RTSP)
    if not unverified and not fallback and not dvrip_tried[0] and left() > 3:
        p_d, _why = try_dvrip()
        if p_d:
            jlog.append("подбор занял %.1f с" % (time.monotonic() - t0))
            return "DVRIP", p_d, ""
    jlog.append("подбор занял %.1f с" % (time.monotonic() - t0))
    if unverified:
        return unverified[0], unverified[1], "unverified"
    if fallback:
        return fallback[0], fallback[1], "same"
    return None, None, worst[1] if worst else "не удалось подключиться"


def load_dvr_presets():
    try:
        with open(DVR_PRESETS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return []


def save_dvr_presets(data):
    try:
        with open(DVR_PRESETS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.error("dvr_presets save: %s", e)


# ── Архив регистратора: поиск и скачивание записей ──────────────────────
DVR_ARCHIVE_DIR = os.path.join(BASE_DIR, "dvr_archive")


def _dvr_ensure_archive_dir():
    try:
        os.makedirs(DVR_ARCHIVE_DIR, exist_ok=True)
    except Exception:
        pass


def _build_digest_opener(host, user, pwd, port=80, scheme="http"):
    """Opener с поддержкой и Digest, и Basic авторизации (Hikvision/HiWatch
    используют Digest, но некоторые прошивки — Basic)."""
    import urllib.request as _ur
    pwd_mgr = _ur.HTTPPasswordMgrWithDefaultRealm()
    base_url = "%s://%s:%d" % (scheme, host, port)
    pwd_mgr.add_password(None, base_url, user, pwd)
    digest_handler = _ur.HTTPDigestAuthHandler(pwd_mgr)
    basic_handler  = _ur.HTTPBasicAuthHandler(pwd_mgr)
    return _ur.build_opener(digest_handler, basic_handler)

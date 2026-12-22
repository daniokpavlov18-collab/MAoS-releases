# -*- coding: utf-8 -*-
# MAoS · модуль «routers» — роутеры ASUS/MikroTik/Hongdian, окно линии.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class _RouterDetectWorker(QObject):
    """
    Определяет тип роутера по HTTP-ответу.
    Логика:
      - GET http://rt{num}/  → если в итоговом URL есть /gui/login.cgi → Hongdian
      - GET http://rt{num}/  → если в теле есть 'RouterOS'             → MikroTik
      - GET http://rt{num}:8080 → любой ответ (401/200)                → ASUS
      - Иначе → unknown
    """
    result = pyqtSignal(str, str)   # (тип, url)

    def __init__(self, num: str):
        super().__init__()
        self._num = num

    @staticmethod
    def _fetch(url: str, timeout: int = 4):
        """GET запрос. Возвращает (final_url, title, body, server_header, err_str)."""
        import urllib.request as _ur
        import re as _re
        try:
            req = _ur.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            resp = _ur.urlopen(req, timeout=timeout)
            final_url = resp.geturl()
            server    = resp.headers.get("Server", "")
            body = resp.read(8192).decode("utf-8", errors="ignore")
            resp.close()
            m = _re.search(r"<title[^>]*>(.*?)</title>", body, _re.IGNORECASE | _re.DOTALL)
            title = m.group(1).strip() if m else ""
            return final_url, title, body, server, ""
        except Exception as e:
            return url, "", "", "", str(e)

    def run(self):
        num  = self._num
        base = "http://rt%s" % num

        # ── 1. Пробуем порт 80 ───────────────────────────────────────
        final_url, title, body, server, err = self._fetch(base + "/", timeout=4)
        tl = title.lower()
        bl = body.lower()

        if not err:
            # Hongdian: Server: lighttpd ИЛИ редирект на /gui/login.cgi в теле
            if ("lighttpd" in server.lower()
                    or "gui/login.cgi" in bl
                    or "hongdian" in bl
                    or "4g/5g" in tl):
                self.result.emit("hongdian", base + "/")
                return
            if "routeros" in tl or "webfig" in tl or "routeros" in bl:
                self.result.emit("mikrotik", base + "/")
                return

        # ── 2. Пробуем порт 8080 (ASUS) ─────────────────────────────
        _, _, _, _, err8080 = self._fetch(base + ":8080", timeout=3)
        if not err8080 or "401" in err8080:
            self.result.emit("asus", base + ":8080")
            return

        # ── 3. Порт 80 ответил, но тип неизвестен ───────────────────
        if not err:
            self.result.emit("unknown", base + "/")
            return

        # ── 4. Совсем недоступен ─────────────────────────────────────
        self.result.emit("unknown", base + "/")


class _AsusWorker(QObject):
    """Получает данные с ASUS (Tomato) роутера через Basic Auth + update.cgi."""
    result = pyqtSignal(dict)

    def __init__(self, num, login, password, reboot=False):
        super().__init__()
        self._num      = num
        self._login    = login
        self._password = password
        self._reboot   = reboot

    def run(self):
        import urllib.request as _ur
        import urllib.parse   as _up
        import re as _re

        base = "http://rt%s:8080" % self._num

        # Basic Auth через менеджер паролей — urllib сам обработает 401
        pwd_mgr = _ur.HTTPPasswordMgrWithDefaultRealm()
        pwd_mgr.add_password(None, base, self._login, self._password)
        opener = _ur.build_opener(_ur.HTTPBasicAuthHandler(pwd_mgr))

        def _get(url):
            resp = opener.open(url, timeout=8)
            body = resp.read().decode("utf-8", errors="ignore")
            resp.close()
            return body

        def _post(url, data):
            req = _ur.Request(url, data=data.encode(), headers={
                "Content-Type": "text/plain;charset=UTF-8",
                "Referer":      base + "/",
                "Origin":       base,
                "User-Agent":   "Mozilla/5.0",
            })
            resp = opener.open(req, timeout=8)
            body = resp.read().decode("utf-8", errors="ignore")
            resp.close()
            return body

        def _js_val(text, key):
            m = _re.search(r"['\"]?" + re.escape(key) + r"['\"]?\s*:\s*['\"]?([^,'\"}\n]+)", text)
            return m.group(1).strip().rstrip("'\"") if m else ""

        try:
            import re
            import logging as _log

            _log.warning("ASUS connecting to %r", base)

            if self._reboot:
                body = _get(base + "/index.asp")
                http_id = ""
                for pat in [r"TID[a-f0-9]{16,}", r"_http_id=([A-Za-z0-9]+)"]:
                    m = _re.search(pat, body)
                    if m:
                        http_id = m.group(1) if m.lastindex else m.group(0)
                        break
                try:
                    import urllib.parse as _up2
                    reboot_data = _up2.urlencode({
                        "_reboot":  "1",
                        "_commit":  "0",
                        "_nvset":   "0",
                        "_http_id": http_id,
                    })
                    req_r = _ur.Request(
                        base + "/tomato.cgi",
                        data=reboot_data.encode(),
                        headers={
                            "Content-Type": "application/x-www-form-urlencoded",
                            "Referer":      base + "/",
                            "Origin":       base,
                            "User-Agent":   "Mozilla/5.0",
                        }
                    )
                    opener.open(req_r, timeout=8).read()
                except Exception:
                    pass
                self.result.emit({})
                return

            # Получаем данные через update.cgi
            _log.warning("ASUS fetching index.asp")
            body = _get(base + "/index.asp")
            _log.warning("ASUS index.asp ok, len=%d", len(body))
            # Ищем http_id разными способами
            http_id = ""
            for pat in [
                r"http_id['\"]?\s*:\s*['\"]([^'\"]+)['\"]",
                r"TID[a-f0-9]{16,}",
                r"_http_id=([A-Za-z0-9]+)",
            ]:
                m = _re.search(pat, body)
                if m:
                    http_id = m.group(1) if m.lastindex else m.group(0)
                    break
            _log.warning("ASUS http_id: %r, body snippet: %r",
                         http_id,
                         body[body.find("http_id")-10:body.find("http_id")+60] if "http_id" in body else body[:300])

            _log.warning("ASUS fetching status-data.jsx")
            upd = _post(base + "/status-data.jsx", "_http_id=" + http_id)
            _log.warning("ASUS status-data.jsx ok, len=%d", len(upd))

            # Парсим uptime
            m = _re.search(r"uptime_s\s*:\s*'([^']+)'", upd)
            uptime = m.group(1) if m else "—"

            # CPU %
            m_loads = _re.search(r"loads\s*:\s*\[(\d+),\s*(\d+),\s*(\d+)\]", upd)
            cpu = "%.1f%%" % (int(m_loads.group(1)) / 65536.0) if m_loads else "—"

            # RAM
            m_tot = _re.search(r"totalram\s*:\s*(\d+)", upd)
            m_fre = _re.search(r"totalfreeram\s*:\s*(\d+)", upd)
            if m_tot and m_fre:
                total = int(m_tot.group(1))
                free  = int(m_fre.group(1))
                used_mb  = (total - free) / 1024 / 1024
                total_mb = total / 1024 / 1024
                ram = "%.0f / %.0f MB" % (used_mb, total_mb)
            else:
                ram = "—"

            # WAN IP (внешний)
            m_wan = _re.search(r"'wan_ipaddr'\s*:\s*'([^']+)'", upd)
            ext_ip = m_wan.group(1) if m_wan else ""

            # WAN маска и шлюз
            m_wmask = _re.search(r"'wan_netmask'\s*:\s*'([^']+)'", upd)
            m_wgw   = _re.search(r"'wan_gateway'\s*:\s*'([^']+)'", upd)
            wan_mask = m_wmask.group(1) if m_wmask else "—"
            wan_gw   = m_wgw.group(1)   if m_wgw   else "—"
            # DNS — массив: dns = ['1.2.3.4:53','5.6.7.8:53']
            dns_parts = _re.findall(r"'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})(?::\d+)?'", upd)
            # Фильтруем — берём только из блока dns = [...]
            m_dns_block = _re.search(r"dns\s*=\s*\[([^\]]+)\]", upd)
            if m_dns_block:
                dns_parts = _re.findall(r"'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})(?::\d+)?'", m_dns_block.group(1))
            wan_dns1 = dns_parts[0] if len(dns_parts) > 0 else "—"
            wan_dns2 = dns_parts[1] if len(dns_parts) > 1 else "—"

            # LAN IP (внутренний)
            m_lan = _re.search(r"'lan_ipaddr'\s*:\s*'([^']+)'", upd)
            int_ip = m_lan.group(1) if m_lan else ""

            self.result.emit({
                "uptime":   uptime,
                "cpu":      cpu,
                "ram":      ram,
                "int_ip":   int_ip,
                "ext_ip":   ext_ip,
                "wan_mask": wan_mask,
                "wan_gw":   wan_gw,
                "wan_dns1": wan_dns1,
                "wan_dns2": wan_dns2,
            })

        except Exception as e:
            import logging as _log
            _log.warning("ASUS exception: %r", str(e))
            self.result.emit({"error": str(e)})


class _MikroTikWorker(QObject):
    """Получает данные с MikroTik через RouterOS API (порт 8778, без зависимостей)."""
    result = pyqtSignal(dict)

    def __init__(self, num, login, password, reboot=False):
        super().__init__()
        self._num      = num
        self._login    = login
        self._password = password
        self._reboot   = reboot

    # ── RouterOS API протокол ────────────────────────────────────────
    @staticmethod
    def _encode_word(word):
        w = word.encode("utf-8")
        l = len(w)
        if l < 0x80:
            return bytes([l]) + w
        elif l < 0x4000:
            l |= 0x8000
            return bytes([(l >> 8) & 0xFF, l & 0xFF]) + w
        else:
            l |= 0xC00000
            return bytes([(l >> 16) & 0xFF, (l >> 8) & 0xFF, l & 0xFF]) + w

    @staticmethod
    def _encode_sentence(words):
        return b"".join(_MikroTikWorker._encode_word(w) for w in words) + b"\x00"

    @staticmethod
    def _read_word(sock):
        b = sock.recv(1)
        if not b: return None
        l = b[0]
        if l == 0: return ""
        if l & 0x80:
            if l & 0x40:
                extra = sock.recv(2)
                l = ((l & 0x3F) << 16) | (extra[0] << 8) | extra[1]
            else:
                extra = sock.recv(1)
                l = ((l & 0x7F) << 8) | extra[0]
        data = b""
        while len(data) < l:
            chunk = sock.recv(l - len(data))
            if not chunk: break
            data += chunk
        return data.decode("utf-8", errors="ignore")

    @staticmethod
    def _read_sentence(sock):
        words = []
        while True:
            w = _MikroTikWorker._read_word(sock)
            if w is None or w == "": break
            words.append(w)
        return words

    @staticmethod
    def _cmd(sock, *words):
        sock.sendall(_MikroTikWorker._encode_sentence(list(words)))
        resp = []
        while True:
            s = _MikroTikWorker._read_sentence(sock)
            if not s: break
            resp.append(s)
            if s and s[0] in ("!done", "!trap", "!fatal"): break
        return resp

    @staticmethod
    def _parse(sentences):
        rows = []
        for s in sentences:
            if not s or s[0] != "!re": continue
            row = {}
            for w in s[1:]:
                if w.startswith("="):
                    parts = w[1:].split("=", 1)
                    if len(parts) == 2:
                        row[parts[0]] = parts[1]
            rows.append(row)
        return rows

    @staticmethod
    def _fmt_bytes(b_str):
        try:
            v = int(b_str)
            if v >= 1024*1024: return "%.1f Mb/s" % (v / 1024 / 1024)
            if v >= 1024: return "%.0f Kb/s" % (v / 1024)
            return "%d b/s" % v
        except Exception:
            return b_str

    def run(self):
        import socket as _sock
        import hashlib as _md5
        import logging as _log

        host = "rt%s" % self._num
        port = 8778

        try:
            s = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
            s.settimeout(8)
            s.connect((host, port))

            # ── Логин ─────────────────────────────────────────────────
            # Получаем challenge
            resp = self._cmd(s, "/login")
            import logging as _log
            _log.warning("MT login resp: %r", resp)
            challenge = ""
            for sentence in resp:
                for w in sentence:
                    if w.startswith("=ret="):
                        challenge = w[5:]
            _log.warning("MT challenge: %r", challenge)

            if challenge:
                # MD5 auth (RouterOS v6)
                import binascii
                ch_bytes = binascii.unhexlify(challenge)
                md5 = _md5.md5()
                md5.update(b"\x00" + self._password.encode("utf-8") + ch_bytes)
                response = "00" + md5.hexdigest()
                _log.warning("MT sending MD5: name=%r", self._login)
                resp2 = self._cmd(s, "/login",
                                  "=name=" + self._login,
                                  "=response=" + response)
                # Если MD5 не прошёл — переоткрываем сокет и пробуем plain
                failed = any(sen[0] == "!trap" for sen in resp2 if sen)
                if failed:
                    _log.warning("MT MD5 failed, trying plain auth on new connection")
                    s.close()
                    s = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
                    s.settimeout(8)
                    s.connect((host, port))
                    # plain login — сразу с паролем без challenge
                    resp2 = self._cmd(s, "/login",
                                      "=name=" + self._login,
                                      "=password=" + self._password)
                    _log.warning("MT plain auth resp: %r", resp2)
            else:
                # Plain auth (RouterOS v7)
                resp2 = self._cmd(s, "/login",
                                  "=name=" + self._login,
                                  "=password=" + self._password)

            # Проверяем успех
            _log.warning("MT auth resp: %r", resp2)
            for sentence in resp2:
                if sentence and sentence[0] == "!trap":
                    s.close()
                    self.result.emit({"error": "Неверный логин или пароль"})
                    return

            if self._reboot:
                try:
                    self._cmd(s, "/system/reboot")
                except Exception:
                    pass  # роутер рвёт соединение — это нормально
                s.close()
                self.result.emit({})
                return

            # ── System resource ───────────────────────────────────────
            res = self._parse(self._cmd(s, "/system/resource/print"))
            r = res[0] if res else {}
            uptime  = r.get("uptime", "—")
            cpu     = r.get("cpu-load", "—") + "%" if r.get("cpu-load") else "—"
            total   = int(r.get("total-memory", 0))
            free    = int(r.get("free-memory", 0))
            ram     = "%.0f%%" % ((total - free) / total * 100) if total else "—"

            # ── WAN интерфейс (ether1 или первый WAN) ─────────────────
            ifaces = self._parse(self._cmd(s, "/interface/print"))
            wan_if = ""
            for ifc in ifaces:
                name = ifc.get("name", "")
                if name.startswith("ether1") or name.lower() in ("wan", "ether1"):
                    wan_if = name
                    break
            if not wan_if and ifaces:
                wan_if = ifaces[0].get("name", "")

            wan_tx = wan_rx = "—"
            wan_ip = wan_mask = wan_gw = "—"
            if wan_if:
                traf = self._parse(self._cmd(s,
                    "/interface/monitor-traffic",
                    "=interface=" + wan_if,
                    "=once="))
                if traf:
                    wan_tx = self._fmt_bytes(traf[0].get("tx-bits-per-second", "0"))
                    wan_rx = self._fmt_bytes(traf[0].get("rx-bits-per-second", "0"))

                # IP адрес и маска WAN интерфейса
                addrs = self._parse(self._cmd(s, "/ip/address/print"))
                for addr in addrs:
                    if addr.get("interface", "") == wan_if:
                        cidr = addr.get("address", "")  # формат: 1.2.3.4/24
                        if "/" in cidr:
                            wan_ip = cidr.split("/")[0]
                            prefix = int(cidr.split("/")[1])
                            # конвертируем prefix в маску
                            mask_int = (0xFFFFFFFF << (32 - prefix)) & 0xFFFFFFFF
                            wan_mask = "%d.%d.%d.%d" % (
                                (mask_int >> 24) & 0xFF, (mask_int >> 16) & 0xFF,
                                (mask_int >> 8) & 0xFF, mask_int & 0xFF)
                        break

            # Шлюз из таблицы маршрутов
            routes = self._parse(self._cmd(s, "/ip/route/print"))
            for route in routes:
                if route.get("dst-address", "") in ("0.0.0.0/0", "0.0.0.0"):
                    wan_gw = route.get("gateway", "—")
                    break

            # DNS серверы
            wan_dns1 = wan_dns2 = "—"
            try:
                dns_rows = self._parse(self._cmd(s, "/ip/dns/print"))
                if dns_rows:
                    servers = dns_rows[0].get("servers", "")
                    dns_list = [d.strip() for d in servers.split(",") if d.strip()]
                    if len(dns_list) > 0: wan_dns1 = dns_list[0]
                    if len(dns_list) > 1: wan_dns2 = dns_list[1]
            except Exception:
                pass

            s.close()
            self.result.emit({
                "uptime":   uptime,
                "cpu":      cpu,
                "ram":      ram,
                "wan_tx":   wan_tx,
                "wan_rx":   wan_rx,
                "wan_ip":   wan_ip,
                "wan_mask": wan_mask,
                "wan_gw":   wan_gw,
                "wan_dns1": wan_dns1,
                "wan_dns2": wan_dns2,
            })

        except Exception as e:
            err = str(e)
            if self._reboot and ("timed out" in err.lower() or "reset" in err.lower() or "forcibly closed" in err.lower()):
                self.result.emit({})
            else:
                self.result.emit({"error": err})


class _HongdianWorker(QObject):
    """Получает uptime и трафик с Hongdian роутера."""
    result         = pyqtSignal(dict)
    token_updated  = pyqtSignal(str)
    opener_updated = pyqtSignal(object)

    def __init__(self, num, login, password, token="", opener=None):
        super().__init__()
        self._num      = num
        self._login_u  = login
        self._password = password
        self._token    = token
        self._opener   = opener

    @staticmethod
    def _is_login_page(html: str) -> bool:
        """True, если вместо данных роутер вернул страницу авторизации
        (значит текущая сессия/кука уже не действительна)."""
        hl = (html or "").lower()
        return ("gui/login.cgi" in hl
                or 'name="passwd"' in hl
                or "name='passwd'" in hl)

    @staticmethod
    def _login(base, login, password):
        """POST логин, вручную забираем куку. Возвращает opener."""
        import urllib.request as _ur
        import urllib.parse   as _up
        import http.cookiejar as _cj
        import re as _re
        import logging as _log

        jar = _cj.CookieJar()
        opener = _ur.build_opener(_ur.HTTPCookieProcessor(jar))

        data = _up.urlencode({
            "auth_mode":    "local",
            "user":         login,
            "login_status": "-6",
            "passwd":       password,
        }).encode()
        req = _ur.Request(
            base + "/gui/login.cgi", data=data,
            headers={
                "User-Agent":   "Mozilla/5.0",
                "Content-Type": "application/x-www-form-urlencoded",
                "Referer":      base + "/gui/login.cgi",
            }
        )
        resp = opener.open(req, timeout=6)
        body = resp.read().decode("utf-8", errors="ignore")
        set_cookie = resp.headers.get("Set-Cookie", "")
        resp.close()


        m = _re.search(r'authentication=([a-f0-9]+)', set_cookie)
        if m:
            cookie = _cj.Cookie(
                version=0, name="authentication", value=m.group(1),
                port=None, port_specified=False,
                domain=base.replace("http://", "").split("/")[0],
                domain_specified=False, domain_initial_dot=False,
                path="/gui/", path_specified=True,
                secure=False, expires=None, discard=True,
                comment=None, comment_url=None, rest={}
            )
            jar.set_cookie(cookie)
            return opener

        raise Exception("Авторизация не прошла — Set-Cookie не получена")

    def run(self):
        import urllib.request as _ur
        import re as _re

        base = "http://rt%s" % self._num

        try:
            opener = self._opener
            html   = None

            if opener is not None:
                # Уже есть открытая сессия — проверяем, что она ещё жива.
                # На Hongdian разрешена только 1 сессия: если сюда кто-то
                # зашёл напрямую в веб-морду, наша кука станет невалидной.
                # В этом случае НЕЛЬЗЯ тут же перелогиниваться — это опять
                # выкинет человека, и получится бесконечный пинг-понг раз
                # в 30 секунд. Вместо этого уступаем сессию.
                try:
                    resp_try = opener.open(base + "/gui/status_main.cgi", timeout=6)
                    html_try = resp_try.read().decode("utf-8", errors="ignore")
                    resp_try.close()
                    if self._is_login_page(html_try):
                        self.result.emit({"session_taken": True})
                        return
                    html = html_try
                except Exception:
                    # Транспортная ошибка (не обязательно перехват сессии) —
                    # пробуем честно перелогиниться.
                    opener = None

            if opener is None:
                opener = self._login(base, self._login_u, self._password)
                resp2 = opener.open(base + "/gui/status_main.cgi", timeout=6)
                html  = resp2.read().decode("utf-8", errors="ignore")
                resp2.close()

            # Отдаём рабочий opener наверх, чтобы в следующий раз
            # использовать эту же сессию, а не логиниться заново.
            self.opener_updated.emit(opener)

            uptime = "—"
            m = _re.search(
                r'Capture\(sms\.oline_time\)[^<]*</script>\s*</div>\s*([^\n<]+)',
                html, _re.IGNORECASE
            )
            if m:
                uptime = m.group(1).strip()

            # ── WAN IP, маска, шлюз из status_wan.cgi ────────────────
            wan_ip  = "—"; wan_mask = "—"; wan_gw = "—"
            wan_dns1 = "—"; wan_dns2 = "—"
            try:
                resp_wan = opener.open(base + "/gui/status_wan.cgi", timeout=6)
                wan_html = resp_wan.read().decode("utf-8", errors="ignore")
                resp_wan.close()

                # Значения идут в div.setting → текстовый узел после div.label
                # Структура: <div class="setting"><div class="label">...</div>ЗНАЧЕНИЕ</div>
                vals = _re.findall(
                    r'<div class="setting">\s*<div class="label">.*?</div>\s*([^<\n]+)',
                    wan_html, _re.DOTALL
                )
                # vals[0]=статус(Enable), vals[1]=тип(static IP),
                # vals[2]=IP, vals[3]=маска, vals[4]=MAC
                clean = [v.strip() for v in vals]
                if len(clean) > 2:
                    wan_ip   = clean[2] if clean[2] else "—"
                if len(clean) > 3:
                    wan_mask = clean[3] if clean[3] else "—"
                # Шлюз из route_table.cgi
                try:
                    resp_rt = opener.open(base + "/gui/route_table.cgi", timeout=6)
                    rt_html = resp_rt.read().decode("utf-8", errors="ignore")
                    resp_rt.close()
                    m_gw = _re.search(
                        r'0\.0\.0\.0[^0-9]+0\.0\.0\.0[^0-9]+'
                        r'([1-9][0-9]{0,2}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})',
                        rt_html
                    )
                    if not m_gw:
                        m_gw = _re.search(
                            r'>0\.0\.0\.0<[^>]+>[^<]*<[^>]+>'
                            r'([1-9][0-9]{0,2}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3})',
                            rt_html
                        )
                    if m_gw:
                        wan_gw = m_gw.group(1)
                except Exception:
                    pass
                # DNS из dns.cgi
                try:
                    dns_html = opener.open(base + "/gui/dns.cgi", timeout=6).read().decode("utf-8", errors="ignore")
                    m_d1 = _re.search(r'name="route_dns1"\s+value="([0-9.]+)"', dns_html)
                    m_d2 = _re.search(r'name="route_dns2"\s+value="([0-9.]+)"', dns_html)
                    if m_d1: wan_dns1 = m_d1.group(1)
                    if m_d2: wan_dns2 = m_d2.group(1)
                except Exception:
                    pass
            except Exception:
                pass

            # ── Токен из files.cgi ────────────────────────────────────
            token = self._token
            if not token:
                html_f = opener.open(base + "/gui/files.cgi", timeout=6).read().decode("utf-8", errors="ignore")
                m_tok = _re.search(r'name=["\']?tokenKey["\']?\s+value=["\']([^"\'>\ s]+)["\']?', html_f)
                if m_tok:
                    token = m_tok.group(1)
                    self.token_updated.emit(token)

            # ── Трафик из traffic_statistics.cgi ─────────────────────
            import urllib.parse as _up
            traf_data = _up.urlencode({
                "ajax_query_status": "1",
                "change_status":     "1",
            }).encode()
            req3 = _ur.Request(
                base + "/gui/traffic_statistics.cgi",
                data=traf_data,
                headers={"User-Agent": "Mozilla/5.0",
                         "X-Requested-With": "XMLHttpRequest",
                         "Content-Type": "application/x-www-form-urlencoded"}
            )
            raw = opener.open(req3, timeout=6).read().decode("utf-8", errors="ignore")

            import json as _json
            try:
                j = _json.loads(raw)
            except Exception:
                j = {}

            result = {"uptime": uptime, "_token": token,
                      "wan_ip": wan_ip, "wan_mask": wan_mask, "wan_gw": wan_gw,
                      "wan_dns1": wan_dns1, "wan_dns2": wan_dns2}
            for iface, prefix in [("wan", "1"), ("lan", "3")]:
                for i, (ki, vi) in enumerate([(0, 1), (4, 5), (8, 9)]):
                    result["%s_up_%d" % (iface, i)] = j.get("calc_data%s%d" % (prefix, ki), "0")
                    result["%s_dn_%d" % (iface, i)] = j.get("calc_data%s%d" % (prefix, vi), "0")

            self.result.emit(result)

        except Exception as e:
            self.result.emit({"error": str(e)})


class _HongdianRebootWorker(QObject):
    """Перезагружает Hongdian роутер."""
    result         = pyqtSignal(bool, str)
    opener_updated = pyqtSignal(object)

    def __init__(self, num, login, password, token="", opener=None):
        super().__init__()
        self._num      = num
        self._login_u  = login
        self._password = password
        self._token    = token
        self._opener   = opener

    def run(self):
        import urllib.request as _ur
        import urllib.parse   as _up
        import re as _re
        import logging as _log

        _log.warning("HD reboot worker run started")
        base = "http://rt%s" % self._num

        try:
            opener = self._opener
            html_f = None

            # Переиспользуем уже открытую сессию, если она ещё жива —
            # чтобы не выбивать пользователя новым логином.
            if opener is not None:
                try:
                    resp_try = opener.open(base + "/gui/files.cgi", timeout=6)
                    html_try = resp_try.read().decode("utf-8", errors="ignore")
                    resp_try.close()
                    if _HongdianWorker._is_login_page(html_try):
                        opener = None
                    else:
                        html_f = html_try
                except Exception:
                    opener = None

            if opener is None:
                _log.warning("HD reboot calling _login")
                opener = _HongdianWorker._login(base, self._login_u, self._password)
                _log.warning("HD reboot _login done")

                # Получаем свежий токен из files.cgi
                resp_f = opener.open(base + "/gui/files.cgi", timeout=6)
                html_f = resp_f.read().decode("utf-8", errors="ignore")
                resp_f.close()

            self.opener_updated.emit(opener)

            _log.warning("HD reboot files.cgi title: %r", html_f[html_f.find("<title>")+7:html_f.find("</title>")])
            m = _re.search(r'name=["\']?tokenKey["\']?\s+value=["\']([^"\'>\s]+)["\']?', html_f)
            token = m.group(1) if m else self._token
            _log.warning("HD reboot tokenKey found: %r", bool(token))

            if not token:
                self.result.emit(False, "Не удалось получить tokenKey")
                return

            reboot_data = _up.urlencode({
                "rebooting": "1",
                "tokenKey":  token,
            }).encode()
            req_r = _ur.Request(
                base + "/gui/files.cgi",
                data=reboot_data,
                headers={
                    "User-Agent":   "Mozilla/5.0",
                    "Referer":      base + "/gui/files.cgi",
                    "Origin":       base,
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept":       "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                }
            )
            try:
                resp_r = opener.open(req_r, timeout=8)
                body_r = resp_r.read().decode("utf-8", errors="ignore")
                resp_r.close()
                _log.warning("HD reboot response: %r", body_r[:200])
            except Exception as ex:
                _log.warning("HD reboot request exception: %r", str(ex))

            self.result.emit(True, "Команда перезагрузки отправлена")

        except Exception as e:
            import logging as _log
            _log.warning("HD reboot exception: %r", str(e))
            self.result.emit(False, str(e))


class _LineWorker(QObject):
    """Получает список активных агентов с PBX."""
    result = pyqtSignal(list)

    def run(self):
        import urllib.request as _ur
        import urllib.parse   as _up
        import base64 as _b64
        import json as _json
        import ssl, logging as _log

        url  = "https://pbx.kari.local/queue-stats/ajam.php"
        auth = _b64.b64encode(b"firstline:ePQ@3QmRviE{").decode()

        try:
            data = _up.urlencode({
                "Action":   "QueueStatus",
                "ActionId": "maos01",
                "Queue":    "",
            }).encode()
            req = _ur.Request(url, data=data, headers={
                "Authorization": "Basic " + auth,
                "Content-Type":  "application/x-www-form-urlencoded",
                "User-Agent":    "Mozilla/5.0",
            })
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
            resp = _ur.urlopen(req, timeout=8, context=ctx)
            raw  = resp.read().decode("utf-8", errors="ignore")
            resp.close()

            events = _json.loads(raw)

            # Берём только QueueMember из очереди 77777 с dynamic membership
            STATUS_MAP = {
                "1": ("free", "Свободен"),
                "2": ("talk", "Разговор"),
                "3": ("talk", "Разговор"),
                "4": ("away", "Недоступен"),
                "5": ("off",  "Не в сети"),
                "6": ("away", "Занят"),
            }

            agents = []
            for ev in events:
                if not isinstance(ev, dict): continue
                if ev.get("Event") != "QueueMember": continue
                if ev.get("Queue") != "77777": continue
                if ev.get("Membership") != "dynamic": continue

                status_code = ev.get("Status", "1")
                paused      = ev.get("Paused", "0") == "1"
                in_call     = ev.get("InCall", "0") == "1"

                if paused:
                    status_cls, status_text = "away", "Пауза"
                elif in_call or status_code in ("2", "3"):
                    status_cls, status_text = "talk", "Разговор"
                else:
                    status_cls, status_text = STATUS_MAP.get(status_code, ("free", "Свободен"))

                # Форматируем LastCall
                last_call = "—"
                lc = ev.get("LastCall", "0")
                if lc and lc != "0":
                    import datetime
                    try:
                        last_call = datetime.datetime.fromtimestamp(int(lc)).strftime("%H:%M:%S")
                    except Exception:
                        pass

                # Номер сотрудника из Location: "Local\\77785@from-queue\\n" → 77785
                import re as _re2
                ext = ""
                loc = ev.get("Location", "")
                m_ext = _re2.search(r'(\d+)@from-queue', loc)
                if m_ext:
                    ext = m_ext.group(1)

                agents.append({
                    "name":       ev.get("Name", ""),
                    "ext":        ext,
                    "status":     status_text,
                    "status_cls": status_cls,
                    "calls":      ev.get("CallsTaken", "0"),
                    "last_call":  last_call,
                    "queue":      ev.get("Queue", ""),
                    "paused_reason": ev.get("PausedReason", ""),
                })

            # Сортируем: сначала в разговоре, потом свободные, потом остальные
            order = {"talk": 0, "free": 1, "away": 2, "off": 3}
            agents.sort(key=lambda a: order.get(a["status_cls"], 9))

            self.result.emit(agents)

        except Exception as e:
            self.result.emit([{"error": str(e)}])


class _LineOverlay(QWidget):
    """Прозрачный оверлей со списком агентов, всегда поверх всех окон."""

    def __init__(self):
        super().__init__(None,
            Qt.WindowStaysOnTopHint |
            Qt.FramelessWindowHint  |
            Qt.Tool                 |
            Qt.WindowTransparentForInput
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setMinimumWidth(220)
        self._lay  = QVBoxLayout(self)
        self._lay.setContentsMargins(8, 6, 8, 6)
        self._lay.setSpacing(2)
        self._rows = []  # список (container, name_lbl, status_lbl)
        self.apply_position(0, "top-right")

    def apply_position(self, monitor_idx, corner):
        self._last_monitor = monitor_idx
        self._last_corner  = corner
        screens = QApplication.screens()
        idx = min(monitor_idx, len(screens) - 1)
        g = screens[idx].availableGeometry()
        self.adjustSize()
        w = max(self.sizeHint().width(), 220)
        h = max(self.sizeHint().height(), self.height(), 20)
        margin = 10
        if corner == "top-right":
            x, y = g.right() - w - margin, g.top() + margin
        elif corner == "top-left":
            x, y = g.left() + margin, g.top() + margin
        elif corner == "bottom-right":
            x, y = g.right() - w - margin, g.bottom() - h - margin
        else:
            x, y = g.left() + margin, g.bottom() - h - margin
        self.move(x, y)

    def _ensure_rows(self, count):
        while len(self._rows) < count:
            container = QWidget()
            container.setAttribute(Qt.WA_TranslucentBackground)
            row = QHBoxLayout(container)
            row.setSpacing(8); row.setContentsMargins(0, 0, 0, 0)
            name_lbl = QLabel()
            name_lbl.setStyleSheet(
                "color:#f1f5f9;font-size:12px;font-weight:600;"
                "background:transparent;border:none;"
            )
            status_lbl = QLabel()
            status_lbl.setStyleSheet(
                "color:#34d399;font-size:11px;font-weight:700;"
                "background:transparent;border:none;"
            )
            row.addWidget(name_lbl)
            row.addStretch()
            row.addWidget(status_lbl)
            self._lay.addWidget(container)
            self._rows.append((container, name_lbl, status_lbl))
        for i, (container, _, _) in enumerate(self._rows):
            container.setVisible(i < count)

    def update_agents(self, agents):
        STATUS_COLOR = {
            "talk": "#f87171",
            "free": "#34d399",
            "away": "#fbbf24",
            "off":  "#94a3b8",
        }
        self._ensure_rows(len(agents))
        for i, ag in enumerate(agents):
            sc    = ag.get("status_cls", "free")
            color = STATUS_COLOR.get(sc, "#94a3b8")
            _, name_lbl, status_lbl = self._rows[i]
            name_lbl.setText(ag.get("name", ""))
            ext = ag.get("ext", "")
            name_lbl.setText("%s  %s" % (ag.get("name", ""), ext) if ext else ag.get("name", ""))
            status_lbl.setText(ag.get("status", ""))
            status_lbl.setStyleSheet(
                "color:%s;font-size:11px;font-weight:700;"
                "background:transparent;border:none;" % color
            )
        self.adjustSize()
        if hasattr(self, "_last_monitor"):
            self.apply_position(self._last_monitor, self._last_corner)


class LineWindow(QWidget):
    """Окно статуса агентов линии (PBX queue)."""

    def __init__(self, config, save_cfg_fn, parent=None):
        # Без parent — независимое окно, не сворачивается с главным
        super().__init__(None, Qt.Window | Qt.FramelessWindowHint)
        self.config      = config
        self._save_cfg   = save_cfg_fn
        self.setWindowTitle("Линия — Агенты")
        self.setMinimumSize(500, 300)
        self.resize(700, 450)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            "LineWindow{background:#0f1117;border:1px solid #2d3748;border-radius:10px;}"
        )
        self._drag_pos   = None
        self._resize_pos = None
        self._build()

        self._timer = QTimer()
        self._timer.setInterval(3000)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        QTimer.singleShot(100, self._refresh)

        self._overlay = None
        # Настройки оверлея: монитор и угол — загружаем из конфига
        self._overlay_cfg = {
            "monitor": self.config.get("overlay_monitor", 0),
            "corner":  self.config.get("overlay_corner", "top-right"),
        }
        # Ctrl+O — скрыть оверлей
        self._shortcut_overlay = QShortcut(QKeySequence("Ctrl+O"), self)
        self._shortcut_overlay.setContext(Qt.ApplicationShortcut)
        self._shortcut_overlay.activated.connect(self._hide_overlay)

    def _build(self):
        lay = QVBoxLayout(self); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)

        # ── Заголовок (drag) ─────────────────────────────────────────
        hdr = QFrame(); hdr.setFixedHeight(40)
        hdr.setStyleSheet("background:#1e2130;border-radius:10px 10px 0 0;")
        hl = QHBoxLayout(hdr); hl.setContentsMargins(14, 0, 8, 0); hl.setSpacing(8)
        title = QLabel("📋  Линия — Активные Агенты")
        title.setStyleSheet("color:#e2e8f0;font-size:13px;font-weight:700;background:transparent;")
        self._status_lbl = QLabel("")
        self._status_lbl.setStyleSheet("color:#475569;font-size:11px;background:transparent;")
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(30, 30)
        close_btn.setStyleSheet(
            "QPushButton{background:#3b1a1a;border:1px solid #7f1d1d;"
            "color:#fca5a5;border-radius:6px;font-size:14px;font-weight:700;}"
            "QPushButton:hover{background:#7f1d1d;color:#fff;}"
        )
        close_btn.clicked.connect(self.hide)
        overlay_btn = QPushButton("⬡")
        overlay_btn.setFixedSize(30, 30)
        overlay_btn.setToolTip("Показать оверлей (Ctrl+O — скрыть)")
        overlay_btn.setStyleSheet(
            "QPushButton{background:#1a2a1a;border:1px solid #166534;"
            "color:#86efac;border-radius:6px;font-size:13px;font-weight:700;}"
            "QPushButton:hover{background:#166534;color:#fff;}"
        )
        overlay_btn.clicked.connect(self._toggle_overlay)
        settings_overlay_btn = QPushButton("⚙")
        settings_overlay_btn.setFixedSize(30, 30)
        settings_overlay_btn.setToolTip("Настройки оверлея")
        settings_overlay_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #334155;"
            "color:#64748b;border-radius:6px;font-size:13px;}"
            "QPushButton:hover{background:#2d3748;color:#e2e8f0;}"
        )
        settings_overlay_btn.clicked.connect(self._open_overlay_settings)
        hl.addWidget(title); hl.addWidget(self._status_lbl); hl.addStretch()
        hl.addWidget(overlay_btn)
        hl.addWidget(settings_overlay_btn)
        hl.addWidget(close_btn)
        lay.addWidget(hdr)

        # ── Таблица ──────────────────────────────────────────────────
        self._table = QTableWidget()
        self._table.setColumnCount(4)
        self._table.setHorizontalHeaderLabels(["Агент", "Статус", "Последн. выз.", "Принято"])
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.setStyleSheet(
            "QTableWidget{background:#0f1117;border:none;color:#e2e8f0;font-size:12px;}"
            "QTableWidget::item{padding:6px 10px;border-bottom:1px solid #1e2130;}"
            "QTableWidget::item:selected{background:#1e3a5f;}"
            "QHeaderView::section{background:#1e2130;color:#64748b;font-size:11px;"
            "font-weight:700;padding:6px 10px;border:none;border-bottom:1px solid #2d3748;}"
            "QTableWidget{alternate-background-color:#0d1020;}"
        )
        lay.addWidget(self._table)

        # ── Футер ────────────────────────────────────────────────────
        ftr = QFrame(); ftr.setFixedHeight(36)
        ftr.setStyleSheet("background:#1e2130;border-radius:0 0 10px 10px;")
        fl = QHBoxLayout(ftr); fl.setContentsMargins(14, 0, 14, 0)
        self._count_lbl = QLabel("Агентов: 0")
        self._count_lbl.setStyleSheet("color:#475569;font-size:11px;background:transparent;")
        fl.addWidget(self._count_lbl); fl.addStretch()
        lay.addWidget(ftr)

    def _open_overlay_settings(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Настройки оверлея")
        dlg.setFixedWidth(320)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;}"
            "QLabel{color:#e2e8f0;font-size:12px;background:transparent;}"
            "QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#f1f5f9;font-size:12px;padding:4px 8px;}"
            "QComboBox::drop-down{border:none;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#f1f5f9;border:1px solid #2d3748;}"
            "QPushButton{background:#1d4ed8;border:none;color:#fff;border-radius:6px;"
            "font-weight:700;padding:7px 20px;}"
            "QPushButton:hover{background:#2563eb;}"
        )
        vl = QVBoxLayout(dlg); vl.setSpacing(12); vl.setContentsMargins(20, 20, 20, 20)

        # Монитор
        vl.addWidget(QLabel("Монитор:"))
        monitor_cb = QComboBox()
        screens = QApplication.screens()
        for i, scr in enumerate(screens):
            g = scr.availableGeometry()
            monitor_cb.addItem("Монитор %d  (%dx%d)" % (i + 1, g.width(), g.height()))
        monitor_cb.setCurrentIndex(self._overlay_cfg.get("monitor", 0))
        vl.addWidget(monitor_cb)

        # Угол
        vl.addWidget(QLabel("Позиция:"))
        corner_cb = QComboBox()
        corners = [
            ("top-right",    "Правый верхний"),
            ("top-left",     "Левый верхний"),
            ("bottom-right", "Правый нижний"),
            ("bottom-left",  "Левый нижний"),
        ]
        cur_corner = self._overlay_cfg.get("corner", "top-right")
        for key, label in corners:
            corner_cb.addItem(label, key)
        corner_cb.setCurrentIndex(next(
            (i for i, (k, _) in enumerate(corners) if k == cur_corner), 0))
        vl.addWidget(corner_cb)

        ok_btn = QPushButton("Применить")
        ok_btn.clicked.connect(dlg.accept)
        vl.addWidget(ok_btn)

        if dlg.exec_() == QDialog.Accepted:
            self._overlay_cfg["monitor"] = monitor_cb.currentIndex()
            self._overlay_cfg["corner"]  = corner_cb.currentData()
            # Сохраняем в конфиг
            self.config["overlay_monitor"] = self._overlay_cfg["monitor"]
            self.config["overlay_corner"]  = self._overlay_cfg["corner"]
            self._save_cfg(self.config)
            # Перемещаем оверлей если открыт
            if self._overlay and self._overlay.isVisible():
                self._overlay.apply_position(
                    self._overlay_cfg["monitor"],
                    self._overlay_cfg["corner"]
                )

    def _toggle_overlay(self):
        if self._overlay and self._overlay.isVisible():
            self._hide_overlay()
        else:
            if not self._overlay:
                self._overlay = _LineOverlay()
            self._overlay.apply_position(
                self._overlay_cfg.get("monitor", 0),
                self._overlay_cfg.get("corner", "top-right")
            )
            self._overlay.show()

    def _hide_overlay(self):
        if self._overlay:
            self._overlay.hide()

    def _refresh(self):
        self._status_lbl.setText("⏳ Обновляю…")
        worker = _LineWorker()
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(self._on_result)
        worker.result.connect(lambda *_: thread.quit())
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        self._worker = worker
        self._thread = thread
        thread.start()

    def _on_result(self, agents):
        from datetime import datetime as _dt

        if agents and "error" in agents[0]:
            self._status_lbl.setText("❌  %s" % agents[0]["error"])
            return

        STATUS_COLOR = {
            "talk": "#f87171",
            "free": "#34d399",
            "away": "#fbbf24",
            "off":  "#475569",
        }

        self._table.setRowCount(len(agents))
        for row, ag in enumerate(agents):
            sc    = ag.get("status_cls", "free")
            color = STATUS_COLOR.get(sc, "#94a3b8")
            # Имя + номер сотрудника
            name    = ag.get("name", "")
            ext     = ag.get("ext", "")
            display = "%s  ​%s" % (name, ext) if ext else name

            items = [
                (display,                  "#f1f5f9"),
                (ag.get("status", ""),     color),
                (ag.get("last_call", ""),  "#94a3b8"),
                (ag.get("calls", ""),      "#64748b"),
            ]
            for col, (text, clr) in enumerate(items):
                item = QTableWidgetItem(text)
                item.setForeground(QColor(clr))
                if col == 1:
                    item.setFont(QFont("", -1, QFont.Bold))
                self._table.setItem(row, col, item)

        active = sum(1 for a in agents if a.get("status_cls") == "talk")
        self._count_lbl.setText("Агентов: %d  |  В разговоре: %d" % (len(agents), active))
        self._status_lbl.setText("")

        # Обновляем оверлей если открыт
        if self._overlay and self._overlay.isVisible():
            self._overlay.update_agents(agents)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            # Проверяем зону resize (правый нижний угол 20x20)
            in_grip = (e.x() >= self.width() - 20 and e.y() >= self.height() - 20)
            if in_grip:
                self._resize_pos = e.globalPos()
                self._resize_size = self.size()
                self._drag_pos = None
            elif e.y() < 40:
                self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()
                self._resize_pos = None
            else:
                self._drag_pos = None
                self._resize_pos = None

    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton:
            if self._resize_pos:
                delta = e.globalPos() - self._resize_pos
                new_w = max(self.minimumWidth(),  self._resize_size.width()  + delta.x())
                new_h = max(self.minimumHeight(), self._resize_size.height() + delta.y())
                self.resize(new_w, new_h)
            elif self._drag_pos:
                self.move(e.globalPos() - self._drag_pos)
        # Курсор в зоне ресайза
        in_grip = (e.x() >= self.width() - 20 and e.y() >= self.height() - 20)
        self.setCursor(Qt.SizeFDiagCursor if in_grip else Qt.ArrowCursor)

    def closeEvent(self, e):
        self._timer.stop()
        e.accept()

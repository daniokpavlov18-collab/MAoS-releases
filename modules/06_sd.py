# -*- coding: utf-8 -*-
# MAoS · модуль «sd» — Naumen SD: клиент, мост браузера, окна заявок, эскалация.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class SdError(Exception):
    pass


def sd_browser_window():
    """Открыта ли вкладка SD на виду (заголовок окна браузера «… Naumen Service Desk …»)."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        found = []
        proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(h, _l):
            if user32.IsWindowVisible(h):
                n = user32.GetWindowTextLengthW(h)
                if n:
                    buf = ctypes.create_unicode_buffer(n + 1)
                    user32.GetWindowTextW(h, buf, n + 1)
                    t = buf.value.lower()
                    if "naumen" in t or "sd.kari.com" in t:
                        found.append(t)
            return True
        user32.EnumWindows(proto(cb), 0)
        return bool(found)
    except Exception:
        return False


class SdBusy(SdError):
    """SD сейчас открыт у тебя в браузере — MAoS не входит, чтобы не выбить твою сессию."""
    pass


class SdClient:
    """Сессия Naumen SD. Вход — под учёткой Windows (как браузер); если не вышло и в
    настройках есть логин/пароль SD — через форму входа. Все запросы — только чтение."""

    def __init__(self, login="", pwd="", key="", yield_min=20):
        self.cookies = {}
        self.login_name, self.pwd = login or "", pwd or ""
        self.key = (key or "").strip()
        self.yield_min = int(yield_min or 0)     # 0 — не уступать браузеру
        self.ok = False
        self.how = ""
        self.kicked_at = 0.0                     # когда нашу сессию закрыли (вход в SD в браузере)
        self._lock = threading.Lock()

    def force(self):
        """Ручное «Обновить»: войти, даже если сейчас уступаем браузеру."""
        self.kicked_at = 0.0
        self._forced = True

    def busy_left(self):
        """Сколько секунд ещё уступаем браузеру (0 — можно входить)."""
        if not self.kicked_at or not self.yield_min or self.key:
            return 0
        return max(0, int(self.kicked_at + self.yield_min * 60 - time.time()))

    def _busy(self):
        m = max(1, (self.busy_left() + 59) // 60)
        return SdBusy("SD открыт у тебя в браузере — MAoS не входит ещё ~%d мин, чтобы не выбивать твою сессию "
                      "(«Обновить» — войти сейчас)" % m)

    def _get(self, path, timeout=15.0, max_bytes=4 * 1024 * 1024):
        if self.key:                              # ключ доступа: без входа и без сессии
            path += ("&" if "?" in path else "?") + "accessKey=" + self.key
            return sd_get(SD_BASE + path, timeout, max_bytes=max_bytes, cookies={})
        return sd_get(SD_BASE + path, timeout, max_bytes=max_bytes, cookies=self.cookies)

    def login(self):
        st, hd, body, trail = self._get("/sd/operator/?anchor=", max_bytes=65536)
        if st == 200 and "Naumen" in body.decode("utf-8", "replace") and "/sd/login" not in " ".join(trail):
            self.ok, self.how = True, "учётка Windows"
            return True
        if self.login_name and self.pwd:
            import urllib.parse as _up
            st, hd, body, trail = self._get("/sd/", max_bytes=65536)
            m = re.search(r'name="_csrf"[^>]*value="([^"]+)"|value="([^"]+)"[^>]*name="_csrf"',
                          body.decode("utf-8", "replace"))
            form = {"username": self.login_name, "password": self.pwd}
            if m:
                form["_csrf"] = m.group(1) or m.group(2)
            sd_get(SD_BASE + "/sd/login", 15.0, max_bytes=65536, cookies=self.cookies, method="POST",
                   body_out=_up.urlencode(form).encode("utf-8"))
            st, hd, body, trail = self._get("/sd/operator/?anchor=", max_bytes=65536)
            if st == 200 and "Naumen" in body.decode("utf-8", "replace") and "/sd/login" not in " ".join(trail):
                self.ok, self.how = True, "логин и пароль SD"
                return True
        self.ok = False
        raise SdError("SD не пустил: вход под Windows не прошёл%s" % (
            "" if self.login_name else " — можно указать логин и пароль SD в настройках"))

    use_bridge = True

    def _via_bridge(self, path):
        """Через расширение браузера (твоя сессия SD). -> данные или None, если мост не помог."""
        br = _SD_BRIDGE[0]
        if not (self.use_bridge and br is not None and br.alive()):
            return None
        if br.mode != "tab" and time.time() < br.bg_bad_until:
            return None                       # без открытой вкладки SD браузер сессию не отдаёт
        mode = br.mode
        try:
            st, ct, body = br.call(path)
        except SdError:
            return None
        if st in (401, 420) and mode != "tab":
            br.bg_bad_until = time.time() + 600
        if st == 200 and mode != "tab":
            br.bg_bad_until = 0.0
        if st == 200 and "json" in ct.lower():
            self.how = "через браузер"
            try:
                return ("ok", json.loads(body))
            except Exception:
                return None
        if st in (0, 401, 403, 420) or (st == 200 and "json" not in ct.lower()):
            return None                       # в браузере SD не открыт/не вошли — идём своим путём
        return ("err", SdError("SD ответил %s: %s" % (st, sd_plain(body, 160))))

    def rest(self, path, retry=True):
        vb = self._via_bridge(path)
        if vb is not None:
            if vb[0] == "err":
                raise vb[1]
            return vb[1]
        with self._lock:
            if self.key:
                st, hd, body, trail = self._get(path)
                if st in (401, 403, 420) or (st == 500 and "ключ" in body.decode("utf-8", "replace").lower()):
                    raise SdError("SD не принял ключ доступа (код %s) — проверь ключ в настройках SD" % st)
            else:
                if not self.ok:
                    if self.busy_left():
                        raise self._busy()
                    if self.yield_min and not getattr(self, "_forced", False) and sd_browser_window():
                        raise SdBusy("SD открыт в браузере — MAoS не входит, чтобы не выбить твою сессию "
                                     "(«Обновить» — войти сейчас)")
                    self._forced = False
                    self.login()
                st, hd, body, trail = self._get(path)
                if st in (401, 420) or (st == 200 and "json" not in hd.get("Content-Type", "")):
                    # сессию MAoS закрыли — почти всегда это вход в SD в браузере (одна сессия на учётку)
                    self.ok = False
                    if self.yield_min:
                        self.kicked_at = time.time()
                        raise self._busy()
                    if not retry:
                        raise SdError("SD: сессия не открылась (код %s)" % st)
                    self.login()
                    st, hd, body, trail = self._get(path)
            txt = body.decode("utf-8", "replace")
            if st != 200:
                raise SdError("SD ответил %s: %s" % (st, sd_plain(txt, 160)))
            try:
                return json.loads(txt)
            except Exception:
                raise SdError("SD прислал не JSON (%s)" % sd_plain(txt, 80))

    def find(self, cls, query, attrs=None):
        import urllib.parse as _up
        q = _up.quote(json.dumps(query, ensure_ascii=False), safe="")
        return self.rest("/sd/services/rest/find/%s/%s%s" % (cls, q, ("?attrs=" + ",".join(attrs)) if attrs else ""))

    def get(self, uuid, attrs=None):
        import urllib.parse as _up
        return self.rest("/sd/services/rest/get/%s%s" % (_up.quote(uuid, safe="$"),
                                                         ("?attrs=" + ",".join(attrs)) if attrs else ""))

    # ── предметные запросы ────────────────────────────────────────────
    def shop_account(self, shop):
        """Магазин в SD — учётка businessUser, у которой «Фамилия» = номер магазина."""
        r = self.find("employee$businessUser", {"lastName": str(shop)}, ["UUID", "title", "openCalls", "serviceCalls"])
        return r[0] if r else None

    def ticket(self, uuid):
        try:
            r = self.get(uuid, SD_TICKET_ATTRS)
            if isinstance(r, dict):
                return r
        except SdError:
            pass
        r = self.find("serviceCall", {"UUID": uuid}, SD_TICKET_ATTRS)
        return r[0] if r else None

    def tickets(self, uuids, workers=4):
        import concurrent.futures as _cf
        with _cf.ThreadPoolExecutor(max_workers=workers) as ex:
            res = list(ex.map(lambda u: self._safe_ticket(u), uuids))
        return [t for t in res if t]

    def _safe_ticket(self, u):
        try:
            return self.ticket(u)
        except Exception:
            return None

    def shop_tickets(self, shop, limit=10):
        """Последние заявки магазина. Кэш на 60 с: при звонке и оверлей, и карточка
        просят одно и то же — второй ждёт первого и берёт готовое."""
        if not hasattr(self, "_shop_cache"):
            self._shop_cache, self._shop_locks = {}, {}
        lock = self._shop_locks.setdefault(str(shop), threading.Lock())
        with lock:
            hit = self._shop_cache.get(str(shop))
            if hit and time.time() - hit[0] < 60 and hit[1] >= limit:
                return hit[2], hit[3][:limit]
            acc, ts = self._shop_tickets(shop, limit)
            self._shop_cache[str(shop)] = (time.time(), limit, acc, ts)
            return acc, ts

    def _shop_tickets(self, shop, limit=10):
        acc = self.shop_account(shop)
        if not acc:
            return None, []
        refs = sorted((x for x in (acc.get("serviceCalls") or []) if isinstance(x, dict) and x.get("UUID")),
                      key=lambda x: sd_uuid_num(x["UUID"]), reverse=True)[:limit]
        ts = self.tickets([x["UUID"] for x in refs])
        ts.sort(key=lambda t: sd_uuid_num(t.get("UUID")), reverse=True)
        return acc, ts

    def last_my_comment(self, uuid, me):
        """Дата моего последнего комментария к заявке (строкой, как отдаёт SD) или ""."""
        r = self.find("comment", {"source": uuid}, ["UUID", "author", "creationDate"])
        mine = [c.get("creationDate") for c in r if isinstance(c, dict)
                and isinstance(c.get("author"), dict) and c["author"].get("UUID") == me]
        mine = [x for x in mine if sd_parse_dt(x)]
        return max(mine, key=sd_parse_dt) if mine else ""

    def priorities(self):
        """Справочник приоритетов SD: [(код, название)] по порядку."""
        r = self.find("priority", {}, ["UUID", "title", "code"])
        out = [((x.get("code") or x.get("UUID")), x.get("title") or x.get("code") or "?") for x in r if isinstance(x, dict)]
        return sorted(out, key=lambda x: x[1])

    def find_me(self, names=(), logins=()):
        """Ищет свою учётку: по логину, потом по «Фамилия Имя». -> (UUID, подпись) или (None, причина)."""
        for lg in [x for x in logins if x]:
            try:
                r = self.find("employee", {"login": lg}, ["UUID", "title"])
                if r:
                    return r[0]["UUID"], r[0].get("title") or lg
            except SdError:
                pass
        for nm in [x for x in names if x]:
            parts = nm.split()
            if len(parts) < 2:
                continue
            q = {"lastName": parts[0], "firstName": parts[1]}
            for cls in ("employee$technician", "employee"):
                try:
                    r = self.find(cls, q, ["UUID", "title", "isEmployeeActive"])
                except SdError:
                    continue
                r = [x for x in r if x.get("isEmployeeActive", True) is not False] or r
                if len(r) == 1:
                    return r[0]["UUID"], r[0].get("title") or nm
                if len(r) > 1:
                    return None, "в SD %d сотрудников «%s» — уточни (добавь отчество)" % (len(r), nm)
        return None, "не нашёл себя в SD — проверь «Фамилия Имя» в настройках"

    state_array = None              # понимает ли SD список статусов в одном запросе (проверяется сверкой)

    def _my_open_array(self, me):
        r = self.find("serviceCall", {"responsibleEmployee": me, "state": list(SD_OPEN_STATES)}, SD_TICKET_ATTRS)
        r = [t for t in r if t.get("state") not in SD_DONE_STATES]
        r.sort(key=lambda t: sd_uuid_num(t.get("UUID")), reverse=True)
        return r

    def my_open(self, me):
        """Мои открытые заявки. Если SD понимает список статусов — одним запросом; это
        проверяется один раз сверкой с запросами по каждому статусу. -> список заявок."""
        if SdClient.state_array:
            try:
                return self._my_open_array(me)
            except SdError:
                SdClient.state_array = False
        per = self._my_open_each(me)
        if SdClient.state_array is None and per:
            try:
                arr = self._my_open_array(me)
                SdClient.state_array = {t.get("UUID") for t in arr} == {t.get("UUID") for t in per}
            except SdError:
                SdClient.state_array = False
        return per

    def _my_open_each(self, me):
        out, seen, errs = [], set(), []
        for stc in SD_OPEN_STATES:
            try:
                r = self.find("serviceCall", {"responsibleEmployee": me, "state": stc}, SD_TICKET_ATTRS)
            except SdError as e:
                errs.append(str(e))
                continue
            for t in r:
                if t.get("UUID") not in seen:
                    seen.add(t.get("UUID"))
                    out.append(t)
        if errs and len(errs) == len(SD_OPEN_STATES):
            raise SdError(errs[0])
        out.sort(key=lambda t: sd_uuid_num(t.get("UUID")), reverse=True)
        return out


def _sd_resolved_since(self, me, since):
    """Сколько моих заявок перешло в «Запрос требует уточнения или выполнен» начиная с since."""
    r = self.find("serviceCall", {"responsibleEmployee": me, "state": "resolved"},
                  list(SD_TICKET_ATTRS) + ["stateStartTime"])
    out = [t for t in r if (sd_parse_dt(t.get("stateStartTime")) or datetime(1970, 1, 1)) >= since]
    out.sort(key=lambda t: sd_parse_dt(t.get("stateStartTime")) or datetime(1970, 1, 1), reverse=True)
    return out


SdClient.resolved_since = _sd_resolved_since
# Файлы расширения (SD_BRIDGE_FILES) — в модуле 06b_sd_ext.py, он собирается из папки extension
# командой `python maos_tool.py check`.
SD_BRIDGE_PORT = 18765
SD_BRIDGE_VERSION = "2.0"


class SdBridge:
    """Мост «расширение браузера → MAoS»: MAoS кладёт запрос к SD в очередь, расширение
    выполняет его во вкладке SD (под твоей сессией) и возвращает ответ. Слушает только 127.0.0.1;
    принимает лишь запросы расширения (заголовок X-MAoS-Bridge, Origin вида chrome-extension://)."""

    def __init__(self, port=SD_BRIDGE_PORT):
        self.port = port
        self.jobs = []
        self.cv = threading.Condition()
        self.pending = {}
        self.last_seen = 0.0
        self.mode = ""
        self.last_code = None
        self.srv = None
        self.error = ""
        self.bg_bad_until = 0.0
        self.ext_build = ""

    def alive(self):
        return time.time() - self.last_seen < 45

    def ext_outdated(self):
        """Расширение на связи, но работает старая сборка (MAoS уже положил новую)."""
        cur = globals().get("SD_EXT_BUILD", "")
        return bool(self.alive() and cur and self.ext_build and self.ext_build != cur)

    def describe(self):
        if not self.srv:
            return "❌ мост не запущен: %s" % (self.error or "?")
        if not self.alive():
            return "⚪ расширение не подключено (браузер закрыт или расширение не установлено)"
        if self.ext_outdated():
            return ("🟡 расширение старой версии — открой chrome://extensions и нажми «Обновить» (↻) "
                    "на «MAoS — мост к SD и шаблоны»")
        if self.mode != "tab":
            return ("🟡 расширение подключено, но вкладка SD не открыта — пока MAoS входит в SD сам. "
                    "Открой SD в браузере, и MAoS переключится на твою сессию.")
        return "🟢 подключено — %s%s" % ("через открытую вкладку SD",
                                         ("" if self.last_code in (None, 200) else
                                          ", но SD ответил %s — войди в SD в браузере" % self.last_code))

    def call(self, path, timeout=25.0):
        import uuid as _uuid
        jid = _uuid.uuid4().hex
        ev = threading.Event()
        self.pending[jid] = [ev, None]
        with self.cv:
            self.jobs.append({"id": jid, "path": path})
            self.cv.notify_all()
        try:
            if not ev.wait(timeout):
                raise SdError("расширение не ответило за %d с" % timeout)
            r = self.pending[jid][1] or {}
            self.last_code = r.get("status")
            self.last_via = r.get("via")
            if r.get("via") == "bg" and self.last_code in (401, 420):
                self.bg_bad_until = time.time() + 600     # без вкладки SD браузер сессию не отдаёт
                self.mode = "bg"
            return int(r.get("status") or 0), str(r.get("ctype") or ""), str(r.get("body") or "")
        finally:
            self.pending.pop(jid, None)
            with self.cv:
                self.jobs = [j for j in self.jobs if j["id"] != jid]

    def start(self):
        if self.srv:
            return True
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import urllib.parse as _up
        br = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _ok_origin(self):
                o = self.headers.get("Origin", "")
                return self.headers.get("X-MAoS-Bridge") == "1" and (
                    not o or o.startswith(("chrome-extension://", "extension://", "moz-extension://")))

            def _send(self, code, obj):
                b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                try:
                    self.send_response(code)
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                except (ConnectionError, OSError):
                    # расширение оборвало ожидание (открыли/закрыли вкладку SD) — это нормально:
                    # невыданные задания останутся в очереди и уйдут при следующем опросе
                    pass

            def do_OPTIONS(self):                 # страницы сайтов сюда не пускаем
                self.send_response(403)
                self.end_headers()

            def do_GET(self):
                if not self._ok_origin():
                    return self._send(403, {"error": "forbidden"})
                u = _up.urlsplit(self.path)
                q = _up.parse_qs(u.query)
                if u.path == "/bridge/hello":
                    return self._send(200, {"app": "MAoS", "sd": SD_BASE, "v": SD_BRIDGE_VERSION,
                                            "ext": globals().get("SD_EXT_BUILD", "")})
                if u.path == "/bridge/theme":         # цвета текущей темы MAoS — для расширения
                    return self._send(200, sd_bridge_theme())
                if u.path == "/bridge/otb":           # отбивки для шаблонов решения
                    items, total = sd_bridge_otbivki()
                    return self._send(200, {"items": items, "total": total})
                if u.path != "/bridge/poll":
                    return self._send(404, {})
                br.last_seen = time.time()
                br.mode = (q.get("mode") or [""])[0]
                br.ext_build = (q.get("b") or [""])[0]       # какая сборка расширения сейчас работает
                if br.mode == "tab":
                    br.bg_bad_until = 0.0
                wait = max(0.0, min(25.0, float((q.get("wait") or ["20"])[0] or 20)))
                end = time.time() + wait

                def ready():
                    # задание остаётся в очереди до ответа: если опрос оборвался (вкладку открыли/закрыли),
                    # через 3 с его выдадут снова
                    now = time.time()
                    return [j for j in br.jobs if now - j.get("_sent", 0) > 3][:8]
                with br.cv:
                    jobs = ready()
                    while not jobs and time.time() < end:
                        br.cv.wait(max(0.05, min(1.0, end - time.time())))
                        br.last_seen = time.time()
                        jobs = ready()
                    for j in jobs:
                        j["_sent"] = time.time()
                br.last_seen = time.time()
                self._send(200, {"jobs": [{"id": j["id"], "path": j["path"]} for j in jobs]})

            def do_POST(self):
                if not self._ok_origin() or self.path != "/bridge/result":
                    return self._send(403, {"error": "forbidden"})
                n = int(self.headers.get("Content-Length") or 0)
                if n > 32 * 1024 * 1024:
                    return self._send(413, {})
                try:
                    r = json.loads(self.rfile.read(n).decode("utf-8", "replace"))
                except Exception:
                    return self._send(400, {})
                p = br.pending.get(str(r.get("id")))
                if p:
                    p[1] = r
                    p[0].set()
                with br.cv:
                    br.jobs = [j for j in br.jobs if j["id"] != str(r.get("id"))]
                br.last_seen = time.time()
                self._send(200, {"ok": True})

        class _Srv(ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, request, client_address):     # без простыней в консоли
                logging.debug("sd bridge: соединение %s оборвано", client_address)
        try:
            self.srv = _Srv(("127.0.0.1", self.port), H)
        except OSError as e:
            self.error = "порт %d занят (%s)" % (self.port, e)
            self.srv = None
            return False
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        _otb_refresh_bg()                         # отбивки для шаблонов — заранее, пока никто не ждёт
        return True


_SD_BRIDGE = [None]
_SD_OTB = {"items": None, "total": 0, "t": 0.0, "lock": threading.Lock(), "busy": False,
           "files": {}, "my_mtime": None, "my_items": []}


def _otb_plain(item):
    """Текст отбивки: поле text, а если его нет — html без тегов."""
    t = item.get("text") or ""
    if not t.strip() and item.get("html"):
        import html as _html
        h = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</li>", "\n", item.get("html", ""))
        t = _html.unescape(re.sub(r"<[^>]+>", "", h))
    return t


def _otb_refresh():
    """Перечитывает отбивки. Общие с шары — только изменившиеся файлы (по времени изменения),
    так что обычно это один листинг папки, а не чтение сотен файлов."""
    c = _SD_OTB
    allx = []
    try:
        mt = os.path.getmtime(OTBIVKI_FILE)
        if mt != c["my_mtime"]:
            with open(OTBIVKI_FILE, "r", encoding="utf-8") as f:
                c["my_items"] = json.load(f).get("items") or []
            c["my_mtime"] = mt
    except Exception:
        c["my_items"], c["my_mtime"] = [], None
    allx += [(it, "my") for it in c["my_items"]]
    files = {}
    try:
        if os.path.isdir(COMMON_OTB_DIR):
            for e in os.scandir(COMMON_OTB_DIR):
                if not e.name.endswith(".json"):
                    continue
                try:
                    mt = e.stat().st_mtime
                    old = c["files"].get(e.name)
                    if old and old[0] == mt:
                        files[e.name] = old
                        continue
                    with open(e.path, "r", encoding="utf-8") as f:
                        files[e.name] = (mt, json.load(f))
                except Exception:
                    continue
    except Exception as ex:
        logging.debug("общие отбивки для расширения: %s", ex)
        files = c["files"]                       # шара недоступна — оставляем то, что было
    c["files"] = files
    allx += [(d, "common") for _, d in files.values() if isinstance(d, dict)]
    out = []
    for it, src in allx:
        text = _otb_plain(it)
        if "[ПРОБЛЕМА]" not in text and "[РЕШЕНИЕ]" not in text:
            continue
        out.append({"id": str(it.get("id", "")), "title": it.get("title", ""), "category": it.get("category", ""),
                    "text": text[:20000], "src": src})
    out.sort(key=lambda x: (x["category"], x["title"]))
    c.update(items=out, total=len(allx), t=time.time())


def _otb_refresh_bg():
    c = _SD_OTB
    with c["lock"]:
        if c["busy"]:
            return
        c["busy"] = True

    def run():
        try:
            _otb_refresh()
        except Exception as e:
            logging.debug("отбивки для расширения: %s", e)
        finally:
            c["busy"] = False
    threading.Thread(target=run, daemon=True).start()


def sd_bridge_theme():
    """Ключевые цвета активной темы MAoS: расширение красит ими окно шаблона."""
    try:
        pal = _theme.current()
        hx = lambda c: "#%02x%02x%02x" % tuple(int(v) for v in c[:3])
        return {"id": pal.id, "name": pal.name, "light": bool(pal.light),
                "bg": hx(pal.bg1), "bg2": hx(pal.bg2), "card": hx(pal.card), "line": hx(pal.border),
                "text": hx(pal.text), "muted": hx(pal.muted), "accent": hx(pal.accent), "accent2": hx(pal.accent2)}
    except Exception as e:
        logging.debug("тема для расширения: %s", e)
        return {"id": "", "light": False}


def sd_bridge_otbivki():
    """Отбивки-шаблоны для расширения. Отвечает сразу из памяти, а обновляет в фоне
    (раз в 30 с при запросах): чтение сетевой шары не задерживает открытие шаблона."""
    c = _SD_OTB
    if c["items"] is None:                       # самый первый раз — придётся подождать
        with c["lock"]:
            first = c["items"] is None and not c["busy"]
            if first:
                c["busy"] = True
        if first:
            try:
                _otb_refresh()
            finally:
                c["busy"] = False
        else:
            for _ in range(100):
                if c["items"] is not None:
                    break
                time.sleep(0.1)
    elif time.time() - c["t"] > 30:
        _otb_refresh_bg()
    return c["items"] or [], c["total"]


def sd_bridge():
    if _SD_BRIDGE[0] is None:
        _SD_BRIDGE[0] = SdBridge()
    return _SD_BRIDGE[0]


def sd_bridge_save(folder):
    """Распаковывает расширение в папку (для «Загрузить распакованное» в браузере)."""
    os.makedirs(folder, exist_ok=True)
    for old in ("bg.js", "cs.js", "popup.js"):          # файлы версии 1.0 — теперь sw.js / sd_cs.js
        try:
            os.remove(os.path.join(folder, old))
        except OSError:
            pass
    for name, text in SD_BRIDGE_FILES.items():
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    for sz in (16, 48, 128):
        pm = QPixmap(sz, sz)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor("#2563eb"))
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(0, 0, sz, sz, sz * 0.22, sz * 0.22)
        p.setPen(QColor("#ffffff"))
        f = QFont("Segoe UI")
        f.setBold(True)
        f.setPixelSize(max(7, int(sz * 0.42)))
        p.setFont(f)
        p.drawText(QRect(0, 0, sz, sz), Qt.AlignCenter, "SD")
        p.end()
        pm.save(os.path.join(folder, "icon%d.png" % sz), "PNG")
    return folder


def sd_ext_find_dir(cfg):
    """Папка, из которой загружено расширение: запомненная при сохранении, иначе — обычные места."""
    cands = [cfg.get("sd_ext_dir", "")] if cfg.get("sd_ext_dir") else []
    home = os.path.expanduser("~")
    for base in (os.path.join(home, "Documents"), os.path.join(home, "Desktop"), os.path.join(home, "Downloads"), home):
        cands.append(os.path.join(base, "MAoS SD bridge"))
    for d in cands:
        try:
            with open(os.path.join(d, "manifest.json"), encoding="utf-8") as f:
                if "MAoS" in f.read():
                    return d
        except Exception:
            continue
    return ""


def sd_ext_autoupdate(cfg):
    """После обновления MAoS: если в папке расширения старая сборка — перезаписать файлы.
    Расширение заметит это само (по номеру сборки) и перезагрузится. Возвращает папку или ''."""
    build = globals().get("SD_EXT_BUILD", "")
    d = sd_ext_find_dir(cfg)
    if not build or not d:
        return ""
    try:
        with open(os.path.join(d, "build.js"), encoding="utf-8") as f:
            if build in f.read():
                return ""
    except Exception:
        pass
    try:
        sd_bridge_save(d)
    except Exception as e:
        logging.warning("расширение: не удалось обновить %s: %s", d, e)
        return ""
    if cfg.get("sd_ext_dir") != d:
        cfg["sd_ext_dir"] = d
        save_config(cfg)
    logging.info("расширение браузера обновлено до сборки %s в %s", build, d)
    return d


_SD_CLIENT = [None]


def sd_client(cfg):
    """Общая сессия SD на весь MAoS (логин/пароль из настроек — запасной вход)."""
    login = cfg.get("sd_login", "")
    pwd = _diag_unprotect(cfg.get("sd_pwd", "")) if cfg.get("sd_pwd") else ""
    key = _diag_unprotect(cfg.get("sd_key", "")) if cfg.get("sd_key") else ""
    ym = int(cfg.get("sd_yield_min", 20)) if cfg.get("sd_yield", True) else 0
    c = _SD_CLIENT[0]
    if c is None or c.login_name != login or c.pwd != pwd or c.key != key.strip():
        c = _SD_CLIENT[0] = SdClient(login, pwd, key, ym)
    c.yield_min = ym
    c.use_bridge = bool(cfg.get("sd_bridge", True))
    return c


class SdCallWorker(_SafeThread):
    """Разовый запрос к SD в фоне: fn(client) -> результат."""
    done = pyqtSignal(object, str)

    def __init__(self, cfg, fn):
        super().__init__()
        self.cfg, self.fn = cfg, fn

    def run(self):
        try:
            self.done.emit(self.fn(sd_client(self.cfg)), "")
        except Exception as e:
            self.done.emit(None, str(e)[:300])


class SdPollWorker(_SafeThread):
    """Каждые N минут — мои открытые заявки. Новые и закрытые — сигналами."""
    tickets = pyqtSignal(list)
    resolved_today = pyqtSignal(list)
    new_ticket = pyqtSignal(dict)
    closed_ticket = pyqtSignal(dict)
    failed = pyqtSignal(str)
    busy = pyqtSignal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self._active = True
        self._wake = threading.Event()
        self.known = None                       # UUID → заявка с прошлого опроса

    def stop(self):
        self._active = False
        self._wake.set()

    def poke(self):
        self._wake.set()

    def run(self):
        while self._active:
            try:
                self._once()
            except SdBusy as e:
                if self._active:
                    self.busy.emit(str(e))
            except Exception as e:
                if self._active:
                    self.failed.emit(str(e)[:300])
            mins = max(1, int(self.cfg.get("sd_poll_min", 2) or 2))
            self._wake.wait(mins * 60)
            self._wake.clear()

    def _once(self):
        me = self.cfg.get("sd_me", "")
        if not me:
            raise SdError("не знаю, кто ты в SD — укажи «Фамилия Имя» в ⚙️ Настройки → SD")
        cl = sd_client(self.cfg)
        cur = cl.my_open(me)
        if not self._active:
            return
        self._esc_comments(cl, me, cur)
        try:
            self.resolved_today.emit(cl.resolved_since(me, sd_day_start(self.cfg)))
        except Exception:
            pass
        self.tickets.emit(cur)
        now = {t["UUID"]: t for t in cur if t.get("UUID")}
        if self.known is not None:
            for u, t in now.items():
                if u not in self.known:
                    self.new_ticket.emit(t)
            for u, t in self.known.items():
                if u in now:
                    continue
                fresh = cl._safe_ticket(u)
                if fresh and fresh.get("state") in SD_DONE_STATES and \
                        (fresh.get("responsibleEmployee") or {}).get("UUID", me) == me:
                    self.closed_ticket.emit(fresh)
        self.known = now


def _sd_esc_comments(self, cl, me, cur):
    """Для заявок в «Ожидании реакции подрядчика» — когда я последний раз писал комментарий.
    Комментарии перечитываются раз в 30 минут на заявку (эскалация меряется днями)."""
    if not self.cfg.get("sd_esc_on", True):
        return
    cache = getattr(self, "_esc_cache", None)
    if cache is None:
        cache = self._esc_cache = {}
    now = time.time()
    for t in cur:
        u = t.get("UUID")
        if t.get("state") != SD_ESC_STATE or not u:
            continue
        hit = cache.get(u)
        if hit is None or now - hit[0] > 1800 or hit[2] != t.get("stateStartTime"):
            try:
                hit = cache[u] = (now, cl.last_my_comment(u, me), t.get("stateStartTime"))
            except SdError as e:
                logging.info("SD: комментарии %s не прочитались: %s", t.get("number"), e)
                hit = hit or (now, "", t.get("stateStartTime"))
        t["_my_last_comment"] = hit[1]
    for u in [k for k in cache if k not in {t.get("UUID") for t in cur}]:
        cache.pop(u, None)


SdPollWorker._esc_comments = _sd_esc_comments


class SdUrgentPopup(QWidget):
    """Срочная заявка: поверх всех окон, со звуком, висит, пока не нажмёшь."""
    _open = []

    def __init__(self, win, t):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.win, self.t = win, t
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedWidth(420)
        self.setObjectName("sdUrgent")
        self.setStyleSheet("#sdUrgent{background:#1a0f12;border:2px solid #ef4444;border-radius:10px;}"
                           "QLabel{background:transparent;color:#f1f5f9;}"
                           "QPushButton{background:#2a1a1e;border:1px solid #7f1d1d;border-radius:6px;color:#fecaca;"
                           "padding:5px 10px;font-weight:600;}QPushButton:hover{background:#ef4444;color:#fff;}")
        v = QVBoxLayout(self); v.setContentsMargins(14, 12, 14, 12); v.setSpacing(6)
        shop = sd_shop_of(t)
        pr = t.get("priority") if isinstance(t.get("priority"), dict) else {}
        head = QLabel("🚨  Срочная заявка №%s" % t.get("number", "?"))
        head.setStyleSheet("font-size:16px;font-weight:800;color:#fca5a5;")
        v.addWidget(head)
        sub = QLabel("  ·  ".join(x for x in (
            ("Магазин %s" % shop) if shop else "", pr.get("title") or "",
            ("👤 " + sd_responsible(t)) if sd_responsible(t) else "",
            ("срок %s" % sd_dt_short(t.get("deadLineTime"))) if t.get("deadLineTime") else "") if x))
        sub.setStyleSheet("color:#fda4af;font-size:12px;font-weight:600;")
        v.addWidget(sub)
        _short, _full = sd_texts(t)
        body = QLabel("<b>%s</b>%s" % (_html_esc(_short), ("<br>" + _html_esc(sd_plain(_full, 260))) if _full else ""))
        body.setWordWrap(True)
        body.setStyleSheet("font-size:13px;")
        v.addWidget(body)
        row = QHBoxLayout(); row.setSpacing(6)
        b1 = QPushButton("🌐 Открыть в SD")
        b1.clicked.connect(lambda: (QDesktopServices.openUrl(QUrl(sd_ticket_url(t.get("UUID")))), self.close()))
        row.addWidget(b1)
        if shop:
            b2 = QPushButton("🏪 Карточка")
            b2.clicked.connect(lambda: (self._show_main(), win._sd_open_shop(shop), self.close()))
            row.addWidget(b2)
        row.addStretch()
        b3 = QPushButton("Закрыть")
        b3.clicked.connect(self.close)
        row.addWidget(b3)
        v.addLayout(row)
        self.adjustSize()

    def _show_main(self):
        w = self.win
        try:
            if w.isHidden() or w.isMinimized():
                w.showNormal()
            w.raise_()
            w.activateWindow()
        except Exception:
            pass

    @classmethod
    def pop(cls, win, t):
        p = cls(win, t)
        cls._open.append(p)
        p.destroyed.connect(lambda *_: cls._relayout())
        cls._relayout()
        p.show()
        p.raise_()
        try:
            import winsound
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            QApplication.beep()
        return p

    @classmethod
    def _relayout(cls):
        alive = []
        for p in cls._open:
            try:
                p.isVisible()
                alive.append(p)
            except RuntimeError:
                pass
        cls._open = alive
        scr = QApplication.primaryScreen().availableGeometry()
        y = scr.bottom() - 12
        for p in reversed(alive):
            try:
                y -= p.height()
                p.move(scr.right() - p.width() - 12, max(scr.top(), y))
                y -= 8
            except RuntimeError:
                pass

    def closeEvent(self, e):
        try:
            SdUrgentPopup._open.remove(self)
        except ValueError:
            pass
        super().closeEvent(e)
        QTimer.singleShot(0, SdUrgentPopup._relayout)


class _SdFlow(QLayout):
    """Раскладка «по строкам с переносом» — для плашек статусов."""

    def __init__(self, parent=None, spacing=6):
        super().__init__(parent)
        self._items = []
        self.setSpacing(spacing)
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._do(QRect(0, 0, w, 0), True)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._do(r, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        return s

    def _do(self, r, test):
        x, y, lh, sp = r.x(), r.y(), 0, self.spacing()
        for it in self._items:
            hint = it.sizeHint()
            if x + hint.width() > r.right() and lh > 0:
                x, y, lh = r.x(), y + lh + sp, 0
            if not test:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + sp
            lh = max(lh, hint.height())
        return y + lh - r.y()


def sd_time_left(t):
    """«осталось 2 ч 10 мин» / «просрочено на 1 д 3 ч» — до срока заявки."""
    d = sd_parse_dt(t.get("deadLineTime"))
    if not d:
        return "", False
    sec = int((d - datetime.now()).total_seconds())
    late = sec < 0
    sec = abs(sec)
    dd, hh, mm = sec // 86400, sec % 86400 // 3600, sec % 3600 // 60
    txt = ("%d д %d ч" % (dd, hh)) if dd else ("%d ч %d мин" % (hh, mm)) if hh else ("%d мин" % mm)
    return ("просрочено на " if late else "осталось ") + txt, late


class _SdTicketCard(QFrame):
    """Карточка заявки в «Мои заявки»: полоса цвета статуса, номер, магазин, статус, срок, текст."""

    def __init__(self, dlg, t):
        super().__init__()
        self.dlg, self.t = dlg, t
        cfg = dlg.win.config
        st = t.get("state")
        col = sd_state_color(st)
        urgent = sd_is_urgent(t, cfg)
        left, late = sd_time_left(t)
        if st in SD_DONE_STATES:
            left, late = "", False
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setObjectName("sdCard")
        border = "#7f1d1d" if urgent else "#232838"
        self.setStyleSheet(
            "#sdCard{background:#171a26;border:1px solid %s;border-left:4px solid %s;border-radius:10px;}"
            "#sdCard:hover{background:#1d2232;border-color:#3b82f6;border-left:4px solid %s;}"
            "QLabel{background:transparent;border:none;}" % (border, col, col))
        v = QVBoxLayout(self); v.setContentsMargins(14, 10, 12, 10); v.setSpacing(6)
        top = QHBoxLayout(); top.setSpacing(8)
        num = QLabel("№%s" % t.get("number", "?"))
        num.setStyleSheet("color:#f1f5f9;font-size:15px;font-weight:800;font-family:Consolas,monospace;")
        top.addWidget(num)
        shop = sd_shop_of(t)
        if shop:
            sb = QPushButton("🏪 %s" % shop)
            sb.setCursor(QCursor(Qt.PointingHandCursor))
            _sc = t.get("ShopCode") if isinstance(t.get("ShopCode"), dict) else {}
            sb.setToolTip("%sОткрыть карточку магазина в MAoS" % ((_sc.get("title") + "\n") if _sc.get("title") else ""))
            sb.setStyleSheet("QPushButton{background:#1e3a5f;color:#bfdbfe;border:none;border-radius:9px;"
                             "padding:2px 9px;font-size:12px;font-weight:700;}"
                             "QPushButton:hover{background:#2563eb;color:#fff;}")
            sb.clicked.connect(lambda: dlg.win._sd_open_shop(shop))
            top.addWidget(sb)
        pill = QLabel("●  " + sd_state_title(st))
        pill.setStyleSheet("color:%s;background:%s;border-radius:9px;padding:2px 9px;font-size:12px;font-weight:600;"
                           % (sd_state_fg(st), col))
        top.addWidget(pill)
        if urgent:
            pr = t.get("priority") if isinstance(t.get("priority"), dict) else {}
            ub = QLabel("🚨 " + (pr.get("title") or "срочная"))
            ub.setStyleSheet("color:#fff;background:#dc2626;border-radius:9px;padding:2px 9px;"
                             "font-size:12px;font-weight:700;")
            top.addWidget(ub)
        esc, esc_days, esc_what = sd_escalation(t, cfg)
        if esc:
            eb = QLabel("🔺 Требуется эскалация")
            eb.setToolTip("%d дн. с %s" % (esc_days, esc_what))
            eb.setStyleSheet("color:#1c1917;background:#f59e0b;border-radius:9px;padding:2px 9px;"
                             "font-size:12px;font-weight:800;")
            top.addWidget(eb)
        elif st == SD_ESC_STATE and sd_esc_ignored(t, cfg):
            eb = QLabel("🙈 без эскалации")
            eb.setToolTip("Заявка в исключениях — эскалацию не напоминаю")
            eb.setStyleSheet("color:#94a3b8;border:1px dashed #475569;border-radius:9px;padding:1px 8px;font-size:11px;")
            top.addWidget(eb)
        top.addStretch()
        if st in SD_DONE_STATES and t.get("stateStartTime"):
            dn = QLabel("✅ выполнена в %s" % (sd_parse_dt(t.get("stateStartTime")) or datetime.now()).strftime("%H:%M"))
            dn.setStyleSheet("color:#4ade80;font-size:12px;font-weight:700;")
            top.addWidget(dn)
        if left:
            dl = QLabel(("⏰ " if late else "⏳ ") + left)
            dl.setToolTip("Срок: %s" % sd_dt_short(t.get("deadLineTime")))
            dl.setStyleSheet("color:%s;font-size:12px;font-weight:%s;" % (("#f87171", 700) if late else ("#94a3b8", 500)))
            top.addWidget(dl)
        v.addLayout(top)
        short, full = sd_texts(t)
        body = QLabel(short)
        body.setWordWrap(True)
        body.setStyleSheet("color:#f1f5f9;font-size:14px;font-weight:700;")
        v.addWidget(body)
        if full:
            fb = QLabel(sd_plain(full, 280))
            fb.setWordWrap(True)
            fb.setStyleSheet("color:#94a3b8;font-size:12px;")
            fb.setToolTip(sd_plain(full, 2000))
            v.addWidget(fb)
        foot = QHBoxLayout(); foot.setSpacing(12)
        meta = []
        if t.get("registrationDate"):
            meta.append("📅 " + sd_dt_short(t.get("registrationDate")))
        cat = t.get("callCategory") if isinstance(t.get("callCategory"), dict) else {}
        if cat.get("title"):
            meta.append("🏷 " + cat["title"])
        resp_e = t.get("responsibleEmployee") if isinstance(t.get("responsibleEmployee"), dict) else {}
        if resp_e.get("title"):
            meta.append("👤 " + resp_e["title"])
        team = t.get("responsibleTeam") if isinstance(t.get("responsibleTeam"), dict) else {}
        if team.get("title"):
            meta.append("👥 " + team["title"])
        if st == SD_ESC_STATE and cfg.get("sd_esc_on", True):
            last = sd_parse_dt(t.get("_my_last_comment"))
            meta.append("💬 мой коммент: %s" % (last.strftime("%d.%m %H:%M") if last else "нет"))
            sent_e = sd_parse_dt((cfg.get("sd_esc_sent") or {}).get(t.get("UUID")))
            if sent_e:
                meta.append("✉ эскалация: %s" % sent_e.strftime("%d.%m %H:%M"))
        ml = QLabel("     ".join(meta))
        ml.setStyleSheet("color:#64748b;font-size:11px;")
        foot.addWidget(ml, 1)
        if st == SD_ESC_STATE and cfg.get("sd_esc_on", True):
            ign = sd_esc_ignored(t, cfg)
            ib = QPushButton("↩ Следить снова" if ign else "🙈 Не эскалировать")
            ib.setCursor(QCursor(Qt.PointingHandCursor))
            ib.setToolTip("Вернуть напоминание об эскалации" if ign else
                          "Добавить в исключения: не помечать эту заявку и не напоминать")
            ib.setStyleSheet("QPushButton{background:transparent;color:#fbbf24;border:none;font-size:12px;"
                             "font-weight:600;padding:0 8px;}QPushButton:hover{color:#fff;}")
            ib.clicked.connect(lambda _, u=t.get("UUID"): dlg._toggle_esc_ignore(u))
            foot.addWidget(ib)
            mb = QPushButton("✉ Эскалировать")
            mb.setCursor(QCursor(Qt.PointingHandCursor))
            mb.setToolTip("Письмо подрядчику «RE: …» с просьбой уточнить статус")
            mb.setStyleSheet("QPushButton{background:%s;color:%s;border:none;border-radius:7px;font-size:12px;"
                             "font-weight:700;padding:3px 10px;}QPushButton:hover{background:#f59e0b;color:#111;}"
                             % (("#d97706", "#fff") if esc else ("transparent", "#fbbf24")))
            mb.clicked.connect(lambda _, tt=t: SdEscMailDialog(dlg.win, tt).show())
            foot.addWidget(mb)
        ob = QPushButton("Открыть в SD  →")
        ob.setCursor(QCursor(Qt.PointingHandCursor))
        ob.setStyleSheet("QPushButton{background:transparent;color:#93c5fd;border:none;font-size:12px;font-weight:600;}"
                         "QPushButton:hover{color:#fff;}")
        ob.clicked.connect(self._open)
        foot.addWidget(ob)
        v.addLayout(foot)

    def _open(self):
        QDesktopServices.openUrl(QUrl(sd_ticket_url(self.t.get("UUID"))))

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._open()
        super().mouseReleaseEvent(e)


class _SdClickFrame(QFrame):
    """Рамка-кнопка: клик левой — действие (в отличие от QPushButton, растёт по содержимому)."""

    def __init__(self, action):
        super().__init__()
        self._action = action
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_Hover, True)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.pos()):
            self._action()
        super().mouseReleaseEvent(e)


class SdCallOverlay(QWidget):
    """Оверлей при звонке магазина: последние заявки магазина из SD поверх всех окон.
    Настраивается в ⚙️ Настройки → 🎫 SD: сколько заявок, где, прозрачность, размер, автоскрытие."""
    _inst = [None]

    def __init__(self, win):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.win = win
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName("sdCallOv")
        self._drag = None
        self._hide_t = QTimer(self)
        self._hide_t.setSingleShot(True)
        self._hide_t.timeout.connect(self.hide)
        self.v = QVBoxLayout(self)
        self.v.setSpacing(6)

    # ── настройки ──
    def _cfg(self, k, d):
        return self.win.config.get(k, d)

    def _scale(self):
        return {"small": 0.88, "normal": 1.0, "big": 1.2}.get(self._cfg("sd_ov_size", "normal"), 1.0)

    def _px(self, n):
        return max(8, int(round(n * self._scale())))

    def _clear(self):
        while self.v.count():
            it = self.v.takeAt(0)
            w_ = it.widget()
            if w_ is not None:
                w_.hide()
                w_.setParent(None)
                w_.deleteLater()
            elif it.layout() is not None:
                lay = it.layout()
                while lay.count():
                    xw = lay.takeAt(0).widget()
                    if xw is not None:
                        xw.hide()
                        xw.setParent(None)
                        xw.deleteLater()

    def _style(self):
        s = self._px
        self.setFixedWidth(s(420))
        self.setWindowOpacity(max(0.4, min(1.0, int(self._cfg("sd_ov_opacity", 95)) / 100.0)))
        self.setStyleSheet(
            "#sdCallOv{background:#121522;border:1px solid #2d3748;border-left:4px solid #22c55e;border-radius:12px;}"
            "QLabel{background:transparent;border:none;}"
            "QPushButton#ovX{background:transparent;border:none;color:#64748b;font-size:%dpx;}"
            "QPushButton#ovX:hover{color:#fff;}"
            "QFrame#ovRow{background:rgba(255,255,255,0.035);border:none;border-radius:8px;}"
            "QFrame#ovRow:hover{background:rgba(59,130,246,0.22);}"
            "QPushButton#ovLink{background:transparent;border:none;color:#93c5fd;font-size:%dpx;font-weight:600;}"
            "QPushButton#ovLink:hover{color:#fff;}" % (s(14), s(11)))
        self.v.setContentsMargins(s(14), s(10), s(10), s(10))

    def _header(self, shop, sub=""):
        s = self._px
        h = QHBoxLayout(); h.setSpacing(8)
        t = QLabel("📞  Звонит магазин <b>%s</b>" % _html_esc(shop))
        t.setStyleSheet("color:#f1f5f9;font-size:%dpx;" % s(15))
        h.addWidget(t)
        h.addStretch()
        x = QPushButton("✕"); x.setObjectName("ovX"); x.setFixedSize(s(24), s(24))
        x.setCursor(QCursor(Qt.PointingHandCursor))
        x.clicked.connect(self.hide)
        h.addWidget(x)
        self.v.addLayout(h)
        self._sub = QLabel(sub)
        self._sub.setStyleSheet("color:#94a3b8;font-size:%dpx;" % s(11))
        self._sub.setWordWrap(True)
        self.v.addWidget(self._sub)

    def _note(self, text, color="#94a3b8"):
        l = QLabel(text)
        l.setWordWrap(True)
        l.setStyleSheet("color:%s;font-size:%dpx;padding:4px 0;" % (color, self._px(12)))
        self.v.addWidget(l)
        return l

    def _row(self, t):
        s = self._px
        st = t.get("state")
        done = st in SD_DONE_STATES
        b = _SdClickFrame(lambda u=t.get("UUID"): QDesktopServices.openUrl(QUrl(sd_ticket_url(u))))
        b.setObjectName("ovRow")
        b.setCursor(QCursor(Qt.PointingHandCursor))
        g = QVBoxLayout(b); g.setContentsMargins(s(8), s(5), s(8), s(5)); g.setSpacing(1)
        top = QHBoxLayout(); top.setSpacing(6)
        num = QLabel("№%s" % t.get("number", "?"))
        num.setStyleSheet("color:%s;font-size:%dpx;font-weight:800;font-family:Consolas,monospace;"
                          % ("#64748b" if done else "#f1f5f9", s(12)))
        top.addWidget(num)
        dot = QLabel("●")
        dot.setStyleSheet("color:%s;font-size:%dpx;" % (sd_state_color(st), s(12)))
        top.addWidget(dot)
        stl = QLabel(sd_state_title(st))
        stl.setStyleSheet("color:#cbd5e1;font-size:%dpx;" % s(11))
        top.addWidget(stl, 1)
        when = QLabel(sd_dt_short(t.get("registrationDate")))
        left, late = sd_time_left(t)
        if late and not done:
            when.setText("⏰ " + left)
            when.setStyleSheet("color:#f87171;font-size:%dpx;font-weight:700;" % s(10))
        else:
            when.setStyleSheet("color:#64748b;font-size:%dpx;" % s(10))
        top.addWidget(when)
        g.addLayout(top)
        short, full = sd_texts(t)
        d = QLabel(sd_plain(short, 90))
        d.setStyleSheet("color:%s;font-size:%dpx;%s" % ("#64748b" if done else "#e2e8f0", s(12),
                                                         "" if done else "font-weight:600;"))
        g.addWidget(d)
        rp = QLabel("👤 " + (sd_responsible(t) or "не назначен"))
        rp.setStyleSheet("color:#a5b4fc;font-size:%dpx;" % s(10))
        g.addWidget(rp)
        for w_ in (num, dot, stl, when, d, rp):
            w_.setAttribute(Qt.WA_TransparentForMouseEvents)
        b.setToolTip("\n\n".join(x for x in (short, full) if x)[:1200])
        self.v.addWidget(b)

    # ── показ ──
    def show_loading(self, shop):
        self._shop = shop
        self._clear()
        self._style()
        self._header(shop, "загружаю заявки из SD…")
        self._place()
        self.show()
        self.raise_()
        self._arm()

    def show_result(self, shop, res, err):
        if getattr(self, "_shop", None) != shop:
            return
        self._clear()
        self._style()
        if err:
            self._header(shop)
            busy = "в браузере" in err
            self._note(("⏸ SD открыт у тебя в браузере — не гружу, чтобы не выбить сессию." if busy else "❌ " + err),
                       "#fbbf24" if busy else "#f87171")
            if busy:
                lb = QPushButton("⬇ Загрузить всё равно"); lb.setObjectName("ovLink")
                lb.setCursor(QCursor(Qt.PointingHandCursor))
                lb.clicked.connect(lambda: (sd_client(self.win.config).force(), self.win._sd_call_overlay(shop)))
                self.v.addWidget(lb, 0, Qt.AlignLeft)
        else:
            acc, ts = res
            if acc is None:
                self._header(shop)
                self._note("В SD нет учётки магазина %s" % shop)
            else:
                n = max(1, min(5, int(self._cfg("sd_ov_count", 3))))
                if self._cfg("sd_ov_open_only", False):
                    ts = [t for t in ts if t.get("state") not in SD_DONE_STATES]
                sc = next((t.get("ShopCode") for t in ts if isinstance(t.get("ShopCode"), dict)), None) or {}
                addr = re.sub(r"^\s*\d+\s*", "", sc.get("title") or "").strip(" ()")
                opened = acc.get("openCalls")
                self._header(shop, "  ·  ".join(x for x in (addr, ("открытых заявок: %s" % opened)
                                                                 if opened is not None else "") if x))
                if not ts:
                    self._note("Заявок нет" if not self._cfg("sd_ov_open_only", False) else "Открытых заявок нет 🎉")
                for t in ts[:n]:
                    self._row(t)
                lk = QPushButton("Все заявки магазина в SD  →"); lk.setObjectName("ovLink")
                lk.setCursor(QCursor(Qt.PointingHandCursor))
                lk.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(sd_ticket_url(acc["UUID"]))))
                self.v.addWidget(lk, 0, Qt.AlignRight)
        self.adjustSize()
        self._place()
        self.show()
        self._arm()

    def _arm(self):
        sec = int(self._cfg("sd_ov_hide", 30) or 0)
        self._hide_t.stop()
        if sec > 0:
            self._hide_t.start(sec * 1000)

    def enterEvent(self, e):
        self._hide_t.stop()              # пока мышь над оверлеем — не прячем
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._arm()
        super().leaveEvent(e)

    def _place(self):
        self.adjustSize()
        cfg = self.win.config
        corner = cfg.get("sd_ov_corner", "top-right")
        screens = QApplication.screens()
        idx = max(0, min(int(cfg.get("sd_ov_monitor", 0)), len(screens) - 1))
        g = screens[idx].availableGeometry()
        w, h, m = self.width(), self.sizeHint().height(), 12
        if corner == "custom" and cfg.get("sd_ov_pos"):
            x, y = cfg["sd_ov_pos"]
            vg = QApplication.primaryScreen().virtualGeometry()
            x, y = max(vg.left(), min(x, vg.right() - w)), max(vg.top(), min(y, vg.bottom() - h))
        elif corner == "top-left":
            x, y = g.left() + m, g.top() + m
        elif corner == "bottom-left":
            x, y = g.left() + m, g.bottom() - h - m
        elif corner == "bottom-right":
            x, y = g.right() - w - m, g.bottom() - h - m
        elif corner == "top-center":
            x, y = g.left() + (g.width() - w) // 2, g.top() + m
        else:
            x, y = g.right() - w - m, g.top() + m
        self.move(x, y)

    # ── перетаскивание: запоминает место («Где перетащил») ──
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag = e.globalPos() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._drag is not None:
            self._drag = None
            cfg = self.win.config
            cfg["sd_ov_corner"] = "custom"
            cfg["sd_ov_pos"] = [self.x(), self.y()]
            save_config(cfg)
        super().mouseReleaseEvent(e)

    @classmethod
    def get(cls, win):
        if cls._inst[0] is None:
            cls._inst[0] = cls(win)
        return cls._inst[0]


SD_ESC_MAIL_TEXT = "Добрый день!\n\nУточните статус запроса"
# M-Core: запрос уходит на integr@, а эскалация — ответственному и руководителю
SD_ESC_MCORE_TO = ["levne@m-core.pro"]
SD_ESC_MCORE_CC_ADD = ["kuralimovall@m-core.pro"]


def _sd_esc_addrs(o):
    """Адресаты эскалации: для M-Core — levne@ и в копию kuralimovall@ (к копии исходного запроса)."""
    to, cc = list(o["to"]), list(o["cc"])
    if "m-core" in (o["tpl"].get("name", "") + " ".join(o["to"])).lower():
        to = list(SD_ESC_MCORE_TO)
        low = " ".join(cc).lower()
        cc += [a for a in SD_ESC_MCORE_CC_ADD if a.lower() not in low]
    return to, cc


def sd_esc_original(t, cfg):
    """Исходный запрос подрядчику для цитаты: из отправленных через «Письмо по шаблону»
    (по номеру заявки), а если его нет — собирается из данных SD по шаблону M-Core.
    -> dict(tpl, values, to, cc, subject, date, saved)."""
    num = str(t.get("number") or "")
    rec = (cfg.get("mail_sent") or {}).get(num)
    tpls = {x["name"]: x for x in mail_load_templates()}
    if rec and rec.get("tpl") in tpls:
        tpl = tpls[rec["tpl"]]
        return dict(tpl=tpl, values=rec.get("values") or {}, to=rec.get("to") or [], cc=rec.get("cc") or [],
                    subject=rec.get("subject") or "", date=rec.get("date") or "", saved=True)
    tpl = next(iter(tpls.values()))                    # «Запрос в M-Core (выезд инженера)»
    sc = t.get("ShopCode") if isinstance(t.get("ShopCode"), dict) else {}
    shop = sd_shop_of(t)
    m = re.match(r"^\s*\d+\s*\((.*)\)\s*$", sc.get("title") or "")
    place = (m.group(1) if m else "").split(",", 1)
    short, full = sd_texts(t)
    pr = t.get("priority") if isinstance(t.get("priority"), dict) else {}
    prt = (pr.get("title") or "").lower()
    pri = next((v for k, v in (("сроч", "СРОЧНЫЙ"), ("высок", "ВЫСОКИЙ"), ("средн", "СРЕДНИЙ"), ("низк", "НИЗКИЙ"))
                if k in prt), "")
    values = {"sd_id": num, "org": "КАРИ", "shop": shop, "city": place[0].strip(),
              "address": place[1].strip() if len(place) > 1 else "", "contact": "Администрация магазина",
              "desc": full or short, "priority": pri,
              "date": (sd_parse_dt(t.get("registrationDate")) or datetime.now()).strftime("%d.%m.%Y")}
    to, cc = mail_recipients(tpl, values)
    return dict(tpl=tpl, values=values, to=to, cc=cc, subject=mail_fill(tpl.get("subject", ""), values),
                date=sd_dt_short(t.get("registrationDate")), saved=False)


def sd_esc_mail(t, cfg, to, cc, subject, text, me_name):
    """-> (html, plain) письма-эскалации: только текст (без цитаты исходного запроса —
    отвечают обычно в другую ветку переписки)."""
    import html as _h
    f = "font-family:Calibri,Arial,sans-serif;font-size:11pt;"
    html = '<html><head><meta charset="utf-8"></head><body style="%s">%s</body></html>' % (
        f, _h.escape(text).replace("\n", "<br>"))
    return html, text


class SdEscMailDialog(QDialog):
    """Письмо-эскалация подрядчику: «RE: <исходная тема>», те же адресаты, текст + цитата запроса."""

    def __init__(self, win, t):
        super().__init__(win, Qt.Window | Qt.FramelessWindowHint)
        self.win, self.t = win, t
        cfg = win.config
        self.o = sd_esc_original(t, cfg)
        self.setObjectName("escDlg")
        self.resize(780, 400)
        self.setStyleSheet(
            "#escDlg{background:#0f1118;border:1px solid #2d3748;}QLabel{background:transparent;color:#94a3b8;font-size:12px;}"
            "QLineEdit,QPlainTextEdit,QComboBox{background:#161b27;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;padding:5px 8px;}QLineEdit:focus,QPlainTextEdit:focus{border-color:#3b82f6;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;selection-background-color:#3b82f6;}"
            + combo_arrow_css())
        outer = QVBoxLayout(self); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        outer.addWidget(_DialogTitleBar(self, "Эскалация заявки №%s" % t.get("number", "?"), icon="🔺"))
        v = QVBoxLayout(); v.setContentsMargins(14, 12, 14, 12); v.setSpacing(8)
        outer.addLayout(v, 1)
        src = QLabel(("✅ Тема и адресаты — из запроса, отправленного из MAoS %s" % self.o["date"]) if self.o["saved"] else
                     "ℹ Тема собрана из данных SD — проверь адресатов.")
        src.setWordWrap(True)
        src.setStyleSheet("color:%s;font-size:12px;" % ("#86efac" if self.o["saved"] else "#fbbf24"))
        v.addWidget(src)
        g = QGridLayout(); g.setHorizontalSpacing(8); g.setVerticalSpacing(6)
        self.to = QComboBox(); self.to.setEditable(True)
        hist = [x for x in (cfg.get("sd_esc_to_hist") or [])]
        esc_to, esc_cc = _sd_esc_addrs(self.o)
        first = (cfg.get("sd_esc_to_by") or {}).get(str(t.get("number"))) or "; ".join(esc_to)
        for x in [first] + [h for h in hist if h != first]:
            if x:
                self.to.addItem(x)
        self.to.setEditText(first)
        self.to.lineEdit().setPlaceholderText("кому — например, инженер подрядчика, который ответил на запрос")
        self.cc = QLineEdit("; ".join(esc_cc))
        subj = self.o["subject"] or "Запрос ООО Кари %s//%s" % (t.get("number"), sd_shop_of(t))
        self.subj = QLineEdit(subj if subj.upper().startswith("RE:") else "RE: " + subj)
        for r, (cap, w_) in enumerate((("Кому:", self.to), ("Копия:", self.cc), ("Тема:", self.subj))):
            g.addWidget(QLabel(cap), r, 0); g.addWidget(w_, r, 1)
        g.setColumnStretch(1, 1)
        v.addLayout(g)
        self.text = QPlainTextEdit(cfg.get("sd_esc_text") or SD_ESC_MAIL_TEXT)
        self.text.setStyleSheet("QPlainTextEdit{font-size:13px;}")
        v.addWidget(self.text, 1)
        row = QHBoxLayout()
        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        row.addWidget(self.hint, 1)
        cb = QPushButton("📋 Скопировать")
        ob = QPushButton("✉  Открыть в %s" % mail_client_name(cfg.get("mail_client")))
        for b, prim in ((cb, False), (ob, True)):
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.setStyleSheet("QPushButton{background:%s;color:#fff;border:none;border-radius:7px;padding:8px 14px;"
                            "font-weight:700;}QPushButton:hover{background:%s;}"
                            % (("#d97706", "#f59e0b") if prim else ("#1e293b", "#334155")))
            row.addWidget(b)
        v.addLayout(row)
        cb.clicked.connect(self._copy)
        ob.clicked.connect(self._open)
        for w_ in (self.cc, self.subj):
            w_.textChanged.connect(self._render)
        self.to.editTextChanged.connect(self._render)
        self.text.textChanged.connect(self._render)
        self._render()

    def _addr(self, s):
        return [x.strip() for x in re.split(r"[;,]", s or "") if x.strip()]

    def _parts(self):
        me = self.win.config.get("sd_me_title") or getpass.getuser()
        return sd_esc_mail(self.t, self.win.config, self._addr(self.to.currentText()), self._addr(self.cc.text()),
                           self.subj.text().strip(), self.text.toPlainText().strip(), me)

    def _render(self):
        pass                                     # предпросмотр не нужен: в письме только этот текст

    def _remember(self):
        cfg = self.win.config
        to = self.to.currentText().strip()
        cfg["sd_esc_text"] = self.text.toPlainText().strip()
        if to:
            cfg["sd_esc_to_hist"] = ([to] + [x for x in (cfg.get("sd_esc_to_hist") or []) if x != to])[:15]
            by = cfg.setdefault("sd_esc_to_by", {})
            by[str(self.t.get("number"))] = to
        sent = cfg.setdefault("sd_esc_sent", {})
        sent[self.t.get("UUID")] = datetime.now().strftime("%Y.%m.%d %H:%M:%S")
        save_config(cfg)
        dlg = getattr(self.win, "_sd_dlg", None)
        if dlg is not None and dlg.isVisible():
            dlg.fill(dlg._last)

    def _open(self):
        to = self._addr(self.to.currentText())
        if not to:
            self.hint.setStyleSheet("color:#f87171;font-size:11px;")
            self.hint.setText("Укажи, кому писать")
            return
        html, plain = self._parts()
        try:
            import tempfile
            folder = os.path.join(tempfile.gettempdir(), "MAoS_mail")
            os.makedirs(folder, exist_ok=True)
            subject = self.subj.text().strip()
            path = os.path.join(folder, (re.sub(r'[\\/:*?"<>|]+', "_", subject)[:80] or "Эскалация") + ".eml")
            with open(path, "wb") as fh:
                fh.write(mail_build_eml({"to": to, "cc": self._addr(self.cc.text())}, subject, html, plain))
            client = self.win.config.get("mail_client") or {"kind": "default"}
            mail_open_eml(path, client)
            self._remember()
            self.hint.setStyleSheet("color:#86efac;font-size:11px;")
            self.hint.setText("✅ Письмо открыто в %s — проверь и нажми «Отправить»." % mail_client_name(client))
        except Exception as e:
            logging.error("Эскалация, письмо: %s", e)
            self.hint.setStyleSheet("color:#f87171;font-size:11px;")
            self.hint.setText("Не удалось открыть письмо (%s). Нажми «Скопировать» и вставь в новое письмо." % e)

    def _copy(self):
        html, plain = self._parts()
        md = QMimeData(); md.setHtml(html); md.setText(plain)
        QApplication.clipboard().setMimeData(md)
        self._remember()
        self.hint.setStyleSheet("color:#86efac;font-size:11px;")
        self.hint.setText("📋 Текст скопирован — вставь в ответ на письмо подрядчику (Ctrl+V).")


class SdMyDialog(QDialog):
    """«Мои заявки» — открытые заявки, где я ответственный: плитки-итоги, фильтры, карточки заявок."""
    SORTS = (("Сначала новые", "new"), ("По сроку", "deadline"), ("По статусу", "state"), ("По магазину", "shop"))

    def __init__(self, win):
        super().__init__(win, Qt.Window | Qt.FramelessWindowHint)
        self.win = win
        cfg = win.config
        self.setWindowTitle("🎫 Мои заявки в SD")
        self.resize(1000, 680)
        self.setObjectName("sdDlg")
        self._drag = None
        self.setStyleSheet(
            "#sdDlg{background:#0f1118;border:1px solid #232838;}"
            "QLabel{background:transparent;}"
            "QLineEdit{background:#171a26;border:1px solid #232838;border-radius:9px;padding:7px 10px;"
            "color:#f1f5f9;font-size:13px;}QLineEdit:focus{border-color:#3b82f6;}"
            "QComboBox{background:#171a26;border:1px solid #232838;border-radius:9px;padding:6px 10px;color:#cbd5e1;}"
            "QCheckBox{color:#94a3b8;font-size:12px;}"
            "QScrollArea{background:transparent;border:none;}")
        v = QVBoxLayout(self); v.setContentsMargins(18, 16, 18, 14); v.setSpacing(12)
        # ── шапка ──
        head = QHBoxLayout()
        tl = QVBoxLayout(); tl.setSpacing(0)
        t1 = QLabel("🎫  Мои заявки")
        t1.setStyleSheet("color:#f1f5f9;font-size:20px;font-weight:800;")
        tl.addWidget(t1)
        self.status = QLabel("")
        self.status.setStyleSheet("color:#64748b;font-size:12px;")
        tl.addWidget(self.status)
        head.addLayout(tl, 1)
        rb = QPushButton("🔄  Обновить")
        rb.setCursor(QCursor(Qt.PointingHandCursor))
        rb.setStyleSheet("QPushButton{background:#1e3a5f;color:#bfdbfe;border:none;border-radius:9px;padding:8px 14px;"
                         "font-weight:700;}QPushButton:hover{background:#2563eb;color:#fff;}")
        rb.clicked.connect(self._refresh)
        head.addWidget(rb)
        head.addSpacing(6)
        for sym, tip, slot, hov in (("—", "Свернуть", self.showMinimized, "#2d3748"),
                                    ("□", "Развернуть", self._toggle_max, "#2d3748"),
                                    ("✕", "Закрыть", self.close, "#dc2626")):
            b = QPushButton(sym)
            b.setToolTip(tip)
            b.setFixedSize(34, 30)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.setStyleSheet("QPushButton{background:transparent;border:none;border-radius:8px;color:#94a3b8;"
                            "font-size:14px;}QPushButton:hover{background:%s;color:#fff;}" % hov)
            b.clicked.connect(slot)
            head.addWidget(b, 0, Qt.AlignTop)
        v.addLayout(head)
        # ── плитки ──
        tiles = QHBoxLayout(); tiles.setSpacing(10)
        self.tiles = {}
        for key, icon, cap, col in (("all", "📋", "Открыто", "#3b82f6"), ("late", "⏰", "Просрочено", "#ef4444"),
                                    ("urgent", "🚨", "Срочные", "#f97316"), ("esc", "🔺", "Эскалация", "#f59e0b"),
                                    ("done", "✅", "Закрыто сегодня", "#22c55e")):
            b = QPushButton()
            b.setCheckable(True)
            b.setCursor(QCursor(Qt.PointingHandCursor) if b.isCheckable() else QCursor(Qt.ArrowCursor))
            b.setMinimumHeight(74)
            b.setStyleSheet(
                "QPushButton{background:#171a26;border:1px solid #232838;border-radius:12px;text-align:left;padding:0;}"
                "QPushButton:hover{border-color:%s;}QPushButton:checked{background:#1d2232;border:2px solid %s;}"
                % (col if b.isCheckable() else "#232838", col))
            bl = QVBoxLayout(b); bl.setContentsMargins(14, 8, 14, 8); bl.setSpacing(0)
            n = QLabel("—"); n.setStyleSheet("color:%s;font-size:26px;font-weight:800;" % col)
            c = QLabel("%s  %s" % (icon, cap)); c.setStyleSheet("color:#94a3b8;font-size:12px;font-weight:600;")
            for w_ in (n, c):
                w_.setAttribute(Qt.WA_TransparentForMouseEvents)
                bl.addWidget(w_)
            tiles.addWidget(b, 1)
            self.tiles[key] = (b, n)
        self.only_late = self.tiles["late"][0]
        self.only_urgent = self.tiles["urgent"][0]
        self.only_esc = self.tiles["esc"][0]
        self.only_esc.setToolTip("Заявки в «Ожидании реакции подрядчика», где ты давно не писал комментарий")
        self.mode = "open"                   # open — мои открытые, done — выполненные сегодня
        self.tiles["all"][0].setToolTip("Мои открытые заявки")
        self.tiles["done"][0].setToolTip("Показать заявки, выполненные сегодня")
        self.tiles["all"][0].clicked.connect(lambda: self._set_mode("open"))
        self.tiles["done"][0].clicked.connect(lambda: self._set_mode("done" if self.mode != "done" else "open"))
        self._last = None
        for b, key in ((self.only_late, "sd_f_late"), (self.only_urgent, "sd_f_urgent"), (self.only_esc, "sd_f_esc")):
            b.setChecked(bool(cfg.get(key, False)))       # восстановить из настроек (статусы уже сохранены)
            b.toggled.connect(lambda val, _k=key: (cfg.__setitem__(_k, val), save_config(cfg), self.fill(self._last)))
        # подключаем после восстановления: иначе сохранённая «Эскалация» дёргала фильтр до создания окна
        self.only_esc.toggled.connect(self._esc_status_filter)
        v.addLayout(tiles)
        # ── поиск и сортировка ──
        fl = QHBoxLayout(); fl.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("🔎  Номер, магазин или текст заявки")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda: self.fill(self._last))
        fl.addWidget(self.search, 1)
        self.sort = QComboBox()
        for title, key in self.SORTS:
            self.sort.addItem(title, key)
        self.sort.setCurrentIndex(max(0, self.sort.findData(cfg.get("sd_sort", "new"))))
        self.sort.currentIndexChanged.connect(
            lambda: (cfg.__setitem__("sd_sort", self.sort.currentData()), save_config(cfg), self.fill(self._last)))
        fl.addWidget(self.sort)
        clr = QPushButton("✖  Сбросить")
        clr.setCursor(QCursor(Qt.PointingHandCursor))
        clr.setStyleSheet("QPushButton{background:transparent;color:#94a3b8;border:1px solid #232838;border-radius:9px;"
                          "padding:7px 12px;}QPushButton:hover{color:#fff;border-color:#475569;}")
        clr.clicked.connect(self._reset)
        fl.addWidget(clr)
        v.addLayout(fl)
        # ── статусы: плашки-переключатели ──
        srow = QHBoxLayout(); srow.setSpacing(8)
        self.chips_box = QWidget()
        self.chips = _SdFlow(self.chips_box, 6)
        srow.addWidget(self.chips_box, 1)
        self.hide_info = QCheckBox("Скрыть «Запрос информации у пользователя»")
        self.hide_info.setChecked("slahold" in (cfg.get("sd_hide_states") or []))
        self.hide_info.toggled.connect(self._toggle_info)
        srow.addWidget(self.hide_info, 0, Qt.AlignTop)
        v.addLayout(srow)
        # ── список ──
        self.area = QScrollArea()
        self.area.setWidgetResizable(True)
        self.area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list_w = QWidget()
        self.list_w.setStyleSheet("background:transparent;")
        self.list_l = QVBoxLayout(self.list_w); self.list_l.setContentsMargins(0, 0, 6, 0); self.list_l.setSpacing(8)
        self.area.setWidget(self.list_w)
        v.addWidget(self.area, 1)
        from PyQt5.QtWidgets import QSizeGrip
        grip = QSizeGrip(self)
        grip.setFixedSize(14, 14)
        v.addWidget(grip, 0, Qt.AlignRight | Qt.AlignBottom)
        v.setContentsMargins(18, 14, 8, 4)
        self._last = None
        self._cards = []

    # ── своя шапка: перетаскивание, двойной клик — развернуть ──
    def _toggle_max(self):
        self.showNormal() if self.isMaximized() else self.showMaximized()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.pos().y() < 70 and not self.isMaximized():
            self._drag = e.globalPos() - self.frameGeometry().topLeft()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._drag)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        if e.pos().y() < 70:
            self._toggle_max()
        super().mouseDoubleClickEvent(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(e)

    # ── фильтр статусов ──
    def _hidden(self):
        return set(self.win.config.get("sd_hide_states") or [])

    def _set_hidden(self, hide):
        cfg = self.win.config
        cfg["sd_hide_states"] = sorted(hide)
        save_config(cfg)
        self.hide_info.blockSignals(True)
        self.hide_info.setChecked("slahold" in hide)
        self.hide_info.blockSignals(False)
        self.fill(self._last)
        self.win._sd_update_badge()

    def _esc_status_filter(self, on):
        """«Эскалация» включена — в статусах оставляем только «Ожидание реакции подрядчика»;
        выключена — возвращаем статусы, какие были до неё."""
        cfg = self.win.config
        if not hasattr(self, "hide_info"):
            return
        if on:
            if "sd_esc_prev_hide" not in cfg:
                cfg["sd_esc_prev_hide"] = sorted(self._hidden())
            codes = set(SD_STATES) | {t.get("state") for t in (self._last or []) if t.get("state")}
            self._set_hidden(codes - {SD_ESC_STATE})
        elif "sd_esc_prev_hide" in cfg:
            self._set_hidden(set(cfg.pop("sd_esc_prev_hide") or []))

    def _toggle_esc_ignore(self, uuid):
        cfg = self.win.config
        ign = list(cfg.get("sd_esc_ignore") or [])
        if uuid in ign:
            ign.remove(uuid)
        else:
            ign.append(uuid)
        cfg["sd_esc_ignore"] = ign
        save_config(cfg)
        self.fill(self._last)
        self.win._sd_update_badge()

    def _toggle_info(self, on):
        hide = self._hidden()
        (hide.add if on else hide.discard)("slahold")
        self._set_hidden(hide)

    def _build_chips(self, lst, hide):
        while self.chips.count():
            it = self.chips.takeAt(0)
            w_ = it.widget()
            if w_ is not None:
                w_.hide()
                w_.setParent(None)
                w_.deleteLater()
        counts = {}
        for t in lst or []:
            counts[t.get("state")] = counts.get(t.get("state"), 0) + 1
        codes = sorted(set(counts), key=lambda c: (-counts.get(c, 0), sd_state_title(c)))
        for c in codes:
            on = c not in hide
            col = sd_state_color(c)
            b = QPushButton("●  %s  %d" % (sd_state_title(c), counts.get(c, 0)))
            b.setCheckable(True)
            b.setChecked(on)
            b.setCursor(QCursor(Qt.PointingHandCursor))
            b.setToolTip("Нажми, чтобы %s заявки с этим статусом" % ("скрыть" if on else "показать"))
            b.setStyleSheet(
                "QPushButton{background:transparent;color:#64748b;border:1px dashed #334155;border-radius:10px;"
                "padding:4px 11px;font-size:12px;}"
                "QPushButton:checked{background:%s;color:%s;border:1px solid %s;border-radius:10px;font-weight:600;}"
                "QPushButton:hover{border-color:#94a3b8;}" % (col, sd_state_fg(c), col))
            b.toggled.connect(lambda val, _c=c: self._set_hidden((self._hidden() - {_c}) if val else (self._hidden() | {_c})))
            self.chips.addWidget(b)
        self.chips_box.setMinimumHeight(self.chips.heightForWidth(max(200, self.chips_box.width())))

    def _set_mode(self, mode):
        self.mode = mode
        self.tiles["all"][0].setChecked(mode == "open")
        self.tiles["done"][0].setChecked(mode == "done")
        for b in (self.only_late, self.only_urgent, self.only_esc):
            b.setEnabled(mode == "open")
        self.chips_box.setVisible(mode == "open")
        self.hide_info.setVisible(mode == "open")
        self.sort.setVisible(mode == "open")
        self.area.verticalScrollBar().setValue(0)
        self.fill(self._last)

    def _reset(self):
        if self.mode != "open":
            self._set_mode("open")
        self.search.clear()
        for b in (self.only_late, self.only_urgent, self.only_esc):
            b.setChecked(False)
        self._set_hidden(set())

    def _refresh(self):
        self.status.setText("⏳ обновляю…")
        self.win._sd_force_refresh()

    def _match_text(self, t, q):
        if not q:
            return True
        hay = " ".join((str(t.get("number", "")), sd_shop_of(t), " ".join(sd_texts(t)))).lower()
        return all(w in hay for w in q.lower().split())

    def _match(self, t, hide, q):
        if t.get("state") in hide:
            return False
        if self.only_late.isChecked() and not self.win._sd_overdue(t):
            return False
        if self.only_urgent.isChecked() and not sd_is_urgent(t, self.win.config):
            return False
        if self.only_esc.isChecked() and not sd_escalation(t, self.win.config)[0]:
            return False
        if q:
            hay = " ".join((str(t.get("number", "")), sd_shop_of(t), " ".join(sd_texts(t)),
                            ((t.get("ShopCode") or {}).get("title") or "") if isinstance(t.get("ShopCode"), dict) else "",
                            sd_state_title(t.get("state")))).lower()
            return all(w in hay for w in q.lower().split())
        return True

    def _sorted(self, rows):
        k = self.sort.currentData()
        if k == "deadline":
            far = datetime(2999, 1, 1)
            return sorted(rows, key=lambda t: sd_parse_dt(t.get("deadLineTime")) or far)
        if k == "state":
            return sorted(rows, key=lambda t: (sd_state_title(t.get("state")), -sd_uuid_num(t.get("UUID"))))
        if k == "shop":
            return sorted(rows, key=lambda t: (sd_shop_of(t) or "~", -sd_uuid_num(t.get("UUID"))))
        return sorted(rows, key=lambda t: -sd_uuid_num(t.get("UUID")))

    def rowCount(self):
        return len(self._cards)

    def fill(self, lst):
        self._last = lst
        hide = self._hidden()
        if lst is None:
            self.status.setText("⏳ загружаю заявки из SD…")
            return
        cfg = self.win.config
        late = sum(1 for t in lst if self.win._sd_overdue(t))
        urg = sum(1 for t in lst if sd_is_urgent(t, cfg))
        esc = sum(1 for t in lst if sd_escalation(t, cfg)[0])
        done = getattr(self.win, "_sd_done_today", None)
        for key, val in (("all", len(lst)), ("late", late), ("urgent", urg), ("esc", esc), ("done", done)):
            self.tiles[key][1].setText("—" if val is None else str(val))
        q = self.search.text().strip()
        self.tiles["all"][0].setChecked(self.mode == "open")
        self.tiles["done"][0].setChecked(self.mode == "done")
        if self.mode == "done":
            src = getattr(self.win, "_sd_done_list", None) or []
            rows = [t for t in src if self._match_text(t, q)]
            lst_n = len(src)
        else:
            rows = self._sorted([t for t in lst if self._match(t, hide, q)])
            lst_n = len(lst)
        who = cfg.get("sd_me_title", "")
        self.status.setText("%s%s%sобновлено %s%s" % (
            who, " · " if who else "", "✅ выполненные сегодня · " if self.mode == "done" else "", time.strftime("%H:%M"),
            (" · показано %d из %d" % (len(rows), lst_n)) if len(rows) != lst_n else ""))
        if self.mode == "open":
            self._build_chips(lst, hide)
        while self.list_l.count():
            it = self.list_l.takeAt(0)
            w_ = it.widget()
            if w_ is not None:
                w_.hide()
                w_.setParent(None)
                w_.deleteLater()
        self._cards = []
        if not rows:
            if self.mode == "done":
                msg = "🔍\nПо поиску ничего не нашлось" if lst_n else "☕\nСегодня ещё ничего не выполнено"
            else:
                msg = "🎉\nОткрытых заявок нет — красота!" if not lst else "🔍\nПо фильтру ничего не нашлось"
            e = QLabel(msg)
            e.setAlignment(Qt.AlignCenter)
            e.setStyleSheet("color:#64748b;font-size:16px;padding:40px;")
            self.list_l.addWidget(e)
        for t in rows:
            c = _SdTicketCard(self, t)
            self._cards.append(c)
            self.list_l.addWidget(c)
        self.list_l.addStretch()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "chips"):
            QTimer.singleShot(0, lambda: self.chips_box.setMinimumHeight(
                self.chips.heightForWidth(max(200, self.chips_box.width()))))


def sd_responsible(t, short=False):
    """Кто ответственный: сотрудник, а если не назначен — команда (линия)."""
    e = t.get("responsibleEmployee") if isinstance(t.get("responsibleEmployee"), dict) else {}
    tm = t.get("responsibleTeam") if isinstance(t.get("responsibleTeam"), dict) else {}
    name = (e.get("title") or "").strip()
    if name and short:
        p = name.split()
        name = "%s %s." % (p[0], p[1][:1]) if len(p) >= 2 else name      # «Павлов Д.»
    return name or (tm.get("title") or "").strip()


def sd_shop_of(t):
    """Номер магазина в заявке: «Код объекта» (ShopCode), иначе имя клиента (учётка магазина — номер)."""
    sc = t.get("ShopCode") if isinstance(t.get("ShopCode"), dict) else {}
    for v in (sc.get("code"), sc.get("title"), (t.get("clientEmployee") or {}).get("title"), t.get("clientName")):
        m = re.match(r"^\s*(\d{4,6})\b", str(v or ""))
        if m:
            return m.group(1)
    return ""


def diag_run_check(c, ctx):
    """Одна проверка из белого списка. -> dict (без паролей)."""
    t0 = time.monotonic()
    typ = c.get("type")
    res = {"type": typ, "ok": False}
    try:
        if typ not in DIAG_TYPES:
            raise ValueError("проверка «%s» не разрешена" % typ)
        host = str(c.get("host") or "")
        if typ in ("http", "sd"):
            import urllib.parse as _up
            u = _up.urlsplit(str(c.get("url") or ""))
            host = u.hostname or ""
            if u.scheme not in ("http", "https"):
                raise ValueError("только http/https")
        if typ == "snapshot" and str(c.get("url", "")).startswith("rtsp://"):
            import urllib.parse as _up
            host = _up.urlsplit(ctx.fill(c["url"])).hostname or ""
        if not diag_host_ok(host):
            raise ValueError("адрес %r вне сети Kari — агент к нему не обращается" % host)
        timeout = max(1.0, min(float(c.get("timeout", 5)), 15.0))
        if typ == "dns":
            res["ips"] = sorted({ai[4][0] for ai in socket.getaddrinfo(host, None)})
        elif typ == "ports":
            import concurrent.futures as _cf
            ports = [int(p) for p in (c.get("ports") or [])][:64]
            with _cf.ThreadPoolExecutor(max_workers=min(32, max(1, len(ports)))) as ex:
                st = list(ex.map(lambda p: (p, _dvr_port_open(host, p, timeout)), ports))
            res["open"] = [p for p, o in st if o]
            res["closed"] = [p for p, o in st if not o]
        elif typ == "ping":
            n = max(1, min(int(c.get("count", 3)), 6))
            cmd = ["ping", "-n" if os.name == "nt" else "-c", str(n), host]
            out = subprocess.run(cmd, capture_output=True, timeout=n * 3 + 5,
                                 creationflags=NO_WINDOW if os.name == "nt" else 0)
            res["output"] = out.stdout.decode("cp866" if os.name == "nt" else "utf-8", "replace")[-3000:]
        elif typ == "http":
            import urllib.request
            import urllib.error
            url = ctx.fill(str(c["url"]))
            handlers = []
            if c.get("auth") == "saved":
                pm = urllib.request.HTTPPasswordMgrWithDefaultRealm()
                pm.add_password(None, url, ctx.user, ctx.pwd)
                handlers += [urllib.request.HTTPDigestAuthHandler(pm), urllib.request.HTTPBasicAuthHandler(pm)]
            import ssl
            sctx = ssl.create_default_context()
            sctx.check_hostname = False
            sctx.verify_mode = ssl.CERT_NONE                  # у регистраторов самоподписанные сертификаты
            handlers.append(urllib.request.HTTPSHandler(context=sctx))
            op = urllib.request.build_opener(*handlers)
            req = urllib.request.Request(url, method=c.get("method", "GET") if c.get("method") in ("GET", "HEAD") else "GET",
                                         headers={"User-Agent": "Mozilla/5.0 MAoS-diag"})
            try:
                with op.open(req, timeout=timeout) as r:
                    body = r.read(int(min(c.get("max", 65536), 262144)))
                    res["status"], res["headers"] = r.status, dict(r.headers)
            except urllib.error.HTTPError as e:
                body = e.read(16384)
                res["status"], res["headers"] = e.code, dict(e.headers)
            txt = body.decode("utf-8", "replace")
            m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.I | re.S)
            res["title"] = m.group(1).strip()[:120] if m else ""
            res["body"] = ctx.mask(txt)
        elif typ == "rtsp":
            res["response"] = _diag_rtsp(host, int(c.get("port", 554)), str(c.get("path", "/")),
                                         "DESCRIBE" if c.get("method") == "DESCRIBE" else "OPTIONS",
                                         ctx, c.get("auth", "none"), timeout)
        elif typ == "raw":
            parts = c.get("send") or []
            data = b""
            for pt in parts[:32]:
                if "hex" in pt:
                    data += bytes.fromhex(ctx.fill(str(pt["hex"])))
                elif "text" in pt:
                    data += ctx.fill(str(pt["text"])).replace("\\r", "\r").replace("\\n", "\n").encode("utf-8")
            if len(data) > 16384:
                raise ValueError("слишком большой запрос")
            want = max(1, min(int(c.get("read", 4096)), 65536))
            with socket.create_connection((host, int(c["port"])), timeout=timeout) as s:
                if c.get("tls"):
                    import ssl
                    sc = ssl.create_default_context(); sc.check_hostname = False; sc.verify_mode = ssl.CERT_NONE
                    s = sc.wrap_socket(s, server_hostname=host)
                s.settimeout(timeout)
                if data:
                    s.sendall(data)
                buf = b""
                t_end = time.monotonic() + max(0.2, min(float(c.get("wait", 3)), 10.0))
                while len(buf) < want and time.monotonic() < t_end:
                    try:
                        part = s.recv(want - len(buf))
                    except socket.timeout:
                        break
                    if not part:
                        break
                    buf += part
            res["reply"] = _diag_preview(ctx.mask(buf), want)
        elif typ == "dvrip":
            port = int(c.get("port", DVRIP_PORT))
            cli, j, why = _dvrip_login_raw(host, ctx.user, ctx.pwd, port, timeout)
            res["login"] = {k: v for k, v in (j or {}).items() if k.lower() not in ("password",)}
            if cli is None:
                raise RuntimeError(why)
            try:
                for q in (c.get("ask") or [])[:8]:
                    mid = int(q.get("msg", 1020))
                    if mid not in DIAG_DVRIP_READ:
                        res.setdefault("asked", []).append({"msg": mid, "error": "только чтение: %s" % sorted(DIAG_DVRIP_READ)})
                        continue
                    body = {"Name": str(q.get("name", "SystemInfo"))[:60], "SessionID": "0x%08X" % cli.session_id}
                    try:
                        cli.sock.settimeout(min(timeout, 6.0))
                        cli._send(mid, json.dumps(body).encode() + b"\x0a")
                        rmid, data = cli._recv_packet()
                        try:
                            val = cli._parse_json(data)
                        except Exception:
                            val = _diag_preview(data)
                        res.setdefault("asked", []).append({"msg": mid, "reply_msg": rmid,
                                                            "reply": json.loads(ctx.mask(json.dumps(val, ensure_ascii=False)))})
                    except Exception as e:
                        res.setdefault("asked", []).append({"msg": mid, "error": "%s: %s" % (type(e).__name__, e)})
                        break                         # соединение, скорее всего, уже не в порядке
            finally:
                try:
                    cli.sock.close()
                except Exception:
                    pass
        elif typ == "probe":
            log = []
            lines, opened, title, rserv = dvr_fingerprint(host, str(c.get("rtsp_port", 554)))
            log += lines
            vendor = detect_dvr_type(host)
            log.append("Тип по странице/портам: %s" % (vendor or "не определён"))
            v, idx, reason = dvr_probe_stream(host, str(c.get("rtsp_port", 554)), ctx.user, ctx.pwd, vendor, log=log)
            res["result"] = {"type": v, "variant": idx if not isinstance(idx, list) else "список", "reason": reason}
            res["log"] = [ctx.mask(x) for x in log]
        elif typ == "sd":
            if not ctx.allow_sd:
                raise PermissionError("запросы к Naumen SD выключены в окне агента")
            st, hd, body, trail = sd_get(str(c["url"]), timeout, headers={"Accept": c["accept"]} if c.get("accept") else None,
                                         cookies=ctx.sd_cookies, max_bytes=int(min(c.get("max", 262144), 1048576)))
            res["session"] = bool(ctx.sd_cookies)
            res["status"], res["trail"] = st, trail
            res["headers"] = {k: v for k, v in hd.items()
                              if k.lower() in ("content-type", "server", "www-authenticate", "location", "x-powered-by")}
            res["cookies"] = sorted({x.split("=", 1)[0].strip() for x in [hd.get("Set-Cookie", "")] if x})
            txt = body.decode("utf-8", "replace")
            try:
                res["json"] = sd_shape(json.loads(txt))
            except Exception:
                res["html"] = sd_html_shape(txt)
                if c.get("js") or str(c["url"]).split("?")[0].endswith(".js"):
                    # код самой SD (не данные) — нужен, чтобы понять её API
                    res["js"] = ctx.mask(txt[:int(min(c.get("max", 60000), 1048576))])
                elif len(txt.strip()) <= 300 and (st >= 400 or not re.search("[А-Яа-яЁё@]", txt)):
                    res["text"] = txt.strip()          # короткий служебный ответ (статус, текст ошибки)
        elif typ == "snapshot":
            if not ctx.allow_snap:
                raise PermissionError("снимки с камер выключены в окне агента")
            url = ctx.fill(str(c.get("url", "")))
            if not url:
                url = dvrip_url(host, int(c.get("port", 8000)), ctx.user, ctx.pwd, int(c.get("ch", 1)),
                                main=bool(c.get("main")))
            got = []
            wk = make_frame_worker(url, 5)
            ev = threading.Event()
            wk.frame_ready.connect(lambda qi: (got.append(qi), ev.set()), Qt.DirectConnection)
            wk.error.connect(lambda e: (got.append(str(e)), ev.set()), Qt.DirectConnection)
            wk.start()
            ev.wait(max(5.0, min(float(c.get("timeout", 15)), 25.0)))
            wk.stop()
            wk.wait(3000)
            if not got:
                raise TimeoutError("кадр не пришёл")
            if isinstance(got[0], str):
                raise RuntimeError(ctx.mask(got[0]))
            qi = got[0]
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QIODevice.WriteOnly)
            qi.save(buf, "JPG", 80)
            res["jpeg_b64"] = base64.b64encode(bytes(ba)).decode()
        res["ok"] = True
    except Exception as e:
        res["error"] = ctx.mask("%s: %s" % (type(e).__name__, e))[:600]
    res["ms"] = int((time.monotonic() - t0) * 1000)
    return res

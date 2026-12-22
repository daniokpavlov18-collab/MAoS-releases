# -*- coding: utf-8 -*-
# MAoS · модуль «diag» — агент диагностики: транспорт и проверки.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class DiagGithub:
    """Файлы в приватном репозитории через GitHub REST API (токен — только на этот репозиторий)."""

    def __init__(self, repo, token):
        self.repo = repo.strip().strip("/")
        self.token = token.strip()

    def _req(self, method, path, body=None, raw=False):
        import urllib.request
        import urllib.error
        url = "https://api.github.com/repos/%s/contents/%s" % (self.repo, path)
        hdr = {"Authorization": "Bearer " + self.token, "User-Agent": "MAoS-diag",
               "Accept": "application/vnd.github.raw" if raw else "application/vnd.github+json",
               "X-GitHub-Api-Version": "2022-11-28"}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            hdr["Content-Type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=hdr, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()

    def list(self, folder):
        st, b = self._req("GET", folder)
        if st == 404:
            return []
        if st != 200:
            raise RuntimeError("GitHub %s: %s" % (st, b[:200].decode("utf-8", "replace")))
        return [(x["name"], x["sha"]) for x in json.loads(b) if x.get("type") == "file"]

    def get(self, path):
        st, b = self._req("GET", path, raw=True)
        if st != 200:
            raise RuntimeError("GitHub %s при чтении %s" % (st, path))
        return b

    def put(self, path, data, msg="update"):
        sha = None
        st, b = self._req("GET", path)
        if st == 200:
            sha = json.loads(b).get("sha")
        body = {"message": msg, "content": base64.b64encode(data).decode()}
        if sha:
            body["sha"] = sha
        st, b = self._req("PUT", path, body)
        if st not in (200, 201):
            raise RuntimeError("GitHub %s при записи: %s" % (st, b[:200].decode("utf-8", "replace")))

    def delete(self, path, sha, msg="cleanup"):
        self._req("DELETE", path, {"message": msg, "sha": sha})


class DiagLocal:
    """То же самое на обычной папке (для проверки без GitHub)."""

    def __init__(self, root):
        self.root = root

    def list(self, folder):
        d = os.path.join(self.root, folder)
        return [(n, n) for n in sorted(os.listdir(d))] if os.path.isdir(d) else []

    def get(self, path):
        with open(os.path.join(self.root, path), "rb") as f:
            return f.read()

    def put(self, path, data, msg=""):
        fp = os.path.join(self.root, path)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        with open(fp, "wb") as f:
            f.write(data)

    def delete(self, path, sha, msg=""):
        try:
            os.remove(os.path.join(self.root, path))
        except OSError:
            pass


def diag_host_ok(host):
    """Только регистраторы и сеть Kari: *.kari.com / *.kari.local и внутренние адреса."""
    import ipaddress
    h = (host or "").strip().lower().rstrip(".")
    if not h or len(h) > 253:
        return False
    if h.endswith(".kari.com") or h.endswith(".kari.local"):
        return True
    try:
        ip = ipaddress.ip_address(h)
        return ip.is_private and not ip.is_loopback and not ip.is_link_local
    except ValueError:
        return False


class _DiagCtx:
    def __init__(self, user, pwd, allow_snap, allow_sd=False):
        self.user, self.pwd, self.allow_snap = user or "", pwd or "", bool(allow_snap)
        self.allow_sd = bool(allow_sd)
        self.sd_cookies = {}            # сессия SD живёт в пределах одного задания

    def mask(self, s):
        if isinstance(s, (bytes, bytearray)):
            s = bytes(s)
            for sec in self._secrets():
                s = s.replace(sec.encode("utf-8", "ignore"), b"***")
            return s
        s = str(s)
        for sec in self._secrets():
            s = s.replace(sec, "***")
        return s

    def _secrets(self):
        import urllib.parse as _up
        out = []
        if len(self.pwd) >= 2:
            out += [self.pwd, _up.quote(self.pwd, safe=""), hashlib.md5(self.pwd.encode()).hexdigest(),
                    base64.b64encode(self.pwd.encode()).decode(), _sofia_hash(self.pwd)]
        return [x for x in dict.fromkeys(out) if x]

    def fill(self, text):
        """Подстановки в задании: {user} {pwd} {pwd_md5} {pwd_md5u} {pwd_b64} {pwd_sofia} {userpwd_b64}."""
        import urllib.parse as _up
        rep = {"{user}": self.user, "{pwd}": self.pwd, "{pwd_q}": _up.quote(self.pwd, safe=""),
               "{pwd_md5}": hashlib.md5(self.pwd.encode()).hexdigest(),
               "{pwd_md5u}": hashlib.md5(self.pwd.encode()).hexdigest().upper(),
               "{pwd_b64}": base64.b64encode(self.pwd.encode()).decode(),
               "{pwd_sofia}": _sofia_hash(self.pwd),
               "{userpwd_b64}": base64.b64encode(("%s:%s" % (self.user, self.pwd)).encode()).decode()}
        for k, v in rep.items():
            text = text.replace(k, v)
        return text


def _diag_preview(b, n=4096):
    b = bytes(b[:n])
    txt = "".join(chr(c) if 32 <= c < 127 or c in (9, 10, 13) else "." for c in b)
    return {"len": len(b), "hex": b.hex(), "text": txt}


def _diag_rtsp(host, port, path, method, ctx, auth, timeout=6.0):
    url = "rtsp://%s:%s%s" % (host, port, path if path.startswith("/") else "/" + path)

    def send(extra=""):
        with socket.create_connection((host, int(port)), timeout=timeout) as s:
            s.settimeout(timeout)
            req = "%s %s RTSP/1.0\r\nCSeq: 2\r\nUser-Agent: MAoS-diag\r\n%s%s\r\n" % (
                method, url, "Accept: application/sdp\r\n" if method == "DESCRIBE" else "", extra)
            s.sendall(req.encode())
            buf = b""
            t0 = time.monotonic()
            while time.monotonic() - t0 < timeout:
                try:
                    part = s.recv(8192)
                except socket.timeout:
                    break
                if not part:
                    break
                buf += part
                if b"\r\n\r\n" in buf:
                    head, _, body = buf.partition(b"\r\n\r\n")
                    m = re.search(rb"Content-Length:\s*(\d+)", head, re.I)
                    if not m or len(body) >= int(m.group(1)):
                        break
            return buf.decode("utf-8", "replace")
    resp = send()
    if auth == "saved" and resp.split("\r\n", 1)[0].find(" 401") > 0:
        m = re.search(r'WWW-Authenticate:\s*Digest\s+(.*)', resp, re.I)
        if m:
            prm = dict(re.findall(r'(\w+)="?([^",]*)"?', m.group(1)))
            ha1 = hashlib.md5(("%s:%s:%s" % (ctx.user, prm.get("realm", ""), ctx.pwd)).encode()).hexdigest()
            ha2 = hashlib.md5(("%s:%s" % (method, url)).encode()).hexdigest()
            rsp = hashlib.md5(("%s:%s:%s" % (ha1, prm.get("nonce", ""), ha2)).encode()).hexdigest()
            extra = ('Authorization: Digest username="%s", realm="%s", nonce="%s", uri="%s", response="%s"\r\n'
                     % (ctx.user, prm.get("realm", ""), prm.get("nonce", ""), url, rsp))
        else:
            extra = "Authorization: Basic %s\r\n" % base64.b64encode(("%s:%s" % (ctx.user, ctx.pwd)).encode()).decode()
        resp = "[1-й ответ 401, повтор с логином]\n" + send(extra)
    return ctx.mask(resp[:12000])


# ── Naumen SD: чтение под учёткой Windows (Kerberos/NTLM через SSPI) ─────
# Только GET. В ответ агенту уходит лишь СТРУКТУРА: имена полей, коды классов и
# статусов, типы значений. Тексты заявок, ФИО, телефоны и т.п. заменяются на «<текст N>».
SD_KEEP_KEYS = {"metaClass", "metaClassCode", "state", "stateCode", "code", "@class", "class", "type",
                "status", "priority", "urgency", "impact", "fqn", "systemState"}
_SD_FQN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\$[A-Za-z0-9_]+)?$")
_SD_UUID = re.compile(r"^([A-Za-z][A-Za-z0-9_]*)\$\d+$")
_SD_DATE = re.compile(r"^\d{4}-\d\d-\d\d([ T]\d\d:\d\d(:\d\d)?)?|^\d\d\.\d\d\.\d{4}")


def sd_shape(v, key=None, depth=0):
    """Обезличенная форма JSON: структура и коды остаются, содержимое — нет."""
    if depth > 8:
        return "<…>"
    if isinstance(v, dict):
        return {str(k)[:60]: sd_shape(x, k, depth + 1) for k, x in list(v.items())[:200]}
    if isinstance(v, list):
        out = [sd_shape(x, key, depth + 1) for x in v[:3]]
        if len(v) > 3:
            out.append("<ещё %d>" % (len(v) - 3))
        return out
    if isinstance(v, bool) or v is None:
        return v
    if isinstance(v, (int, float)):
        return "<число>"
    t = str(v)
    m = _SD_UUID.match(t)
    if m:
        return "%s$<id>" % m.group(1)
    if key in SD_KEEP_KEYS and len(t) <= 80 and _SD_FQN.match(t):
        return t
    if _SD_DATE.match(t):
        return "<дата>"
    return "<текст %d>" % len(t)


def sd_html_shape(txt):
    """Страница без текста: заголовок, формы и поля, скрипты, пути ссылок."""
    import urllib.parse as _up
    out = {}
    m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.I | re.S)
    out["title"] = m.group(1).strip()[:120] if m else ""
    out["meta"] = re.findall(r'<meta[^>]+(?:name|property)="(generator|application-name|version)"[^>]*content="([^"]{0,80})"',
                             txt, re.I)[:5]
    forms = []
    for fm in re.finditer(r"<form\b([^>]*)>(.*?)</form>", txt, re.I | re.S):
        act = re.search(r'action="([^"]*)"', fm.group(1), re.I)
        fields = []
        for tag in re.findall(r"<(?:input|select|textarea)\b[^>]*>", fm.group(2), re.I):
            nm, tp = re.search(r'name="([^"]+)"', tag, re.I), re.search(r'type="([^"]+)"', tag, re.I)
            if nm:
                fields.append([nm.group(1)[:60], tp.group(1)[:20] if tp else ""])
        forms.append({"action": _up.urlsplit(act.group(1)).path if act else "", "fields": fields[:40]})
    out["forms"] = forms[:10]
    out["scripts"] = sorted(set(_up.urlsplit(x).path for x in re.findall(r'<script[^>]+src="([^"]+)"', txt, re.I)))[:60]
    links = re.findall(r'(?:href|action|src)="(/[^"#?]{1,160})', txt, re.I)
    out["paths"] = sorted(set(links))[:120]
    out["length"] = len(txt)
    return out


def sd_get(url, timeout=10.0, max_bytes=262144, headers=None, cookies=None, method="GET", body_out=None):
    """GET (или POST формы) с входом под текущей учёткой Windows (Negotiate/NTLM через SSPI),
    с cookie и переходами по redirect в пределах того же хоста. -> (код, заголовки, тело bytes, путь)."""
    import http.client, ssl, urllib.parse as _up
    u = _up.urlsplit(url)
    host0 = u.hostname
    sctx = ssl.create_default_context()
    sctx.check_hostname = False
    sctx.verify_mode = ssl.CERT_NONE
    cookies = {} if cookies is None else cookies
    trail = []
    for _hop in range(6):
        conn = (http.client.HTTPSConnection(u.hostname, u.port or 443, timeout=timeout, context=sctx)
                if u.scheme == "https" else http.client.HTTPConnection(u.hostname, u.port or 80, timeout=timeout))
        path = (u.path or "/") + ("?" + u.query if u.query else "")
        ca = None
        auth = None
        for _round in range(4):
            h = {"User-Agent": "Mozilla/5.0 MAoS", "Accept": "application/json, text/html;q=0.9, */*;q=0.5"}
            h.update(headers or {})
            if cookies:
                h["Cookie"] = "; ".join("%s=%s" % kv for kv in cookies.items())
            if auth:
                h["Authorization"] = auth
            if method == "POST" and body_out is not None:
                h["Content-Type"] = "application/x-www-form-urlencoded"
                conn.request("POST", path, body=body_out, headers=h)
            else:
                conn.request("GET", path, headers=h)
            r = conn.getresponse()
            body = r.read(max_bytes)
            for sc in r.headers.get_all("Set-Cookie") or []:
                k, _, rest = sc.partition("=")
                cookies[k.strip()] = rest.split(";", 1)[0].strip()
            www = " ".join(r.headers.get_all("WWW-Authenticate") or [])
            if r.status == 401 and os.name == "nt" and re.search(r"\b(Negotiate|NTLM)\b", www):
                scheme = "Negotiate" if "Negotiate" in www else "NTLM"
                try:
                    import sspi
                    if ca is None:
                        ca = sspi.ClientAuth(scheme, targetspn="HTTP/%s" % u.hostname)
                        tok_in = None
                    else:
                        mm = re.search(scheme + r"\s+([A-Za-z0-9+/=]+)", www)
                        if not mm:
                            break
                        tok_in = base64.b64decode(mm.group(1))
                    _err, sec = ca.authorize(tok_in)
                    auth = "%s %s" % (scheme, base64.b64encode(sec[0].Buffer).decode())
                    continue
                except ImportError:
                    trail.append("нет модуля sspi (pywin32) — вход под Windows невозможен")
                    break
            break
        trail.append("%s %s" % (r.status, path.split("?")[0]))
        conn.close()
        loc = r.headers.get("Location")
        if r.status in (301, 302, 303, 307, 308) and loc:
            nu = _up.urlsplit(_up.urljoin(url, loc))
            if nu.hostname != host0 and not diag_host_ok(nu.hostname):
                trail.append("переход на внешний адрес %s — не иду" % nu.hostname)
                return r.status, dict(r.headers), body, trail
            url, u = _up.urlunsplit(nu), nu
            method, body_out = "GET", None              # после redirect — обычный GET
            continue
        return r.status, dict(r.headers), body, trail
    return r.status, dict(r.headers), body, trail


# ═════════════════════════════════════════════════════════════════════
#  NAUMEN SD — заявки в MAoS (вход под учёткой Windows, REST API)
# ═════════════════════════════════════════════════════════════════════
SD_BASE = "https://sd.kari.com"
# статусы заявок: код → (название, цвет) — из описания SD (metainfo)
SD_STATES = {
    "registered": ("Зарегистрирован", "94a3b8"), "assigned": ("Назначен", "874236"),
    "firstLine": ("На первой линии", "B2DA00"), "secondLine": ("На второй линии", "FFD700"),
    "OnThirdLine": ("На третьей линии", "E55654"), "inWork": ("В работе", "004563"),
    "resumed": ("Возобновлён", "A30000"), "slahold": ("Запрос информации у пользователя", "000675"),
    "standby": ("Ожидание реакции подрядчика", "0888C4"), "waitforzip": ("Ожидание поставки ЗИП", "0888C4"),
    "zipdone": ("ЗИП доставлен", "DBFB02"), "diagnosis": ("Диагностика", "33FFCC"),
    "applyDesision": ("Применение решения", "FF33CC"), "waitForWorks": ("Ожидание планирования", "047CB4"),
    "inAction": ("На доработку", "FA00D5"), "DocRec": ("Получены оригиналы документов", "99F11A"),
    "employed": ("Отработан, ожидание оригиналов док-ов.", "068726"), "paused": ("Отложена", "1633F0"),
    "wait": ("Ожидает начала", "FFFF00"), "wait4number": ("Ожидание номера заказа", "0888C4"),
    "waitFORcourier": ("Вывоз согласован", "047CB4"), "wait4opis": ("Ожидание описей", "0888C4"),
    "noAnswer": ("Нет ответа", "A30000"), "courierINFO": ("Архив отгружен", "068726"),
    "remontg": ("Гарантийный ремонт", "E55654"), "mtserviceinwork": ("В работе МТ Сервис", "17EAEA"),
    "inwork": ("Проверено первой линией", "26262C"),
    "resolved": ("Запрос требует уточнения или выполнен", "00CC00"), "closed": ("Закрыт", "475569"),
    "succesClosed": ("Выполнен", "425BFF"),
}
SD_OPEN_STATES = tuple(k for k in SD_STATES if k not in ("resolved", "closed", "succesClosed"))
SD_DONE_STATES = ("resolved", "closed", "succesClosed")
SD_TICKET_ATTRS = ("UUID", "number", "state", "title", "registrationDate", "deadLineTime", "metaClass",
                   "clientEmployee", "clientName", "callCategory", "description", "responsibleEmployee",
                   "responsibleTeam", "priority", "shortDescr", "descriptionRTF", "ShopCode", "stateStartTime")
SD_ESC_STATE = "standby"         # «Ожидание реакции подрядчика» — тут следим за эскалацией


def sd_escalation(t, cfg):
    """Нужна ли эскалация: заявка в «Ожидании реакции подрядчика», и мой последний комментарий
    (а если его нет — переход в статус) старше N дней. -> (нужна, дней прошло, с чего считали)."""
    if not cfg.get("sd_esc_on", True) or t.get("state") != SD_ESC_STATE:
        return False, 0, ""
    last = sd_parse_dt(t.get("_my_last_comment"))
    since, what = (last, "твоего последнего комментария") if last else \
        (sd_parse_dt(t.get("stateStartTime")), "перехода в «Ожидание реакции подрядчика» (твоих комментариев нет)")
    if since is None:
        return False, 0, ""
    days = (datetime.now() - since).total_seconds() / 86400.0
    need = days >= float(cfg.get("sd_esc_days", 3)) and t.get("UUID") not in set(cfg.get("sd_esc_ignore") or [])
    return need, int(days), what


def sd_esc_ignored(t, cfg):
    return t.get("UUID") in set(cfg.get("sd_esc_ignore") or [])
SD_DESCR_STUB = ("описание запроса", "описание", "")


def _html_esc(x):
    import html as _h
    return _h.escape(str(x or ""))


def sd_texts(t):
    """(краткое описание, расширенное) — как в карточке SD. Поле description у Kari почти
    всегда заглушка «Описание запроса»: краткое — в shortDescr, полное — в descriptionRTF."""
    d = sd_plain(t.get("description"), 5000)
    short = sd_plain(t.get("shortDescr"), 500) or ("" if d.lower() in SD_DESCR_STUB else d)
    full = sd_plain(t.get("descriptionRTF") or t.get("descriptionInRTF"), 5000)
    if not full and d.lower() not in SD_DESCR_STUB and d != short:
        full = d
    if not short:
        short = full or sd_plain(t.get("title"), 200) or "без описания"
        if short == full:
            full = ""
    return short, full


def sd_text_line(t, n=160):
    short, full = sd_texts(t)
    return sd_plain(short + (" — " + full if full else ""), n)
SD_URGENT_WORDS = ("крит", "сроч", "авар", "высок", "наивыс", "блок")   # подсказка для первой настройки


def sd_main_priority(title):
    """Основная шкала приоритетов SD: срочный, высокий, средний, низкий, очень низкий."""
    t = str(title or "").lower()
    return bool(re.match(r"^\s*\d+\s*\(", t)) or any(w in t for w in ("срочн", "высок", "средн", "низк"))


def sd_priority_code(t):
    p = t.get("priority")
    return (p.get("code") or p.get("UUID") or "") if isinstance(p, dict) else str(p or "")


def sd_is_urgent(t, cfg):
    return bool(cfg.get("sd_urgent_on", True)) and sd_priority_code(t) in set(cfg.get("sd_urgent_codes") or [])


def sd_state_title(code):
    return SD_STATES.get(code, (code or "—", "64748b"))[0]


def sd_state_color(code):
    return "#" + SD_STATES.get(code, ("", "64748b"))[1]


def sd_state_fg(code):
    """Цвет текста на плашке статуса: тёмный на светлых (жёлтый, салатовый), белый на тёмных."""
    h = SD_STATES.get(code, ("", "64748b"))[1]
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return "#0f172a" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#ffffff"


_SD_DOTS = {}


def sd_state_icon(code):
    """Кружок цвета статуса — как в списках SD."""
    col = sd_state_color(code)
    ic = _SD_DOTS.get(col)
    if ic is None:
        pm = QPixmap(14, 14)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.setBrush(QColor(col))
        p.drawEllipse(2, 2, 10, 10)
        p.end()
        ic = _SD_DOTS[col] = QIcon(pm)
    return ic


def sd_day_start(cfg):
    """Начало «сегодня» для статистики: полночь, а у ночной смены — 20:00 начала смены."""
    now = datetime.now()
    if cfg.get("pet_shift_mode") == "night":
        st = now.replace(hour=20, minute=0, second=0, microsecond=0)
        return st if now >= st else st - timedelta(days=1)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def sd_ticket_url(uuid):
    return "%s/sd/operator/#uuid:%s" % (SD_BASE, uuid)


def sd_plain(text, n=140):
    """Описание заявки бывает в HTML — делаем одну строку текста."""
    import html as _html
    t = re.sub(r"<[^>]+>", " ", str(text or ""))
    t = re.sub(r"\s+", " ", _html.unescape(t)).strip()
    return t if len(t) <= n else t[:n - 1] + "…"


def sd_parse_dt(v):
    """Дата из SD: «2026.12.18 10:00:00», «18.12.2026 10:00:00» или ISO. -> datetime | None."""
    t = str(v or "").strip().replace("T", " ")[:19]
    for fmt in ("%Y.%m.%d %H:%M:%S", "%d.%m.%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y.%m.%d %H:%M", "%d.%m.%Y %H:%M"):
        try:
            return datetime.strptime(t[:len(datetime(2000, 1, 1).strftime(fmt))], fmt)
        except ValueError:
            continue
    return None


def sd_dt_short(v):
    d = sd_parse_dt(v)
    return d.strftime("%d.%m %H:%M") if d else str(v or "")[:16]


def sd_uuid_num(uuid):
    try:
        return int(str(uuid).split("$", 1)[1])
    except Exception:
        return 0

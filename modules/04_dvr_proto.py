# -*- coding: utf-8 -*-
# MAoS · модуль «dvr_proto» — видеорегистраторы: архив Hikvision/Dahua/XM, протокол DVRIP.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class _HikArchiveSearchWorker(_SafeThread):
    """Ищет записи в архиве Hikvision/HiWatch через ISAPI."""
    result = pyqtSignal(list, str)   # (segments, error)

    def __init__(self, host, user, pwd, channel, dt_start, dt_end, port=80):
        super().__init__()
        self.host, self.user, self.pwd = host, user, pwd
        self.channel = channel
        self.dt_start, self.dt_end = dt_start, dt_end
        self.port = port
        self.diagnostic = ""   # для UI: сырой ответ устройства, если записей не нашлось

    def run(self):
        import urllib.request as _ur
        import uuid as _uuid
        try:
            opener = _build_digest_opener(self.host, self.user, self.pwd, self.port, "http")
            start_iso = self.dt_start.strftime("%Y-%m-%dT%H:%M:%S") + "+03:00"
            end_iso   = self.dt_end.strftime("%Y-%m-%dT%H:%M:%S") + "+03:00"

            # У разных прошивок разная конвенция trackID: стандартная Hikvision
            # (канал*100+1, т.е. канал 1 → "101") или просто номер канала.
            # Пробуем по очереди, берём первый вариант, где нашлись записи.
            track_candidates = []
            for cand in ("%d01" % self.channel, str(self.channel)):
                if cand not in track_candidates:
                    track_candidates.append(cand)

            last_xml = ""
            for track_id in track_candidates:
                body = (
                    '<?xml version="1.0" encoding="UTF-8"?>'
                    '<CMSearchDescription xmlns="http://www.hikvision.com/ver20/XMLSchema">'
                    '<searchID>%s</searchID>'
                    '<trackList><trackID>%s</trackID></trackList>'
                    '<timeSpanList><timeSpan><startTime>%s</startTime>'
                    '<endTime>%s</endTime></timeSpan></timeSpanList>'
                    '<maxResults>40</maxResults>'
                    '<searchResultPostion>0</searchResultPostion>'
                    '</CMSearchDescription>'
                ) % (_uuid.uuid4(), track_id, start_iso, end_iso)

                req = _ur.Request(
                    "http://%s:%d/ISAPI/ContentMgmt/search" % (self.host, self.port),
                    data=body.encode("utf-8"), method="POST",
                    headers={"Content-Type": "application/xml"},
                )
                resp = opener.open(req, timeout=12)
                xml_text = resp.read().decode("utf-8", errors="ignore")
                last_xml = xml_text

                if "<?xml" not in xml_text.lower() and "<cmsearch" not in xml_text.lower():
                    # Это не XML-ответ ISAPI, а скорее всего страница-заглушка
                    # ("not found" и т.п.) — этого эндпоинта здесь просто нет.
                    snippet = re.sub(r'\s+', ' ', xml_text).strip()[:200]
                    self.result.emit([], "ISAPI /ContentMgmt/search недоступен на порту %d: %r"
                                      % (self.port, snippet))
                    return

                segments = []
                for block in re.findall(r'<searchMatchItem>(.*?)</searchMatchItem>', xml_text, re.DOTALL):
                    st_m  = re.search(r'<startTime>(.*?)</startTime>', block)
                    et_m  = re.search(r'<endTime>(.*?)</endTime>', block)
                    uri_m = re.search(r'<playbackURI>(.*?)</playbackURI>', block)
                    if st_m and et_m and uri_m:
                        segments.append({
                            "start": st_m.group(1),
                            "end":   et_m.group(1),
                            "playback_uri": uri_m.group(1).replace("&amp;", "&"),
                        })
                if segments:
                    self.result.emit(segments, "")
                    return

            if "responseStatus>false" in last_xml.lower().replace(" ", ""):
                m_err = re.search(r'<statusString>(.*?)</statusString>', last_xml)
                self.result.emit([], m_err.group(1) if m_err else "Регистратор вернул ошибку поиска")
                return

            # Записей не нашлось ни по одному trackID — сохраняем сырой ответ
            # устройства (numOfMatches и сниппет) для диагностики в UI,
            # но err оставляем пустым, чтобы не сломать автоматический
            # перебор протоколов/портов (это не сбой, а просто пусто).
            m_num = re.search(r'<numOfMatches>(.*?)</numOfMatches>', last_xml)
            num_txt = m_num.group(1) if m_num else "?"
            snippet = re.sub(r'\s+', ' ', last_xml).strip()[:250]
            self.diagnostic = "trackID=%s, numOfMatches=%s. Сырой ответ: %s" % (
                "/".join(track_candidates), num_txt, snippet)
            self.result.emit([], "")
        except Exception as e:
            self.result.emit([], str(e))


class _HikArchiveDownloadWorker(_SafeThread):
    """Скачивает один сегмент записи Hikvision/HiWatch через ISAPI download."""
    progress = pyqtSignal(int)
    done     = pyqtSignal(str)
    error    = pyqtSignal(str)

    def __init__(self, host, user, pwd, playback_uri, out_path, port=80):
        super().__init__()
        self.host, self.user, self.pwd = host, user, pwd
        self.playback_uri = playback_uri
        self.out_path = out_path
        self.port = port
        self._active = True

    def stop(self):
        self._active = False

    def run(self):
        import urllib.request as _ur
        import urllib.parse   as _up
        try:
            opener = _build_digest_opener(self.host, self.user, self.pwd, self.port, "http")
            url = "http://%s:%d/ISAPI/ContentMgmt/download?playbackURI=%s" % (
                self.host, self.port, _up.quote(self.playback_uri, safe=""))
            resp = opener.open(_ur.Request(url), timeout=15)
            total = int(resp.headers.get("Content-Length", 0) or 0)
            got = 0
            with open(self.out_path, "wb") as f:
                while self._active:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        self.progress.emit(int(got * 100 / total))
            if self._active:
                self.done.emit(self.out_path)
            else:
                self.error.emit("Отменено")
        except Exception as e:
            self.error.emit(str(e))


def _dahua_rpc(host, port, method, params, session=None, obj_id=None, req_id=2):
    """Один вызов Dahua RPC2 (JSON-RPC поверх HTTP)."""
    import urllib.request as _ur
    import urllib.error   as _ue
    body = {"method": method, "params": params, "id": req_id}
    if session is not None:
        body["session"] = session
    if obj_id is not None:
        body["object"] = obj_id
    data = json.dumps(body).encode("utf-8")
    endpoint = "RPC2_Login" if method == "global.login" and session is None else "RPC2"
    url = "http://%s:%d/%s" % (host, port, endpoint)
    try:
        resp = _ur.urlopen(
            _ur.Request(url, data=data, headers={"Content-Type": "application/json"}),
            timeout=10)
        raw = resp.read().decode("utf-8", errors="ignore")
    except _ue.HTTPError as e:
        raw = e.read().decode("utf-8", errors="ignore") if hasattr(e, "read") else ""
        raise Exception("HTTP %s от %s: %s" % (e.code, url, (raw[:200] or e.reason)))

    if not raw.strip():
        raise Exception("Регистратор вернул пустой ответ на %s (порт %d) — "
                         "возможно, это не Dahua RPC2-совместимое устройство, "
                         "либо RPC2 на другом порту" % (endpoint, port))
    try:
        return json.loads(raw)
    except Exception:
        snippet = raw.strip().replace("\n", " ")[:200]
        raise Exception("Регистратор ответил не в формате JSON на %s: %r" % (endpoint, snippet))


def _dahua_login(host, user, pwd, port=80):
    """Двухшаговый логин Dahua RPC2. Возвращает session id."""
    import hashlib as _hl
    j1 = _dahua_rpc(host, port, "global.login", {
        "userName": user, "password": "", "clientType": "Web3.0", "loginType": "Direct",
    }, session=None, req_id=1)
    session = j1.get("session")
    p = j1.get("params", {}) or {}
    realm   = p.get("realm", "")
    random_ = p.get("random", "")
    enc     = p.get("encryption", "Default")
    if not session or not realm or not random_:
        raise Exception("Не удалось начать сессию, регистратор ответил: %r" % (str(j1)[:200]))

    pwd_hash1 = _hl.md5(("%s:%s:%s" % (user, realm, pwd)).encode()).hexdigest().upper()
    pwd_hash2 = _hl.md5(("%s:%s:%s" % (user, random_, pwd_hash1)).encode()).hexdigest().upper()

    j2 = _dahua_rpc(host, port, "global.login", {
        "userName": user, "password": pwd_hash2, "clientType": "Web3.0",
        "loginType": "Direct", "authorityType": "Default", "passwordType": enc,
    }, session=session, req_id=2)
    if not j2.get("result"):
        msg = (j2.get("error") or {}).get("message", "неверный логин/пароль")
        raise Exception("Логин не удался: %s" % msg)
    return session


class _DahuaArchiveSearchWorker(_SafeThread):
    """Ищет записи в архиве Dahua/XM через RPC2 mediaFileFind."""
    result = pyqtSignal(list, str)   # (segments, error)

    def __init__(self, host, user, pwd, channel, dt_start, dt_end):
        super().__init__()
        self.host, self.user, self.pwd = host, user, pwd
        self.channel = channel
        self.dt_start, self.dt_end = dt_start, dt_end

    def run(self):
        try:
            session = _dahua_login(self.host, self.user, self.pwd)
            j = _dahua_rpc(self.host, 80, "mediaFileFind.factory.create", {}, session=session, req_id=3)
            finder_id = j.get("result")
            if not finder_id:
                self.result.emit([], "Не удалось создать объект поиска")
                return
            condition = {
                "Channel": max(0, self.channel - 1),
                "StartTime": self.dt_start.strftime("%Y-%m-%d %H:%M:%S"),
                "EndTime":   self.dt_end.strftime("%Y-%m-%d %H:%M:%S"),
                "Types": ["dav"],
            }
            _dahua_rpc(self.host, 80, "mediaFileFind.findFile", {"condition": condition},
                       session=session, obj_id=finder_id, req_id=4)

            segments = []
            for _ in range(20):   # защита от бесконечного цикла на кривой прошивке
                j = _dahua_rpc(self.host, 80, "mediaFileFind.findNextFile", {"count": 100},
                                session=session, obj_id=finder_id, req_id=5)
                infos = (j.get("params") or {}).get("infos") or []
                if not infos:
                    break
                for info in infos:
                    segments.append({
                        "start": info.get("StartTime", ""),
                        "end":   info.get("EndTime", ""),
                        "file_path": info.get("FilePath", ""),
                        "size": info.get("Length", 0),
                    })
                if len(infos) < 100:
                    break

            _dahua_rpc(self.host, 80, "mediaFileFind.close", {}, session=session, obj_id=finder_id, req_id=6)
            _dahua_rpc(self.host, 80, "mediaFileFind.destroy", {}, session=session, obj_id=finder_id, req_id=7)
            self.result.emit(segments, "")
        except Exception as e:
            self.result.emit([], str(e))


class _DahuaArchiveDownloadWorker(_SafeThread):
    """Скачивает один файл записи Dahua/XM через RPC_Loadfile."""
    progress = pyqtSignal(int)
    done     = pyqtSignal(str)
    error    = pyqtSignal(str)

    def __init__(self, host, user, pwd, file_path, size_hint, out_path):
        super().__init__()
        self.host, self.user, self.pwd = host, user, pwd
        self.file_path = file_path
        self.size_hint = size_hint or 0
        self.out_path = out_path
        self._active = True

    def stop(self):
        self._active = False

    def run(self):
        import urllib.request as _ur
        try:
            session = _dahua_login(self.host, self.user, self.pwd)
            url = "http://%s/cgi-bin/RPC_Loadfile%s?sessionID=%s" % (self.host, self.file_path, session)
            resp = _ur.urlopen(_ur.Request(url), timeout=15)
            total = int(resp.headers.get("Content-Length", 0) or self.size_hint or 0)
            got = 0
            with open(self.out_path, "wb") as f:
                while self._active:
                    chunk = resp.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
                    if total:
                        self.progress.emit(int(got * 100 / total))
            if self._active:
                self.done.emit(self.out_path)
            else:
                self.error.emit("Отменено")
        except Exception as e:
            self.error.emit(str(e))


# ── DVRIP / "Sofia" — бинарный протокол XM (Xiongmai)-клонов ────────────
# У этих устройств RTSP похож на Dahua, но архив НЕ через HTTP RPC2 —
# а через свой TCP-протокол (порт 34567). Реверс-инжинирен сообществом
# (проекты типа python-dvr), точные коды команд у разных прошивок могут
# слегка отличаться — если что-то не сработает, ошибка покажет сырой ответ.
DVRIP_PORT = 34567

DVRIP_CODES = {
    "LOGIN_REQ2":         1000,
    "LOGIN_RSP2":         1001,
    "OPFileQuery":        1440,
    "OPFileQuery_RSP":    1441,
    "OPFileDownload":     1424,
    "OPFileDownload_RSP": 1425,
    "OPPlayBack":         1420,
    "OPPlayBack_RSP":     1421,
}

_DVRIP_HEADER = struct.Struct("<BB2xII2xHI")   # 20 байт: flag,ver,_,session,seq,_,msg_id,data_len


def _sofia_hash(password):
    """Специфичный для Xiongmai/'Sofia' хэш пароля (не обычный MD5-hex):
    пары байт MD5-дайджеста суммируются по модулю 62 и мапятся на алфавит
    (порядок именно 0-9, A-Z, a-z — так у настоящих Xiongmai-прошивок)."""
    digest = hashlib.md5(password.encode("utf-8")).digest()
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    return "".join(chars[(digest[2 * i] + digest[2 * i + 1]) % len(chars)] for i in range(8))


class _DVRIPClient:
    """Простой клиент бинарного протокола DVRIP/'Sofia' (XM/Xiongmai-клоны)."""

    def __init__(self, host, user, pwd, port=DVRIP_PORT, timeout=8):
        self.host, self.user, self.pwd, self.port, self.timeout = host, user, pwd, port, timeout
        self.sock = None
        self.session_id = 0
        self.seq = 0

    def connect_and_login(self):
        self.sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        payload = json.dumps({
            "EncryptType": "MD5",
            "LoginType": "DVRIP-Web",
            "PassWord": _sofia_hash(self.pwd),
            "UserName": self.user,
        }, ensure_ascii=False).encode("utf-8") + b"\x0a"
        data = self._request(DVRIP_CODES["LOGIN_REQ2"], payload)
        j = self._parse_json(data)
        session_hex = j.get("SessionID")
        if not session_hex or j.get("Ret") not in (100, 200):
            raise Exception("Логин DVRIP не удался, ответ регистратора: %r" % (str(j)[:200]))
        self.session_id = int(session_hex, 16)
        return j

    def _next_seq(self):
        self.seq += 1
        return self.seq

    def _send(self, msg_id, payload):
        header = _DVRIP_HEADER.pack(0xFF, 0x00, self.session_id, self._next_seq(), msg_id, len(payload))
        self.sock.sendall(header + payload)

    def _recv_exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                break
            buf += chunk
        return buf

    def _recv_packet(self):
        head = self._recv_exact(_DVRIP_HEADER.size)
        if len(head) < _DVRIP_HEADER.size:
            raise Exception("Регистратор закрыл соединение (короткий ответ по DVRIP)")
        _flag, _ver, _session, _seq, msg_id, data_len = _DVRIP_HEADER.unpack(head)
        data = self._recv_exact(data_len) if data_len else b""
        return msg_id, data

    def _request(self, msg_id, payload):
        self._send(msg_id, payload)
        _resp_id, data = self._recv_packet()
        return data

    @staticmethod
    def _parse_json(raw):
        text = raw.rstrip(b"\x00\x0a").decode("utf-8", errors="ignore").strip()
        if not text:
            raise Exception("Регистратор вернул пустой ответ по протоколу DVRIP "
                             "(порт %d) — возможно, это не XM/Xiongmai-совместимое "
                             "устройство" % DVRIP_PORT)
        try:
            return json.loads(text)
        except Exception:
            raise Exception("DVRIP: не удалось разобрать ответ регистратора: %r" % text[:200])

    def search_files(self, channel, dt_start, dt_end):
        payload = json.dumps({
            "Name": "OPFileQuery",
            "OPFileQuery": {
                "BeginTime": dt_start.strftime("%Y-%m-%d %H:%M:%S"),
                "EndTime":   dt_end.strftime("%Y-%m-%d %H:%M:%S"),
                "Channel": max(0, channel - 1),
                "DriveNO": 0,
                "Event": "*",
                "StreamType": "0x00000000",
                "Type": "h264",
            },
            "SessionID": "0x%08X" % self.session_id,
        }, ensure_ascii=False).encode("utf-8") + b"\x0a"
        data = self._request(DVRIP_CODES["OPFileQuery"], payload)
        j = self._parse_json(data)
        files = j.get("OPFileQuery") or []
        if files:
            logging.info("DVR archive DVRIP: пример сырой записи из OPFileQuery: %r", files[0])
        segments = []
        for f in files:
            raw_size = f.get("FileLengh") or f.get("FileLength") or 0
            try:
                size = int(raw_size, 16) if isinstance(raw_size, str) and raw_size.lower().startswith("0x") \
                    else int(raw_size)
            except (TypeError, ValueError):
                size = 0
            file_path = (f.get("FilePath") or f.get("FileName") or f.get("Name")
                         or f.get("Path") or f.get("File") or "")
            segments.append({
                "start": f.get("BeginTime", ""),
                "end":   f.get("EndTime", ""),
                "file_path": file_path,
                "size": size,
            })
        return segments

    def download_file(self, file_path, out_path, channel=0, begin_time="", end_time="",
                       progress_cb=None, size_hint=0, stop_flag=None):
        logging.info("DVR archive DVRIP: запрашиваю файл %r (session=0x%08X)", file_path, self.session_id)
        try:
            self.sock.settimeout(20)
        except Exception:
            pass

        ch0 = max(0, channel - 1)
        payload = json.dumps({
            "Name": "OPFileDownload",
            "OPFileDownload": {
                "Action": "Start",
                "FileName": file_path,
                "Channel": ch0,
                "BeginTime": begin_time,
                "EndTime": end_time,
            },
            "SessionID": "0x%08X" % self.session_id,
        }, ensure_ascii=False).encode("utf-8") + b"\x0a"
        self._send(DVRIP_CODES["OPFileDownload"], payload)

        got = 0
        first_packet = True
        with open(out_path, "wb") as fout:
            while True:
                if stop_flag and stop_flag():
                    raise Exception("Отменено")
                try:
                    _msg_id, chunk = self._recv_packet()
                except socket.timeout:
                    raise Exception("Регистратор перестал присылать данные файла "
                                     "(получено %d байт, затем тишина 20 сек)" % got)

                if first_packet:
                    first_packet = False
                    # Первый пакет может быть JSON-подтверждением ("Ret":100) —
                    # тогда просто читаем следующий пакет. А может оказаться,
                    # что это устройство сразу шлёт сами байты файла, без
                    # предварительного подтверждения — тогда пишем как данные.
                    stripped = chunk.lstrip(b"\x00")
                    if stripped[:1] in (b"{", b"["):
                        try:
                            j = self._parse_json(chunk)
                        except Exception:
                            j = None   # выглядело как JSON, но не разобралось — считаем данными файла
                        if j is not None:
                            logging.info("DVR archive DVRIP: ответ на OPFileDownload (JSON): %r", str(j)[:300])
                            if j.get("Ret") not in (100, 200):
                                raise Exception("DVRIP: регистратор отказал в скачивании файла: %r"
                                                 % (str(j)[:200]))
                            continue   # это было подтверждение — реальные данные пойдут следующими пакетами
                    else:
                        logging.info("DVR archive DVRIP: первый пакет не JSON (%d байт) — "
                                      "считаю его началом данных файла", len(chunk))

                if not chunk:
                    break   # нулевой пакет данных — конец файла
                fout.write(chunk)
                got += len(chunk)
                if progress_cb and size_hint:
                    progress_cb(min(99, int(got * 100 / size_hint)))
        logging.info("DVR archive DVRIP: скачивание завершено, получено %d байт", got)
        if progress_cb:
            progress_cb(100)
        return out_path

    def close(self):
        try:
            if self.sock:
                self.sock.close()
        except Exception:
            pass


class _XmArchiveSearchWorker(_SafeThread):
    """Ищет записи через бинарный протокол DVRIP/'Sofia' (XM/Xiongmai-клоны)."""
    result = pyqtSignal(list, str)

    def __init__(self, host, user, pwd, channel, dt_start, dt_end, port=DVRIP_PORT):
        super().__init__()
        self.host, self.user, self.pwd = host, user, pwd
        self.channel = channel
        self.dt_start, self.dt_end = dt_start, dt_end
        self.port = port

    def run(self):
        client = _DVRIPClient(self.host, self.user, self.pwd, port=self.port)
        try:
            client.connect_and_login()
            segments = client.search_files(self.channel, self.dt_start, self.dt_end)
            self.result.emit(segments, "")
        except Exception as e:
            self.result.emit([], str(e))
        finally:
            client.close()


class _XmArchiveDownloadWorker(_SafeThread):
    """Скачивает один файл записи через DVRIP/'Sofia' (XM/Xiongmai-клоны)."""
    progress = pyqtSignal(int)
    done     = pyqtSignal(str)
    error    = pyqtSignal(str)

    def __init__(self, host, user, pwd, file_path, size_hint, out_path, port=DVRIP_PORT,
                 channel=1, begin_time="", end_time=""):
        super().__init__()
        self.host, self.user, self.pwd = host, user, pwd
        self.file_path = file_path
        self.size_hint = size_hint or 0
        self.out_path = out_path
        self.port = port
        self.channel = channel
        self.begin_time = begin_time
        self.end_time = end_time
        self._active = True

    def stop(self):
        self._active = False

    def run(self):
        client = _DVRIPClient(self.host, self.user, self.pwd, port=self.port)
        try:
            client.connect_and_login()
            client.download_file(self.file_path, self.out_path,
                                  channel=self.channel,
                                  begin_time=self.begin_time, end_time=self.end_time,
                                  progress_cb=self.progress.emit,
                                  size_hint=self.size_hint,
                                  stop_flag=lambda: not self._active)
            self.done.emit(self.out_path)
        except Exception as e:
            self.error.emit(str(e))
        finally:
            client.close()


# Порты-кандидаты, на которых у разных регистраторов может жить архивный API
_DVR_PROBE_PORTS = [
    (80,    "HTTP / веб-морда, ISAPI, Dahua RPC2"),
    (81,    "HTTP (альт.)"),
    (88,    "HTTP (альт., часто Hikvision)"),
    (8000,  "TCP — часто родной SDK-порт Dahua/HiWatch"),
    (8080,  "HTTP (альт.) / ONVIF"),
    (443,   "HTTPS"),
    (554,   "RTSP (уже используется для живого видео)"),
    (34567, "DVRIP/'Sofia' — XM/Xiongmai-клоны"),
    (37777, "NetSDK — родной Dahua"),
]


# ── DVRIP: живое видео и подбор порта (XM / NETSurveillance) ─────────────
# Порт 34567 — стандартный; на многих магазинах наружу проброшен 8000.
DVRIP_PORTS = (34567, 8000)
DVR_REG_COUNT = 3          # регистраторов на магазин: vr<N>.kari.com, vr<N>-2.kari.com, vr<N>-3.kari.com


def dvr_reg_ports(idx):
    """Порты регистратора №idx+1 магазина: (RTSP, порты XM/DVRIP по порядку проверки).
    1 — 554 и 8000 (+34567), 2 — 1024 и 8001, 3 — 1025 и 8002 … Чужие порты не пробуем:
    они ведут на соседний регистратор, и неверный вход мог бы заблокировать там учётку."""
    if idx <= 0:
        return 554, (8000, 34567)
    return 1023 + idx, (8000 + idx,)


def dvr_split_port(port):
    """Порт, вписанный в режиме «По IP»: 8000–8099 и 34567 — это XM (DVRIP), остальное — RTSP.
    -> (порт RTSP, порты DVRIP)."""
    try:
        p = int(str(port).strip())
    except Exception:
        return "554", DVRIP_PORTS
    if p == 34567 or 8000 <= p <= 8099:
        return "554", (p,)
    return str(p), DVRIP_PORTS
DVRIP_KEEPALIVE = 20.0
# коды ответа XM (Ret)
DVRIP_RET_TEXT = {
    100: "OK", 101: "неизвестная ошибка", 102: "команда не поддерживается", 103: "неверный запрос",
    104: "этот пользователь уже вошёл", 105: "пользователь не вошёл", 106: "неверный логин или пароль",
    107: "нет прав", 108: "таймаут", 203: "неверный пароль", 204: "неверный логин",
    205: "учётная запись заблокирована (много неверных попыток) — подожди 30 минут или перезагрузи регистратор",
    206: "учётная запись заблокирована", 207: "пользователь в чёрном списке", 208: "пользователь уже вошёл",
}
_DVRIP_MEDIA = re.compile(rb"\x00\x00\x01[\xf9\xfa\xfc\xfd\xfe]")


def _dvrip_login_raw(host, user, pwd, port, timeout=4.0):
    """Пробует войти по DVRIP. -> (client|None, json|None, причина)."""
    cli = _DVRIPClient(host, user, pwd, port=port, timeout=timeout)
    try:
        cli.sock = socket.create_connection((host, int(port)), timeout=timeout)
    except Exception as e:
        return None, None, "закрыт" if "refused" in str(e).lower() or "10061" in str(e) else "не отвечает"
    try:
        payload = json.dumps({"EncryptType": "MD5", "LoginType": "DVRIP-Web",
                              "PassWord": _sofia_hash(pwd), "UserName": user},
                             ensure_ascii=False).encode("utf-8") + b"\x0a"
        cli._send(DVRIP_CODES["LOGIN_REQ2"], payload)
        head = cli._recv_exact(_DVRIP_HEADER.size)
        if len(head) < _DVRIP_HEADER.size or head[0] != 0xFF:
            cli.sock.close()
            return None, None, "открыт, но это не XM (другой протокол)"
        _f, _v, _s, _q, _mid, dlen = _DVRIP_HEADER.unpack(head)
        data = cli._recv_exact(min(dlen, 65536)) if dlen else b""
        j = cli._parse_json(data)
    except socket.timeout:
        cli.sock.close()
        return None, None, "открыт, но на вход по XM не ответил"
    except Exception as e:
        try:
            cli.sock.close()
        except Exception:
            pass
        return None, None, "открыт, но это не XM (%s)" % str(e)[:60]
    ret = j.get("Ret")
    if ret in (100, 200) and j.get("SessionID"):
        cli.session_id = int(str(j["SessionID"]), 16)
        return cli, j, ""
    try:
        cli.sock.close()
    except Exception:
        pass
    return None, j, "XM ответил, но вход не удался: %s" % DVRIP_RET_TEXT.get(ret, "код %s" % ret)


def dvr_dvrip_probe(host, user, pwd, ports=DVRIP_PORTS, log=None, timeout=4.0):
    """Ищет порт, на котором регистратор говорит по DVRIP. Все порты — одновременно.
    -> (порт, сведения, "") или (None, None, причина)."""
    import concurrent.futures as _cf
    jlog = log if log is not None else []
    ports = [int(p) for p in dict.fromkeys(ports)]
    with _cf.ThreadPoolExecutor(max_workers=len(ports)) as ex:
        res = list(ex.map(lambda p: (p,) + _dvrip_login_raw(host, user, pwd, p, timeout), ports))
    best = None
    for p, cli, j, why in res:
        if cli is not None:
            try:
                cli.sock.close()
            except Exception:
                pass
            info = {"channels": int(j.get("ChannelNum") or 0),
                    "device": str(j.get("DeviceType ") or j.get("DeviceType") or "").strip()}
            jlog.append("DVRIP порт %-5d вход выполнен%s%s" % (
                p, (", каналов: %d" % info["channels"]) if info["channels"] else "",
                (", %s" % info["device"]) if info["device"] else ""))
            if best is None:
                best = (p, info)
        else:
            jlog.append("DVRIP порт %-5d %s" % (p, why))
    if best:
        return best[0], best[1], ""
    # самая содержательная причина: «неверный пароль» важнее, чем «закрыт»
    for p, cli, j, why in res:
        if j is not None:
            return None, None, "порт %d: %s" % (p, why)
    return None, None, "; ".join("%d — %s" % (p, why) for p, _c, _j, why in res)


def dvrip_url(host, port, user, pwd, ch, main=False):
    import urllib.parse as _up
    return "dvrip://%s:%s@%s:%s/%d?stream=%s" % (_up.quote(user or "", safe=""), _up.quote(pwd or "", safe=""),
                                                 host, port, ch, "main" if main else "sub")


class DvripFrameWorker(_SafeThread):
    """Живое видео XM / NETSurveillance по их протоколу DVRIP (без RTSP).
    Адрес: dvrip://логин:пароль@хост:порт/канал?stream=main|sub. Видео приходит
    кадрами H.264/H.265 внутри пакетов DVRIP — вынимаем их и отдаём ffmpeg на
    расшифровку. Сигналы — как у RtspFrameWorker."""
    frame_ready = pyqtSignal(object)
    error       = pyqtSignal(str)
    finished_ok = pyqtSignal()
    W, H = 640, 360

    def __init__(self, url, fps_limit=10):
        super().__init__()
        import urllib.parse as _up
        u = _up.urlsplit(url)
        self.host = u.hostname
        self.port = u.port or DVRIP_PORT
        self.user = _up.unquote(u.username or "")
        self.pwd = _up.unquote(u.password or "")
        try:
            self.ch = max(1, int(u.path.strip("/") or 1))
        except ValueError:
            self.ch = 1
        self.main = "stream=main" in (u.query or "")
        self.fps_limit = max(1, min(int(fps_limit or 10), 25))
        self._active = True
        self._proc = None
        self._cli = None
        self._got_first_frame = False

    def stop(self):
        self._active = False
        for obj in (self._proc,):
            try:
                if obj:
                    obj.kill()
            except Exception:
                pass
        try:
            if self._cli and self._cli.sock:
                self._cli.sock.close()
        except Exception:
            pass

    def _fail(self, text):
        if self._active:
            self.error.emit(text)

    @staticmethod
    def _codec_of(payload, media):
        i = payload.find(b"\x00\x00\x01")
        if i >= 0 and i + 3 < len(payload):
            b = payload[i + 3]
            if (b & 0x81) == 0 and ((b >> 1) & 0x3F) in (32, 33, 34, 16, 19, 20, 21):
                return "hevc"
            if (b & 0x1F) in (5, 6, 7, 8, 9):
                return "h264"
        return "hevc" if (media & 0x0F) == 3 else "h264"

    def run(self):
        ff = _find_ffmpeg()
        if not ff:
            self._fail("не найден ffmpeg")
            return
        timeout = RUNTIME_SETTINGS.get("dvr_connect_timeout", 10)
        cli, j, why = _dvrip_login_raw(self.host, self.user, self.pwd, self.port, timeout=min(8.0, timeout))
        if cli is None:
            self._fail("DVRIP %s:%s — %s" % (self.host, self.port, why))
            return
        self._cli = cli
        sid = "0x%08X" % cli.session_id
        params = {"Channel": self.ch - 1, "CombinMode": "NONE",
                  "StreamType": "Main" if self.main else "Extra1", "TransMode": "TCP"}

        def js(o):
            return json.dumps(o, ensure_ascii=False).encode("utf-8") + b"\x0a"
        try:
            cli.sock.settimeout(min(8.0, timeout))
            cli._send(1413, js({"Name": "OPMonitor", "SessionID": sid,
                                "OPMonitor": {"Action": "Claim", "Parameter": params}}))
            for _ in range(6):                        # ждём ответ на Claim, пропуская посторонние пакеты
                mid, data = cli._recv_packet()
                if mid == 1414:
                    try:
                        r = cli._parse_json(data).get("Ret")
                    except Exception:
                        r = 100
                    if r not in (100, None):
                        self._fail("регистратор не дал поток канала %d (%s)" % (
                            self.ch, DVRIP_RET_TEXT.get(r, "код %s" % r)))
                        return
                    break
            cli._send(1410, js({"Name": "OPMonitor", "SessionID": sid,
                                "OPMonitor": {"Action": "Start", "Parameter": params}}))
        except Exception as e:
            self._fail("DVRIP: не удалось запросить поток канала %d — %s" % (self.ch, str(e)[:80]))
            return

        buf = bytearray()
        rbuf = bytearray()
        proc = None
        frame_size = self.W * self.H * 3
        t_alive = time.monotonic()
        t_start = time.monotonic()
        cli.sock.settimeout(3.0)

        def reader(p):
            last = 0.0
            gap = 1.0 / self.fps_limit
            while self._active:
                d = bytearray()
                while len(d) < frame_size:              # из трубы кадр приходит кусками
                    part = p.stdout.read(frame_size - len(d))
                    if not part:
                        break
                    d += part
                if len(d) < frame_size:
                    break
                d = bytes(d)
                now = time.monotonic()
                if now - last < gap * 0.8:
                    continue
                last = now
                self._got_first_frame = True
                qi = QImage(d, self.W, self.H, self.W * 3, QImage.Format_RGB888)
                self.frame_ready.emit(qi.copy())
            if self._active and p.poll() is not None:
                try:
                    err = p.stderr.read(300).decode("utf-8", errors="replace").strip()
                except Exception:
                    err = ""
                self._fail("ffmpeg не смог показать видео%s" % ((": " + err.splitlines()[-1][:80]) if err else ""))
                self._active = False
                try:
                    cli.sock.close()
                except Exception:
                    pass
        try:
            while self._active:
                now = time.monotonic()
                if now - t_alive > DVRIP_KEEPALIVE:
                    t_alive = now
                    cli._send(1006, js({"Name": "KeepAlive", "SessionID": sid}))
                if not self._got_first_frame and now - t_start > timeout + 4:
                    self._fail("Таймаут: регистратор не прислал видео канала %d по DVRIP" % self.ch)
                    break
                try:
                    chunk = cli.sock.recv(262144)
                except socket.timeout:
                    continue
                if not chunk:
                    self._fail("регистратор закрыл поток канала %d" % self.ch)
                    break
                rbuf += chunk
                # пакеты DVRIP: заголовок 20 байт, потом данные; кусок пакета ждёт следующего recv
                while len(rbuf) >= _DVRIP_HEADER.size:
                    if rbuf[0] != 0xFF or rbuf[1] > 1:
                        k = rbuf.find(b"\xff", 1)
                        del rbuf[:k if k > 0 else len(rbuf)]
                        continue
                    _f, _v, _s, _q, mid, dlen = _DVRIP_HEADER.unpack(bytes(rbuf[:_DVRIP_HEADER.size]))
                    if dlen > 16 * 1024 * 1024:
                        del rbuf[:1]
                        continue
                    if len(rbuf) < _DVRIP_HEADER.size + dlen:
                        break
                    data = bytes(rbuf[_DVRIP_HEADER.size:_DVRIP_HEADER.size + dlen])
                    del rbuf[:_DVRIP_HEADER.size + dlen]
                    if mid == 1412:
                        buf += data                   # ответы на KeepAlive и прочее — пропускаем
                if not self._active:
                    break
                while True:
                    if len(buf) < 8:
                        break
                    if not (buf[0] == 0 and buf[1] == 0 and buf[2] == 1 and buf[3] in (0xF9, 0xFA, 0xFC, 0xFD, 0xFE)):
                        m = _DVRIP_MEDIA.search(buf, 1)
                        if not m:
                            del buf[:-3]
                            break
                        del buf[:m.start()]
                        continue
                    t = buf[3]
                    if t in (0xFC, 0xFE):
                        if len(buf) < 16:
                            break
                        hdr, length, media = 16, int.from_bytes(buf[12:16], "little"), buf[4]
                        fps_src = buf[5] or 25
                    elif t == 0xFD:
                        hdr, length, media, fps_src = 8, int.from_bytes(buf[4:8], "little"), 0, 0
                    else:
                        hdr, length, media, fps_src = 8, int.from_bytes(buf[6:8], "little"), 0, 0
                    if length > 8 * 1024 * 1024:      # мусор — ищем следующий заголовок
                        del buf[:4]
                        continue
                    if len(buf) < hdr + length:
                        break
                    payload = bytes(buf[hdr:hdr + length])
                    del buf[:hdr + length]
                    if t == 0xFC and proc is None:
                        codec = self._codec_of(payload, media)
                        cmd = [ff, "-hide_banner", "-loglevel", "error", "-fflags", "nobuffer",
                               "-flags", "low_delay", "-probesize", "4096", "-analyzeduration", "0",
                               "-f", codec, "-framerate", str(max(1, min(60, int(fps_src)))),
                               "-i", "pipe:0", "-vf", "scale=%d:%d" % (self.W, self.H),
                               "-f", "rawvideo", "-pix_fmt", "rgb24", "-an", "pipe:1"]
                        proc = self._proc = subprocess.Popen(
                            cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            bufsize=0, creationflags=NO_WINDOW if os.name == "nt" else 0)
                        threading.Thread(target=reader, args=(proc,), daemon=True).start()
                    if proc is not None and t in (0xFC, 0xFD):
                        try:
                            proc.stdin.write(payload)
                        except Exception:
                            self._active = False
                            break
        except Exception as e:
            if self._active:
                self._fail("DVRIP: связь с регистратором прервалась — %s" % str(e)[:80])
        finally:
            self._active = False
            try:
                cli.sock.close()
            except Exception:
                pass
            if proc is not None:
                try:
                    proc.kill()
                    proc.wait(timeout=2)
                except Exception:
                    pass
            self._proc = None


# Звук XM: кадр 00 00 01 FA, байт 4 — кодек (0x0E — G.711 A-law), байт 5 — частота (0x02 — 8 кГц),
# байты 6–7 — длина. Расшифровку и пересчёт частоты делает ffmpeg.
DVRIP_AUDIO_CODECS = {0x0E: "alaw", 0x0A: "mulaw"}
DVRIP_AUDIO_RATES = {1: 4000, 2: 8000, 3: 11025, 4: 16000, 5: 20000, 6: 22050, 7: 32000, 8: 44100, 9: 48000}


class DvripAudioWorker(_SafeThread):
    """Звук канала по протоколу XM (DVRIP). Сигналы — как у DvrAudioWorker: chunk (PCM s16le), error.
    Сначала субпоток (меньше трафика); если в нём звука нет — основной поток."""
    chunk = pyqtSignal(object)
    error = pyqtSignal(str)
    WAIT_AUDIO = 3.0              # сек: сколько ждать звуковых кадров в одном потоке

    def __init__(self, url, rate, channels):
        super().__init__()
        import urllib.parse as _up
        u = _up.urlsplit(url)
        self.host, self.port = u.hostname, u.port or DVRIP_PORT
        self.user, self.pwd = _up.unquote(u.username or ""), _up.unquote(u.password or "")
        try:
            self.ch = max(1, int(u.path.strip("/") or 1))
        except ValueError:
            self.ch = 1
        self.rate, self.channels = rate, channels
        self._active = True
        self._proc = None
        self._cli = None

    def stop(self):
        self._active = False
        for o in (self._proc,):
            try:
                if o:
                    o.kill()
            except Exception:
                pass
        try:
            if self._cli and self._cli.sock:
                self._cli.sock.close()
        except Exception:
            pass

    def _fail(self, text):
        if self._active:
            self.error.emit(text)

    def _open(self, main, timeout):
        """Вход + запрос потока. -> (клиент, SessionID) или исключение с понятным текстом."""
        cli, _j, why = _dvrip_login_raw(self.host, self.user, self.pwd, self.port, timeout=min(8.0, timeout))
        if cli is None:
            raise RuntimeError("DVRIP %s:%s — %s" % (self.host, self.port, why))
        self._cli = cli
        sid = "0x%08X" % cli.session_id
        params = {"Channel": self.ch - 1, "CombinMode": "NONE",
                  "StreamType": "Main" if main else "Extra1", "TransMode": "TCP"}
        js = lambda o: json.dumps(o, ensure_ascii=False).encode("utf-8") + b"\x0a"
        cli.sock.settimeout(min(8.0, timeout))
        cli._send(1413, js({"Name": "OPMonitor", "SessionID": sid,
                            "OPMonitor": {"Action": "Claim", "Parameter": params}}))
        for _ in range(6):
            mid, data = cli._recv_packet()
            if mid == 1414:
                try:
                    r = cli._parse_json(data).get("Ret")
                except Exception:
                    r = 100
                if r not in (100, None):
                    raise RuntimeError("регистратор не дал поток канала %d (%s)" % (
                        self.ch, DVRIP_RET_TEXT.get(r, "код %s" % r)))
                break
        cli._send(1410, js({"Name": "OPMonitor", "SessionID": sid,
                            "OPMonitor": {"Action": "Start", "Parameter": params}}))
        return cli, sid

    def _start_ff(self, codec, src_rate):
        ff = _find_ffmpeg()
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-fflags", "nobuffer", "-flags", "low_delay",
               "-probesize", "32", "-analyzeduration", "0",
               "-f", codec, "-ar", str(src_rate), "-i", "pipe:0",
               "-f", "s16le", "-acodec", "pcm_s16le", "-ar", str(self.rate), "-ac", str(self.channels),
               "-flush_packets", "1", "pipe:1"]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             bufsize=0, creationflags=NO_WINDOW if os.name == "nt" else 0)

        def reader():
            try:
                while self._active:
                    d = p.stdout.read1(8192) if hasattr(p.stdout, "read1") else p.stdout.read(4096)
                    if not d:
                        break
                    self.chunk.emit(bytes(d))
            except Exception:
                pass
        threading.Thread(target=reader, daemon=True).start()
        return p

    def _pump(self, cli, sid, wait_audio):
        """Читает поток и отдаёт звук в ffmpeg. -> True, если звук был; False — звука в потоке нет."""
        js = lambda o: json.dumps(o, ensure_ascii=False).encode("utf-8") + b"\x0a"
        rbuf, buf = bytearray(), bytearray()
        t0 = t_alive = time.monotonic()
        got_any = got_audio = False
        cli.sock.settimeout(2.0)
        while self._active:
            now = time.monotonic()
            if now - t_alive > DVRIP_KEEPALIVE:
                t_alive = now
                cli._send(1006, js({"Name": "KeepAlive", "SessionID": sid}))
            if not got_audio and now - t0 > wait_audio:
                if not got_any:
                    raise RuntimeError("регистратор не прислал поток канала %d" % self.ch)
                return False
            try:
                chunk = cli.sock.recv(262144)
            except socket.timeout:
                continue
            if not chunk:
                raise RuntimeError("регистратор закрыл поток канала %d" % self.ch)
            rbuf += chunk
            while len(rbuf) >= _DVRIP_HEADER.size:
                if rbuf[0] != 0xFF or rbuf[1] > 1:
                    k = rbuf.find(b"\xff", 1)
                    del rbuf[:k if k > 0 else len(rbuf)]
                    continue
                _f, _v, _s, _q, mid, dlen = _DVRIP_HEADER.unpack(bytes(rbuf[:_DVRIP_HEADER.size]))
                if dlen > 16 * 1024 * 1024:
                    del rbuf[:1]
                    continue
                if len(rbuf) < _DVRIP_HEADER.size + dlen:
                    break
                if mid == 1412:
                    buf += rbuf[_DVRIP_HEADER.size:_DVRIP_HEADER.size + dlen]
                del rbuf[:_DVRIP_HEADER.size + dlen]
            while len(buf) >= 8:
                if not (buf[0] == 0 and buf[1] == 0 and buf[2] == 1 and buf[3] in (0xF9, 0xFA, 0xFC, 0xFD, 0xFE)):
                    m = _DVRIP_MEDIA.search(buf, 1)
                    if not m:
                        del buf[:-3]
                        break
                    del buf[:m.start()]
                    continue
                t = buf[3]
                if t in (0xFC, 0xFE):
                    if len(buf) < 16:
                        break
                    hdr, length = 16, int.from_bytes(buf[12:16], "little")
                elif t == 0xFD:
                    hdr, length = 8, int.from_bytes(buf[4:8], "little")
                else:
                    hdr, length = 8, int.from_bytes(buf[6:8], "little")
                if length > 8 * 1024 * 1024:
                    del buf[:4]
                    continue
                if len(buf) < hdr + length:
                    break
                got_any = True
                if t == 0xFA and length:
                    codec = DVRIP_AUDIO_CODECS.get(buf[4], "alaw")
                    src_rate = DVRIP_AUDIO_RATES.get(buf[5], 8000)
                    if self._proc is None:
                        self._proc = self._start_ff(codec, src_rate)
                    got_audio = True
                    try:
                        self._proc.stdin.write(bytes(buf[hdr:hdr + length]))
                    except Exception:
                        raise RuntimeError("ffmpeg не смог воспроизвести звук")
                del buf[:hdr + length]
        return True

    def run(self):
        if not _find_ffmpeg():
            self._fail("не найден ffmpeg")
            return
        timeout = RUNTIME_SETTINGS.get("dvr_connect_timeout", 10)
        try:
            for main in (False, True):
                if not self._active:
                    return
                cli, sid = self._open(main, timeout)
                try:
                    if self._pump(cli, sid, self.WAIT_AUDIO):
                        return
                finally:
                    try:
                        cli.sock.close()
                    except Exception:
                        pass
            self._fail("на канале %d регистратор не передаёт звук — включи звук (Аудио) в настройках "
                       "кодирования регистратора для этого канала" % self.ch)
        except Exception as e:
            if self._active:
                self._fail(str(e)[:160])
        finally:
            self._active = False
            p = self._proc
            if p is not None:
                try:
                    p.kill()
                except Exception:
                    pass


def make_frame_worker(url, fps=8):
    """Поток кадров для ячейки: RTSP/файл — через ffmpeg, dvrip:// — протокол XM."""
    if str(url).startswith("dvrip://"):
        return DvripFrameWorker(url, fps_limit=fps)
    return RtspFrameWorker(url, fps_limit=fps)


def dvr_fingerprint(host, rtsp_port="554", timeout=2.0):
    """Короткая «визитка» регистратора для журнала: какие порты открыты, заголовок
    веб-страницы, кем представляется RTSP-сервер. Всё одновременно, ≈2 с."""
    import concurrent.futures as _cf
    import urllib.request
    ports = [80, 443, int(rtsp_port or 554), 8000, 8080, 8899, 34567, 37777, 9000, 6036, 5000, 2000]
    ports = list(dict.fromkeys(ports))

    def web():
        try:
            req = urllib.request.Request("http://%s/" % host, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                body = r.read(16384).decode("utf-8", errors="replace")
                m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
                return (m.group(1).strip()[:60] if m else "без заголовка"), (r.headers.get("Server") or "")
        except Exception:
            return None, ""

    def rtsp():
        try:
            with socket.create_connection((host, int(rtsp_port or 554)), timeout=timeout) as s:
                s.settimeout(timeout)
                s.sendall(("OPTIONS rtsp://%s:%s/ RTSP/1.0\r\nCSeq: 1\r\nUser-Agent: MAoS\r\n\r\n"
                           % (host, rtsp_port)).encode())
                head = s.recv(2048).decode("utf-8", errors="replace")
                m = re.search(r"^Server:\s*(.+)$", head, re.I | re.M)
                return m.group(1).strip()[:60] if m else ("отвечает" if head.startswith("RTSP") else "")
        except Exception:
            return ""
    with _cf.ThreadPoolExecutor(max_workers=len(ports) + 2) as ex:
        fp = {p: ex.submit(_dvr_port_open, host, p, timeout) for p in ports}
        fw, fr = ex.submit(web), ex.submit(rtsp)
        opened = [p for p in ports if fp[p].result()]
        title, server = fw.result()
        rserv = fr.result()
    out = ["Открытые порты: %s" % (", ".join(map(str, opened)) if opened else "ни один из проверенных")]
    if title is not None:
        out.append("Веб-страница: «%s»%s" % (title, (", сервер %s" % server) if server else ""))
    if rserv:
        out.append("RTSP-сервер: %s" % rserv)
    return out, opened, (title or ""), rserv


# ═════════════════════════════════════════════════════════════════════
#  УДАЛЁННАЯ ДИАГНОСТИКА РЕГИСТРАТОРОВ (агент, только для админа)
# ═════════════════════════════════════════════════════════════════════
# Канал — приватный репозиторий GitHub: jobs/*.bin — задания, results/*.bin —
# ответы. Всё зашифровано AES-256-GCM общим ключом (его видит только админ и
# тот, кому он его дал). Задание — это НЕ код: только проверки из списка ниже,
# только к *.kari.com / *.kari.local и внутренним адресам. Пароли берутся из
# сохранённых в MAoS и в ответах скрываются.
import base64
import zlib
from PyQt5.QtCore import QByteArray, QBuffer, QIODevice
DIAG_KEY_PREFIX = "maosdiag1:"
DIAG_AAD = b"maosdiag1"
DIAG_POLL = 8.0
DIAG_TYPES = ("ports", "dns", "ping", "http", "rtsp", "raw", "dvrip", "probe", "snapshot", "sd")
DIAG_JOB_PREFIX = "maosjob1:"          # задание строкой (из чата) — тот же шифр, что и в репозитории
DIAG_DVRIP_READ = {1020: "SystemInfo", 1042: "Config get", 1360: "Ability get", 1452: "OPTime get"}


def _diag_protect(s):
    """Секреты в конфиге — через DPAPI Windows (расшифрует только этот пользователь)."""
    if not s:
        return ""
    try:
        import win32crypt
        blob = win32crypt.CryptProtectData(s.encode("utf-8"), "MAoS", None, None, None, 0)
        return "dpapi:" + base64.b64encode(blob).decode()
    except Exception:
        return "plain:" + s


def _diag_unprotect(s):
    if not s:
        return ""
    if s.startswith("dpapi:"):
        try:
            import win32crypt
            return win32crypt.CryptUnprotectData(base64.b64decode(s[6:]), None, None, None, 0)[1].decode("utf-8")
        except Exception:
            return ""
    return s[6:] if s.startswith("plain:") else s


def diag_key_new():
    return DIAG_KEY_PREFIX + base64.urlsafe_b64encode(os.urandom(32)).decode().rstrip("=")


def diag_key_bytes(s):
    s = (s or "").strip()
    if not s.startswith(DIAG_KEY_PREFIX):
        raise ValueError("ключ должен начинаться с %s" % DIAG_KEY_PREFIX)
    raw = s[len(DIAG_KEY_PREFIX):]
    k = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
    if len(k) != 32:
        raise ValueError("неверная длина ключа")
    return k


def diag_seal(key, obj):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    nonce = os.urandom(12)
    data = zlib.compress(json.dumps(obj, ensure_ascii=False).encode("utf-8"), 6)
    return nonce + AESGCM(key).encrypt(nonce, data, DIAG_AAD)


def diag_open(key, blob):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    data = AESGCM(key).decrypt(blob[:12], blob[12:], DIAG_AAD)      # подделка/чужой ключ → исключение
    return json.loads(zlib.decompress(data).decode("utf-8"))

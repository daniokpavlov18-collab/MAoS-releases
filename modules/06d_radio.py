# -*- coding: utf-8 -*-
# MAoS · модуль «radio» — общее радио: очередь треков на шаре + интернет-станция, когда очередь пуста.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.
#
# Как это работает без сервера. На шаре лежат:
#   tracks\<id>.mp3          — загруженные треки
#   queue\<id>.json          — заявка в очередь: кто, что, длительность, когда поставлен
#   votes\<id>__<user>.json  — голоса «пропустить»
#   listeners\<user@ПК>.json — кто сейчас слушает (обновляется раз в 30 с)
#   config.json              — выбранная админом станция и ссылки станций
# Каждый MAoS сам считает одно и то же расписание: треки идут друг за другом в порядке
# постановки, у начавшегося трека время старта записывается в его файл и больше не меняется.
# Поэтому у всех в одну секунду играет один и тот же трек с одного и того же места.
# Пока в очереди ничего нет — у всех играет выбранная станция (прямой эфир, он и так общий).

RADIO_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\Radio"
RADIO_MAX_MB = 15
RADIO_PER_USER = 3
RADIO_GAP = 3.0                 # секунд между постановкой и стартом (чтобы все успели увидеть файл)
RADIO_KEEP_AFTER = 30 * 60      # сколько хранить отыгранный трек на шаре
RADIO_LISTENER_TTL = 75

# Станции «Радио из GTA VI» (DFM × Яндекс Радио). Плеер dfm.ru берёт их с turbo-stream.ru
# по шаблону t/gta-<станция>/256k.m3u8 (HLS — ffmpeg играет его так же, как обычный поток).
# Точно известна ссылка VCRR; для остальных кнопка «Найти потоки» в окне радио перебирает
# варианты имени. Основной DFM — запасной, он точно работает.
RADIO_STATIONS_DEFAULT = [
    {"id": "vicecity", "name": "Vice City FM", "desc": "Поп-хиты восьмидесятых"},
    {"id": "flash", "name": "Flash FM", "desc": "Яркие поп-хиты"},
    {"id": "vrock", "name": "V-Rock", "desc": "Рок на полную громкость"},
    {"id": "vcrr", "name": "VCRR", "desc": "Рэп и актуальный трэп",
     "url": "https://turbo-stream.ru/t/gta-vcrr/256k.m3u8"},
    {"id": "worldwide", "name": "Worldwide FM", "desc": "Музыка без границ"},
    {"id": "emotion", "name": "Emotion 98.3", "desc": "Мягкий рок и баллады"},
    {"id": "honey", "name": "Honey FM", "desc": "Нежный соул и R&B"},
    {"id": "kaleidoscope", "name": "Kaleidoscope FM", "desc": "Поп-музыка со всего мира"},
    {"id": "leonida", "name": "Leonida Jazz Radio", "desc": "Джаз, фьюжн и фанк"},
    {"id": "gloriana", "name": "Gloriana Blues Radio", "desc": "Блюз с характером"},
    {"id": "onu", "name": "Radio On-U", "desc": "Даб и корни регги"},
    {"id": "laola", "name": "Radio La Ola", "desc": "Сальса и ритмы латины"},
    {"id": "stockyard", "name": "Stockyard FM", "desc": "Инди и электроника"},
    {"id": "dirtysouth", "name": "Dirty South Classics", "desc": "Классика южного рэпа"},
    {"id": "afrobank", "name": "AfroBank FM", "desc": "Африканские ритмы"},
    {"id": "backcountry", "name": "Back Country Radio", "desc": "Кантри и дух свободы"},
    {"id": "chamber", "name": "The Chamber 106.6", "desc": "Тяжёлый метал"},
    {"id": "circoloco", "name": "CircoLoco Records Radio", "desc": "Хаус и техно"},
    {"id": "cocoteo", "name": "Cocoteo FM", "desc": "Горячие ритмы латины"},
    {"id": "symphony", "name": "Symphony FM", "desc": "Шедевры классики"},
    {"id": "dfm", "name": "DFM 101.2", "desc": "Основной эфир DFM",
     "url": "https://dfm.hostingradio.ru/dfm96.aacp"},
]


def _rd(*parts):
    return os.path.join(RADIO_DIR, *parts)


def _radio_me():
    import getpass
    return getpass.getuser()


def _radio_write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".%d.tmp" % os.getpid()
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, path)


def _radio_read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def radio_config():
    """Станции (по умолчанию + ссылки, найденные/вписанные админом) и выбранная станция."""
    cfg = _radio_read(_rd("config.json")) or {}
    urls = cfg.get("urls") or {}
    st = []
    for s in RADIO_STATIONS_DEFAULT:
        s = dict(s)
        if urls.get(s["id"]):
            s["url"] = urls[s["id"]]
        st.append(s)
    for x in cfg.get("extra") or []:                 # свои станции админа
        if x.get("id") and x.get("name"):
            st.append(dict(x))
    sel = cfg.get("station") or "dfm"
    if not any(s["id"] == sel and s.get("url") for s in st):
        sel = next((s["id"] for s in st if s.get("url")), "dfm")
    return {"stations": st, "station": sel, "urls": urls, "extra": cfg.get("extra") or []}


def radio_save_config(station=None, urls=None, extra=None):
    cfg = _radio_read(_rd("config.json")) or {}
    if station is not None:
        cfg["station"] = station
    if urls is not None:
        cfg["urls"] = urls
    if extra is not None:
        cfg["extra"] = extra
    cfg["by"], cfg["t"] = _radio_me(), time.time()
    _radio_write(_rd("config.json"), cfg)


# ── медиа: длительность и теги через ffmpeg ─────────────────────────────
def radio_probe(path):
    """(длительность, «Исполнитель — Название» или '') через `ffmpeg -i`."""
    ff = _find_ffmpeg()
    try:
        p = subprocess.run([ff, "-hide_banner", "-i", path], capture_output=True, timeout=20,
                           creationflags=NO_WINDOW if os.name == "nt" else 0)
    except Exception as e:
        raise RuntimeError("ffmpeg не запустился: %s" % e)
    err = p.stderr.decode("utf-8", "replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", err)
    if not m or "Audio:" not in err:
        raise RuntimeError("это не похоже на звуковой файл")
    dur = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    tag = lambda k: (re.search(r"^\s*%s\s*:\s*(.+)$" % k, err, re.M | re.I) or [None, ""])[1].strip()
    title, artist = tag("title"), tag("artist")
    name = " — ".join(x for x in (artist, title) if x)
    return dur, name


def radio_enqueue(path):
    """Ставит mp3 в общую очередь. Возвращает запись очереди."""
    if not path.lower().endswith(".mp3"):
        raise RuntimeError("можно только mp3")
    size = os.path.getsize(path)
    if size > RADIO_MAX_MB * 1024 * 1024:
        raise RuntimeError("файл больше %d МБ" % RADIO_MAX_MB)
    me = _radio_me()
    st = radio_state(write=False)
    mine = [q for q in st["queue"] if q.get("user", "").lower() == me.lower()]
    if len(mine) >= RADIO_PER_USER and not is_admin_user():
        raise RuntimeError("у тебя уже %d трека в очереди — дождись, пока они сыграют" % RADIO_PER_USER)
    dur, name = radio_probe(path)
    if dur < 5:
        raise RuntimeError("слишком короткий трек")
    import uuid as _uuid
    rid = "%d_%s" % (int(time.time() * 1000), _uuid.uuid4().hex[:6])
    os.makedirs(_rd("tracks"), exist_ok=True)
    dst = _rd("tracks", rid + ".mp3")
    shutil.copyfile(path, dst + ".part")
    os.replace(dst + ".part", dst)
    title = name or re.sub(r"[_]+", " ", os.path.splitext(os.path.basename(path))[0]).strip()
    item = {"id": rid, "user": me, "host": socket.gethostname(), "title": title[:120],
            "file": rid + ".mp3", "duration": round(dur, 2), "added": time.time()}
    _radio_write(_rd("queue", rid + ".json"), item)
    logging.info("[радио] %s поставил «%s» (%.0f с)", me, item["title"], dur)
    return item


def _radio_items():
    out = []
    try:
        for e in os.scandir(_rd("queue")):
            if e.name.endswith(".json"):
                d = _radio_read(e.path)
                if isinstance(d, dict) and d.get("id") and d.get("duration"):
                    out.append(d)
    except FileNotFoundError:
        pass
    except Exception as e:
        logging.debug("радио: очередь: %s", e)
    out.sort(key=lambda d: (d.get("added", 0), d.get("id")))
    return out


def _radio_listeners():
    now, out = time.time(), []
    try:
        for e in os.scandir(_rd("listeners")):
            if e.name.endswith(".json"):
                d = _radio_read(e.path) or {}
                if now - float(d.get("ts", 0)) < RADIO_LISTENER_TTL:
                    out.append(d.get("user") or e.name[:-5])
    except Exception:
        pass
    return sorted(set(out), key=str.lower)


def radio_heartbeat(on):
    """Отметка «я слушаю» (нужна для голосования за пропуск)."""
    key = re.sub(r'[\\/:*?"<>|]', "_", "%s@%s" % (_radio_me(), socket.gethostname()))
    p = _rd("listeners", key + ".json")
    try:
        if on:
            _radio_write(p, {"user": _radio_me(), "ts": time.time()})
        elif os.path.exists(p):
            os.remove(p)
    except Exception as e:
        logging.debug("радио: слушатель: %s", e)


def _radio_votes(rid):
    users = set()
    try:
        for e in os.scandir(_rd("votes")):
            if e.name.startswith(rid + "__") and e.name.endswith(".json"):
                users.add(e.name[len(rid) + 2:-5].lower())
    except Exception:
        pass
    return users


def radio_state(write=True, now=None):
    """Что играет сейчас и что дальше. write=True — зафиксировать старт начавшегося трека и
    прибрать отыгранное (это может сделать любой MAoS, результат у всех одинаковый)."""
    now = time.time() if now is None else now
    items = _radio_items()
    prev_end, cur, queue = 0.0, None, []
    for it in items:
        s = float(it["start"]) if it.get("start") else max(float(it.get("added", 0)) + RADIO_GAP, prev_end)
        e = s + float(it["duration"])
        if it.get("skipped_at"):
            e = min(e, max(s, float(it["skipped_at"])))
        it["_s"], it["_e"] = s, e
        prev_end = max(prev_end, e)
        if write and s <= now and not it.get("start"):
            it2 = {k: v for k, v in it.items() if not k.startswith("_")}
            it2["start"] = s
            try:
                _radio_write(_rd("queue", it["id"] + ".json"), it2)
            except Exception:
                pass
        if s <= now < e:
            cur = it
        elif s > now:
            queue.append(it)
        elif write and now - e > RADIO_KEEP_AFTER:
            for p in (_rd("queue", it["id"] + ".json"), _rd("tracks", it.get("file", ""))):
                try:
                    os.remove(p)
                except Exception:
                    pass
    listeners = _radio_listeners()
    cfg = radio_config()
    st = next((s for s in cfg["stations"] if s["id"] == cfg["station"]), None)
    votes = _radio_votes(cur["id"]) if cur else set()
    return {"now": now, "current": cur, "queue": ([cur] if cur else []) + queue, "upcoming": queue,
            "listeners": listeners, "station": st, "config": cfg, "votes": sorted(votes),
            "need_votes": max(1, (len(listeners) + 1) // 2)}


def radio_vote_skip(rid):
    me = _radio_me()
    _radio_write(_rd("votes", "%s__%s.json" % (rid, me.lower())), {"user": me, "ts": time.time()})
    st = radio_state(write=False)
    cur = st["current"]
    if cur and cur["id"] == rid and len(st["votes"]) >= st["need_votes"] and not cur.get("skipped_at"):
        it = {k: v for k, v in cur.items() if not k.startswith("_")}
        it["skipped_at"] = time.time()
        _radio_write(_rd("queue", rid + ".json"), it)
        logging.info("[радио] «%s» пропущен голосованием (%d из %d)", cur.get("title"), len(st["votes"]),
                     len(st["listeners"]))
        return True
    return False


def radio_remove(rid):
    """Убрать трек: свой — любой может, чужой — только админ. Играющий — пропускается."""
    st = radio_state(write=False)
    it = next((q for q in st["queue"] if q["id"] == rid), None)
    if not it:
        return
    if it.get("user", "").lower() != _radio_me().lower() and not is_admin_user():
        raise RuntimeError("убрать можно только свой трек")
    if st["current"] and st["current"]["id"] == rid:
        it2 = {k: v for k, v in it.items() if not k.startswith("_")}
        it2["skipped_at"] = time.time()
        _radio_write(_rd("queue", rid + ".json"), it2)
    else:
        for p in (_rd("queue", rid + ".json"), _rd("tracks", it.get("file", ""))):
            try:
                os.remove(p)
            except Exception:
                pass
    logging.info("[радио] %s убрал «%s» (%s)", _radio_me(), it.get("title"), it.get("user"))


def _radio_slugs(st):
    """Варианты имени станции в адресе потока: vicecity, vice-city, vicecityfm, leonida…"""
    generic = {"fm", "radio", "the", "records", "dfm", "talk", "news"}
    words = re.findall(r"[a-z0-9]+", st["name"].lower().replace("-", " "))
    core = [w for w in words if w not in generic and not re.fullmatch(r"\d+", w)] or words
    out = [st["id"], "".join(core), "-".join(core), "".join(words), "-".join(words), core[0],
           "".join(core[:2]), "-".join(core[:2]), "".join(core) + "fm", "-".join(core) + "-fm"]
    return [x for x in dict.fromkeys(re.sub(r"[^a-z0-9-]", "", x) for x in out) if x]


def radio_find_streams(stations, progress=None):
    """Подбирает ссылки на поток для станций без ссылки: сначала turbo-stream.ru (так их
    отдаёт dfm.ru), потом старые адреса DFM на hostingradio. Возвращает {id станции: ссылка}.
    Работает с ПК, где есть интернет."""
    import urllib.request as _ur
    found = {}

    def ok(url):
        try:
            req = _ur.Request(url, headers={"User-Agent": "Mozilla/5.0 MAoS-Radio", "Icy-MetaData": "0",
                                            "Referer": "https://dfm.ru/"})
            with _ur.urlopen(req, timeout=4) as r:
                if r.status != 200:
                    return False
                ct = (r.headers.get("Content-Type") or "").lower()
                head = r.read(16)
                return head.startswith(b"#EXTM3U") or any(x in ct for x in ("audio", "aac", "mpeg", "ogg"))
        except Exception:
            return False
    todo = [s for s in stations if not s.get("url")]
    for i, s in enumerate(todo):
        if progress:
            progress(i, len(todo), s["name"])
        for sl in _radio_slugs(s):
            for url in ("https://turbo-stream.ru/t/gta-%s/256k.m3u8" % sl,
                        "https://dfm-%s.hostingradio.ru/%s96.aacp" % (sl, sl)):
                if ok(url):
                    found[s["id"]] = url
                    break
            if s["id"] in found:
                break
    return found


# ── проигрыватель: ffmpeg → PCM → QAudioOutput ──────────────────────────
class RadioPlayer(QObject):
    """Играет файл с нужной секунды или поток станции. ffmpeg (-re) отдаёт звук
    в реальном времени, так что у всех слушателей трек идёт вровень."""
    chunk = pyqtSignal(object)
    ended = pyqtSignal(str)            # ключ источника, который закончился / не открылся
    failed = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.key = None
        self._proc = None
        self._out = self._io = None
        self._backlog = bytearray()
        self._volume = 0.6
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._pump)
        self.chunk.connect(self._on_chunk)
        self._fmt = None

    def _open_out(self):
        if self._out is not None:
            return True
        try:
            from PyQt5.QtMultimedia import QAudioOutput, QAudioFormat, QAudioDeviceInfo
        except Exception as e:
            self.failed.emit("QtMultimedia недоступен (%s)" % e)
            return False
        dev = QAudioDeviceInfo.defaultOutputDevice()
        if dev.isNull():
            self.failed.emit("не найдено устройство вывода звука")
            return False
        fmt = QAudioFormat()
        fmt.setCodec("audio/pcm"); fmt.setSampleRate(44100); fmt.setChannelCount(2)
        fmt.setSampleSize(16); fmt.setByteOrder(QAudioFormat.LittleEndian); fmt.setSampleType(QAudioFormat.SignedInt)
        if not dev.isFormatSupported(fmt):
            fmt = dev.nearestFormat(fmt)
        if fmt.sampleSize() != 16 or fmt.sampleType() != QAudioFormat.SignedInt:
            self.failed.emit("устройство вывода не поддерживает 16-bit PCM")
            return False
        self._fmt = fmt
        self._frame = fmt.channelCount() * 2
        self._bps = fmt.sampleRate() * self._frame
        out = QAudioOutput(dev, fmt, self)
        out.setBufferSize(int(self._bps * 2.0))         # 2 с запаса: занятое окно MAoS не рвёт звук
        out.setVolume(self._volume)
        io = out.start()
        if io is None:
            out.deleteLater()
            self.failed.emit("не удалось открыть устройство вывода звука")
            return False
        self._out, self._io = out, io
        self._timer.start()
        return True

    def set_volume(self, v):
        self._volume = max(0.0, min(1.0, v))
        if self._out is not None:
            self._out.setVolume(self._volume)

    def play(self, key, src, offset=0.0, live=False):
        """key — что играем (id трека или station:<id>); тот же key — ничего не делаем."""
        if key == self.key and self._proc and self._proc.poll() is None:
            return
        self._kill()
        self.key = key
        if not self._open_out():
            return
        ff = _find_ffmpeg()
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-nostdin"]
        # -re: отдавать звук в темпе воспроизведения. Без него HLS-станция приходит рывками
        # по 10-секундным кускам, буфер переполнялся и звук обрезался — радио «зависало».
        cmd += ["-re"]
        if live:
            cmd += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5",
                    "-user_agent", "Mozilla/5.0 MAoS-Radio", "-referer", "https://dfm.ru/"]
        elif offset > 0.5:
            cmd += ["-ss", "%.2f" % offset]
        cmd += ["-i", src, "-vn", "-f", "s16le", "-acodec", "pcm_s16le",
                "-ar", str(self._fmt.sampleRate()), "-ac", str(self._fmt.channelCount()), "pipe:1"]
        try:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                                 bufsize=0, creationflags=NO_WINDOW if os.name == "nt" else 0)
        except Exception as e:
            self.failed.emit("ffmpeg не запустился: %s" % e)
            return
        self._proc = p
        self._backlog = bytearray()

        def reader(proc=p, k=key):
            try:
                while True:
                    d = proc.stdout.read1(16384) if hasattr(proc.stdout, "read1") else proc.stdout.read(8192)
                    if not d:
                        break
                    if proc is not self._proc:
                        return
                    self.chunk.emit(bytes(d))
            except Exception:
                pass
            if proc is self._proc:
                err = b""
                try:
                    err = proc.stderr.read() or b""
                except Exception:
                    pass
                if err.strip():
                    logging.info("радио ffmpeg: %s", err.decode("utf-8", "replace").strip()[-300:])
                self.ended.emit(k)
        threading.Thread(target=reader, daemon=True).start()

    def _on_chunk(self, data):
        self._backlog += data
        self._pump()

    def _pump(self):
        if self._out is None or not self._backlog:
            return
        if len(self._backlog) > self._bps * 30:         # что-то пошло не так — не копим бесконечно
            drop = len(self._backlog) - self._bps * 5
            drop -= drop % self._frame
            del self._backlog[:drop]
        free = self._out.bytesFree()
        free -= free % self._frame
        if free > 0:
            n = self._io.write(bytes(self._backlog[:free]))
            if n and n > 0:
                del self._backlog[:n]

    def _kill(self):
        p, self._proc = self._proc, None
        if p:
            try:
                p.kill()
            except Exception:
                pass
        self._backlog = bytearray()

    def stop(self):
        self._kill()
        self.key = None
        if self._out is not None:
            self._timer.stop()
            try:
                self._out.stop()
            except Exception:
                pass
            self._out.deleteLater()
            self._out = self._io = None


class RadioPollWorker(QObject):
    """Чтение очереди с шары в фоне (сетевая папка может отвечать не мгновенно)."""
    done = pyqtSignal(object)

    def __init__(self, listening):
        super().__init__()
        self.listening = listening

    def run(self):
        try:
            if self.listening:
                radio_heartbeat(True)
            self.done.emit(radio_state(write=self.listening))
        except Exception as e:
            self.done.emit({"error": str(e)})

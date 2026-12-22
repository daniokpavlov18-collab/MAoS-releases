# -*- coding: utf-8 -*-
# MAoS · модуль «workers» — фоновые воркеры: карточка магазина, комментарии, админ-логи, палитра.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.


class StartupWorker(QObject):
    status  = pyqtSignal(str)
    done    = pyqtSignal(object, object)   # (df | None, err | None)

    def run(self):
        self.status.emit("Загружаю список сотрудников…")
        df, err = load_staff()
        self.done.emit(df, err)

# ── Защита фоновых потоков от удаления «на ходу» ─────────────────────────
# Во всём приложении используется шаблон «self._xxx_thread = thread;
# thread.start()». Если следующий запуск приходит, пока предыдущий поток ещё
# работает, атрибут затирается, Python освобождает последнюю ссылку и удаляет
# работающий QThread → в логе "QThread: Destroyed while thread is still
# running" и краш. _SafeThread держит ссылку на себя в реестре, пока поток не
# завершится (очистка идёт в главном потоке, после сигнала finished).
#
# ВАЖНО: ссылку нельзя отпускать прямо в обработчике finished. Сигнал finished
# испускается, когда системный поток ещё доделывает выход и обращается к своему
# QThread; если в этот момент Python удалит объект (это была последняя ссылка),
# на Windows получаем «access violation» в _on_finished (так и вылетало в 4.0.0).
# Поэтому завершившиеся потоки отпускаем с задержкой, отдельным таймером.
class _ThreadRegistry(QObject):
    RELEASE_DELAY = 2.0          # секунд после finished до освобождения

    def __init__(self):
        super().__init__()
        self._live = set()
        self._done = {}          # поток → время сигнала finished
        self._sweep = None       # таймер создаём лениво (реестр создаётся до QApplication)

    def add(self, th):
        import weakref
        self._live.add(th)
        self._done.pop(th, None)            # поток перезапущен — снова «живой»
        if not getattr(th, "_reg_connected", False):
            th._reg_connected = True
            # НЕ используем self.sender(): finished приходит через очередь событий, и к
            # моменту обработки объект потока бывает уже удалён (например, вместе с
            # закрытой вкладкой) — тогда sender() указывает на освобождённую память и
            # PyQt падает с access violation (так было в 4.0.x на строке «th = self.sender()»).
            # Поток передаём слабой ссылкой: она не держит его в памяти и не трогает C++.
            ref = weakref.ref(th)
            th.finished.connect(lambda ref=ref: self._on_finished(ref()))

    def _on_finished(self, th):
        if th is None or th not in self._live:
            return
        self._done[th] = time.monotonic()   # только помечаем — НЕ удаляем здесь
        if self._sweep is None:
            self._sweep = QTimer(self)
            self._sweep.setInterval(1000)
            self._sweep.timeout.connect(self._release)
        if not self._sweep.isActive():
            self._sweep.start()

    def _release(self):
        now = time.monotonic()
        for th, t in list(self._done.items()):
            if now - t < self.RELEASE_DELAY:
                continue
            try:
                if th.isRunning():          # успели запустить заново — пусть живёт
                    self._done.pop(th, None)
                    continue
                th.wait(200)                # на всякий случай дождаться выхода
            except RuntimeError:
                pass                        # C++-объект уже удалён через deleteLater
            self._done.pop(th, None)
            self._live.discard(th)
        if not self._done and self._sweep is not None:
            self._sweep.stop()

    def stats(self):
        return len(self._live), len(self._done)

_THREAD_REGISTRY = _ThreadRegistry()   # создаётся при импорте — в главном потоке

class _SafeThread(QThread):
    def start(self, *args, **kwargs):
        _THREAD_REGISTRY.add(self)
        super().start(*args, **kwargs)

class _IpSortItem(QTreeWidgetItem):
    """Строка таблицы сканера. Колонка IP сортируется по числам октетов
    (10.0.0.2 < 10.0.0.100), а не как текст (где «.100» раньше «.2»);
    остальные колонки — стандартным сравнением."""
    def __lt__(self, other):
        tree = self.treeWidget()
        if tree is not None and tree.sortColumn() == 2:
            try:
                a = tuple(int(x) for x in self.text(2).split("."))
                b = tuple(int(x) for x in other.text(2).split("."))
                return a < b
            except ValueError:
                pass   # не IP (например, имя хоста) — обычное сравнение ниже
        return super().__lt__(other)

class StartupThread(_SafeThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        self.worker.run()

class ShopCardSession:
    """Сессия к ADM через REST API — без Selenium."""

    API_BASE   = "https://i.api.kari.com"
    LOGIN_URL  = API_BASE + "/ecommerce/user/login"
    STORES_URL = API_BASE + "/cloud/stores"
    STORE_URL  = API_BASE + "/cloud/store/{uuid}/config/admin"

    def __init__(self):
        self._token    = ""
        self._login    = ""
        self._pwd      = ""
        self.shop_num  = ""
        # Для обратной совместимости
        self.driver    = None

    def _headers(self):
        return {
            "Authorization": "Bearer " + self._token,
            "Accept":        "application/json, text/plain, */*",
            "Content-Type":  "application/json",
            "User-Agent":    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Cookie":        "KariLocationId=7000000000000; KariCountry=ru; "
                             "KariClientCountryConfirmed=true; KariClientLocationConfirmed=true; "
                             "token=" + self._token,
        }

    def _post(self, url, data):
        import urllib.request as _ur
        import json as _json
        body = _json.dumps(data).encode("utf-8")
        req  = _ur.Request(url, data=body, headers={
            "Content-Type": "application/json",
            "Accept":       "application/json, text/plain, */*",
            "User-Agent":   "Mozilla/5.0",
        })
        resp = _ur.urlopen(req, timeout=15)
        return _json.loads(resp.read().decode("utf-8"))

    def _get(self, url):
        import urllib.request as _ur
        import json as _json
        req  = _ur.Request(url, headers=self._headers())
        resp = _ur.urlopen(req, timeout=15)
        return _json.loads(resp.read().decode("utf-8"))

    def ensure_logged_in(self, login, pwd):
        self._login = login
        self._pwd   = pwd
        if not self._token:
            self._do_login()

    def _do_login(self):
        data = self._post(self.LOGIN_URL, {
            "login":    self._login,
            "password": self._pwd,
        })
        token = data.get("token", "")
        if not token:
            raise Exception("Авторизация не удалась — токен не получен")
        self._token = token
        logging.info("[Card] авторизация выполнена (API)")

    def _get_shop_uuid(self, _driver=None):
        data = self._get(
            self.STORES_URL + "?size=10&page=1&searchText=%s" % self.shop_num
        )
        stores = data.get("data", [])
        for store in stores:
            if str(store.get("IStoreId", "")) == str(self.shop_num) or                str(store.get("location", "")) == str(self.shop_num):
                uuid = store.get("_id", "")
                logging.info("[Card] найден UUID для магазина %s: %s", self.shop_num, uuid)
                return uuid
        # Если не нашли точное совпадение — берём первый результат
        if stores:
            uuid = stores[0].get("_id", "")
            logging.info("[Card] UUID (первый результат) для %s: %s", self.shop_num, uuid)
            return uuid
        logging.warning("[Card] магазин %s не найден", self.shop_num)
        return None

    def _get_settings_and_devices(self, uuid):
        data = self._get(self.STORE_URL.format(uuid=uuid))

        # fullAddress может быть вложен в param или на верхнем уровне
        full_address = data.get("fullAddress", "") or ""
        if not full_address:
            param = data.get("param", {}) or {}
            full_address = param.get("fullAddress", "") or ""

        name = data.get("name", "")
        if full_address:
            parts   = full_address.split(", ", 1)
            city    = parts[0].strip()
            address = parts[1].strip() if len(parts) > 1 else full_address
        elif name:
            parts   = name.split(", ", 1)
            city    = parts[0].strip()
            address = parts[1].strip() if len(parts) > 1 else name
        else:
            city = address = ""

        settings = {"city": city, "address": address}

        # Устройства — в поле zones (кассы с terminalIP)
        zones = data.get("zones", []) or []
        devices = []
        for d in zones:
            dev_name    = d.get("name", "")
            terminal_ip = d.get("terminalIP", "") or ""
            atol_ip     = d.get("atolConnection", "") or ""
            devices.append({
                "kassa":       dev_name,
                "terminal_ip": terminal_ip,
                "kkm_ip":      atol_ip,
            })

        import logging as _log
        _log.warning("[Card] fullAddress=%r city=%r zones=%d", full_address[:50] if full_address else "", city, len(zones))
        return settings, devices


    def quit(self):
        self._token = ""
        self.driver = None


_card_session = ShopCardSession()

# ── ShopCard Worker ───────────────────────────────────────────────────
class ShopCardWorker(QObject):
    progress = pyqtSignal(str)
    result   = pyqtSignal(dict)
    error    = pyqtSignal(str)

    def __init__(self, login, password, shop_num):
        super().__init__()
        self.login    = login
        self.password = password
        self.shop_num = shop_num

    def run(self):
        try:
            global _card_session
            _card_session.shop_num = self.shop_num
            self.progress.emit("Авторизация на портале…")
            _card_session.ensure_logged_in(self.login, self.password)
            self.progress.emit("Ищу магазин %s…" % self.shop_num)
            uuid = _card_session._get_shop_uuid()
            if not uuid:
                self.error.emit("Магазин %s не найден на портале" % self.shop_num)
                return
            self.progress.emit("Загружаю настройки и устройства…")
            settings, devices = _card_session._get_settings_and_devices(uuid)
            int_ip = ""
            try:
                int_ip = socket.gethostbyname("rt" + self.shop_num)
            except Exception:
                pass
            ext_ip = get_external_ip(self.shop_num) or ""
            self.result.emit({
                "shop_num": self.shop_num,
                "city":     settings["city"],
                "address":  settings["address"],
                "int_ip":   int_ip,
                "ext_ip":   ext_ip,
                "devices":  devices,
            })
        except Exception as e:
            logging.error("ShopCardWorker: %s\n%s", e, traceback.format_exc())
            self.error.emit(str(e))

class PingIndicatorWorker(QObject):
    """Пингует один IP в фоне и сигналит результат (True=доступен, False=нет)."""
    done = pyqtSignal(bool)

    def __init__(self, ip):
        super().__init__()
        self.ip = ip

    def run(self):
        try:
            ret = subprocess.call(
                ["ping", "-n", "1", "-w", "800", self.ip],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=NO_WINDOW,
                timeout=3,
            )
            self.done.emit(ret == 0)
        except Exception:
            self.done.emit(False)


class PingBatchWorker(QObject):
    """Пингует сразу пачку IP параллельно (все кружки карточки за один заход)
    и отдаёт {ip: доступен}. Два пакета на адрес — чтобы одиночная потеря
    не красила кружок в красный."""
    done = pyqtSignal(dict)

    def __init__(self, ips):
        super().__init__()
        self.ips = list(ips)

    @staticmethod
    def _one(ip):
        try:
            ret = subprocess.call(
                ["ping", "-n", "2", "-w", "800", ip],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=NO_WINDOW, timeout=6,
            )
            return ip, ret == 0
        except Exception:
            return ip, False

    def run(self):
        res = {}
        try:
            with concurrent.futures.ThreadPoolExecutor(
                    max_workers=max(1, min(16, len(self.ips)))) as ex:
                for ip, ok in ex.map(self._one, self.ips):
                    res[ip] = ok
        except Exception:
            pass
        self.done.emit(res)


class ShopCardThread(_SafeThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        self.worker.run()

# ── Комментарии магазина: чтение/запись в фоне (сетевая шара может
#    подвиснуть, чтение/запись не должны замораживать интерфейс) ────────
class WideTextTabBar(QTabBar):
    """QTabBar, который считает ширину вкладки по реальному тексту — CSS
    min-width у стандартного QTabBar иногда всё равно обрезает текст даже
    с отключённым elide/expanding, поэтому считаем размер сами.

    ВАЖНО: выбранная вкладка становится жирной (font-weight:700 в QSS), а
    жирный текст шире обычного — считаем по жирному шрифту заранее, чтобы
    не обрезалось именно в выбранном состоянии."""
    def tabSizeHint(self, index):
        size = super().tabSizeHint(index)
        bold_font = QFont(self.font())
        bold_font.setBold(True)
        fm = QFontMetrics(bold_font)
        text = self.tabText(index)
        text_w = fm.horizontalAdvance(text) if hasattr(fm, "horizontalAdvance") else fm.width(text)
        needed = text_w + 70   # текст + отступы по краям + место под крестик закрытия
        return QSize(max(size.width(), needed, 90), size.height())

class AchvRowWidget(QWidget):
    """Карточка достижения с реальной отрисовкой заливки (не QSS-градиент —
    чтобы граница была абсолютно чёткой, без сглаживания цвета)."""
    def __init__(self, base_color, fill_color, border_color, parent=None):
        super().__init__(parent)
        self._base_color   = QColor(base_color)
        self._fill_color   = QColor(fill_color)
        self._border_color = QColor(border_color)
        self._frac = 0.0

    def set_frac(self, frac):
        self._frac = max(0.0, min(1.0, frac))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, 8, 8)
        painter.setClipPath(path)
        painter.fillRect(self.rect(), self._base_color)
        fill_w = int(self.width() * self._frac)
        if fill_w > 0:
            painter.fillRect(0, 0, fill_w, self.height(), self._fill_color)
        painter.setClipping(False)
        painter.setPen(QPen(self._border_color, 1))
        painter.drawPath(path)
        painter.end()

class AchvToast(QWidget):
    """Всплывающее уведомление «Достижение получено!» — в углу главного
    окна, как в играх. Сама себя прячет через несколько секунд."""
    def __init__(self, parent, icon, title, desc):
        super().__init__(parent)
        self.setWindowFlags(Qt.Widget)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            "QWidget#achvToast{background:#1e2130;border:2px solid #fbbf24;border-radius:10px;}"
        )
        self.setObjectName("achvToast")
        lay = QHBoxLayout(self); lay.setContentsMargins(14, 10, 16, 10); lay.setSpacing(10)
        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet("font-size:28px;background:transparent;border:none;")
        lay.addWidget(icon_lbl)
        text_lay = QVBoxLayout(); text_lay.setSpacing(2)
        top_lbl = QLabel("🏆 ДОСТИЖЕНИЕ ПОЛУЧЕНО!")
        top_lbl.setStyleSheet("color:#fbbf24;font-size:10px;font-weight:700;letter-spacing:1px;background:transparent;border:none;")
        text_lay.addWidget(top_lbl)
        title_lbl = QLabel(title)
        title_lbl.setStyleSheet("color:#f1f5f9;font-size:13px;font-weight:700;background:transparent;border:none;")
        text_lay.addWidget(title_lbl)
        desc_lbl = QLabel(desc)
        desc_lbl.setStyleSheet("color:#94a3b8;font-size:11px;background:transparent;border:none;")
        text_lay.addWidget(desc_lbl)
        lay.addLayout(text_lay)
        self.adjustSize()

    def show_in_corner(self, duration_ms=4500):
        p = self.parentWidget()
        if p:
            self.move(p.width() - self.width() - 24, p.height() - self.height() - 24)
        self.show()
        self.raise_()
        QTimer.singleShot(duration_ms, self.deleteLater)

class _DialogTitleBar(QWidget):
    """Кастомная тёмная шапка для безрамочных диалогов — вместо стандартной
    белой системной, в стилистике основного приложения. Тащит окно за собой."""
    def __init__(self, window, title, icon="💬"):
        super().__init__()
        self._win = window
        self._drag_pos = None
        self.setFixedHeight(40)
        self.setStyleSheet("background:#1e2130;border-bottom:1px solid #2d3748;")
        lay = QHBoxLayout(self); lay.setContentsMargins(12, 0, 8, 0); lay.setSpacing(8)
        lay.addWidget(lbl(icon, "font-size:15px;background:transparent;border:none;"))
        lay.addWidget(lbl(title, "color:#e2e8f0;font-size:13px;font-weight:700;background:transparent;border:none;"))
        lay.addStretch()
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(40, 28)   # единая ширина крестика — везде в приложении
        close_btn.setObjectName("tbBtnClose")
        close_btn.setStyleSheet(
            "QPushButton#tbBtnClose{background:#0f1117;border:none;color:#94a3b8;"
            "font-size:13px;border-radius:6px;}"
            "QPushButton#tbBtnClose:hover{background:#ef4444;color:#fff;}"
        )
        close_btn.clicked.connect(window.close)
        lay.addWidget(close_btn)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPos() - self._win.frameGeometry().topLeft()
    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self._drag_pos:
            self._win.move(e.globalPos() - self._drag_pos)
    def mouseReleaseEvent(self, e):
        self._drag_pos = None

class CommentTextEdit(QTextEdit):
    """Многострочное поле ввода комментария — Enter отправляет, Shift+Enter
    вставляет новую строку (перенос/абзац), как в мессенджерах."""
    submitted = pyqtSignal()
    imagesPasted = pyqtSignal(list)    # Ctrl+V скриншота или перетаскивание файлов-картинок

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and not (e.modifiers() & Qt.ShiftModifier):
            self.submitted.emit()
            return
        super().keyPressEvent(e)

    @staticmethod
    def _image_paths(mime):
        if not mime.hasUrls():
            return []
        return [u.toLocalFile() for u in mime.urls()
                if u.toLocalFile() and os.path.splitext(u.toLocalFile())[1].lower() in SHOP_COMMENT_IMAGE_EXTS]

    def canInsertFromMimeData(self, mime):
        if mime.hasImage() or self._image_paths(mime):
            return True
        return super().canInsertFromMimeData(mime)

    def insertFromMimeData(self, mime):
        imgs = []
        if mime.hasImage():
            data = mime.imageData()
            if isinstance(data, QPixmap):
                data = data.toImage()
            if isinstance(data, QImage) and not data.isNull():
                imgs.append(data)
        for p in self._image_paths(mime):
            img = QImage(p)
            if not img.isNull():
                imgs.append(img)
        if imgs:
            self.imagesPasted.emit(imgs)
            return
        super().insertFromMimeData(mime)

class ShopCommentsLoadWorker(QObject):
    result = pyqtSignal(list)

    def __init__(self, shop_num):
        super().__init__()
        self.shop_num = shop_num

    def run(self):
        self.result.emit(load_shop_comments(self.shop_num))

class ShopCommentsAddWorker(QObject):
    result = pyqtSignal(bool, object)

    def __init__(self, shop_num, author, text, images=None):
        super().__init__()
        self.shop_num = shop_num
        self.author   = author
        self.text     = text
        self.images   = list(images or [])

    def run(self):
        ok, info = add_shop_comment(self.shop_num, self.author, self.text, self.images)
        self.result.emit(ok, info)

class ShopCommentThumbsWorker(QObject):
    """Читает фото комментариев с шары и делает миниатюры в фоне (QImage можно
    готовить вне GUI-потока, QPixmap из них собирается уже в интерфейсе)."""
    result = pyqtSignal(dict)

    def __init__(self, shop_num, names, side=150):
        super().__init__()
        self.shop_num, self.names, self.side = shop_num, list(names), side

    def run(self):
        out = {}
        for n in self.names:
            try:
                img = QImage(shop_comment_photo_path(self.shop_num, n))
                if not img.isNull():
                    out[n] = img.scaled(self.side, self.side, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            except Exception:
                pass
        self.result.emit(out)


class ShopEventAddWorker(QObject):
    def __init__(self, shop_num, etype, text):
        super().__init__()
        self.shop_num, self.etype, self.text = shop_num, etype, text

    def run(self):
        add_shop_event(self.shop_num, self.etype, self.text)

class ShopTimelineLoadWorker(QObject):
    result = pyqtSignal(list, list)

    def __init__(self, shop_num):
        super().__init__()
        self.shop_num = shop_num

    def run(self):
        self.result.emit(load_shop_comments(self.shop_num), load_shop_events(self.shop_num))


class NetSyncWorker(QObject):
    done = pyqtSignal(str)

    def __init__(self, force=False):
        super().__init__()
        self.force = force

    def run(self):
        self.done.emit(net_sync_from_source(self.force))

class NetSettingsLoadWorker(QObject):
    result = pyqtSignal(list, object, str)

    def __init__(self, shop_num):
        super().__init__()
        self.shop_num = shop_num

    def run(self):
        rows, mtime, err = load_net_settings(self.shop_num)
        self.result.emit(rows, mtime, err)


class ShopDiagWorker(QObject):
    """Пинг всех адресов магазина (4 пакета, параллельно), порты роутера, хронология."""
    result = pyqtSignal(list, dict)

    def __init__(self, card):
        super().__init__()
        self.card = dict(card)

    def run(self):
        targets = diag_targets(self.card)
        rows = []
        try:
            with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(12, len(targets)))) as ex:
                for (name, ip), (got, sent, avg) in zip(targets, ex.map(lambda t: diag_ping(t[1]), targets)):
                    st = "ok" if got == sent else ("warn" if got > 0 else "fail")
                    if st == "ok" and avg is not None and avg > 300:
                        st = "warn"
                    detail = ("нет ответа (0/%d)" % sent) if got == 0 else \
                        ("%d/%d ответов%s" % (got, sent, (", %d мс" % avg) if avg is not None else ""))
                    rows.append({"name": name, "ip": ip, "st": st, "detail": detail})
        except Exception as e:
            rows.append({"name": "Пинг", "ip": "", "st": "fail", "detail": "ошибка: %s" % e})
        router = diag_targets({"int_ip": self.card.get("int_ip")})
        if router:
            ip = router[0][1]
            ports = [(p, name, diag_port(ip, p)) for p, name in DIAG_ROUTER_PORTS]
            opened = [("%s %d" % (n, p)) for p, n, ok in ports if ok]
            rows.append({"name": "Порты роутера", "ip": ip, "st": "ok" if opened else "warn",
                         "detail": ("открыты: " + ", ".join(opened)) if opened else "ни один порт управления не отвечает"})
        extra = {}
        shop = self.card.get("shop_num", "")
        try:
            evs = load_shop_events(shop)
            downs = [e for e in evs if e.get("type") == "ping_down"]
            if downs:
                extra["last_drop"] = "%s — %s" % (downs[-1]["_dt"].strftime("%d.%m %H:%M"), downs[-1].get("text", ""))
            com = load_shop_comments(shop)
            if com:
                c = max(com, key=lambda c: c.get("ts", ""))
                extra["last_comment"] = "%s, %s: %s" % (c.get("ts", "")[:16].replace("T", " "), c.get("author", "?"),
                                                        (c.get("text") or "фото")[:120])
        except Exception:
            pass
        self.result.emit(rows, extra)


class ProblemShopsWorker(QObject):
    result = pyqtSignal(list, str)

    def __init__(self, days):
        super().__init__()
        self.days = days

    def run(self):
        rows, err = problem_shops(self.days)
        self.result.emit(rows, err)


class FlagsFetchWorker(QObject):
    result = pyqtSignal(object, str)

    def run(self):
        d, err = flags_fetch()
        self.result.emit(d, err)


class FlagsWriteWorker(QObject):
    result = pyqtSignal(object, str)

    def __init__(self, disabled, user):
        super().__init__()
        self.disabled, self.user = list(disabled), user

    def run(self):
        d, err = flags_write(self.disabled, self.user)
        self.result.emit(d, err)


class _CommentThumb(QLabel):
    clicked = pyqtSignal()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)


class _ResizeWatcher(QObject):
    """Следит за изменением размера виджета и вызывает cb(ширина)."""
    def __init__(self, widget, cb):
        super().__init__(widget)
        self._cb = cb
        widget.installEventFilter(self)

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Resize:
            try:
                self._cb(obj.width())
            except Exception as ex:
                logging.warning("Перестройка раскладки: %s", ex)
        return False


class CommandPalette(QDialog):
    """Ctrl+K — одно поле для всего: номер магазина, IP, вкладка или действие.
    provider(query) -> (точные варианты по введённому, общий список команд).
    Общий список фильтруется нечётко: «скн» найдёт «Сканер»."""
    def __init__(self, main, provider, recent):
        super().__init__(main)
        self._provider = provider
        self._recent = list(recent or [])
        self.chosen = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Popup)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setFixedWidth(600)
        self.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #3b82f6;border-radius:10px;}"
            "QLineEdit{background:#161b27;border:1px solid #2d3748;border-radius:8px;color:#f1f5f9;"
            "font-size:16px;padding:8px 12px;}"
            "QListWidget{background:transparent;border:none;outline:none;}"
            "QListWidget::item{border-radius:6px;}"
            "QListWidget::item:selected{background:#1e3a5f;}")
        lay = QVBoxLayout(self); lay.setContentsMargins(10, 10, 10, 8); lay.setSpacing(6)
        self._edit = QLineEdit()
        self._edit.setPlaceholderText("Магазин, IP, вкладка или действие…")
        self._edit.textChanged.connect(self._refill)
        self._edit.installEventFilter(self)
        lay.addWidget(self._edit)
        self._list = QListWidget()
        self._list.itemActivated.connect(lambda it: self._run(it))
        self._list.itemClicked.connect(lambda it: self._run(it))
        lay.addWidget(self._list)
        lay.addWidget(lbl("↑↓  выбрать   ·   Enter  выполнить   ·   Esc  закрыть",
                          "color:#475569;font-size:10px;padding-left:4px;"))
        self._refill("")

    @staticmethod
    def _score(q, text):
        q, t = q.lower().strip(), text.lower()
        if not q:
            return 1
        if t.startswith(q):
            return 100
        i = t.find(q)
        if i >= 0:
            return 90 if t[i - 1] in " :«(-" else 80 - min(i, 40)
        pos = gaps = 0
        for ch in q:                     # нечёткое совпадение: буквы по порядку
            if ch == " ":
                continue
            j = t.find(ch, pos)
            if j < 0:
                return 0
            gaps += j - pos
            pos = j + 1
        return max(1, 40 - gaps)

    def _refill(self, q):
        exact, common = self._provider(q)
        if exact:
            common = []          # введён магазин или IP — показываем только действия с ним
        elif q.strip():
            scored = [(self._score(q, c["title"] + " " + c.get("keys", "")), c) for c in common]
            common = [c for s, c in sorted(scored, key=lambda x: -x[0]) if s > 0]
        else:
            order = {t: i for i, t in enumerate(self._recent)}
            common = sorted(common, key=lambda c: order.get(c.get("id", c["title"]), 999))
        self._list.clear()
        for c in (exact + common)[:40]:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, c)
            w = QWidget()
            hl = QHBoxLayout(w); hl.setContentsMargins(10, 6, 10, 6); hl.setSpacing(10)
            hl.addWidget(lbl(c.get("icon", "•"), "font-size:14px;background:transparent;"))
            hl.addWidget(lbl(c["title"], "color:#e2e8f0;font-size:13px;font-weight:600;background:transparent;"), 1)
            hint = c.get("hint", "")
            if not q.strip() and c.get("id", c["title"]) in self._recent:
                hint = ("недавнее  ·  " + hint) if hint else "недавнее"
            if hint:
                hl.addWidget(lbl(hint, "color:#64748b;font-size:11px;background:transparent;"))
            it.setSizeHint(QSize(560, 36))
            self._list.addItem(it)
            self._list.setItemWidget(it, w)
        if self._list.count():
            self._list.setCurrentRow(0)
        self._list.setFixedHeight(min(9, max(1, self._list.count())) * 38 + 4)
        self.adjustSize()

    def eventFilter(self, obj, e):
        if obj is self._edit and e.type() == e.KeyPress:
            k = e.key()
            if k in (Qt.Key_Down, Qt.Key_Up):
                r = self._list.currentRow() + (1 if k == Qt.Key_Down else -1)
                if 0 <= r < self._list.count():
                    self._list.setCurrentRow(r)
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                it = self._list.currentItem()
                if it is not None:
                    self._run(it)
                return True
            if k == Qt.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, e)

    def _run(self, item):
        self.chosen = item.data(Qt.UserRole)
        self.accept()


class ShopPhotoViewer(QDialog):
    """Просмотр фото из комментария: листание ◀ ▶ (и стрелками), открыть в
    программе по умолчанию, сохранить копию."""
    def __init__(self, parent, shop_num, names, index=0):
        super().__init__(parent)
        self._shop, self._names, self._i = shop_num, list(names), index
        self._pix = None
        self.setWindowTitle("Фото — магазин %s" % shop_num)
        self.resize(960, 720)
        self.setStyleSheet(
            "QDialog{background:#0f1117;}"
            "QPushButton{background:#1e2130;border:1px solid #2d3748;color:#e2e8f0;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;}"
            "QPushButton:disabled{color:#475569;}")
        lay = QVBoxLayout(self); lay.setContentsMargins(10, 10, 10, 10); lay.setSpacing(8)
        self._img = QLabel()
        self._img.setAlignment(Qt.AlignCenter)
        self._img.setMinimumSize(200, 150)
        self._img.setStyleSheet("background:#05070b;border-radius:6px;color:#64748b;")
        lay.addWidget(self._img, 1)
        row = QHBoxLayout(); row.setSpacing(6)
        self._prev = QPushButton("◀"); self._prev.setFixedSize(40, 32); self._prev.clicked.connect(lambda: self._go(-1))
        self._next = QPushButton("▶"); self._next.setFixedSize(40, 32); self._next.clicked.connect(lambda: self._go(1))
        self._cnt = QLabel(""); self._cnt.setStyleSheet("color:#94a3b8;font-size:12px;")
        open_b = QPushButton("📂  Открыть в программе"); open_b.setFixedHeight(32); open_b.clicked.connect(self._open_ext)
        save_b = QPushButton("💾  Сохранить копию"); save_b.setFixedHeight(32); save_b.clicked.connect(self._save_copy)
        close_b = QPushButton("Закрыть"); close_b.setFixedHeight(32); close_b.clicked.connect(self.accept)
        for w in (self._prev, self._next, self._cnt):
            row.addWidget(w)
        row.addStretch(1)
        for w in (open_b, save_b, close_b):
            row.addWidget(w)
        lay.addLayout(row)
        self._load()

    def _path(self):
        return shop_comment_photo_path(self._shop, self._names[self._i])

    def _load(self):
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            img = QImage(self._path())
        finally:
            QApplication.restoreOverrideCursor()
        self._pix = None if img.isNull() else QPixmap.fromImage(img)
        if self._pix is None:
            self._img.setPixmap(QPixmap())
            self._img.setText("⚠️ Не удалось открыть фото (нет доступа к шаре или файл удалён)")
        self._cnt.setText("%d из %d" % (self._i + 1, len(self._names)))
        self._prev.setEnabled(self._i > 0)
        self._next.setEnabled(self._i < len(self._names) - 1)
        self._fit()

    def _fit(self):
        if self._pix is None:
            return
        box = self._img.size()
        if self._pix.width() <= box.width() and self._pix.height() <= box.height():
            self._img.setPixmap(self._pix)         # маленькое фото не растягиваем — будет мыло
        else:
            self._img.setPixmap(self._pix.scaled(box, Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _go(self, d):
        j = self._i + d
        if 0 <= j < len(self._names):
            self._i = j
            self._load()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Left:
            self._go(-1)
        elif e.key() == Qt.Key_Right:
            self._go(1)
        else:
            super().keyPressEvent(e)

    def _open_ext(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self._path()))

    def _save_copy(self):
        import shutil
        dst, _ = QFileDialog.getSaveFileName(self, "Сохранить фото", os.path.join(
            os.path.expanduser("~"), "Desktop", self._names[self._i]), "JPEG (*.jpg)")
        if dst:
            try:
                shutil.copyfile(self._path(), dst)
            except Exception as e:
                QMessageBox.warning(self, "Не сохранено", str(e))

class CommonOtbLoadWorker(QObject):
    result = pyqtSignal(list)
    def run(self):
        self.result.emit(load_common_otbivki())

class CommonOtbSaveWorker(QObject):
    result = pyqtSignal(bool, object)
    def __init__(self, item):
        super().__init__()
        self.item = item
    def run(self):
        ok, info = save_common_otbivka(self.item)
        self.result.emit(ok, info)

class CommonOtbDeleteWorker(QObject):
    result = pyqtSignal(bool)
    def __init__(self, item_id):
        super().__init__()
        self.item_id = item_id
    def run(self):
        self.result.emit(delete_common_otbivka(self.item_id))

class CommonOtbBatchShareWorker(QObject):
    """Публикует несколько отбивок в общую библиотеку за один фоновый заход
    (одна отбивка / вся папка / всё сразу)."""
    done = pyqtSignal(int, int)   # (успешно, всего)
    def __init__(self, items):
        super().__init__()
        self.items = items
    def run(self):
        ok_count = 0
        for item in self.items:
            ok, _ = save_common_otbivka(item)
            if ok:
                ok_count += 1
        self.done.emit(ok_count, len(self.items))

class AdminLogSyncWorker(QObject):
    def run(self):
        sync_logs_to_share()

class AdminLogListWorker(QObject):
    result = pyqtSignal(dict)
    def run(self):
        self.result.emit(list_admin_log_users())

class AdminCrashSummaryWorker(QObject):
    result = pyqtSignal(list, int, str, int)

    def run(self):
        groups, total, err, noise = load_crash_summary()
        self.result.emit(groups, total, err, noise)

class AdminLogReadWorker(QObject):
    result = pyqtSignal(str)
    def __init__(self, user, kind):
        super().__init__()
        self.user, self.kind = user, kind
    def run(self):
        self.result.emit(read_admin_log(self.user, self.kind))

class AdminStatsWorker(QObject):
    result = pyqtSignal(dict)
    def run(self):
        self.result.emit(compute_admin_stats())

class PresenceBeatWorker(QObject):
    def __init__(self, started_ts):
        super().__init__()
        self.started_ts = started_ts
    def run(self):
        write_presence(self.started_ts)

class PresenceLoadWorker(QObject):
    result = pyqtSignal(list)
    def run(self):
        self.result.emit([d for d in load_presence() if d["online"]])

class ModListWorker(QObject):
    result = pyqtSignal(list)
    def run(self):
        self.result.emit(load_moderators())

class ModSaveWorker(QObject):
    result = pyqtSignal(bool, object)
    def __init__(self, mods):
        super().__init__()
        self.mods = mods
    def run(self):
        ok, err = save_moderators(self.mods)
        self.result.emit(ok, err)

class AchvSaveWorker(QObject):
    def __init__(self, user, achv_id):
        super().__init__()
        self.user, self.achv_id = user, achv_id
    def run(self):
        save_unlocked_achievement(self.user, self.achv_id)

class AchvLeaderboardWorker(QObject):
    result = pyqtSignal(dict)
    def run(self):
        self.result.emit(load_achievement_leaderboard())

class AchvMineStatsWorker(QObject):
    """Для процентов «у скольких получено» на странице «Мои достижения» —
    рейтинг всех пользователей + текущий размер команды за один заход."""
    result = pyqtSignal(dict, int)
    def run(self):
        self.result.emit(load_achievement_leaderboard(), load_achv_team_size())

class AchvTeamSizeSaveWorker(QObject):
    result = pyqtSignal(bool, object)
    def __init__(self, n):
        super().__init__()
        self.n = n
    def run(self):
        ok, err = save_achv_team_size(self.n)
        self.result.emit(ok, err)

class _SimpleWorkerThread(_SafeThread):
    """Общая тонкая обёртка QThread для воркеров комментариев — тот же
    паттерн, что ShopCardThread, просто без привязки к конкретному классу."""
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        self.worker.run()

# ── SQL Worker ───────────────────────────────────────────────────────
class SqlWorker(QObject):
    result = pyqtSignal(list, list)   # (columns, rows)
    error  = pyqtSignal(str)

    def __init__(self, sql, server="CL01SQL"):
        super().__init__()
        self.sql    = sql
        self.server = server

    def run(self):
        try:
            import pyodbc
            conn_str = (
                "DRIVER={ODBC Driver 17 for SQL Server};"
                "SERVER=%s;"
                "Trusted_Connection=yes;"
                "TrustServerCertificate=yes;"
            ) % self.server
            conn = pyodbc.connect(conn_str, timeout=15)
            cursor = conn.cursor()
            cursor.execute(self.sql)
            # Проходим по всем result sets — берём первый с данными
            columns, rows = [], []
            while True:
                if cursor.description:
                    cols = [desc[0] for desc in cursor.description]
                    data = [list(r) for r in cursor.fetchall()]
                    if data and not columns:  # берём первый непустой ResultSet
                        columns, rows = cols, data
                try:
                    if not cursor.nextset():
                        break
                except Exception:
                    break
            conn.close()
            self.result.emit(columns, rows)
        except ImportError:
            self.error.emit("pyodbc не установлен. Выполни: pip install pyodbc")
        except Exception as e:
            self.error.emit(str(e))

class SqlThread(_SafeThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        try: self.worker.run()
        except Exception as e: self.worker.error.emit(str(e))

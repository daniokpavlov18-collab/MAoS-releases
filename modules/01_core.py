# -*- coding: utf-8 -*-
# MAoS · модуль «core» — импорты, константы, конфиг, общие функции.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

# -*- coding: utf-8 -*-
import sys, subprocess, json, os, socket, logging, traceback, struct, hashlib, shutil
import concurrent.futures
import urllib.request
import urllib3
import csv
import ctypes
import ssl
import threading
import random
import theme as _theme
from theme import ThemeEngine, DEFAULT_CFG
import re, time

# ── Фикс краша "Windows fatal exception: access violation" ─────────────
# Известный баг CPython на Windows: ssl._load_windows_store_certs (чтение
# системного хранилища сертификатов) не потокобезопасен и может крашить
# процесс, если несколько потоков ОДНОВРЕМЕННО создают свой SSLContext
# (а у нас это делает почти каждый воркер — пинг, сканер, регистраторы,
# обновление, ИИ...). Особенно вероятно, если в этот момент ещё и сборщик
# мусора решил пройтись. Фикс: строим ОДИН общий контекст один раз, на
# главном потоке, до старта фоновых потоков — и дальше всегда отдаём этот
# же готовый объект вместо повторного чтения хранилища сертификатов.
_ssl_ctx_lock = threading.Lock()
_ssl_shared_ctx = {"ctx": None}
_ssl_orig_create_default_context = ssl.create_default_context

def _ssl_cached_context(*args, **kwargs):
    if _ssl_shared_ctx["ctx"] is None:
        with _ssl_ctx_lock:
            if _ssl_shared_ctx["ctx"] is None:
                _ssl_shared_ctx["ctx"] = _ssl_orig_create_default_context()
    return _ssl_shared_ctx["ctx"]

ssl.create_default_context = _ssl_cached_context
ssl._create_default_https_context = _ssl_cached_context  # используется http.client/urllib при context=None
_ssl_cached_context()  # прогреваем сразу на главном потоке, до старта воркеров

# ── Фикс краша "Windows fatal exception: access violation" (общий случай) ─
# Оба пойманных краша (в ssl._load_windows_store_certs и в email.feedparser
# при разборе HTTP-заголовков) произошли РОВНО в момент, когда сработал
# циклический сборщик мусора Python ("Garbage-collecting" в трейсе прямо
# перед падением) — а другой поток в этот же момент работал с C-расширением
# (сокеты/парсинг). Это известная категория багов на Windows: сборка мусора,
# запущенная посреди работы другого потока с таким расширением, может
# привести к access violation. У нас много параллельных сетевых потоков
# (пинг, регистраторы, обновление, ИИ, PBX...), так что совпадение по
# времени — вопрос лишь количества запущенных воркеров.
#
# Отключаем циклический GC полностью — обычный подсчёт ссылок (refcounting)
# продолжает работать и освобождает подавляющее большинство объектов сам;
# циклический сборщик нужен только для ссылочных циклов, которые в этом
# приложении не являются проблемой на масштабе одной рабочей сессии.
import gc
gc.disable()

from datetime import datetime, timedelta
import getpass
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QLineEdit, QFrame, QTabWidget,
    QScrollArea, QSizePolicy, QTextEdit, QRadioButton, QTreeWidget, QTreeWidgetItem, QDateEdit, QTextBrowser, QPlainTextEdit,
    QHeaderView, QMenu, QAction, QStackedWidget, QSlider, QColorDialog,
    QCheckBox,
    QFileDialog, QFontComboBox, QSpinBox,
    QMessageBox, QInputDialog, QDialog, QComboBox,
    QShortcut, QListWidget, QListWidgetItem,
    QTableWidget, QTableWidgetItem, QProgressBar, QDateTimeEdit, QSystemTrayIcon, QTabBar,
    QFileIconProvider, QGridLayout, QAbstractButton, QAbstractItemView, QGraphicsOpacityEffect, QLayout
)
from PyQt5.QtCore import Qt, QThread, pyqtSignal, pyqtSlot, QObject, QUrl, QTimer, QPropertyAnimation, QEasingCurve, QMimeData, QDateTime, QSize, QFileInfo, QRectF, QRect, QEvent, QDate, QEventLoop, QPoint, QParallelAnimationGroup, QVariantAnimation
from PyQt5.QtGui import (
    QColor, QDesktopServices, QCursor, QIcon, QFont,
    QPainter, QKeySequence, QTextDocument, QBrush, QPixmap, QImage, QFontMetrics, QPainterPath, QPen, QTransform, QMovie, QRegion
)
# Темы: QColor("#...") в коде интерфейса берёт цвет из текущей темы
# (theme.ThemedColor). Игры рисуются своими цветами — у них RawQColor.
RawQColor = QColor
QColor = _theme.ThemedColor
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp|timeout;5000000")

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# В frozen (exe) окружении __file__ указывает внутрь _internal,
# а иконка лежит рядом с exe — используем sys.executable
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_FILE  = os.path.join(BASE_DIR, "shop_monitor.log")
# Ищем иконку рядом с exe и в _internal (PyInstaller --onedir)
def _find_icon():
    candidates = [
        os.path.join(BASE_DIR, "icon.ico"),
        os.path.join(BASE_DIR, "_internal", "icon.ico"),
    ]
    if getattr(sys, "frozen", False):
        candidates.insert(0, os.path.join(os.path.dirname(sys.executable), "icon.ico"))
        candidates.insert(1, os.path.join(os.path.dirname(sys.executable), "_internal", "icon.ico"))
    return next((p for p in candidates if os.path.exists(p)), candidates[0])
ICON_FILE = _find_icon()
logging.basicConfig(
    filename=LOG_FILE, level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s", encoding="utf-8"
)

# ── Отдельный лог падений ───────────────────────────────────────────────
# faulthandler ловит то, что вообще не доходит до Python-исключений:
# access violation, segfault, фатальные ошибки в самом Qt/C++ — то, из-за
# чего процесс просто пропадает без единой строчки в обычном логе.
CRASH_LOG_FILE = os.path.join(BASE_DIR, "crash.log")
import faulthandler
try:                                    # не даём crash.log расти бесконечно
    if os.path.getsize(CRASH_LOG_FILE) > 2 * 1024 * 1024:
        with open(CRASH_LOG_FILE, "rb") as _f:
            _f.seek(-512 * 1024, os.SEEK_END)
            _tail = _f.read()
        with open(CRASH_LOG_FILE, "wb") as _f:
            _f.write(b"... (crash.log was trimmed) ...\n" + _tail[_tail.find(b"\n") + 1:])
except Exception:
    pass
_faulthandler_fp = open(CRASH_LOG_FILE, "a", encoding="utf-8", buffering=1)
faulthandler.enable(file=_faulthandler_fp, all_threads=True)

# Окна «Открыть/Сохранить» Windows, os.startfile и открытие ссылок работают через
# COM проводника. Внутри него постоянно бросаются и сами же перехватываются
# служебные исключения (RPC_E_WRONG_THREAD = 0x8001010e и т. п.). Программа при
# этом НЕ падает, но faulthandler на Windows видит и перехваченные исключения и
# пишет их в crash.log как «fatal exception». На время таких вызовов запись
# ставится на паузу, чтобы в crash.log оставались только настоящие падения.
import contextlib
_fh_pause_depth = 0


@contextlib.contextmanager
def _faulthandler_paused():
    global _fh_pause_depth
    _fh_pause_depth += 1
    if _fh_pause_depth == 1 and faulthandler.is_enabled():
        faulthandler.disable()
    try:
        yield
    finally:
        _fh_pause_depth -= 1
        if _fh_pause_depth == 0 and not faulthandler.is_enabled():
            faulthandler.enable(file=_faulthandler_fp, all_threads=True)


def _quiet_shell(fn):
    def wrapper(*a, **k):
        with _faulthandler_paused():
            return fn(*a, **k)
    wrapper.__wrapped__ = fn
    return wrapper


if hasattr(os, "startfile"):
    os.startfile = _quiet_shell(os.startfile)

logging.info("=" * 70)
logging.info("MAoS старт — PID=%s, Python=%s, платформа=%s",
              os.getpid(), sys.version.split()[0], sys.platform)

ALLOWED       = ["директор", "администратор"]
REQUIRED      = ["ID_STORE", "MOB_TEL", "NAME_DOLG", "DT_QUIT", "NAME", "FAMILY"]
REQUIRED_OPT  = ["PODR_IS", "REG_IS", "EMAIL"]  # опциональные — используем если есть
STAFF_FILE    = "Z:\\ИТ\\sh\\Sotr\\sotr_wt.csv"
# Магазины, номер которых начинается на указанную цифру, берут сотрудников из
# отдельного файла (столбцы те же). Из такого файла берутся и строки без
# магазина (директора подразделений и т. п.), иначе их не найти по PODR_IS.
# Новую страну/сеть добавлять сюда же: (начало номера, файл, подпись для лога).
STAFF_REGION_FILES = [
    ("4", "Z:\\ИТ\\sh\\Sotr\\kz_sotr_wt.csv", "Казахстан"),
    ("5", "Z:\\ИТ\\sh\\Sotr\\by_sotr_wt.csv", "Беларусь"),
]
CONFIG_FILE    = os.path.join(os.path.expanduser("~"), ".shop_monitor_config.json")
OTBIVKI_FILE   = os.path.join(BASE_DIR, "otbivki.json")
SQL_USER_TEMPLATES_FILE = os.path.join(BASE_DIR, "sql_user_templates.json")
NO_WINDOW     = subprocess.CREATE_NO_WINDOW
ADMIN_BASE    = "https://i.api.kari.com"

# ── Автообновление ────────────────────────────────────────────────────
APP_VERSION = "5.4.0"                                          # ← текущая версия, меняй при каждом релизе
for _name in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory",
              "getOpenFileUrl", "getOpenFileUrls", "getSaveFileUrl", "getExistingDirectoryUrl"):
    if hasattr(QFileDialog, _name):
        setattr(QFileDialog, _name, staticmethod(_quiet_shell(getattr(QFileDialog, _name))))
QDesktopServices.openUrl = staticmethod(_quiet_shell(QDesktopServices.openUrl))

# Метка запуска в crash.log: по ней сводка вылетов в админке понимает, в какой
# версии и в какой сессии случилось падение (faulthandler сам версию не пишет).
try:
    import getpass as _gp
    _faulthandler_fp.write("\n=== MAoS %s | старт %s | %s@%s ===\n" % (
        APP_VERSION, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), _gp.getuser(), socket.gethostname()))
except Exception:
    pass
UPDATE_EXE_NAME     = "MAoS.exe"
UPDATE_INTERNAL_DIR = "_internal"
UPDATE_DIR          = r"\\RU-EKT-B1-PWS96\MAoS_updates"
UPDATE_VERSION_FILE = os.path.join(UPDATE_DIR, "version.json")
GH_REPO             = "daniokpavlov18-collab/MAoS-releases"
GH_VERSION_URL      = "https://raw.githubusercontent.com/%s/main/version.json" % GH_REPO
GH_DOWNLOAD_URL     = "https://github.com/%s/releases/latest/download/%s" % (GH_REPO, UPDATE_EXE_NAME)
GH_DOWNLOAD_ZIP_URL = "https://github.com/%s/releases/latest/download/MAoS_full.zip" % GH_REPO

# ── Таблица рекордов Тетриса ──────────────────────────────────────────
TETRIS_RECORDS_DIR  = r"\\RU-EKT-B1-PWS96\MAoS_Records"
TETRIS_RECORDS_FILE = r"\\RU-EKT-B1-PWS96\MAoS_Records\tetris_records.json"

# ── Комментарии к магазинам (общие для всех, храним по файлу на магазин) ─
SHOP_COMMENTS_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\ShopComm"

def _shop_comments_path(shop_num):
    return os.path.join(SHOP_COMMENTS_DIR, "%s.jsonl" % shop_num)

def load_shop_comments(shop_num):
    """Читает комментарии магазина с сетевой шары (JSON Lines — по одному
    комментарию на строку). Отсутствие файла/шары — не ошибка, просто
    пустой список, чтобы не ронять карточку магазина."""
    path = _shop_comments_path(shop_num)
    out = []
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        out.append(json.loads(line))
                    except Exception:
                        continue
    except Exception as e:
        logging.warning("Не удалось прочитать комментарии магазина %s: %s", shop_num, e)
    out.sort(key=lambda c: c.get("ts", ""), reverse=True)
    return out

# Фото к комментариям лежат рядом: ShopComm\photos\<магазин>\<файл>.jpg, а в
# записи комментария хранятся только имена файлов. Перед сохранением фото
# ужимаются (длинная сторона ≤ 1920 px, JPEG 85%), чтобы шара не распухала.
SHOP_COMMENT_PHOTO_MAX     = 6
SHOP_COMMENT_PHOTO_SIDE    = 1920
SHOP_COMMENT_PHOTO_QUALITY = 85
SHOP_COMMENT_IMAGE_EXTS    = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")

def _shop_photos_dir(shop_num):
    return os.path.join(SHOP_COMMENTS_DIR, "photos", re.sub(r'[\\/:*?"<>|]', "_", str(shop_num)))

def shop_comment_photo_path(shop_num, name):
    return os.path.join(_shop_photos_dir(shop_num), os.path.basename(str(name)))

def _save_comment_photo(shop_num, author, img, idx):
    """Сохраняет QImage на шару как JPEG и возвращает имя файла. QImage и QPainter
    по QImage можно использовать в фоновом потоке (в отличие от QPixmap)."""
    if img is None or img.isNull():
        raise ValueError("пустое изображение")
    if max(img.width(), img.height()) > SHOP_COMMENT_PHOTO_SIDE:
        img = img.scaled(SHOP_COMMENT_PHOTO_SIDE, SHOP_COMMENT_PHOTO_SIDE,
                         Qt.KeepAspectRatio, Qt.SmoothTransformation)
    # прозрачность (скриншоты PNG) кладём на белый фон — в JPEG её нет
    flat = QImage(img.size(), QImage.Format_RGB32)
    flat.fill(QColor("#ffffff"))
    p = QPainter(flat)
    p.drawImage(0, 0, img)
    p.end()
    safe_author = re.sub(r"[^\w.-]", "_", str(author))[:24]
    name = "%s_%s_%d_%04x.jpg" % (datetime.now().strftime("%Y%m%d_%H%M%S"), safe_author,
                                   idx, random.getrandbits(16))
    path = shop_comment_photo_path(shop_num, name)
    tmp = path + ".part"
    if not flat.save(tmp, "JPG", SHOP_COMMENT_PHOTO_QUALITY):
        raise IOError("не удалось записать файл")
    os.replace(tmp, path)
    return name

def add_shop_comment(shop_num, author, text, images=None):
    """Дописывает новый комментарий в конец файла магазина (append —
    не перезаписывает весь файл, минимизирует риск конфликта при почти
    одновременной записи с другого ПК). images — список QImage (можно пустой);
    комментарий может состоять только из фото."""
    text = (text or "").strip()
    images = [im for im in (images or []) if im is not None and not im.isNull()][:SHOP_COMMENT_PHOTO_MAX]
    if not text and not images:
        return False, "Пустой комментарий"
    try:
        os.makedirs(SHOP_COMMENTS_DIR, exist_ok=True)
    except Exception as e:
        return False, "Папка с комментариями недоступна: %s" % e
    names = []

    def _cleanup():
        for n in names:
            try:
                os.remove(shop_comment_photo_path(shop_num, n))
            except Exception:
                pass
    if images:
        try:
            os.makedirs(_shop_photos_dir(shop_num), exist_ok=True)
        except Exception as e:
            return False, "Папка для фото недоступна: %s" % e
        for i, img in enumerate(images):
            try:
                names.append(_save_comment_photo(shop_num, author, img, i))
            except Exception as e:
                _cleanup()
                return False, "Не удалось сохранить фото: %s" % e
    entry = {
        "author": author,
        "text": text,
        "ts": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
    }
    if names:
        entry["photos"] = names
    path = _shop_comments_path(shop_num)
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return True, entry
    except Exception as e:
        _cleanup()     # комментарий не записался — фото без него не нужны
        return False, "Не удалось сохранить комментарий: %s" % e

# ── Диагностика магазина ─────────────────────────────────────────────
_IPV4_RE = re.compile(r"\b(\d{1,3}(?:\.\d{1,3}){3})\b")
DIAG_ROUTER_PORTS = [(80, "веб"), (443, "веб HTTPS"), (8291, "Winbox"), (22, "SSH")]


def diag_ping(ip, count=4):
    """-> (получено, отправлено, средняя задержка мс или None). Разбирает вывод
    Windows-ping на русском и английском."""
    try:
        r = subprocess.run(["ping", "-n", str(count), "-w", "1000", ip], capture_output=True,
                           timeout=count * 2 + 5, creationflags=NO_WINDOW)
        raw = r.stdout or b""
        text = raw.decode("cp866", errors="ignore") + "\n" + raw.decode("utf-8", errors="ignore")
    except Exception:
        return 0, count, None
    m = re.search(r"(?:получено|Received)\s*=\s*(\d+)", text, re.I)
    a = re.search(r"(?:Среднее|Average)\s*=\s*(\d+)", text, re.I)
    return (int(m.group(1)) if m else 0), count, (int(a.group(1)) if a else None)


def diag_port(ip, port, timeout=1.5):
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except Exception:
        return False


def diag_targets(d):
    """Список (подпись, IP) из данных карточки."""
    out = []
    def add(name, value):
        m = _IPV4_RE.search(str(value or ""))
        if m and all(n[1] != m.group(1) for n in out):
            out.append((name, m.group(1)))
    add("Внутренний IP (роутер)", d.get("int_ip"))
    add("Внешний IP", d.get("ext_ip"))
    for dev in d.get("devices") or []:
        add("%s — терминал" % dev.get("kassa", "касса"), dev.get("terminal_ip"))
        add("%s — ККМ" % dev.get("kassa", "касса"), dev.get("kkm_ip"))
    return out


# ── Проблемные магазины (по хронологии и комментариям) ───────────────
def problem_shops(days=7):
    """Собирает по всем магазинам за период: обрывы связи, простой, комментарии,
    открытия карточки. -> (список, отсортированный по «проблемности», ошибка)."""
    since = datetime.now() - timedelta(days=days)
    shops = {}
    def rec(shop):
        return shops.setdefault(shop, {"shop": shop, "downs": 0, "downtime": 0.0, "comments": 0, "views": 0,
                                       "viewers": set(), "last": None, "down_now": False})
    try:
        ev_files = [f for f in os.listdir(SHOP_EVENTS_DIR) if f.endswith(".jsonl")] if os.path.isdir(SHOP_EVENTS_DIR) else []
        cm_files = [f for f in os.listdir(SHOP_COMMENTS_DIR) if f.endswith(".jsonl")] if os.path.isdir(SHOP_COMMENTS_DIR) else []
    except Exception as e:
        return [], str(e)
    for fn in ev_files:
        shop = fn[:-6]
        try:
            with open(os.path.join(SHOP_EVENTS_DIR, fn), "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
        except Exception:
            continue
        open_down = {}
        r = None
        for line in lines:
            try:
                e = json.loads(line)
                ts = datetime.strptime(e["ts"], "%Y-%m-%dT%H:%M:%S")
            except Exception:
                continue
            if ts < since:
                continue
            r = rec(shop)
            t, key = e.get("type"), e.get("text", "")
            if t == "ping_down":
                if key not in open_down:             # повтор от второго наблюдателя не считаем
                    r["downs"] += 1
                    open_down[key] = ts
            elif t == "ping_up" and key in open_down:
                r["downtime"] += (ts - open_down.pop(key)).total_seconds()
            elif t == "view":
                r["views"] += 1
                r["viewers"].add(e.get("user", "?"))
            if r["last"] is None or ts > r["last"]:
                r["last"] = ts
        if r is not None and open_down:
            r["down_now"] = any((datetime.now() - t0).total_seconds() < 3600 for t0 in open_down.values())
    for fn in cm_files:
        shop = fn[:-6]
        try:
            with open(os.path.join(SHOP_COMMENTS_DIR, fn), "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
        except Exception:
            continue
        for line in lines:
            try:
                ts = datetime.strptime(json.loads(line).get("ts", ""), "%Y-%m-%dT%H:%M:%S")
            except Exception:
                continue
            if ts >= since:
                r = rec(shop)
                r["comments"] += 1
                if r["last"] is None or ts > r["last"]:
                    r["last"] = ts
    out = []
    for r in shops.values():
        r["viewers"] = len(r["viewers"])
        r["score"] = r["downs"] * 3 + r["comments"] * 2 + r["viewers"] * 1 + r["downtime"] / 3600.0
        if r["score"] > 0:
            out.append(r)
    out.sort(key=lambda r: (-r["score"], -r["downs"]))
    return out[:200], ""


# ── Аварийные выключатели функций ────────────────────────────────────
# Администратор выключает функцию в админке → файл на шаре → все МАоС
# перечитывают его раз в 2 минуты. Если шара недоступна — действует
# последнее известное состояние (локальный кэш).
FLAGS_FILE  = r"\\RU-EKT-B1-PWS96\MAoS_Records\flags.json"
FLAGS_CACHE = os.path.join(os.path.expanduser("~"), ".maos_flags_cache.json")
FEATURE_FLAGS = [
    ("games",      "🎮", "Все игры",                       "Тетрис, Дурак, АФК Герой, Support Survivors, Скоропечать не запускаются, открытые закрываются"),
    ("afk",        "⚔", "АФК Герой",                       "вместе с ареной и рейтингом"),
    ("survivors",  "🎧", "Support Survivors",              "открытое окно игры закрывается"),
    ("tetris",     "🧱", "Тетрис",                          ""),
    ("durak",      "🃏", "Дурак онлайн",                    ""),
    ("typing",     "⌨", "Скоропечать",                     "тренажёр печати и его таблица рекордов"),
    ("card_ping",  "🟢", "Живые пинги в карточке",          "кружки доступности в карточке не обновляются"),
    ("net_sync",   "🌐", "Копирование сетевых реквизитов", "Excel не копируется на шару (просмотр остаётся)"),
    ("timeline",   "🕓", "Запись хронологии",               "просмотры карточек и обрывы связи не записываются"),
    ("photos",     "📷", "Фото в комментариях",             "нельзя прикрепить фото (просмотр остаётся)"),
    ("dvr_audio",  "🔊", "Звук видеорегистраторов",         "звук выключается и не включается"),
]
FEATURE_TITLES = {k: t for k, _i, t, _d in FEATURE_FLAGS}
_GAME_FLAGS = {"afk", "survivors", "tetris", "durak", "typing"}
_REMOTE_DISABLED = set()


def feature_on(key):
    """Включена ли функция (не выключена ли администратором)."""
    if key in _REMOTE_DISABLED:
        return False
    return not (key in _GAME_FLAGS and "games" in _REMOTE_DISABLED)


def _flags_clean(d):
    keys = {k for k, *_r in FEATURE_FLAGS}
    return {"disabled": sorted(k for k in (d.get("disabled") or []) if k in keys),
            "by": str(d.get("by", "")), "ts": float(d.get("ts", 0) or 0)}


def flags_load_cache():
    try:
        with open(FLAGS_CACHE, "r", encoding="utf-8") as f:
            d = _flags_clean(json.load(f))
        _REMOTE_DISABLED.clear(); _REMOTE_DISABLED.update(d["disabled"])
        return d
    except Exception:
        return None


def flags_fetch():
    """-> (состояние, ошибка). Нет файла на шаре — значит ничего не выключено."""
    try:
        if not os.path.exists(FLAGS_FILE):
            if not os.path.isdir(os.path.dirname(FLAGS_FILE)):
                return None, "нет доступа к общей папке"
            return {"disabled": [], "by": "", "ts": 0.0}, ""
        with open(FLAGS_FILE, "r", encoding="utf-8") as f:
            return _flags_clean(json.load(f)), ""
    except Exception as e:
        return None, str(e)


def flags_save_cache(d):
    try:
        with open(FLAGS_CACHE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception:
        pass


def flags_write(disabled, user):
    d = _flags_clean({"disabled": list(disabled), "by": user, "ts": time.time()})
    try:
        tmp = FLAGS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, FLAGS_FILE)
        flags_save_cache(d)
        return d, ""
    except Exception as e:
        return None, str(e)


flags_load_cache()      # до сети: последнее известное состояние


# ── Хронология магазина: события рядом с комментариями ─────────────────
# ShopComm\events\<магазин>.jsonl, одна строка — одно событие:
#   view       — кто-то открыл карточку (не чаще раза в 30 мин на человека)
#   ping_down  — по кружку карточки пропала связь (подтверждено двумя проверками)
#   ping_up    — связь вернулась
# Если карточка открыта у нескольких человек, одинаковые события схлопываются при чтении.
SHOP_EVENTS_DIR       = os.path.join(SHOP_COMMENTS_DIR, "events")
SHOP_EVENTS_KEEP_DAYS = 120
SHOP_VIEW_LOG_SEC     = 30 * 60

def _shop_events_path(shop_num):
    return os.path.join(SHOP_EVENTS_DIR, re.sub(r'[\\/:*?"<>|]', "_", str(shop_num)) + ".jsonl")

def add_shop_event(shop_num, etype, text, author=None):
    import getpass
    entry = {"ts": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
             "user": author or getpass.getuser(), "type": etype, "text": text}
    try:
        os.makedirs(SHOP_EVENTS_DIR, exist_ok=True)
        with open(_shop_events_path(shop_num), "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return True
    except Exception as e:
        logging.warning("Хронология %s: не удалось записать событие: %s", shop_num, e)
        return False

def load_shop_events(shop_num):
    path = _shop_events_path(shop_num)
    if not os.path.exists(path):
        return []
    cutoff = datetime.now() - timedelta(days=SHOP_EVENTS_KEEP_DAYS)
    out, last_seen = [], {}
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
    except Exception as e:
        logging.warning("Хронология %s: не удалось прочитать: %s", shop_num, e)
        return []
    for line in lines:
        try:
            e = json.loads(line)
            ts = datetime.strptime(e["ts"], "%Y-%m-%dT%H:%M:%S")
        except Exception:
            continue
        if ts < cutoff:
            continue
        if e.get("type") in ("ping_down", "ping_up"):
            # одно и то же событие связи от нескольких наблюдателей — показываем один раз
            key = (e.get("type"), e.get("text"))
            prev = last_seen.get(key)
            if prev is not None and (ts - prev).total_seconds() < 180:
                continue
            last_seen[key] = ts
        e["_dt"] = ts
        out.append(e)
    return out

# ── Сетевые реквизиты магазинов (Excel → копия на шаре) ────────────────
# Исходный Excel НЕ держим открытым: раз в NET_SYNC_CHECK_SEC смотрим только его
# дату/размер (файл при этом не открывается) и, если он изменился, за долю
# секунды копируем на шару. Карточка читает ТОЛЬКО копию на шаре.
# Чтобы все МАоС не копировали одно и то же, на шаре лежит sync.json (что и
# когда скопировано) и короткоживущий sync.lock на время копирования.
NET_SRC_FILE       = r"Z:\IT\shops_settings.xlsx"
NET_SHARE_DIR      = r"\\RU-EKT-B1-PWS96\MAoS_Records\NetData"
NET_SYNC_CHECK_SEC = 30 * 60
NET_LOCK_STALE_SEC = 5 * 60
# колонка в Excel → поле (сравнение без регистра, пробелов и «_»)
NET_COLUMNS = {
    "login": "shop", "nameshop": "name",
    "internetip": "ip", "internetmask": "mask", "internetgateway": "gateway",
    "dns1": "dns1", "dns2": "dns2",
    "routerip": "router_ip", "routermask": "router_mask", "country": "country",
}

NET_SHARE_NAME     = "shops_settings.xlsx"     # имя копии на шаре не зависит от пути исходника

def _net_share_file():
    return os.path.join(NET_SHARE_DIR, NET_SHARE_NAME)

def _xlsx_sheets(path):
    """Минимальное чтение .xlsx стандартными средствами (это zip с XML):
    -> [(имя листа, [строки — списки строковых значений])]. Без openpyxl,
    чтобы сборка не менялась."""
    import zipfile
    import xml.etree.ElementTree as ET
    M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"

    def _text(node):
        # текст ячейки/строки: прямые <t> и <r><t>, без фонетики <rPh>
        parts = []
        for ch in node:
            if ch.tag == M + "t":
                parts.append(ch.text or "")
            elif ch.tag == M + "r":
                parts += [t.text or "" for t in ch.findall(M + "t")]
        return "".join(parts)

    def _col(ref):
        n = 0
        for chx in ref:
            if chx.isalpha():
                n = n * 26 + (ord(chx.upper()) - 64)
            else:
                break
        return n - 1

    out = []
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = [_text(si) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall(M + "si")]
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        targets = {r.get("Id"): r.get("Target", "") for r in rels}
        for sh in wb.find(M + "sheets"):
            t = targets.get(sh.get(R + "id"), "")
            p = t.lstrip("/") if t.startswith("/") else "xl/" + t
            if p not in names:
                continue
            rows = []
            for row in ET.fromstring(z.read(p)).iter(M + "row"):
                vals = {}
                for c in row.findall(M + "c"):
                    typ, ref = c.get("t"), c.get("r", "")
                    v = c.find(M + "v")
                    if typ == "s" and v is not None:
                        val = shared[int(v.text)] if v.text and int(v.text) < len(shared) else ""
                    elif typ == "inlineStr":
                        isn = c.find(M + "is")
                        val = _text(isn) if isn is not None else ""
                    else:
                        val = v.text if v is not None and v.text is not None else ""
                        if re.fullmatch(r"-?\d+\.0+", val):      # 40002.0 → 40002
                            val = val.split(".")[0]
                    idx = _col(ref) if ref else len(vals)
                    vals[idx] = val.strip()
                rows.append([vals.get(i, "") for i in range(max(vals) + 1)] if vals else [])
            out.append((sh.get("name", ""), rows))
    return out

def parse_net_settings(path):
    """-> {номер магазина: [строки-реквизиты]}. Лист и строку заголовка ищем сами:
    первый лист, где в первых 10 строках есть колонки login и internet ip."""
    for _name, rows in _xlsx_sheets(path):
        for hi, header in enumerate(rows[:10]):
            keys = [re.sub(r"[\s_]+", "", h.lower()) for h in header]
            if "login" not in keys or "internetip" not in keys:
                continue
            cols = {NET_COLUMNS[k]: i for i, k in enumerate(keys) if k in NET_COLUMNS}
            data = {}
            for r in rows[hi + 1:]:
                rec = {f: (r[i].strip() if i < len(r) else "") for f, i in cols.items()}
                shop = re.sub(r"\D", "", rec.get("shop", ""))
                if not shop:
                    continue
                shop = str(int(shop))
                data.setdefault(shop, []).append(rec)
            return data
    raise ValueError("в файле не найден лист с колонками login и internet ip")

_NET_CACHE = {"mtime": None, "data": {}}
_NET_CACHE_LOCK = threading.Lock()

def load_net_settings(shop_num):
    """Реквизиты магазина из КОПИИ на шаре (с кэшем по дате файла).
    -> (список записей, дата копии или None, текст ошибки или '')."""
    path = _net_share_file()
    try:
        mtime = os.path.getmtime(path)
    except Exception:
        return [], None, "копии файла на шаре ещё нет"
    with _NET_CACHE_LOCK:
        if _NET_CACHE["mtime"] != mtime:
            try:
                _NET_CACHE["data"] = parse_net_settings(path)
                _NET_CACHE["mtime"] = mtime
            except Exception as e:
                return [], mtime, "не удалось прочитать копию: %s" % e
        data = _NET_CACHE["data"]
    key = re.sub(r"\D", "", str(shop_num))
    return (data.get(str(int(key)), []) if key else []), mtime, ""

def net_sync_from_source(force=False):
    """Копирует исходный Excel на шару, если он изменился. Безопасно вызывать с
    любого ПК и часто: без изменений — только чтение даты файла. -> текст итога."""
    import getpass, shutil
    try:
        st = os.stat(NET_SRC_FILE)          # дата/размер — сам файл не открывается
    except Exception:
        return "нет доступа к исходному файлу"
    state_path = os.path.join(NET_SHARE_DIR, "sync.json")
    share_file = _net_share_file()
    try:
        os.makedirs(NET_SHARE_DIR, exist_ok=True)
        try:
            with open(state_path, "r", encoding="utf-8") as f:
                state = json.load(f)
        except Exception:
            state = {}
        if not force and os.path.exists(share_file) and state.get("src_mtime") == st.st_mtime \
                and state.get("src_size") == st.st_size:
            return "копия актуальна"
        lock = os.path.join(NET_SHARE_DIR, "sync.lock")
        try:
            if time.time() - os.path.getmtime(lock) > NET_LOCK_STALE_SEC:
                os.remove(lock)             # остался от упавшего МАоС
        except Exception:
            pass
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, getpass.getuser().encode("utf-8"))
            os.close(fd)
        except FileExistsError:
            return "копирует другой МАоС"
        try:
            tmp = share_file + ".part"
            shutil.copyfile(NET_SRC_FILE, tmp)     # исходник открыт только на время копирования
            parse_net_settings(tmp)                # недописанный/битый файл не заменит хорошую копию
            os.replace(tmp, share_file)
            state = {"src_mtime": st.st_mtime, "src_size": st.st_size,
                     "copied_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "by": getpass.getuser()}
            with open(state_path, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False)
            logging.info("Сетевые реквизиты: исходный файл скопирован на шару")
            return "скопировано"
        finally:
            try:
                os.remove(lock)
            except Exception:
                pass
            try:
                os.remove(share_file + ".part")
            except Exception:
                pass
    except Exception as e:
        logging.warning("Сетевые реквизиты: синхронизация не удалась: %s", e)
        return "ошибка: %s" % e

# ── Общие отбивки — постоянная общая библиотека на сетевой шаре,
#    редактировать может любой пользователь МАоС. Один файл на отбивку —
#    так конкурентная правка разных отбивок разными людьми не мешает друг
#    другу (в отличие от одного большого общего JSON-файла).
COMMON_OTB_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\CommonOtbivki"

def _common_otb_path(item_id):
    return os.path.join(COMMON_OTB_DIR, "%s.json" % item_id)

def load_common_otbivki():
    """Читает все отбивки общей библиотеки от всех пользователей МАоС."""
    out = []
    try:
        if os.path.isdir(COMMON_OTB_DIR):
            for fn in os.listdir(COMMON_OTB_DIR):
                if not fn.endswith(".json"):
                    continue
                try:
                    with open(os.path.join(COMMON_OTB_DIR, fn), "r", encoding="utf-8") as f:
                        d = json.load(f)
                    out.append(d)
                except Exception:
                    continue
    except Exception as e:
        logging.warning("Не удалось прочитать общие отбивки: %s", e)
    out.sort(key=lambda x: (x.get("category", ""), x.get("title", "")))
    return out

def save_common_otbivka(item):
    """Создаёт или обновляет отбивку в общей библиотеке (item должен
    содержать 'id' — генерируется при создании, сохраняется при правке)."""
    try:
        os.makedirs(COMMON_OTB_DIR, exist_ok=True)
    except Exception as e:
        return False, "Папка недоступна: %s" % e
    path = _common_otb_path(item["id"])
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(item, f, ensure_ascii=False, indent=2)
        try:
            _otb_refresh_bg()          # шаблоны в браузере увидят правку сразу
        except Exception:
            pass
        return True, item
    except Exception as e:
        return False, "Не удалось сохранить: %s" % e

def delete_common_otbivka(item_id):
    path = _common_otb_path(item_id)
    try:
        if os.path.exists(path):
            os.remove(path)
        return True
    except Exception as e:
        logging.warning("Не удалось удалить общую отбивку: %s", e)
        return False

# ── Админ-панель (видна SQL_SOLUTIONS_ADMIN + назначенным модераторам) ──
ADMIN_MODERATORS_FILE = r"\\RU-EKT-B1-PWS96\MAoS_Records\admin_moderators.json"

def load_moderators():
    try:
        with open(ADMIN_MODERATORS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [u.strip().lower() for u in data.get("moderators", []) if u.strip()]
    except Exception:
        return []

def save_moderators(mods):
    try:
        os.makedirs(os.path.dirname(ADMIN_MODERATORS_FILE), exist_ok=True)
        with open(ADMIN_MODERATORS_FILE, "w", encoding="utf-8") as f:
            json.dump({"moderators": sorted(set(mods))}, f, ensure_ascii=False, indent=2)
        return True, None
    except Exception as e:
        return False, str(e)

def is_admin_user():
    import getpass
    user = getpass.getuser().lower()
    if user == SQL_SOLUTIONS_ADMIN.lower():
        return True
    return user in load_moderators()

ADMIN_LOGS_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\AdminLogs"

def sync_logs_to_share():
    """Копирует хвост своих логов (обычный + краши) на общую шару, чтобы
    админ мог посмотреть их у любого пользователя, не подходя к его ПК.
    Вызывается при старте и периодически — обычный локальный troubleshooting
    (LOG_FILE/CRASH_LOG_FILE) при этом никуда не девается, это просто копия."""
    import getpass
    try:
        os.makedirs(ADMIN_LOGS_DIR, exist_ok=True)
        user = getpass.getuser()
        for src, suffix in ((LOG_FILE, "shop_monitor.log"), (CRASH_LOG_FILE, "crash.log")):
            try:
                if not os.path.exists(src):
                    continue
                with open(src, "r", encoding="utf-8", errors="ignore") as f:
                    lines = f.readlines()
                # обычный лог — последние 500 строк; краши — больше: один дамп со всеми
                # потоками занимает 50–150 строк, а для сводки вылетов нужна история
                keep = 4000 if suffix == "crash.log" else 500
                tail = "".join(lines[-keep:])
                dest = os.path.join(ADMIN_LOGS_DIR, "%s__%s" % (user, suffix))
                with open(dest, "w", encoding="utf-8") as f:
                    f.write(tail)
            except Exception as e:
                logging.warning("Не удалось синхронизировать лог %s: %s", suffix, e)
    except Exception as e:
        logging.warning("Не удалось синхронизировать логи на шару: %s", e)

def list_admin_log_users():
    """Возвращает {username: {"shop_monitor.log": mtime_or_None, "crash.log": mtime_or_None}}."""
    users = {}
    try:
        if os.path.isdir(ADMIN_LOGS_DIR):
            for fn in os.listdir(ADMIN_LOGS_DIR):
                if "__" not in fn:
                    continue
                user, _, kind = fn.partition("__")
                path = os.path.join(ADMIN_LOGS_DIR, fn)
                try:
                    mtime = os.path.getmtime(path)
                except Exception:
                    mtime = None
                users.setdefault(user, {})[kind] = mtime
    except Exception as e:
        logging.warning("Не удалось прочитать список логов: %s", e)
    return users

# ── Сводка вылетов: разбор дампов faulthandler ─────────────────────────
_CRASH_START_RE = re.compile(r"^(Windows fatal exception: .+|Fatal Python error: .+)$")
_CRASH_MARK_RE  = re.compile(r"^=== MAoS (\S+) \| старт ([\d\- :]+) \| (.+?) ===$")
_CRASH_THREAD_RE = re.compile(r"^(Current thread|Thread) (0x[0-9a-fA-F]+)")
_CRASH_FRAME_RE = re.compile(r'^\s*File "([^"]+)", line (\d+) in (.+)$')

def _finish_crash(c):
    """Определяет место падения: верхний кадр упавшего («Current») потока; если упал
    поток без Python-кода — верхний кадр главного потока (тот, что кончается <module>)."""
    threads, cur = [], None
    for line in c["lines"]:
        m = _CRASH_THREAD_RE.match(line)
        if m:
            cur = {"current": m.group(1) == "Current thread", "frames": []}
            threads.append(cur)
            continue
        f = _CRASH_FRAME_RE.match(line)
        if f and cur is not None:
            cur["frames"].append((os.path.basename(f.group(1)), int(f.group(2)), f.group(3).strip()))
    crashed = next((t for t in threads if t["current"] and t["frames"]), None)
    where = "упавший поток"
    if crashed is None:
        crashed = next((t for t in threads if t["frames"] and t["frames"][-1][2] == "<module>"), None)
        where = "главный поток (упал поток без Python-кода)"
    if crashed is None:
        place, chain = "не удалось определить", []
    else:
        fn, ln, func = crashed["frames"][0]
        place = "%s:%d  %s" % (fn, ln, func)
        chain = ["%s:%d %s" % fr for fr in crashed["frames"][:4]]
    kind = c["kind"].split(":", 1)[-1].strip() if ":" in c["kind"] else c["kind"]
    return {"kind": kind, "version": c["version"] or "?", "started": c["started"],
            "place": place, "where": where, "chain": chain,
            "text": c["kind"] + "\n" + "\n".join(c["lines"]).strip()}

def parse_crash_log(text):
    """Разбирает crash.log на отдельные падения. -> список dict(kind, version,
    started, place, where, chain, text)."""
    crashes, cur = [], None
    version = started = None
    for raw in text.splitlines():
        line = raw.rstrip()
        m = _CRASH_MARK_RE.match(line.strip())
        if m:
            if cur:
                crashes.append(_finish_crash(cur))
            cur = None
            version, started = m.group(1), m.group(2).strip()
            continue
        if _CRASH_START_RE.match(line.strip()):
            if cur:
                crashes.append(_finish_crash(cur))
            cur = {"kind": line.strip(), "version": version, "started": started, "lines": []}
            continue
        if cur is not None:
            cur["lines"].append(line)
    if cur:
        crashes.append(_finish_crash(cur))
    return crashes

_CRASH_CODE_RE = re.compile(r"code 0x([0-9a-f]{8})", re.I)


def _is_com_noise(text):
    """Код вида 0x8XXXXXXX с ненулевым «источником» (facility) — это HRESULT, то есть
    ошибка COM/RPC (0x8001010e, 0x800401fd, 0x800706ba…). Её бросают и тут же
    перехватывают компоненты Windows — процесс жив. Настоящие аварии — access
    violation, коды 0xC…, а также 0x8000000x (у них facility = 0)."""
    for m in _CRASH_CODE_RE.finditer(text):
        code = int(m.group(1), 16)
        if (code & 0xF0000000) == 0x80000000 and (code >> 16) & 0x7FF:
            return True
    return False


def load_crash_summary():
    """Собирает crash.log всех пользователей с шары и группирует падения по месту.
    Служебные исключения COM (0x8001…, см. _faulthandler_paused) — не падения:
    они считаются отдельно. -> (группы, всего падений, ошибка или '', COM-шум)."""
    groups, total, noise = {}, 0, 0
    try:
        names = [fn for fn in os.listdir(ADMIN_LOGS_DIR) if fn.endswith("__crash.log")] \
            if os.path.isdir(ADMIN_LOGS_DIR) else []
    except Exception as e:
        return [], 0, str(e), 0
    for fn in names:
        user = fn.partition("__")[0]
        path = os.path.join(ADMIN_LOGS_DIR, fn)
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
            mtime = os.path.getmtime(path)
        except Exception:
            continue
        for c in parse_crash_log(text):
            if _is_com_noise(c["kind"]) or _is_com_noise(c["text"]):
                noise += 1                          # перехваченное исключение COM, процесс жив
                continue
            total += 1
            try:
                when = datetime.strptime(c["started"], "%Y-%m-%d %H:%M:%S").timestamp() if c["started"] else mtime
            except Exception:
                when = mtime
            g = groups.setdefault(c["place"], {"place": c["place"], "kind": c["kind"], "where": c["where"],
                                               "chain": c["chain"], "count": 0, "users": {},
                                               "versions": set(), "last": 0.0, "example": "", "example_user": ""})
            g["count"] += 1
            g["users"][user] = g["users"].get(user, 0) + 1
            g["versions"].add(c["version"])
            if when >= g["last"]:
                g["last"], g["example"], g["example_user"] = when, c["text"], user
    out = sorted(groups.values(), key=lambda g: (-g["count"], -g["last"]))
    for g in out:
        g["versions"] = sorted(g["versions"])
    return out, total, "", noise

def read_admin_log(user, kind):
    path = os.path.join(ADMIN_LOGS_DIR, "%s__%s" % (user, kind))
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    except Exception as e:
        return "Не удалось прочитать: %s" % e

# ── Присутствие: кто сейчас в МАоС ──────────────────────────────────────
# Каждый запущенный МАоС раз в PRESENCE_BEAT_SEC пишет на шару маленький файл
# (кто / на каком ПК / какая версия) и удаляет его при нормальном выходе.
# Админка читает эти файлы. «В сети» — если отметка свежее PRESENCE_TTL_SEC
# (запас ~2.5 такта на случай пропущенной записи); после краша файл просто
# «протухает» и человек пропадает из списка сам.
PRESENCE_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\Presence"
PRESENCE_BEAT_SEC = 60
PRESENCE_TTL_SEC = 150

def _presence_path():
    import getpass
    key = "%s@%s" % (getpass.getuser(), socket.gethostname())
    key = re.sub(r'[\\/:*?"<>|]', "_", key)
    return os.path.join(PRESENCE_DIR, key + ".json")

def write_presence(started_ts):
    import getpass
    try:
        os.makedirs(PRESENCE_DIR, exist_ok=True)
        data = {
            "user": getpass.getuser(), "host": socket.gethostname(),
            "version": APP_VERSION, "started": started_ts, "ts": time.time(),
        }
        path = _presence_path()
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp, path)   # атомарно — админка не прочитает полфайла
    except Exception as e:
        logging.warning("Не удалось записать отметку присутствия: %s", e)

def remove_presence():
    try:
        p = _presence_path()
        if os.path.exists(p):
            os.remove(p)
    except Exception:
        pass

def load_presence():
    """Все отметки с шары: [{user, host, version, started, ts, age, online}].
    Сначала те, кто в сети. Отметки старше 7 дней заодно удаляются."""
    out = []
    now = time.time()
    try:
        if os.path.isdir(PRESENCE_DIR):
            for fn in os.listdir(PRESENCE_DIR):
                if not fn.endswith(".json"):
                    continue
                p = os.path.join(PRESENCE_DIR, fn)
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        d = json.load(f)
                    ts = float(d.get("ts", 0))
                except Exception:
                    continue
                age = now - ts
                if age > 7 * 24 * 3600:
                    try:
                        os.remove(p)
                    except Exception:
                        pass
                    continue
                d["age"] = max(0.0, age)
                d["online"] = age < PRESENCE_TTL_SEC
                out.append(d)
    except Exception as e:
        logging.warning("Не удалось прочитать присутствие: %s", e)
    out.sort(key=lambda d: (not d["online"], str(d.get("user", "")).lower()))
    return out

def compute_admin_stats():
    """Сводная статистика по общим данным — отбивки, активные пользователи."""
    otb = load_common_otbivki()
    authors = set(x.get("author", "?") for x in otb)

    # «Сейчас в сети» — по отметкам присутствия (обновляются раз в минуту)
    online = [d for d in load_presence() if d["online"]]
    active_users = len(online)

    return {
        "otb_total": len(otb),
        "otb_categories": len(set(x.get("category", "") for x in otb)),
        "otb_authors": len(authors),
        "active_users": active_users,
        "online": online,
    }

# ── Достижения ────────────────────────────────────────────────────────
# Счётчики — локально (на этом ПК), разблокированные достижения — на
# общей шаре (как рекорды Тетриса/лобби Дурака), чтобы был общий рейтинг.
ACHV_COUNTERS_FILE = os.path.join(os.path.expanduser("~"), ".maos_achv_counters.json")
ACHV_SHARE_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\Achievements"

ACHIEVEMENTS = [
    {"id": "first_ping",    "icon": "📡", "title": "Первый пинг",        "desc": "Запустил пинг в первый раз",
     "check": lambda c: c.get("pings", 0) >= 1},
    {"id": "ping_100",      "icon": "📶", "title": "Пинг-мастер",        "desc": "100 пингов",
     "check": lambda c: c.get("pings", 0) >= 100},
    {"id": "ping_1000",     "icon": "🛰️", "title": "Марафонец связи",     "desc": "1000 пингов",
     "check": lambda c: c.get("pings", 0) >= 1000},
    {"id": "cards_10",      "icon": "🏪", "title": "Знаток магазинов",   "desc": "Открыл 10 карточек магазина",
     "check": lambda c: c.get("cards_opened", 0) >= 10},
    {"id": "cards_100",     "icon": "🏬", "title": "Ветеран поддержки",  "desc": "Открыл 100 карточек магазина",
     "check": lambda c: c.get("cards_opened", 0) >= 100},
    {"id": "otb_share_1",   "icon": "🎁", "title": "Щедрая душа",        "desc": "Поделился первой общей отбивкой",
     "check": lambda c: c.get("otb_shared", 0) >= 1},
    {"id": "otb_share_10",  "icon": "📚", "title": "Библиотекарь",       "desc": "Поделился 10 общими отбивками",
     "check": lambda c: c.get("otb_shared", 0) >= 10},
    {"id": "comment_1",     "icon": "💬", "title": "Не молчу",           "desc": "Оставил первый комментарий к магазину",
     "check": lambda c: c.get("comments_posted", 0) >= 1},
    {"id": "comment_25",    "icon": "🗣️", "title": "Душа компании",      "desc": "Оставил 25 комментариев к магазинам",
     "check": lambda c: c.get("comments_posted", 0) >= 25},
    {"id": "sd_closed_1",   "icon": "🎫", "title": "Первая закрытая",    "desc": "Закрыл заявку в SD, пока MAoS был запущен",
     "check": lambda c: c.get("sd_closed", 0) >= 1},
    {"id": "sd_closed_100", "icon": "🏅", "title": "Сотня заявок",       "desc": "Закрыл 100 заявок в SD",
     "check": lambda c: c.get("sd_closed", 0) >= 100},
    {"id": "night_owl",     "icon": "🌙", "title": "Полуночник",         "desc": "Запустил МАоС после полуночи",
     "check": lambda c: c.get("launched_after_midnight", False)},
    {"id": "early_bird",    "icon": "🐦", "title": "Ранняя пташка",      "desc": "Запустил МАоС до 10 утра",
     "check": lambda c: c.get("launched_before_10am", False)},
    {"id": "scan_1",        "icon": "🔭", "title": "Разведчик",          "desc": "Отсканировал сеть магазина",
     "check": lambda c: c.get("scans", 0) >= 1},
    {"id": "scan_50",       "icon": "🗺️", "title": "Картограф",          "desc": "Отсканировал сеть 50 раз",
     "check": lambda c: c.get("scans", 0) >= 50},
    {"id": "ping_10000",    "icon": "🌌", "title": "Легенда связи",       "desc": "10 000 пингов",
     "check": lambda c: c.get("pings", 0) >= 10000},
    {"id": "cards_500",     "icon": "🏛️", "title": "Легенда поддержки",   "desc": "Открыл 500 карточек магазина",
     "check": lambda c: c.get("cards_opened", 0) >= 500},
    {"id": "otb_share_50",  "icon": "🏛️", "title": "Хранитель знаний",    "desc": "Поделился 50 общими отбивками",
     "check": lambda c: c.get("otb_shared", 0) >= 50},
    {"id": "comment_100",   "icon": "📢", "title": "Голос техподдержки",  "desc": "Оставил 100 комментариев к магазинам",
     "check": lambda c: c.get("comments_posted", 0) >= 100},
    {"id": "weekend_warrior", "icon": "🎮", "title": "Трудоголик",         "desc": "Запустил МАоС в выходной",
     "check": lambda c: c.get("launched_on_weekend", False)},
    {"id": "collector_5",   "icon": "🎯", "title": "Коллекционер",       "desc": "Разблокировал 5 достижений",
     "check": lambda c: c.get("_unlocked_count", 0) >= 5},
    {"id": "collector_15",  "icon": "👑", "title": "Охотник за достижениями", "desc": "Разблокировал 15 достижений",
     "check": lambda c: c.get("_unlocked_count", 0) >= 15},

    # ── ПК (RMS) ─────────────────────────────────────────────────────
    {"id": "pc_1",   "icon": "🖥️", "title": "Первое подключение",     "desc": "Подключился к ПК магазина через RMS",
     "check": lambda c: c.get("pc_connected", 0) >= 1},
    {"id": "pc_25",  "icon": "🖱️", "title": "Мастер удалённого доступа", "desc": "25 подключений к ПК через RMS",
     "check": lambda c: c.get("pc_connected", 0) >= 25},
    {"id": "pc_100", "icon": "💻", "title": "Технический гений",       "desc": "100 подключений к ПК через RMS",
     "check": lambda c: c.get("pc_connected", 0) >= 100},

    # ── SQL ──────────────────────────────────────────────────────────
    {"id": "sql_1",   "icon": "🗄️", "title": "Первый SQL-запрос",      "desc": "Выполнил первый SQL-запрос",
     "check": lambda c: c.get("sql_queries", 0) >= 1},
    {"id": "sql_25",  "icon": "🧮", "title": "SQL-аналитик",           "desc": "25 SQL-запросов",
     "check": lambda c: c.get("sql_queries", 0) >= 25},
    {"id": "sql_100", "icon": "🧠", "title": "Повелитель баз данных",  "desc": "100 SQL-запросов",
     "check": lambda c: c.get("sql_queries", 0) >= 100},

    # ── Видеорегистраторы ────────────────────────────────────────────
    {"id": "dvr_watch_1",  "icon": "📹", "title": "Смотрящий",          "desc": "Подключился к живому видео регистратора",
     "check": lambda c: c.get("dvr_connected", 0) >= 1},
    {"id": "dvr_arch_10",  "icon": "🗃️", "title": "Архивариус",         "desc": "10 поисков в архиве видеорегистратора",
     "check": lambda c: c.get("dvr_archive_searches", 0) >= 10},
    {"id": "dvr_watch_25", "icon": "🎥", "title": "Оператор наблюдения", "desc": "25 подключений к живому видео",
     "check": lambda c: c.get("dvr_connected", 0) >= 25},

    # ── Роутеры ──────────────────────────────────────────────────────
    {"id": "router_1",  "icon": "📡", "title": "Сетевой диагност",     "desc": "Определил тип роутера магазина",
     "check": lambda c: c.get("router_detects", 0) >= 1},
    {"id": "router_25", "icon": "🌐", "title": "Инженер связи",        "desc": "25 определений типа роутера",
     "check": lambda c: c.get("router_detects", 0) >= 25},
    {"id": "router_50", "icon": "🛰️", "title": "Знаток провайдеров",   "desc": "50 определений типа роутера",
     "check": lambda c: c.get("router_detects", 0) >= 50},

    # ── Хоткеи ───────────────────────────────────────────────────────
    {"id": "hotkey_1",  "icon": "⌨️", "title": "Автоматизатор",        "desc": "Создал первый хоткей",
     "check": lambda c: c.get("hotkeys_created", 0) >= 1},
    {"id": "hotkey_5",  "icon": "🎹", "title": "Мастер горячих клавиш", "desc": "Создал 5 хоткеев",
     "check": lambda c: c.get("hotkeys_created", 0) >= 5},
    {"id": "hotkey_10", "icon": "🎛️", "title": "Перфекционист",        "desc": "Создал 10 хоткеев",
     "check": lambda c: c.get("hotkeys_created", 0) >= 10},

    # ── АФК Герой ────────────────────────────────────────────────────
    # Этапы, перерождения и победы — «рекорды»: счётчик хранит максимум
    # (обновляется из окна игры через _achv_set_max), а не сумму.
    {"id": "afk_open",       "icon": "🗡️", "title": "Герой проснулся",    "desc": "Открыл АФК Героя",
     "check": lambda c: c.get("afk_opened", 0) >= 1},
    {"id": "afk_stage_20",   "icon": "🌲", "title": "Лесной житель",      "desc": "Дошёл до 20-го этапа в АФК Герое",
     "check": lambda c: c.get("afk_best_stage", 0) >= 20},
    {"id": "afk_stage_51",   "icon": "🌋", "title": "Огонь и сера",       "desc": "Добрался до вулкана (этап 51)",
     "check": lambda c: c.get("afk_best_stage", 0) >= 51},
    {"id": "afk_stage_71",   "icon": "🕳️", "title": "Взгляд в бездну",    "desc": "Добрался до бездны (этап 71)",
     "check": lambda c: c.get("afk_best_stage", 0) >= 71},
    {"id": "afk_prestige_1", "icon": "✨", "title": "Круговорот душ",     "desc": "Первое перерождение героя",
     "check": lambda c: c.get("afk_prestiges", 0) >= 1},
    {"id": "afk_prestige_10","icon": "♾️", "title": "Вечный странник",    "desc": "10 перерождений героя",
     "check": lambda c: c.get("afk_prestiges", 0) >= 10},
    {"id": "afk_kills_10k",  "icon": "💀", "title": "Гроза монстров",     "desc": "Победил 10 000 врагов",
     "check": lambda c: c.get("afk_kills", 0) >= 10000},
    {"id": "afk_stylist",    "icon": "👗", "title": "Модник",             "desc": "Сменил облик героя (открывает облик «Мрамор»)",
     "check": lambda c: c.get("afk_look_changed", 0) >= 1},
    {"id": "afk_arena_1",    "icon": "🏟️", "title": "Гладиатор",          "desc": "Первая победа на арене",
     "check": lambda c: c.get("afk_arena_wins", 0) >= 1},
    {"id": "afk_arena_25",   "icon": "🏆", "title": "Чемпион арены",      "desc": "25 побед на арене",
     "check": lambda c: c.get("afk_arena_wins", 0) >= 25},

    # ── Support Survivors ────────────────────────────────────────────
    {"id": "surv_year",      "icon": "🦺", "title": "Ветеран аврала",     "desc": "Закрыл «Годовой отчёт» в Support Survivors",
     "check": lambda c: c.get("surv_tier_won", 0) >= 3},
    {"id": "surv_overtime",  "icon": "☕", "title": "Трудоголик",          "desc": "Продержался 15 минут сверхурочных в Support Survivors",
     "check": lambda c: c.get("surv_overtime", 0) >= 900},

    # ── Особые ───────────────────────────────────────────────────────
    {"id": "invoker",       "icon": "🧙", "title": "Инвокер",             "desc": "Прожал все горячие клавиши за 1 секунду",
     "check": lambda c: c.get("invoker_combo", 0) >= 1},
    {"id": "hope_lives",    "icon": "🕯️", "title": "Надежда есть",        "desc": "Пинговал один магазин 6 часов подряд",
     "check": lambda c: c.get("ping_marathon_done", 0) >= 1},
    {"id": "rubik",         "icon": "🧩", "title": "Рубик?",              "desc": "Прочитал логи Cubic",
     "check": lambda c: c.get("cubic_logs_read", 0) >= 1},

    # ── Мышка ────────────────────────────────────────────────────────
    {"id": "pet_friend",    "icon": "🐭", "title": "Мышиный друг",        "desc": "Погладил мышку 50 раз",
     "check": lambda c: c.get("pet_petted", 0) >= 50},
    {"id": "pet_cheese",    "icon": "🧀", "title": "Сыродел",             "desc": "Накормил мышку сыром 10 раз",
     "check": lambda c: c.get("pet_fed", 0) >= 10},
    {"id": "pet_memes",     "icon": "😂", "title": "Мемолог",             "desc": "Посмотрел 25 мемов от мышки",
     "check": lambda c: c.get("pet_memes", 0) >= 25},
    {"id": "pet_player",    "icon": "🎮", "title": "Товарищ по играм",    "desc": "Сыграл с мышкой 10 раз",
     "check": lambda c: c.get("pet_games", 0) >= 10},
    {"id": "pet_catcher",   "icon": "🪤", "title": "Мышелов",             "desc": "Поймал мышку 50 раз",
     "check": lambda c: c.get("pet_caught", 0) >= 50},
]

def _achv_load_local():
    try:
        with open(ACHV_COUNTERS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("counters", {}), set(data.get("unlocked", []))
    except Exception:
        return {}, set()

def _achv_save_local(counters, unlocked):
    try:
        with open(ACHV_COUNTERS_FILE, "w", encoding="utf-8") as f:
            json.dump({"counters": counters, "unlocked": sorted(unlocked)}, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.warning("Не удалось сохранить счётчики достижений: %s", e)

def load_my_unlocked_achievements(user):
    path = os.path.join(ACHV_SHARE_DIR, "%s.json" % user)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f).get("unlocked", {})
    except Exception:
        return {}

def save_unlocked_achievement(user, achv_id):
    try:
        os.makedirs(ACHV_SHARE_DIR, exist_ok=True)
        path = os.path.join(ACHV_SHARE_DIR, "%s.json" % user)
        data = {}
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {"unlocked": {}}
        data.setdefault("unlocked", {})[achv_id] = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return True
    except Exception as e:
        logging.warning("Не удалось сохранить достижение на шару: %s", e)
        return False

def load_achievement_leaderboard():
    """Возвращает {user: {achv_id: дата}} для всех пользователей — для рейтинга."""
    out = {}
    try:
        if os.path.isdir(ACHV_SHARE_DIR):
            for fn in os.listdir(ACHV_SHARE_DIR):
                if not fn.endswith(".json"):
                    continue
                user = fn[:-5]
                try:
                    with open(os.path.join(ACHV_SHARE_DIR, fn), "r", encoding="utf-8") as f:
                        out[user] = json.load(f).get("unlocked", {})
                except Exception:
                    continue
    except Exception as e:
        logging.warning("Не удалось прочитать рейтинг достижений: %s", e)
    return out

# Размер команды — знаменатель для процента «у скольких людей есть эта
# ачивка», настраивается вручную в Админке (посчитать реальное число
# активных пользователей автоматически ненадёжно — не у всех МАоС стоит
# постоянно, поэтому цифра админская, а не автоматическая).
ACHV_TEAM_SIZE_FILE = r"\\RU-EKT-B1-PWS96\MAoS_Records\achv_team_size.json"

def load_achv_team_size():
    try:
        with open(ACHV_TEAM_SIZE_FILE, "r", encoding="utf-8") as f:
            return max(1, int(json.load(f).get("team_size", 24)))
    except Exception:
        return 24

def save_achv_team_size(n):
    try:
        os.makedirs(os.path.dirname(ACHV_TEAM_SIZE_FILE), exist_ok=True)
        with open(ACHV_TEAM_SIZE_FILE, "w", encoding="utf-8") as f:
            json.dump({"team_size": int(n)}, f, ensure_ascii=False)
        return True, None
    except Exception as e:
        return False, str(e)

# ── Часовые пояса городов РФ (смещение от UTC, часов; в России нет ──────
# перевода на летнее/зимнее время с 2014 года, поэтому смещения фиксированы).
# Ключи — названия городов в нижнем регистре, без "г.".
RU_CITY_UTC_OFFSET = {
    # UTC+2 — Калининградское время
    "калининград": 2, "советск": 2, "черняховск": 2, "балтийск": 2,

    # UTC+3 — Московское время (европейская часть России)
    "москва": 3, "санкт-петербург": 3, "спб": 3, "зеленоград": 3,
    "воронеж": 3, "ростов-на-дону": 3, "ростов": 3, "краснодар": 3,
    "сочи": 3, "новороссийск": 3, "анапа": 3, "армавир": 3, "ейск": 3,
    "волгоград": 3, "волжский": 3, "камышин": 3,
    "ярославль": 3, "рыбинск": 3, "тверь": 3, "рязань": 3, "тула": 3,
    "новомосковск": 3, "калуга": 3, "обнинск": 3, "смоленск": 3,
    "брянск": 3, "курск": 3, "белгород": 3, "старый оскол": 3,
    "липецк": 3, "елец": 3, "тамбов": 3, "мичуринск": 3, "орёл": 3,
    "орел": 3, "владимир": 3, "ковров": 3, "муром": 3, "иваново": 3,
    "кострома": 3, "нижний новгород": 3, "дзержинск": 3, "арзамас": 3,
    "саров": 3, "киров": 3, "чебоксары": 3, "новочебоксарск": 3,
    "йошкар-ола": 3, "саранск": 3, "ульяновск": 3, "димитровград": 3,
    "пенза": 3, "саратов": 3, "энгельс": 3, "балаково": 3,
    "астрахань": 3, "элиста": 3, "махачкала": 3, "хасавюрт": 3,
    "грозный": 3, "владикавказ": 3, "нальчик": 3, "черкесск": 3,
    "майкоп": 3, "ставрополь": 3, "пятигорск": 3, "кисловодск": 3,
    "невинномысск": 3, "ессентуки": 3, "магас": 3, "назрань": 3,
    "петрозаводск": 3, "мурманск": 3, "апатиты": 3, "северодвинск": 3,
    "архангельск": 3, "вологда": 3, "череповец": 3, "псков": 3,
    "великий новгород": 3, "новгород": 3, "сыктывкар": 3, "ухта": 3,
    "подольск": 3, "балашиха": 3, "химки": 3, "мытищи": 3, "королёв": 3,
    "королев": 3, "люберцы": 3, "красногорск": 3, "коломна": 3,
    "серпухов": 3, "орехово-зуево": 3, "щёлково": 3, "щелково": 3,
    "домодедово": 3, "жуковский": 3, "сергиев посад": 3, "шахты": 3,
    "таганрог": 3, "батайск": 3, "новочеркасск": 3, "волгодонск": 3,
    "белая калитва": 3, "каменск-шахтинский": 3, "азов": 3,

    # UTC+4 — Самарское время
    "самара": 4, "тольятти": 4, "сызрань": 4, "новокуйбышевск": 4,
    "ижевск": 4, "сарапул": 4, "воткинск": 4, "глазов": 4,

    # UTC+5 — Екатеринбургское время
    "екатеринбург": 5, "нижний тагил": 5, "каменск-уральский": 5,
    "первоуральск": 5, "пермь": 5, "березники": 5, "соликамск": 5,
    "челябинск": 5, "магнитогорск": 5, "златоуст": 5, "миасс": 5,
    "уфа": 5, "стерлитамак": 5, "салават": 5, "нефтекамск": 5,
    "оренбург": 5, "орск": 5, "новотроицк": 5, "бузулук": 5,
    "тюмень": 5, "тобольск": 5, "ишим": 5, "курган": 5, "шадринск": 5,
    "ханты-мансийск": 5, "сургут": 5, "нижневартовск": 5, "нефтеюганск": 5,
    "новый уренгой": 5, "ноябрьск": 5, "салехард": 5,

    # UTC+6 — Омское время
    "омск": 6,

    # UTC+7 — Красноярское время
    "новосибирск": 7, "бердск": 7, "искитим": 7, "красноярск": 7,
    "ачинск": 7, "норильск": 7, "железногорск": 7, "кемерово": 7,
    "новокузнецк": 7, "прокопьевск": 7, "ленинск-кузнецкий": 7,
    "томск": 7, "северск": 7, "барнаул": 7, "бийск": 7, "рубцовск": 7,
    "абакан": 7, "кызыл": 7, "горно-алтайск": 7,

    # UTC+8 — Иркутское время
    "иркутск": 8, "ангарск": 8, "братск": 8, "усть-илимск": 8,
    "улан-удэ": 8,

    # UTC+9 — Якутское время
    "якутск": 9, "нерюнгри": 9, "чита": 9, "благовещенск": 9,
    "свободный": 9,

    # UTC+10 — Владивостокское время
    "владивосток": 10, "уссурийск": 10, "находка": 10, "артём": 10,
    "артем": 10, "хабаровск": 10, "комсомольск-на-амуре": 10,
    "биробиджан": 10,

    # UTC+11 — Сахалинское время
    "южно-сахалинск": 11, "магадан": 11,

    # UTC+12 — Камчатское время
    "петропавловск-камчатский": 12, "анадырь": 12,
}


def get_shop_time(city: str):
    """
    Возвращает (datetime, utc_offset, matched) для указанного города:
    matched=False, если город не найден в справочнике и время взято
    по Москве (UTC+3) как наиболее вероятное значение по умолчанию.
    """
    key = (city or "").strip().lower().replace("ё", "е")
    key = key.replace("г. ", "").replace("г.", "").strip()
    key = key.rstrip(",").strip()
    offset = RU_CITY_UTC_OFFSET.get(key)
    matched = offset is not None
    if offset is None:
        offset = 3   # по умолчанию — Москва
    now = datetime.utcnow() + timedelta(hours=offset)
    return now, offset, matched


# ── Хоткеи (глобальные горячие клавиши в духе AutoHotkey) ───────────────
HOTKEYS_FILE = os.path.join(BASE_DIR, "hotkeys.json")

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 0x0001, 0x0002, 0x0004, 0x0008
WM_HOTKEY = 0x0312
_HK_CHORD_ID = 0xF00D          # зарезервированный id для временной регистрации 2-го сочетания цепочки
_HK_CHORD_TIMEOUT_MS = 2500     # сколько ждём второе сочетание после первого

# Человекочитаемое имя клавиши → VK-код (для шага "Клавиша" в редакторе).
VK_CODES = {}
VK_CODES.update({chr(c): c for c in range(0x41, 0x5B)})              # A-Z
VK_CODES.update({str(d): 0x30 + d for d in range(10)})               # 0-9
VK_CODES.update({"num%d" % d: 0x60 + d for d in range(10)})          # Num0-Num9
VK_CODES.update({"f%d" % n: 0x70 + n - 1 for n in range(1, 13)})     # F1-F12
VK_CODES.update({
    "tab": 0x09, "enter": 0x0D, "esc": 0x1B, "escape": 0x1B,
    "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E,
    "insert": 0x2D, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22,
    "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
    "numadd": 0x6B, "numsub": 0x6D, "nummul": 0x6A, "numdiv": 0x6F,
})

# Qt.Key_* → (VK-код, отображаемое имя) для клавиш без прямого совпадения кодов
_QT_SPECIAL_VK = {
    Qt.Key_Tab: (0x09, "Tab"), Qt.Key_Backtab: (0x09, "Tab"),
    Qt.Key_Return: (0x0D, "Enter"), Qt.Key_Enter: (0x0D, "Enter"),
    Qt.Key_Escape: (0x1B, "Esc"), Qt.Key_Space: (0x20, "Space"),
    Qt.Key_Backspace: (0x08, "Backspace"), Qt.Key_Delete: (0x2E, "Delete"),
    Qt.Key_Insert: (0x2D, "Insert"), Qt.Key_Home: (0x24, "Home"),
    Qt.Key_End: (0x23, "End"), Qt.Key_PageUp: (0x21, "PageUp"),
    Qt.Key_PageDown: (0x22, "PageDown"),
    Qt.Key_Up: (0x26, "↑"), Qt.Key_Down: (0x28, "↓"),
    Qt.Key_Left: (0x25, "←"), Qt.Key_Right: (0x27, "→"),
}
for _n in range(1, 13):
    _QT_SPECIAL_VK[getattr(Qt, "Key_F%d" % _n)] = (0x70 + _n - 1, "F%d" % _n)


def _qt_key_to_vk(key, mods):
    """Переводит нажатую в Qt-диалоге клавишу в (VK-код, отображаемое имя)."""
    # Нумпад: Qt отдаёт тот же Key_0..Key_9, отличие — флаг KeypadModifier
    if (mods & Qt.KeypadModifier) and Qt.Key_0 <= key <= Qt.Key_9:
        d = key - Qt.Key_0
        return 0x60 + d, "Num%d" % d
    if Qt.Key_A <= key <= Qt.Key_Z:
        return key, chr(key)
    if Qt.Key_0 <= key <= Qt.Key_9:
        return key, chr(key)
    if key in _QT_SPECIAL_VK:
        return _QT_SPECIAL_VK[key]
    return None, None


# ── Имитация ввода с клавиатуры через SendInput (полный Unicode, работает
# в любом активном окне — как в AutoHotkey) ─────────────────────────────
class _KeyBdInput(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

class _HardwareInput(ctypes.Structure):
    _fields_ = [("uMsg", ctypes.c_ulong), ("wParamL", ctypes.c_short), ("wParamH", ctypes.c_ushort)]

class _MouseInput(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long), ("mouseData", ctypes.c_ulong),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]

class _InputUnion(ctypes.Union):
    _fields_ = [("ki", _KeyBdInput), ("mi", _MouseInput), ("hi", _HardwareInput)]

class _InputStruct(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("ii", _InputUnion)]

_INPUT_KEYBOARD    = 1
_KEYEVENTF_UNICODE = 0x0004
_KEYEVENTF_KEYUP   = 0x0002


def _send_raw_input(inp):
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(inp))


def _send_unicode_char(ch):
    extra = ctypes.c_ulong(0)
    down = _InputStruct(_INPUT_KEYBOARD, _InputUnion(
        ki=_KeyBdInput(0, ord(ch), _KEYEVENTF_UNICODE, 0, ctypes.pointer(extra))))
    up = _InputStruct(_INPUT_KEYBOARD, _InputUnion(
        ki=_KeyBdInput(0, ord(ch), _KEYEVENTF_UNICODE | _KEYEVENTF_KEYUP, 0, ctypes.pointer(extra))))
    _send_raw_input(down)
    _send_raw_input(up)


def _send_vk_press(vk):
    extra = ctypes.c_ulong(0)
    down = _InputStruct(_INPUT_KEYBOARD, _InputUnion(ki=_KeyBdInput(vk, 0, 0, 0, ctypes.pointer(extra))))
    up = _InputStruct(_INPUT_KEYBOARD, _InputUnion(
        ki=_KeyBdInput(vk, 0, _KEYEVENTF_KEYUP, 0, ctypes.pointer(extra))))
    _send_raw_input(down)
    _send_raw_input(up)


def _send_vk_up(vk):
    """Отправляет только KEYUP — используется, чтобы принудительно 'отпустить'
    модификатор на уровне ОС, даже если физически клавиша ещё зажата."""
    extra = ctypes.c_ulong(0)
    up = _InputStruct(_INPUT_KEYBOARD, _InputUnion(
        ki=_KeyBdInput(vk, 0, _KEYEVENTF_KEYUP, 0, ctypes.pointer(extra))))
    _send_raw_input(up)


# VK-коды всех вариантов Ctrl/Alt/Shift/Win (общие + левый/правый)
_MODIFIER_VKS = (0x10, 0x11, 0x12, 0x5B, 0x5C,             # Shift, Ctrl, Alt, LWin, RWin
                 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5)        # L/RShift, L/RCtrl, L/RAlt


def _release_stuck_modifiers():
    """Хоткей срабатывает пока модификаторы (Ctrl/Alt/...) ещё физически
    зажаты пользователем — если сразу начать печатать текст, ОС считает
    его нажатым вместе с Ctrl/Alt, и вместо текста прожимаются сочетания
    клавиш. Явно 'отпускаем' их перед началом ввода (как делает AHK)."""
    for vk in _MODIFIER_VKS:
        try:
            _send_vk_up(vk)
        except Exception:
            pass


def _send_text_ahk(text):
    """Печатает текст в текущее активное окно (с поддержкой кириллицы)."""
    import time as _time
    for ch in text:
        if ch == "\n":
            _send_vk_press(0x0D)
        else:
            _send_unicode_char(ch)
        _time.sleep(0.008)


def load_hotkeys():
    try:
        with open(HOTKEYS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def save_hotkeys(data):
    try:
        with open(HOTKEYS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logging.warning("save_hotkeys: %s", e)

SQL_SOLUTIONS_FILE  = r"\\RU-EKT-B1-PWS96\MAoS_Records\sql_solutions.json"
# Локальный путь как fallback если шара недоступна
SQL_SOLUTIONS_LOCAL = os.path.join(BASE_DIR, "MAoS_Records", "sql_solutions.json")


def _tetris_sign(name, score, level, date):
    import hmac, hashlib
    secret = b"MAoS_tetris_2024_secret_key"
    msg = ("%s|%d|%d|%s" % (name, int(score), int(level), date)).encode("utf-8")
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def _tetris_verify(rec):
    import hmac as _hmac
    try:
        expected = _tetris_sign(
            rec.get("name",""), rec.get("score",0),
            rec.get("level",0), rec.get("date","")
        )
        return _hmac.compare_digest(expected, rec.get("sig",""))
    except Exception:
        return False


def _tetris_load_records():
    try:
        if not os.path.exists(TETRIS_RECORDS_FILE):
            return []
        with open(TETRIS_RECORDS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        verified = []
        for rec in data:
            if _tetris_verify(rec):
                verified.append(rec)
            else:
                logging.warning("tetris: запись отброшена (неверная подпись): %s", rec)
        return sorted(verified, key=lambda x: x.get("score", 0), reverse=True)
    except Exception as e:
        logging.warning("tetris_load_records: %s", e)
        return []


def _tetris_save_record(name, score, level):
    try:
        if not os.path.exists(TETRIS_RECORDS_DIR):
            raise OSError("Папка недоступна: %s" % TETRIS_RECORDS_DIR)
        records = _tetris_load_records()
        date = datetime.now().strftime("%d.%m.%Y")
        new_rec = {
            "name":  name.strip()[:20],
            "score": int(score),
            "level": int(level),
            "date":  date,
        }
        new_rec["sig"] = _tetris_sign(new_rec["name"], new_rec["score"], new_rec["level"], date)
        existing = next((r for r in records if r.get("name") == new_rec["name"]), None)
        if existing:
            if new_rec["score"] > existing.get("score", 0):
                records = [r for r in records if r.get("name") != new_rec["name"]]
                records.append(new_rec)
        else:
            records.append(new_rec)
        records = sorted(records, key=lambda x: x.get("score", 0), reverse=True)
        records = records[:TETRIS_TOP_N]
        tmp_file = TETRIS_RECORDS_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        if os.path.exists(TETRIS_RECORDS_FILE):
            os.remove(TETRIS_RECORDS_FILE)
        os.rename(tmp_file, TETRIS_RECORDS_FILE)
        logging.info("tetris_save_record: OK name=%s score=%d", name, score)
        return records
    except Exception as e:
        logging.error("tetris_save_record FAILED: %s", e)
        return []


SQL_SOLUTIONS_ADMIN = "d.pavlov"   # единственный пользователь с правом редактирования
TETRIS_TOP_N        = 10   # сколько рекордов хранить

# ── Общие стили (переиспользуемые) ────────────────────────────────────
_SS_DARK_INPUT = (
    "background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
    "color:#e2e8f0;font-size:12px;padding:0 8px;"
)
_SS_DARK_INPUT_FOCUS = _SS_DARK_INPUT.replace(
    "border:1px solid #2d3748", "border:1px solid #3b82f6"
)
_SS_DARK_PANEL = (
    "background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
    "color:#cbd5e1;font-size:12px;font-weight:600;padding:0 12px;"
)
_SS_DARK_BTN = (
    "QPushButton{%s}"
    "QPushButton:hover{background:#2d3748;color:#fff;}"
) % _SS_DARK_PANEL
_SS_DISABLED = "color:#475569;background:#1e2130;border-color:#2d3748;"


# Статусы задачи (TaskStatus): код → (подпись, цвет)
DEV_TG = "Xyroni"            # Telegram разработчика (без @)

# ── Шаблоны писем (карточка → «✉ Письмо», Ctrl+K → «письмо») ───────────────
# Поле: key — имя для подстановки в тему ({key}); label — подпись в таблице; kind — text / multiline /
# choice / fixed; value — значение по умолчанию (можно с подстановками из карточки, см. mail_context);
# options — варианты для choice/истории; append — текст, добавляемый к введённому; required — обязательно;
# red — подпись красным; align — "right" для значения справа; placeholder — подсказка в поле;
# groups — варианты списком по группам: [["МФУ", [...]], ["ИБП", [...]]].
# rules (у шаблона) — {"when": поле, "match": [слова], "set": поле, "to": значение}: если в поле when
# есть одно из слов — поле set принимает значение to (например, ИБП → приоритет НИЗКИЙ).
# in_table: False — поле не попадает в таблицу (например, адрес получателя); bold — значение жирным;
# email: True — в поле должен быть адрес почты; remember_by — запоминать значение для значения другого поля
# (почта провайдера — для магазина, договор — для почты провайдера). В to/cc шаблона можно писать {поле}.
# Ещё подстановки: {shop_phone} — «+7…» администратора (или директора), {net} — сетевые реквизиты из Excel.
# Подстановки из карточки: {shop} {city} {address} {today} {user} {contact_phone} {admin_phone}
# {director_phone} {director_name} {director_email}.
# Свои шаблоны без пересборки: MAIL_TEMPLATES_FILE на шаре (список таких же словарей, JSON).
MAIL_TEMPLATES_FILE = r"\\RU-EKT-B1-PWS96\MAoS_Records\mail_templates.json"
MAIL_TEMPLATES = [
    {
        "name": "Запрос в M-Core (выезд инженера)",
        "to": ["integr@m-core.pro"],
        "cc": ["Aleksandr Sinitsin <a.sinitsin@ecosoft.group>", "Denis Ovchinnikov <d.ovchinnikov@ecosoft.group>",
               "Sergey Smertin <s.smertin@ecosoft.group>"],
        "subject": "Запрос ООО Кари {sd_id}//{shop}",
        "fields": [
            {"key": "sd_id", "label": "ID заявки в SD клиента", "kind": "text", "required": True,
             "placeholder": "номер заявки, например 3077363"},
            {"key": "org", "label": "Организация-владелец", "kind": "fixed", "value": "КАРИ"},
            {"key": "shop", "label": "ID магазина", "kind": "text", "value": "{shop}", "red": True, "required": True},
            {"key": "city", "label": "Город", "kind": "text", "value": "{city}"},
            {"key": "address", "label": "Адрес", "kind": "text", "value": "{address}"},
            {"key": "equipment", "label": "Оборудование/модель", "kind": "text", "required": True, "history": True,
             "groups": [
                 ["МФУ", ["МФУ Brother DCP-T520W", "МФУ Brother DCP-T510W", "МФУ Canon G3410", "МФУ Canon G3411",
                          "МФУ Canon G3010", "МФУ Canon G3020"]],
                 ["ИБП", ["ИБП Back-UPS ES 700", "ИБП SRB 6FM9", "ИБП AIO 800", "ИБП POWERCOM SPD-750U"]],
                 ["Другое", ["ПК", "ФР", "СШ"]],
             ],
             "placeholder": "выбери из списка или впиши"},
            {"key": "serial", "label": "Серийный номер", "kind": "text", "placeholder": "если известен"},
            {"key": "contact", "label": "Контактное лицо", "kind": "text", "value": "Администрация магазина"},
            {"key": "phone", "label": "Телефон", "kind": "text", "value": "{contact_phone}"},
            {"key": "email", "label": "Email", "kind": "text", "placeholder": "необязательно"},
            {"key": "desc", "label": "Описание заявки", "kind": "multiline", "required": True,
             "value": "Необходим выезд сервис-инженера для восстановления работоспособности ",
             "placeholder": "что сломалось и что уже пробовали",
             "append": "Требуется провести диагностику и устранить дефект.\n"
                       "После проведения работ необходимо связаться с техподдержкой КАРИ  по телефону "
                       "77777 (с телефона магазина) или 8-909-700-5555 (с мобильного) для проверки.\n"
                       "Без приёмки работы специалистом ТП КАРИ она не будет считаться выполненной."},
            {"key": "due", "label": "Желаемая дата исполнения заявки", "kind": "text", "placeholder": "необязательно"},
            {"key": "priority", "label": "Приоритет", "kind": "choice", "red": True,
             "options": ["СРОЧНЫЙ", "ВЫСОКИЙ", "СРЕДНИЙ", "НИЗКИЙ"], "value": "ВЫСОКИЙ"},
            {"key": "date", "label": "Дата заявки", "kind": "text", "value": "{today}", "align": "right"},
        ],
        # правила: оборудование «ИБП …» (или одна из моделей ИБП) → приоритет НИЗКИЙ;
        # сменили оборудование на другое — приоритет возвращается к прежнему
        "rules": [
            {"when": "equipment", "match": ["ИБП", "Back-UPS", "SRB 6FM9", "AIO 800", "POWERCOM", "SPD-750U"],
             "set": "priority", "to": "НИЗКИЙ"},
        ],
    },
    {
        "name": "Провайдеру — нет интернета",
        "to": ["{to}"],
        "cc": ["Aleksandr Sinitsin <a.sinitsin@ecosoft.group>", "Denis Ovchinnikov <d.ovchinnikov@ecosoft.group>",
               "Sergey Smertin <s.smertin@ecosoft.group>"],
        "subject": "Нет интернета {sd_id}//{shop}",
        "fields": [
            {"key": "to", "label": "Кому (почта провайдера)", "kind": "text", "required": True, "email": True,
             "history": True, "in_table": False, "remember_by": "shop", "placeholder": "например, info@maxnet.ru"},
            {"key": "shop", "label": "Магазин", "kind": "text", "value": "{shop}", "bold": True, "required": True},
            {"key": "address", "label": "Адрес", "kind": "text", "value": "{city}, {address}"},
            {"key": "net", "label": "Сетевые реквизиты", "kind": "multiline", "value": "{net}",
             "placeholder": "IP, маска, шлюз, DNS — подставятся из таблицы реквизитов"},
            {"key": "org", "label": "Организация", "kind": "text", "value": "ООО КАРИ, ИНН 7702764909", "bold": True},
            {"key": "contract", "label": "Договор", "kind": "text", "history": True, "remember_by": "to",
             "placeholder": "№ договора, приложение — запомнится для этого провайдера"},
            {"key": "shop_phone", "label": "К\\т в магазине", "kind": "text", "value": "{shop_phone}"},
            {"key": "tp_phone", "label": "К\\т тех поддержки", "kind": "text", "value": "89097005555"},
            {"key": "sd_id", "label": "Номер запроса с нашей стороны", "kind": "text", "required": True,
             "placeholder": "номер заявки, например 3077006"},
            {"key": "desc", "label": "Описание проблемы", "kind": "multiline", "bold": True, "required": True,
             "value": "Нет интернета, оборудование с нашей стороны перезагружено, линк на порту Wan есть. "
                      "Необходимо проверить на наличие проблем с Вашей стороны и предоставить обратную связь"},
        ],
    },
]


class _MailFmt(dict):
    def __missing__(self, k):
        return ""                                   # неизвестная подстановка — пусто, а не ошибка


def mail_fill(text, ctx):
    try:
        return str(text or "").format_map(_MailFmt(ctx))
    except Exception:
        return str(text or "")


def mail_field_value(field, raw):
    """Итоговое значение поля: введённое + «приставка» шаблона (append), без двойных пустых строк."""
    v = (raw or "").strip()
    app = (field.get("append") or "").strip()
    if app:
        v = (v + "\n" + app) if v else app
    return v


def mail_render(tpl, values):
    """-> (тема, html, обычный текст). values — {key: итоговое значение}."""
    import html as _h
    subject = mail_fill(tpl.get("subject", ""), values).strip()
    rows, plain = [], []
    for f in tpl.get("fields", []):
        if f.get("in_table", True) is False:
            continue
        v = values.get(f["key"], "")
        lab_color = "#c00000" if f.get("red") else "#000000"
        align = "right" if f.get("align") == "right" else "left"
        cell = _h.escape(v).replace("\n", "<br>")
        weight = "font-weight:bold;" if f.get("bold") else ""
        rows.append('<tr><td style="border:1px solid #808080;padding:3px 6px;width:38%%;color:%s;vertical-align:top;'
                    'font-family:Calibri,Arial,sans-serif;font-size:11pt;">%s</td>'
                    '<td style="border:1px solid #808080;padding:3px 6px;text-align:%s;vertical-align:top;%s'
                    'font-family:Calibri,Arial,sans-serif;font-size:11pt;">%s</td></tr>'
                    % (lab_color, _h.escape(f["label"]), align, weight, cell or "&nbsp;"))
        plain.append("%s: %s" % (f["label"], v.replace("\n", "\n    ")))
    html = ('<html><head><meta charset="utf-8"></head><body>'
            '<table cellspacing="0" cellpadding="0" style="border-collapse:collapse;width:640px;">%s</table>'
            '</body></html>' % "".join(rows))
    return subject, html, "\n".join(plain)


def mail_recipients(tpl, values=None):
    """-> (кому, копия): адреса шаблона с подстановкой полей ({to} и т. п.), пустые отброшены."""
    def fill(lst):
        out = []
        for a in lst or []:
            for part in re.split(r"[;,]", mail_fill(a, values or {})):
                if part.strip():
                    out.append(part.strip())
        return out
    return fill(tpl.get("to")), fill(tpl.get("cc"))


def mail_net_text(rows):
    """Сетевые реквизиты магазина из таблицы (Excel) — строками «IP: …», «Маска: …»…"""
    blocks = []
    for r in rows or []:
        lines = ["%s: %s" % (cap, r.get(k, "")) for k, cap in
                 (("ip", "IP"), ("mask", "Маска"), ("gateway", "Шлюз"), ("dns1", "DNS1"), ("dns2", "DNS2"))
                 if r.get(k)]
        if lines:
            blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def mail_build_eml(tpl, subject, html, plain, values=None):
    """Готовое НЕОТПРАВЛЕННОЕ письмо (.eml с X-Unsent: 1): Outlook открывает его как новое письмо
    с заполненными «Кому», «Копия», темой и текстом — остаётся нажать «Отправить». «От» не ставим:
    подставится учётная запись почтовика."""
    from email.message import EmailMessage
    from email.policy import SMTP
    msg = EmailMessage(policy=SMTP)
    to, cc = mail_recipients(tpl, values)
    msg["To"] = ", ".join(to)
    if cc:
        msg["Cc"] = ", ".join(cc)
    msg["Subject"] = subject
    msg["X-Unsent"] = "1"
    msg.set_content(plain)
    msg.add_alternative(html, subtype="html")
    return msg.as_bytes()


def combo_arrow_png(color="#94a3b8"):
    """Стрелка выпадающего списка картинкой: если менять рамку/фон QComboBox стилями, Qt перестаёт
    рисовать стандартную стрелку, её нужно задать явно (image:url(...)). Рисуется вдвое крупнее — чётко."""
    import tempfile
    path = os.path.join(tempfile.gettempdir(), "maos_combo_arrow_%s.png" % color.strip("#"))
    if not os.path.exists(path):
        pm = QPixmap(20, 12); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing, True)
        pen = QPen(QColor(color), 2.6); pen.setCapStyle(Qt.RoundCap); pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen); p.drawPolyline(QPolygonF([QPointF(3, 3), QPointF(10, 9), QPointF(17, 3)])); p.end()
        pm.save(path, "PNG")
    return path.replace("\\", "/")


def combo_arrow_css(color="#94a3b8"):
    return ("QComboBox{padding-right:26px;}"
            "QComboBox::drop-down{subcontrol-origin:padding;subcontrol-position:center right;width:24px;border:none;}"
            "QComboBox::down-arrow{image:url(%s);width:10px;height:6px;}"
            "QComboBox::down-arrow:on{top:1px;}" % combo_arrow_png(color))


def _find_outlook():
    """Путь к OUTLOOK.EXE из реестра (App Paths) или None."""
    if sys.platform != "win32":
        return None
    try:
        import winreg
        for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\OUTLOOK.EXE") as k:
                    p = winreg.QueryValueEx(k, "")[0]
                    if p and os.path.exists(p):
                        return p
            except OSError:
                continue
    except Exception:
        pass
    return None


def mail_client_name(client):
    kind = (client or {}).get("kind", "default")
    if kind == "outlook":
        return "Outlook"
    if kind == "program" and client.get("path"):
        stem = os.path.splitext(os.path.basename(client["path"]))[0]
        return "ExMail" if stem.lower() == "exmail" else stem
    return "почтовике"


def mail_open_eml(eml_path, client):
    """Открыть готовое письмо: в почтовике Windows по умолчанию, в Outlook (/eml) или в выбранной
    программе — ей передаётся путь к .eml первым аргументом (.py/.pyw — через pythonw, .bat/.cmd — через cmd)."""
    import shutil
    kind = (client or {}).get("kind", "default")
    detached = (0x00000008 | 0x00000200) if sys.platform == "win32" else 0     # отдельно от МАоС
    if kind == "outlook":
        exe = _find_outlook()
        if not exe:
            raise RuntimeError("Outlook не найден на этом ПК")
        subprocess.Popen([exe, "/eml", eml_path], creationflags=detached, close_fds=True)
        return
    if kind == "program":
        prog = client.get("path", "")
        if not prog or not os.path.exists(prog):
            raise RuntimeError("программа не найдена: %s" % prog)
        ext = os.path.splitext(prog)[1].lower()
        if ext in (".py", ".pyw"):
            interp = shutil.which("pyw") or shutil.which("pythonw") or shutil.which("py") or shutil.which("python")
            if not interp:
                raise RuntimeError("не найден Python, чтобы запустить %s" % os.path.basename(prog))
            cmd = [interp, prog, eml_path]
        elif ext in (".bat", ".cmd"):
            cmd = ["cmd", "/c", prog, eml_path]
            detached = NO_WINDOW
        else:
            cmd = [prog, eml_path]
        subprocess.Popen(cmd, cwd=os.path.dirname(prog) or None, creationflags=detached, close_fds=True)
        return
    with _faulthandler_paused():                           # проводник (COM)
        os.startfile(eml_path)


def mail_load_templates(path=None):
    """Встроенные шаблоны + шаблоны с шары (одноимённые с шары заменяют встроенные)."""
    out = [dict(t) for t in MAIL_TEMPLATES]
    try:
        with open(path or MAIL_TEMPLATES_FILE, "r", encoding="utf-8") as f:
            extra = json.load(f)
        for t in extra if isinstance(extra, list) else []:
            if isinstance(t, dict) and t.get("name") and isinstance(t.get("fields"), list):
                out = [o for o in out if o["name"] != t["name"]] + [t]
    except Exception:
        pass
    return out

SQL_TASK_STATUS = {
    100: ("Не принят", "#f8fafc"),
    300: ("Выгружается", "#facc15"),
    400: ("Принята", "#4ade80"),
    500: ("Ошибка", "#f87171"),
}


def ru_plural(n, one, few, many):
    """1 строка, 2 строки, 5 строк."""
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


# Статусы внутритарной проверки (InBatchCheckStatus)
SQL_INBATCH_STATUS = {
    0: ("Проверка не проводилась", "#f8fafc"),
    3: ("Выгружается", "#facc15"),
    4: ("Проверка завершена", "#4ade80"),
    5: ("Ошибка", "#f87171"),
}
# столбец → (заголовок над плашками, справочник, код ошибки)
SQL_STATUS_COLUMNS = [
    ("TaskStatus", "Первичная приёмка", SQL_TASK_STATUS, 500),
    ("InBatchCheckStatus", "Внутритарная проверка", SQL_INBATCH_STATUS, 5),
]
# время рядом с этапом: столбец → (варианты имени столбца, подпись, что брать: самое позднее / раннее, если пусто)
SQL_STATUS_TIMES = {
    "TaskStatus": (("BoxAcceptanceFinishDate",), "завершена", max, "не завершена"),
    "InBatchCheckStatus": (("ModifyDataTime", "ModifyDateTime"), "начало проверки", min, "не начиналась"),
}


SQL_TIME_SHIFT_HOURS = 3          # в базе время UTC — показываем московское


def sql_fmt_dt(v):
    """Дата из SQL (объект или строка) → «13.11.2026 11:59 (МСК)»: +3 часа к времени из базы.
    Если строку не удалось разобрать — показываем как есть, без сдвига."""
    if v in (None, "", "None"):
        return None
    dt = v if hasattr(v, "strftime") else None
    if dt is None:
        s = str(v).strip()
        for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                dt = datetime.strptime(s[:26], fmt)
                break
            except Exception:
                continue
        if dt is None:
            return s
    return (dt + timedelta(hours=SQL_TIME_SHIFT_HOURS)).strftime("%d.%m.%Y %H:%M") + " (МСК)"

def _sql_num(v):
    try:
        return float(v)
    except Exception:
        return 0.0 if v in (None, "", "None") else None


def sql_task_status(code, table=None):
    """-> (код int или None, подпись, цвет)."""
    table = SQL_TASK_STATUS if table is None else table
    try:
        c = int(float(str(code).strip()))
    except Exception:
        return None, "нет статуса", "#94a3b8"
    label, color = table.get(c, ("статус %d" % c, "#94a3b8"))
    return c, label, color


SQL_TEMPLATES = [
    {
        "name": "Приёмка — по магазину",
        "category": "Приёмка",
        "sql": (
            "SELECT TOP 100\n"
            "  ac.AcceptanceId, ac.RouteId, ac.StoreId, ac.CreateDate, ac.ErrMsg,\n"
            "  acl.ItemId, acl.ItemBarcode, acl.CorrectionQty, acl.IncId, acl.ParentIncId\n"
            "FROM [MAPP_Exchange].[dbo].[Acceptance] ac\n"
            "JOIN [MAPP_Exchange].[dbo].[Acceptanceline] acl ON ac.AcceptanceId = acl.AcceptanceId\n"
            "WHERE ac.StoreId = \'{shop}\'\n"
            "ORDER BY ac.CreateDate DESC"
        ),
    },
    {
        "name": "Приёмка — по RouteId (маршруту)",
        "category": "Приёмка",
        "sql": (
            "SELECT TOP 100\n"
            "  ac.AcceptanceId, ac.RouteId, ac.StoreId, ac.ErrMsg,\n"
            "  acl.ItemId, acl.ItemBarcode, acl.CorrectionQty, acl.IncId, acl.ParentIncId\n"
            "FROM [MAPP_Exchange].[dbo].[Acceptance] ac\n"
            "JOIN [MAPP_Exchange].[dbo].[Acceptanceline] acl ON ac.AcceptanceId = acl.AcceptanceId\n"
            "WHERE ac.RouteId = \'{route}\'\n"
            "  AND ac.StoreId = \'{shop}\'\n"
            "ORDER BY acl.IncId"
        ),
    },
    {
        "name": "Приёмка — по AcceptanceId (номер заказа)",
        "category": "Приёмка",
        "sql": (
            "SELECT TOP 200\n"
            "  ac.AcceptanceId, ac.RouteId, ac.StoreId, ac.ErrMsg,\n"
            "  acl.ItemId, acl.ItemBarcode, acl.CorrectionQty, acl.IncId, acl.ParentIncId\n"
            "FROM [MAPP_Exchange].[dbo].[Acceptance] ac\n"
            "JOIN [MAPP_Exchange].[dbo].[Acceptanceline] acl ON ac.AcceptanceId = acl.AcceptanceId\n"
            "WHERE ac.AcceptanceId = \'{acceptance_id}\'\n"
            "ORDER BY acl.IncId"
        ),
    },
    {
        "name": "Переброска — по TransferId",
        "category": "Переброска",
        "sql": (
            "SELECT TransferId, SourceStoreId, CreateDate, TaskStatus, ErrorMsg\n"
            "FROM [MAPP_Exchange].[dbo].[MAPPTransferTask]\n"
            "WHERE TransferId = \'{transfer_id}\'\n"
            "\n"
            "SELECT * FROM [MAPP_Exchange].[dbo].[MAPPTransferTaskBoxLine]\n"
            "WHERE TransferId = \'{transfer_id}\'"
        ),
    },
    {
        "name": "Переброска — задачи по магазину",
        "category": "Переброска",
        "sql": (
            "SELECT TOP 50 TransferId, SourceStoreId, CreateDate, TaskStatus, ErrorMsg\n"
            "FROM [MAPP_Exchange].[dbo].[MAPPTransferTask]\n"
            "WHERE SourceStoreId = \'{shop}\'\n"
            "ORDER BY TransferId DESC"
        ),
    },
    {
        "name": "Вывоз — по магазину",
        "category": "Вывоз",
        "sql": (
            "SELECT TOP 100\n"
            "  gr.RemovalId, gr.StoreId, gr.Date, gr.TaskStatus, gr.ErrorMsg,\n"
            "  rl.*\n"
            "FROM [MAPP_Exchange].[dbo].[MAPPGoodsRemoval] gr\n"
            "JOIN [MAPP_Exchange].[dbo].[MAPPGoodsRemovalLine] rl ON rl.RemovalId = gr.RemovalId\n"
            "WHERE gr.StoreId = \'{shop}\'\n"
            "ORDER BY gr.RemovalId DESC"
        ),
    },
    {
        "name": "Вывоз — по RemovalId",
        "category": "Вывоз",
        "sql": (
            "SELECT\n"
            "  gr.RemovalId, gr.StoreId, gr.Date, gr.TaskStatus, gr.ErrorMsg,\n"
            "  rl.*\n"
            "FROM [MAPP_Exchange].[dbo].[MAPPGoodsRemoval] gr\n"
            "JOIN [MAPP_Exchange].[dbo].[MAPPGoodsRemovalLine] rl ON rl.RemovalId = gr.RemovalId\n"
            "WHERE gr.RemovalId = \'{removal_id}\'"
        ),
    },
    {
        "name": "Вывоз — сегодня",
        "category": "Вывоз",
        "sql": (
            "SELECT TOP 200\n"
            "  gr.RemovalId, gr.StoreId, gr.Date, gr.TaskStatus, gr.ErrorMsg,\n"
            "  rl.*\n"
            "FROM [MAPP_Exchange].[dbo].[MAPPGoodsRemoval] gr\n"
            "JOIN [MAPP_Exchange].[dbo].[MAPPGoodsRemovalLine] rl ON rl.RemovalId = gr.RemovalId\n"
            "WHERE gr.StoreId = \'{shop}\'\n"
            "  AND CAST(gr.Date AS DATE) = CAST(GETDATE() AS DATE)\n"
            "ORDER BY gr.RemovalId DESC"
        ),
    },
]

LOOT_ITEMS = [
    {"name": "Интернет",               "emoji": "🌐", "weight": 1.0,     "rarity": "ЛЕГЕНДАРНЫЙ", "color": "#f59e0b", "glow": "#fbbf24"},
    {"name": "Рабочее место\nсотр.",   "emoji": "🖥️", "weight": 10.0,    "rarity": "РЕДКИЙ",      "color": "#3b82f6", "glow": "#60a5fa"},
    {"name": "Wi-Fi",                  "emoji": "📶", "weight": 10.0,    "rarity": "РЕДКИЙ",      "color": "#3b82f6", "glow": "#60a5fa"},
    {"name": "Мобильная\nкасса",       "emoji": "📱", "weight": 10.0,    "rarity": "РЕДКИЙ",      "color": "#3b82f6", "glow": "#60a5fa"},
    {"name": "Оргтехника",             "emoji": "🖨️", "weight": 10.0,    "rarity": "ОБЫЧНЫЙ",     "color": "#64748b", "glow": "#94a3b8"},
    {"name": "Маркировка",             "emoji": "🏷️", "weight": 10.0,    "rarity": "ОБЫЧНЫЙ",     "color": "#64748b", "glow": "#94a3b8"},
    {"name": "Электронная\nпочта",     "emoji": "📧", "weight": 10.0,    "rarity": "ОБЫЧНЫЙ",     "color": "#64748b", "glow": "#94a3b8"},
    {"name": "Доступ\nдля камер",      "emoji": "📷", "weight": 10.0,    "rarity": "ОБЫЧНЫЙ",     "color": "#64748b", "glow": "#94a3b8"},
    {"name": "Удалённый\nраб. стол",   "emoji": "🖱️", "weight": 10.0,    "rarity": "ОБЫЧНЫЙ",     "color": "#64748b", "glow": "#94a3b8"},
    {"name": "Ax_Work",                "emoji": "⚙️", "weight": 6.333,   "rarity": "ЭПИЧЕСКИЙ",   "color": "#a855f7", "glow": "#d946ef"},
    {"name": "Получено по\nэл. почте", "emoji": "📬", "weight": 6.333,   "rarity": "ЭПИЧЕСКИЙ",   "color": "#a855f7", "glow": "#d946ef"},
    {"name": "Адресное\nхранение",     "emoji": "🗄️", "weight": 6.334,   "rarity": "ЭПИЧЕСКИЙ",   "color": "#a855f7", "glow": "#d946ef"},
]

LB_CARD_W   = 118
LB_CARD_H   = 148
LB_SPACING  = 6
LB_CARDS_N  = 60

# ── Config ────────────────────────────────────────────────────────────
def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def save_config(data):
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

# ── Настраиваемые таймауты (из вкладки «Поведение» в настройках) ────────
# Читают эти классы напрямую (PingWorker, RtspFrameWorker создаются в
# десятках мест без доступа к self.config) — поэтому общий изменяемый
# словарь, а не проброс параметром через все конструкторы.
# Сколько последних строк хранить в окне вывода пинга. Без лимита за часы
# непрерывного пинга там копятся десятки тысяч строк, и при открытии вкладки
# Qt пересчитывает вёрстку всего документа — окно подвисает на секунды.
# Счётчики ↑/↓/loss ведутся отдельно, так что старые строки на них не влияют.
PING_LOG_MAX_LINES = 5000

RUNTIME_SETTINGS = {
    "ping_timeout_ms":      1000,   # таймаут одного ICMP-пакета (мс), флаг ping -w
    "dvr_connect_timeout":  8,      # сек, watchdog подключения к архиву DVR
}

def apply_runtime_settings(cfg: dict):
    """Обновляет RUNTIME_SETTINGS из конфига — вызывается при старте и при
    каждом сохранении настроек, без необходимости перезапуска."""
    try:
        RUNTIME_SETTINGS["ping_timeout_ms"]     = max(200, int(cfg.get("ping_timeout_ms", 1000)))
        RUNTIME_SETTINGS["dvr_connect_timeout"] = max(2,   int(cfg.get("dvr_connect_timeout", 8)))
    except Exception:
        pass

# ── Автостарт с Windows ──────────────────────────────────────────────────
_AUTOSTART_KEY  = r"Software\Microsoft\Windows\CurrentVersion\Run"
_AUTOSTART_NAME = "MAoS"

def _autostart_target_cmd():
    """Команда для запуска — .exe напрямую, либо python.exe + путь к .py,
    если запущено из исходников."""
    if getattr(sys, "frozen", False):
        return '"%s"' % sys.executable
    return '"%s" "%s"' % (sys.executable, os.path.abspath(sys.argv[0]))

def is_autostart_enabled():
    if sys.platform != "win32":
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_KEY, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, _AUTOSTART_NAME)
            return True
    except Exception:
        return False

def set_autostart(enabled: bool):
    if sys.platform != "win32":
        return
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, _AUTOSTART_NAME, 0, winreg.REG_SZ, _autostart_target_cmd())
            else:
                try:
                    winreg.DeleteValue(key, _AUTOSTART_NAME)
                except FileNotFoundError:
                    pass
    except Exception as e:
        logging.warning("Не удалось изменить автостарт: %s", e)

def _read_staff_csv(path):
    """Читает один CSV сотрудников: кодировку и разделитель определяет сам,
    проверяет обязательные столбцы. -> список словарей; при ошибке — исключение."""
    import io

    def _try_read(enc):
        with open(path, encoding=enc, newline="") as f:
            raw = f.read()
        # Определяем разделитель: ищем ; или , в первой строке
        first = raw.split("\n", 1)[0]
        delim = ";" if first.count(";") >= first.count(",") else ","
        reader = csv.DictReader(io.StringIO(raw), delimiter=delim)
        return [{(k or "").strip(): (v or "").strip() for k, v in row.items()} for row in reader]

    rows, last_err = None, None
    for enc in ("utf-8-sig", "cp1251", "utf-8"):
        try:
            rows = _try_read(enc)
            break
        except Exception as e:
            last_err = e
            continue
    if not rows:
        raise ValueError("Не удалось прочитать файл %s (%s)" % (path, last_err or "пустой"))
    missing = [c for c in REQUIRED if c not in set(rows[0].keys())]
    if missing:
        raise ValueError("в %s нет столбцов: %s" % (path, missing))
    return rows


def load_staff():
    """Загружает сотрудников, возвращает (список словарей, ошибка или None).
    Основной файл — для всех магазинов, кроме тех, у кого по началу номера есть
    свой файл в STAFF_REGION_FILES; для них — их файл (вместе с его строками без
    магазина). Если такой файл недоступен, его магазины берутся из основного,
    как раньше, а в лог пишется предупреждение."""
    try:
        rows = _read_staff_csv(STAFF_FILE)
    except Exception as e:
        logging.error("load_staff: %s", e)
        return None, str(e)

    extra, loaded_prefixes, stats = [], [], []
    for prefix, path, title in STAFF_REGION_FILES:
        try:
            reg_rows = _read_staff_csv(path)
        except Exception as e:
            logging.warning("load_staff: файл сотрудников «%s» (магазины на %s…) не загружен, "
                            "беру их из основного: %s", title, prefix, e)
            continue
        part = [r for r in reg_rows
                if r.get("ID_STORE", "").startswith(prefix) or not r.get("ID_STORE", "")]
        extra += part
        loaded_prefixes.append(prefix)
        stats.append("%s %d" % (title, len(part)))

    prefixes = tuple(loaded_prefixes)
    main_part = [r for r in rows if not (prefixes and r.get("ID_STORE", "").startswith(prefixes))]
    logging.info("staff loaded: %d rows (основной файл %d%s)", len(main_part) + len(extra), len(main_part),
                 (", " + ", ".join(stats)) if stats else "")
    return main_part + extra, None

def get_external_ip(shop_num):
    try:
        hostname = "vr%s.kari.com" % shop_num
        result = subprocess.run(
            ["nslookup", hostname, "8.8.8.8"],
            capture_output=True, text=True, timeout=5,
            creationflags=NO_WINDOW
        )
        for line in result.stdout.splitlines():
            line = line.strip()
            if "Address" in line and "8.8.8.8" not in line:
                ip = line.split(":")[-1].strip()
                parts = ip.split(".")
                if len(parts) == 4 and all(p.isdigit() for p in parts):
                    return ip
    except Exception as e:
        logging.warning("get_external_ip nslookup: %s", e)
    return None

def _get_hostname(ip):
    try:
        name = socket.gethostbyaddr(ip)[0].split(".")[0]
        if name and name != ip:
            return name
    except Exception:
        pass
    return ""

# -*- coding: utf-8 -*-
# MAoS · модуль «ui_misc» — кнопки, заглушки, проверка обновлений, логи Cubic.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



# ── Анимированный спиннер для карточки ───────────────────────────────

class CardSpinner(QWidget):
    """Крутящийся спиннер + текст статуса, центрируется в родителе."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._angle   = 0
        self._msg     = "Загружаю…"
        self._timer   = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.hide()

    def start(self, msg="Загружаю…"):
        self._msg = msg
        self._angle = 0
        self._timer.start(30)       # ~33 fps
        self.show()
        self.raise_()
        self._reposition()

    def stop(self):
        self._timer.stop()
        self.hide()

    def _tick(self):
        self._angle = (self._angle + 6) % 360
        self.update()

    def _reposition(self):
        if self.parent():
            self.setGeometry(self.parent().rect())

    def resizeEvent(self, e):
        self._reposition()

    def paintEvent(self, e):
        from PyQt5.QtCore import QRectF
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cx = self.width()  // 2
        cy = self.height() // 2

        # Полупрозрачный фон
        p.fillRect(self.rect(), QColor(15, 17, 23, 200))

        # Дуга спиннера
        r = 28
        pen_bg = p.pen()
        from PyQt5.QtGui import QPen
        bg_pen = QPen(QColor(45, 55, 72), 4, Qt.SolidLine, Qt.RoundCap)
        p.setPen(bg_pen)
        p.drawEllipse(cx - r, cy - r, r * 2, r * 2)

        arc_pen = QPen(QColor(59, 130, 246), 4, Qt.SolidLine, Qt.RoundCap)
        p.setPen(arc_pen)
        p.drawArc(cx - r, cy - r, r * 2, r * 2,
                  (-self._angle) * 16, 270 * 16)

        # Текст под спиннером
        p.setPen(QColor(148, 163, 184))
        f = QFont("Segoe UI", 11)
        p.setFont(f)
        p.drawText(self.rect().adjusted(0, r + 20, 0, 0),
                   Qt.AlignHCenter | Qt.AlignTop, self._msg)
        p.end()


# ── Экран-заглушка карточки (подсказки когда магазин не выбран) ─────

class CardPlaceholder(QWidget):
    """Отображается пока не выбран магазин — шпаргалка по горячим клавишам."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 0, 40, 40)
        lay.setSpacing(0)
        lay.addStretch(2)

        # Иконка
        icon_lbl = QLabel("🏪")
        icon_lbl.setAlignment(Qt.AlignHCenter)
        icon_lbl.setStyleSheet("font-size:48px;background:transparent;border:none;")
        lay.addWidget(icon_lbl)
        lay.addSpacing(12)

        # Заголовок
        title = QLabel("Введи номер магазина")
        title.setAlignment(Qt.AlignHCenter)
        title.setStyleSheet(
            "color:#e2e8f0;font-size:16px;font-weight:700;"
            "background:transparent;border:none;"
        )
        lay.addWidget(title)
        lay.addSpacing(6)

        sub = QLabel("и нажми Enter или 🔍 для загрузки карточки")
        sub.setAlignment(Qt.AlignHCenter)
        sub.setStyleSheet(
            "color:#475569;font-size:12px;background:transparent;border:none;"
        )
        lay.addWidget(sub)
        lay.addSpacing(32)

        # Разделитель
        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background:#1e2130;max-height:1px;border:none;")
        lay.addWidget(sep)
        lay.addSpacing(24)

        # Подсказки — горячие клавиши
        hints_title = QLabel("БЫСТРЫЕ КЛАВИШИ")
        hints_title.setAlignment(Qt.AlignHCenter)
        hints_title.setStyleSheet(
            "color:#334155;font-size:10px;font-weight:700;letter-spacing:2px;"
            "background:transparent;border:none;"
        )
        lay.addWidget(hints_title)
        lay.addSpacing(14)

        hotkeys = [
            ("Ctrl+E", "Пинг магазина"),
            ("Ctrl+R", "Подключение к ПК (RMS)"),
            ("Ctrl+T", "Сканирование сети"),
            ("Ctrl+G", "Отбивки"),
            ("Ctrl+S", "SQL-запросы"),
            ("Space",  "Разделитель в поле номеров"),
            ("Enter",  "Загрузить карточку магазина"),
        ]
        for key, desc in hotkeys:
            row = QWidget()
            row.setStyleSheet("background:transparent;border:none;")
            rl = QHBoxLayout(row)
            rl.setContentsMargins(60, 3, 60, 3)
            rl.setSpacing(12)
            key_lbl = QLabel(key)
            key_lbl.setFixedWidth(72)
            key_lbl.setAlignment(Qt.AlignCenter)
            key_lbl.setStyleSheet(
                "color:#94a3b8;font-size:11px;font-weight:700;"
                "background:#1e2130;border:1px solid #2d3748;"
                "border-radius:4px;padding:2px 6px;"
            )
            desc_lbl = QLabel(desc)
            desc_lbl.setStyleSheet(
                "color:#475569;font-size:12px;background:transparent;border:none;"
            )
            rl.addWidget(key_lbl)
            rl.addWidget(desc_lbl)
            rl.addStretch()
            lay.addWidget(row)

        lay.addStretch(3)


# ── Список отбивок с drag&drop (запрет вложенности) ──────────────────



# ── Кастомная боковая кнопка ──────────────────────────────────────────

_UI_COMPACT = [False]               # компактный интерфейс: ниже кнопки бокового меню


class SideTabButton(QPushButton):
    move_requested = pyqtSignal(object, object)  # (from_btn, to_btn)
    H_NORMAL, H_COMPACT = 58, 40

    def __init__(self, text, parent=None):
        super().__init__(text, parent)
        self.setCheckable(True)
        self.setFixedHeight(self.H_COMPACT if _UI_COMPACT[0] else self.H_NORMAL)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self._accent     = "#3b82f6"
        self._drag_start = None
        self._dragging   = False
        self._drag_ghost = None
        self._update_style(False)

    def update_accent(self, accent: str):
        self._accent = accent
        self._update_style(self.isChecked())

    def _update_style(self, checked, drop_hint=False):
        if drop_hint:
            c = QColor(self._accent)
            rgba = "rgba(%d,%d,%d,0.15)" % (c.red(), c.green(), c.blue())
            self.setStyleSheet(
                "QPushButton{background:%s;color:%s;"
                "font-size:13px;font-weight:400;text-align:left;padding-left:18px;"
                "border:none;border-top:2px solid %s;border-radius:8px;}"
                % (rgba, self._accent, self._accent)
            )
        elif checked:
            self.setStyleSheet(
                "QPushButton{background:transparent;color:#ffffff;"
                "font-size:13px;font-weight:700;text-align:left;padding-left:18px;"
                "border:none;border-left:3px solid %(accent)s;border-radius:8px;}"
                % {"accent": self._accent}
            )
        else:
            self.setStyleSheet(
                "QPushButton{background:transparent;color:#64748b;"
                "font-size:13px;font-weight:400;text-align:left;padding-left:18px;"
                "border:none;border-left:3px solid transparent;border-radius:8px;}"
                "QPushButton:hover{background:rgba(255,255,255,0.04);color:#e2e8f0;}"
            )

    def setChecked(self, checked):
        super().setChecked(checked)
        self._update_style(checked)

    # ── Drag-and-drop ─────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_start = e.pos()
            self._dragging   = False
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not (e.buttons() & Qt.LeftButton) or self._drag_start is None:
            return
        if not self._dragging:
            if (e.pos() - self._drag_start).manhattanLength() < 10:
                return
            self._dragging = True
            self.setCursor(QCursor(Qt.SizeVerCursor))
            if self._drag_ghost is None:
                self._drag_ghost = QLabel(self.text(), self.window())
                self._drag_ghost.setFixedSize(self.width(), self.height())
                from PyQt5.QtGui import QColor as _QC2
                _c2 = QColor(self._accent)
                _rgba2 = "rgba(%d,%d,%d,0.3)" % (_c2.red(), _c2.green(), _c2.blue())
                self._drag_ghost.setStyleSheet(
                    "QLabel{background:%s;color:%s;"
                    "font-size:13px;font-weight:700;padding-left:18px;"
                    "border:1px solid %s;border-radius:4px;}"
                    % (_rgba2, self._accent, self._accent)
                )
                self._drag_ghost.setAttribute(Qt.WA_TransparentForMouseEvents)
                self._drag_ghost.show()

        if self._drag_ghost:
            from PyQt5.QtCore import QPoint as _QPoint
            gp = self.mapTo(self.window(), e.pos()) - _QPoint(0, self.height() // 2)
            self._drag_ghost.move(gp)

        # Подсветка цели
        parent = self.parent()
        if parent:
            global_pos = self.mapToGlobal(e.pos())
            for btn in parent.findChildren(SideTabButton):
                local      = btn.mapFromGlobal(global_pos)
                is_target  = (btn is not self) and btn.rect().contains(local)
                btn._update_style(btn.isChecked(), drop_hint=is_target)

    def mouseReleaseEvent(self, e):
        if self._dragging:
            self._dragging = False
            self.setCursor(QCursor(Qt.PointingHandCursor))
            if self._drag_ghost:
                self._drag_ghost.deleteLater()
                self._drag_ghost = None
            # Сбросить подсветку
            parent = self.parent()
            if parent:
                for btn in parent.findChildren(SideTabButton):
                    btn._update_style(btn.isChecked(), drop_hint=False)
            # Найти цель и отправить сигнал
            if e.button() == Qt.LeftButton and parent:
                global_pos = self.mapToGlobal(e.pos())
                for btn in parent.findChildren(SideTabButton):
                    if btn is not self:
                        local = btn.mapFromGlobal(global_pos)
                        if btn.rect().contains(local):
                            self.move_requested.emit(self, btn)
                            break
            self._drag_start = None
            return  # не кликаем при drop
        self._drag_start = None
        super().mouseReleaseEvent(e)

# ── Окно пинга устройств ──────────────────────────────────────────────
def maos_boot_info():
    """Сведения от загрузчика maos_boot.py (версия ядра, откуда взяты модули).
    None — запущено без загрузчика (одним файлом)."""
    b = globals().get("MAOS_BOOT")
    return b if isinstance(b, dict) else None


class ModuleUpdateWorker(QObject):
    """Скачивает новую версию модулей: только файлы, у которых поменялся sha256,
    остальные копирует из текущих. Собирает полный комплект в modules_upd.new,
    проверяет хеши и только потом подменяет папку modules_upd."""
    progress = pyqtSignal(int, str)
    done     = pyqtSignal(bool, str)

    def __init__(self, boot, want_version):
        super().__init__()
        self.boot = boot
        self.want = want_version

    def _get(self, url):
        import urllib.request as _ur
        req = _ur.Request(url, headers={"User-Agent": "MAoS-Updater", "Cache-Control": "no-cache"})
        # сертификат проверяется: модули — это код, подменять их по дороге нельзя
        with _ur.urlopen(req, timeout=30) as r:
            return r.read()

    def run(self):
        try:
            self.done.emit(True, self._run())
        except Exception as e:
            logging.warning("ModuleUpdate: %s", e)
            self.done.emit(False, str(e))

    def _run(self):
        base = "https://raw.githubusercontent.com/%s/main/modules/" % GH_REPO
        self.progress.emit(2, "Список модулей…")
        idx = json.loads(self._get(base + "index.json?v=%s" % self.want).decode("utf-8"))
        if idx.get("version") != self.want:
            raise RuntimeError("на GitHub ещё старый список модулей (%s) — кэш обновится через пару минут"
                               % idx.get("version"))
        if int(idx.get("core", 0)) > int(self.boot.get("core", 0)):
            raise RuntimeError("этой версии нужен полный пакет")
        files = [m["file"] for m in idx.get("modules", [])]
        shas = idx.get("sha256", {})
        if not files or any(f not in shas for f in files):
            raise RuntimeError("список модулей повреждён")
        for f in files:                                  # только простые имена файлов
            if os.path.basename(f) != f or not f.endswith(".py"):
                raise RuntimeError("недопустимое имя модуля: %r" % f)
        cur_dir = self.boot.get("dir", "")
        cur_sha = (self.boot.get("index") or {}).get("sha256", {})
        dst = self.boot.get("override_dir")
        stage = dst + ".new"
        if os.path.isdir(stage):
            shutil.rmtree(stage, ignore_errors=True)
        os.makedirs(stage)
        changed = [f for f in files if cur_sha.get(f) != shas[f] or not os.path.exists(os.path.join(cur_dir, f))]
        total = 0
        for i, f in enumerate(files):
            path = os.path.join(stage, f)
            if f in changed:
                self.progress.emit(5 + int(90 * i / len(files)), "⬇️  %s" % f)
                data = self._get(base + "%s?v=%s" % (f, shas[f][:12]))
                total += len(data)
            else:
                with open(os.path.join(cur_dir, f), "rb") as fh:
                    data = fh.read()
            if hashlib.sha256(data).hexdigest() != shas[f]:
                shutil.rmtree(stage, ignore_errors=True)
                raise RuntimeError("%s: контрольная сумма не совпала (GitHub ещё отдаёт старую копию?)" % f)
            with open(path, "wb") as fh:
                fh.write(data)
        with open(os.path.join(stage, "index.json"), "w", encoding="utf-8") as fh:
            json.dump(idx, fh, ensure_ascii=False, indent=1)
        old = dst + ".old"
        if os.path.isdir(old):
            shutil.rmtree(old, ignore_errors=True)
        if os.path.isdir(dst):
            os.rename(dst, old)
        os.rename(stage, dst)
        shutil.rmtree(old, ignore_errors=True)
        self.progress.emit(100, "Готово")
        return "%d из %d модулей, %d КБ" % (len(changed), len(files), max(1, total // 1024))


class UpdateChecker(QObject):
    """Фоновая проверка обновлений через GitHub."""
    update_available = pyqtSignal(str, str, bool, str, str)  # (new_version, changelog, full_update, zip_version, mode)
    no_update        = pyqtSignal()

    def run(self):
        import urllib.request as _ur
        import json as _json
        try:
            req  = _ur.Request(GH_VERSION_URL, headers={"User-Agent": "MAoS-Updater"})
            resp = _ur.urlopen(req, timeout=8)
            data = _json.loads(resp.read().decode("utf-8"))
            remote_ver   = data.get("version", "0.0.0")
            changelog    = data.get("changelog", "")
            full_update  = bool(data.get("full_update", False))
            zip_version  = data.get("zip_version", remote_ver)
            if tuple(int(x) for x in remote_ver.split(".")) > \
               tuple(int(x) for x in APP_VERSION.split(".")):
                mode = "full" if full_update else "exe"
                boot = maos_boot_info()
                if boot:
                    # MAoS запущен через загрузчик: если новой версии хватает нашего «ядра»
                    # (exe + библиотеки) — качаем только изменённые модули, иначе полный zip
                    core = data.get("core")
                    if isinstance(core, int) and core <= boot.get("core", 0) and data.get("modules"):
                        mode = "modules"
                    else:
                        mode, full_update = "full", True
                self.update_available.emit(remote_ver, changelog, full_update, zip_version, mode)
            else:
                self.no_update.emit()
        except Exception as e:
            logging.warning("UpdateChecker: %s", e)
            self.no_update.emit()

class UpdateThread(_SafeThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        self.worker.run()


class LogReaderWorker(QObject):
    done = pyqtSignal(object, object, str, str)  # content, err, log_name, hostname

    def __init__(self, hostname, log_name, admin_user, admin_pass):
        super().__init__()
        self.hostname   = hostname
        self.log_name   = log_name
        self.admin_user = admin_user
        self.admin_pass = admin_pass

    def run(self):
        hostname  = self.hostname
        log_name  = self.log_name
        unc_share = r"\\%s\c$" % hostname
        log_path  = r"\\%s\c$\Program Files\Cubic Music Player\log\%s.log" % (hostname, log_name.lower())
        content, err = None, None
        logging.info("LogReaderWorker START host=%s log=%s", hostname, log_name)
        try:
            net_cmd = 'net use "%s" /user:%s\\%s %s' % (
                unc_share, hostname, self.admin_user, self.admin_pass
            )
            result = subprocess.run(
                net_cmd, shell=True, capture_output=True,
                creationflags=NO_WINDOW, encoding="cp866", errors="replace", timeout=30
            )
            logging.info("net use rc=%d stdout=%s", result.returncode, result.stdout.strip())
            if result.returncode != 0 and "уже подключен" not in result.stdout and "already" not in result.stdout.lower():
                err = "Не удалось подключить c$:\n%s" % result.stdout.strip()
            else:
                for enc in ("utf-8-sig", "utf-8", "cp1251", "cp866"):
                    try:
                        with open(log_path, "r", encoding=enc, errors="replace") as f:
                            content = f.read()
                        break
                    except Exception:
                        continue
                if not content:
                    err = "Файл не найден или пустой:\n%s\n\nВозможно Cubic не запущен." % log_path
        except Exception as e:
            err = "Исключение: %s" % e
            logging.error("LogReaderWorker: %s", e)
        finally:
            try:
                subprocess.run('net use "%s" /delete /yes' % unc_share,
                               shell=True, capture_output=True, creationflags=NO_WINDOW, timeout=15)
            except Exception:
                pass
        logging.info("LogReaderWorker DONE content=%s err=%s", bool(content), err)
        self.done.emit(content, err, log_name, hostname)

class LogReaderThread(_SafeThread):
    def __init__(self, worker):
        super().__init__()
        self.worker = worker
    def run(self):
        self.worker.run()


# ── RDS Reset ─────────────────────────────────────────────────────────
RDS_RESET_URL = (
    "https://it.kari.com/ops/Lists/rdsreset/NewForm.aspx"
    "?Source=https%3A%2F%2Fit%2Ekari%2Ecom%2Fops%2FLists%2Frdsreset%2FInWork%2Easpx"
    "&RootFolder="
)
RDS_FIELD_NAME   = "Title_fa564e0f-0c70-4ab9-b863-0177e6ddd247_$TextField"
RDS_FIELD_VHDX   = "killvhdx_eb941d41-a896-46b8-bca5-c45c15cc888e_$BooleanField"
RDS_FIELD_COLL   = "RDSCollection_7e5ee6c5-7f36-4f71-9176-800a94febebc_$DropDownChoice"
RDS_BTN_SAVE     = "ctl00_ctl39_g_64b8e589_c369_4fe8_a6cf_cc524b928650_ctl00_toolBarTbl_RightRptControls_ctl00_ctl00_diidIOSaveItem"

class CardButton(QPushButton):
    def __init__(self, card, parent=None):
        super().__init__(parent)
        self.card = card
        rank, suit = card
        color = "#cc2222" if suit in ("♦","♥") else "#111111"
        self._color = color
        self.setText("")
        self.setFixedSize(56, 80)
        self.setStyleSheet(
            "QPushButton{background:#ffffff;border:1.5px solid #cccccc;"
            "border-radius:8px;padding:0;}"
            "QPushButton:hover{border-color:#3b82f6;background:#f0f4ff;}"
            "QPushButton:pressed{background:#dde8ff;}"
            "QPushButton:disabled{background:#f0f0f0;border-color:#dddddd;}"
        )

    def paintEvent(self, e):
        super().paintEvent(e)
        from PyQt5.QtGui import QPainter as _P, QColor as _C, QFont as _F
        rank, suit = self.card
        p = _P(self)
        p.setRenderHint(_P.Antialiasing)
        c = _C(self._color)
        if not self.isEnabled(): c.setAlpha(140)
        p.setPen(c)
        f1 = _F(); f1.setPointSize(9); f1.setBold(True); p.setFont(f1)
        p.drawText(4, 13, rank)
        f2 = _F(); f2.setPointSize(10); p.setFont(f2)
        p.drawText(4, 24, suit)
        p.save()
        p.translate(self.width(), self.height()); p.rotate(180)
        p.setFont(f1); p.drawText(4, 13, rank)
        p.setFont(f2); p.drawText(4, 24, suit)
        p.restore()
        fc = _F(); fc.setPointSize(20); p.setFont(fc)
        p.drawText(self.rect(), 0x84, suit)
        p.end()


# ══════════════════════ Дурак: правила (без интерфейса) ══════════════════════
import random

DK_SUITS = ["♠", "♥", "♦", "♣"]
DK_RANKS = ["6", "7", "8", "9", "10", "J", "Q", "K", "A"]
DK_RANK_V = {r: i for i, r in enumerate(DK_RANKS)}


def dk_rank(c):
    return c[:-1]


def dk_suit(c):
    return c[-1]


def dk_can_beat(atk, dfn, trump):
    if dk_suit(dfn) == dk_suit(atk):
        return DK_RANK_V[dk_rank(dfn)] > DK_RANK_V[dk_rank(atk)]
    return dk_suit(dfn) == trump and dk_suit(atk) != trump


def dk_sort_key(trump):
    return lambda c: (dk_suit(c) == trump, DK_SUITS.index(dk_suit(c)), DK_RANK_V[dk_rank(c)])

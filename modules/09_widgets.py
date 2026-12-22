# -*- coding: utf-8 -*-
# MAoS · модуль «widgets» — общие виджеты: списки отбивок, анимации, пинг устройств.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



# ── Список отбивок с drag&drop (запрет вложенности) ──────────────────

class OtbListWidget(QTreeWidget):
    """QTreeWidget с drag&drop: отбивки можно переносить в папки."""

    # Сигнал: (item_id, new_category or None)
    item_moved    = pyqtSignal(str, object)
    order_changed = pyqtSignal()  # порядок изменился
    # Сигнал: (dragged_id, target_id, target_category or None) — дропнули
    # прямо на другую отбивку: вставить перед ней, а не сделать ребёнком.
    dropped_on_item = pyqtSignal(str, str, object)

    def dragMoveEvent(self, e):
        """Запрещаем drop отбивки между папками."""
        dragged = self.currentItem()
        if dragged is None or dragged.data(0, Qt.UserRole) is None:
            super().dragMoveEvent(e)
            return

        target = self.itemAt(e.pos())
        root = self.invisibleRootItem()

        # Индекс последней папки верхнего уровня
        last_folder_idx = -1
        for i in range(root.childCount()):
            if root.child(i).data(0, Qt.UserRole) is None:
                last_folder_idx = i

        if target is None:
            # Пустое место — конец списка, разрешаем
            super().dragMoveEvent(e)
            return

        target_parent = target.parent()
        target_is_folder = target.data(0, Qt.UserRole) is None

        if target_is_folder:
            # Drop на папку — всегда разрешаем (будет помещение внутрь)
            super().dragMoveEvent(e)
        elif target_parent is not None:
            # Drop внутри папки (цель — отбивка внутри папки) — разрешаем
            super().dragMoveEvent(e)
        else:
            # Drop рядом с верхнеуровневым элементом
            target_idx = root.indexOfChild(target)
            if target_idx > last_folder_idx:
                super().dragMoveEvent(e)
            else:
                e.ignore()

    def dropEvent(self, e):
        dragged = self.currentItem()
        if dragged is None:
            super().dropEvent(e)
            return

        dragged_uid = dragged.data(0, Qt.UserRole)
        is_folder   = dragged_uid is None  # папку не переносим

        target = self.itemAt(e.pos())
        indicator = self.dropIndicatorPosition()

        if is_folder:
            # Папки перемещаем только на верхнем уровне
            super().dropEvent(e)
            root = self.invisibleRootItem()
            i = 0
            while i < root.childCount():
                item = root.child(i)
                # Вложенные папки — поднять наверх
                j = 0
                while j < item.childCount():
                    child = item.child(j)
                    if child.data(0, Qt.UserRole) is None:
                        item.takeChild(j)
                        root.insertChild(i + 1, child)
                    else:
                        j += 1
                i += 1
            return

        # Отбивка: если дропнули ON папку — помещаем внутрь
        if target is not None and target.data(0, Qt.UserRole) is None and indicator == QTreeWidget.OnItem:
            # Получаем имя категории из папки
            new_cat = target.data(0, Qt.UserRole + 1)
            self.item_moved.emit(dragged_uid, new_cat)
            e.accept()
            return

        # Отбивка дропнута на другую отбивку (не на папку) — по умолчанию Qt
        # сделал бы её РЕБЁНКОМ target'а (визуально она "пропадает"). Вместо
        # этого вставляем dragged перед target — target и всё, что ниже,
        # просто сдвигается вниз.
        if (target is not None and target is not dragged
                and target.data(0, Qt.UserRole) is not None):
            target_uid = target.data(0, Qt.UserRole)
            t_parent = target.parent()
            target_cat = t_parent.data(0, Qt.UserRole + 1) if t_parent is not None else None
            self.dropped_on_item.emit(dragged_uid, target_uid, target_cat)
            e.accept()
            return

        # Разрешаем только drop в конец (ниже всех папок)
        super().dropEvent(e)
        self.order_changed.emit()

        # После drop исправляем порядок: отбивки без категории всегда после всех папок
        root = self.invisibleRootItem()

        # Собираем все верхнеуровневые элементы
        all_items = [root.child(i) for i in range(root.childCount())]
        folders = [it for it in all_items if it.data(0, Qt.UserRole) is None]
        notes   = [it for it in all_items if it.data(0, Qt.UserRole) is not None]

        # Если порядок нарушен (хотя бы одна отбивка стоит выше папки) — перестраиваем
        if notes and folders:
            last_folder_pos = max(all_items.index(f) for f in folders)
            notes_before_folder = [n for n in notes if all_items.index(n) < last_folder_pos]
            if notes_before_folder:
                # Удаляем все дочерние и добавляем заново: сначала папки потом отбивки
                for _ in range(root.childCount()):
                    root.takeChild(0)
                for f in folders:
                    root.addChild(f)
                for n in notes:
                    root.addChild(n)

        self.order_changed.emit()


# ── Окно пинга устройств ──────────────────────────────────────────────
# ── Анимации интерфейса (отключаются: Настройки → Интерфейс → «Анимации интерфейса») ──
_UI_ANIM = {"on": True, "tab": "vslide"}

# Анимации переключения вкладок: ключ → название (Настройки → Интерфейс → «Анимация вкладок»)
TAB_ANIMS = [
    ("vslide",   "Прокрутка по вертикали"),
    ("depth",    "Прокрутка с глубиной"),
    ("hslide",   "Прокрутка по горизонтали"),
    ("parallax", "Параллакс"),
    ("stack",    "Стопка"),
    ("fade",     "Проявление"),
    ("fscale",   "Наплыв"),
    ("zoom",     "Зум-проход"),
    ("wipe",     "Шторка"),
    ("flip",     "Переворот"),
    ("random",   "Случайная"),
    ("none",     "Без анимации"),
]


def anim_popup_show(w, final_pos, dy=-8, dur=170):
    """Всплывающая панель: проявляется и чуть съезжает на место."""
    if not _UI_ANIM["on"]:
        w.move(final_pos); w.show(); w.raise_()
        return
    start = final_pos + QPoint(0, dy)
    w.setWindowOpacity(0.0)
    w.move(start)
    w.show(); w.raise_()
    grp = QParallelAnimationGroup(w)
    for prop, a, b in ((b"windowOpacity", 0.0, 1.0), (b"pos", start, final_pos)):
        an = QPropertyAnimation(w, prop)
        an.setDuration(dur); an.setStartValue(a); an.setEndValue(b)
        an.setEasingCurve(QEasingCurve.OutCubic)
        grp.addAnimation(an)
    w._ui_show_anim = grp
    grp.start()


def anim_window_show(w, dy=14, dur=200):
    """Отдельное окно: при открытии проявляется и чуть поднимается на место.
    Если окно уже открыто — просто поднять наверх."""
    if w.isVisible():
        w.raise_(); w.activateWindow()
        return
    if not _UI_ANIM["on"]:
        w.show(); w.raise_(); w.activateWindow()
        return
    w.setWindowOpacity(0.0)
    w.show()                                   # окно встаёт туда, куда его поставит система
    final = w.pos()
    anim_popup_show(w, final, dy=dy, dur=dur)
    w.activateWindow()


class _PageTransition(QWidget):
    """Переход между вкладками. Вкладки идут сверху вниз в порядке бокового меню: direction=+1 —
    переход «вниз по странице», −1 — «вверх». Рисуются снимки страниц (вместе с фоном темы) поверх
    настоящей — живые виджеты (видео и т. п.) не трогаем. mode — ключ из TAB_ANIMS."""

    DURATIONS = {"fade": 260, "fscale": 280, "zoom": 320, "flip": 420, "wipe": 340}
    EASE_OUT = {"fade", "fscale", "zoom", "stack"}

    def __init__(self, host, old_pm, new_pm, direction=1, steps=1, mode="vslide"):
        super().__init__(host)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        if mode == "random":
            mode = random.choice([k for k, _n in TAB_ANIMS if k not in ("random", "none")])
        self.mode = mode
        self.old, self.new, self.k = old_pm, new_pm, 0.0
        self.d = 1 if direction >= 0 else -1
        self.bg = QColor("#0f1117")                      # запасной фон (обычно фон рисует движок темы)
        self.setGeometry(host.rect())
        self._engine = getattr(host.window(), "theme", None)
        self.show(); self.raise_()
        base = self.DURATIONS.get(mode, 300)
        dur = min(base + 100, base + 35 * max(0, steps - 1))      # через несколько вкладок — чуть дольше
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(dur); self.anim.setStartValue(0.0); self.anim.setEndValue(1.0)
        self.anim.setEasingCurve(QEasingCurve.OutCubic if mode in self.EASE_OUT else QEasingCurve.InOutCubic)
        self.anim.valueChanged.connect(self._step)
        self.anim.finished.connect(self.deleteLater)
        self.anim.start()

    def _step(self, v):
        self.k = float(v)
        self.update()

    def stop(self):
        try:
            self.anim.stop()
            self.deleteLater()
        except RuntimeError:
            pass

    def _draw(self, p, pm, dx=0.0, dy=0.0, scale=1.0, opacity=1.0):
        """Снимок со сдвигом, масштабом (от центра) и прозрачностью."""
        if opacity <= 0.001:
            return
        w, h = self.width(), self.height()
        p.save()
        p.setOpacity(max(0.0, min(1.0, opacity)))
        p.translate(w / 2.0 + dx, h / 2.0 + dy)
        p.scale(scale, scale)
        p.drawPixmap(QRectF(-w / 2.0, -h / 2.0, w, h), pm, QRectF(pm.rect()))
        p.restore()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.setClipRect(self.rect())
        # Фон окна под страницами — неподвижный (и живой, если включён).
        # Он же закрывает настоящую страницу под анимацией.
        eng = self._engine
        if eng is not None and hasattr(eng, "paint_background_for"):
            try:
                eng.paint_background_for(self, p)
            except Exception:
                p.fillRect(self.rect(), self.bg)
        else:
            p.fillRect(self.rect(), self.bg)
        w, h, k, d, m = self.width(), self.height(), self.k, self.d, self.mode
        if m == "vslide":                      # одна длинная страница
            self._draw(p, self.old, dy=-k * h * d)
            self._draw(p, self.new, dy=(1 - k) * h * d)
        elif m == "hslide":
            self._draw(p, self.old, dx=-k * w * d)
            self._draw(p, self.new, dx=(1 - k) * w * d)
        elif m == "parallax":                  # старая уезжает втрое медленнее и тускнеет
            self._draw(p, self.old, dy=-0.3 * k * h * d, opacity=1 - 0.5 * k)
            self._draw(p, self.new, dy=(1 - k) * h * d)
        elif m == "stack":                     # новая наезжает поверх, старая уменьшается и темнеет
            self._draw(p, self.old, scale=1 - 0.07 * k, opacity=1 - 0.65 * k)
            self._draw(p, self.new, dy=(1 - k) * h * d)
        elif m == "depth":                     # прокрутка + глубина: уходящая отстаёт, уменьшается, темнеет
            self._draw(p, self.old, dy=-0.25 * k * h * d, scale=1 - 0.05 * k, opacity=1 - 0.6 * k)
            self._draw(p, self.new, dy=(1 - k) * h * d)
        elif m == "fade":
            self._draw(p, self.new)
            self._draw(p, self.old, opacity=1 - k)
        elif m == "fscale":                    # проявление с лёгким приближением
            self._draw(p, self.old, opacity=1 - min(1.0, k / 0.6))
            self._draw(p, self.new, scale=0.96 + 0.04 * k, opacity=k)
        elif m == "zoom":                      # старая «пролетает» мимо, новая приближается
            self._draw(p, self.old, scale=1 + 0.12 * k, opacity=1 - k)
            self._draw(p, self.new, scale=0.88 + 0.12 * k, opacity=k)
        elif m == "wipe":                      # новая открывается полосой по направлению перехода
            self._draw(p, self.old)
            edge = h * (1 - k) if d > 0 else 0.0
            p.save()
            p.setClipRect(QRectF(0, edge, w, h * k))
            self._draw(p, self.new)
            p.restore()
            if 0.0 < k < 1.0:
                y = edge if d > 0 else h * k
                p.fillRect(QRectF(0, y - 1, w, 2), QColor(255, 255, 255, 60))
        elif m == "flip":                      # поворот вокруг горизонтальной оси
            first = k < 0.5
            t = k * 2 if first else (k - 0.5) * 2
            angle = (90 * t * d) if first else (-90 * (1 - t) * d)
            tr = QTransform()
            tr.translate(w / 2.0, h / 2.0); tr.rotate(angle, Qt.XAxis); tr.translate(-w / 2.0, -h / 2.0)
            p.setTransform(tr)
            p.setOpacity(1.0 - 0.35 * (t if first else 1 - t))
            p.drawPixmap(QRectF(0, 0, w, h), self.old if first else self.new,
                         QRectF((self.old if first else self.new).rect()))
        else:                                   # неизвестный режим — как вертикальная прокрутка
            self._draw(p, self.old, dy=-k * h * d)
            self._draw(p, self.new, dy=(1 - k) * h * d)
        p.end()


class PulseDot(QWidget):
    """Кружок доступности: пока ждёт первого ответа — мягко «дышит»; при смене статуса плавно
    меняет цвет и пускает волну; beat() — волна на каждый ответ/потерю (окно «Пинг устройств»)."""
    GREY, GREEN, RED = QColor("#475569"), QColor("#22c55e"), QColor("#ef4444")

    def __init__(self, size=16, parent=None):
        super().__init__(parent)
        self._d = max(6.0, size * 0.62)
        self.setFixedSize(20, int(size + 6))
        self.setStyleSheet("background:transparent;border:none;")
        self._from = self._to = self.GREY
        self._mix = 1.0
        self._ripple = None          # (цвет, время начала)
        self._breath_t0 = time.monotonic()
        self._state = None
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        if _UI_ANIM["on"]:
            self._timer.start()

    def set_state(self, ok, ripple=True):
        color = self.GREEN if ok else self.RED
        changed = self._state != ok
        self._state = ok
        if changed:
            self._from = self._current()
            self._to = color
            self._mix = 0.0 if _UI_ANIM["on"] else 1.0
            if ripple and _UI_ANIM["on"]:
                self._ripple = (color, time.monotonic())
        self._kick()
        self.update()

    def beat(self, ok):
        self.set_state(ok, ripple=False)
        if _UI_ANIM["on"]:
            self._ripple = (self.GREEN if ok else self.RED, time.monotonic())
            self._kick()

    def _kick(self):
        if _UI_ANIM["on"] and not self._timer.isActive():
            self._timer.start()

    def _current(self):
        m = self._mix
        f, t = self._from, self._to
        return QColor(int(f.red() + (t.red() - f.red()) * m), int(f.green() + (t.green() - f.green()) * m),
                      int(f.blue() + (t.blue() - f.blue()) * m))

    def _tick(self):
        busy = False
        if self._mix < 1.0:
            self._mix = min(1.0, self._mix + 0.12); busy = True
        if self._ripple and time.monotonic() - self._ripple[1] > 0.55:
            self._ripple = None
        busy |= self._ripple is not None
        breathing = self._state is None and time.monotonic() - self._breath_t0 < 30
        if not busy and not breathing:
            self._timer.stop()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        c = QPointF(self.width() / 2.0, self.height() / 2.0)
        r = self._d / 2.0
        col = self._current()
        if self._state is None and _UI_ANIM["on"]:                 # ждём первого ответа — «дыхание»
            col.setAlphaF(0.45 + 0.55 * (0.5 + 0.5 * math.sin((time.monotonic() - self._breath_t0) * 4.0)))
        if self._ripple:
            rc, t0 = self._ripple
            k = min(1.0, (time.monotonic() - t0) / 0.55)
            ring = QColor(rc); ring.setAlphaF(0.75 * (1 - k))
            p.setPen(QPen(ring, 2)); p.setBrush(Qt.NoBrush)
            p.drawEllipse(c, r + 1 + 7 * k, r + 1 + 7 * k)
        p.setPen(Qt.NoPen); p.setBrush(col)
        p.drawEllipse(c, r, r)
        p.end()


class DevicePingWindow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.resize(580, 380)
        self._drag_pos = None
        self._sessions = {}
        self.setStyleSheet("""\n            QWidget     { background:#0f1117; color:#e2e8f0; font-family:'Segoe UI'; }\n            QPushButton { background:#1e2130; border:1px solid #2d3748;\n                          border-radius:6px; color:#e2e8f0; font-size:13px;\n                          font-weight:600; padding:6px 18px; }\n            QPushButton:hover    { background:#2d3748; }\n            QPushButton:disabled { color:#475569; }\n            QLabel { font-size:12px; }\n        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        titlebar = QWidget(); titlebar.setObjectName("dpTitlebar")
        titlebar.setFixedHeight(40)
        titlebar.setStyleSheet("QWidget#dpTitlebar{background:#161b27;border-bottom:1px solid #2d3748;}")
        tb = QHBoxLayout(titlebar); tb.setContentsMargins(14, 0, 6, 0); tb.setSpacing(8)
        ico = QLabel("📡"); ico.setStyleSheet("font-size:15px;background:transparent;")
        title = QLabel("Пинг устройств")
        title.setStyleSheet("font-size:14px;font-weight:700;color:#e2e8f0;background:transparent;")
        tb.addWidget(ico); tb.addWidget(title); tb.addStretch()
        for sym, obj, slot in [("—", "tbBtn", self.showMinimized), ("✕", "tbBtnClose", self.close)]:
            w = 40 if obj == "tbBtnClose" else 32
            b = QPushButton(sym); b.setFixedSize(w, 28); b.setObjectName(obj)
            b.setStyleSheet(
                "QPushButton#tbBtn{background:#0f1117;border:none;color:#94a3b8;font-size:14px;border-radius:6px;}"
                "QPushButton#tbBtn:hover{background:#2d3748;color:#e2e8f0;}"
                "QPushButton#tbBtnClose{background:#0f1117;border:none;color:#94a3b8;font-size:13px;border-radius:6px;}"
                "QPushButton#tbBtnClose:hover{background:#ef4444;color:#fff;}"
            )
            b.clicked.connect(slot); tb.addWidget(b)
        root.addWidget(titlebar)
        body = QWidget()
        body_lay = QHBoxLayout(body); body_lay.setContentsMargins(0,0,0,0); body_lay.setSpacing(0)
        root.addWidget(body, 1)
        left = QWidget(); left.setFixedWidth(160)
        left.setStyleSheet("background:#161b27;border-right:1px solid #2d3748;")
        left_lay = QVBoxLayout(left); left_lay.setContentsMargins(0,8,0,8); left_lay.setSpacing(2)
        lbl_ips = QLabel("  Устройства")
        lbl_ips.setStyleSheet("color:#475569;font-size:11px;font-weight:700;padding:0 0 6px 8px;")
        left_lay.addWidget(lbl_ips)
        self.ip_list = QTreeWidget(); self.ip_list.setHeaderHidden(True)
        self.ip_list.setRootIsDecorated(False)
        self.ip_list.setStyleSheet("""\n            QTreeWidget { background:transparent; border:none; color:#e2e8f0; font-size:13px; outline:none; }\n            QTreeWidget::item { padding:8px 10px; }\n            QTreeWidget::item:selected { background:#1e2130; color:#fff; }\n            QTreeWidget::item:hover    { background:#1a2035; }\n        """)
        self.ip_list.currentItemChanged.connect(self._on_ip_select)
        left_lay.addWidget(self.ip_list, 1)
        body_lay.addWidget(left)
        self.right_stack = QStackedWidget()
        self.right_stack.setStyleSheet("background:#0f1117;")
        self.ip_list.itemDoubleClicked.connect(self._rename_item)
        body_lay.addWidget(self.right_stack, 1)
        placeholder = QLabel("← Выбери устройство")
        placeholder.setAlignment(Qt.AlignCenter)
        placeholder.setStyleSheet("color:#2d3748;font-size:14px;")
        self.right_stack.addWidget(placeholder)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()
    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self._drag_pos:
            self.move(e.globalPos() - self._drag_pos)
    def mouseReleaseEvent(self, e):
        self._drag_pos = None

    def add_ip(self, ip, label=""):
        for i in range(self.ip_list.topLevelItemCount()):
            it = self.ip_list.topLevelItem(i)
            if it.data(0, Qt.UserRole) == ip:
                self.ip_list.setCurrentItem(it); return
        panel = self._make_panel()
        stack_idx = self.right_stack.addWidget(panel)
        display = label if label else ip
        # Блокируем сигналы чтобы itemChanged не сработал при добавлении
        self.ip_list.blockSignals(True)
        item = QTreeWidgetItem(["⏳  " + display])
        item.setData(0, Qt.UserRole,     ip)
        item.setData(0, Qt.UserRole + 1, stack_idx)
        item.setData(0, Qt.UserRole + 2, display)
        self.ip_list.addTopLevelItem(item)
        self.ip_list.blockSignals(False)
        self.ip_list.setCurrentItem(item)
        s = dict(worker=None, thread=None, sent=0, recv=0, rtts=[], item=item)
        self._sessions[ip] = s
        self._start_ping(ip, panel, s)

    def _rename_item(self, item):
        """Переименовать устройство."""
        if not item: return
        old = item.data(0, Qt.UserRole + 2) or item.data(0, Qt.UserRole)
        new_name, ok = QInputDialog.getText(self, "Переименовать", "Название:", text=old)
        if ok and new_name.strip():
            new_name = new_name.strip()
            item.setData(0, Qt.UserRole + 2, new_name)
            self.ip_list.blockSignals(True)
            cur = item.text(0)
            icon = cur[:3] if len(cur) >= 3 else "⏳  "
            item.setText(0, icon + new_name)
            self.ip_list.blockSignals(False)

    def _on_ip_select(self, current, _):
        if not current: self.right_stack.setCurrentIndex(0); return
        self.right_stack.setCurrentIndex(current.data(0, Qt.UserRole + 1))

    def _make_panel(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(20,16,20,14); lay.setSpacing(12)
        stats_row = QHBoxLayout(); stats_row.setSpacing(8)
        cards = {}
        for key, cap in [("sent","Отправлено"),("recv","Получено"),("lost","Потеряно"),
                          ("loss","Потери"),("min","Min RTT"),("avg","Avg RTT"),("max","Max RTT")]:
            c = QWidget()
            c.setStyleSheet("QWidget{background:#1e2130;border:1px solid #2d3748;border-radius:6px;}")
            cl = QVBoxLayout(c); cl.setContentsMargins(10,6,10,6); cl.setSpacing(2)
            lc = QLabel(cap); lc.setStyleSheet("color:#64748b;font-size:10px;")
            lv = QLabel("—" if key in ("min","avg","max") else "0")
            lv.setObjectName("val_" + key)
            lv.setStyleSheet("color:#f1f5f9;font-size:15px;font-weight:700;")
            cl.addWidget(lc); cl.addWidget(lv)
            stats_row.addWidget(c); cards[key] = c
        stats_row.addStretch()
        lay.addLayout(stats_row)
        status_lbl = QLabel("Запускаю…"); status_lbl.setObjectName("status_lbl")
        status_lbl.setStyleSheet("color:#64748b;font-size:12px;")
        st_row = QHBoxLayout(); st_row.setSpacing(6)
        pulse = PulseDot(18)
        st_row.addWidget(pulse); st_row.addWidget(status_lbl, 1)
        lay.addLayout(st_row); lay.addStretch()
        btn_row = QHBoxLayout(); btn_row.setSpacing(8)
        del_btn  = QPushButton("🗑  Удалить")
        del_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #7f1d1d;color:#f87171;border-radius:6px;}"
            "QPushButton:hover{background:#7f1d1d;}"
        )
        stop_btn  = QPushButton("⏹  Стоп")
        start_btn = QPushButton("▶  Старт"); start_btn.setEnabled(False)
        btn_row.addWidget(del_btn); btn_row.addStretch()
        btn_row.addWidget(start_btn); btn_row.addWidget(stop_btn)
        lay.addLayout(btn_row)
        w._cards = cards; w._status = status_lbl; w._pulse = pulse
        w._stop_btn = stop_btn; w._start_btn = start_btn; w._del_btn = del_btn
        return w

    def _start_ping(self, ip, panel, s):
        s['sent'] = 0; s['recv'] = 0; s['rtts'] = []
        worker = PingWorker(ip, None, continuous=True, single_host=True)
        thread = PingThread(worker)
        s['worker'] = worker; s['thread'] = thread
        worker.line_int.connect(lambda line, _ip=ip, p=panel, ss=s: self._on_line(_ip, p, ss, line))
        worker.done.connect(lambda *_, p=panel: self._on_done(p))
        for btn in (panel._stop_btn, panel._start_btn, panel._del_btn):
            try: btn.clicked.disconnect()
            except Exception: pass
        panel._stop_btn.setEnabled(True); panel._start_btn.setEnabled(False)
        panel._stop_btn.clicked.connect(lambda: self._stop_ping(ip))
        panel._start_btn.clicked.connect(lambda: self._restart_ping(ip))
        panel._del_btn.clicked.connect(lambda: self._remove_ip(ip))
        thread.start()

    def _on_line(self, ip, panel, s, line):
        try:
            # Проверяем, что панель ещё существует
            _ = panel.objectName()  # бросит RuntimeError если удалена
        except RuntimeError:
            return

        line_up = line.upper()
        rtt_m   = re.search(r'(?:время|time)[=<](\d+)', line, re.IGNORECASE)
        if "TTL=" in line_up:
            s['sent'] += 1; s['recv'] += 1
            if rtt_m: s['rtts'].append(int(rtt_m.group(1)))
            panel._status.setText("🟢  " + line.strip())
            panel._status.setStyleSheet("color:#22c55e;font-size:12px;")
            panel._pulse.beat(True)
            _lbl = s['item'].data(0, Qt.UserRole + 2) or ip
            self.ip_list.blockSignals(True)
            s['item'].setText(0, "🟢  " + _lbl)
            self.ip_list.blockSignals(False)
        elif any(x in line_up for x in ("ПРЕВЫШЕН","REQUEST","НЕДОСТУПЕН","TIMED OUT","UNREACHABLE")):
            s['sent'] += 1
            panel._status.setText("🔴  Нет ответа")
            panel._status.setStyleSheet("color:#ef4444;font-size:12px;")
            panel._pulse.beat(False)
            _lbl = s['item'].data(0, Qt.UserRole + 2) or ip
            self.ip_list.blockSignals(True)
            s['item'].setText(0, "🔴  " + _lbl)
            self.ip_list.blockSignals(False)
        lost = s['sent'] - s['recv']
        loss_pct = 0 if s['sent'] == 0 else int(lost / s['sent'] * 100)
        lc = "#22c55e" if loss_pct == 0 else ("#f59e0b" if loss_pct < 20 else "#ef4444")
        def sv(key, text, color="#f1f5f9"):
            try:
                l = panel._cards[key].findChild(QLabel, "val_" + key)
                if l: l.setText(text); l.setStyleSheet("color:%s;font-size:15px;font-weight:700;" % color)
            except RuntimeError:
                pass
        sv("sent", str(s['sent'])); sv("recv", str(s['recv']), "#22c55e")
        sv("lost", str(lost), "#22c55e" if lost == 0 else "#ef4444")
        sv("loss", "%d%%" % loss_pct, lc)
        if s['rtts']:
            sv("min", "%d мс" % min(s['rtts']), "#3b82f6")
            sv("avg", "%d мс" % int(sum(s['rtts'])/len(s['rtts'])), "#3b82f6")
            sv("max", "%d мс" % max(s['rtts']), "#3b82f6")

    def _stop_ping(self, ip):
        s = self._sessions.get(ip)
        if s and s.get('worker'): s['worker'].stop()

    def _on_done(self, panel):
        try:
            if panel is None:
                return
            # Проверяем, что виджет ещё существует и не удалён
            if not panel.isVisible() and panel.parent() is None:
                return
            panel._stop_btn.setEnabled(False)
            panel._start_btn.setEnabled(True)
        except RuntimeError:
            # C++ объект уже удалён — просто игнорируем
            pass

    def _restart_ping(self, ip):
        s = self._sessions.get(ip)
        if not s: return
        panel = self.right_stack.widget(s['item'].data(0, Qt.UserRole + 1))
        if panel: self._start_ping(ip, panel, s)

    def _remove_ip(self, ip):
        s = self._sessions.pop(ip, None)
        if not s:
            return

        worker = s.get('worker')
        thread = s.get('thread')

        # 1. Отключаем сигналы ДО остановки — чтобы они не стреляли в удалённый виджет
        if worker:
            try: worker.line_int.disconnect()
            except Exception: pass
            try: worker.done.disconnect()
            except Exception: pass
            worker.stop()

        # 2. Ждём завершения потока (макс. 3 сек), потом принудительно убиваем
        if thread and thread.isRunning():
            if not thread.wait(3000):
                thread.terminate()
                thread.wait(1000)

        # 3. Только теперь безопасно удаляем виджет
        item = s['item']
        idx  = item.data(0, Qt.UserRole + 1)
        panel = self.right_stack.widget(idx)
        if panel:
            self.right_stack.removeWidget(panel)
            panel.deleteLater()

        self.ip_list.takeTopLevelItem(self.ip_list.indexOfTopLevelItem(item))

        if self.ip_list.topLevelItemCount() == 0:
            self.close()

    def closeEvent(self, event):
        for s in self._sessions.values():
            if s.get('worker'): s['worker'].stop()
        event.accept()

# ── Settings Panel ────────────────────────────────────────────────────
class _ThemePickCard(QPushButton):
    """Карточка выбора темы/фона в настройках: превью + подпись,
    выбранная обведена акцентом текущей темы."""

    def __init__(self, key, title, pixmap, height=70, parent=None):
        super().__init__(parent)
        self._key = key
        self._title = title
        self._pix = pixmap
        self._sel = False
        self._img_h = height
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setFixedHeight(height + 26)
        self.setMinimumWidth(110)
        self.setToolTip(title.strip())
        self.setStyleSheet("QPushButton{background:transparent;border:none;padding:0;}")

    def set_selected(self, on):
        self._sel = bool(on)
        self.update()

    def set_pixmap(self, pix):
        self._pix = pix
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(2, 2, self.width() - 4, self._img_h)
        if self._pix is not None and not self._pix.isNull():
            clip = QPainterPath(); clip.addRoundedRect(r, 7, 7)
            p.save(); p.setClipPath(clip)
            p.drawPixmap(r.toRect(), self._pix)
            p.restore()
        hov = self.underMouse()
        if self._sel:
            pen = QPen(QColor("#3b82f6"), 2.4)
        elif hov:
            pen = QPen(QColor("#64748b"), 1.4)
        else:
            pen = QPen(QColor("#2d3748"), 1.0)
        p.setPen(pen); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r.adjusted(-0.5, -0.5, 0.5, 0.5), 7, 7)
        f = p.font(); f.setPointSizeF(8.6); f.setBold(self._sel); p.setFont(f)
        p.setPen(QColor("#e2e8f0") if self._sel else QColor("#94a3b8"))
        title = ("✓ " if self._sel else "") + self._title.strip()
        p.drawText(QRectF(0, self._img_h + 5, self.width(), 18), Qt.AlignHCenter | Qt.AlignVCenter, title)
        p.end()

    def enterEvent(self, e):
        self.update(); super().enterEvent(e)

    def leaveEvent(self, e):
        self.update(); super().leaveEvent(e)


# Компактный — не масштабом Qt (меньше 100% Qt 5 рисует с поломками), а мелким текстом;
# крупные — масштабом Qt целиком (кнопки, отступы, иконки).
UI_ZOOMS = (("Компактный — мелкий текст", 0.0), ("Обычный — 100%", 1.0), ("Крупный — 125%", 1.25),
            ("Очень крупный — 150%", 1.5), ("Огромный — 175%", 1.75))
UI_COMPACT_TEXT = 85                 # размер текста в компактном режиме, %


def app_restart(win=None):
    """Перезапуск MAoS: новый процесс стартует через ~2 с, когда этот уже закроется
    (иначе не зарегистрируются горячие клавиши)."""
    try:
        if getattr(sys, "frozen", False):
            target = '"%s"' % sys.executable
        else:
            exe = sys.executable
            if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
                exe = exe[:-10] + "pythonw.exe"
            target = '"%s" "%s"' % (exe, os.path.abspath(sys.argv[0]))
        if os.name == "nt":
            subprocess.Popen('cmd /c ping -n 3 127.0.0.1 >nul & start "" %s' % target,
                             creationflags=NO_WINDOW, close_fds=True)
        else:
            subprocess.Popen(["sh", "-c", "sleep 2; exec %s" % target], close_fds=True)
    except Exception as e:
        logging.error("Перезапуск MAoS не удался: %s", e)
        return
    if win is not None:
        win._really_quit = True
        win.close()
    QApplication.quit()

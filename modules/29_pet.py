# -*- coding: utf-8 -*-
# MAoS · модуль «pet» — питомец: эффекты, пузыри, мемы.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class PetFx(QWidget):
    """Прозрачный слой эффектов поверх окна: сердечки, крошки, «Zzz»,
    звёздочки, следы укусов на кнопках. Мышь сквозь него проходит."""

    def __init__(self, win):
        super().__init__(win)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background:transparent;")
        self.parts = []      # частицы
        self.bites = []      # следы укусов: [widget, rel_x, born, seed]
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._tick)
        self._last = time.time()
        self.setGeometry(win.rect())
        self.show()

    def add(self, kind, x, y, vx=0.0, vy=0.0, life=1.2, size=1.0, text=""):
        self.parts.append({"k": kind, "x": x, "y": y, "vx": vx, "vy": vy,
                           "t": 0.0, "life": life, "s": size, "txt": text,
                           "rot": random.uniform(-0.4, 0.4)})
        if not self._timer.isActive():
            self._last = time.time()
            self._timer.start()

    def add_bite(self, widget, rel_x):
        self.bites.append([widget, rel_x, time.time(), random.randint(0, 999)])
        self.bites = self.bites[-12:]
        self.update()

    def _tick(self):
        now = time.time()
        dt = min(0.1, now - self._last)
        self._last = now
        alive = []
        for p in self.parts:
            p["t"] += dt
            if p["t"] >= p["life"]:
                continue
            if p["k"] == "crumb":
                p["vy"] += 900 * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            alive.append(p)
        self.parts = alive
        # следы укусов живут 2 минуты
        self.bites = [b for b in self.bites if now - b[2] < 120]
        if not self.parts:
            self._timer.stop()
        self.update()

    def paintEvent(self, e):
        pet = getattr(self, "pet", None)
        has_cheese = pet is not None and pet.cheese is not None
        if not self.parts and not self.bites and not has_cheese:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if has_cheese:
            pet.paint_cheese(p)
        now = time.time()
        # следы укусов — «полукруглые выгрызы» по верхнему краю кнопки
        for w, rel_x, born, seed in self.bites:
            try:
                if not w.isVisible():
                    continue
                top = w.mapTo(self.parentWidget(), QPoint(0, 0))
            except RuntimeError:
                continue
            age = now - born
            a = 1.0 if age < 100 else max(0.0, (120 - age) / 20.0)
            rnd = random.Random(seed)
            pal = _theme.current()
            hole = RawQColor(*[int(c) for c in pal.bg1])
            rim = (51, 65, 85) if pal.light else (203, 213, 225)
            x0 = top.x() + rel_x
            y0 = top.y()
            for i in range(3):
                cx = x0 + (i - 1) * 8 + rnd.uniform(-1.5, 1.5)
                r = rnd.uniform(4.2, 5.8)
                # «выгрызенный» полукруг цвета фона + светлый ободок со следами зубов
                p.setPen(Qt.NoPen)
                hole.setAlpha(int(255 * a))
                p.setBrush(hole)
                p.drawEllipse(QPointF(cx, y0), r, r)
                p.setPen(QPen(RawQColor(*rim, int(200 * a)), 1.2))
                p.setBrush(Qt.NoBrush)
                p.drawArc(QRectF(cx - r, y0 - r, 2 * r, 2 * r), 200 * 16, 140 * 16)
                p.setPen(QPen(RawQColor(*rim, int(150 * a)), 1.0))
                for tdx in (-r * 0.45, 0, r * 0.45):
                    p.drawLine(QPointF(cx + tdx, y0 + r * 0.75), QPointF(cx + tdx, y0 + r * 0.75 + 2.2))
        for q in self.parts:
            k = q["t"] / q["life"]
            a = 1.0 - k
            x, y = q["x"], q["y"]
            if q["k"] == "heart":
                s = 7 * q["s"] * (0.7 + 0.5 * min(1.0, k * 4))
                path = QPainterPath()
                path.moveTo(x, y + s * 0.9)
                path.cubicTo(x - s * 1.4, y - s * 0.1, x - s * 0.6, y - s * 1.2, x, y - s * 0.35)
                path.cubicTo(x + s * 0.6, y - s * 1.2, x + s * 1.4, y - s * 0.1, x, y + s * 0.9)
                p.setPen(Qt.NoPen)
                p.setBrush(RawQColor(244, 114, 182, int(255 * a)))
                p.drawPath(path)
            elif q["k"] == "crumb":
                p.setPen(Qt.NoPen)
                p.setBrush(RawQColor(214, 196, 150, int(255 * a)))
                p.drawRect(QRectF(x - 1.5 * q["s"], y - 1.5 * q["s"], 3 * q["s"], 3 * q["s"]))
            elif q["k"] in ("zzz", "text"):
                f = p.font(); f.setBold(True)
                f.setPixelSize(int(11 + 6 * q["s"] * (k if q["k"] == "zzz" else 0.3)))
                p.setFont(f)
                p.setPen(RawQColor(203, 213, 225, int(230 * a)))
                p.drawText(QPointF(x, y), q["txt"] or "z")
            elif q["k"] == "star":
                p.save()
                p.translate(x, y)
                p.rotate(q["t"] * 360)
                p.setPen(Qt.NoPen)
                p.setBrush(RawQColor(253, 224, 71, int(255 * a)))
                s = 4.5 * q["s"]
                star = QPainterPath()
                for i in range(10):
                    r = s if i % 2 == 0 else s * 0.45
                    ang = math.pi / 5 * i - math.pi / 2
                    pt = QPointF(math.cos(ang) * r, math.sin(ang) * r)
                    star.moveTo(pt) if i == 0 else star.lineTo(pt)
                star.closeSubpath()
                p.drawPath(star)
                p.restore()
            elif q["k"] == "dust":
                p.setPen(Qt.NoPen)
                p.setBrush(RawQColor(148, 163, 184, int(120 * a)))
                r = 2 + 5 * k
                p.drawEllipse(QPointF(x, y), r, r)
        p.end()


class PetBubble(QWidget):
    """Облачко с репликой над мышкой."""

    def __init__(self, win):
        super().__init__(win)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background:transparent;")
        self.text = ""
        self._hide_at = 0
        self.hide()

    def say(self, text, anchor: QPoint, secs=2.6):
        text = pet_txt(text)
        self.text = text
        f = self.font(); f.setPixelSize(12); f.setBold(True)
        fm = QFontMetrics(f)
        parts = text.split("\n")
        w = min(260, max(fm.horizontalAdvance(x) for x in parts) + 22)
        lines = sum(max(1, math.ceil((fm.horizontalAdvance(x) + 22) / 260)) for x in parts)
        h = 14 + fm.height() * lines + 8
        self.resize(w, h)
        self.follow(anchor)
        self._hide_at = time.time() + secs
        self.show(); self.raise_()
        self.update()

    def follow(self, anchor: QPoint):
        win = self.parentWidget()
        x = max(4, min(win.width() - self.width() - 4, anchor.x() - self.width() // 2))
        y = max(46, anchor.y() - self.height())
        self.move(x, y)

    def check(self):
        if self.isVisible() and time.time() > self._hide_at:
            self.hide()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(1, 1, self.width() - 2, self.height() - 9)
        path = QPainterPath()
        path.addRoundedRect(r, 9, 9)
        tail = QPainterPath()
        cx = self.width() / 2.0
        tail.moveTo(cx - 6, r.bottom() - 1); tail.lineTo(cx, self.height() - 1); tail.lineTo(cx + 6, r.bottom() - 1)
        path = path.united(tail)
        p.setPen(QPen(RawQColor(71, 85, 105), 1))
        p.setBrush(RawQColor(248, 250, 252, 245))
        p.drawPath(path)
        f = p.font(); f.setPixelSize(12); f.setBold(True); p.setFont(f)
        p.setPen(RawQColor(30, 41, 59))
        p.drawText(r.adjusted(8, 2, -8, -2), Qt.AlignCenter | Qt.TextWordWrap, self.text)
        p.end()


class PetMemeSticker(QWidget):
    """Большой стикер с мемом, прицепленный к хвосту мышки. Текстовый мем
    читается прямо на стикере; картинка видна сразу, клик — во весь размер.
    ✕ в углу — убрать."""
    open_requested = pyqtSignal()
    dismissed = pyqtSignal()
    PAD = 12
    FRAME = 6

    COLORS = [((99, 102, 241), (236, 72, 153)), ((14, 165, 233), (34, 197, 94)),
              ((59, 130, 246), (147, 51, 234)), ((249, 115, 22), (236, 72, 153)),
              ((16, 185, 129), (59, 130, 246))]

    def __init__(self, win, meme):
        super().__init__(win)
        self.meme = meme
        self.born = time.time()
        self.side = 1               # 1 — мышка справа от стикера, -1 — слева
        self.grip_top = False       # мышку подняли — стикер висит под хвостом
        self._hover_x = False
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background:transparent;")
        self.setMouseTracking(True)
        self.content = self._build()
        cw, ch = self.content.width(), self.content.height()
        f, pad = self.FRAME, self.PAD
        self.card = QRectF(pad, pad, cw + 2 * f, ch + 2 * f)
        self.setFixedSize(int(self.card.right() + pad), int(self.card.bottom() + pad))
        if meme[0] == "img":
            self.setToolTip("Нажми — открыть во весь размер")
        self.show()

    # содержимое
    def _build(self):
        if self.meme[0] == "img":
            pm = QPixmap(self.meme[1])
            if pm.isNull():
                pm = QPixmap(200, 120); pm.fill(RawQColor(30, 41, 59))
            pm = pm.scaled(300, 220, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            if pm.width() < 140:
                pm = pm.scaledToWidth(140, Qt.SmoothTransformation)
            return pm
        emoji, text = self.meme[1]
        W = 330
        f = QFont(self.font()); f.setPixelSize(17); f.setBold(True)
        fm = QFontMetrics(f)
        tr = fm.boundingRect(QRect(0, 0, W - 36, 2000), Qt.AlignCenter | Qt.TextWordWrap, text)
        H = 22 + 44 + tr.height() + 24
        pm = QPixmap(W, H); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing); p.setRenderHint(QPainter.TextAntialiasing)
        c1, c2 = random.choice(self.COLORS)
        g = QLinearGradient(0, 0, W, H)
        g.setColorAt(0, RawQColor(*c1)); g.setColorAt(1, RawQColor(*c2))
        path = QPainterPath(); path.addRoundedRect(QRectF(0, 0, W, H), 8, 8)
        p.fillPath(path, QBrush(g))
        fe = QFont(self.font()); fe.setPixelSize(32); p.setFont(fe)
        p.setPen(RawQColor(255, 255, 255))
        p.drawText(QRectF(0, 14, W, 46), Qt.AlignCenter, emoji)
        p.setFont(f)
        p.setPen(RawQColor(0, 0, 0, 90))
        p.drawText(QRectF(18, 67, W - 36, tr.height() + 6), Qt.AlignCenter | Qt.TextWordWrap, text)
        p.setPen(RawQColor(255, 255, 255))
        p.drawText(QRectF(18, 66, W - 36, tr.height() + 6), Qt.AlignCenter | Qt.TextWordWrap, text)
        p.end()
        return pm

    # точка, за которую держит хвост (в координатах стикера)
    def grip(self):
        c = self.card
        x = c.right() - 3 if self.side > 0 else c.left() + 3
        y = c.top() + 10 if self.grip_top else c.bottom() - 14
        return QPointF(x, y)

    def x_rect(self):
        c = self.card
        x = c.left() - 4 if self.side > 0 else c.right() - 20
        return QRectF(x, c.top() - 4, 24, 24)

    def attach_to(self, tip: QPointF, floor_y: float):
        """Ставит стикер так, чтобы хвост держал его за угол."""
        h = self.card.height()
        self.grip_top = tip.y() + h + 12 < floor_y - 30
        g = self.grip()
        x = tip.x() - g.x()
        y = tip.y() - g.y()
        if not self.grip_top:
            y = min(y, floor_y - self.card.bottom())
        self.move(int(round(x)), int(round(y)))

    def mouseMoveEvent(self, e):
        hx = self.x_rect().contains(QPointF(e.pos()))
        if hx != self._hover_x:
            self._hover_x = hx
            self.update()
        if hx or self.meme[0] == "img":
            self.setCursor(QCursor(Qt.PointingHandCursor))
        else:
            self.setCursor(QCursor(Qt.ArrowCursor))

    def leaveEvent(self, e):
        self._hover_x = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        if self.x_rect().contains(QPointF(e.pos())):
            self.dismissed.emit()
        elif self.meme[0] == "img":
            self.open_requested.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        c = self.card
        p.setPen(Qt.NoPen)
        for i, a in ((6, 25), (3, 45)):
            p.setBrush(RawQColor(0, 0, 0, a))
            p.drawRoundedRect(c.translated(2, i), 11, 11)
        p.setBrush(RawQColor(250, 250, 249))
        p.drawRoundedRect(c, 11, 11)
        inner = c.adjusted(self.FRAME, self.FRAME, -self.FRAME, -self.FRAME)
        clip = QPainterPath(); clip.addRoundedRect(inner, 7, 7)
        p.save(); p.setClipPath(clip)
        p.drawPixmap(inner.topLeft(), self.content)
        p.restore()
        if self.meme[0] == "img" and self.meme[1].lower().endswith(".gif"):
            fb = QFont(self.font()); fb.setPixelSize(10); fb.setBold(True); p.setFont(fb)
            br = QRectF(inner.left() + 6, inner.bottom() - 22, 44, 16)
            p.setBrush(RawQColor(0, 0, 0, 150)); p.drawRoundedRect(br, 8, 8)
            p.setPen(RawQColor(255, 255, 255)); p.drawText(br, Qt.AlignCenter, "GIF ▶")
            p.setPen(Qt.NoPen)
        # хвост обвивает уголок
        g = self.grip()
        p.setPen(QPen(RawQColor(249, 168, 212), 2.6, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(g, 5.5, 4.0)
        # ✕
        xr = self.x_rect()
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(239, 68, 68) if self._hover_x else RawQColor(30, 41, 59, 220))
        p.drawEllipse(xr.center(), 10, 10)
        p.setPen(QPen(RawQColor(255, 255, 255), 2, Qt.SolidLine, Qt.RoundCap))
        cx, cy = xr.center().x(), xr.center().y()
        p.drawLine(QPointF(cx - 4, cy - 4), QPointF(cx + 4, cy + 4))
        p.drawLine(QPointF(cx - 4, cy + 4), QPointF(cx + 4, cy - 4))
        p.end()


class PetMemeViewer(QDialog):
    """Просмотр мема."""

    def __init__(self, win, meme, on_more, on_folder):
        super().__init__(win, Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setModal(False)
        self.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;border-radius:10px;}"
            "QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;font-weight:600;padding:6px 14px;}"
            "QPushButton:hover{border-color:#3b82f6;color:#ffffff;}")
        lay = QVBoxLayout(self); lay.setContentsMargins(14, 12, 14, 12); lay.setSpacing(10)
        head = QHBoxLayout()
        t = QLabel("🐭  %s принесла мем" % ((win.config.get("pet_name") or "Мышка") if hasattr(win, "config") else "Мышка"))
        t.setStyleSheet("color:#e2e8f0;font-size:13px;font-weight:700;")
        head.addWidget(t); head.addStretch()
        x = QPushButton("✕"); x.setFixedSize(28, 26); x.clicked.connect(self.close)
        x.setStyleSheet("QPushButton{background:transparent;border:none;color:#94a3b8;font-size:13px;padding:0;}"
                        "QPushButton:hover{background:#ef4444;color:#ffffff;border-radius:6px;}")
        head.addWidget(x)
        lay.addLayout(head)
        self.view = QLabel()
        self.view.setAlignment(Qt.AlignCenter)
        self.view.setStyleSheet("background:transparent;border:none;")
        lay.addWidget(self.view, 1)
        self.src_lbl = QLabel()
        self.src_lbl.setStyleSheet("color:#64748b;font-size:10px;")
        lay.addWidget(self.src_lbl)
        btns = QHBoxLayout()
        more = QPushButton("😂  Ещё мем"); more.clicked.connect(on_more)
        fold = QPushButton("📂  Добавить свои мемы"); fold.clicked.connect(on_folder)
        fold.setToolTip("Открыть общую папку с мемами — всё, что туда положишь,\n"
                        "мышка будет приносить всем")
        cl = QPushButton("Закрыть"); cl.clicked.connect(self.close)
        btns.addWidget(more); btns.addWidget(fold); btns.addStretch(); btns.addWidget(cl)
        lay.addLayout(btns)
        self.show_meme(meme)

    def show_meme(self, meme):
        if meme[0] == "img":
            mv = None
            if meme[1].lower().endswith(".gif"):
                mv = QMovie(meme[1])
            if mv is not None and mv.isValid():
                mv.jumpToFrame(0)
                sz = mv.currentPixmap().size()
                sz.scale(QSize(720, 520), Qt.KeepAspectRatio) if sz.width() > 720 or sz.height() > 520 else None
                mv.setScaledSize(sz)
                self.view.setMovie(mv); mv.start()
                self._movie = mv
            else:
                pm = QPixmap(meme[1])
                if pm.width() > 720 or pm.height() > 520:
                    pm = pm.scaled(720, 520, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                self.view.setPixmap(pm)
            self.src_lbl.setText(os.path.basename(meme[1]))
        else:
            self.view.setPixmap(self._text_card(*meme[1]))
            self.src_lbl.setText("встроенный мем")
        self.adjustSize()
        win = self.parentWidget()
        if win is not None:
            g = win.geometry()
            self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    @staticmethod
    def _text_card(emoji, text):
        w, h = 520, 300
        pm = QPixmap(w, h); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
        g = QLinearGradient(0, 0, w, h)
        pal = random.choice([((99, 102, 241), (236, 72, 153)), ((14, 165, 233), (34, 197, 94)),
                             ((249, 115, 22), (236, 72, 153)), ((30, 41, 59), (71, 85, 105))])
        g.setColorAt(0, RawQColor(*pal[0])); g.setColorAt(1, RawQColor(*pal[1]))
        path = QPainterPath(); path.addRoundedRect(QRectF(0, 0, w, h), 14, 14)
        p.fillPath(path, QBrush(g))
        f = p.font(); f.setPixelSize(46); p.setFont(f)
        p.setPen(RawQColor(255, 255, 255))
        p.drawText(QRectF(0, 18, w, 60), Qt.AlignCenter, emoji)
        f.setPixelSize(21); f.setBold(True); p.setFont(f)
        p.drawText(QRectF(24, 84, w - 48, h - 100), Qt.AlignCenter | Qt.TextWordWrap, text)
        p.end()
        return pm

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)


PET_MISCHIEF_LEVELS = {
    "low":    "Пищит, качает вкладки, прячется за край окна, носится как угорелая.",
    "medium": "Всё из «низкой» + грызёт кнопки (следы зубов на пару минут) "
              "и переименовывает заголовок окна.",
    "high":   "Всё из «средней» + выключает свет (остаётся только «фонарик» у курсора), "
              "ворует кнопку на 15 секунд (кликни по мышке — отдаст), трясёт окно "
              "и грызёт несколько кнопок подряд.",
}


class PetDarkness(QWidget):
    """«Мышка выключила свет»: окно темнеет, светло только вокруг курсора.
    Клики проходят насквозь — работать можно."""

    def __init__(self, win, secs=7.0):
        super().__init__(win)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background:transparent;")
        self.setGeometry(win.rect())
        self.t0 = time.time()
        self.secs = secs
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        self.show()

    def _tick(self):
        if time.time() - self.t0 > self.secs:
            self._timer.stop()
            self.deleteLater()
            return
        self.setGeometry(self.parentWidget().rect())
        self.update()

    def finish(self):
        self.secs = min(self.secs, time.time() - self.t0 + 0.6)

    def paintEvent(self, e):
        el = time.time() - self.t0
        k = min(1.0, el / 0.5, max(0.0, (self.secs - el) / 0.6))
        if k <= 0:
            return
        p = QPainter(self)
        c = self.mapFromGlobal(QCursor.pos())
        g = QRadialGradient(QPointF(c), 170)
        g.setColorAt(0.0, RawQColor(0, 0, 0, 0))
        g.setColorAt(0.55, RawQColor(0, 0, 0, int(40 * k)))
        g.setColorAt(1.0, RawQColor(2, 3, 8, int(228 * k)))
        p.fillRect(self.rect(), QBrush(g))
        p.end()


class PetLoot(QWidget):
    """Украденная кнопка (её снимок) на хвосте мышки."""
    clicked = pyqtSignal()
    PAD = 8

    def __init__(self, win, pix):
        super().__init__(win)
        if pix.width() > 170:
            pix = pix.scaledToWidth(170, Qt.SmoothTransformation)
        self.pix = pix
        self.side = 1
        self.grip_top = False
        self.card = QRectF(self.PAD, self.PAD, pix.width(), pix.height())
        self.setFixedSize(int(self.card.right() + self.PAD), int(self.card.bottom() + self.PAD))
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background:transparent;")
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setToolTip("Отобрать кнопку обратно")
        self.show()

    def grip(self):
        c = self.card
        return QPointF(c.right() - 2 if self.side > 0 else c.left() + 2, c.center().y())

    def attach_to(self, tip: QPointF, floor_y: float):
        g = self.grip()
        x, y = tip.x() - g.x(), tip.y() - g.y()
        y = min(y, floor_y - self.card.bottom())
        self.move(int(round(x)), int(round(y)))

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        c = self.card
        p.save()
        p.translate(c.center())
        p.rotate(-6 * self.side)
        p.translate(-c.center())
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(0, 0, 0, 60))
        p.drawRoundedRect(c.translated(2, 3), 8, 8)
        p.drawPixmap(c.topLeft(), self.pix)
        p.restore()
        p.setPen(QPen(RawQColor(249, 168, 212), 2.6, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(self.grip(), 5.0, 4.0)
        p.end()


# ── Игры с мышкой ────────────────────────────────────────────────────
# Мышка сама предлагает поиграть (или из её меню / настроек). Каждая игра —
# полупрозрачный слой поверх окна MAoS: перехватывает клики, чтобы игрок
# случайно ничего не нажал в программе. Esc или ✕ — выйти.

PET_GAMES = [
    ("mines", "🚩", "Сапёр-сыр",        "Сапёр-сыр? Обойди мышеловки и доберись до сыра! 🧀"),
    ("hide",  "🙈", "Прятки",           "Поиграем в прятки? Спрячусь в любой вкладке — найди! 🙈"),
    ("ttt",   "⭕", "Крестики-нолики",   "Сыграем в крестики-нолики? ❌⭕"),
    ("catch", "🐭", "Поймай мышку",      "Спорим, не поймаешь? 🐭💨"),
    ("shell", "🧀", "Напёрстки",         "Угадаешь, где сыр? 🧀"),
    ("pairs", "🃏", "Пары",              "Сыграем в пары? Проверим память! 🃏"),
]
PET_GAME_BY_ID = {g[0]: g for g in PET_GAMES}


class _PetRelBar(QWidget):
    """Шкала отношений с мышкой: −100…+100, цвет от красного к розовому."""

    def __init__(self, value, parent=None):
        super().__init__(parent)
        self.value = value
        self.setFixedHeight(40)

    def set_value(self, v):
        self.value = float(v)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        v = max(-100.0, min(100.0, self.value))
        title = PET_REL_LEVELS[-1][2]
        for lo, key, t_ in PET_REL_LEVELS:
            if v >= lo:
                title = t_
                break
        f = p.font(); f.setPixelSize(12); f.setBold(True); p.setFont(f)
        p.setPen(QColor("#e2e8f0"))
        p.drawText(QRectF(0, 0, self.width() - 60, 18), Qt.AlignLeft | Qt.AlignVCenter, title)
        p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(self.width() - 60, 0, 60, 18), Qt.AlignRight | Qt.AlignVCenter, "%+d" % round(v))
        r = QRectF(0, 24, self.width(), 10)
        g = QLinearGradient(r.topLeft(), r.topRight())
        g.setColorAt(0.0, RawQColor(220, 38, 38)); g.setColorAt(0.4, RawQColor(250, 204, 21))
        g.setColorAt(0.6, RawQColor(148, 163, 184)); g.setColorAt(1.0, RawQColor(236, 72, 153))
        p.setPen(Qt.NoPen); p.setBrush(QBrush(g)); p.setOpacity(0.35)
        p.drawRoundedRect(r, 5, 5)
        p.setOpacity(1.0)
        x = r.left() + (v + 100) / 200 * r.width()
        p.setBrush(RawQColor(255, 255, 255)); p.setPen(QPen(RawQColor(15, 23, 42), 2))
        p.drawEllipse(QPointF(x, r.center().y()), 7, 7)
        p.end()


class PetInvite(QWidget):
    """Карточка-приглашение над мышкой: «Давай!» / «Не сейчас»."""
    accepted = pyqtSignal(str)
    declined = pyqtSignal()

    def __init__(self, win, kind):
        super().__init__(win)
        self.kind = kind
        self.born = time.time()
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName("petInvite")
        self.setStyleSheet(
            "QWidget#petInvite{background:#f8fafc;border:1px solid #475569;border-radius:12px;}"
            "QLabel{color:#1e293b;font-size:12px;font-weight:700;background:transparent;}"
            "QPushButton{border:none;border-radius:7px;font-size:12px;font-weight:700;padding:5px 12px;}")
        lay = QVBoxLayout(self); lay.setContentsMargins(12, 10, 12, 10); lay.setSpacing(8)
        lbl = QLabel(pet_txt(PET_GAME_BY_ID[kind][3])); lbl.setWordWrap(True)
        lay.addWidget(lbl)
        row = QHBoxLayout(); row.setSpacing(8)
        yes = QPushButton("Давай!")
        yes.setStyleSheet("QPushButton{background:#22c55e;color:#ffffff;}QPushButton:hover{background:#16a34a;}")
        no = QPushButton("Не сейчас")
        no.setStyleSheet("QPushButton{background:#e2e8f0;color:#334155;}QPushButton:hover{background:#cbd5e1;}")
        yes.clicked.connect(lambda: self.accepted.emit(self.kind))
        no.clicked.connect(self.declined.emit)
        row.addWidget(yes); row.addWidget(no)
        lay.addLayout(row)
        self.setFixedWidth(230)
        self.adjustSize()
        self.show()
        self.raise_()

    def follow(self, anchor):
        win = self.parentWidget()
        x = max(6, min(win.width() - self.width() - 6, anchor.x() - self.width() // 2))
        y = max(46, anchor.y() - self.height() - 6)
        self.move(x, y)

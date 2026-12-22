# -*- coding: utf-8 -*-
# MAoS · модуль «pet_games» — питомец: мини-игры.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class PetGameBase(QWidget):
    """Общий каркас игры: затемнение, панель с названием и счётом, ✕,
    итог с кнопками «Ещё раз» / «Хватит»."""
    TITLE = ""
    DIM = 110

    def __init__(self, pet):
        super().__init__(pet.win)
        self.pet = pet
        self.win = pet.win
        self.setGeometry(self.win.rect())
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.t = 0.0
        self.result = None           # (текст, победа)
        self._btns = []
        self._last = time.time()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        self.font_b = QFont(self.font()); self.font_b.setBold(True)
        pet.game = self
        self.show()
        self.raise_()
        self.setFocus()
        self.setup()
        pet.raise_all()

    # переопределяют игры
    def setup(self):
        pass

    def step(self, dt):
        pass

    def draw(self, p):
        pass

    def click(self, pos):
        pass

    def status(self):
        return ""

    def drive_pet(self, dt):
        pass

    def pet_pressed(self):
        pass

    def relayout(self):
        pass

    # ── общее ───────────────────────────────────────────────────────
    def _tick(self):
        now = time.time()
        dt = min(0.05, now - self._last)
        self._last = now
        self.t += dt
        if self.result is None:
            self.step(dt)
        elif now - self.result_t > 12:
            self.close_game()
            return
        self.update()

    def finish(self, text, won):
        if self.result is not None:
            return
        self.result = (text, won)
        self.result_t = time.time()
        pet = self.pet
        pet.happy = min(1.0, pet.happy + 0.4)
        pet.rel_change(+4, "игра")
        try:
            pet.diary.count("games")
            if won:
                pet.diary.count("games_won")
            gname = self.TITLE or "игру"
            pet.diary.note("game", "играли в «%s» — %s" % (gname, "он выиграл" if won else "я победила 😼"),
                           merge=0)
        except Exception:
            pass
        try:
            self.win._achv_track("pet_games")
            if won:
                self.win._achv_track("pet_games_won")
        except Exception:
            pass
        pet.say("game_user_won" if won else "game_pet_won", 3.0)

    def restart(self):
        self.result = None
        self.t = 0.0
        self.setup()

    def close_game(self):
        self.timer.stop()
        if self.pet.game is self:
            self.pet.game = None
            self.pet.end_game()
        self.hide()
        self.deleteLater()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.relayout()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close_game()
        else:
            super().keyPressEvent(e)

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        pos = QPointF(e.pos())
        if self._close_rect().contains(pos):
            self.close_game()
            return
        if self.result is not None:
            for r, key in self._btns:
                if r.contains(pos):
                    if key == "again":
                        self.restart()
                    else:
                        self.close_game()
                    return
            return
        self.click(pos)

    def _bar_rect(self):
        return QRectF(self.width() / 2 - 230, 48, 460, 40)

    def _close_rect(self):
        b = self._bar_rect()
        return QRectF(b.right() - 36, b.top() + 6, 28, 28)

    def text(self, p, rect, s, size=14, col=(255, 255, 255), bold=True, align=Qt.AlignCenter, alpha=255):
        s = pet_txt(s)
        f = QFont(self.font()); f.setPixelSize(size); f.setBold(bold)
        p.setFont(f)
        p.setPen(RawQColor(0, 0, 0, int(alpha * 0.45)))
        p.drawText(rect.translated(1, 1), align, s)
        p.setPen(RawQColor(*col, int(alpha)))
        p.drawText(rect, align, s)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), RawQColor(5, 8, 16, self.DIM))
        self.draw(p)
        # панель
        b = self._bar_rect()
        p.setPen(QPen(RawQColor(71, 85, 105), 1))
        p.setBrush(RawQColor(15, 23, 42, 235))
        p.drawRoundedRect(b, 12, 12)
        self.text(p, QRectF(b.left() + 14, b.top(), 220, b.height()), "🐭  " + self.TITLE, 14,
                  (226, 232, 240), align=Qt.AlignVCenter | Qt.AlignLeft)
        self.text(p, QRectF(b.left() + 150, b.top(), b.width() - 200, b.height()), self.status(), 13,
                  (148, 163, 184), align=Qt.AlignVCenter | Qt.AlignRight)
        cr = self._close_rect()
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(51, 65, 85))
        p.drawEllipse(cr)
        self.text(p, cr, "✕", 13, (226, 232, 240))
        if self.result is not None:
            self._draw_result(p)
        p.end()

    def _draw_result(self, p):
        text, won = self.result
        W, H = self.width(), self.height()
        r = QRectF(W / 2 - 200, H / 2 - 80, 400, 150)
        p.setPen(QPen(RawQColor(34, 197, 94) if won else RawQColor(236, 72, 153), 2))
        p.setBrush(RawQColor(15, 23, 42, 240))
        p.drawRoundedRect(r, 16, 16)
        self.text(p, QRectF(r.left(), r.top() + 14, r.width(), 40), "🎉 Победа!" if won else "🐭 Мышка победила",
                  20, (134, 239, 172) if won else (249, 168, 212))
        self.text(p, QRectF(r.left() + 10, r.top() + 52, r.width() - 20, 30), text, 14, (226, 232, 240), bold=False)
        self._btns = []
        for i, (key, lbl) in enumerate((("again", "Ещё раз"), ("quit", "Хватит"))):
            br = QRectF(r.center().x() - 150 + i * 160, r.bottom() - 52, 140, 36)
            p.setPen(Qt.NoPen)
            p.setBrush(RawQColor(34, 197, 94) if key == "again" else RawQColor(51, 65, 85))
            p.drawRoundedRect(br, 9, 9)
            self.text(p, br, lbl, 13)
            self._btns.append((br, key))

    def place_pet(self, x, y, face=None, state="idle"):
        pet = self.pet
        pet.x, pet.y = float(x), float(y)
        if face is not None:
            pet.face = face
        if pet.state != state:
            pet._set(state)
        if not pet.isVisible():
            pet.show()
        pet.raise_()


# ── Прятки ───────────────────────────────────────────────────────────
class _PetHitZone(QWidget):
    """Невидимая кликабельная зона поверх «прозрачной» игры: панель и итог."""

    def __init__(self, game):
        super().__init__(game.win)
        self.game = game
        self.setCursor(Qt.PointingHandCursor)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.game._hit(QPointF(self.mapTo(self.game.win, e.pos())))


class PetHideSeek(PetGameBase):
    """Прятки без блокировки окна: мышка прячется за любой элемент
    в любой вкладке, а ты спокойно кликаешь и переключаешь вкладки.
    Нашёл — кликни по элементу, за которым она сидит."""
    TITLE = "Прятки"
    DIM = 0
    LIMIT = 180                  # секунд на поиски

    def __init__(self, pet):
        prev = QApplication.focusWidget()
        self.hit = None
        self._filter_on = False
        super().__init__(pet)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.timer.setInterval(33)
        try:
            if prev is not None and prev.isVisible():
                prev.setFocus()
        except RuntimeError:
            pass

    # ── выбор укрытия ───────────────────────────────────────────────
    def _pages(self):
        st = getattr(self.win, "stack", None)
        if st is None:
            return []
        return [st.widget(i) for i in range(st.count())]

    def _page_of(self, w):
        for i, pg in enumerate(self._pages()):
            if pg is w or pg.isAncestorOf(w):
                return i
        return None

    def _tab_name(self, idx):
        if idx is None:
            return ""
        pg = self._pages()[idx]
        for label, wdg in getattr(self.win, "_tab_widgets", {}).items():
            if wdg is pg:
                return label.split("  ", 1)[-1].strip()
        return ""

    def _spot_ok(self, w, own, area):
        if w in own or w.window() is not self.win:
            return False
        if not isinstance(w, (QPushButton, QLabel, QLineEdit, QComboBox, QListWidget,
                              QTextEdit, QPlainTextEdit)):
            return False
        sb = getattr(self.win, "_sidebar_widget", None)
        if sb is not None and (sb is w or sb.isAncestorOf(w)):
            return False                    # кнопки вкладок — не прячемся
        sp = getattr(self.win, "_settings_panel", None)
        if sp is not None and (sp is w or sp.isAncestorOf(w)):
            return False
        if isinstance(w, QLabel):
            pm = w.pixmap()
            if not (w.text() or "").strip() and (pm is None or pm.isNull()):
                return False
        if isinstance(w, QPushButton) and not (w.text() or "").strip() and w.icon().isNull():
            return False
        if w.width() < 40 or w.height() < 18 or w.width() * w.height() > area * 0.25:
            return False
        return True

    def _pick_spot(self):
        own = {self, self.pet, self.pet.fx, self.pet.bubble, self.hit}
        area = self.win.width() * self.win.height()
        by_tab = {}
        for w in self.win.findChildren(QWidget):
            try:
                if not self._spot_ok(w, own, area):
                    continue
                idx = self._page_of(w)
                if idx is None:
                    if not w.isVisible():
                        continue
                else:
                    # виден на своей вкладке (не в свёрнутом/скрытом блоке)
                    if not w.isVisibleTo(self._pages()[idx]):
                        continue
                by_tab.setdefault(idx, []).append(w)
            except RuntimeError:
                continue
        if not by_tab:
            return None, None
        # сначала вкладка (чтобы не пряталась всё время в самой «густой»), потом элемент
        idx = random.choice(list(by_tab))
        return random.choice(by_tab[idx]), idx

    # ── игра ────────────────────────────────────────────────────────
    def setup(self):
        self.found = False
        self.notes = []
        self.peek = None
        self.peek_t = 3.0
        self.clicks = 0
        self.hints = 0
        self._last_ts = None
        self._drawn = []
        self._tab_idx = self.win.stack.currentIndex() if hasattr(self.win, "stack") else -1
        if self.hit is None:
            self.hit = _PetHitZone(self)
        self.target, self.tab = self._pick_spot()
        if self.target is None:
            self.pet.say("тут негде спрятаться 🥲")
            QTimer.singleShot(0, self.close_game)
            return
        for _ in range(10):
            self.pet.fx.add("dust", self.pet.x + random.uniform(-20, 20), self.pet.y - random.uniform(0, 30),
                            vx=random.uniform(-40, 40), vy=-random.uniform(10, 40), life=0.7)
        self.pet.hide()
        self.pet.bubble.hide()
        self._note(self._bar_rect().center() - QPointF(0, 46),
                   "раз, два, три — ищи! 🙈 я в любой вкладке", 3.5, wide=True)
        if not self._filter_on:
            QApplication.instance().installEventFilter(self)
            self._filter_on = True
        self._place_hit()
        self.update()

    def restart(self):
        self.result = None
        self.t = 0.0
        self.setup()

    def _rect(self):
        """Где укрытие на экране — или None, если оно сейчас не видно (другая вкладка)."""
        try:
            if self.target is None or not self.target.isVisible():
                return None
            tgt = self.target
            box = QRect(0, 0, tgt.width(), tgt.height())
            if isinstance(tgt, QLabel):
                # надпись бывает шире своего текста — прячемся за самим текстом
                txt = tgt.text() or ""
                pm = tgt.pixmap()
                if txt.strip() and (pm is None or pm.isNull()) and not Qt.mightBeRichText(txt):
                    flags = int(tgt.alignment()) | (Qt.TextWordWrap if tgt.wordWrap() else 0)
                    br = QFontMetrics(tgt.font()).boundingRect(tgt.contentsRect(), flags, txt)
                    box = br.adjusted(-4, -2, 4, 2).intersected(box)
            tl = tgt.mapTo(self.win, box.topLeft())
            return QRectF(tl.x(), tl.y(), box.width(), box.height())
        except RuntimeError:
            self.target = None
            return None

    def _note(self, pos, text, secs=1.4, wide=False):
        self.notes.append((QPointF(pos), text, time.time(), secs, wide))
        self.notes = self.notes[-6:]

    def status(self):
        left = max(0, int(self.LIMIT - self.t))
        return "⏱ %d:%02d" % (left // 60, left % 60)

    def _bar_rect(self):
        return QRectF(self.width() - 330, self.height() - 58, 310, 40)

    def _close_rect(self):
        b = self._bar_rect()
        return QRectF(b.right() - 36, b.top() + 6, 28, 28)

    def _result_rect(self):
        return QRectF(self.width() / 2 - 200, self.height() / 2 - 80, 400, 150)

    def _place_hit(self):
        if self.hit is None:
            return
        r = self._result_rect() if self.result is not None else self._close_rect()
        self.hit.setGeometry(r.toAlignedRect())
        self.hit.show()
        self.hit.raise_()

    def _hit(self, pos):
        """Клик по нашей зоне: ✕ (сдаюсь) или кнопки итога."""
        if self._close_rect().contains(pos) and self.result is None:
            self._reveal(False, gave_up=True)
            return
        if self.result is not None:
            for r, key in self._btns:
                if r.contains(pos):
                    if key == "again":
                        self.restart()
                    else:
                        self.close_game()
                    return

    def eventFilter(self, obj, ev):
        # смотрим на клики по окну, ничего не перехватывая
        try:
            if (ev.type() == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton
                    and self.result is None and not self.found and isinstance(obj, QWidget)
                    and obj.window() is self.win and obj is not self.hit):
                ts = ev.timestamp()
                if ts != self._last_ts:          # одно нажатие всплывает по родителям — считаем раз
                    self._last_ts = ts
                    sb = getattr(self.win, "_sidebar_widget", None)
                    in_side = sb is not None and (sb is obj or sb.isAncestorOf(obj))
                    pos = QPointF(self.mapFromGlobal(ev.globalPos()))
                    QTimer.singleShot(0, lambda p=pos, s=in_side: self._guess(p, s))
        except RuntimeError:
            pass
        return False

    def _guess(self, pos, in_sidebar):
        if self.found or self.result is not None:
            return
        r = self._rect()
        if r is not None and r.adjusted(-8, -8, 8, 8).contains(pos):
            self._reveal(True)
            return
        if in_sidebar:
            return                              # переключение вкладок — без подсказок
        self.clicks += 1
        if r is None:
            t = random.choice(["❄ не в этой вкладке", "холодно ❄ тут меня нет", "❄❄"])
        else:
            dx = max(r.left() - pos.x(), 0, pos.x() - r.right())
            dy = max(r.top() - pos.y(), 0, pos.y() - r.bottom())
            d = math.hypot(dx, dy)
            if d > 450:
                t = "прохладно"
            elif d > 260:
                t = "тепло"
            elif d > 140:
                t = "горячо 🔥"
            else:
                t = "очень горячо!! 🔥🔥"
        self._note(pos, t)

    def step(self, dt):
        if self.found:
            return
        if self.target is None:
            self._reveal(False)
            return
        idx = self.win.stack.currentIndex()
        if idx != self._tab_idx:
            self._tab_idx = idx
            if self._rect() is not None:
                self.peek_t = min(self.peek_t, random.uniform(0.8, 1.6))   # шуршит, когда ты рядом
            QTimer.singleShot(450, self._place_hit)
        self.peek_t -= dt
        if self.peek_t <= 0:
            if self._rect() is not None:
                self.peek = (random.choice(["l", "r", "b"]), random.uniform(0.25, 0.75), time.time())
            self.peek_t = max(2.2, 6.5 - self.t / 30.0)
        # подсказки по времени
        if self.hints == 0 and self.t > 60:
            self.hints = 1
            name = self._tab_name(self.tab)
            self._note(self._bar_rect().center() - QPointF(0, 46),
                       "подсказка: я во вкладке «%s» 👀" % name if name else "подсказка: я не во вкладке 😼",
                       5.0, wide=True)
        elif self.hints == 1 and self.t > 120:
            self.hints = 2
            self._note(self._bar_rect().center() - QPointF(0, 46), "я шуршу всё громче… 🐭", 4.0, wide=True)
        if self.t > self.LIMIT:
            self._reveal(False)

    def _reveal(self, won, gave_up=False):
        if self.found:
            return
        self.found = True
        if not won and self.tab is not None and hasattr(self.win, "_switch_tab") \
                and self.win.stack.currentIndex() != self.tab:
            try:
                self.win._switch_tab(self.tab)     # показываем, где сидела
            except Exception:
                pass
        QTimer.singleShot(60 if won else 420, lambda: self._show_found(won, gave_up))

    def _show_found(self, won, gave_up):
        r = self._rect()
        if r is not None:
            self.place_pet(r.center().x(), r.bottom(), state="present")
            for _ in range(8 if won else 3):
                self.pet.fx.add("star" if won else "dust", r.center().x() + random.uniform(-25, 25),
                                r.center().y(), vx=random.uniform(-60, 60), vy=-random.uniform(40, 90), life=0.8)
        else:
            self.place_pet(self.win.width() / 2, self.pet._floor(), state="present")
        name = self._tab_name(self.tab)
        where = " во вкладке «%s»" % name if name else ""
        if won:
            secs = int(self.t)
            best = int(self.win.config.get("pet_hide_best", 0) or 0)
            rec = best == 0 or secs < best
            if rec:
                self.win.config["pet_hide_best"] = secs
                try:
                    save_config(self.win.config)
                except Exception:
                    pass
            text = "Нашёл за %d:%02d%s" % (secs // 60, secs % 60, " — рекорд!" if rec else "")
        else:
            text = ("Сдался? Я сидела%s 😼" if gave_up else "Время вышло! Я сидела%s") % where
        self.finish(text, won)
        self._place_hit()

    def _tick(self):
        now = time.time()
        dt = min(0.05, now - self._last)
        self._last = now
        self.t += dt
        if self.result is None:
            self.step(dt)
        elif now - self.result_t > 12:
            self.close_game()
            return
        # перерисовываем только то, что рисуем, а не всё окно
        cur = self._regions()
        reg = QRegion()
        for r in cur + self._drawn:
            reg = reg.united(r)
        self._drawn = cur
        if self.hit is not None and int(self.t * 2) != int((self.t - dt) * 2):
            self.hit.raise_()
        self.update(reg)

    def _regions(self):
        out = [self._bar_rect().adjusted(-4, -4, 4, 4).toAlignedRect()]
        r = self._rect()
        if r is not None and self.peek is not None:
            out.append(r.adjusted(-30, -30, 30, 30).toAlignedRect())
        for pos, text, t0, secs, wide in self.notes:
            out.append(self._note_rect(pos, wide, time.time() - t0, text).adjusted(-4, -16, 4, 16).toAlignedRect())
        if self.result is not None:
            out.append(self._result_rect().adjusted(-4, -4, 4, 4).toAlignedRect())
        return out

    def _note_rect(self, pos, wide, age, text=None):
        if text is not None:
            f = QFont(self.font()); f.setPixelSize(13); f.setBold(True)
            w = float(QFontMetrics(f).horizontalAdvance(text) + 28)
        else:
            w = 420.0 if wide else 220.0
        x = max(4.0, min(self.width() - w - 4, pos.x() - w / 2))
        y = max(40.0, min(self.height() - 30.0, pos.y() - 34 - age * 10))
        return QRectF(x, y, w, 26)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        self.draw(p)
        b = self._bar_rect()
        p.setPen(QPen(RawQColor(71, 85, 105), 1))
        p.setBrush(RawQColor(15, 23, 42, 235))
        p.drawRoundedRect(b, 12, 12)
        self.text(p, QRectF(b.left() + 14, b.top(), 160, b.height()), "🙈  Прятки", 14,
                  (226, 232, 240), align=Qt.AlignVCenter | Qt.AlignLeft)
        self.text(p, QRectF(b.left() + 120, b.top(), b.width() - 170, b.height()), self.status(), 13,
                  (148, 163, 184), align=Qt.AlignVCenter | Qt.AlignRight)
        cr = self._close_rect()
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(51, 65, 85))
        p.drawEllipse(cr)
        self.text(p, cr, "✕", 13, (226, 232, 240))
        if self.result is not None:
            self._draw_result(p)
        p.end()

    def draw(self, p):
        now = time.time()
        if self.peek is not None and not self.found:
            side, k, t0 = self.peek
            age = now - t0
            r = self._rect()
            if r is not None and age < 1.0:
                wig = math.sin(age * 18) * 3
                p.setPen(QPen(RawQColor(249, 168, 212), 3.0, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                path = QPainterPath()
                if side == "l":
                    x0, y0 = r.left(), r.top() + r.height() * k
                    path.moveTo(x0, y0); path.cubicTo(x0 - 8, y0 + wig, x0 - 12, y0 - 8, x0 - 18, y0 - 4 + wig)
                elif side == "r":
                    x0, y0 = r.right(), r.top() + r.height() * k
                    path.moveTo(x0, y0); path.cubicTo(x0 + 8, y0 + wig, x0 + 12, y0 - 8, x0 + 18, y0 - 4 + wig)
                else:
                    x0, y0 = r.left() + r.width() * k, r.bottom()
                    path.moveTo(x0, y0); path.cubicTo(x0 + wig, y0 + 8, x0 - 8, y0 + 12, x0 - 4 + wig, y0 + 18)
                p.drawPath(path)
            elif age >= 1.0:
                self.peek = None
        keep = []
        for pos, text, t0, secs, wide in self.notes:
            age = now - t0
            if age > secs:
                continue
            keep.append((pos, text, t0, secs, wide))
            a = 1.0 - max(0.0, age - secs + 0.5) / 0.5
            rr = self._note_rect(pos, wide, age, text)
            p.setPen(Qt.NoPen)
            p.setBrush(RawQColor(15, 23, 42, int(220 * a)))
            p.drawRoundedRect(rr, 8, 8)
            self.text(p, rr, text, 13, (255, 255, 255), alpha=255 * a)
        self.notes = keep

    def relayout(self):
        self._place_hit()

    def close_game(self):
        if self._filter_on:
            try:
                QApplication.instance().removeEventFilter(self)
            except RuntimeError:
                pass
            self._filter_on = False
        if self.hit is not None:
            try:
                self.hit.hide(); self.hit.deleteLater()
            except RuntimeError:
                pass
            self.hit = None
        super().close_game()


# ── Крестики-нолики ─────────────────────────────────────────────────
class PetTicTacToe(PetGameBase):
    TITLE = "Крестики-нолики"
    LINES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

    def setup(self):
        self.board = [None] * 9
        self.user_first = not getattr(self, "user_first", False)
        self.turn = "X" if self.user_first else "O"
        self.wait = 0.9 if self.turn == "O" else 0.0
        self.win_line = None
        self.score = getattr(self, "score", [0, 0, 0])      # ты / мышка / ничьи
        self.anim = {}                                       # клетка → время появления
        self.relayout()
        self.pet.say("ты ходишь первым ✖" if self.user_first else "я начинаю ⭕", 2.0)

    def relayout(self):
        S = min(330.0, self.height() * 0.5, self.width() * 0.45)
        self.board_r = QRectF(self.width() / 2 - S / 2, self.height() / 2 - S / 2 + 20, S, S)

    def drive_pet(self, dt):
        r = self.board_r
        st = "pet" if self.wait > 0 and self.turn == "O" else "idle"
        if self.result is not None:
            st = "present"
        self.place_pet(r.right() + 70, r.bottom(), face=-1, state=st)

    def status(self):
        return "Ты %d · Мышка %d · Ничьи %d" % tuple(self.score)

    def _cell_rect(self, i):
        r = self.board_r
        c = r.width() / 3
        return QRectF(r.left() + (i % 3) * c, r.top() + (i // 3) * c, c, c)

    def _winner(self, b):
        for a, c, d in self.LINES:
            if b[a] and b[a] == b[c] == b[d]:
                return b[a], (a, c, d)
        if all(b):
            return "draw", None
        return None, None

    def _minimax(self, b, player):
        w, _ = self._winner(b)
        if w == "O":
            return 1, None
        if w == "X":
            return -1, None
        if w == "draw":
            return 0, None
        best = None
        for i in range(9):
            if b[i] is None:
                b[i] = player
                sc, _ = self._minimax(b, "X" if player == "O" else "O")
                b[i] = None
                if best is None or (player == "O" and sc > best[0]) or (player == "X" and sc < best[0]):
                    best = (sc, i)
        return best

    def step(self, dt):
        if self.turn == "O" and self.result is None:
            self.wait -= dt
            if self.wait <= 0:
                empty = [i for i in range(9) if self.board[i] is None]
                if random.random() < 0.22 and len(empty) > 1:
                    i = random.choice(empty)                  # мышка тоже ошибается
                else:
                    i = self._minimax(list(self.board), "O")[1]
                self._place(i, "O")

    def click(self, pos):
        if self.turn != "X":
            return
        for i in range(9):
            if self.board[i] is None and self._cell_rect(i).contains(pos):
                self._place(i, "X")
                return

    def _place(self, i, who):
        self.board[i] = who
        self.anim[i] = time.time()
        w, line = self._winner(self.board)
        if w:
            self.win_line = line
            if w == "X":
                self.score[0] += 1
                self.finish("Три в ряд — ты выиграл!", True)
            elif w == "O":
                self.score[1] += 1
                self.finish("Три нолика в ряд 😼", False)
            else:
                self.score[2] += 1
                self.result = ("Ничья 🤝", False)
                self.result_t = time.time()
                self.pet.say("ничья! ещё?", 2.0)
            return
        self.turn = "O" if who == "X" else "X"
        if self.turn == "O":
            self.wait = random.uniform(0.6, 1.3)
            if random.random() < 0.35:
                self.pet.say("ttt_think", 1.2)

    def draw(self, p):
        r = self.board_r
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(15, 23, 42, 220))
        p.drawRoundedRect(r.adjusted(-16, -16, 16, 16), 18, 18)
        c = r.width() / 3
        p.setPen(QPen(RawQColor(148, 163, 184), 3, Qt.SolidLine, Qt.RoundCap))
        for k in (1, 2):
            p.drawLine(QPointF(r.left() + c * k, r.top() + 8), QPointF(r.left() + c * k, r.bottom() - 8))
            p.drawLine(QPointF(r.left() + 8, r.top() + c * k), QPointF(r.right() - 8, r.top() + c * k))
        now = time.time()
        for i, v in enumerate(self.board):
            if v is None:
                continue
            cr = self._cell_rect(i).adjusted(c * 0.22, c * 0.22, -c * 0.22, -c * 0.22)
            k = min(1.0, (now - self.anim.get(i, 0)) / 0.18)
            cr = QRectF(cr.center().x() - cr.width() / 2 * k, cr.center().y() - cr.height() / 2 * k,
                        cr.width() * k, cr.height() * k)
            if v == "X":
                p.setPen(QPen(RawQColor(96, 165, 250), 8, Qt.SolidLine, Qt.RoundCap))
                p.drawLine(cr.topLeft(), cr.bottomRight())
                p.drawLine(cr.topRight(), cr.bottomLeft())
            else:
                p.setPen(QPen(RawQColor(244, 114, 182), 8, Qt.SolidLine, Qt.RoundCap))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(cr)
        if self.win_line:
            a = self._cell_rect(self.win_line[0]).center()
            b = self._cell_rect(self.win_line[2]).center()
            p.setPen(QPen(RawQColor(250, 204, 21, 230), 7, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(a, b)
        if self.result is None:
            hint = "Твой ход — ставь ✖" if self.turn == "X" else "Мышка думает…"
            self.text(p, QRectF(r.left(), r.bottom() + 24, r.width(), 24), hint, 13, (203, 213, 225), bold=False)


# ── Поймай мышку ─────────────────────────────────────────────────────
class PetCatch(PetGameBase):
    TITLE = "Поймай мышку"
    DIM = 60
    DURATION = 25.0

    def setup(self):
        self.score = 0
        self.misses = 0
        self.hop = None              # (x0, y0, x1, y1, t0, T)
        self.stay = 0.6
        self.notes = []
        self._next_spot(first=True)

    def status(self):
        left = max(0, int(self.DURATION - self.t))
        return "Поймал: %d · Мимо: %d · %d с" % (self.score, self.misses, left)

    def _next_spot(self, first=False):
        W, H = self.width(), self.height()
        for _ in range(20):
            x = random.uniform(70, W - 70)
            y = random.uniform(150, H - 20)
            if abs(x - self.pet.x) + abs(y - self.pet.y) > 220 or first:
                break
        T = max(0.2, 0.34 - self.score * 0.008)
        self.hop = (self.pet.x, self.pet.y, x, y, time.time(), T)
        self.stay = max(0.35, 1.05 - self.score * 0.06)

    def drive_pet(self, dt):
        if self.hop is None:
            return
        x0, y0, x1, y1, t0, T = self.hop
        k = (time.time() - t0) / T
        if k < 1.0:
            x = x0 + (x1 - x0) * k
            y = y0 + (y1 - y0) * k - math.sin(math.pi * k) * 90
            self.pet.vy = -300 if k < 0.5 else 300
            self.place_pet(x, y, face=1 if x1 > x0 else -1, state="jump")
        else:
            self.place_pet(x1, y1, state="idle" if self.result is None else "present")
            if self.result is None and time.time() - t0 - T > self.stay:
                self._next_spot()

    def step(self, dt):
        if self.t >= self.DURATION:
            best = int(self.win.config.get("pet_catch_best", 0))
            rec = self.score > best
            if rec:
                self.win.config["pet_catch_best"] = self.score
            self.finish("Поймал %d раз%s" % (self.score, " — новый рекорд!" if rec else " (рекорд %d)" % best),
                        self.score >= 8)

    def pet_pressed(self):
        if self.result is not None:
            return
        self.score += 1
        try:
            self.win._achv_track("pet_caught")
        except Exception:
            pass
        for _ in range(7):
            self.pet.fx.add("star", self.pet.x + random.uniform(-15, 15), self.pet.y - 30,
                            vx=random.uniform(-80, 80), vy=-random.uniform(40, 110), life=0.7, size=0.8)
        self.pet.say("catch_hit", 0.9)
        self._next_spot()

    def click(self, pos):
        self.misses += 1
        self.notes.append((QPointF(pos), time.time()))
        self.notes = self.notes[-5:]

    def draw(self, p):
        now = time.time()
        for pos, t0 in self.notes:
            age = now - t0
            if age < 0.8:
                self.text(p, QRectF(pos.x() - 50, pos.y() - 30 - age * 20, 100, 20), "мимо", 13,
                          (248, 113, 113), alpha=255 * (1 - age / 0.8))
        # полоска времени
        k = max(0.0, 1.0 - self.t / self.DURATION)
        b = self._bar_rect()
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(255, 255, 255, 40))
        p.drawRoundedRect(QRectF(b.left(), b.bottom() + 6, b.width(), 5), 2, 2)
        p.setBrush(RawQColor(34, 197, 94) if k > 0.3 else RawQColor(239, 68, 68))
        p.drawRoundedRect(QRectF(b.left(), b.bottom() + 6, b.width() * k, 5), 2, 2)


# ── Напёрстки ────────────────────────────────────────────────────────
class PetShell(PetGameBase):
    TITLE = "Напёрстки"
    ROUNDS = 5

    def setup(self):
        self.round = 0
        self.score = 0
        self._new_round()

    def _new_round(self):
        self.round += 1
        self.cups = [0, 1, 2]                 # стаканчик → позиция (слот)
        self.cheese = random.randrange(3)     # под каким стаканчиком
        self.phase = "show"
        self.ph_t = 0.0
        self.swaps = []
        n = 4 + self.round * 2
        for _ in range(n):
            a, b = random.sample([0, 1, 2], 2)
            self.swaps.append((a, b))
        self.swap_T = max(0.22, 0.55 - self.round * 0.06)
        self.cur = None
        self.pick = None
        self.relayout()
        self.pet.say("смотри, где сыр 👀" if self.round == 1 else "раунд %d!" % self.round, 1.6)

    def relayout(self):
        W, H = self.width(), self.height()
        self.cw = min(110.0, W * 0.1)
        self.gap = self.cw * 1.6
        self.base_y = H / 2 + 60

    def _slot_x(self, s):
        return self.width() / 2 + (s - 1) * self.gap

    def status(self):
        return "Раунд %d / %d · Угадал: %d" % (min(self.round, self.ROUNDS), self.ROUNDS, self.score)

    def drive_pet(self, dt):
        st = "idle"
        if self.phase == "shuffle":
            st = "pet"
        elif self.result is not None:
            st = "present"
        self.place_pet(self._slot_x(0) - self.gap * 0.9, self.base_y + 8, face=1, state=st)

    def _cup_pos(self, cup):
        """(x, подъём, смещение по глубине) стаканчика сейчас."""
        x = self._slot_x(self.cups[cup])
        lift, dz = 0.0, 0.0
        if self.phase == "show":
            lift = 60.0 * min(1.0, self.ph_t / 0.3) if self.ph_t < 1.6 else 60.0 * max(0.0, 1 - (self.ph_t - 1.6) / 0.3)
        elif self.phase == "shuffle" and self.cur is not None:
            a, b, t0 = self.cur
            k = min(1.0, (self.t - t0) / self.swap_T)
            ks = k * k * (3 - 2 * k)
            if cup in (a, b):
                s_from = self.cups[cup]
                s_to = self.cups[b] if cup == a else self.cups[a]
                x = self._slot_x(s_from) + (self._slot_x(s_to) - self._slot_x(s_from)) * ks
                dz = math.sin(math.pi * k) * (18 if cup == a else -18)
        elif self.phase == "reveal":
            if cup == self.pick or cup == self.cheese:
                lift = 60.0 * min(1.0, self.ph_t / 0.3)
        return x, lift, dz

    def step(self, dt):
        self.ph_t += dt
        if self.phase == "show" and self.ph_t > 1.95:
            self.phase, self.ph_t = "shuffle", 0.0
            self.pet.say("shell_shuffle", 1.2)
        elif self.phase == "shuffle":
            if self.cur is None or self.t - self.cur[2] >= self.swap_T:
                if self.cur is not None:
                    a, b, _ = self.cur
                    self.cups[a], self.cups[b] = self.cups[b], self.cups[a]
                if self.swaps:
                    a, b = self.swaps.pop(0)
                    self.cur = (a, b, self.t)
                else:
                    self.cur = None
                    self.phase, self.ph_t = "pick", 0.0
                    self.pet.say("где сыр? 🧀", 1.5)
        elif self.phase == "reveal" and self.ph_t > 1.8:
            if self.round >= self.ROUNDS:
                self.finish("Угадал %d из %d" % (self.score, self.ROUNDS), self.score >= 3)
            else:
                self._new_round()

    def click(self, pos):
        if self.phase != "pick":
            return
        for cup in range(3):
            x, lift, dz = self._cup_pos(cup)
            r = QRectF(x - self.cw / 2, self.base_y - self.cw * 1.1, self.cw, self.cw * 1.15)
            if r.contains(pos):
                self.pick = cup
                self.phase, self.ph_t = "reveal", 0.0
                if cup == self.cheese:
                    self.score += 1
                    self.pet.say("shell_right", 1.4)
                else:
                    self.pet.say("shell_wrong", 1.4)
                return

    def draw(self, p):
        cw = self.cw
        # стол
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(120, 72, 40, 230))
        p.drawRoundedRect(QRectF(self.width() / 2 - self.gap * 1.9, self.base_y - 6, self.gap * 3.8, 30), 10, 10)
        order = sorted(range(3), key=lambda c: self._cup_pos(c)[2])
        # сыр (под поднятым стаканчиком виден)
        cx = self._cup_pos(self.cheese)[0]
        if self.phase in ("show", "reveal"):
            path = QPainterPath()
            path.moveTo(cx - cw * 0.3, self.base_y)
            path.lineTo(cx + cw * 0.3, self.base_y)
            path.lineTo(cx + cw * 0.3, self.base_y - cw * 0.28)
            path.lineTo(cx - cw * 0.3, self.base_y - cw * 0.12)
            path.closeSubpath()
            p.setBrush(RawQColor(250, 204, 21)); p.setPen(QPen(RawQColor(202, 138, 4), 1.5))
            p.drawPath(path)
            p.setPen(Qt.NoPen); p.setBrush(RawQColor(202, 138, 4))
            p.drawEllipse(QPointF(cx - cw * 0.08, self.base_y - cw * 0.1), cw * 0.05, cw * 0.04)
            p.drawEllipse(QPointF(cx + cw * 0.15, self.base_y - cw * 0.17), cw * 0.04, cw * 0.03)
        for cup in order:
            x, lift, dz = self._cup_pos(cup)
            sc = 1.0 + dz / 200.0
            w_top, w_bot, h = cw * 0.62 * sc, cw * 1.0 * sc, cw * 1.05 * sc
            yb = self.base_y - lift
            path = QPainterPath()
            path.moveTo(x - w_bot / 2, yb)
            path.lineTo(x - w_top / 2, yb - h)
            path.lineTo(x + w_top / 2, yb - h)
            path.lineTo(x + w_bot / 2, yb)
            path.closeSubpath()
            g = QLinearGradient(x - w_bot / 2, 0, x + w_bot / 2, 0)
            g.setColorAt(0, RawQColor(185, 28, 28)); g.setColorAt(0.45, RawQColor(239, 68, 68))
            g.setColorAt(1, RawQColor(127, 29, 29))
            p.setPen(QPen(RawQColor(69, 10, 10), 1.5)); p.setBrush(QBrush(g))
            p.drawPath(path)
            p.setPen(Qt.NoPen); p.setBrush(RawQColor(254, 202, 202, 120))
            p.drawRoundedRect(QRectF(x - w_top * 0.3, yb - h * 0.85, w_top * 0.18, h * 0.6), 4, 4)
            p.setBrush(RawQColor(127, 29, 29))
            p.drawEllipse(QPointF(x, yb - h), w_top / 2, w_top * 0.12)
            if self.phase == "pick":
                self.text(p, QRectF(x - 30, yb + 30, 60, 24), "%d" % (self.cups[cup] + 1), 13, (203, 213, 225))
        if self.phase == "pick":
            self.text(p, QRectF(0, self.base_y + 56, self.width(), 26), "Нажми на стаканчик с сыром", 14,
                      (226, 232, 240), bold=False)


# ── Пары ─────────────────────────────────────────────────────────────
class PetPairs(PetGameBase):
    TITLE = "Пары"
    DIM = 130
    ICONS = ["🧀", "🐭", "🖨️", "📞", "☕", "🔌"]

    def setup(self):
        deck = self.ICONS * 2
        random.shuffle(deck)
        self.cards = [{"i": ic, "open": False, "done": False, "flip": 0.0} for ic in deck]
        self.sel = []
        self.moves = 0
        self.wait = 0.0
        self.relayout()

    def relayout(self):
        W, H = self.width(), self.height()
        self.cwid = min(92.0, (W - 120) / 4 - 14)
        self.chei = self.cwid * 1.18
        gw = 4 * self.cwid + 3 * 14
        gh = 3 * self.chei + 2 * 14
        self.ox = W / 2 - gw / 2
        self.oy = H / 2 - gh / 2 + 30

    def _rect(self, k):
        return QRectF(self.ox + (k % 4) * (self.cwid + 14), self.oy + (k // 4) * (self.chei + 14), self.cwid, self.chei)

    def status(self):
        found = sum(1 for c in self.cards if c["done"]) // 2
        return "Ходов: %d · Пар: %d / 6" % (self.moves, found)

    def drive_pet(self, dt):
        r = self._rect(11)
        self.place_pet(r.right() + 70, r.bottom(), face=-1,
                       state="present" if self.result is not None else "idle")

    def step(self, dt):
        for c in self.cards:
            target = 1.0 if (c["open"] or c["done"]) else 0.0
            c["flip"] += (target - c["flip"]) * min(1.0, dt * 12)
        if self.wait > 0:
            self.wait -= dt
            if self.wait <= 0:
                for k in self.sel:
                    self.cards[k]["open"] = False
                self.sel = []

    def click(self, pos):
        if self.wait > 0 or len(self.sel) >= 2:
            return
        for k, c in enumerate(self.cards):
            if not c["done"] and not c["open"] and self._rect(k).contains(pos):
                c["open"] = True
                self.sel.append(k)
                if len(self.sel) == 2:
                    self.moves += 1
                    a, b = self.sel
                    if self.cards[a]["i"] == self.cards[b]["i"]:
                        self.cards[a]["done"] = self.cards[b]["done"] = True
                        self.sel = []
                        if random.random() < 0.4:
                            self.pet.say("pairs_ok", 1.0)
                        if all(c2["done"] for c2 in self.cards):
                            best = int(self.win.config.get("pet_pairs_best", 0) or 0)
                            rec = best == 0 or self.moves < best
                            if rec:
                                self.win.config["pet_pairs_best"] = self.moves
                            self.finish("Все пары за %d ходов%s" % (
                                self.moves, " — рекорд!" if rec else " (рекорд %d)" % best), self.moves <= 12)
                    else:
                        self.wait = 0.9
                        if random.random() < 0.25:
                            self.pet.say("pairs_miss", 0.9)
                return

    def draw(self, p):
        for k, c in enumerate(self.cards):
            r = self._rect(k)
            f = c["flip"]
            sx = abs(math.cos(f * math.pi))          # «переворот» по ширине
            face_up = f > 0.5
            rr = QRectF(r.center().x() - r.width() / 2 * max(0.04, sx), r.top(), r.width() * max(0.04, sx), r.height())
            p.setPen(QPen(RawQColor(71, 85, 105), 1.5))
            if face_up:
                p.setBrush(RawQColor(248, 250, 252) if not c["done"] else RawQColor(220, 252, 231))
            else:
                g = QLinearGradient(rr.topLeft(), rr.bottomRight())
                g.setColorAt(0, RawQColor(99, 102, 241)); g.setColorAt(1, RawQColor(236, 72, 153))
                p.setBrush(QBrush(g))
            p.drawRoundedRect(rr, 10, 10)
            if face_up and sx > 0.3:
                self.text(p, rr, c["i"], int(self.cwid * 0.42), (30, 41, 59), bold=False)
            elif not face_up and sx > 0.3:
                self.text(p, rr, "🐭", int(self.cwid * 0.28), (255, 255, 255), bold=False, alpha=110)


# ── Сапёр-сыр ───────────────────────────────────────────────────────
class PetMines(PetGameBase):
    """Сапёр: на кухне расставлены мышеловки, надо открыть все безопасные
    клетки и добраться до сыра. ЛКМ — открыть, ПКМ — флажок,
    клик по цифре — открыть соседей, если флажков хватает."""
    TITLE = "Сапёр-сыр"
    DIM = 150
    N = 9
    TRAPS = 10
    CELL = 36

    def setup(self):
        self.traps = set()
        self.opened = set()
        self.flags = set()
        self.started = None
        self.boom = None
        self.elapsed = 0.0
        self.hover = None
        self.relayout()
        self.place_pet(self.board.left() - 46, self.board.bottom(), face=1, state="idle")
        self.pet.say("обойди мышеловки — и сыр наш! 🧀", 2.6)

    def relayout(self):
        s = self.N * self.CELL
        self.board = QRectF(self.width() / 2 - s / 2, self.height() / 2 - s / 2 + 26, s, s)

    def status(self):
        left = self.TRAPS - len(self.flags)
        return "🚩 %d   ⏱ %d" % (left, int(self.elapsed))

    def _cell_at(self, pos):
        if not self.board.contains(pos):
            return None
        c = int((pos.x() - self.board.left()) // self.CELL)
        r = int((pos.y() - self.board.top()) // self.CELL)
        if 0 <= c < self.N and 0 <= r < self.N:
            return (r, c)
        return None

    def _nb(self, cell):
        r, c = cell
        for dr in (-1, 0, 1):
            for dc in (-1, 0, 1):
                if (dr or dc) and 0 <= r + dr < self.N and 0 <= c + dc < self.N:
                    yield (r + dr, c + dc)

    def _num(self, cell):
        return sum(1 for n in self._nb(cell) if n in self.traps)

    def _gen(self, first):
        safe = {first} | set(self._nb(first))
        cells = [(r, c) for r in range(self.N) for c in range(self.N) if (r, c) not in safe]
        self.traps = set(random.sample(cells, self.TRAPS))
        self.started = time.time()

    def step(self, dt):
        if self.started is not None:
            self.elapsed = time.time() - self.started

    def _open(self, cell):
        if cell in self.opened or cell in self.flags:
            return 0
        if cell in self.traps:
            self._lose(cell)
            return -1
        stack = [cell]
        n = 0
        while stack:
            cl = stack.pop()
            if cl in self.opened or cl in self.flags:
                continue
            self.opened.add(cl)
            n += 1
            if self._num(cl) == 0:
                stack.extend(x for x in self._nb(cl) if x not in self.opened)
        return n

    def click(self, pos):
        cell = self._cell_at(pos)
        if cell is None or self.boom is not None:
            return
        if self.started is None:
            self._gen(cell)
        if cell in self.opened:
            # аккорд: флажков вокруг столько же, сколько цифра — открываем остальных
            num = self._num(cell)
            if num and sum(1 for x in self._nb(cell) if x in self.flags) == num:
                total = 0
                for x in list(self._nb(cell)):
                    r = self._open(x)
                    if r < 0:
                        return
                    total += r
                self._after(total)
            return
        r = self._open(cell)
        if r >= 0:
            self._after(r)

    def _after(self, n):
        if len(self.opened) >= self.N * self.N - self.TRAPS:
            self._win()
            return
        pet = self.pet
        if n >= 12:
            pet.say(random.choice(["ого! 😮", "вот это поляна!", "простор!"]), 1.2)
        elif random.random() < 0.12:
            pet.say(random.choice(["осторожно…", "тут пахнет мышеловкой", "я бы не стала 😬", "смелее!",
                                   "чую сыр 🧀"]), 1.2)

    def _flag(self, pos):
        cell = self._cell_at(pos)
        if cell is None or cell in self.opened or self.boom is not None:
            return
        if cell in self.flags:
            self.flags.discard(cell)
        elif len(self.flags) < self.TRAPS:
            self.flags.add(cell)
            if random.random() < 0.15:
                self.pet.say(random.choice(["флажок 🚩", "правильно, обходим", "вот тут точно бяка"]), 1.0)

    def _lose(self, cell):
        self.boom = cell
        pet = self.pet
        pet.vy = -480
        pet._set("jump")
        pet.say(random.choice(["ПЩЩ! мышеловка! 😱", "АЙ! мой хвост!", "щёлк! 🪤"]), 2.0)
        cx = self.board.left() + (cell[1] + 0.5) * self.CELL
        cy = self.board.top() + (cell[0] + 0.5) * self.CELL
        for _ in range(10):
            pet.fx.add("star", cx, cy, vx=random.uniform(-120, 120), vy=random.uniform(-160, -40), life=0.8)
        QTimer.singleShot(900, lambda: self.finish("Мышеловка! %d из %d клеток открыто" % (
            len(self.opened), self.N * self.N - self.TRAPS), False))

    def _win(self):
        secs = max(1, int(round(self.elapsed)))
        best = int(self.win.config.get("pet_mines_best", 0) or 0)
        rec = best == 0 or secs < best
        if rec:
            self.win.config["pet_mines_best"] = secs
            try:
                save_config(self.win.config)
            except Exception:
                pass
        self.boom = ("win",)
        self.flags = set(self.traps)
        self.finish("Сыр наш! 🧀 За %d:%02d%s" % (secs // 60, secs % 60, " — рекорд!" if rec else
                                                 " (рекорд %d:%02d)" % (best // 60, best % 60)), True)

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton and self.result is None:
            self._flag(QPointF(e.pos()))
            self.update()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        self.hover = self._cell_at(QPointF(e.pos()))

    def drive_pet(self, dt):
        pet = self.pet
        if pet.state in ("jump", "fall"):
            pet.vy += pet.GRAV * dt
            pet.y += pet.vy * dt
            if pet.y >= self.board.bottom():
                pet.y = self.board.bottom(); pet.vy = 0
                pet._set("dizzy" if self.boom not in (None, ("win",)) else "idle")
        else:
            pet.y = self.board.bottom()
        pet.x = self.board.left() - 46

    def pet_pressed(self):
        self.pet.say(random.choice(["я болею за тебя!", "не отвлекайся 😼", "подсказок не даю"]), 1.2)

    def _draw_trap(self, p, r, sprung=False):
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(180, 120, 70))
        base = QRectF(r.left() + 6, r.center().y() - 2, r.width() - 12, r.height() / 2 - 4)
        p.drawRoundedRect(base, 2, 2)
        p.setPen(QPen(RawQColor(203, 213, 225), 2))
        p.setBrush(Qt.NoBrush)
        if sprung:
            p.drawLine(QPointF(base.left() + 2, base.top() + 1), QPointF(base.right() - 2, base.top() + 1))
        else:
            p.drawArc(QRectF(base.left() + 2, base.top() - 9, base.width() - 4, 18), 0, 180 * 16)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(250, 204, 21))
        p.drawEllipse(QPointF(base.center().x() + 4, base.center().y()), 3, 2.2)

    def draw(self, p):
        b = self.board
        p.setPen(QPen(RawQColor(71, 85, 105), 1))
        p.setBrush(RawQColor(15, 23, 42, 240))
        p.drawRoundedRect(b.adjusted(-10, -10, 10, 10), 12, 12)
        cols = {1: (96, 165, 250), 2: (74, 222, 128), 3: (248, 113, 113), 4: (192, 132, 252),
                5: (251, 146, 60), 6: (45, 212, 191), 7: (226, 232, 240), 8: (148, 163, 184)}
        show_all = self.boom is not None
        for r in range(self.N):
            for c in range(self.N):
                cell = (r, c)
                rr = QRectF(b.left() + c * self.CELL + 1.5, b.top() + r * self.CELL + 1.5,
                            self.CELL - 3, self.CELL - 3)
                if cell in self.opened:
                    p.setPen(Qt.NoPen)
                    p.setBrush(RawQColor(30, 41, 59))
                    p.drawRoundedRect(rr, 5, 5)
                    n = self._num(cell)
                    if n:
                        self.text(p, rr, str(n), 16, cols[n])
                elif show_all and cell in self.traps and self.boom != ("win",):
                    p.setPen(Qt.NoPen)
                    p.setBrush(RawQColor(127, 29, 29) if cell == self.boom else RawQColor(51, 65, 85))
                    p.drawRoundedRect(rr, 5, 5)
                    self._draw_trap(p, rr, sprung=(cell == self.boom))
                else:
                    hov = cell == self.hover and self.result is None
                    p.setPen(Qt.NoPen)
                    p.setBrush(RawQColor(71, 85, 105) if hov else RawQColor(51, 65, 85))
                    p.drawRoundedRect(rr, 5, 5)
                    p.setBrush(RawQColor(255, 255, 255, 18))
                    p.drawRoundedRect(QRectF(rr.left(), rr.top(), rr.width(), rr.height() / 2), 5, 5)
                    if cell in self.flags:
                        self.text(p, rr, "🚩", 15)
        # сыр в углу — цель
        self.text(p, QRectF(b.right() + 14, b.bottom() - 40, 40, 40), "🧀", 28)
        if self.started is None and self.result is None:
            self.text(p, QRectF(b.left(), b.bottom() + 14, b.width(), 22),
                      "ЛКМ — открыть · ПКМ — флажок · клик по цифре — открыть соседей", 12, (148, 163, 184),
                      bold=False)


PET_GAME_CLASSES = {"hide": PetHideSeek, "ttt": PetTicTacToe, "catch": PetCatch,
                    "shell": PetShell, "pairs": PetPairs, "mines": PetMines}


# ── мат (с цензурой) ─────────────────────────────────────────────────
# Добавляется к обычным фразам, только если в настройках включено
# «Ругается (с цензурой)». Чем хуже отношения — тем чаще и крепче.
PET_SWEAR = {
    "work": {
        "neutral": ["бл*, опять мемы? работай давай"],
        "angry":   ["какие нах*й мемы? заявки горят!", "з**бал с мемами, работай", "это п**ец, а не работа"],
        "furious": ["иди нах*р со своими мемами", "работай, бл*!", "ещё один мем — и тебе п**ец"],
    },
    "refuse": {
        "angry":   ["сам неси, бл*", "х**н тебе, а не мем"],
        "furious": ["мемы? иди нах*р", "п**уй работать. молча."],
    },
    "tease": {
        "neutral": ["бл*, мой сыр!"],
        "angry":   ["ты охр*нел? сыр мой!", "ну ты и гад, бл*"],
        "furious": ["я тебе этот сыр, бл*, припомню 💢"],
    },
    "throw": {
        "friend":  ["о**еть полёт!"],
        "neutral": ["бл*, больно же!"],
        "angry":   ["ты е**нулся?! я не мячик!"],
        "furious": ["ещё раз кинешь — тебе п**ец 💢", "руки убрал, бл*!"],
    },
    "shake": {
        "friend":  ["о**еть, землетрясение!"],
        "neutral": ["бл*, укачало…"],
        "angry":   ["хватит трясти, бл*!"],
        "furious": ["ты з**бал трясти окно!"],
    },
    "pet_no": {
        "angry":   ["отвали, бл*"],
        "furious": ["руки убрал нах*й"],
    },
    "idle": {
        "angry":   ["бл*…", "х**ня, а не день"],
        "furious": ["п**ец ты бездельник", "работай, бл*"],
    },
    "error": {
        "love":    ["ой, бл*… то есть, ой! 🙊"],
        "friend":  ["бл*, ошибка!", "ну п**ец…"],
        "neutral": ["опять х**ня какая-то", "е**ть, всё сломалось"],
        "angry":   ["п**ец. сам сломал — сам чини"],
        "furious": ["так тебе и надо, бл* 😈"],
    },
    "work_meh": {
        "angry":   ["ну хоть что-то, бл*"],
        "furious": ["одна заявка, бл*. ещё сто"],
    },
}

PET_SWEAR.update({
    "boop":    {"angry": ["не тыкай, бл*"], "furious": ["палец убрал нах*й", "ещё раз ткнёшь — п**ец пальцу"]},
    "drop":    {"angry": ["куда тащишь, бл*?!"], "furious": ["положи, нах*й, где взял!"]},
    "dizzy":   {"angry": ["о**еть, вертолёты…"], "furious": ["п**ец, мир кружится"]},
    "wake":    {"angry": ["бл*, дай поспать"], "furious": ["какого х*ра будишь?"]},
    "wall":    {"angry": ["бл*, стенка!"], "furious": ["с**а, стенка! 💢"]},
    "fed":     {"furious": ["сыр норм. ты — х**ня"]},
    "meme":    {"furious": ["на, бл*, смотри"]},
    "nibble":  {"furious": ["грызу нах*й всё"]},
    "found":   {"furious": ["отъ**ись"]},
    "game_user_won": {"furious": ["бл*, нечестно!"]},
    "game_pet_won":  {"furious": ["п**ец ты играешь 😼"]},
    "catch_hit": {"furious": ["пусти, бл*!"]},
    "loot_back": {"furious": ["подавись, бл*"]},
})

# ── реакции на работу ────────────────────────────────────────────────
# Ключи — те же счётчики, что у достижений (_achv_track).
# p — вероятность, что мышка что-то скажет; rel — сколько добавляет к
# отношениям (не чаще раза в минуту на вид работы); say — свои фразы.
PET_WORK = {
    "comments_posted": {"p": 0.9, "rel": 2.0, "cd": 8, "good": True, "w": 3,
                        "say": ["записала в дневник: работал ✍", "вот это я понимаю!", "магазин доволен 👍"]},
    "cards_opened":    {"p": 0.3, "rel": 0.5, "cd": 40, "good": True, "w": 1,
                        "say": ["что там у них?", "о, магазин!", "опять этот магазин 😅", "ну, что сломалось?"]},
    "pc_connected":    {"p": 0.55, "rel": 1.0, "cd": 30, "good": True, "w": 2,
                        "say": ["полетели в ПК 🖥", "я с тобой, по RMS!", "не урони там ничего"]},
    "pings":           {"p": 0.12, "rel": 0.2, "cd": 60, "good": True, "w": 0.2,
                        "say": ["пинг-понг 🏓", "ну что, отвечает?", "пи-и-инг"]},
    "scans":           {"p": 0.4, "rel": 0.5, "cd": 40, "good": True, "w": 1,
                        "say": ["ищу мышей в сети 🔍", "о, сколько тут всего"]},
    "sql_queries":     {"p": 0.35, "rel": 0.5, "cd": 40, "good": True, "w": 1,
                        "say": ["без WHERE не запускай!", "SELECT * FROM cheese", "база жива?"]},
    "dvr_connected":   {"p": 0.45, "rel": 0.5, "cd": 40, "good": True, "w": 1,
                        "say": ["я в кадре?", "помаши в камеру 👋", "кто там бегает?"]},
    "dvr_archive_searches": {"p": 0.35, "rel": 0.5, "cd": 40, "good": True, "w": 1,
                        "say": ["ищем улики 🕵", "перемотай, я моргнула"]},
    "router_detects":  {"p": 0.4, "rel": 0.5, "cd": 40, "good": True, "w": 1,
                        "say": ["можно погрызть провод? шучу", "роутер нашёлся!"]},
    "otb_shared":      {"p": 0.8, "rel": 1.5, "cd": 20, "good": True, "w": 2,
                        "say": ["поделился отбивкой — молодец 🎁"]},
    "hotkeys_created": {"p": 0.6, "rel": 0.5, "cd": 30, "good": True, "w": 1,
                        "say": ["автоматизируешь? умно 🤓"]},
    "cubic_logs_read": {"p": 0.4, "rel": 0.5, "cd": 40, "good": True, "w": 1,
                        "say": ["что в логах?", "ищи ERROR, он всегда там"]},
    "sd_closed":       {"p": 0.9, "rel": 2.0, "cd": 5, "good": True, "w": 3,
                        "say": ["заявка закрыта! ✅", "минус одна 💪", "так её! 📋✂", "ещё одна побеждена 🏆"]},
    "sd_urgent":       {"p": 1.0, "rel": 0.0, "cd": 5, "good": True, "w": 0,
                        "say": ["СРОЧНАЯ! 🚨 беги!", "горит! 🔥 там срочная", "аларм! срочная заявка 🚨"]},
    "sd_new":          {"p": 0.6, "rel": 0.0, "cd": 20, "good": True, "w": 0,
                        "say": ["новая заявка! 📋", "кто-то опять что-то сломал…", "о, работа приехала"]},
    "afk_opened":      {"p": 0.85, "rel": 0.0, "cd": 30, "good": False, "w": 0,
                        "say": ["опять в игрушки? 😏", "а работать кто будет?", "пять минуточек, да?"]},
}
PET_WORK_TIER = {      # общие фразы на работу — по отношениям
    "love":    ["умничка! 💕", "горжусь тобой!", "так держать 😊"],
    "friend":  ["так держать! 👍", "вот, можешь же", "молодец"],
    "neutral": ["ну вот, работаешь", "плюс в карму", "давно бы так"],
    "angry":   ["ну хоть что-то…", "одна заявка. ещё сто осталось", "не думай, что я подобрела"],
    "furious": ["этого мало. работай дальше", "хмф. продолжай", "я всё ещё злюсь"],
}
PET_WORK_STREAK = ["ты сегодня в ударе! 🔥", "вот это темп! 💪", "работаешь как зверь 🐭🔥"]
PET_ERROR_PHRASES = {
    "love":    ["ой! ошибка! 😱", "не бойся, починим 💕", "это не я!"],
    "friend":  ["ой! ошибка!", "это не я!", "я тут ни при чём 🙈", "ааа, красное!"],
    "neutral": ["ошибка. бывает", "кабель проверь", "перезагрузи, вдруг поможет"],
    "angry":   ["так тебе и надо", "сам сломал — сам чини", "хи-хи 😈"],
    "furious": ["карма 😈", "так тебе и надо", "даже не смотри на меня"],
}

_PET_HOOK = [None]       # текущая мышка — для реакции на ошибки


def _pet_notify_error(kind="error"):
    pet = _PET_HOOK[0]
    if pet is not None:
        try:
            pet.on_error(kind)
        except Exception:
            pass


def _pet_notify_work(key, amount=1):
    pet = _PET_HOOK[0]
    if pet is not None:
        try:
            pet.on_work(key, amount)
        except Exception:
            pass


def _pet_notify_ping(label):
    pet = _PET_HOOK[0]
    if pet is not None:
        try:
            pet.on_ping_fail(str(label).strip())
        except Exception:
            pass


def _pet_install_msgbox_hook():
    """Окна ошибок/предупреждений — мышка пугается (диалоги работают как раньше)."""
    if getattr(QMessageBox, "_pet_hooked", False):
        return
    for nm in ("critical", "warning"):
        orig = getattr(QMessageBox, nm)

        def wrap(*a, _o=orig, _n=nm, **k):
            _pet_notify_error(_n)
            return _o(*a, **k)
        setattr(QMessageBox, nm, staticmethod(wrap))
    QMessageBox._pet_hooked = True


# ── дневник ──────────────────────────────────────────────────────────
PET_DIARY_FILE = os.path.join(os.path.dirname(CONFIG_FILE) or os.path.expanduser("~"),
                              ".maos_pet_diary.json")
PET_DIARY_KEEP = 120          # дней храним
PET_DIARY_MAX_EV = 40         # записей в день

PET_WEEKDAYS = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница", "Суббота", "Воскресенье"]
PET_MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа",
              "сентября", "октября", "ноября", "декабря"]

PET_DIARY_NOTES = {
    "shake":   ["тряс окно. меня укачало 🤢", "устроил землетрясение, я каталась по всему окну",
                "опять тряска. чуть не стошнило"],
    "memes":   ["просил мемы снова и снова. работничек…", "мемы, мемы, мемы. а работать кто будет?"],
    "tease":   ["схватил, когда я бежала к сыру. СЫР!", "отнял меня у сыра. обидно."],
    "fed":     ["угостил сыром 🧀", "был сыр. жизнь прекрасна", "ням, сыр 🧀"],
    "throw":   ["швырял меня. я не мячик!", "летала по окну. не по своей воле"],
    "petted":  ["гладил меня 💕", "погладил. приятно 💕"],
    "refuse":  ["отказалась нести мем. пусть работает!", "мем не дала. заслужи сначала"],
    "meme":    ["принесла мем 🖼", "сбегала за мемом"],
    "comment": ["оставил комментарий магазину. горжусь!", "отвечал магазинам ✍"],
    "firstwork": ["начал работать — открыл первую карточку", "ну всё, работаем"],
    "pc":      ["лазили по ПК магазина 🖥"],
    "afk":     ["сбежал в АФК Героя вместо работы 😏", "играл в игрушки. на работе!"],
    "share":   ["поделился с коллегами 🎁"],
    "streak":  ["пахал без остановки 🔥", "был в ударе 💪"],
    "error":   ["вылезла ошибка. я чуть не упала", "что-то сломалось. это не я!", "красное окошко. страшно"],
    "makeup":  ["мы помирились 🤝", "я его простила"],
    "offend":  ["я обиделась.", "всё. я обиделась."],
    "furious": ["я В ЯРОСТИ.", "это была последняя капля 💢"],
    "love":    ["кажется, он лучший 💕", "люблю его. только никому"],
}
PET_DIARY_PRANKS = {
    "nibble": "погрызла кнопку 😈", "spree": "устроила грызть-марафон по кнопкам",
    "title": "переименовала окно, хи-хи", "hide": "спряталась. искал меня?",
    "wiggle": "потрясла вкладку", "zoomies": "носилась как угорелая",
    "dark": "выключила свет 🌚", "steal": "стащила кнопку. моя теперь",
    "shake": "сама потрясла окно. месть!", "squeak": "пищала просто так",
}


def _ru_plural(n, one, few, many):
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def _ru_times(n):
    return "%d %s" % (n, _ru_plural(n, "раз", "раза", "раз"))

# -*- coding: utf-8 -*-
# MAoS · модуль «game_tetris» — игра: тетрис.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class TetrisWindow(QWidget):
    COLS, ROWS = 10, 20
    CELL = 28
    COLORS = {
        1: "#00f0f0", 2: "#f0a000", 3: "#0000f0",
        4: "#f00000", 5: "#00f000", 6: "#a000f0", 7: "#f0f000",
    }
    SHAPES = {
        1: [(0,0),(0,1),(0,2),(0,3)],   # I
        2: [(0,0),(0,1),(1,1),(1,2)],   # S
        3: [(0,1),(0,2),(1,0),(1,1)],   # Z
        4: [(0,0),(1,0),(1,1),(1,2)],   # L
        5: [(0,2),(1,0),(1,1),(1,2)],   # J
        6: [(0,0),(0,1),(1,0),(1,1)],   # O
        7: [(0,0),(0,1),(0,2),(1,1)],   # T
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Тетрис")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        SIDE_W = 140
        W = self.COLS * self.CELL + SIDE_W + 24  # 8+8 margins + spacing
        H = self.ROWS * self.CELL + 32 + 16      # titlebar + margins
        self.setFixedSize(W, H)
        self.setStyleSheet("background:#0f1117;")
        self._drag_pos = None
        self.setFocusPolicy(Qt.StrongFocus)

        main = QVBoxLayout(self); main.setContentsMargins(0,0,0,0); main.setSpacing(0)

        # Titlebar
        tb = QWidget(); tb.setFixedHeight(32)
        tb.setStyleSheet("background:#161b27;border-bottom:1px solid #2d3748;")
        tbl = QHBoxLayout(tb); tbl.setContentsMargins(12,0,6,0); tbl.setSpacing(6)
        title_lbl = QLabel("Тетрис")
        title_lbl.setStyleSheet("color:#e2e8f0;font-size:13px;font-weight:700;")
        tbl.addWidget(title_lbl)
        tbl.addStretch()
        lb_btn = QPushButton("🏆"); lb_btn.setFixedSize(26,26)
        lb_btn.setToolTip("Таблица рекордов")
        lb_btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;font-size:14px;}"
            "QPushButton:hover{background:rgba(245,158,11,0.16);border-radius:5px;}"
        )
        tbl.addWidget(lb_btn)
        cls = QPushButton("x"); cls.setFixedSize(26,26)
        cls.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#64748b;font-size:13px;}"
            "QPushButton:hover{background:#ef4444;color:#fff;border-radius:5px;}"
        )
        cls.clicked.connect(self.close)
        tbl.addWidget(cls)
        main.addWidget(tb)

        # Игровая область + боковая панель
        body = QHBoxLayout(); body.setContentsMargins(8,8,8,8); body.setSpacing(8)

        self._canvas = QWidget()
        self._canvas.setFixedSize(self.COLS * self.CELL, self.ROWS * self.CELL)
        self._canvas.setStyleSheet("background:#0a0d14;border:1px solid #2d3748;border-radius:4px;")
        self._canvas.paintEvent = self._paint_canvas
        body.addWidget(self._canvas)

        # Боковая панель фиксированной ширины
        side_w = QWidget(); side_w.setFixedWidth(SIDE_W - 8)
        side_w.setStyleSheet("background:transparent;")
        side = QVBoxLayout(side_w); side.setSpacing(6); side.setContentsMargins(0,0,0,0)

        self._score_lbl = QLabel("0"); self._score_lbl.setAlignment(Qt.AlignCenter)
        self._score_lbl.setStyleSheet("color:#f1f5f9;font-size:22px;font-weight:700;background:transparent;")
        self._level_lbl = QLabel("Ур. 1"); self._level_lbl.setAlignment(Qt.AlignCenter)
        self._level_lbl.setStyleSheet("color:#64748b;font-size:12px;background:transparent;")
        self._next_lbl  = QLabel("Далее:"); self._next_lbl.setAlignment(Qt.AlignCenter)
        self._next_lbl.setStyleSheet("color:#64748b;font-size:11px;background:transparent;")
        self._next_canvas = QWidget()
        self._next_canvas.setFixedSize(4*self.CELL, 4*self.CELL)
        self._next_canvas.setStyleSheet("background:#0a0d14;border:1px solid #2d3748;border-radius:4px;")
        self._next_canvas.paintEvent = self._paint_next

        # Имя игрока
        name_lbl = QLabel("Игрок:")
        name_lbl.setStyleSheet("color:#64748b;font-size:10px;background:transparent;")
        name_lbl.setAlignment(Qt.AlignCenter)
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("Твоё имя")
        self._name_edit.setMaxLength(20)
        self._name_edit.setFixedHeight(24)
        self._name_edit.setAlignment(Qt.AlignCenter)
        self._name_edit.setStyleSheet(
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:5px;"
            "color:#e2e8f0;font-size:11px;padding:0 4px;}"
        )
        # Пробуем подставить имя из конфига Windows
        try:
            import getpass
            self._name_edit.setText(getpass.getuser())
        except Exception:
            pass

        start_btn = QPushButton("Старт")
        start_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;border:none;color:#fff;border-radius:6px;"
            "font-weight:700;padding:6px;}"
            "QPushButton:hover{background:#2563eb;}"
        )
        start_btn.clicked.connect(self._start)
        start_btn.clicked.connect(lambda: self.setFocus())

        hint = QLabel("<-  ->  движение^  поворотv  быстроSpace  сбросP  пауза")
        hint.setStyleSheet("color:#334155;font-size:10px;font-family:Consolas;background:transparent;")
        hint.setAlignment(Qt.AlignCenter)

        side.addWidget(self._score_lbl)
        side.addWidget(self._level_lbl)
        side.addWidget(self._next_lbl)
        side.addWidget(self._next_canvas)
        side.addSpacing(4)
        side.addWidget(name_lbl)
        side.addWidget(self._name_edit)
        side.addStretch()
        side.addWidget(start_btn)
        side.addWidget(hint)
        body.addWidget(side_w)
        main.addLayout(body, 1)

        # ── Панель рекордов (поверх игры, скрыта по умолчанию) ──────────
        self._lb_panel = QWidget(self)
        self._lb_panel.setStyleSheet(
            "QWidget{background:#0f1117;border:1px solid #f59e0b;border-radius:8px;}"
        )
        self._lb_panel.setFixedWidth(self.COLS * self.CELL + 16)
        self._lb_panel.hide()

        lb_vlay = QVBoxLayout(self._lb_panel)
        lb_vlay.setContentsMargins(12, 10, 12, 12); lb_vlay.setSpacing(6)

        lb_hdr = QHBoxLayout()
        lb_title = QLabel("🏆  Таблица рекордов")
        lb_title.setStyleSheet("color:#f59e0b;font-size:13px;font-weight:700;background:transparent;")
        lb_close = QPushButton("✕"); lb_close.setFixedSize(22,22)
        lb_close.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#64748b;font-size:12px;}"
            "QPushButton:hover{color:#ef4444;}"
        )
        lb_close.clicked.connect(lambda: self._lb_panel.hide())
        lb_hdr.addWidget(lb_title); lb_hdr.addStretch(); lb_hdr.addWidget(lb_close)
        lb_vlay.addLayout(lb_hdr)

        self._lb_scroll = QScrollArea()
        self._lb_scroll.setFrameShape(QFrame.NoFrame)
        self._lb_scroll.setWidgetResizable(True)
        self._lb_scroll.setStyleSheet("background:transparent;border:none;")
        self._lb_content = QWidget()
        self._lb_content.setStyleSheet("background:transparent;")
        self._lb_inner = QVBoxLayout(self._lb_content)
        self._lb_inner.setContentsMargins(0,0,0,0); self._lb_inner.setSpacing(3)
        self._lb_scroll.setWidget(self._lb_content)
        lb_vlay.addWidget(self._lb_scroll, 1)

        lb_btn.clicked.connect(self._show_leaderboard)

        # Состояние игры
        self._board  = [[0]*self.COLS for _ in range(self.ROWS)]
        self._piece  = None   # (shape_id, cells, r, c)
        self._next   = None
        self._score  = 0
        self._level  = 1
        self._lines  = 0
        self._running = False
        self._paused  = False
        self._timer  = QTimer(self)
        self._timer.timeout.connect(self._tick)

    def showEvent(self, e):
        super().showEvent(e)
        self.setFocus()

    def mousePressEvent(self, e):
        self.setFocus()
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()
    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self._drag_pos:
            self.move(e.globalPos() - self._drag_pos)
    def mouseReleaseEvent(self, e):
        self._drag_pos = None

    def _start(self):
        self._board   = [[0]*self.COLS for _ in range(self.ROWS)]
        self._score   = 0; self._level = 1; self._lines = 0
        self._score_lbl.setText("0"); self._level_lbl.setText("Ур. 1")
        self._running = True
        self._paused  = False
        self._next    = random.choice(list(self.SHAPES.keys()))
        self._spawn()
        self._timer.start(500)

    def _spawn(self):
        sid   = self._next
        self._next = random.choice(list(self.SHAPES.keys()))
        cells = list(self.SHAPES[sid])
        r, c  = 0, self.COLS // 2 - 1
        if not self._valid(cells, r, c):
            self._running = False; self._timer.stop()
            self._score_lbl.setText("КОНЕЦ")
            # Сохраняем рекорд если счёт > 0
            if self._score > 0:
                QTimer.singleShot(300, self._save_result)
            return
        self._piece = [sid, cells, r, c]
        self._canvas.update(); self._next_canvas.update()

    def _save_result(self):
        name = self._name_edit.text().strip() or "Аноним"
        _tetris_save_record(name, self._score, self._level)
        # Показываем таблицу рекордов сразу после игры
        self._show_leaderboard()

    def _show_leaderboard(self):
        records = _tetris_load_records()
        self._rebuild_lb(records)
        # Позиционируем поверх игрового поля
        self._lb_panel.setFixedHeight(self.ROWS * self.CELL)
        self._lb_panel.move(8, 32 + 8)   # titlebar=32, margin=8
        self._lb_panel.raise_()
        self._lb_panel.show()

    def _rebuild_lb(self, records):
        # Очищаем предыдущее содержимое
        while self._lb_inner.count():
            it = self._lb_inner.takeAt(0)
            if it.widget(): it.widget().deleteLater()

        if not records:
            empty = QLabel("Рекордов пока нет.Сыграй первым! 🎮")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet("color:#475569;font-size:12px;background:transparent;")
            self._lb_inner.addWidget(empty)
            return

        medals = ["🥇", "🥈", "🥉"]
        my_name = self._name_edit.text().strip() or "Аноним"

        for i, rec in enumerate(records):
            row = QWidget()
            is_me = rec.get("name","") == my_name
            row.setStyleSheet(
                "QWidget{background:%s;border-radius:5px;}" % (
                    "#1a3a1a" if is_me else ("#1e2130" if i % 2 == 0 else "#161b27")
                )
            )
            rl = QHBoxLayout(row); rl.setContentsMargins(8,4,8,4); rl.setSpacing(8)

            medal = medals[i] if i < 3 else "%d." % (i+1)
            pos_lbl = QLabel(medal)
            pos_lbl.setFixedWidth(24)
            pos_lbl.setStyleSheet("background:transparent;font-size:12px;color:#64748b;")

            name_lbl = QLabel(rec.get("name","?"))
            name_lbl.setStyleSheet(
                "background:transparent;font-size:12px;font-weight:%s;color:%s;" % (
                    "700" if is_me else "400",
                    "#4ade80" if is_me else "#e2e8f0"
                )
            )

            score_lbl = QLabel(str(rec.get("score",0)))
            score_lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            score_lbl.setStyleSheet(
                "background:transparent;font-size:12px;font-weight:700;color:%s;" % (
                    "#f59e0b" if i == 0 else "#94a3b8"
                )
            )

            date_lbl = QLabel(rec.get("date",""))
            date_lbl.setStyleSheet("background:transparent;font-size:10px;color:#475569;")

            rl.addWidget(pos_lbl)
            rl.addWidget(name_lbl, 1)
            rl.addWidget(score_lbl)
            rl.addWidget(date_lbl)
            self._lb_inner.addWidget(row)

        self._lb_inner.addStretch()

    def _valid(self, cells, r, c):
        for dr, dc in cells:
            nr, nc = r+dr, c+dc
            if nr < 0 or nr >= self.ROWS or nc < 0 or nc >= self.COLS:
                return False
            if self._board[nr][nc]:
                return False
        return True

    def _lock(self):
        sid, cells, r, c = self._piece
        for dr, dc in cells:
            self._board[r+dr][c+dc] = sid
        # Очищаем полные строки
        full = [i for i in range(self.ROWS) if all(self._board[i])]
        for i in full:
            del self._board[i]
            self._board.insert(0, [0]*self.COLS)
        n = len(full)
        pts = [0,100,300,500,800][n] * self._level
        self._score += pts; self._lines += n
        self._level  = self._lines // 10 + 1
        self._timer.setInterval(max(80, 500 - (self._level-1)*40))
        self._score_lbl.setText(str(self._score))
        self._level_lbl.setText("Ур. %d" % self._level)
        self._spawn()

    def _tick(self):
        if not self._running: return
        sid, cells, r, c = self._piece
        if self._valid(cells, r+1, c):
            self._piece[2] += 1
        else:
            self._lock()
        self._canvas.update()

    def _rotate(self, cells):
        # Поворот на 90° по часовой
        max_r = max(r for r,c in cells)
        return [(c, max_r - r) for r,c in cells]

    def keyPressEvent(self, e):
        if self._running and e.key() == Qt.Key_P:
            self._paused = not self._paused
            if self._paused:
                self._timer.stop()
            else:
                self._timer.start()
            self._canvas.update()
            return
        if not self._running or not self._piece or self._paused: return
        sid, cells, r, c = self._piece
        if e.key() == Qt.Key_Left:
            if self._valid(cells, r, c-1): self._piece[3] -= 1
        elif e.key() == Qt.Key_Right:
            if self._valid(cells, r, c+1): self._piece[3] += 1
        elif e.key() == Qt.Key_Down:
            if self._valid(cells, r+1, c): self._piece[2] += 1
            else: self._lock()
        elif e.key() == Qt.Key_Up:
            rot = self._rotate(cells)
            # Wall kick: пробуем сдвиг 0, -1, +1, -2, +2
            for kick in (0, -1, 1, -2, 2):
                if self._valid(rot, r, c + kick):
                    self._piece[1] = rot
                    self._piece[3] = c + kick
                    break
        elif e.key() == Qt.Key_Space:
            while self._valid(self._piece[1], self._piece[2]+1, self._piece[3]):
                self._piece[2] += 1
            self._lock()
        self._canvas.update()

    def _paint_canvas(self, event):
        p = QPainter(self._canvas)
        p.fillRect(0, 0, self._canvas.width(), self._canvas.height(), RawQColor("#0a0d14"))
        # Сетка
        p.setPen(RawQColor("#1a1f2e"))
        for r in range(self.ROWS):
            for c in range(self.COLS):
                p.drawRect(c*self.CELL, r*self.CELL, self.CELL, self.CELL)
        # Доска
        for r in range(self.ROWS):
            for c in range(self.COLS):
                if self._board[r][c]:
                    self._draw_cell(p, r, c, self._board[r][c])
        # Текущая фигура
        if self._piece:
            sid, cells, pr, pc = self._piece
            for dr, dc in cells:
                self._draw_cell(p, pr+dr, pc+dc, sid)
        # Оверлей паузы
        if self._paused:
            from PyQt5.QtGui import QFont as _F
            overlay = RawQColor(0, 0, 0, 160)
            p.fillRect(0, 0, self._canvas.width(), self._canvas.height(), overlay)
            p.setPen(RawQColor("#f1f5f9"))
            f = QFont(); f.setPointSize(18); f.setBold(True)
            p.setFont(f)
            p.drawText(self._canvas.rect(), Qt.AlignCenter, "⏸  ПАУЗА")
        p.end()

    def _draw_cell(self, p, r, c, sid):
        col = RawQColor(self.COLORS.get(sid, "#ffffff"))
        x, y = c*self.CELL+1, r*self.CELL+1
        s = self.CELL-2
        p.fillRect(x, y, s, s, col)
        p.setPen(col.lighter(130))
        p.drawLine(x, y, x+s-1, y)
        p.drawLine(x, y, x, y+s-1)
        p.setPen(col.darker(150))
        p.drawLine(x+s-1, y+1, x+s-1, y+s-1)
        p.drawLine(x+1, y+s-1, x+s-1, y+s-1)

    def _paint_next(self, event):
        p = QPainter(self._next_canvas)
        p.fillRect(0, 0, self._next_canvas.width(), self._next_canvas.height(), RawQColor("#0a0d14"))
        if self._next:
            cells = self.SHAPES[self._next]
            min_r = min(r for r,c in cells)
            min_c = min(c for r,c in cells)
            off_r = (4 - (max(r for r,c in cells) - min_r + 1)) // 2
            off_c = (4 - (max(c for r,c in cells) - min_c + 1)) // 2
            for dr, dc in cells:
                self._draw_cell(p, dr - min_r + off_r, dc - min_c + off_c, self._next)
        p.end()

# ══════════════════════ Питомец: мышка ══════════════════════
# Маленькая мышка живёт внизу главного окна. Её можно гладить (поводить
# курсором туда-сюда), перетаскивать (бросишь — упадёт на «пол»), кормить
# сыром. Иногда безобидно пакостит (грызёт кнопки, пищит, переименовывает
# заголовок, прячется) и приносит мемы: из общей папки на шаре, из своей
# папки или встроенные. Рисуется целиком QPainter'ом — без картинок.
# Свои цвета (RawQColor): мышка серая в любой теме.

PET_MEMES_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\Memes"
PET_MEME_EXT = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")

PET_TEXT_MEMES = [
    ('🔁', '— Вы пробовали перезагрузить?\n— Да.\n— А с душой?'),
    ('🕔', 'Пятница, 17:58.\nМагазин: «У нас тут\nнебольшой вопросик…»'),
    ('🤨', 'Пинг 1 мс.\nМагазин: «Всё тормозит».\nПинг: …'),
    ('🧹', 'Роутер: 400 дней без перезагрузки.\nУборщица со шваброй\nи удлинителем: 👀'),
    ('🙈', '«Ничего не трогали» —\nсамая загадочная фраза\nв поддержке'),
    ('🧾', 'Касса не печатает.\nБумаги нет.\nНо «бумага точно есть».'),
    ('📈', 'Я: закрыл 30 заявок.\nОчередь: +31.'),
    ('🔋', 'ТСД разряжен.\nЗарядка — в другом магазине.'),
    ('🧙', 'Когда починил с первого раза\nи сам не понял почему'),
    ('📦', 'Видеорег не видит камеры.\nКамеры: лежат в коробке\nна складе.'),
    ('🗄️', 'UPDATE без WHERE —\nвот это я понимаю смелость'),
    ('📶', 'Директор: «Интернета нет!»\nВсе остальные: сидят в интернете.'),
    ('🔌', 'Сначала проверь кабель.\nПотом проверь кабель.\nПотом — кабель.'),
    ('🐭', 'Мышка в MAoS приносит мемы.\nМышка в магазине —\nтолько заявки.'),
    ('🚨', '«СРОЧНО!!!» в 9:00.\nОтвет на «а что случилось?» —\nв 15:40.'),
    ('🖨️', 'Принтер почувствовал дедлайн\nи сразу зажевал бумагу'),
    ('📜', 'Работает? Не трогай.\nНе работает? Тоже не трогай —\nсначала логи.'),
    ('🕯️', 'Перезагрузка — это не костыль.\nЭто ритуал.'),
    ('☕', 'Кофе: ☕☕☕\nЗаявки: 📈📈📈\nЯ: 🫠'),
    ('🔐', 'Логин: admin.\nПароль: admin.\nБезопасность: тоже admin.'),
    ('⚡', '«Можете подключиться?» —\nуже подключился,\nпока вы печатали.'),
    ('🟥', '— Там ошибка!\n— Какая?\n— Красная.'),
    ('🤫', 'Если в чате поддержки тихо —\nэто не к добру.'),
    ('🧀', 'Нашла сыр в серверной.\nДобавила в базу знаний.'),
    ('🎯', 'План на день: 3 задачи.\nФакт: 0 задач, 47 «быстрых\nвопросиков».'),
    ('🔦', 'Кабель воткнут?\n— Да.\n(кабель не воткнут)'),
]

PET_TEXT_MEMES_MORE = [
    ("📞", "Магазин: «Ничего не работает!»\nЧерез 5 минут:\n«А, всё, заработало»"),
    ("🧠", "Мозг в 9:00: 🧠\nМозг в 18:00: 🥔"),
    ("🗓️", "Понедельник.\nЗаявки с пятницы\nсмотрят на тебя."),
    ("🙃", "«Оно само сломалось» —\nклассика жанра"),
    ("💾", "Сделал бэкап — не понадобился.\nНе сделал —\nпонадобился через час."),
    ("🔌", "Удлинитель под кассой —\nглавный враг стабильности"),
    ("🕵️", "Логи: всё хорошо.\nПользователь: всё плохо.\nПравда — где-то посередине."),
    ("📸", "«Пришлите скриншот»\nПрисылают фото экрана\nс телефона под углом 45°"),
    ("📵", "— У нас пропал интернет!\n— Роутер включён?\n— А это который?"),
    ("🧾", "ФН закончился ровно\nв пятницу вечером.\nСовпадение? Не думаю."),
    ("🎮", "«Перерыв 5 минут в тетрис»\n= 45 минут"),
    ("🐌", "Скорость загрузки отчёта\nпозволяет обдумать\nсмысл жизни"),
    ("📶", "Wi-Fi в магазине ловит\nу входа, у кассы\nи в мечтах"),
    ("🐉", "Решил одну проблему —\nпоявились две новые.\nГидра поддержки."),
    ("📝", "Написал инструкцию — не прочитали.\nНаписал короче — тоже.\nНарисовал комикс — спросили в чате."),
    ("🦸", "Кто спасает магазины?\nПоддержка.\nКто спасает поддержку?\n…кофе."),
    ("🕹️", "«Я просто нажал\nкакую-то кнопку»"),
    ("🎂", "Пароль:\nДеньРожденияКота2019"),
    ("⏳", "«Это займёт 5 минут» —\nсамая долгая фраза в IT"),
    ("🧲", "Касса тормозит,\nпотому что на ней стоят\n3 магнита и кружка"),
    ("🛠️", "Тронул — стало работать лучше.\nПодозрительно.\nЛучше не трогать дальше."),
    ("🔧", "Обновление на 4 МБ:\n«исправлены мелкие ошибки»\n(добавлены новые)"),
    ("🎧", "Надел наушники —\nзначит, меня нет.\nВсе всё равно подходят."),
    ("🧊", "«А можно удалённо\nпочинить холодильник?»"),
    ("🔍", "Час искал проблему.\nКабель был не в том порту.\nЭто был мой кабель."),
    ("🏃", "Сказал «я на минутку» —\nвернулся через смену"),
    ("🤝", "Два магазина звонят\nс одной и той же проблемой.\nЭто уже не баг, это эпидемия."),
    ("🐭", "Я мышка.\nЯ тоже не знаю,\nпочему касса не печатает."),
    ("🧓", "«У меня внук\nв компьютерах разбирается,\nон сказал, что это вирус»"),
    ("🌚", "Отвечаешь в чате в 23:00 —\nи всё, ты теперь\n«круглосуточная поддержка»"),
]
PET_TEXT_MEMES += PET_TEXT_MEMES_MORE


# Упитанность: много сыра подряд — мышка круглеет; за несколько часов (и беготнёй) худеет обратно
PET_FAT_PER_FEED = 0.12          # +12% за кормёжку: ~8 сыров подряд — колобок
PET_FAT_DECAY_H = 0.15           # −15% в час сама по себе: за ночь возвращается в форму
PET_FAT_PHRASES = {
    "fed_fat":  ["ух… ещё кусочек — и я колобок", "кажется, я округляюсь 🫠", "ням… но шубка уже жмёт",
                 "сыр — это любовь. и немножко бока"],
    "fed_full": ["всё… больше не влезет 😵", "я круглая. я счастливая. я не встану", "катите меня 🟠",
                 "ещё сыр — и я лопну, честно"],
    "idle":     ["я не толстая, я пушистая!", "надо бы побегать… потом", "*пытается увидеть свои лапки*",
                 "кто-то перекормил мышку 🧀", "бока — это для тепла"],
    "slim":     ["фух, опять стройная 💃", "сбросила бока — можно снова сыр?"],
}

PET_PHRASES = {
    "boop":    ["пи!", "пи-пи!", "эй!", "щекотно!", "🧀?", "пик!"],
    "pet":     ["мрр… ой, пи-пи 💕", "ещё!", "хорошо-то как", "пи~", "тепло 💕"],
    "drop":    ["аааа!", "уиии!", "я лечу!", "пи-и-и!"],
    "dizzy":   ["всё кружится…", "ой-ой", "где пол?"],
    "fed":     ["ням!", "сыыыр!", "хрум-хрум", "лучший день!"],
    "meme":    ["смотри, что нашла!", "свежий мем!", "это тебе 🎁", "принесла!"],
    "nibble":  ["хрум-хрум", "вкусная кнопка", "ой, это не сыр"],
    "title":   ["теперь это МОЁ приложение", "переименовала 😈"],
    "hide":    ["меня тут нет", "…"],
    "found":   ["бу!", "нашёл, да?", "пи!"],
    "wake":    ["а? что?", "я не спала!", "уже утро?"],
    "idle":    ["пи?", "скучно…", "погладь меня", "где мой сыр?",
                "перезагрузи роутер", "а логи смотрел?", "кабель проверь"],
}
# Отношения: −100…+100. Уровни и фразы — чем хуже отношения, тем резче.

# Остальные фразы — тоже по ключам, чтобы у каждой был «злой» вариант
PET_PHRASES.update({
    "sticker_idle": ["смешно же?", "ха-ха", "читай-читай", "😏"],
    "wall":         ["бум!", "ай, стенка!", "ой!"],
    "zoomies":      ["ВЖУХ!", "не могу остановиться!", "ииии!"],
    "dark":         ["кто выключил свет? 😈", "хи-хи, темнота", "щёлк!"],
    "steal":        ["моё!", "теперь это моя кнопка", "попробуй отними 😈"],
    "loot_back":    ["ладно, отдаю 😒", "жадина", "на, держи"],
    "loot_bored":   ["надоела, возвращаю", "забирай"],
    "alibi":        ["это не я", "оно само", "хи-хи"],
    "meme_again":   ["другой? сейчас!", "ладно, ещё один"],
    "meme_go":      ["сейчас принесу!", "я за мемом 🏃", "жди!"],
    "meme_dismiss": ["ну ладно", "не смешно? 🥲", "унесу обратно", "окей"],
    "meme_leave":   ["унесу, пока не спёрли", "ладно, пошла", "пока-пока, мем"],
    "invite_no":    ["ну ладно 😿", "в другой раз", "эх…"],
    "invite_yes":   ["ура, играем!", "поехали!", "держись 😼"],
    "teased_eat":   ["наконец-то…", "в следующий раз не мешай", "хмф. вкусно."],
    "game_user_won": ["ты молодец! 🎉", "ну ты даёшь!", "в этот раз твоя взяла"],
    "game_pet_won": ["хи-хи, я выиграла 😼", "ещё разок?", "мышка — чемпион!"],
    "ttt_think":    ["хмм…", "дай подумать", "ага!", "так-так"],
    "catch_hit":    ["ай!", "поймал!", "нечестно!", "пи!", "ну вот…"],
    "shell_shuffle": ["тасую! 🌀", "следи!", "раз-два-три"],
    "shell_right":  ["угадал! 🧀", "глазастый!", "эх…"],
    "shell_wrong":  ["не-а 😼", "мимо!", "сыр мой!"],
    "pairs_ok":     ["есть!", "пара! 👍", "отлично"],
    "pairs_miss":   ["почти!", "не то", "хи-хи"],
    "bomb":         ["БУМ!"],
})

# Плохое настроение: «angry» — обижена (−20…−60), «furious» — в бешенстве (ниже −60).
# Если отношения плохие, мышка берёт фразы отсюда вместо обычных.
PET_MOOD_PHRASES = {
    "boop":    {"angry":   ["не тыкай", "эй! руки!", "ещё раз — укушу", "отстань", "тык-тык… смешно тебе?"],
                "furious": ["КУСЬ!", "убери палец", "я сказала НЕ ТЫКАТЬ", "💢", "ещё раз — и без пальца"]},
    "pet":     {"angry":   ["хмф… ладно, чуть-чуть", "не думай, что я простила", "…ну ладно",
                            "гладь-гладь, всё равно обижена"],
                "furious": ["…", "это ничего не меняет", "одну секунду. и всё.", "не прощу. но гладь"]},
    "drop":    {"angry":   ["поставь, где взял!", "куда тащишь?!", "отпусти меня!", "опять таскает…"],
                "furious": ["ПОЛОЖИ. МЕНЯ.", "руки прочь!", "я не сумка!", "отпусти, живодёр!"]},
    "dizzy":   {"angry":   ["всё из-за тебя…", "голова кружится. спасибо", "ну и зачем…"],
                "furious": ["меня тошнит. от тебя", "запомню 💢", "мир кружится. ненавижу"]},
    "fed":     {"angry":   ["хмф. сыр — не извинение", "ладно. вкусно. но я злюсь", "ням. всё равно обижена"],
                "furious": ["сыр заберу. тебя не прощу", "думаешь, сыром откупишься?", "хрум. 💢"]},
    "meme":    {"angry":   ["на. и работай", "держи. последний", "вот. доволен?"],
                "furious": ["на, подавись", "бери и отстань", "мем. и чтоб я тебя не видела"]},
    "nibble":  {"angry":   ["грызу назло", "это тебе за всё", "хрум. месть"],
                "furious": ["перегрызу всё 💢", "это не кнопка, это месть", "хрусть. и ещё хрусть"]},
    "title":   {"angry":   ["переименовала. сам виноват", "теперь это МОЁ приложение. заслужил"],
                "furious": ["окно моё. ты уволен 😈", "это теперь мой MAoS"]},
    "hide":    {"angry":   ["не ищи меня", "я обиделась и ушла"],
                "furious": ["меня нет. для тебя — нет", "…"]},
    "found":   {"angry":   ["ну нашёл. и что?", "отстань"],
                "furious": ["не трогай", "💢"]},
    "wake":    {"angry":   ["чего надо?", "дай поспать, зануда", "опять ты…"],
                "furious": ["РАЗБУДИЛ. ЗАЧЕМ.", "уйди", "я спала. от тебя"]},
    "sticker_idle": {"angry": ["читай быстрее", "посмеялся? работай"],
                     "furious": ["прочитал? работать", "хватит пялиться"]},
    "wall":    {"angry":   ["больно!", "ай! это всё ты!"],
                "furious": ["💢 стенка!", "ну спасибо!"]},
    "zoomies": {"angry":   ["бегу от тебя!", "вжух. назло"],
                "furious": ["РРРРР!", "сейчас всё снесу!"]},
    "dark":    {"angry":   ["посиди в темноте, подумай", "свет выключен. за плохое поведение"],
                "furious": ["темнота. как твоё будущее 😈", "щёлк. страдай"]},
    "steal":   {"angry":   ["моё теперь. заслужил", "это компенсация"],
                "furious": ["кнопку не отдам. никогда", "это за всё 💢"]},
    "loot_back": {"angry":   ["подавись своей кнопкой", "на. жадина"],
                  "furious": ["забирай. я ещё вернусь", "на. но я запомнила"]},
    "loot_bored": {"angry":  ["надоела. как и ты", "забирай своё барахло"],
                   "furious": ["на. сломанная, наверное"]},
    "alibi":   {"angry":   ["я. и что?", "это я. заслужил"],
                "furious": ["да, я. и ещё сделаю", "я. и не жалею"]},
    "meme_again": {"angry": ["опять?!", "ладно. последний"],
                   "furious": ["ещё один?! ну ты…"]},
    "meme_go": {"angry":   ["ладно, схожу. медленно", "иду… не торопи"],
                "furious": ["иду. но я злая", "схожу. в последний раз"]},
    "meme_dismiss": {"angry": ["не смешно ему…", "ну и не надо"],
                     "furious": ["сам ты не смешной", "больше не принесу"]},
    "meme_leave": {"angry": ["забираю. не заслужил", "всё, работай"],
                   "furious": ["всё, унесла. работай", "мем ушёл. как и моё терпение"]},
    "invite_no": {"angry": ["ну и не больно хотелось"],
                  "furious": ["больше не позову"]},
    "invite_yes": {"angry": ["ладно, сыграем. но я злюсь"],
                   "furious": ["играем. проиграешь"]},
    "game_user_won": {"angry": ["повезло. просто повезло", "хмф"],
                      "furious": ["нечестно! ты жульничал!", "реванш. сейчас же"]},
    "game_pet_won": {"angry": ["так тебе и надо 😼", "ха. продул"],
                     "furious": ["даже тут проиграл. иди работай", "слабак 😼"]},
    "ttt_think": {"angry": ["думаю. не мешай"], "furious": ["молчи"]},
    "catch_hit": {"angry": ["пусти!", "больно!"], "furious": ["руки!", "КУСЬ"]},
    "shell_shuffle": {"angry": ["следи, если сможешь"], "furious": ["всё равно не угадаешь"]},
    "shell_right": {"angry": ["случайность"], "furious": ["угадал. и что?"]},
    "shell_wrong": {"angry": ["мимо. как всегда"], "furious": ["ха! мимо!"]},
    "pairs_ok": {"angry": ["ну ок"], "furious": ["повезло"]},
    "pairs_miss": {"angry": ["мимо, ха"], "furious": ["не то. ожидаемо"]},
    "teased_eat": {"angry": ["в следующий раз не мешай", "хмф. вкусно."],
                   "furious": ["съела. назло тебе"]},
}
PET_REL_LEVELS = [   # (нижняя граница, ключ, подпись)
    (60, "love", "Обожает тебя 💕"),
    (20, "friend", "Дружит с тобой 😊"),
    (-20, "neutral", "Нейтрально 😐"),
    (-60, "angry", "Обижена 😠"),
    (-101, "furious", "В бешенстве 💢"),
]
PET_REL_PHRASES = {
    "work": {
        "love":    ["ещё мем? ладно, но потом работать 😉", "держи, но это последний… наверное"],
        "friend":  ["опять мем? а работать кто будет? 😅", "последний на сегодня, договорились?",
                    "мемы мемами, а заявки сами себя не закроют"],
        "neutral": ["может, поработаешь уже?", "я тебе не мемоносец", "хватит мемов, работай"],
        "angry":   ["иди работай, а не мемы смотри!", "сколько можно?! РАБОТАЙ", "заявки горят, а он мемы листает"],
        "furious": ["Иди. Работай. Бездельник.", "ещё раз попросишь мем — съем провод от мыши",
                    "никаких мемов, пока не закроешь все заявки!"],
    },
    "refuse": {
        "angry":   ["не понесу. работай.", "сам неси свои мемы", "нет. и не проси"],
        "furious": ["НЕТ.", "мемы кончились. для тебя — навсегда", "даже не думай"],
    },
    "tease": {
        "love":    ["эй, мой сыр! ну отпусти 🥺", "так нечестно!"],
        "friend":  ["эй! я же к сыру бежала!", "отдай меня сыру!"],
        "neutral": ["ну и зачем?! сыр же!", "издеваешься, да?"],
        "angry":   ["сначала даёшь, потом отбираешь?! жадина!", "это низко. очень низко"],
        "furious": ["я тебе это припомню 💢", "ещё раз — и я перегрызу тебе все кнопки"],
    },
    "throw": {
        "love":    ["уиии! но аккуратнее 😵", "я не мячик!"],
        "friend":  ["эй, полегче!", "я не мячик!", "ай-ай-ай"],
        "neutral": ["хватит меня швырять!", "больно вообще-то"],
        "angry":   ["прекрати немедленно!", "я тебе не игрушка!", "ещё раз — и обижусь насовсем"],
        "furious": ["ВСЁ. Я запомнила.", "руки убрал!", "живодёр 💢"],
    },
    "shake": {
        "love":    ["ой-ой, землетрясение! 😵", "укачало…"],
        "friend":  ["хватит трясти окно!", "меня укачивает 🤢"],
        "neutral": ["прекрати трясти!", "я сейчас всё тут заблюю"],
        "angry":   ["ты что творишь?!", "хватит! меня тошнит!", "я тебе не шарик в погремушке!"],
        "furious": ["ещё раз тряхнёшь — уйду жить в Outlook", "достал!!! 💢", "ОСТАНОВИСЬ."],
    },
    "pet_no": {
        "angry":   ["не трогай меня", "отстань", "руки!"],
        "furious": ["не прикасайся ко мне 💢", "даже не пытайся", "кусь!"],
    },
    "idle": {
        "angry":   ["хмф", "я всё ещё обижена", "…", "работай давай", "не смотри на меня",
                    "я тут сижу и злюсь", "а мог бы извиниться. сыром"],
        "furious": ["💢", "я с тобой не разговариваю", "иди работай, бездельник", "бесишь",
                    "я всё записываю в дневник", "даже не подходи"],
    },
    "makeup": {
        "neutral": ["ладно… прощаю немножко", "ну так уж и быть"],
        "friend":  ["всё, мир! 🤝", "я больше не сержусь"],
    },
}

PET_TAB_PHRASES = {
    "Пинг":      ["пинг-пинг-пинг", "ну что, отвечает?"],
    "Сканер":    ["ищу мышей в сети… 🔍"],
    "SQL":       ["без WHERE не запускай!", "SELECT * FROM cheese"],
    "Видеореги": ["я в кадре?", "помаши в камеру"],
    "Отбивки":   ["скопируй и вставь, всё просто"],
    "Развлечения": ["поиграем?", "я за тетрис"],
    "Роутеры":   ["можно я перегрызу провод? шучу"],
}


def _pet_list_memes(dirs):
    """Картинки-мемы из папок (общая на шаре + своя). Вызывается в отдельном
    потоке — шара бывает медленной."""
    out = []
    for d in dirs:
        if not d:
            continue
        try:
            for name in os.listdir(d):
                if name.lower().endswith(PET_MEME_EXT):
                    out.append(os.path.join(d, name))
        except Exception:
            pass
    return out

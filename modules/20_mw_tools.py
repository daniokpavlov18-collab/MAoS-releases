# -*- coding: utf-8 -*-
# MAoS · модуль «mw_tools» — главное окно: развлечения, палитра Ctrl+K, хоткеи, пинг/скан.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwTools:
    """Часть MainWindow (развлечения, палитра Ctrl+K, хоткеи, пинг/скан). Методы работают как методы главного окна."""


    # ── Хотбар хелперы ───────────────────────────────────────────────
    def _tab_games(self):
        w = QWidget(); w.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(0)
        lay.addStretch(1)

        ico = QLabel("🎮")
        ico.setAlignment(Qt.AlignHCenter)
        ico.setStyleSheet("font-size:52px;background:transparent;border:none;")
        lay.addWidget(ico); lay.addSpacing(16)

        t = QLabel("Развлечения")
        t.setAlignment(Qt.AlignHCenter)
        t.setStyleSheet("font-size:20px;font-weight:700;background:transparent;border:none;")
        lay.addWidget(t); lay.addSpacing(8)

        s = QLabel("Небольшие игры для перерыва")
        s.setAlignment(Qt.AlignHCenter)
        s.setStyleSheet("color:#475569;font-size:13px;background:transparent;border:none;")
        lay.addWidget(s); lay.addSpacing(32)

        # Карточки раскладываются сеткой: в широком окне все в ряд, в узком — 2×2 или
        # в столбик (раньше они стояли в одном ряду и при узком окне обрезались).
        game_cards = []

        # Тетрис
        tet_card = QWidget()
        tet_card.setStyleSheet(
            "QWidget{background:rgba(255,255,255,0.04);"
            "border:1px solid rgba(255,255,255,0.08);border-radius:14px;}")
        tet_card.setFixedWidth(220)
        tet_cl = QVBoxLayout(tet_card); tet_cl.setContentsMargins(20,20,20,20); tet_cl.setSpacing(10)
        tet_ico = QLabel("🟦"); tet_ico.setAlignment(Qt.AlignHCenter)
        tet_ico.setStyleSheet("font-size:36px;background:transparent;border:none;")
        tet_t = QLabel("Тетрис"); tet_t.setAlignment(Qt.AlignHCenter)
        tet_t.setStyleSheet("font-size:16px;font-weight:700;background:transparent;border:none;")
        tet_d = QLabel("Классическая игра\nс таблицей рекордов")
        tet_d.setAlignment(Qt.AlignHCenter)
        tet_d.setStyleSheet("color:#475569;font-size:11px;background:transparent;border:none;")
        tet_btn = QPushButton("▶  Играть")
        tet_btn.setFixedHeight(36)
        tet_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;border:none;border-radius:8px;"
            "color:#fff;font-size:13px;font-weight:700;}"
            "QPushButton:hover{background:#2563eb;}")
        tet_btn.clicked.connect(self._open_tetris)
        for ww in (tet_ico, tet_t, tet_d, tet_btn):
            tet_cl.addWidget(ww)
        game_cards.append(tet_card)

        # Дурак
        dk_card = QWidget()
        dk_card.setStyleSheet(
            "QWidget{background:rgba(255,255,255,0.04);"
            "border:1px solid rgba(255,255,255,0.08);border-radius:14px;}")
        dk_card.setFixedWidth(220)
        dk_cl = QVBoxLayout(dk_card); dk_cl.setContentsMargins(20,20,20,20); dk_cl.setSpacing(10)
        dk_ico = QLabel("♠"); dk_ico.setAlignment(Qt.AlignHCenter)
        dk_ico.setStyleSheet("font-size:36px;color:#ef4444;background:transparent;border:none;")
        dk_t = QLabel("Дурак онлайн"); dk_t.setAlignment(Qt.AlignHCenter)
        dk_t.setStyleSheet("font-size:16px;font-weight:700;background:transparent;border:none;")
        dk_d = QLabel("Подкидной · 2 игрока\nчерез сеть MAoS")
        dk_d.setAlignment(Qt.AlignHCenter)
        dk_d.setStyleSheet("color:#475569;font-size:11px;background:transparent;border:none;")
        dk_btn = QPushButton("▶  Играть")
        dk_btn.setFixedHeight(36)
        dk_btn.setStyleSheet(
            "QPushButton{background:#7f1d1d;border:none;border-radius:8px;"
            "color:#fff;font-size:13px;font-weight:700;}"
            "QPushButton:hover{background:#991b1b;}")
        dk_btn.clicked.connect(self._open_durak)
        for ww in (dk_ico, dk_t, dk_d, dk_btn):
            dk_cl.addWidget(ww)
        game_cards.append(dk_card)

        # АФК Герой
        afk_card = QWidget()
        afk_card.setStyleSheet(
            "QWidget{background:rgba(255,255,255,0.04);"
            "border:1px solid rgba(255,255,255,0.08);border-radius:14px;}")
        afk_card.setFixedWidth(220)
        afk_cl = QVBoxLayout(afk_card); afk_cl.setContentsMargins(20,20,20,20); afk_cl.setSpacing(10)
        afk_ico = QLabel("⚔️"); afk_ico.setAlignment(Qt.AlignHCenter)
        afk_ico.setStyleSheet("font-size:36px;background:transparent;border:none;")
        afk_t = QLabel("АФК Герой"); afk_t.setAlignment(Qt.AlignHCenter)
        afk_t.setStyleSheet("font-size:16px;font-weight:700;background:transparent;border:none;")
        afk_d = QLabel("Герой сражается сам —\nдаже пока окно закрыто")
        afk_d.setAlignment(Qt.AlignHCenter)
        afk_d.setStyleSheet("color:#475569;font-size:11px;background:transparent;border:none;")
        afk_btn = QPushButton("▶  Играть")
        afk_btn.setFixedHeight(36)
        afk_btn.setStyleSheet(
            "QPushButton{background:#065f46;border:none;border-radius:8px;"
            "color:#fff;font-size:13px;font-weight:700;}"
            "QPushButton:hover{background:#047857;}")
        afk_btn.clicked.connect(self._open_afkrpg)
        for ww in (afk_ico, afk_t, afk_d, afk_btn):
            afk_cl.addWidget(ww)
        game_cards.append(afk_card)

        # Support Survivors (выживание в духе Vampire Survivors; в коде — «avral»)
        av_card = QWidget()
        av_card.setStyleSheet(
            "QWidget{background:rgba(255,255,255,0.04);"
            "border:1px solid rgba(255,255,255,0.08);border-radius:14px;}")
        av_card.setFixedWidth(220)
        av_cl = QVBoxLayout(av_card); av_cl.setContentsMargins(20,20,20,20); av_cl.setSpacing(10)
        av_ico = QLabel("🎧"); av_ico.setAlignment(Qt.AlignHCenter)
        av_ico.setStyleSheet("font-size:36px;background:transparent;border:none;")
        av_t = QLabel("Support Survivors"); av_t.setAlignment(Qt.AlignHCenter)
        av_t.setStyleSheet("font-size:16px;font-weight:700;background:transparent;border:none;")
        av_d = QLabel("Продержись смену, когда\nтикеты лезут со всех сторон")
        av_d.setAlignment(Qt.AlignHCenter)
        av_d.setStyleSheet("color:#475569;font-size:11px;background:transparent;border:none;")
        av_btn = QPushButton("▶  Играть")
        av_btn.setFixedHeight(36)
        av_btn.setStyleSheet(
            "QPushButton{background:#7c2d12;border:none;border-radius:8px;"
            "color:#fff;font-size:13px;font-weight:700;}"
            "QPushButton:hover{background:#9a3412;}")
        av_btn.clicked.connect(self._open_avral)
        for ww in (av_ico, av_t, av_d, av_btn):
            av_cl.addWidget(ww)
        game_cards.append(av_card)

        # Скоропечать — тренажёр скорости печати
        ty_card = QWidget()
        ty_card.setStyleSheet(
            "QWidget{background:rgba(255,255,255,0.04);"
            "border:1px solid rgba(255,255,255,0.08);border-radius:14px;}")
        ty_card.setFixedWidth(220)
        ty_cl = QVBoxLayout(ty_card); ty_cl.setContentsMargins(20,20,20,20); ty_cl.setSpacing(10)
        ty_ico = QLabel("⌨️"); ty_ico.setAlignment(Qt.AlignHCenter)
        ty_ico.setStyleSheet("font-size:36px;background:transparent;border:none;")
        ty_t = QLabel("Скоропечать"); ty_t.setAlignment(Qt.AlignHCenter)
        ty_t.setStyleSheet("font-size:16px;font-weight:700;background:transparent;border:none;")
        ty_d = QLabel("Сколько знаков в минуту?\nТаблица рекордов отдела")
        ty_d.setAlignment(Qt.AlignHCenter)
        ty_d.setStyleSheet("color:#475569;font-size:11px;background:transparent;border:none;")
        ty_btn = QPushButton("▶  Печатать")
        ty_btn.setFixedHeight(36)
        ty_btn.setStyleSheet(
            "QPushButton{background:#6d28d9;border:none;border-radius:8px;"
            "color:#fff;font-size:13px;font-weight:700;}"
            "QPushButton:hover{background:#7c3aed;}")
        ty_btn.clicked.connect(self._open_typing)
        for ww in (ty_ico, ty_t, ty_d, ty_btn):
            ty_cl.addWidget(ww)
        game_cards.append(ty_card)

        grid_host = QWidget(); grid_host.setStyleSheet("background:transparent;")
        grid = QGridLayout(grid_host); grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(20); grid.setVerticalSpacing(20)
        row = QHBoxLayout(); row.addStretch(); row.addWidget(grid_host); row.addStretch()
        lay.addLayout(row)

        def _reflow(width):
            card_w, gap = 220, 20
            cols = max(1, min(len(game_cards), (width - 40 + gap) // (card_w + gap)))
            if cols == 3 and len(game_cards) == 4:
                cols = 2                       # 3+1 смотрится криво — лучше 2×2
            if cols == 4 and len(game_cards) == 5:
                cols = 3                       # 4+1 — тоже: лучше 3+2
            if getattr(grid_host, "_cols", None) == cols:
                return
            grid_host._cols = cols
            for c in game_cards:
                grid.removeWidget(c)
            for i, c in enumerate(game_cards):
                grid.addWidget(c, i // cols, i % cols)
        _reflow(3 * 240 + 40)
        self._games_reflow = _ResizeWatcher(w, _reflow)
        lay.addStretch(2)
        return w

    def _flags_poll(self):
        if self._flags_busy:
            return
        self._flags_busy = True
        worker = FlagsFetchWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._flags_loaded)
        thread.finished.connect(thread.deleteLater)
        self._flags_thread = thread
        thread.start()

    def _flags_loaded(self, d, err):
        self._flags_busy = False
        if d is None:
            return                      # шара недоступна — остаётся последнее известное состояние
        flags_save_cache(d)
        self._flags_apply(set(d["disabled"]))

    def _flags_apply(self, disabled):
        before = set(_REMOTE_DISABLED)
        _REMOTE_DISABLED.clear(); _REMOTE_DISABLED.update(disabled)
        if before != _REMOTE_DISABLED:
            logging.info("Аварийные выключатели: выключено %s", sorted(_REMOTE_DISABLED) or "ничего")
        # уже открытое — закрываем (игры сохраняют прогресс в своём closeEvent)
        for key, attr in (("afk", "_afk_win"), ("survivors", "_avral_win"), ("tetris", "_tetris_win"),
                          ("durak", "_durak_win"), ("typing", "_typing_win")):
            win = getattr(self, attr, None)
            if win is not None and not feature_on(key):
                try:
                    if win.isVisible():
                        win.close()
                except RuntimeError:
                    pass
        if not feature_on("dvr_audio") and getattr(self, "_dvr_audio_btn", None) is not None:
            try:
                if self._dvr_audio_btn.isChecked():
                    self._dvr_audio_btn.setChecked(False)      # звук остановится через обработчик кнопки
            except RuntimeError:
                pass

    def _feature_guard(self, key):
        """Функция выключена администратором — сообщаем и не запускаем."""
        if feature_on(key):
            return True
        title = FEATURE_TITLES.get("games" if (key in _GAME_FLAGS and "games" in _REMOTE_DISABLED) else key, key)
        QMessageBox.information(self, "Временно отключено",
                                "«%s» временно отключено администратором." % title)
        return False

    def _open_durak(self):
        if not self._feature_guard("durak"):
            return
        try:
            if hasattr(self, '_durak_win') and self._durak_win and self._durak_win.isVisible():
                self._durak_win.raise_(); self._durak_win.activateWindow(); return
        except RuntimeError:
            self._durak_win = None
        self._durak_win = DurakWindow()
        self._durak_win.show()
        self._durak_win.raise_()
        self._durak_win.activateWindow()

    def _open_avral(self):
        if not self._feature_guard("survivors"):
            return
        if getattr(self, "_avral_win", None) is None:
            self._avral_win = AvralWindow(main=self)
        self._avral_win.show()
        self._avral_win.raise_()
        self._avral_win.activateWindow()

    def _open_afkrpg(self):
        if not self._feature_guard("afk"):
            return
        self._achv_track("afk_opened")
        if not hasattr(self, '_afk_win') or self._afk_win is None:
            self._afk_win = AfkRpgWindow(main=self)
            pos = self.frameGeometry().topRight()
            self._afk_win.move(pos.x() + 10, pos.y())
        self._afk_win.show()
        self._afk_win.raise_()
        self._afk_win.activateWindow()

    def _open_tetris(self):
        if not self._feature_guard("tetris"):
            return
        if not hasattr(self, '_tetris_win') or self._tetris_win is None:
            self._tetris_win = TetrisWindow()
            pos = self.frameGeometry().topRight()
            self._tetris_win.move(pos.x() + 10, pos.y())
        self._tetris_win.show()
        self._tetris_win.raise_()
        self._tetris_win.activateWindow()

    def _open_typing(self):
        if not self._feature_guard("typing"):
            return
        if getattr(self, "_typing_win", None) is None:
            self._typing_win = TypingWindow(main=self)
            geo = self.frameGeometry()
            self._typing_win.move(geo.x() + (geo.width() - self._typing_win.width()) // 2,
                                  geo.y() + (geo.height() - self._typing_win.height()) // 2)
        self._typing_win.show()
        self._typing_win.raise_()
        self._typing_win.activateWindow()
        self._typing_win.setFocus()

    def _tab_by_label(self, keyword):
        """Переключает на вкладку по ключевому слову в тексте кнопки."""
        idx = next((i for i, btn in enumerate(self._side_btns)
                    if keyword in btn.text()), None)
        if idx is not None:
            self._switch_tab(idx)

    # ── Командная строка (Ctrl+K) ───────────────────────────────────────
    def _open_palette(self):
        recent = self.config.get("palette_recent", [])
        pal = CommandPalette(self, self._palette_items, recent)
        geo = self.frameGeometry()
        pal.move(geo.x() + (geo.width() - pal.width()) // 2, geo.y() + 70)
        pal.exec_()
        cmd = pal.chosen
        if not cmd:
            return
        if not cmd.get("exact"):
            key = cmd.get("id", cmd["title"])          # id не зависит от номера магазина в названии
            rec = [t for t in recent if t != key]
            self.config["palette_recent"] = [key] + rec[:7]
            try:
                save_config(self.config)
            except Exception:
                pass
        try:
            cmd["run"]()
        except Exception as e:
            logging.error("Командная строка: %s\n%s", e, traceback.format_exc())
            self.show_error("Не удалось выполнить: %s" % e)

    def _pal_set_shop(self, num):
        self.shop_input.setText(str(num))

    def _pal_need_shop(self, fn):
        def run():
            if not self.shop_input.text().strip():
                self.show_error("Сначала введи номер магазина (или набери его в Ctrl+K)")
                return
            fn()
        return run

    def _pal_open_shop(self, num):
        self._pal_set_shop(num)
        self.search()

    def _pal_ping_shop(self, num=None):
        if num:
            self._pal_set_shop(num)
        self.do_ping(continuous=True)
        self._tab_by_label("Пинг")

    def _pal_scan_shop(self, num=None):
        if num:
            self._pal_set_shop(num)
        self.do_scan()
        self._tab_by_label("Сканер")

    def _pal_rms_shop(self, num=None):
        if num:
            self._pal_set_shop(num)
        self._tab_by_label("ПК")
        self._pc_connect_rms()

    def _pal_ping_ip(self, ip, continuous):
        self.ping_ip_input.setText(ip)
        self._tab_by_label("Пинг")
        self.do_ping_ip(continuous=continuous)

    def _pal_open_arena(self):
        self._open_afkrpg()
        if getattr(self, "_afk_win", None) is not None:
            self._afk_win._open_arena()

    def _palette_items(self, query):
        q = (query or "").strip()
        exact = []
        m_shops = re.fullmatch(r"(?:rt)?(\d{1,6})((?:\s+\d{1,6})*)", q, re.I)
        if m_shops:
            num = m_shops.group(1)
            exact += [
                {"icon": "🏪", "title": "Открыть магазин %s" % (q if m_shops.group(2) else num), "hint": "карточка",
                 "run": lambda v=(q if m_shops.group(2) else num): self._pal_open_shop(v), "exact": True},
                {"icon": "📡", "title": "Пинг магазина %s" % num, "hint": "непрерывный",
                 "run": lambda n=num: self._pal_ping_shop(n), "exact": True},
                {"icon": "🔭", "title": "Сканировать сеть магазина %s" % num,
                 "run": lambda n=num: self._pal_scan_shop(n), "exact": True},
                {"icon": "🖥️", "title": "RMS к ПК магазина %s" % num,
                 "run": lambda n=num: self._pal_rms_shop(n), "exact": True},
            ]
        m_ip = re.fullmatch(r"(\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?", q)
        if m_ip and all(0 <= int(x) <= 255 for x in m_ip.group(1).split(".")):
            ip = m_ip.group(1)
            exact += [
                {"icon": "📡", "title": "Пинг %s" % ip, "hint": "4 пакета",
                 "run": lambda v=ip: self._pal_ping_ip(v, False), "exact": True},
                {"icon": "🔁", "title": "Непрерывный пинг %s" % ip,
                 "run": lambda v=ip: self._pal_ping_ip(v, True), "exact": True},
            ]
        common = []
        for btn in self._side_btns:
            name = btn.text().strip()
            if not name:
                continue
            common.append({"id": "tab:" + name, "icon": "↪", "title": "Перейти: %s" % name, "hint": "вкладка",
                           "keys": "вкладка открыть",
                           "run": lambda b=btn: self._switch_tab(self._side_btns.index(b))})
        cur = self.shop_input.text().strip().split()[:1]
        cur = cur[0] if cur else ""
        sfx = (" %s" % cur) if cur else ""
        common += [
            {"icon": "📡", "id": "ping_cur", "title": "Пинг текущего магазина" + sfx, "hint": "Ctrl+E", "keys": "ping",
             "run": self._pal_need_shop(self._pal_ping_shop)},
            {"icon": "🖥️", "id": "rms_cur", "title": "RMS к ПК текущего магазина" + sfx, "hint": "Ctrl+R", "keys": "rms пк подключиться",
             "run": self._pal_need_shop(self._pal_rms_shop)},
            {"icon": "🔭", "id": "scan_cur", "title": "Сканировать сеть текущего магазина" + sfx, "hint": "Ctrl+T", "keys": "сканер scan",
             "run": self._pal_need_shop(self._pal_scan_shop)},
            {"icon": "🔄", "id": "reload", "title": "Обновить карточку магазина", "keys": "карточка",
             "run": self._pal_need_shop(self._load_card)},
            {"icon": "💬", "id": "comments", "title": "Комментарии магазина", "keys": "карточка фото", "run": self._open_comments_dialog},
            {"icon": "🕓", "id": "timeline", "title": "Хронология магазина", "keys": "история события связь кто смотрел",
             "run": self._open_timeline_dialog},
            {"icon": "📖", "id": "help", "title": "Справка MAoS", "hint": "F1",
             "keys": "помощь справка база знаний как инструкция help faq", "run": lambda: open_help(self)},
            {"icon": "🧱", "id": "tetris", "title": "Тетрис", "keys": "игра", "run": self._open_tetris},
            {"icon": "⌨", "id": "typing", "title": "Скоропечать — тренажёр печати",
             "keys": "игра печать клавиатура скорость слепая тренажер typing", "run": self._open_typing},
            {"icon": "⚔", "id": "afk", "title": "АФК Герой", "keys": "игра rpg", "run": self._open_afkrpg},
            {"icon": "🩺", "id": "diag", "title": "Диагностика магазина", "keys": "проверка пинг отчёт заявка",
             "run": self._open_diag_dialog},
            {"icon": "✉", "id": "mail", "title": "Письмо по шаблону", "keys": "письмо почта шаблон заявка запрос m-core выезд инженер",
             "run": self._open_mail_dialog},
            {"icon": "📉", "id": "problems", "title": "Проблемные магазины", "keys": "рейтинг обрывы связь простой",
             "run": self._open_problem_shops},
            {"icon": "🎧", "id": "avral", "title": "Support Survivors", "keys": "игра выживание тикеты аврал саппорт сурвайворс",
             "run": self._open_avral},
            {"icon": "🏟", "id": "arena", "title": "Арена (АФК Герой)", "keys": "игра бой", "run": self._pal_open_arena},
        ]
        if is_admin_user():
            common.append({"icon": "🛰", "id": "diag_agent", "title": "Удалённая диагностика регистраторов",
                           "keys": "агент диагностика удалённая видеорег регистратор github", "run": lambda: open_diag_agent(self)})
        return exact, common

    def _hotbar_ping(self):
        self._achv_builtin_shortcut("ctrl_e")
        num = self.shop_input.text().strip()
        if not num: self.show_error("Введи номер магазина"); return
        self.do_ping(continuous=True)
        self._tab_by_label("Пинг")

    def _hotbar_rms(self):
        self._achv_builtin_shortcut("ctrl_r")
        num = self.shop_input.text().strip()
        if not num: self.show_error("Введи номер магазина"); return
        self._tab_by_label("ПК")
        self._pc_connect_rms()

    def _hotbar_scan(self):
        self._achv_builtin_shortcut("ctrl_t")
        num = self.shop_input.text().strip()
        if not num: self.show_error("Введи номер магазина"); return
        self.do_scan()
        self._tab_by_label("Сканер")

    def _hotbar_dvr(self):
        """Переключает на вкладку Видеореги."""
        self._tab_by_label("Видеореги")

    def _hotbar_otbivki(self):
        self._achv_builtin_shortcut("ctrl_g")
        self._tab_by_label("Отбивки")

    def _hotbar_sql(self):
        self._achv_builtin_shortcut("ctrl_s")
        self._tab_by_label("SQL")

    # ── Search ────────────────────────────────────────────────────────
    def search(self):
        self._achv_builtin_shortcut("enter")
        raw = self.shop_input.text().strip()
        if not raw: self.show_error("Введи номер магазина"); return
        nums = raw.split()   # несколько магазинов через пробел
        num  = nums[0]       # первый — основной для карточки/кнопок
        self.error_lbl.setText("")
        self.ping_btn.setText("📡  Пинг rt%s (4 пакета)" % num)
        self.ping_cont_btn.setText("🔁  Непрерывный пинг rt%s" % num)
        self.scan_btn.setText("🔭  Сканировать сеть магазина " + num)
        self._pc_refresh(num)
        self._load_card()
        # Останавливаем предыдущий сканер
        if self.scan_worker:
            self.scan_worker.stop()

        self._tab_by_label("Карточка")

        # Поведение Enter настраивается в Настройках → Поведение
        behavior = self.config.get("enter_behavior", "card")
        if behavior in ("card_ping", "card_ping_scan"):
            for n in nums:
                self.do_ping(continuous=True, shop_num=n)
        if behavior == "card_ping_scan":
            self.do_scan()

    # ── Пинг (вкладка Пинг) ──────────────────────────────────────────
    def do_ping_ip(self, continuous=False):
        host = self.ping_ip_input.text().strip()
        if not host: self.show_error("Введи IP или hostname"); return
        self._achv_track("pings")
        tab_w = self._make_ping_tab_widget(single_host=True)
        label = host
        tab_w._ping_label, tab_w._single, tab_w._st_int, tab_w._st_ext = label, True, None, None
        idx = self.ping_tabs.addTab(tab_w, label)
        self._ping_tab_icon(tab_w)
        self.ping_tabs.setCurrentIndex(idx)
        self._ping_hint.hide(); self.ping_tabs.show()
        worker = PingWorker(host, None, continuous=continuous, single_host=True)
        thread = PingThread(worker)
        def update_stats(line, tw=tab_w):
            tw._out_int.append(line)
            line_up = line.upper()
            is_ok   = "TTL=" in line_up
            is_fail = "ПРЕВЫШЕН" in line_up or "REQUEST" in line_up or "НЕДОСТУПЕН" in line_up
            if is_ok:
                tw._sent_int += 1; tw._recv_int += 1
            elif is_fail:
                tw._sent_int += 1
            if is_ok or is_fail:
                self._ping_tab_state(tw, "int", is_ok)
            loss = 0 if tw._sent_int == 0 else int((1 - tw._recv_int / tw._sent_int) * 100)
            tw._int_stats.setText("↑%d  ↓%d  loss:%d%%" % (tw._sent_int, tw._recv_int, loss))
        worker.line_int.connect(update_stats)
        worker.done.connect(lambda int_ok, ext_ok, tw=tab_w: self._on_ping_done(tw, int_ok, ext_ok))
        tab_w._stop_btn.setEnabled(True)
        try: tab_w._stop_btn.clicked.disconnect()
        except Exception: pass
        tab_w._stop_btn.clicked.connect(lambda _=False, tw=tab_w: self._stop_ping_tab(tw))
        self._ping_sessions[tab_w] = {'worker': worker, 'thread': thread, 'num': host}
        thread.start()

    def do_ping(self, continuous=False, shop_num=None):
        _raw = self.shop_input.text().strip().split()
        num = shop_num or (_raw[0] if _raw else "")
        if not num:
            self.show_error("Введи номер магазина"); return
        if not num: self.show_error("Введи номер"); return
        self._achv_track("pings")
        tab_w = self._make_ping_tab_widget()
        label = "rt%s" % num
        tab_w._ping_label, tab_w._single, tab_w._st_int, tab_w._st_ext = label, False, None, None
        idx = self.ping_tabs.addTab(tab_w, label)
        self._ping_tab_icon(tab_w)
        self.ping_tabs.setCurrentIndex(idx)
        self._ping_hint.hide(); self.ping_tabs.show()
        worker = PingWorker("rt" + num, num, continuous=continuous)
        thread = PingThread(worker)
        ping_started_at = time.time()
        def update_int_stats(line, tw=tab_w):
            tw._out_int.append(line)
            line_up = line.upper()
            is_ok   = "TTL=" in line_up
            is_fail = "ПРЕВЫШЕН" in line_up or "REQUEST" in line_up or "НЕДОСТУПЕН" in line_up
            if is_ok:
                tw._sent_int += 1; tw._recv_int += 1
            elif is_fail:
                tw._sent_int += 1
            if is_ok or is_fail:
                self._ping_tab_state(tw, "int", is_ok)
            loss = 0 if tw._sent_int == 0 else int((1 - tw._recv_int / tw._sent_int) * 100)
            tw._int_stats.setText("↑%d  ↓%d  loss:%d%%" % (tw._sent_int, tw._recv_int, loss))
            if continuous and not self._achv_counters.get("ping_marathon_done") \
                    and time.time() - ping_started_at >= 6 * 3600:
                self._achv_track("ping_marathon_done", amount=True)
        def update_ext_stats(line, tw=tab_w):
            tw._out_ext.append(line)
            line_up = line.upper()
            is_ok   = "TTL=" in line_up
            is_fail = "ПРЕВЫШЕН" in line_up or "REQUEST" in line_up or "НЕДОСТУПЕН" in line_up
            if is_ok:
                tw._sent_ext += 1; tw._recv_ext += 1
            elif is_fail:
                tw._sent_ext += 1
            if is_ok or is_fail:
                self._ping_tab_state(tw, "ext", is_ok)
            loss = 0 if tw._sent_ext == 0 else int((1 - tw._recv_ext / tw._sent_ext) * 100)
            tw._ext_stats.setText("↑%d  ↓%d  loss:%d%%" % (tw._sent_ext, tw._recv_ext, loss))
        worker.line_int.connect(update_int_stats)
        worker.line_ext.connect(update_ext_stats)
        worker.done.connect(lambda int_ok, ext_ok, tw=tab_w: self._on_ping_done(tw, int_ok, ext_ok))
        tab_w._stop_btn.setEnabled(True)
        try: tab_w._stop_btn.clicked.disconnect()
        except Exception: pass
        tab_w._stop_btn.clicked.connect(lambda _=False, tw=tab_w: self._stop_ping_tab(tw))
        self._ping_sessions[tab_w] = {'worker': worker, 'thread': thread, 'num': num}
        thread.start()

    def _stop_ping_tab(self, tab):
        """tab — вкладка (виджет) или её номер. Сессии привязаны к вкладке, а не к номеру:
        номера меняются, когда вкладки закрывают или перетаскивают."""
        tab_w = self.ping_tabs.widget(tab) if isinstance(tab, int) else tab
        if tab_w is None:
            return
        s = self._ping_sessions.get(tab_w)
        if not s: return
        if s.get('worker'): s['worker'].stop()
        sent = tab_w._sent_int; recv = tab_w._recv_int
        lost = sent - recv; loss = 0 if sent == 0 else int((1 - recv / sent) * 100)
        tab_w._out_int.append("")
        tab_w._out_int.append("─── Статистика Ping ───")
        tab_w._out_int.append("Пакетов: отправлено = %d, получено = %d, потеряно = %d (%d%% потерь)" % (sent, recv, lost, loss))
        tab_w._out_int.verticalScrollBar().setValue(tab_w._out_int.verticalScrollBar().maximum())
        if tab_w._out_ext:
            se = tab_w._sent_ext; re_ = tab_w._recv_ext
            le = se - re_; lse = 0 if se == 0 else int((1 - re_ / se) * 100)
            tab_w._out_ext.append("")
            tab_w._out_ext.append("─── Статистика Ping ───")
            tab_w._out_ext.append("Пакетов: отправлено = %d, получено = %d, потеряно = %d (%d%%" " потерь)" % (se, re_, le, lse))
            tab_w._out_ext.verticalScrollBar().setValue(tab_w._out_ext.verticalScrollBar().maximum())

    def _close_ping_tab(self, idx):
        tab_w = self.ping_tabs.widget(idx)
        self._stop_ping_tab(tab_w)
        s = self._ping_sessions.pop(tab_w, None)
        if s and s.get('worker'):
            worker = s['worker']
            thread = s.get('thread')
            try: worker.line_int.disconnect()
            except Exception: pass
            try: worker.line_ext.disconnect()
            except Exception: pass
            try: worker.done.disconnect()
            except Exception: pass
            worker.stop()
            if thread and thread.isRunning():
                if not thread.wait(3000):
                    thread.terminate(); thread.wait(1000)
        i = self.ping_tabs.indexOf(tab_w)
        if i >= 0:
            self.ping_tabs.removeTab(i)
        if tab_w is not None:
            tab_w.deleteLater()
        if self.ping_tabs.count() == 0:
            self.ping_tabs.hide(); self._ping_hint.show()

    def _on_ping_done(self, tab_w, int_ok, ext_ok):
        try:
            if tab_w is None or self.ping_tabs.indexOf(tab_w) < 0:
                return                                  # вкладку уже закрыли
        except RuntimeError:
            return
        s = self._ping_sessions.get(tab_w, {})
        num = s.get('num', ''); worker = s.get('worker')
        ok_c = "#22c55e"; fail_c = "#ef4444"
        tab_w._stop_btn.setEnabled(False)
        tab_w._status_int.setText("%s  %s — %s" % ("✅" if int_ok else "❌", num, "Доступен" if int_ok else "Недоступен"))
        tab_w._status_int.setStyleSheet("font-size:12px;font-weight:700;color:%s;" % (ok_c if int_ok else fail_c))
        if worker and worker.single_host:
            tab_w._status_ext.setText("")
        else:
            ext_ip = worker.external_ip if worker else None
            if ext_ip:
                tab_w._status_ext.setText("%s  %s — %s" % ("✅" if ext_ok else "❌", ext_ip, "Доступен" if ext_ok else "Недоступен"))
                tab_w._status_ext.setStyleSheet("font-size:12px;font-weight:700;color:%s;" % (ok_c if ext_ok else fail_c))
            else:
                tab_w._status_ext.setText("⚠️ Внешний IP не найден")
                tab_w._status_ext.setStyleSheet("font-size:12px;color:#f59e0b;")
        # итог — в кружок (подпись вкладки остаётся прежней)
        tab_w._st_int = bool(int_ok)
        if not getattr(tab_w, "_single", False):
            tab_w._st_ext = bool(ext_ok) if (worker and worker.external_ip) else None
        self._ping_tab_icon(tab_w)

    # ── кружок состояния на вкладке пинга ─────────────────────────────
    def _ping_tab_state(self, tab_w, which, ok):
        cnt = "_pet_fail_" + which
        n = 0 if ok else getattr(tab_w, cnt, 0) + 1
        setattr(tab_w, cnt, n)
        if n == 8:                                   # ~8 секунд без ответа — мышка поднимает тревогу
            _pet_notify_ping(getattr(tab_w, "_ping_label", "") or "магазина")
        attr = "_st_int" if which == "int" else "_st_ext"
        if getattr(tab_w, attr, None) != ok:
            setattr(tab_w, attr, ok)
            self._ping_tab_icon(tab_w)

    def _ping_tab_icon(self, tab_w):
        """Кружок: пинг магазина — левая половина внутренний адрес, правая внешний;
        пинг по IP — целый кружок. Зелёный — отвечает, красный — нет, серый — ещё нет данных."""
        i = self.ping_tabs.indexOf(tab_w)
        if i < 0:
            return
        col = lambda st: QColor("#22c55e" if st else "#ef4444") if st is not None else QColor("#64748b")
        # рисуем вдвое крупнее (иконка 14×18 → 28×36), кружок — ниже центра на 2 px (4 px в 2×),
        # чтобы стоял на одном уровне с крестиком закрытия вкладки
        pm = QPixmap(28, 36); pm.fill(Qt.transparent)
        p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing, True); p.setPen(Qt.NoPen)
        r = QRectF(3, 11, 22, 22)
        if getattr(tab_w, "_single", False):
            p.setBrush(col(tab_w._st_int)); p.drawEllipse(r)
        else:
            p.setBrush(col(tab_w._st_int)); p.drawPie(r, 90 * 16, 180 * 16)      # левая половина
            p.setBrush(col(tab_w._st_ext)); p.drawPie(r, -90 * 16, 180 * 16)     # правая половина
        p.end()
        self.ping_tabs.setTabIcon(i, QIcon(pm))
        self.ping_tabs.setTabToolTip(i, self._ping_tab_tip(tab_w))
        self.ping_tabs.setTabText(i, getattr(tab_w, "_ping_label", self.ping_tabs.tabText(i)))

    @staticmethod
    def _ping_tab_tip(tab_w):
        word = lambda st: "ждём ответа" if st is None else ("отвечает" if st else "не отвечает")
        if getattr(tab_w, "_single", False):
            return "%s — %s" % (getattr(tab_w, "_ping_label", ""), word(tab_w._st_int))
        return "Внутренний: %s\nВнешний: %s" % (word(tab_w._st_int), word(tab_w._st_ext))

    # ── Сканер ────────────────────────────────────────────────────────
    def _auto_range(self, ip):
        last = int(ip.split(".")[-1])
        if last >= 128:
            self.scan_start.setText(str(last)); self.scan_end.setText("254")
        else:
            self.scan_start.setText("1"); self.scan_end.setText("127")

    def _make_scan_table(self):
        """Создаёт новый QTreeWidget для результатов скана одного магазина."""
        t = QTreeWidget()
        t.setColumnCount(6)
        t.setHeaderLabels(["Статус", "Имя устройства", "IP", "MAC", "Web", "Подключение"])
        t.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        t.header().setSectionResizeMode(1, QHeaderView.Stretch)
        t.header().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        t.header().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        t.header().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        t.header().setSectionResizeMode(5, QHeaderView.Fixed)
        t.header().resizeSection(5, 84)
        t.setRootIsDecorated(False)
        t.setAlternatingRowColors(True)
        # Высота строки — правилом стиля: тема задаёт строкам отступы, и на Windows высота
        # считалась из шрифта — кнопки подключения не помещались. Правило стиля важнее расчёта.
        t.setUniformRowHeights(True)
        t.setStyleSheet("QTreeWidget::item{height:30px;padding:0 4px;}")
        t.setSortingEnabled(True)
        t.header().setSortIndicatorShown(True)
        t.header().setSectionsClickable(True)
        t.itemDoubleClicked.connect(self._on_scan_dblclick)
        t.itemClicked.connect(self._on_scan_click)
        t.setContextMenuPolicy(Qt.CustomContextMenu)
        t.customContextMenuRequested.connect(self._scan_ctx)
        return t

    def _get_or_create_scan_tab(self, num, clear=True):
        """Возвращает QTreeWidget для магазина num.\n        Если вкладки нет — создаёт её. Если clear=True — очищает существующую."""
        if num in self._scan_tables:
            t = self._scan_tables[num]
            if clear:
                t.clear()
            # Переключаемся на эту вкладку
            for i in range(self.scan_tabs.count()):
                if self.scan_tabs.tabText(i).strip("⏳✅❌ ").startswith(num):
                    self.scan_tabs.setCurrentIndex(i)
                    break
            return t
        t = self._make_scan_table()
        idx = self.scan_tabs.addTab(t, "⏳ %s" % num)
        self._scan_hint.hide(); self.scan_tabs.show()
        self.scan_tabs.setCurrentIndex(idx)
        self._scan_tables[num] = t
        return t

    def _close_scan_tab(self, idx):
        w = self.scan_tabs.widget(idx)
        to_del = [k for k, v in self._scan_tables.items() if v is w]
        for k in to_del:
            del self._scan_tables[k]
        self.scan_tabs.removeTab(idx)
        if self.scan_tabs.count() == 0:
            self.scan_tabs.hide(); self._scan_hint.show()

    def _set_scan_tab_status(self, num, status):
        """Меняет иконку/текст вкладки: ⏳ scanning / ✅ done / ❌ error."""
        icons = {'scanning': '⏳', 'done': '✅', 'error': '❌'}
        icon = icons.get(status, '🔭')
        for i in range(self.scan_tabs.count()):
            text = self.scan_tabs.tabText(i)
            bare = text.strip()
            for ic in icons.values():
                bare = bare.replace(ic, '').strip()
            if bare == num:
                self.scan_tabs.setTabText(i, "%s %s" % (icon, num))
                break

    def do_multi_scan(self, nums):
        """Последовательно сканирует несколько магазинов в отдельных вкладках."""
        if not hasattr(self, '_multi_scan_queue'):
            self._multi_scan_queue = []
        # Останавливаем текущий скан
        if self.scan_worker:
            self.scan_worker.stop()
        self._multi_scan_queue = list(nums)
        self._multi_scan_total = len(nums)
        self._multi_scan_idx   = 0
        self._scan_found = 0
        self.scan_count_lbl.setText("")
        self.scan_status.setText("Мультискан: 0 / %d магазинов" % self._multi_scan_total)
        self._multi_scan_next()

    def _multi_scan_next(self):
        if not self._multi_scan_queue:
            self.scan_status.setText("✅ Мультискан завершён (%d магазинов)" % self._multi_scan_total)
            self.scan_btn.setEnabled(True)
            self.scan_stop_btn.setEnabled(False)
            return
        num = self._multi_scan_queue.pop(0)
        self._multi_scan_idx += 1
        self.scan_status.setText(
            "Сканирую магазин %s… (%d / %d)" % (num, self._multi_scan_idx, self._multi_scan_total)
        )
        try:
            ip = socket.gethostbyname("rt" + num)
            self._auto_range(ip)
        except Exception:
            pass
        try:
            start = max(1, int(self.scan_start.text()))
            end   = min(254, int(self.scan_end.text()))
        except ValueError:
            start, end = 1, 254

        self._get_or_create_scan_tab(num, clear=True)
        self._current_scan_num = num

        self.scan_btn.setEnabled(False)
        self.scan_stop_btn.setEnabled(True)
        self.scan_worker = ScanWorker("rt" + num, start, end)
        self.scan_worker.mac.connect(lambda ip, mac, n=num: self._on_host_mac(ip, mac, n))
        self.scan_worker.found.connect(lambda ip, name, web, wt, ssh, n=num:
            self._on_host_found(ip, name, web, wt, ssh, n))
        self.scan_worker.status.connect(
            lambda s, n=num, i=self._multi_scan_idx:
            self.scan_status.setText("Магазин %s (%d/%d): %s" % (n, i, self._multi_scan_total, s))
        )
        self.scan_worker.done.connect(self._on_multi_scan_step_done)
        self.scan_thread = ScanThread(self.scan_worker)
        self.scan_thread.start()

    def _on_multi_scan_step_done(self):
        num = getattr(self, '_current_scan_num', '')
        if num:
            self._set_scan_tab_status(num, 'done')
        self._multi_scan_next()

    def do_scan(self, shop_num=None):
        parts = self.shop_input.text().split()
        num = shop_num or (parts[0] if parts else "")        # поле может быть пустым
        if not num:
            self.show_error("Введи номер магазина, чтобы начать сканирование")
            self.shop_input.setFocus()
            return
        self._achv_track("scans")
        try:
            ip = socket.gethostbyname("rt" + num); self._auto_range(ip)
        except Exception: pass
        try:
            start = max(1, int(self.scan_start.text()))
            end   = min(254, int(self.scan_end.text()))
        except ValueError:
            start, end = 1, 254
        self._get_or_create_scan_tab(num, clear=True)
        self._scan_found = 0; self.scan_count_lbl.setText("")
        self.scan_btn.setEnabled(False); self.scan_stop_btn.setEnabled(True)
        self._current_scan_num = num
        self.scan_worker = ScanWorker("rt" + num, start, end)
        self.scan_worker.mac.connect(lambda ip, mac, n=num: self._on_host_mac(ip, mac, n))
        self.scan_worker.found.connect(lambda ip, name, web, wt, ssh, n=num:
            self._on_host_found(ip, name, web, wt, ssh, n))
        self.scan_worker.status.connect(self.scan_status.setText)
        self.scan_worker.done.connect(self._on_scan_done)
        self.scan_thread = ScanThread(self.scan_worker)
        self.scan_thread.start()

    def _on_host_found(self, ip, name, web, web_title, ssh_open, num=None):
        self._scan_found += 1
        self.scan_count_lbl.setText("Найдено: %d" % self._scan_found)
        # Берём таблицу нужного магазина
        tbl = self._scan_tables.get(num or getattr(self, '_current_scan_num', None))
        if tbl is None:
            return
        item = _IpSortItem()
        item.setData(0, Qt.UserRole, web)
        item.setText(0, "🟢 Online"); item.setForeground(0, QColor("#22c55e"))
        display_name = name or web_title or ip
        item.setText(1, display_name)
        if name:        item.setForeground(1, QColor("#f1f5f9"))
        elif web_title: item.setForeground(1, QColor("#a78bfa"))
        else:           item.setForeground(1, QColor("#475569"))
        item.setText(2, ip); item.setForeground(2, QColor("#94a3b8"))
        item.setText(3, "—"); item.setForeground(3, QColor("#475569"))      # MAC — придёт отдельно
        if web:
            item.setText(4, web_title); item.setForeground(4, QColor("#3b82f6"))
            f = item.font(4); f.setUnderline(True); item.setFont(4, f)
        else:
            item.setText(4, "—"); item.setForeground(4, QColor("#475569"))
        tbl.addTopLevelItem(item)
        if web or ssh_open:
            btn_w = QWidget()
            btn_w.setStyleSheet("background:transparent;")
            btn_l = QHBoxLayout(btn_w)
            btn_l.setContentsMargins(2, 0, 2, 0); btn_l.setSpacing(4)
            btn_l.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)                 # по центру строки
            if web:
                wb = QPushButton("🌐"); wb.setFixedSize(24, 20)
                wb.setToolTip("Открыть: " + web)
                wb.setStyleSheet(
                    "QPushButton{background:#1d4ed8;border:none;border-radius:4px;"
                    "color:#fff;font-size:11px;padding:0;}"
                    "QPushButton:hover{background:#2563eb;}"
                )
                wb.setCursor(QCursor(Qt.PointingHandCursor))
                wb.clicked.connect(lambda _, u=web: QDesktopServices.openUrl(QUrl(u)))
                btn_l.addWidget(wb)
            if ssh_open:
                sb = QPushButton("🔒"); sb.setFixedSize(24, 20)
                sb.setToolTip("SSH: " + ip)
                sb.setStyleSheet(
                    "QPushButton{background:#065f46;border:1px solid #22c55e;"
                    "border-radius:4px;color:#86efac;font-size:11px;padding:0;}"
                    "QPushButton:hover{background:#047857;}"
                )
                sb.setCursor(QCursor(Qt.PointingHandCursor))
                sb.clicked.connect(lambda _, _ip=ip: self._open_ssh(_ip))
                btn_l.addWidget(sb)
            btn_l.addStretch()
            tbl.setItemWidget(item, 5, btn_w)
        tbl.scrollToItem(item)
        # Обновляем счётчик в заголовке вкладки
        self._set_scan_tab_status(num or getattr(self, '_current_scan_num', ''), 'scanning')

    def _on_host_mac(self, ip, mac, num=None):
        tbl = self._scan_tables.get(num or getattr(self, '_current_scan_num', None))
        if tbl is None:
            return
        for i in range(tbl.topLevelItemCount()):
            it = tbl.topLevelItem(i)
            if it.text(2) == ip:
                it.setText(3, mac); it.setForeground(3, QColor("#cbd5e1"))
                it.setToolTip(3, "MAC-адрес (скопировать — правой кнопкой)")
                break

    def _on_scan_dblclick(self, item, col):
        url = item.data(0, Qt.UserRole)
        if url: QDesktopServices.openUrl(QUrl(url))

    def _on_scan_click(self, item, col):
        if not (QApplication.keyboardModifiers() & Qt.ControlModifier): return
        ip = item.text(2)
        if not ip: return
        self._open_device_ping(ip)

    def _scan_ctx(self, pos):
        # Определяем из какой таблицы пришёл клик
        tbl = self.scan_tabs.currentWidget()
        if tbl is None: return
        item = tbl.itemAt(pos)
        if not item: return
        menu = QMenu(self)
        url = item.data(0, Qt.UserRole); ip = item.text(2)
        if url:
            a = QAction("🌐 Открыть " + url, self)
            a.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(url))); menu.addAction(a)
            a2 = QAction("📋 Копировать ссылку", self)
            a2.triggered.connect(lambda: QApplication.clipboard().setText(url)); menu.addAction(a2)
            menu.addSeparator()
        a3 = QAction("📋 Копировать IP", self)
        a3.triggered.connect(lambda: QApplication.clipboard().setText(ip)); menu.addAction(a3)
        a4 = QAction("📋 Копировать имя", self)
        a4.triggered.connect(lambda: QApplication.clipboard().setText(item.text(1))); menu.addAction(a4)
        mac = item.text(3)
        if mac and mac != "—":
            a5 = QAction("📋 Копировать MAC", self)
            a5.triggered.connect(lambda: QApplication.clipboard().setText(mac)); menu.addAction(a5)
        menu.exec_(QCursor.pos())

    def _on_scan_done(self):
        _raw = self.shop_input.text().strip().split()
        num = getattr(self, '_current_scan_num', _raw[0] if _raw else "")
        self._set_scan_tab_status(num, 'done')
        # Если идёт мультискан — не трогаем кнопки, _multi_scan_next сам разберётся
        if getattr(self, '_multi_scan_queue', None):
            return
        self.scan_btn.setEnabled(True); self.scan_stop_btn.setEnabled(False)
        self.scan_btn.setText("🔭  Сканировать сеть магазина " + num)
        count = self._scan_tables.get(num, None)
        found = count.topLevelItemCount() if count else self._scan_found
        self.scan_status.setText("✅ Магазин %s — найдено %d %s" % (num, found, ru_plural(found, "устройство", "устройства", "устройств")))

    def stop_scan(self):
        if self.scan_worker:
            self.scan_worker.stop()
        # Останавливаем и мультискан если идёт
        self._multi_scan_queue = []
        self.scan_stop_btn.setEnabled(False)
        self.scan_btn.setEnabled(True)
        num = getattr(self, '_current_scan_num', '')
        if num:
            self._set_scan_tab_status(num, 'error')
        self.scan_status.setText("⏹ Сканирование остановлено")



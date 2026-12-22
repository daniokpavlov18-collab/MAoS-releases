# -*- coding: utf-8 -*-
# MAoS · модуль «mw_achv_admin» — главное окно: достижения и админка.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwAchvAdmin:
    """Часть MainWindow (достижения и админка). Методы работают как методы главного окна."""


    # ── Вкладка Достижения ────────────────────────────────────────────
    def _build_achievements_content(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 10, 0, 0); lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.addWidget(lbl("🏆  ДОСТИЖЕНИЯ", "color:#64748b;font-size:11px;font-weight:700;letter-spacing:2px;background:transparent;border:none;"))
        hdr.addStretch()
        lay.addLayout(hdr)

        nav_row = QHBoxLayout(); nav_row.setSpacing(6)
        self._achv_nav_mine_btn = QPushButton("🎖️  Мои")
        self._achv_nav_board_btn = QPushButton("📊  Рейтинг")
        for b in (self._achv_nav_mine_btn, self._achv_nav_board_btn):
            b.setFixedHeight(30); b.setCheckable(True)
            b.setStyleSheet(
                "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
                "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
                "QPushButton:hover{background:#2d3748;color:#fff;}"
                "QPushButton:checked{background:#78350f;border:1px solid #fbbf24;color:#fde68a;}"
            )
        self._achv_nav_mine_btn.setChecked(True)
        self._achv_nav_mine_btn.clicked.connect(lambda: self._achv_set_page(0))
        self._achv_nav_board_btn.clicked.connect(lambda: self._achv_set_page(1))
        nav_row.addWidget(self._achv_nav_mine_btn)
        nav_row.addWidget(self._achv_nav_board_btn)
        nav_row.addStretch()
        lay.addLayout(nav_row)

        self._achv_page_stack = QStackedWidget()
        self._achv_page_stack.addWidget(self._achv_build_mine_page())
        self._achv_page_stack.addWidget(self._achv_build_board_page())
        lay.addWidget(self._achv_page_stack, 1)

        return w

    def _achv_set_page(self, idx):
        self._achv_page_stack.setCurrentIndex(idx)
        self._achv_nav_mine_btn.setChecked(idx == 0)
        self._achv_nav_board_btn.setChecked(idx == 1)
        if idx == 1:
            self._achv_refresh_board()

    def _achv_build_mine_page(self):
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea{background:transparent;}"
            "QScrollBar:vertical{background:transparent;width:8px;margin:0;}"
            "QScrollBar::handle:vertical{background:#2d3748;border-radius:4px;min-height:24px;}"
            "QScrollBar::handle:vertical:hover{background:#3b82f6;}"
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}"
            "QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;}"
        )
        scroll.viewport().setStyleSheet("background:transparent;")
        inner = QWidget(); inner.setStyleSheet("background:transparent;")
        self._achv_mine_list_lay = QVBoxLayout(inner)
        self._achv_mine_list_lay.setContentsMargins(4, 4, 8, 4); self._achv_mine_list_lay.setSpacing(8)
        scroll.setWidget(inner)
        self._achv_render_mine_list()
        return scroll

    def _achv_render_mine_list(self):
        """Перестраивает список достижений с нуля — вызывается и при
        первой постройке панели, и каждый раз перед её показом, иначе
        свежие разблокировки видны только после перезапуска МАоС."""
        lst = self._achv_mine_list_lay
        while lst.count():
            it = lst.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        self._achv_pct_labels = {}
        self._achv_pct_rows = {}
        sorted_achievements = sorted(
            ACHIEVEMENTS, key=lambda a: a["id"] not in self._achv_my_unlocked
        )
        for achv in sorted_achievements:
            unlocked = achv["id"] in self._achv_my_unlocked
            base_bg      = "#1e2130" if unlocked else "#161b27"
            border_color = "#fbbf24" if unlocked else "#2d3748"
            fill_color   = self._lighten_hex(base_bg, 0.10)
            row = AchvRowWidget(base_bg, fill_color, border_color)
            row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            self._achv_pct_rows[achv["id"]] = row
            rl = QHBoxLayout(row); rl.setContentsMargins(14, 10, 18, 10); rl.setSpacing(14)

            icon_lbl = lbl(achv["icon"] if unlocked else "🔒", "font-size:24px;background:transparent;border:none;")
            icon_lbl.setFixedWidth(32)
            icon_lbl.setAlignment(Qt.AlignCenter)
            rl.addWidget(icon_lbl)

            text_lay = QVBoxLayout(); text_lay.setSpacing(2)
            title_color = "#fde68a" if unlocked else "#94a3b8"
            title_lbl = lbl(achv["title"], "color:%s;font-size:13px;font-weight:700;"
                                           "background:transparent;border:none;" % title_color)
            title_lbl.setWordWrap(True)
            text_lay.addWidget(title_lbl)
            desc_lbl = lbl(achv["desc"], "color:#64748b;font-size:11px;background:transparent;border:none;")
            desc_lbl.setWordWrap(True)
            text_lay.addWidget(desc_lbl)
            pct_lbl = lbl("…", "color:#475569;font-size:10px;background:transparent;border:none;")
            text_lay.addWidget(pct_lbl)
            self._achv_pct_labels[achv["id"]] = pct_lbl
            rl.addLayout(text_lay, 1)

            status_lbl = lbl("✓" if unlocked else "🔒",
                              "color:%s;font-size:16px;font-weight:600;background:transparent;border:none;"
                              % ("#4ade80" if unlocked else "#475569"))
            status_lbl.setFixedWidth(24)
            status_lbl.setAlignment(Qt.AlignCenter)
            rl.addWidget(status_lbl)

            lst.addWidget(row)

        lst.addStretch()

        # Проценты — фоном, чтобы список показался мгновенно, не дожидаясь шары
        worker = AchvMineStatsWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._achv_apply_pct)
        thread.finished.connect(thread.deleteLater)
        self._achv_mine_stats_thread = thread
        thread.start()

    @staticmethod
    def _lighten_hex(hex_color, factor):
        """Осветляет цвет смешиванием с белым на factor (0..1) — используется
        для цвета заливки достижения, чуть светлее базового фона карточки."""
        c = QColor(hex_color)
        r = int(c.red()   + (255 - c.red())   * factor)
        g = int(c.green() + (255 - c.green()) * factor)
        b = int(c.blue()  + (255 - c.blue())  * factor)
        return QColor(r, g, b).name()

    def _achv_apply_pct(self, board, team_size):
        counts = {}
        for user, unlocked in board.items():
            for achv_id in unlocked:
                counts[achv_id] = counts.get(achv_id, 0) + 1
        for achv_id, lbl_widget in self._achv_pct_labels.items():
            try:
                pct = min(100, round(counts.get(achv_id, 0) * 100 / team_size))
                lbl_widget.setText("Есть у %d%% пользователей (%d из %d)" % (pct, counts.get(achv_id, 0), team_size))
                row = self._achv_pct_rows.get(achv_id)
                if row:
                    row.set_frac(pct / 100.0)
            except RuntimeError:
                pass   # виджет уже мог быть удалён, если панель успели перестроить/закрыть

    def _achv_build_board_page(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 6, 0, 0); lay.setSpacing(8)
        top_row = QHBoxLayout()
        top_row.addWidget(lbl("Последние полученные достижения — все пользователи.", "color:#475569;font-size:11px;"))
        top_row.addStretch()
        refresh_btn = QPushButton("🔄  Обновить")
        refresh_btn.setFixedHeight(30)
        refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        refresh_btn.clicked.connect(self._achv_refresh_board)
        top_row.addWidget(refresh_btn)
        lay.addLayout(top_row)

        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet(
            "QScrollArea{background:transparent;}"
            "QScrollBar:vertical{background:transparent;width:8px;margin:0;}"
            "QScrollBar::handle:vertical{background:#2d3748;border-radius:4px;min-height:24px;}"
            "QScrollBar::handle:vertical:hover{background:#3b82f6;}"
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}"
            "QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;}"
        )
        scroll.viewport().setStyleSheet("background:transparent;")
        inner = QWidget(); inner.setStyleSheet("background:transparent;")
        self._achv_board_list_lay = QVBoxLayout(inner)
        self._achv_board_list_lay.setContentsMargins(4, 4, 8, 4); self._achv_board_list_lay.setSpacing(8)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        self._achv_refresh_board()
        return w

    def _achv_refresh_board(self):
        worker = AchvLeaderboardWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._achv_render_board)
        thread.finished.connect(thread.deleteLater)
        self._achv_board_thread = thread
        thread.start()

    def _achv_render_board(self, board):
        by_id = {a["id"]: a for a in ACHIEVEMENTS}

        # Разворачиваем {user: {achv_id: дата}} в плоскую ленту событий,
        # сортированную от самых свежих.
        events = []
        for user, unlocked in board.items():
            for achv_id, when in unlocked.items():
                achv = by_id.get(achv_id)
                if achv:
                    events.append((when, user, achv))
        events.sort(key=lambda x: x[0], reverse=True)

        lst = self._achv_board_list_lay
        while lst.count():
            it = lst.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

        if not events:
            lst.addWidget(lbl("Пока никто ничего не получил.", "color:#475569;font-size:11px;"))
            lst.addStretch()
            return

        for when, user, achv in events:
            row = QWidget()
            row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            row.setStyleSheet("QWidget{background:#1e2130;border:1px solid #fbbf24;border-radius:8px;}")
            rl = QHBoxLayout(row); rl.setContentsMargins(14, 10, 14, 10); rl.setSpacing(14)

            icon_lbl = lbl(achv["icon"], "font-size:24px;background:transparent;border:none;")
            icon_lbl.setFixedWidth(32)
            icon_lbl.setAlignment(Qt.AlignCenter)
            rl.addWidget(icon_lbl)

            text_lay = QVBoxLayout(); text_lay.setSpacing(2)
            title_lbl = lbl(achv["title"], "color:#fde68a;font-size:13px;font-weight:700;"
                                           "background:transparent;border:none;")
            title_lbl.setWordWrap(True)
            text_lay.addWidget(title_lbl)
            desc_lbl = lbl(achv["desc"], "color:#64748b;font-size:11px;background:transparent;border:none;")
            desc_lbl.setWordWrap(True)
            text_lay.addWidget(desc_lbl)
            who_lbl = lbl("👤 %s  ·  %s" % (user, (when or "")[:16].replace("T", " ")),
                          "color:#93c5fd;font-size:10px;font-weight:600;background:transparent;border:none;")
            text_lay.addWidget(who_lbl)
            rl.addLayout(text_lay, 1)

            lst.addWidget(row)

        lst.addStretch()

    # ── Вкладка Админка (только SQL_SOLUTIONS_ADMIN) ────────────────────
    def _presence_beat(self):
        worker = PresenceBeatWorker(self._presence_started)
        thread = _SimpleWorkerThread(worker)
        thread.finished.connect(thread.deleteLater)
        self._presence_thread = thread
        thread.start()

    def _admin_sync_logs(self):
        worker = AdminLogSyncWorker()
        thread = _SimpleWorkerThread(worker)
        thread.finished.connect(thread.deleteLater)
        self._admin_sync_thread = thread
        thread.start()

    # ── Достижения ────────────────────────────────────────────────────
    def _achv_init_launch_time(self):
        hour = datetime.now().hour
        changed = False
        if hour >= 0 and hour < 5 and not self._achv_counters.get("launched_after_midnight"):
            self._achv_counters["launched_after_midnight"] = True
            changed = True
        if hour < 10 and not self._achv_counters.get("launched_before_10am"):
            self._achv_counters["launched_before_10am"] = True
            changed = True
        if datetime.now().weekday() >= 5 and not self._achv_counters.get("launched_on_weekend"):
            self._achv_counters["launched_on_weekend"] = True
            changed = True
        if changed:
            _achv_save_local(self._achv_counters, self._achv_my_unlocked)
        self._achv_check_and_unlock()

    def _achv_track(self, key, amount=1):
        """Увеличивает локальный счётчик и проверяет, не разблокировалось
        ли что-то новое. Вызывать из мест, где реально что-то произошло —
        пинг запущен, карточка открыта, отбивкой поделились и т.д."""
        self._achv_counters[key] = self._achv_counters.get(key, 0) + amount
        _achv_save_local(self._achv_counters, self._achv_my_unlocked)
        self._achv_check_and_unlock()
        if not key.startswith("pet_"):
            _pet_notify_work(key, amount)      # мышка радуется работе

    def _achv_set_max(self, key, value):
        """Для «рекордов» (лучший этап, число перерождений, побед): счётчик —
        максимум из сохранённого и текущего. Файл пишется, только если выросло."""
        try:
            value = int(value)
        except Exception:
            return
        if value <= self._achv_counters.get(key, 0):
            return
        self._achv_counters[key] = value
        _achv_save_local(self._achv_counters, self._achv_my_unlocked)
        self._achv_check_and_unlock()

    def _achv_builtin_shortcut(self, name):
        """«Инвокер» — прожать все встроенные быстрые клавиши МАоС
        (Ctrl+E/R/T/G/S + Enter — те, что показаны в «БЫСТРЫЕ КЛАВИШИ» на
        карточке; не пользовательские хоткеи со вкладки «Хоткеи») в
        пределах 1 секунды."""
        if not hasattr(self, "_achv_builtin_times"):
            self._achv_builtin_times = {}
        self._achv_builtin_times[name] = time.time()
        required = ("ctrl_e", "ctrl_r", "ctrl_t", "ctrl_g", "ctrl_s", "enter")
        if all(k in self._achv_builtin_times for k in required):
            times = [self._achv_builtin_times[k] for k in required]
            if max(times) - min(times) <= 1.0:
                self._achv_track("invoker_combo")

    def _achv_check_and_unlock(self):
        import getpass
        # считаем только существующие достижения: удалённые (например, старый
        # «Итальянский мрамор») могли остаться в сохранённом списке
        valid = {a["id"] for a in ACHIEVEMENTS}
        self._achv_counters["_unlocked_count"] = len(self._achv_my_unlocked & valid)
        for achv in ACHIEVEMENTS:
            if achv["id"] in self._achv_my_unlocked:
                continue
            try:
                unlocked_now = achv["check"](self._achv_counters)
            except Exception:
                unlocked_now = False
            if unlocked_now:
                self._achv_my_unlocked.add(achv["id"])
                _achv_save_local(self._achv_counters, self._achv_my_unlocked)
                toast = AchvToast(self, achv["icon"], achv["title"], achv["desc"])
                toast.show_in_corner()
                worker = AchvSaveWorker(getpass.getuser(), achv["id"])
                thread = _SimpleWorkerThread(worker)
                thread.finished.connect(thread.deleteLater)
                self._achv_save_thread = thread
                thread.start()

    def _tab_admin(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 10, 0, 0); lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.addWidget(lbl("🛡️  АДМИНКА", "color:#f87171;font-size:11px;font-weight:700;letter-spacing:2px;"))
        hdr.addWidget(lbl("— видно только тебе и модераторам", "color:#475569;font-size:11px;"))
        hdr.addStretch()
        lay.addLayout(hdr)

        nav_row = QHBoxLayout(); nav_row.setSpacing(6)
        self._adm_nav_stats_btn = QPushButton("📊  Статистика")
        self._adm_nav_otb_btn   = QPushButton("📋  Общие отбивки")
        self._adm_nav_logs_btn  = QPushButton("🧾  Логи пользователей")
        self._adm_nav_mods_btn  = QPushButton("👥  Модераторы")
        self._adm_nav_crash_btn = QPushButton("💥  Вылеты")
        self._adm_nav_flags_btn = QPushButton("🛑  Выключатели")
        for b in (self._adm_nav_stats_btn, self._adm_nav_otb_btn, self._adm_nav_logs_btn, self._adm_nav_mods_btn,
                  self._adm_nav_crash_btn, self._adm_nav_flags_btn):
            b.setFixedHeight(30); b.setCheckable(True)
            b.setStyleSheet(
                "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
                "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
                "QPushButton:hover{background:#2d3748;color:#fff;}"
                "QPushButton:checked{background:#7f1d1d;border:1px solid #ef4444;color:#fca5a5;}"
            )
        self._adm_nav_stats_btn.setChecked(True)
        self._adm_nav_stats_btn.clicked.connect(lambda: self._adm_set_page(0))
        self._adm_nav_otb_btn.clicked.connect(lambda: self._adm_set_page(1))
        self._adm_nav_logs_btn.clicked.connect(lambda: self._adm_set_page(2))
        self._adm_nav_mods_btn.clicked.connect(lambda: self._adm_set_page(3))
        self._adm_nav_crash_btn.clicked.connect(lambda: self._adm_set_page(4))
        self._adm_nav_flags_btn.clicked.connect(lambda: self._adm_set_page(5))
        nav_row.addWidget(self._adm_nav_stats_btn)
        nav_row.addWidget(self._adm_nav_otb_btn)
        nav_row.addWidget(self._adm_nav_logs_btn)
        nav_row.addWidget(self._adm_nav_mods_btn)
        nav_row.addWidget(self._adm_nav_crash_btn)
        nav_row.addWidget(self._adm_nav_flags_btn)
        nav_row.addStretch()
        lay.addLayout(nav_row)

        self._adm_stack = QStackedWidget()
        self._adm_stack.addWidget(self._adm_build_stats_page())
        self._adm_stack.addWidget(self._adm_build_otb_page())
        self._adm_stack.addWidget(self._adm_build_logs_page())
        self._adm_stack.addWidget(self._adm_build_mods_page())
        self._adm_stack.addWidget(self._adm_build_crash_page())
        self._adm_stack.addWidget(self._adm_build_flags_page())
        lay.addWidget(self._adm_stack, 1)

        return w

    def _adm_set_page(self, idx):
        self._adm_stack.setCurrentIndex(idx)
        self._adm_nav_stats_btn.setChecked(idx == 0)
        self._adm_nav_otb_btn.setChecked(idx == 1)
        self._adm_nav_logs_btn.setChecked(idx == 2)
        self._adm_nav_mods_btn.setChecked(idx == 3)
        self._adm_nav_crash_btn.setChecked(idx == 4)
        self._adm_nav_flags_btn.setChecked(idx == 5)
        if idx == 0:
            self._adm_refresh_stats()
        elif idx == 1:
            self._adm_refresh_otb()
        elif idx == 2:
            self._adm_refresh_log_users()
        elif idx == 3:
            self._adm_refresh_mods()
        elif idx == 4:
            self._adm_refresh_crashes()
        elif idx == 5:
            self._adm_refresh_flags()

    # ── Страница «Статистика» ────────────────────────────────────────
    def _adm_build_stats_page(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 6, 0, 0); lay.setSpacing(10)

        refresh_btn = QPushButton("🔄  Обновить")
        refresh_btn.setFixedHeight(30)
        refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        refresh_btn.clicked.connect(self._adm_refresh_stats)
        top_row = QHBoxLayout(); top_row.addStretch(); top_row.addWidget(refresh_btn)
        lay.addLayout(top_row)

        self._adm_stats_grid = QHBoxLayout(); self._adm_stats_grid.setSpacing(10)
        lay.addLayout(self._adm_stats_grid)

        lay.addWidget(lbl(
            "РАЗМЕР КОМАНДЫ (знаменатель для % «у скольких есть эта ачивка» в Достижениях)",
            "color:#64748b;font-size:10px;font-weight:700;letter-spacing:1px;margin-top:6px;"
        ))
        team_row = QHBoxLayout(); team_row.setSpacing(8)
        self._adm_team_size_spin = QSpinBox()
        self._adm_team_size_spin.setRange(1, 999)
        self._adm_team_size_spin.setValue(24)
        self._adm_team_size_spin.setFixedHeight(30)
        self._adm_team_size_spin.setStyleSheet(
            "QSpinBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "padding:3px 8px;color:#e2e8f0;font-size:12px;}"
        )
        def _load_team_size():
            worker = AchvMineStatsWorker()
            thread = _SimpleWorkerThread(worker)
            worker.result.connect(lambda board, sz: self._adm_team_size_spin.setValue(sz))
            thread.finished.connect(thread.deleteLater)
            self._adm_team_size_load_thread = thread
            thread.start()
        _load_team_size()
        team_row.addWidget(self._adm_team_size_spin)
        team_save_btn = QPushButton("💾  Сохранить")
        team_save_btn.setFixedHeight(30)
        team_save_btn.setStyleSheet(
            "QPushButton{background:#065f46;border:1px solid #22c55e;"
            "color:#86efac;border-radius:6px;font-weight:700;padding:0 14px;}"
            "QPushButton:hover{background:#047857;}"
        )
        def _save_team_size():
            worker = AchvTeamSizeSaveWorker(self._adm_team_size_spin.value())
            thread = _SimpleWorkerThread(worker)
            def _done(ok, err):
                if not ok:
                    QMessageBox.warning(self, "Ошибка", "Не удалось сохранить: %s" % err)
            worker.result.connect(_done)
            thread.finished.connect(thread.deleteLater)
            self._adm_team_size_thread = thread
            thread.start()
        team_save_btn.clicked.connect(_save_team_size)
        team_row.addWidget(team_save_btn)
        team_row.addStretch()
        lay.addLayout(team_row)

        # ── Кто сейчас в МАоС ─────────────────────────────────────────
        lay.addWidget(lbl(
            "СЕЙЧАС В СЕТИ  (обновляется само, раз в 15 секунд)",
            "color:#64748b;font-size:10px;font-weight:700;letter-spacing:1px;margin-top:6px;"
        ))
        self._adm_online_table = QTableWidget()
        t = self._adm_online_table
        t.setColumnCount(5)
        t.setHorizontalHeaderLabels(["Пользователь", "ПК", "Версия", "В сети с", "Последний сигнал"])
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        t.setShowGrid(False)
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3, 4):
            t.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        t.setStyleSheet(
            "QTableWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;}"
            "QTableWidget::item{padding:6px;}"
            "QTableWidget::item:selected{background:#1e3a5f;color:#fff;}"
            "QHeaderView::section{background:#1e2130;color:#94a3b8;font-size:11px;"
            "font-weight:600;padding:6px;border:none;border-bottom:1px solid #2d3748;}"
        )
        t.viewport().setStyleSheet("background:#0f1117;")
        lay.addWidget(t, 1)

        self._adm_presence_timer = QTimer(self)
        self._adm_presence_timer.setInterval(15000)
        self._adm_presence_timer.timeout.connect(self._adm_presence_tick)
        self._adm_presence_timer.start()

        self._adm_refresh_stats()
        return w

    def _adm_presence_tick(self):
        """Живое обновление списка «в сети» — только пока админка на экране."""
        stack = getattr(self, "_adm_stack", None)
        if stack is None or stack.currentIndex() != 0 or not stack.isVisible() or self.isMinimized():
            return
        worker = PresenceLoadWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._adm_render_presence)
        thread.finished.connect(thread.deleteLater)
        self._adm_presence_thread = thread
        thread.start()

    def _adm_render_presence(self, online):
        import getpass
        me = (getpass.getuser().lower(), socket.gethostname().lower())
        t = self._adm_online_table
        try:
            t.setRowCount(len(online))
            t.verticalHeader().setDefaultSectionSize(34)
            today = datetime.now().date()
            for i, d in enumerate(online):
                user = str(d.get("user", "?"))
                host = str(d.get("host", "?"))
                mine = (user.lower(), host.lower()) == me
                try:
                    st = datetime.fromtimestamp(float(d.get("started") or d.get("ts")))
                    started = st.strftime("%H:%M") if st.date() == today else st.strftime("%d.%m %H:%M")
                except Exception:
                    started = "—"
                age = int(d.get("age", 0))
                last = "только что" if age < 20 else "%d с назад" % age
                cells = [("● " + user + ("  (вы)" if mine else "")), host,
                         str(d.get("version", "?")), started, last]
                for c, text in enumerate(cells):
                    item = QTableWidgetItem(text)
                    if c == 0:
                        item.setForeground(QColor("#4ade80"))
                    t.setItem(i, c, item)
        except RuntimeError:
            return
        card = getattr(self, "_adm_online_card", None)
        if card is not None:
            try:
                card._value_lbl.setText(str(len(online)))
            except RuntimeError:
                pass

    def _adm_metric_card(self, label, value):
        card = QWidget()
        card.setStyleSheet("QWidget{background:#1e2130;border-radius:8px;}")
        cl = QVBoxLayout(card); cl.setContentsMargins(14, 10, 14, 10); cl.setSpacing(4)
        cl.addWidget(lbl(label, "color:#64748b;font-size:11px;font-weight:600;background:transparent;border:none;"))
        value_lbl = lbl(str(value), "color:#f1f5f9;font-size:20px;font-weight:700;background:transparent;border:none;")
        cl.addWidget(value_lbl)
        card._value_lbl = value_lbl   # чтобы значение можно было обновлять на месте
        return card

    def _adm_refresh_stats(self):
        worker = AdminStatsWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._adm_on_stats)
        thread.finished.connect(thread.deleteLater)
        self._adm_stats_thread = thread
        thread.start()

    def _adm_on_stats(self, stats):
        while self._adm_stats_grid.count():
            it = self._adm_stats_grid.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._adm_online_card = self._adm_metric_card("Сейчас в сети", stats["active_users"])
        self._adm_stats_grid.addWidget(self._adm_online_card)
        self._adm_render_presence(stats["online"])
        self._adm_stats_grid.addWidget(self._adm_metric_card("Общих отбивок", stats["otb_total"]))
        self._adm_stats_grid.addWidget(self._adm_metric_card("Авторов отбивок", stats["otb_authors"]))

    # ── Страница «Общие отбивки» (модерация — можно удалить любую) ──────
    def _adm_build_otb_page(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 6, 0, 0); lay.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.addWidget(lbl("Любую отбивку можно удалить, вне зависимости от автора.", "color:#475569;font-size:11px;"))
        top_row.addStretch()
        refresh_btn = QPushButton("🔄  Обновить")
        refresh_btn.setFixedHeight(30)
        refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        refresh_btn.clicked.connect(self._adm_refresh_otb)
        top_row.addWidget(refresh_btn)
        lay.addLayout(top_row)

        self._adm_otb_table = QTableWidget()
        self._adm_otb_table.setColumnCount(4)
        self._adm_otb_table.setHorizontalHeaderLabels(["Название", "Категория", "Автор", ""])
        self._adm_otb_table.verticalHeader().setVisible(False)
        self._adm_otb_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._adm_otb_table.setSelectionBehavior(QTableWidget.SelectRows)
        self._adm_otb_table.setShowGrid(False)
        self._adm_otb_table.horizontalHeader().setStretchLastSection(False)
        self._adm_otb_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self._adm_otb_table.setColumnWidth(1, 150)
        self._adm_otb_table.setColumnWidth(2, 120)
        self._adm_otb_table.setColumnWidth(3, 60)
        self._adm_otb_table.setStyleSheet(
            "QTableWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;}"
            "QTableWidget::item{padding:6px;}"
            "QTableWidget::item:selected{background:#1e3a5f;color:#fff;}"
            "QHeaderView::section{background:#1e2130;color:#94a3b8;font-size:11px;"
            "font-weight:600;padding:6px;border:none;border-bottom:1px solid #2d3748;}"
        )
        self._adm_otb_table.viewport().setStyleSheet("background:#0f1117;")
        lay.addWidget(self._adm_otb_table, 1)

        self._adm_refresh_otb()
        return w

    def _adm_refresh_otb(self):
        worker = CommonOtbLoadWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._adm_render_otb)
        thread.finished.connect(thread.deleteLater)
        self._adm_otb_thread = thread
        thread.start()

    def _adm_render_otb(self, items):
        self._adm_otb_table.setRowCount(len(items))
        self._adm_otb_table.verticalHeader().setDefaultSectionSize(40)
        for i, it in enumerate(items):
            self._adm_otb_table.setRowHeight(i, 40)
            self._adm_otb_table.setItem(i, 0, QTableWidgetItem(it.get("title", "")))
            self._adm_otb_table.setItem(i, 1, QTableWidgetItem(it.get("category", "")))
            self._adm_otb_table.setItem(i, 2, QTableWidgetItem(it.get("author", "?")))
            del_btn = QPushButton("✕"); del_btn.setFixedSize(28, 28)
            del_btn.setObjectName("admOtbDelBtn")
            del_btn.setToolTip("Удалить")
            del_btn.setStyleSheet(
                "QPushButton#admOtbDelBtn{background:#1e2130;border:none;color:#fca5a5;"
                "font-size:13px;font-weight:700;border-radius:4px;padding:0;margin:0;}"
                "QPushButton#admOtbDelBtn:hover{background:#7f1d1d;color:#fff;}"
            )
            del_btn.clicked.connect(lambda _, item=it: self._adm_delete_otb(item))
            wrap = QWidget(); wrap.setStyleSheet("background:transparent;")
            wl = QHBoxLayout(wrap); wl.setContentsMargins(4, 4, 4, 4)
            wl.addWidget(del_btn)
            self._adm_otb_table.setCellWidget(i, 3, wrap)

    def _adm_delete_otb(self, item):
        reply = QMessageBox.question(
            self, "Удалить", "Удалить общую отбивку «%s» (автор: %s)?" % (item.get("title", ""), item.get("author", "?")),
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        delete_common_otbivka(item.get("id"))
        self._adm_refresh_otb()

    # ── Страница «Логи пользователей» ───────────────────────────────────
    def _adm_build_logs_page(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 6, 0, 0); lay.setSpacing(8)

        split = QHBoxLayout(); split.setSpacing(8)

        left = QWidget(); left.setFixedWidth(220)
        left_lay = QVBoxLayout(left); left_lay.setContentsMargins(0, 0, 0, 0); left_lay.setSpacing(6)
        refresh_btn = QPushButton("🔄  Обновить список")
        refresh_btn.setFixedHeight(30)
        refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        refresh_btn.clicked.connect(self._adm_refresh_log_users)
        left_lay.addWidget(refresh_btn)
        self._adm_users_list = QListWidget()
        self._adm_users_list.setStyleSheet(
            "QListWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;}"
            "QListWidget::item{padding:6px 8px;}"
            "QListWidget::item:selected{background:#1e3a5f;}"
        )
        self._adm_users_list.itemClicked.connect(self._adm_on_user_select)
        left_lay.addWidget(self._adm_users_list, 1)
        split.addWidget(left)

        right = QWidget()
        right_lay = QVBoxLayout(right); right_lay.setContentsMargins(0, 0, 0, 0); right_lay.setSpacing(6)
        kind_row = QHBoxLayout(); kind_row.setSpacing(6)
        self._adm_log_kind_btn = QPushButton("📄  shop_monitor.log")
        self._adm_crash_kind_btn = QPushButton("💥  crash.log")
        for b in (self._adm_log_kind_btn, self._adm_crash_kind_btn):
            b.setFixedHeight(28); b.setCheckable(True)
            b.setStyleSheet(
                "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
                "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
                "QPushButton:checked{background:#1e3a5f;border:1px solid #3b82f6;color:#93c5fd;}"
            )
        self._adm_log_kind_btn.setChecked(True)
        self._adm_log_kind_btn.clicked.connect(lambda: self._adm_set_log_kind("shop_monitor.log"))
        self._adm_crash_kind_btn.clicked.connect(lambda: self._adm_set_log_kind("crash.log"))
        kind_row.addWidget(self._adm_log_kind_btn); kind_row.addWidget(self._adm_crash_kind_btn)
        kind_row.addStretch()
        right_lay.addLayout(kind_row)

        self._adm_log_view = QTextEdit()
        self._adm_log_view.setReadOnly(True)
        self._adm_log_view.setStyleSheet(
            "QTextEdit{background:#0f1117;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:11px;font-family:Consolas,monospace;padding:8px;}"
        )
        right_lay.addWidget(self._adm_log_view, 1)
        split.addWidget(right, 1)
        lay.addLayout(split)

        self._adm_current_log_user = None
        self._adm_current_log_kind = "shop_monitor.log"
        self._adm_refresh_log_users()
        return w

    def _adm_refresh_log_users(self):
        worker = AdminLogListWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._adm_render_log_users)
        thread.finished.connect(thread.deleteLater)
        self._adm_log_list_thread = thread
        thread.start()

    def _adm_render_log_users(self, users):
        self._adm_users_list.clear()
        for user in sorted(users.keys()):
            item = QListWidgetItem(user)
            item.setData(Qt.UserRole, user)
            self._adm_users_list.addItem(item)

    def _adm_on_user_select(self, item):
        self._adm_current_log_user = item.data(Qt.UserRole)
        self._adm_load_log()

    def _adm_set_log_kind(self, kind):
        self._adm_current_log_kind = kind
        self._adm_log_kind_btn.setChecked(kind == "shop_monitor.log")
        self._adm_crash_kind_btn.setChecked(kind == "crash.log")
        self._adm_load_log()

    def _adm_load_log(self):
        if not self._adm_current_log_user:
            return
        self._adm_log_view.setPlainText("⏳ Загружаю…")
        worker = AdminLogReadWorker(self._adm_current_log_user, self._adm_current_log_kind)
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._adm_log_view.setPlainText)
        thread.finished.connect(thread.deleteLater)
        self._adm_log_read_thread = thread
        thread.start()

    # ── Страница «Выключатели» ───────────────────────────────────────────
    def _adm_build_flags_page(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 6, 0, 0); lay.setSpacing(8)
        lay.addWidget(lbl("Выключенная функция перестаёт работать у всех в течение ~2 минут. Уже открытые игры "
                          "закрываются с сохранением прогресса. Включение — так же.",
                          "color:#94a3b8;font-size:12px;"))
        self._adm_flags_checks = {}
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background:transparent;"); scroll.viewport().setStyleSheet("background:transparent;")
        inner = QWidget(); inner.setStyleSheet("background:transparent;")
        rows_lay = QVBoxLayout(inner); rows_lay.setContentsMargins(0, 0, 6, 0); rows_lay.setSpacing(6)
        scroll.setWidget(inner)

        def _style(cb):
            off = cb.isChecked()
            cb.setText("🛑  выключено" if off else "✅  работает")
            cb.setStyleSheet("QCheckBox{color:%s;font-size:12px;font-weight:700;}" % ("#fca5a5" if off else "#86efac"))
        for key, icon, title, desc in FEATURE_FLAGS:
            row = QFrame()
            row.setStyleSheet("QFrame{background:#161b27;border:1px solid #1f2937;border-radius:6px;}"
                              "QLabel{border:none;background:transparent;}")
            rl = QHBoxLayout(row); rl.setContentsMargins(10, 6, 10, 6); rl.setSpacing(10)
            cb = QCheckBox()
            cb.setToolTip("Отметь, чтобы выключить у всех")
            cb.toggled.connect(lambda _=False, c=cb: _style(c))
            _style(cb)
            rl.addWidget(lbl(icon, "font-size:15px;"))
            col = QVBoxLayout(); col.setSpacing(0)
            col.addWidget(lbl(title, "color:#e2e8f0;font-size:13px;font-weight:700;"))
            if desc:
                col.addWidget(lbl(desc, "color:#64748b;font-size:11px;"))
            rl.addLayout(col, 1)
            rl.addWidget(cb)
            rows_lay.addWidget(row)
            self._adm_flags_checks[key] = cb
        rows_lay.addStretch()
        lay.addWidget(scroll, 1)
        bottom = QHBoxLayout()
        self._adm_flags_save = QPushButton("💾  Применить для всех")
        self._adm_flags_save.setFixedHeight(32)
        self._adm_flags_save.setStyleSheet(
            "QPushButton{background:#7f1d1d;border:1px solid #ef4444;color:#fff;border-radius:6px;"
            "font-size:12px;font-weight:700;padding:0 14px;}QPushButton:hover{background:#991b1b;}")
        self._adm_flags_save.clicked.connect(self._adm_save_flags)
        self._adm_flags_info = lbl("", "color:#94a3b8;font-size:12px;")
        bottom.addWidget(self._adm_flags_save); bottom.addWidget(self._adm_flags_info, 1)
        lay.addLayout(bottom)
        return w

    def _adm_refresh_flags(self):
        self._adm_flags_info.setText("⏳ Читаю текущее состояние…")
        worker = FlagsFetchWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._adm_flags_loaded)
        thread.finished.connect(thread.deleteLater)
        self._adm_flags_thread = thread
        thread.start()

    def _adm_flags_loaded(self, d, err):
        if d is None:
            self._adm_flags_info.setText("⚠️ Не удалось прочитать: %s. Показано последнее известное состояние." % err)
            d = {"disabled": sorted(_REMOTE_DISABLED), "by": "", "ts": 0}
        for key, cb in self._adm_flags_checks.items():
            cb.setChecked(key in d["disabled"])
        if d is not None and not err:
            when = datetime.fromtimestamp(d["ts"]).strftime("%d.%m %H:%M") if d.get("ts") else ""
            self._adm_flags_info.setText(("Выключено: %s" % ", ".join(FEATURE_TITLES[k] for k in d["disabled"])
                                          if d["disabled"] else "✅ Всё включено")
                                         + ("  ·  изменил %s %s" % (d["by"], when) if d.get("by") else ""))

    def _adm_save_flags(self):
        import getpass
        disabled = [k for k, cb in self._adm_flags_checks.items() if cb.isChecked()]
        self._adm_flags_save.setEnabled(False)
        self._adm_flags_info.setText("⏳ Сохраняю…")
        worker = FlagsWriteWorker(disabled, getpass.getuser())
        thread = _SimpleWorkerThread(worker)

        def _done(d, err):
            self._adm_flags_save.setEnabled(True)
            if d is None:
                self._adm_flags_info.setText("⚠️ Не удалось сохранить: %s" % err)
                return
            self._flags_apply(set(d["disabled"]))            # у себя — сразу
            self._adm_flags_loaded(d, "")
        worker.result.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._adm_flags_wthread = thread
        thread.start()

    # ── Страница «Вылеты»: сводка crash.log всех пользователей ──────────
    def _adm_build_crash_page(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 6, 0, 0); lay.setSpacing(8)
        top = QHBoxLayout(); top.setSpacing(8)
        btn = QPushButton("🔄  Обновить")
        btn.setFixedHeight(30)
        btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}")
        btn.clicked.connect(self._adm_refresh_crashes)
        top.addWidget(btn)
        self._adm_crash_info = lbl("", "color:#94a3b8;font-size:12px;")
        top.addWidget(self._adm_crash_info, 1)
        lay.addLayout(top)

        t = QTableWidget()
        t.setColumnCount(6)
        t.setHorizontalHeaderLabels(["Где упало", "Тип", "Раз", "Людей", "Версии", "Последний раз"])
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        t.setSelectionMode(QTableWidget.SingleSelection)
        t.setShowGrid(False)
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Stretch)
        for c, wdt in ((1, 130), (2, 50), (3, 60), (4, 110), (5, 130)):
            hh.setSectionResizeMode(c, QHeaderView.Fixed); t.setColumnWidth(c, wdt)
        t.setStyleSheet(
            "QTableWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;font-size:12px;}"
            "QTableWidget::item{padding:4px 6px;border-bottom:1px solid #161b27;}"
            "QTableWidget::item:selected{background:#1e3a5f;color:#fff;}"
            "QHeaderView::section{background:#1e2130;color:#94a3b8;font-size:11px;font-weight:600;"
            "padding:6px;border:none;border-bottom:1px solid #2d3748;}")
        t.itemSelectionChanged.connect(self._adm_crash_show_selected)
        self._adm_crash_table = t
        lay.addWidget(t, 3)

        self._adm_crash_detail = QTextEdit()
        self._adm_crash_detail.setReadOnly(True)
        self._adm_crash_detail.setPlaceholderText("Выбери строку — здесь будут пользователи и пример дампа")
        self._adm_crash_detail.setStyleSheet(
            "QTextEdit{background:#0f1117;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:11px;font-family:Consolas,monospace;padding:8px;}")
        lay.addWidget(self._adm_crash_detail, 2)
        self._adm_crash_groups = []
        return w

    def _adm_refresh_crashes(self):
        self._adm_crash_info.setText("⏳ Собираю crash.log пользователей…")
        worker = AdminCrashSummaryWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._adm_render_crashes)
        thread.finished.connect(thread.deleteLater)
        self._adm_crash_thread = thread
        thread.start()

    def _adm_render_crashes(self, groups, total, err, noise=0):
        self._adm_crash_groups = groups
        tail = ("  ·  пропущено служебных записей COM: %d (это не падения)" % noise) if noise else ""
        if err:
            self._adm_crash_info.setText("⚠️ Не удалось прочитать логи: %s" % err)
        elif not total:
            self._adm_crash_info.setText("✅ Падений в логах пользователей не найдено" + tail)
        else:
            users = set(u for g in groups for u in g["users"])
            self._adm_crash_info.setText("Падений: %d  ·  разных мест: %d  ·  пострадавших: %d%s"
                                         % (total, len(groups), len(users), tail))
        t = self._adm_crash_table
        t.setRowCount(len(groups))
        for i, g in enumerate(groups):
            last = datetime.fromtimestamp(g["last"]).strftime("%d.%m %H:%M") if g["last"] else "—"
            vals = [g["place"], g["kind"], str(g["count"]), str(len(g["users"])), ", ".join(g["versions"]), last]
            for c, text in enumerate(vals):
                it = QTableWidgetItem(text)
                if c in (2, 3):
                    it.setTextAlignment(Qt.AlignCenter)
                if c == 0:
                    f = it.font(); f.setBold(True); it.setFont(f)
                    it.setToolTip("\n".join(g["chain"]) or g["place"])
                if c == 2 and g["count"] >= 5:
                    it.setForeground(QColor("#f87171"))
                t.setItem(i, c, it)
        self._adm_crash_detail.clear()
        if groups:
            t.selectRow(0)

    def _adm_crash_show_selected(self):
        rows = self._adm_crash_table.selectionModel().selectedRows()
        if not rows or rows[0].row() >= len(self._adm_crash_groups):
            return
        g = self._adm_crash_groups[rows[0].row()]
        users = ", ".join("%s (%d)" % (u, n) for u, n in sorted(g["users"].items(), key=lambda kv: -kv[1]))
        head = ("Место:  %s\nОпределено по:  %s\nЦепочка вызовов:  %s\nУ кого:  %s\n\n"
                "── Последний дамп (%s) ──\n" % (g["place"], g["where"], "  ←  ".join(g["chain"]) or "—",
                                                 users, g["example_user"]))
        self._adm_crash_detail.setPlainText(head + g["example"])

    # ── Страница «Модераторы» ────────────────────────────────────────────
    def _adm_build_mods_page(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 6, 0, 0); lay.setSpacing(8)

        lay.addWidget(lbl(
            "Модераторы получают доступ ко всей админ-панели, включая управление этим списком.",
            "color:#475569;font-size:11px;"
        ))

        top_row = QHBoxLayout()
        top_row.addStretch()
        add_btn = QPushButton("➕  Добавить модератора")
        add_btn.setFixedHeight(30)
        add_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        add_btn.clicked.connect(self._adm_add_moderator)
        top_row.addWidget(add_btn)
        lay.addLayout(top_row)

        self._adm_mods_list = QListWidget()
        self._adm_mods_list.setStyleSheet(
            "QListWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;}"
            "QListWidget::item{padding:8px 10px;}"
            "QListWidget::item:selected{background:#1e3a5f;}"
        )
        lay.addWidget(self._adm_mods_list, 1)

        rm_btn = QPushButton("🗑  Убрать выбранного из модераторов")
        rm_btn.setFixedHeight(32)
        rm_btn.setStyleSheet(
            "QPushButton{background:#7f1d1d;border:1px solid #ef4444;color:#fca5a5;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#991b1b;}"
        )
        rm_btn.clicked.connect(self._adm_remove_moderator)
        lay.addWidget(rm_btn)

        self._adm_refresh_mods()
        return w

    def _adm_refresh_mods(self):
        worker = ModListWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._adm_render_mods)
        thread.finished.connect(thread.deleteLater)
        self._adm_mods_thread = thread
        thread.start()

    def _adm_render_mods(self, mods):
        self._adm_mods_list.clear()
        for m in mods:
            self._adm_mods_list.addItem(m)

    def _adm_add_moderator(self):
        name, ok = QInputDialog.getText(self, "Новый модератор", "Логин Windows (например, i.ivanov):")
        name = (name or "").strip().lower()
        if not ok or not name:
            return
        if name == SQL_SOLUTIONS_ADMIN.lower():
            QMessageBox.information(self, "Не нужно", "Этот пользователь и так главный админ.")
            return
        current = [self._adm_mods_list.item(i).text() for i in range(self._adm_mods_list.count())]
        if name in current:
            QMessageBox.information(self, "Уже есть", "Этот пользователь уже модератор.")
            return
        current.append(name)
        worker = ModSaveWorker(current)
        thread = _SimpleWorkerThread(worker)
        def _done(ok2, err):
            if not ok2:
                QMessageBox.warning(self, "Ошибка", "Не удалось сохранить: %s" % err)
            self._adm_refresh_mods()
        worker.result.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._adm_mods_save_thread = thread
        thread.start()

    def _adm_remove_moderator(self):
        item = self._adm_mods_list.currentItem()
        if not item:
            return
        name = item.text()
        reply = QMessageBox.question(
            self, "Убрать модератора", "Убрать «%s» из модераторов?" % name,
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        current = [self._adm_mods_list.item(i).text() for i in range(self._adm_mods_list.count()) if self._adm_mods_list.item(i).text() != name]
        worker = ModSaveWorker(current)
        thread = _SimpleWorkerThread(worker)
        def _done(ok2, err):
            if not ok2:
                QMessageBox.warning(self, "Ошибка", "Не удалось сохранить: %s" % err)
            self._adm_refresh_mods()
        worker.result.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._adm_mods_rm_thread = thread
        thread.start()



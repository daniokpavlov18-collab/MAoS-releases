# -*- coding: utf-8 -*-
# MAoS · модуль «mw_sql» — главное окно: SQL.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwSql:
    """Часть MainWindow (SQL). Методы работают как методы главного окна."""


    # ── Вкладка SQL ───────────────────────────────────────────────────

    # ── SQL: вспомогательное ──────────────────────────────────────────

    def _tab_sql(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 10, 0, 0); lay.setSpacing(10)

        _inp_ss = (
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:13px;padding:0 10px;}"
            "QLineEdit:focus{border-color:#3b82f6;}"
        )
        _cmb_ss = (
            "QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "padding:2px 10px;color:#e2e8f0;font-size:13px;height:34px;}"
            "QComboBox::drop-down{border:none;width:24px;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;"
            "selection-background-color:#3b82f6;border:1px solid #2d3748;}"
        )
        _btn_ss = (
            "QPushButton{background:#1d4ed8;border:none;color:#fff;"
            "border-radius:6px;font-weight:700;font-size:13px;}"
            "QPushButton:hover{background:#2563eb;}"
            "QPushButton:disabled{background:#1e2130;color:#475569;border:1px solid #2d3748;}"
        )

        # ── Тип операции: три одинаковые кнопки ─────────────────────
        # (скрытый список остаётся — на его номере держится логика запросов)
        self._sql_type_combo = QComboBox()
        self._sql_type_combo.addItems(["Приемка", "Переброска", "Вывоз"])
        self._sql_type_combo.setStyleSheet(_cmb_ss)
        self._sql_type_combo.hide()
        self._sql_type_combo.currentIndexChanged.connect(self._sql_on_type_changed)
        type_row = QHBoxLayout(); type_row.setSpacing(10)
        self._sql_type_btns = []
        for i, text in enumerate(("📦  Приёмка", "🔄  Переброска", "🚚  Вывоз")):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setFixedHeight(46)
            b.setCursor(Qt.PointingHandCursor)
            b.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            b.setStyleSheet(
                "QPushButton{background:#161b27;border:1px solid #2d3748;border-radius:10px;color:#94a3b8;"
                "font-size:14px;font-weight:700;}"
                "QPushButton:hover{background:#1e2533;color:#e2e8f0;border-color:#475569;}"
                "QPushButton:checked{background:#1e3a8a;border:1px solid #3b82f6;color:#ffffff;}")
            b.clicked.connect(lambda _=False, k=i: self._sql_type_combo.setCurrentIndex(k))
            type_row.addWidget(b, 1)
            self._sql_type_btns.append(b)
        self._sql_type_btns[0].setChecked(True)
        self._sql_type_combo.currentIndexChanged.connect(
            lambda k: [b.setChecked(j == k) for j, b in enumerate(self._sql_type_btns)])
        lay.addLayout(type_row)

        # ── Поля ввода — меняются в зависимости от типа ─────────────
        self._sql_fields_widget = QWidget()
        self._sql_fields_lay = QVBoxLayout(self._sql_fields_widget)
        self._sql_fields_lay.setContentsMargins(0, 0, 0, 0)
        self._sql_fields_lay.setSpacing(8)
        lay.addWidget(self._sql_fields_widget)

        # Поля для Приемка
        self._sql_p_store  = QLineEdit(); self._sql_p_store.setPlaceholderText("Номер магазина"); self._sql_p_store.setFixedHeight(34); self._sql_p_store.setStyleSheet(_inp_ss)
        self._sql_p_route  = QLineEdit(); self._sql_p_route.setPlaceholderText("Номер маршрута"); self._sql_p_route.setFixedHeight(34); self._sql_p_route.setStyleSheet(_inp_ss)
        self._sql_p_order = QLineEdit(); self._sql_p_order.setPlaceholderText("Номер заказа (AcceptanceId)")
        self._sql_p_order.setFixedHeight(34); self._sql_p_order.setStyleSheet(_inp_ss)
        self._sql_p_order.returnPressed.connect(lambda: self._sql_run())
        self._sql_pane_priemka = QWidget()
        _pl = QVBoxLayout(self._sql_pane_priemka); _pl.setContentsMargins(0,0,0,0); _pl.setSpacing(8)
        # режим поиска: по маршруту и магазину или по номеру заказа
        mode_row = QHBoxLayout(); mode_row.setSpacing(6)
        self._sql_p_mode_btns = []
        for key, text in (("route", "По маршруту и магазину"), ("order", "По номеру заказа"), ("box", "По коробу")):
            mb = QPushButton(text); mb.setCheckable(True); mb.setFixedHeight(28); mb.setCursor(Qt.PointingHandCursor)
            mb.setStyleSheet("QPushButton{background:#161b27;border:1px solid #2d3748;border-radius:6px;color:#94a3b8;"
                             "font-size:12px;font-weight:600;padding:0 12px;}QPushButton:hover{color:#e2e8f0;}"
                             "QPushButton:checked{background:#1e293b;border-color:#3b82f6;color:#93c5fd;}")
            mb.clicked.connect(lambda _=False, k=key: self._sql_set_acc_mode(k))
            mode_row.addWidget(mb)
            self._sql_p_mode_btns.append((key, mb))
        mode_row.addStretch()
        _pl.addLayout(mode_row)
        self._sql_p_route_box = QWidget()
        _rb = QVBoxLayout(self._sql_p_route_box); _rb.setContentsMargins(0,0,0,0); _rb.setSpacing(8)
        _rb.addWidget(lbl("Номер маршрута:", "color:#94a3b8;font-size:12px;"))
        _rb.addWidget(self._sql_p_route)
        _rb.addWidget(lbl("Номер магазина:", "color:#94a3b8;font-size:12px;"))
        _rb.addWidget(self._sql_p_store)
        _pl.addWidget(self._sql_p_route_box)
        self._sql_p_order_box = QWidget()
        _ob = QVBoxLayout(self._sql_p_order_box); _ob.setContentsMargins(0,0,0,0); _ob.setSpacing(8)
        _ob.addWidget(lbl("Номер заказа:", "color:#94a3b8;font-size:12px;"))
        _ob.addWidget(self._sql_p_order)
        _pl.addWidget(self._sql_p_order_box)
        # по коробу: штрихкод + необязательные фильтры (ускоряют поиск)
        self._sql_p_box_box = QWidget()
        _bb = QVBoxLayout(self._sql_p_box_box); _bb.setContentsMargins(0,0,0,0); _bb.setSpacing(8)
        _bb.addWidget(lbl("Штрихкод короба:", "color:#94a3b8;font-size:12px;"))
        self._sql_p_box = QLineEdit(); self._sql_p_box.setPlaceholderText("Штрихкод короба (ItemBarcode)")
        self._sql_p_box.setFixedHeight(34); self._sql_p_box.setStyleSheet(_inp_ss)
        self._sql_p_box.returnPressed.connect(lambda: self._sql_run())
        _bb.addWidget(self._sql_p_box)
        _bb.addWidget(lbl("Необязательно — ускоряет поиск:", "color:#64748b;font-size:11px;"))
        opt = QHBoxLayout(); opt.setSpacing(8)
        self._sql_p_box_store = QLineEdit(); self._sql_p_box_store.setPlaceholderText("Номер магазина")
        self._sql_p_box_route = QLineEdit(); self._sql_p_box_route.setPlaceholderText("Номер маршрута")
        for e in (self._sql_p_box_store, self._sql_p_box_route):
            e.setFixedHeight(30); e.setStyleSheet(_inp_ss)
            e.returnPressed.connect(lambda: self._sql_run())
            opt.addWidget(e, 1)
        _bb.addLayout(opt)
        drow = QHBoxLayout(); drow.setSpacing(8)
        self._sql_p_box_dates = QCheckBox("Диапазон дат:")
        self._sql_p_box_dates.setStyleSheet("QCheckBox{color:#94a3b8;font-size:12px;}")
        self._sql_p_box_from = QDateEdit(QDate.currentDate().addDays(-30))
        self._sql_p_box_to = QDateEdit(QDate.currentDate())
        for d in (self._sql_p_box_from, self._sql_p_box_to):
            d.setCalendarPopup(True); d.setDisplayFormat("dd.MM.yyyy"); d.setFixedHeight(30); d.setEnabled(False)
            d.setStyleSheet("QDateEdit{background:#0f1117;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;"
                            "padding:0 8px;}QDateEdit:disabled{color:#475569;}")
        self._sql_p_box_dates.toggled.connect(lambda on: [d.setEnabled(on) for d in (self._sql_p_box_from, self._sql_p_box_to)])
        drow.addWidget(self._sql_p_box_dates)
        drow.addWidget(lbl("с", "color:#64748b;font-size:12px;")); drow.addWidget(self._sql_p_box_from)
        drow.addWidget(lbl("по", "color:#64748b;font-size:12px;")); drow.addWidget(self._sql_p_box_to)
        drow.addStretch()
        _bb.addLayout(drow)
        _pl.addWidget(self._sql_p_box_box)
        self._sql_set_acc_mode("route")

        # Поля для Переброска
        self._sql_t_order  = QLineEdit(); self._sql_t_order.setPlaceholderText("Номер заказа"); self._sql_t_order.setFixedHeight(34); self._sql_t_order.setStyleSheet(_inp_ss)
        self._sql_pane_perebros = QWidget()
        _tl = QVBoxLayout(self._sql_pane_perebros); _tl.setContentsMargins(0,0,0,0); _tl.setSpacing(8)
        _tl.addWidget(lbl("Номер заказа:", "color:#94a3b8;font-size:12px;"))
        _tl.addWidget(self._sql_t_order)

        # Поля для Вывоз
        self._sql_r_removal = QLineEdit(); self._sql_r_removal.setPlaceholderText("Номер вывоза"); self._sql_r_removal.setFixedHeight(34); self._sql_r_removal.setStyleSheet(_inp_ss)
        self._sql_pane_vyvoz = QWidget()
        _rl = QVBoxLayout(self._sql_pane_vyvoz); _rl.setContentsMargins(0,0,0,0); _rl.setSpacing(8)
        _rl.addWidget(lbl("Номер вывоза:", "color:#94a3b8;font-size:12px;"))
        _rl.addWidget(self._sql_r_removal)

        self._sql_fields_lay.addWidget(self._sql_pane_priemka)
        self._sql_fields_lay.addWidget(self._sql_pane_perebros)
        self._sql_fields_lay.addWidget(self._sql_pane_vyvoz)
        self._sql_pane_perebros.hide()
        self._sql_pane_vyvoz.hide()

        # Номер магазина — из главного поля «Магазин» (первый номер), и обновляется вслед за ним.
        # Если номер в поле SQL поменяли вручную — не перезаписываем.
        self._sql_store_auto = ""
        self.shop_input.textChanged.connect(self._sql_sync_store)
        self._sql_sync_store(self.shop_input.text())

        # ── Кнопка редактирования решений (только для d.pavlov) ─────
        import getpass
        if getpass.getuser().lower() == SQL_SOLUTIONS_ADMIN.lower():
            edit_btn = QPushButton("⚙️  Редактировать решения")
            edit_btn.setFixedHeight(30)
            edit_btn.setStyleSheet(
                "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
                "border-radius:6px;font-size:11px;}"
                "QPushButton:hover{background:#2d3748;color:#fff;}"
            )
            edit_btn.clicked.connect(self._sql_open_solutions_editor)
            lay.addWidget(edit_btn)

        # ── Кнопка выполнения ────────────────────────────────────────
        self._sql_run_btn = QPushButton("▶  Выполнить")
        self._sql_run_btn.setFixedHeight(38)
        self._sql_run_btn.setStyleSheet(_btn_ss)
        self._sql_run_btn.clicked.connect(self._sql_run)
        self._sql_run_btn.setShortcut("F5")
        lay.addWidget(self._sql_run_btn)

        # ── Статус ───────────────────────────────────────────────────
        self._sql_status_lbl = lbl("", "color:#64748b;font-size:12px;")
        lay.addWidget(self._sql_status_lbl)
        self._sql_task_badge = QLabel("")             # статус задачи (TaskStatus) — цветные плашки
        self._sql_task_badge.setTextFormat(Qt.RichText)
        self._sql_task_badge.setTextInteractionFlags(Qt.LinksAccessibleByMouse)
        self._sql_task_badge.linkActivated.connect(self._sql_badge_link)
        self._sql_task_badge.setWordWrap(True)
        self._sql_task_badge.hide()
        lay.addWidget(self._sql_task_badge)

        # ── Результат: поле с ошибкой + кнопка копирования ─────────
        err_wrap = QWidget(); err_wrap.hide()
        err_wlay = QVBoxLayout(err_wrap); err_wlay.setContentsMargins(0,0,0,0); err_wlay.setSpacing(6)
        self._sql_result_wrap = err_wrap

        # Заголовок блока ошибки с кнопкой копирования
        err_hdr = QHBoxLayout(); err_hdr.setSpacing(6)
        self._sql_err_title = lbl("❌ Ошибка:", "color:#f87171;font-size:12px;font-weight:700;")
        err_hdr.addWidget(self._sql_err_title)
        err_hdr.addStretch()
        copy_btn = QPushButton("📋 Копировать")
        copy_btn.setFixedHeight(26)
        copy_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
            "border-radius:5px;font-size:11px;padding:0 10px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        copy_btn.clicked.connect(lambda: [
            QApplication.clipboard().setText(self._sql_result_lbl.toPlainText()),
            self._show_copied_toast(copy_btn, "📋 Копировать")
        ])
        err_hdr.addWidget(copy_btn)
        err_wlay.addLayout(err_hdr)

        # Текст ошибки — выделяемый QTextEdit в режиме ReadOnly
        self._sql_result_lbl = QTextEdit()
        self._sql_result_lbl.setReadOnly(True)
        self._sql_result_lbl.setFixedHeight(100)
        self._sql_result_lbl.setStyleSheet(
            "QTextEdit{background:#2d0d0d;border:1px solid #ef4444;border-radius:6px;"
            "color:#fca5a5;font-size:13px;padding:8px 10px;}"
        )
        err_wlay.addWidget(self._sql_result_lbl)
        lay.addWidget(err_wrap)

        # ── Решение — единый QFrame с рамкой ─────────────────────────
        sol_wrap = QFrame(); sol_wrap.hide()
        sol_wrap.setStyleSheet(
            "QFrame{background:#0d2d1a;border:1px solid #22c55e;border-radius:6px;}"
        )
        sol_wlay = QVBoxLayout(sol_wrap)
        sol_wlay.setContentsMargins(12, 10, 12, 12)
        sol_wlay.setSpacing(8)
        self._sql_solution_wrap = sol_wrap

        sol_hdr = QHBoxLayout(); sol_hdr.setSpacing(6)
        sol_hdr.addWidget(lbl("💡 Решение:", "color:#86efac;font-size:12px;font-weight:700;background:transparent;border:none;"))
        sol_hdr.addStretch()
        copy_sol_btn = QPushButton("📋 Копировать")
        copy_sol_btn.setFixedHeight(26)
        copy_sol_btn.setStyleSheet(
            "QPushButton{background:transparent;border:1px solid #22c55e;color:#86efac;"
            "border-radius:5px;font-size:11px;padding:0 10px;}"
            "QPushButton:hover{background:#145214;color:#fff;}"
        )
        def _on_copy_sol():
            self._sql_copy_solution()
            self._show_copied_toast(copy_sol_btn, "📋 Копировать")
        copy_sol_btn.clicked.connect(_on_copy_sol)
        sol_hdr.addWidget(copy_sol_btn)
        sol_wlay.addLayout(sol_hdr)

        self._sql_solution_lbl = QTextEdit()
        self._sql_solution_lbl.setReadOnly(True)
        self._sql_solution_lbl.setMinimumHeight(50)
        self._sql_solution_lbl.setMaximumHeight(120)
        self._sql_solution_lbl.setStyleSheet(
            "QTextEdit{background:transparent;border:none;"
            "color:#86efac;font-size:13px;padding:0;}"
        )
        sol_wlay.addWidget(self._sql_solution_lbl)

        # Штрихкод + кнопка копирования картинки — внутри того же QFrame
        bc_row = QWidget()
        bc_row.setStyleSheet("background:transparent;border:none;")
        bc_row_lay = QHBoxLayout(bc_row)
        bc_row_lay.setContentsMargins(0, 0, 0, 0)
        bc_row_lay.setSpacing(8)

        self._sql_bc_label = QLabel()
        self._sql_bc_label.setAlignment(Qt.AlignLeft)
        self._sql_bc_label.setFixedSize(250, 100)
        self._sql_bc_label.setStyleSheet(
            "background:white;border-radius:4px;padding:4px;border:none;"
        )
        self._sql_bc_label.setScaledContents(True)
        bc_row_lay.addWidget(self._sql_bc_label)

        copy_bc_btn = QPushButton("📋 Копировать\nштрихкод")
        copy_bc_btn.setFixedSize(100, 40)
        copy_bc_btn.setStyleSheet(
            "QPushButton{background:transparent;border:1px solid #22c55e;color:#86efac;"
            "border-radius:5px;font-size:10px;padding:2px 6px;}"
            "QPushButton:hover{background:#145214;color:#fff;}"
        )
        def _on_copy_bc():
            self._sql_copy_barcode_image()
            self._show_copied_toast(copy_bc_btn, "📋 Копировать\nштрихкод")
        copy_bc_btn.clicked.connect(_on_copy_bc)
        bc_row_lay.addWidget(copy_bc_btn)
        bc_row_lay.addStretch()

        bc_row.hide()
        self._sql_bc_row = bc_row
        sol_wlay.addWidget(bc_row)

        lay.addWidget(sol_wrap)

        # ── Подсказка по работе с вкладкой (скрывается после запроса) ─
        sql_hint = QWidget()
        sql_hint.setStyleSheet("background:transparent;")
        sql_hl = QVBoxLayout(sql_hint); sql_hl.setContentsMargins(0, 10, 0, 0); sql_hl.setSpacing(0)
        sql_hl.addStretch(1)

        sico = QLabel("🗄️")
        sico.setAlignment(Qt.AlignHCenter)
        sico.setStyleSheet("font-size:40px;background:transparent;border:none;")
        sql_hl.addWidget(sico); sql_hl.addSpacing(12)

        st1 = QLabel("SQL-помощник по ошибкам")
        st1.setAlignment(Qt.AlignHCenter)
        st1.setStyleSheet("color:#e2e8f0;font-size:15px;font-weight:700;"
                          "background:transparent;border:none;")
        sql_hl.addWidget(st1); sql_hl.addSpacing(6)

        st2 = QLabel("Выбери тип операции, введи номера и нажми «Выполнить»\nПрограмма найдёт ошибку и покажет решение")
        st2.setAlignment(Qt.AlignHCenter)
        st2.setStyleSheet("color:#475569;font-size:12px;background:transparent;border:none;")
        sql_hl.addWidget(st2); sql_hl.addSpacing(24)

        sql_cards = QHBoxLayout(); sql_cards.setSpacing(10); sql_cards.addStretch()
        for _ico, _ttl, _dsc in [
            ("📦", "Приёмка", "Ошибки при приёмке товара\nна складе магазина"),
            ("🔄", "Переброска", "Ошибки при перебросках\nтовара между магазинами"),
            ("🚚", "Вывоз", "Ошибки при вывозе\nи возврате товара"),
        ]:
            _c = QWidget()
            _c.setStyleSheet("QWidget{background:rgba(255,255,255,0.04);"
                             "border:1px solid rgba(255,255,255,0.08);border-radius:10px;}")
            _c.setFixedWidth(170)
            _cl = QVBoxLayout(_c); _cl.setContentsMargins(14, 12, 14, 12); _cl.setSpacing(4)
            _ci = QLabel(_ico); _ci.setStyleSheet("font-size:22px;background:transparent;border:none;")
            _ct = QLabel(_ttl); _ct.setStyleSheet(
                "color:#e2e8f0;font-size:13px;font-weight:700;background:transparent;border:none;")
            _cd = QLabel(_dsc); _cd.setStyleSheet(
                "color:#475569;font-size:11px;background:transparent;border:none;")
            _cd.setWordWrap(True)
            _cl.addWidget(_ci); _cl.addWidget(_ct); _cl.addWidget(_cd)
            sql_cards.addWidget(_c)
        sql_cards.addStretch()
        sql_hl.addLayout(sql_cards)
        sql_hl.addStretch(2)

        self._sql_hint = sql_hint
        lay.addWidget(sql_hint, 1)

        lay.addStretch()

        # ── Подсказка внизу ───────────────────────────────────────────
        hint_row = QHBoxLayout(); hint_row.setSpacing(6)
        hint_row.addStretch()
        hint_lbl = lbl(
            "💡  Не нашёл решение? Напиши о новой ошибке: ",
            "color:#334155;font-size:11px;background:transparent;border:none;"
        )
        hint_row.addWidget(hint_lbl)
        tg_btn = QPushButton("@Xyroni")
        tg_btn.setFlat(True)
        tg_btn.setCursor(QCursor(Qt.PointingHandCursor))
        tg_btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#3b82f6;"
            "font-size:11px;font-weight:700;padding:0;}"
            "QPushButton:hover{color:#60a5fa;text-decoration:underline;}"
        )
        tg_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://t.me/Xyroni")))
        hint_row.addWidget(tg_btn)
        hint_row.addStretch()
        lay.addLayout(hint_row)

        # Всё содержимое — в прокручиваемой области: когда под формой появляются статусы, ошибка и
        # решение, Qt больше не сжимает элементы (раньше подписи и поля налезали друг на друга)
        w.setMinimumHeight(w.sizeHint().height())
        w.setStyleSheet("background:transparent;")
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea{background:transparent;border:none;}"
                             "QScrollArea > QWidget > QWidget{background:transparent;}")
        scroll.viewport().setStyleSheet("background:transparent;")
        scroll.setWidget(w)
        self._sql_scroll = scroll
        return scroll

    def _sql_on_type_changed(self, idx):
        self._sql_pane_priemka.setVisible(idx == 0)
        self._sql_pane_perebros.setVisible(idx == 1)
        self._sql_pane_vyvoz.setVisible(idx == 2)
        self._sql_status_lbl.setText("")
        self._sql_result_wrap.hide(); self._sql_fit_content()
        self._sql_solution_wrap.hide(); self._sql_fit_content()
        self._sql_bc_row.hide()
        self._sql_bc_row.hide()

    def _sql_sync_store(self, text):
        m_ = re.search(r"\d+", text or "")
        shop = m_.group(0) if m_ else ""
        cur = self._sql_p_store.text().strip()
        if shop and (not cur or cur == self._sql_store_auto):
            self._sql_p_store.setText(shop)
            self._sql_store_auto = shop

    def _sql_run(self):
        self._achv_track("sql_queries")
        if hasattr(self, '_sql_hint'):
            self._sql_hint.hide()
        idx = self._sql_type_combo.currentIndex()
        server = self.config.get("sql_server", "CL01SQL").strip() or "CL01SQL"

        self._sql_show_orders = False
        if idx == 0 and getattr(self, "_sql_acc_mode", "route") == "box":     # Приёмка по коробу
            box = self._sql_p_box.text().strip()
            if not box:
                self._sql_status_lbl.setText("⚠️ Введи штрихкод короба")
                return
            q = lambda s: s.replace("'", "''")
            where = ["acl.ItemBarcode='%s'" % q(box)]
            if self._sql_p_box_store.text().strip():
                where.append("ac.StoreId='%s'" % q(self._sql_p_box_store.text().strip()))
            if self._sql_p_box_route.text().strip():
                where.append("ac.RouteId='%s'" % q(self._sql_p_box_route.text().strip()))
            if self._sql_p_box_dates.isChecked():
                d1 = self._sql_p_box_from.date()
                d2 = self._sql_p_box_to.date()
                if d1 > d2:
                    d1, d2 = d2, d1
                where.append("ac.CreateDate >= '%s' AND ac.CreateDate < '%s'"
                             % (d1.toString("yyyy-MM-dd"), d2.addDays(1).toString("yyyy-MM-dd")))
            query = (
                "SELECT * FROM [MAPP_Exchange].[dbo].[Acceptance] ac "
                "JOIN [MAPP_Exchange].[dbo].[Acceptanceline] acl ON ac.AcceptanceId = acl.AcceptanceId "
                "WHERE " + " AND ".join(where)
            )
            self._sql_fallback_query = None
            self._sql_etrn_args = "from_result"
            self._sql_show_route = True
            self._sql_show_orders = True
            err_col = "ErrMsg"
        elif idx == 0 and getattr(self, "_sql_acc_mode", "route") == "order":   # Приёмка по номеру заказа
            order = self._sql_p_order.text().strip()
            if not order:
                self._sql_status_lbl.setText("⚠️ Введи номер заказа")
                return
            query = (
                "SELECT * FROM [MAPP_Exchange].[dbo].[Acceptance] ac "
                "JOIN [MAPP_Exchange].[dbo].[Acceptanceline] acl ON ac.AcceptanceId = acl.AcceptanceId "
                "WHERE ac.AcceptanceId='%s'" % order.replace("'", "''")
            )
            self._sql_fallback_query = None
            self._sql_etrn_args = "from_result"            # маршрут и магазин узнаем из найденной приёмки
            self._sql_show_route = True
            err_col = "ErrMsg"
        elif idx == 0:  # Приемка
            self._sql_show_route = False
            store = self._sql_p_store.text().strip()
            route = self._sql_p_route.text().strip()
            if not store or not route:
                self._sql_status_lbl.setText("⚠️ Введи номер магазина и маршрута")
                return
            # шапка приёмки + её строки: статусы этапов, время, текст ошибки, количества для расхождений
            query = (
                "SELECT * FROM [MAPP_Exchange].[dbo].[Acceptance] ac "
                "JOIN [MAPP_Exchange].[dbo].[Acceptanceline] acl ON ac.AcceptanceId = acl.AcceptanceId "
                "WHERE ac.RouteId='%s' AND ac.StoreId='%s'" % (route, store)
            )
            self._sql_fallback_query = None
            self._sql_etrn_args = (route, store)          # после основного запроса — проверка ЭТРН
            err_col = "ErrMsg"
        elif idx == 1:  # Переброска
            order = self._sql_t_order.text().strip()
            if not order:
                self._sql_status_lbl.setText("⚠️ Введи номер заказа")
                return
            query = (
                "SELECT ErrorMsg FROM [MAPP_Exchange].[dbo].[MAPPTransferTask] "
                "WHERE TransferId='%s'" % order
            )
            err_col = "ErrorMsg"
        else:  # Вывоз
            removal = self._sql_r_removal.text().strip()
            if not removal:
                self._sql_status_lbl.setText("⚠️ Введи номер вывоза")
                return
            query = (
                "SELECT ErrorMsg FROM [MAPP_Exchange].[dbo].[MAPPGoodsRemoval] "
                "WHERE RemovalId='%s'" % removal
            )
            err_col = "ErrorMsg"

        if idx != 0:
            self._sql_fallback_query = None
            self._sql_etrn_args = None
        self._sql_badge_main = self._sql_badge_etrn = self._sql_badge_route = ""
        if idx != 0:
            self._sql_show_route = False
        self._sql_run_token = getattr(self, "_sql_run_token", 0) + 1
        self._sql_task_badge.hide()
        self._sql_server = server
        self._sql_run_btn.setEnabled(False)
        self._sql_status_lbl.setText("⏳ Выполняю запрос…")
        self._sql_result_wrap.hide(); self._sql_fit_content()
        self._sql_solution_wrap.hide(); self._sql_fit_content()
        self._sql_bc_row.hide()
        QApplication.processEvents()

        self._sql_err_col = err_col
        worker = SqlWorker(query, server)
        worker.result.connect(self._sql_on_result)
        worker.error.connect(self._sql_on_error)
        self._sql_thread = SqlThread(worker)
        self._sql_thread.start()

    def _sql_on_result(self, columns, rows):
        self._sql_run_btn.setEnabled(True)
        pairs = []
        if getattr(self, "_sql_show_route", False) or getattr(self, "_sql_etrn_args", None) == "from_result":
            low = [c.lower() for c in columns]
            if "routeid" in low and "storeid" in low:
                ri, si = low.index("routeid"), low.index("storeid")
                for r in rows:
                    p = (str(r[ri] or "").strip(), str(r[si] or "").strip())
                    if p[0] and p not in pairs:
                        pairs.append(p)
        if getattr(self, "_sql_show_route", False):
            self._sql_badge_route = self._sql_route_html(pairs)
        if getattr(self, "_sql_show_orders", False):
            low = [c.lower() for c in columns]
            orders = []
            if "acceptanceid" in low:
                oi = low.index("acceptanceid")
                for r in rows:
                    o = str(r[oi] or "").strip()
                    if o and o not in orders:
                        orders.append(o)
            self._sql_badge_route = self._sql_orders_html(orders) + self._sql_badge_route
        etrn = getattr(self, "_sql_etrn_args", None)
        if etrn == "from_result":
            if pairs:
                self._sql_check_etrn(*pairs[0])
        elif etrn:
            self._sql_check_etrn(*etrn)
        self._sql_etrn_args = None
        err_col = getattr(self, '_sql_err_col', columns[0] if columns else "")

        col_idx = next(
            (i for i, c in enumerate(columns) if c.lower() == err_col.lower()),
            0
        )

        self._sql_result_wrap.hide(); self._sql_fit_content()
        self._sql_solution_wrap.hide(); self._sql_fit_content()

        if not rows:
            self._sql_badge_main = ""
            self._sql_render_badge()
            self._sql_status_lbl.setText("✅ Записей не найдено")
            return

        lower = [c.lower() for c in columns]
        groups = []                                    # (столбец, заголовок, справочник, код ошибки, статусы по строкам)
        for col, title, table, err_code in SQL_STATUS_COLUMNS:
            if col.lower() in lower:
                k = lower.index(col.lower())
                groups.append((col, title, table, err_code, [sql_task_status(r[k], table) for r in rows]))
        if groups:
            # время рядом с этапами
            times = {}
            for col, *_r in groups:
                names, caption, pick, empty = SQL_STATUS_TIMES.get(col, ((), "", max, ""))
                k = next((lower.index(n.lower()) for n in names if n.lower() in lower), None)
                if k is None:
                    continue
                vals = [r[k] for r in rows if r[k] not in (None, "", "None")]
                try:
                    v = pick(vals) if vals else None
                except TypeError:                      # смешанные типы — берём как есть
                    v = vals[0] if vals else None
                times[col] = "%s: %s" % (caption, sql_fmt_dt(v)) if v is not None else empty
            # расхождения: строки, где выдано (GivenQty) ≠ факт (FactQty)
            diff = None
            if "givenqty" in lower and "factqty" in lower:
                gi, fi = lower.index("givenqty"), lower.index("factqty")
                diff = sum(1 for r in rows if _sql_num(r[gi]) != _sql_num(r[fi]))
            boxes = None                                  # короба — строки с Type = CP
            if "type" in lower:
                ti = lower.index("type")
                boxes = sum(1 for r in rows if str(r[ti] or "").strip().upper() == "CP")
            self._sql_show_task_status(groups, len(rows), times, diff, boxes)
            # текст ошибки — из строк, где ошибка хотя бы на одном этапе
            bad = [any(g[4][i][0] == g[3] for g in groups) for i in range(len(rows))]
            errors = [str(r[col_idx]) for r, b in zip(rows, bad) if b and r[col_idx] not in (None, "", "None")]
            if not any(bad):
                notes = {"TaskStatus": {400: "✅ Приёмка принята", 300: "⏳ Приёмка выгружается",
                                        100: "Приёмка ещё не принята"},
                         "InBatchCheckStatus": {4: "✅ внутритарная проверка завершена", 3: "⏳ проверка выгружается",
                                                0: "проверка не проводилась"}}
                parts = []
                for col, title, _t, _e, sts in groups:
                    codes = {s[0] for s in sts}
                    parts.append(notes[col].get(next(iter(codes)), "%s: статус получен" % title) if len(codes) == 1
                                 else "%s: статусы у строк разные" % title)
                self._sql_status_lbl.setText("  ·  ".join(parts))
                return
            where = [title.lower() for col, title, _t, err_code, sts in groups if any(s[0] == err_code for s in sts)]
            if not errors:
                self._sql_status_lbl.setText("❌ Ошибка (%s), но текст ошибки (ErrMsg) пустой" % ", ".join(where))
                return
            self._sql_err_stage = ", ".join(where)
        else:
            self._sql_badge_main = ""                       # статусов нет, но блок ЭТРН (если он есть) оставляем
            self._sql_render_badge()
            errors = [str(row[col_idx]) for row in rows if row[col_idx] not in (None, "", "None")]
        if not errors:
            self._sql_status_lbl.setText("✅ Ошибок нет — поле пустое")
        else:
            stage = getattr(self, "_sql_err_stage", "")
            self._sql_err_stage = ""
            self._sql_status_lbl.setText("❌ Найдено ошибок: %d%s" % (len(errors), (" — %s" % stage) if stage else ""))
            uniq = {}                                   # одинаковые ошибки — один раз, с числом повторов
            for e in errors:
                uniq[e] = uniq.get(e, 0) + 1
            error_text = "\n\n".join(e if n == 1 else "%s\n(×%d %s)" % (e, n, ru_plural(n, "строка", "строки", "строк"))
                                     for e, n in uniq.items())
            self._sql_result_lbl.setPlainText(error_text)
            self._sql_result_wrap.show(); self._sql_fit_content()
            # Подбираем решение по тексту ошибки
            self._sql_bc_label.hide()
            solution = self._sql_find_solution(error_text)
            if solution is None:
                # Решение будет показано после доп. SQL запроса
                self._sql_solution_lbl.setPlainText("⏳ Получаю данные…")
                self._sql_solution_wrap.show(); self._sql_fit_content()
            elif solution:
                self._sql_solution_lbl.setPlainText(solution)
                self._sql_solution_wrap.show(); self._sql_fit_content()

    def _sql_show_task_status(self, groups, total, times=None, diff=None, boxes=None):
        """Плашки статусов по этапам: заголовок («Первичная приёмка», «Внутритарная проверка»),
        под ним «код · подпись» цветом — один раз на все строки или по каждому статусу с количеством."""
        import collections
        html = []
        for _col, title, _table, _err, statuses in groups:
            cnt = collections.Counter(statuses)
            parts = []
            for (code, label, color), n in sorted(cnt.items(), key=lambda kv: (kv[0][0] is None, kv[0][0] or 0)):
                tail = (("все %d %s" % (n, ru_plural(n, "строка", "строки", "строк"))) if n > 1 else "1 строка") \
                    if len(cnt) == 1 else "%d из %d" % (n, total)
                parts.append('<span style="color:%s;font-size:14px;font-weight:800;">%s&nbsp;·&nbsp;%s</span>'
                             '<span style="color:#64748b;font-size:11px;">&nbsp;&nbsp;%s</span>'
                             % (color, code if code is not None else "—", label, tail))
            t = (times or {}).get(_col)
            if t:
                parts.append('<span style="color:#cbd5e1;font-size:12px;">⏱&nbsp;%s</span>' % t)
            html.append('<div style="color:#94a3b8;font-size:11px;font-weight:700;margin-top:4px;">%s</div>'
                        '<div>%s</div>' % (title.upper(), "&nbsp;&nbsp;&nbsp;&nbsp;".join(parts)))
        if diff is not None:
            body = ('<span style="color:#4ade80;font-size:14px;font-weight:800;">Расхождений нет</span>' if diff == 0 else
                    '<span style="color:#f87171;font-size:14px;font-weight:800;">%d %s с расхождениями</span>'
                    '<span style="color:#64748b;font-size:11px;">&nbsp;&nbsp;GivenQty ≠ FactQty</span>'
                    % (diff, ru_plural(diff, "строка", "строки", "строк")))
            html.append('<div style="color:#94a3b8;font-size:11px;font-weight:700;margin-top:4px;">РАСХОЖДЕНИЯ</div>'
                        '<div>%s</div>' % body)
        if boxes is not None:
            html.append('<div style="color:#94a3b8;font-size:11px;font-weight:700;margin-top:4px;">КОРОБА</div>'
                        '<div><span style="color:#e2e8f0;font-size:14px;font-weight:800;">%d %s</span></div>'
                        % (boxes, ru_plural(boxes, "короб", "короба", "коробов")))
        self._sql_badge_main = "".join(html)
        self._sql_render_badge()

    def _sql_set_acc_mode(self, mode):
        """Приёмка: поиск «по маршруту и магазину» или «по номеру заказа»."""
        self._sql_acc_mode = mode
        for key, b in self._sql_p_mode_btns:
            b.setChecked(key == mode)
        self._sql_p_route_box.setVisible(mode == "route")
        self._sql_p_order_box.setVisible(mode == "order")
        if hasattr(self, "_sql_p_box_box"):
            self._sql_p_box_box.setVisible(mode == "box")

    def _sql_route_html(self, pairs):
        import html as _html
        head = '<div style="color:#94a3b8;font-size:11px;font-weight:700;margin-top:4px;">МАРШРУТ</div>'
        if not pairs:
            return head + '<div><span style="color:#64748b;font-size:12px;">не указан в приёмке</span></div>'
        links = []
        for route, store in pairs:
            links.append('<a href="route:%s|%s" style="color:#60a5fa;font-size:14px;font-weight:800;text-decoration:none;">'
                         '%s</a><span style="color:#cbd5e1;font-size:12px;">&nbsp;&nbsp;магазин %s</span>'
                         % (_html.escape(route, quote=True), _html.escape(store, quote=True), _html.escape(route),
                            _html.escape(store)))
        return head + "<div>%s<span style=\"color:#64748b;font-size:11px;\">&nbsp;&nbsp;— нажми, чтобы найти по маршруту и магазину</span></div>" \
            % "&nbsp;&nbsp;&nbsp;&nbsp;".join(links)

    def _sql_orders_html(self, orders):
        import html as _html
        head = '<div style="color:#94a3b8;font-size:11px;font-weight:700;margin-top:4px;">%s</div>' % (
            "ЗАКАЗ" if len(orders) <= 1 else "ЗАКАЗЫ (%d)" % len(orders))
        if not orders:
            return head + '<div><span style="color:#64748b;font-size:12px;">короб не найден</span></div>'
        links = ['<a href="order:%s" style="color:#60a5fa;font-size:14px;font-weight:800;text-decoration:none;">%s</a>'
                 % (_html.escape(o, quote=True), _html.escape(o)) for o in orders]
        return head + ('<div>%s<span style="color:#64748b;font-size:11px;">&nbsp;&nbsp;— нажми, чтобы найти по заказу</span></div>'
                       % "&nbsp;&nbsp;&nbsp;&nbsp;".join(links))

    def _sql_badge_link(self, href):
        """Щелчок по маршруту в результатах: поиск по этому маршруту и магазину."""
        import html as _html
        if href.startswith("order:"):                       # поиск по этому заказу
            self._sql_type_combo.setCurrentIndex(0)
            self._sql_set_acc_mode("order")
            self._sql_p_order.setText(_html.unescape(href[6:]))
            self._sql_run()
            return
        if not href.startswith("route:"):
            return
        route, _sep, store = _html.unescape(href[6:]).partition("|")
        self._sql_type_combo.setCurrentIndex(0)
        self._sql_set_acc_mode("route")
        self._sql_p_route.setText(route)
        self._sql_p_store.setText(store)
        self._sql_run()

    def _sql_fit_content(self):
        """Содержимое вкладки SQL не сжимается: его минимальная высота = естественная высота
        (лишнее прокручивается). Пересчитываем, когда под формой появляются или пропадают блоки."""
        sc = getattr(self, "_sql_scroll", None)
        if sc is None or sc.widget() is None:
            return
        inner = sc.widget()
        QTimer.singleShot(0, lambda: inner.setMinimumHeight(0) or
                          inner.setMinimumHeight(inner.layout().sizeHint().height()))

    def _sql_render_badge(self):
        """Маршрут (при поиске по заказу) + плашки статусов приёмки + блок ЭТРН (отдельный запрос)."""
        html = ((getattr(self, "_sql_badge_route", "") or "") + (getattr(self, "_sql_badge_main", "") or "")
                + (getattr(self, "_sql_badge_etrn", "") or ""))
        self._sql_task_badge.setText(html)
        self._sql_task_badge.setVisible(bool(html))
        self._sql_fit_content()

    def _sql_check_etrn(self, route, store):
        """ЭТРН: есть ли строки в TransferToRoute по маршруту и магазину; статус — из Status."""
        import html as _html
        token = getattr(self, "_sql_run_token", 0)
        head = '<div style="color:#94a3b8;font-size:11px;font-weight:700;margin-top:4px;">ЭТРН</div>'
        self._sql_badge_etrn = head + '<div><span style="color:#64748b;font-size:12px;">⏳ проверяю…</span></div>'
        self._sql_render_badge()
        query = ("SELECT * FROM [MAPP_Exchange].[dbo].[TransferToRoute] "
                 "WHERE RouteId='%s' AND DestStoreId='%s'" % (route, store))

        def done(columns, rows):
            if token != getattr(self, "_sql_run_token", 0):
                return                                    # уже запущен другой запрос
            if not rows:
                body = '<span style="color:#f8fafc;font-size:14px;font-weight:800;">ЭТРН не подписан</span>'
            else:
                low = [c.lower() for c in columns]
                sts = []
                if "status" in low:
                    k = low.index("status")
                    for r in rows:
                        v = "" if r[k] is None else str(r[k]).strip()
                        if v and v not in sts:
                            sts.append(v)
                body = ('<span style="color:#4ade80;font-size:14px;font-weight:800;">ЭТРН подписан</span>'
                        '<span style="color:#cbd5e1;font-size:12px;">&nbsp;&nbsp;статус: %s</span>'
                        % (_html.escape(", ".join(sts)) if sts else "—"))
            self._sql_badge_etrn = head + "<div>%s</div>" % body
            self._sql_render_badge()

        def failed(msg):
            if token != getattr(self, "_sql_run_token", 0):
                return
            self._sql_badge_etrn = head + ('<div><span style="color:#fbbf24;font-size:12px;">не удалось проверить: %s</span></div>'
                                           % _html.escape(str(msg)[:160]))
            self._sql_render_badge()

        worker = SqlWorker(query, getattr(self, "_sql_server", "CL01SQL"))
        worker.result.connect(done)
        worker.error.connect(failed)
        self._sql_etrn_thread = SqlThread(worker)
        self._sql_etrn_thread.start()

    def _sql_solutions_path(self):
        """Возвращает путь к файлу решений — всегда локальный."""
        return SQL_SOLUTIONS_LOCAL

    def _sql_load_solutions(self):
        """Загружает решения из файла."""
        path = self._sql_solutions_path()
        try:
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
        except Exception as e:
            logging.warning("_sql_load_solutions: %s", e)
        return []

    def _sql_save_solutions(self, solutions):
        """Сохраняет решения в файл."""
        path = self._sql_solutions_path()
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(solutions, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            logging.error("_sql_save_solutions: %s", e)
            return False

    def _sql_find_solution(self, error_text):
        """Определяет решение по тексту ошибки."""
        err_low = error_text.lower()

        # Ошибка: фактическое количество больше планового
        if "фактическое количество подобранного товара больше планового" in err_low:
            nom_match = re.search(
                r"по номенклатуре\s+([^\n]+?)\s+фактическое", error_text, re.IGNORECASE)
            nom = nom_match.group(1).strip() if nom_match else "?"
            self._sql_run_extra_for_box(nom)
            self._sql_pending_nom = nom
            return None

        # Ищем в файле решений на шаре
        for item in self._sql_load_solutions():
            keyword = item.get("keyword", "").lower()
            if keyword and keyword in err_low:
                return item.get("solution", "")

        return "Решения пока нет, сообщи об ошибке Дане @Xyroni"


    def _sql_run_extra_for_box(self, nom):
        """Запускает доп. SQL для получения BoxBarcode по ошибке переброски."""
        import datetime
        date_from = (datetime.date.today() - datetime.timedelta(days=10)).strftime("%Y-%m-%d")
        transfer_id = self._sql_t_order.text().strip()

        query = """
IF OBJECT_ID('tempdb.dbo.#tmpa', 'U') IS NOT NULL DROP TABLE #tmpa

SELECT TransferId, ItemBarcode, BoxBarcode, SUM(qty) as Qty
INTO #tmpa
FROM [MAPP_Exchange].[dbo].[MAPPTransferTaskBoxLine]
WHERE ModifiedAt > '%s'
GROUP BY ItemBarcode, TransferId, BoxBarcode

SELECT a.*, b.BoxBarcode, b.Qty
FROM [MAPP_Exchange].[dbo].[MAPPTransferTaskLine] a
LEFT JOIN #tmpa b ON a.TransferId = b.TransferId AND a.ItemBarcode = b.ItemBarcode
WHERE b.Qty > a.GivenQty
AND a.TransferId = '%s'

DROP TABLE #tmpa
""" % (date_from, transfer_id)

        server = self.config.get("sql_server", "CL01SQL").strip() or "CL01SQL"
        worker = SqlWorker(query, server)
        worker.result.connect(self._sql_on_box_result)
        worker.error.connect(self._sql_on_box_error)
        self._sql_box_thread = SqlThread(worker)
        self._sql_box_thread.start()

    def _sql_on_box_result(self, columns, rows):
        """Получили BoxBarcode — генерируем штрихкод и обновляем решение."""
        nom = getattr(self, '_sql_pending_nom', '?')
        box_barcode = ""

        # Ищем колонку BoxBarcode
        col_idx = next((i for i, c in enumerate(columns)
                        if c.lower() == "boxbarcode"), None)
        if col_idx is not None and rows:
            val = rows[0][col_idx]
            if val:
                box_barcode = str(val).strip()

        self._sql_current_barcode = box_barcode
        self._sql_current_barcode = box_barcode
        solution_text = (
            "Вернитесь к сборке заказа, удалите товар атр.%s и отсканируйте его заново\n\n"
            "ШК короба: %s"
        ) % (nom, box_barcode if box_barcode else "не найден")
        self._sql_solution_lbl.setPlainText(solution_text)

        # Генерируем штрихкод Code-128 и показываем изображение
        self._sql_bc_label.hide()
        if box_barcode:
            try:
                import barcode as _bc
                from barcode.writer import ImageWriter
                import io
                from PIL import Image as _Img

                writer = ImageWriter()
                writer.set_options({
                    "module_height": 12, "text_distance": 2,
                    "quiet_zone": 4, "font_size": 9,
                    "write_text": True
                })
                code128 = _bc.get("code128", box_barcode, writer=writer)
                buf = io.BytesIO()
                code128.write(buf)
                buf.seek(0)
                img = _Img.open(buf).convert("RGB")
                # Масштабируем до удобного размера
                w, h = img.size
                new_w = min(w, 380)
                new_h = int(h * new_w / w)
                img = img.resize((new_w, new_h), _Img.LANCZOS)
                png_buf = io.BytesIO()
                img.save(png_buf, format="PNG")
                png_bytes = png_buf.getvalue()

                from PyQt5.QtCore import QByteArray
                ba = QByteArray(png_bytes)
                pix = QPixmap()
                pix.loadFromData(ba, "PNG")
                if not pix.isNull():
                    self._sql_bc_label.setPixmap(pix)
                    self._sql_bc_label.show()
                    self._sql_bc_row.show()
                else:
                    logging.warning("QPixmap is null after loadFromData")
            except Exception as _e:
                import traceback
                logging.warning("Barcode generation failed: %s\n%s", _e, traceback.format_exc())

        self._sql_solution_wrap.show(); self._sql_fit_content()

    def _sql_copy_solution(self):
        """Копирует текст решения. Штрихкод копируется отдельной кнопкой."""
        try:
            text = self._sql_solution_lbl.toPlainText()
            QApplication.clipboard().setText(text)
        except Exception as e:
            logging.error("_sql_copy_solution error: %s", e)

    def _sql_copy_barcode_image(self):
        """Копирует изображение штрихкода в буфер обмена."""
        try:
            pix = self._sql_bc_label.pixmap()
            if pix and not pix.isNull():
                mime = QMimeData()
                mime.setImageData(pix.toImage())
                QApplication.clipboard().setMimeData(mime)
        except Exception as e:
            logging.error("_sql_copy_barcode_image error: %s", e)

    def _sql_open_solutions_editor(self):
        """Диалог редактирования решений — только для d.pavlov."""
        solutions = self._sql_load_solutions()

        dlg = QDialog(self)
        dlg.setWindowTitle("Редактор решений")
        dlg.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        dlg.setMinimumSize(600, 500)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;border-radius:8px;}"
        )
        lay = QVBoxLayout(dlg); lay.setContentsMargins(16, 16, 16, 16); lay.setSpacing(10)

        # Заголовок
        hdr = QHBoxLayout()
        hdr.addWidget(lbl("⚙️  Решения к ошибкам SQL", "color:#e2e8f0;font-size:14px;font-weight:700;"))
        hdr.addStretch()
        close_btn = QPushButton("✕"); close_btn.setFixedSize(28, 28)
        close_btn.setStyleSheet("QPushButton{background:transparent;color:#64748b;border:none;font-size:14px;}QPushButton:hover{color:#ef4444;}")
        close_btn.clicked.connect(dlg.reject)
        hdr.addWidget(close_btn)
        lay.addLayout(hdr)

        _ss_inp = "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:5px;color:#e2e8f0;font-size:12px;padding:0 8px;}"
        _ss_te  = "QTextEdit{background:#1e2130;border:1px solid #2d3748;border-radius:5px;color:#e2e8f0;font-size:12px;padding:6px;}"

        # Список существующих решений
        list_lbl = lbl("Существующие решения:", "color:#94a3b8;font-size:11px;")
        lay.addWidget(list_lbl)
        sol_list = QListWidget()
        sol_list.setStyleSheet(
            "QListWidget{background:#1e2130;border:1px solid #2d3748;border-radius:5px;color:#e2e8f0;font-size:12px;}"
            "QListWidget::item:selected{background:#3b82f6;}"
            "QListWidget::item:hover{background:#1e2930;}"
        )
        sol_list.setMaximumHeight(150)

        def _refresh_list():
            sol_list.clear()
            for i, item in enumerate(solutions):
                sol_list.addItem("[%d] %s" % (i+1, item.get("keyword", "")[:60]))
        _refresh_list()
        lay.addWidget(sol_list)

        # Кнопка удалить выбранное
        del_btn = QPushButton("🗑  Удалить выбранное")
        del_btn.setFixedHeight(28)
        del_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #ef4444;color:#ef4444;border-radius:5px;font-size:11px;}"
            "QPushButton:hover{background:#2d0d0d;}"
        )
        def _delete_selected():
            idx = sol_list.currentRow()
            if idx >= 0:
                solutions.pop(idx)
                _refresh_list()
        del_btn.clicked.connect(_delete_selected)
        lay.addWidget(del_btn)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background:#2d3748;max-height:1px;border:none;")
        lay.addWidget(sep)

        # Форма добавления нового решения
        lay.addWidget(lbl("Добавить новое решение:", "color:#94a3b8;font-size:11px;"))
        lay.addWidget(lbl("Ключевое слово из ошибки (часть текста):", "color:#64748b;font-size:11px;"))
        kw_edit = QLineEdit(); kw_edit.setFixedHeight(32); kw_edit.setStyleSheet(_ss_inp)
        kw_edit.setPlaceholderText("напр: содержимое импортируемого короба")
        lay.addWidget(kw_edit)
        lay.addWidget(lbl("Текст решения:", "color:#64748b;font-size:11px;"))
        sol_edit = QTextEdit(); sol_edit.setFixedHeight(80); sol_edit.setStyleSheet(_ss_te)
        sol_edit.setPlaceholderText("Вернитесь к сборке заказа и...")
        lay.addWidget(sol_edit)

        add_btn = QPushButton("✚  Добавить")
        add_btn.setFixedHeight(34)
        add_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;border:none;color:#fff;border-radius:6px;font-weight:700;}"
            "QPushButton:hover{background:#2563eb;}"
        )
        def _add_solution():
            kw = kw_edit.text().strip()
            sol = sol_edit.toPlainText().strip()
            if not kw or not sol:
                return
            solutions.append({"keyword": kw, "solution": sol})
            _refresh_list()
            kw_edit.clear(); sol_edit.clear()
        add_btn.clicked.connect(_add_solution)
        lay.addWidget(add_btn)

        # Сохранить и закрыть
        save_btn = QPushButton("💾  Сохранить")
        save_btn.setFixedHeight(36)
        save_btn.setStyleSheet(
            "QPushButton{background:#059669;border:none;color:#fff;border-radius:6px;font-weight:700;font-size:13px;}"
            "QPushButton:hover{background:#10b981;}"
        )
        def _save():
            if self._sql_save_solutions(solutions):
                dlg.accept()
            else:
                QMessageBox.critical(dlg, "Ошибка", "Не удалось сохранить.\nПуть: " + self._sql_solutions_path())
        save_btn.clicked.connect(_save)
        lay.addWidget(save_btn)

        dlg.exec_()

    def _sql_on_box_error(self, msg):
        """Ошибка доп. SQL запроса для BoxBarcode."""
        nom = getattr(self, '_sql_pending_nom', '?')
        solution = (
            "Вернитесь к сборке заказа, удалите товар атр.%s и отсканируйте его заново\n\n"
            "ШК короба: не удалось получить (%s)"
        ) % (nom, msg)
        self._sql_solution_lbl.setPlainText(solution)
        self._sql_solution_wrap.show(); self._sql_fit_content()

    def _sql_on_error(self, msg):
        self._sql_task_badge.hide()
        self._sql_run_btn.setEnabled(True)
        self._sql_status_lbl.setText("❌ " + msg)
        _pet_notify_error("sql")
        self._sql_result_wrap.hide(); self._sql_fit_content()
        self._sql_solution_wrap.hide(); self._sql_fit_content()


    def show_error(self, msg):
        self.error_lbl.setText("⚠️  " + msg)
        if msg:
            _pet_notify_error("shop")



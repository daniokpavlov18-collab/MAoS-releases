# -*- coding: utf-8 -*-
# MAoS · модуль «mw_ping_scan_pc» — главное окно: вкладки «Пинг», «Сканер», «ПК».
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwPingScanPc:
    """Часть MainWindow (вкладки «Пинг», «Сканер», «ПК»). Методы работают как методы главного окна."""



    def _tab_ping(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(10)

        # ── Кнопки пинга магазина ────────────────────────────────────
        bl = QHBoxLayout(); bl.setSpacing(8)
        self.ping_btn = QPushButton("📡  Пинг rt{num} (4 пакета)".replace("{num}", ""))
        self.ping_btn.setFixedHeight(42)
        self.ping_btn.clicked.connect(lambda: self.do_ping(continuous=False))
        self.ping_cont_btn = QPushButton("🔁  Непрерывный пинг rt{num}".replace("{num}", ""))
        self.ping_cont_btn.setFixedHeight(42)
        self.ping_cont_btn.clicked.connect(lambda: self.do_ping(continuous=True))
        bl.addWidget(self.ping_btn, 2); bl.addWidget(self.ping_cont_btn, 2)
        lay.addLayout(bl)

        # ── Пинг по IP ───────────────────────────────────────────────
        ip_row = QHBoxLayout(); ip_row.setSpacing(8)
        ip_row.addWidget(lbl("IP:", "color:#64748b;font-size:13px;"))
        self.ping_ip_input = QLineEdit()
        self.ping_ip_input.setPlaceholderText("Введи IP или hostname")
        self.ping_ip_input.setFixedHeight(36)
        self.ping_ip_input.setObjectName("pingIpInput")
        self.ping_ip_input.returnPressed.connect(lambda: self.do_ping_ip(continuous=False))
        self.ping_ip_btn = QPushButton("📡  Пинг")
        self.ping_ip_btn.setFixedHeight(36); self.ping_ip_btn.setFixedWidth(90)
        self.ping_ip_btn.clicked.connect(lambda: self.do_ping_ip(continuous=False))
        self.ping_ip_cont_btn = QPushButton("🔁  -t")
        self.ping_ip_cont_btn.setFixedHeight(36); self.ping_ip_cont_btn.setFixedWidth(70)
        self.ping_ip_cont_btn.clicked.connect(lambda: self.do_ping_ip(continuous=True))
        ip_row.addWidget(self.ping_ip_input, 1)
        ip_row.addWidget(self.ping_ip_btn)
        ip_row.addWidget(self.ping_ip_cont_btn)
        lay.addLayout(ip_row)

        # ── Подсказка когда нет активных пингов ─────────────────────
        hint_w = QWidget()
        hint_w.setStyleSheet("background:transparent;")
        hl = QVBoxLayout(hint_w); hl.setContentsMargins(0, 30, 0, 0); hl.setSpacing(0)
        hl.addStretch(1)

        ico = QLabel("📡")
        ico.setAlignment(Qt.AlignHCenter)
        ico.setStyleSheet("font-size:44px;background:transparent;border:none;")
        hl.addWidget(ico); hl.addSpacing(14)

        t1 = QLabel("Нет активных пингов")
        t1.setAlignment(Qt.AlignHCenter)
        t1.setStyleSheet("color:#e2e8f0;font-size:16px;font-weight:700;"
                         "background:transparent;border:none;")
        hl.addWidget(t1); hl.addSpacing(6)

        t2 = QLabel("Введи номер магазина и нажми «Пинг»\nили введи IP вручную")
        t2.setAlignment(Qt.AlignHCenter)
        t2.setStyleSheet("color:#475569;font-size:12px;background:transparent;border:none;")
        hl.addWidget(t2); hl.addSpacing(28)

        cards_row = QHBoxLayout(); cards_row.setSpacing(12); cards_row.addStretch()
        for icon, title, desc in [
            ("🏠", "Внутренний IP",
             "rt{номер}.kari.com\nПинг внутри сети магазина\nПоказывает связь по локалке"),
            ("🌐", "Внешний IP",
             "Публичный IP магазина\nПоказывает доступность извне\nОтображает потери пакетов"),
        ]:
            card = QWidget()
            card.setStyleSheet(
                "QWidget{background:rgba(255,255,255,0.04);"
                "border:1px solid rgba(255,255,255,0.08);border-radius:10px;}")
            card.setFixedWidth(210)
            cl = QVBoxLayout(card); cl.setContentsMargins(14, 12, 14, 12); cl.setSpacing(5)
            ci = QLabel(icon)
            ci.setStyleSheet("font-size:22px;background:transparent;border:none;")
            ct = QLabel(title)
            ct.setStyleSheet("color:#e2e8f0;font-size:13px;font-weight:700;"
                             "background:transparent;border:none;")
            cd = QLabel(desc)
            cd.setStyleSheet("color:#475569;font-size:11px;background:transparent;border:none;")
            cd.setWordWrap(True)
            cl.addWidget(ci); cl.addWidget(ct); cl.addWidget(cd)
            cards_row.addWidget(card)
        cards_row.addStretch()
        hl.addLayout(cards_row)
        hl.addStretch(2)

        self._ping_hint = hint_w
        lay.addWidget(hint_w, 1)

        # ── Вкладки пинга ────────────────────────────────────────────
        self.ping_tabs = QTabWidget()
        self.ping_tabs.setTabBar(WideTextTabBar())
        self.ping_tabs.setTabsClosable(True)
        self.ping_tabs.tabCloseRequested.connect(self._close_ping_tab)
        self.ping_tabs.hide()
        # Иначе Qt обрезает текст вкладки "...", если все вкладки не влезают
        # в видимую область — вместо этого показываем стрелки прокрутки.
        self.ping_tabs.tabBar().setElideMode(Qt.ElideNone)
        self.ping_tabs.tabBar().setExpanding(False)
        self.ping_tabs.tabBar().setUsesScrollButtons(True)
        self.ping_tabs.tabBar().setMovable(True)            # вкладки пингов можно менять местами
        # кружок «пингуется / нет» слева от названия; иконка выше кружка — чтобы опустить его
        # на уровень крестика (Qt ставит иконку по центру, а крестик сидит чуть ниже центра)
        self.ping_tabs.setIconSize(QSize(14, 18))
        self.ping_tabs.setStyleSheet(
            "QTabWidget::pane{border:none;background:transparent;padding:0;}"
            "QTabBar{background:transparent;}"
            "QTabBar::tab{background:rgba(255,255,255,0.06);color:#94a3b8;"
            "padding:5px 14px;border-radius:6px 6px 0 0;margin-right:3px;"
            "font-size:12px;min-width:90px;border-bottom:2px solid transparent;}"
            "QTabBar::tab:selected{background:rgba(255,255,255,0.12);color:#ffffff;"
            "font-weight:700;border-bottom:2px solid #3b82f6;}"
            "QTabBar::tab:hover{background:rgba(255,255,255,0.09);color:#e2e8f0;}"
        )
        lay.addWidget(self.ping_tabs, 1)
        return w

    def _make_ping_tab_widget(self, single_host=False):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(4, 4, 4, 4); lay.setSpacing(6)
        top = QHBoxLayout()
        status_int = lbl("", "font-size:12px;font-weight:700;")
        status_ext = lbl("", "font-size:12px;font-weight:700;")
        stop_btn = QPushButton("⏹  Стоп")
        stop_btn.setFixedHeight(32); stop_btn.setFixedWidth(90); stop_btn.setEnabled(False)
        top.addWidget(status_int, 1)
        if not single_host: top.addWidget(status_ext, 1)
        top.addWidget(stop_btn)
        lay.addLayout(top)
        or_ = QHBoxLayout(); or_.setSpacing(8)
        ic = QVBoxLayout()
        int_hdr = QHBoxLayout()
        int_hdr.addWidget(lbl("🏠 Внутренний" if not single_host else "📡 Пинг",
                              "color:#94a3b8;font-size:11px;font-weight:600;"))
        int_hdr.addStretch()
        int_stats = lbl("", "color:#64748b;font-size:11px;")
        int_hdr.addWidget(int_stats)
        ic.addLayout(int_hdr)
        out_int = QTextEdit(); out_int.setReadOnly(True); out_int.setObjectName("console")
        out_int.document().setMaximumBlockCount(PING_LOG_MAX_LINES)
        ic.addWidget(out_int)
        or_.addLayout(ic, 1)
        out_ext = None
        ext_stats = lbl("", "color:#64748b;font-size:11px;")
        if not single_host:
            ec = QVBoxLayout()
            ext_hdr = QHBoxLayout()
            ext_hdr.addWidget(lbl("🌐 Внешний", "color:#94a3b8;font-size:11px;font-weight:600;"))
            ext_hdr.addStretch(); ext_hdr.addWidget(ext_stats)
            ec.addLayout(ext_hdr)
            out_ext = QTextEdit(); out_ext.setReadOnly(True); out_ext.setObjectName("console")
            out_ext.document().setMaximumBlockCount(PING_LOG_MAX_LINES)
            ec.addWidget(out_ext)
            or_.addLayout(ec, 1)
        lay.addLayout(or_, 1)
        w._status_int = status_int; w._status_ext = status_ext; w._stop_btn = stop_btn
        w._out_int = out_int; w._out_ext = out_ext
        w._int_stats = int_stats; w._ext_stats = ext_stats
        w._sent_int = 0; w._recv_int = 0; w._sent_ext = 0; w._recv_ext = 0
        w._was_failing_int = False; w._was_failing_ext = False
        return w

    # ── Вкладка Сканер ────────────────────────────────────────────────
    def _tab_scan(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 10, 0, 0); lay.setSpacing(8)

        # Диапазон скрыт — определяется автоматически (1-254)
        self.scan_start = QLineEdit("1"); self.scan_start.hide()
        self.scan_end   = QLineEdit("254"); self.scan_end.hide()
        self.scan_count_lbl = lbl("", "color:#64748b;font-size:12px;")
        lay.addWidget(self.scan_count_lbl)
        bl = QHBoxLayout(); bl.setSpacing(8)
        self.scan_btn = QPushButton("🔭  Начать сканирование")
        self.scan_btn.setFixedHeight(42); self.scan_btn.clicked.connect(self.do_scan)
        self.scan_stop_btn = QPushButton("⏹  Остановить")
        self.scan_stop_btn.setFixedHeight(42); self.scan_stop_btn.setEnabled(False)
        self.scan_stop_btn.clicked.connect(self.stop_scan)
        bl.addWidget(self.scan_btn, 2); bl.addWidget(self.scan_stop_btn, 1)
        lay.addLayout(bl)
        self.scan_status = lbl("", "color:#64748b;font-size:12px;")
        lay.addWidget(self.scan_status)
        # ── Подсказка когда нет результатов ─────────────────────────
        scan_hint = QWidget()
        scan_hint.setStyleSheet("background:transparent;")
        shl = QVBoxLayout(scan_hint); shl.setContentsMargins(0, 20, 0, 0); shl.setSpacing(0)
        shl.addStretch(1)

        sico = QLabel("🔭")
        sico.setAlignment(Qt.AlignHCenter)
        sico.setStyleSheet("font-size:44px;background:transparent;border:none;")
        shl.addWidget(sico); shl.addSpacing(14)

        st1 = QLabel("Сканер сети магазина")
        st1.setAlignment(Qt.AlignHCenter)
        st1.setStyleSheet("color:#e2e8f0;font-size:16px;font-weight:700;"
                          "background:transparent;border:none;")
        shl.addWidget(st1); shl.addSpacing(6)

        st2 = QLabel("Введи номер магазина и нажми «Начать сканирование»\nДиапазон определяется автоматически (1–254)")
        st2.setAlignment(Qt.AlignHCenter)
        st2.setStyleSheet("color:#475569;font-size:12px;background:transparent;border:none;")
        shl.addWidget(st2); shl.addSpacing(28)

        # Карточки с пояснением
        scards = QHBoxLayout(); scards.setSpacing(12); scards.addStretch()
        for _ico, _ttl, _dsc in [
            ("🖥️", "Находит ПК", "Ищет компьютеры по hostname\ntp{номер}-1, tp{номер}-2..."),
            ("📷", "Находит камеры", "Определяет видеорегистраторы\nи IP-камеры в сети"),
            ("🖨️", "Другие устройства", "Принтеры, кассы, терминалы\nи прочее оборудование"),
            ("🖱️", "Пинг устройства", "Зажми Ctrl и кликни ЛКМ\nна любое устройство в списке"),
        ]:
            _card = QWidget()
            _card.setStyleSheet(
                "QWidget{background:rgba(255,255,255,0.04);"
                "border:1px solid rgba(255,255,255,0.08);border-radius:10px;}")
            _card.setFixedWidth(180)
            _cl = QVBoxLayout(_card); _cl.setContentsMargins(14, 12, 14, 12); _cl.setSpacing(5)
            _ci = QLabel(_ico); _ci.setStyleSheet("font-size:22px;background:transparent;border:none;")
            _ct = QLabel(_ttl); _ct.setStyleSheet(
                "color:#e2e8f0;font-size:13px;font-weight:700;background:transparent;border:none;")
            _cd = QLabel(_dsc); _cd.setStyleSheet(
                "color:#475569;font-size:11px;background:transparent;border:none;")
            _cd.setWordWrap(True)
            _cl.addWidget(_ci); _cl.addWidget(_ct); _cl.addWidget(_cd)
            scards.addWidget(_card)
        scards.addStretch()
        shl.addLayout(scards)
        shl.addStretch(2)

        self._scan_hint = scan_hint
        lay.addWidget(scan_hint, 1)

        # ── Вкладки результатов ───────────────────────────────────────
        self.scan_tabs = QTabWidget()
        self.scan_tabs.setTabBar(WideTextTabBar())
        self.scan_tabs.setTabsClosable(True)
        self.scan_tabs.tabCloseRequested.connect(self._close_scan_tab)
        self.scan_tabs.hide()
        self.scan_tabs.tabBar().setElideMode(Qt.ElideNone)
        self.scan_tabs.tabBar().setExpanding(False)
        self.scan_tabs.tabBar().setUsesScrollButtons(True)
        self.scan_tabs.setStyleSheet(
            "QTabWidget::pane{border:none;background:transparent;padding:0;}"
            "QTabBar{background:transparent;}"
            "QTabBar::tab{background:rgba(255,255,255,0.06);color:#94a3b8;"
            "padding:5px 14px;border-radius:6px 6px 0 0;margin-right:3px;"
            "font-size:12px;min-width:90px;border-bottom:2px solid transparent;}"
            "QTabBar::tab:selected{background:rgba(255,255,255,0.12);color:#ffffff;"
            "font-weight:700;border-bottom:2px solid #3b82f6;}"
            "QTabBar::tab:hover{background:rgba(255,255,255,0.09);color:#e2e8f0;}"
        )
        lay.addWidget(self.scan_tabs, 1)
        self._scan_tables = {}
        return w

    # ── Вкладка ПК ────────────────────────────────────────────────────
    def _tab_pc(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(10)

        self.pc_title_lbl = lbl("", "color:#64748b;font-size:11px;font-weight:700;")
        lay.addWidget(self.pc_title_lbl)

        # ── Карточки HOSTNAME / IP / СТАТУС ─────────────────────────────
        info_row = QHBoxLayout(); info_row.setSpacing(16)

        h_w = QWidget()
        h_w.setStyleSheet("QWidget{background:#1e2130;border:1px solid #2d3748;border-radius:8px;}")
        self._pc_hw = h_w
        h_l = QVBoxLayout(h_w); h_l.setContentsMargins(14, 10, 14, 10); h_l.setSpacing(2)
        h_l.addWidget(lbl("🖥️  HOSTNAME", "color:#64748b;font-size:10px;font-weight:700;letter-spacing:1px;"))
        self.pc_hostname_lbl = lbl("—", "color:#f1f5f9;font-size:16px;font-weight:700;font-family:Consolas,monospace;")
        h_l.addWidget(self.pc_hostname_lbl)
        info_row.addWidget(h_w, 1)

        ip_w = QWidget()
        ip_w.setStyleSheet("QWidget{background:#1e2130;border:1px solid #2d3748;border-radius:8px;}")
        self._pc_ipw = ip_w
        ip_l = QVBoxLayout(ip_w); ip_l.setContentsMargins(14, 10, 14, 10); ip_l.setSpacing(2)
        ip_l.addWidget(lbl("🌐  IP АДРЕС", "color:#64748b;font-size:10px;font-weight:700;letter-spacing:1px;"))
        self.pc_ip_lbl = lbl("—", "color:#f1f5f9;font-size:16px;font-weight:700;font-family:Consolas,monospace;")
        ip_l.addWidget(self.pc_ip_lbl)
        info_row.addWidget(ip_w, 1)

        st_w = QWidget()
        st_w.setStyleSheet("QWidget{background:#1e2130;border:1px solid #2d3748;border-radius:8px;}")
        self._pc_stw = st_w
        st_l = QVBoxLayout(st_w); st_l.setContentsMargins(14, 10, 14, 10); st_l.setSpacing(2)
        st_l.addWidget(lbl("📶  СТАТУС", "color:#64748b;font-size:10px;font-weight:700;letter-spacing:1px;"))
        self.pc_status_lbl = lbl("—", "color:#64748b;font-size:16px;font-weight:700;")
        st_l.addWidget(self.pc_status_lbl)
        info_row.addWidget(st_w, 1)

        lay.addLayout(info_row)

        # ── Основной блок: кнопки слева + инфо-панель справа ────────────
        body_row = QHBoxLayout(); body_row.setSpacing(10)

        # ── Левая колонка кнопок ─────────────────────────────────────────
        _btn_col_ss = (
            "QPushButton{background:#1e2130;border:none;"
            "color:#cbd5e1;border-radius:6px;font-size:12px;font-weight:600;"
            "padding:0 12px;text-align:left;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
            "QPushButton:disabled{color:#334155;border-color:#1e2130;}"
        )

        left_col = QWidget()
        left_col.setFixedWidth(180)
        left_lay = QVBoxLayout(left_col)
        left_lay.setContentsMargins(0, 0, 0, 0); left_lay.setSpacing(6)

        self.pc_rms_btn = QPushButton("🖥️  Подключиться")
        self.pc_rms_btn.setFixedHeight(38)
        self.pc_rms_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;border:1px solid #3b82f6;"
            "color:#fff;border-radius:6px;font-weight:700;font-size:12px;"
            "padding:0 12px;text-align:left;}"
            "QPushButton:hover{background:#2563eb;}"
        )
        self.pc_rms_btn.clicked.connect(self._pc_connect_rms)
        self._rms_anim_timer = None
        self._rms_anim_step  = 0

        self.pc_ping_cont_btn = QPushButton("🔁  Пинг")
        self.pc_ping_cont_btn.setFixedHeight(38)
        self.pc_ping_cont_btn.setStyleSheet(_btn_col_ss)
        self.pc_ping_cont_btn.clicked.connect(lambda: self._pc_do_ping(continuous=True))

        self.pc_ping_stop_btn = QPushButton("⏹  Стоп пинга")
        self.pc_ping_stop_btn.setFixedHeight(38)
        self.pc_ping_stop_btn.setEnabled(False)
        self.pc_ping_stop_btn.setStyleSheet(_btn_col_ss)
        self.pc_ping_stop_btn.clicked.connect(self._pc_stop_ping)

        self.pc_logs_btn = QPushButton("📄  Логи Cubic")
        self.pc_logs_btn.setFixedHeight(38)
        self.pc_logs_btn.setStyleSheet(_btn_col_ss)
        self.pc_logs_btn.clicked.connect(self._pc_open_logs)

        self.pc_diag_btn = QPushButton("🔧  Диагностика")
        self.pc_diag_btn.setFixedHeight(38)
        self.pc_diag_btn.setToolTip("Проверить доступность WinRM на удалённом ПК")
        self.pc_diag_btn.setStyleSheet(_btn_col_ss)
        self.pc_diag_btn.clicked.connect(self._pc_run_diag)



        left_lay.addWidget(self.pc_rms_btn)
        left_lay.addWidget(self.pc_ping_cont_btn)
        left_lay.addWidget(self.pc_ping_stop_btn)
        left_lay.addWidget(self.pc_logs_btn)
        left_lay.addWidget(self.pc_diag_btn)
        left_lay.addStretch()

        body_row.addWidget(left_col)

        # ── Правая инфо-панель ───────────────────────────────────────────
        right_panel = QWidget()
        right_panel.setStyleSheet(
            "QWidget#pcRightPanel{background:#0f1117;border:1px solid #2d3748;border-radius:8px;}"
        )
        right_panel.setObjectName("pcRightPanel")
        right_lay = QVBoxLayout(right_panel)
        right_lay.setContentsMargins(10, 8, 10, 8); right_lay.setSpacing(4)

        # Заголовок с переключателем режимов Пинг / Логи
        info_hdr = QHBoxLayout(); info_hdr.setSpacing(6)

        self._pc_mode_ping_btn = QPushButton("📟 Пинг")
        self._pc_mode_ping_btn.setCheckable(True)
        self._pc_mode_ping_btn.setChecked(True)
        self._pc_mode_ping_btn.setFixedHeight(24)
        _mode_ss = (
            "QPushButton{background:#1e2130;border:none;color:#64748b;"
            "border-radius:4px;font-size:11px;font-weight:600;padding:0 8px;}"
            "QPushButton:checked{background:#1d4ed8;border-color:#3b82f6;color:#fff;}"
            "QPushButton:hover{background:#2d3748;color:#e2e8f0;}"
        )
        self._pc_mode_ping_btn.setStyleSheet(_mode_ss)

        self._pc_mode_log_btn = QPushButton("📄 Логи")
        self._pc_mode_log_btn.setCheckable(True)
        self._pc_mode_log_btn.setFixedHeight(24)
        self._pc_mode_log_btn.setStyleSheet(_mode_ss)

        # Выбор файла лога (показывается только в режиме логов)
        self._pc_log_file_combo = __import__('PyQt5.QtWidgets', fromlist=['QComboBox']).QComboBox()
        self._pc_log_file_combo.setFixedHeight(24)
        self._pc_log_file_combo.setFixedWidth(100)
        self._pc_log_file_combo.setStyleSheet(
            "QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:4px;"
            "color:#e2e8f0;font-size:11px;padding:0 4px;}"
            "QComboBox::drop-down{border:none;width:16px;}"
            "QAbstractItemView{background:#1e2130;color:#e2e8f0;"
            "selection-background-color:#3b82f6;border:1px solid #2d3748;}"
        )
        for _lf in ["WS","play","net","music","common","diag","app","api"]:
            self._pc_log_file_combo.addItem(_lf)
        self._pc_log_file_combo.setVisible(False)

        self._pc_log_refresh_btn = QPushButton("🔄")
        self._pc_log_refresh_btn.setFixedSize(24, 24)
        self._pc_log_refresh_btn.setToolTip("Обновить лог")
        self._pc_log_refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
            "border-radius:4px;font-size:12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        self._pc_log_refresh_btn.setVisible(False)
        self._pc_log_refresh_btn.clicked.connect(self._pc_load_log)

        info_hdr.addWidget(self._pc_mode_ping_btn)
        info_hdr.addWidget(self._pc_mode_log_btn)
        info_hdr.addWidget(self._pc_log_file_combo)
        info_hdr.addWidget(self._pc_log_refresh_btn)
        info_hdr.addStretch()
        self.pc_ping_stats = lbl("", "color:#64748b;font-size:11px;")
        info_hdr.addWidget(self.pc_ping_stats)
        right_lay.addLayout(info_hdr)

        # Стек: подсказка / консоль пинга / вывод лога
        self._pc_stack = __import__('PyQt5.QtWidgets', fromlist=['QStackedWidget']).QStackedWidget()
        self._pc_stack.setStyleSheet("background:transparent;")

        # Подсказка (index 0)
        pc_hint = QWidget(); pc_hint.setStyleSheet("background:transparent;")
        phl = QVBoxLayout(pc_hint); phl.setContentsMargins(0, 20, 0, 0); phl.setSpacing(0)
        phl.addStretch(1)
        phi = QLabel("🖥️"); phi.setAlignment(Qt.AlignHCenter)
        phi.setStyleSheet("font-size:40px;background:transparent;border:none;")
        phl.addWidget(phi); phl.addSpacing(12)
        pht = QLabel("Введи номер магазина и нажми «Подключиться»")
        pht.setAlignment(Qt.AlignHCenter)
        pht.setStyleSheet("color:#e2e8f0;font-size:14px;font-weight:700;"
                          "background:transparent;border:none;")
        phl.addWidget(pht); phl.addSpacing(6)
        phs = QLabel("Или нажми «Пинг» чтобы проверить доступность ПК")
        phs.setAlignment(Qt.AlignHCenter)
        phs.setStyleSheet("color:#475569;font-size:12px;background:transparent;border:none;")
        phl.addWidget(phs); phl.addSpacing(24)

        pc_cards = QHBoxLayout(); pc_cards.setSpacing(10); pc_cards.addStretch()
        for _ico, _ttl, _dsc in [
            ("🔌", "Подключиться", "RMS — удалённый рабочий стол\nдля управления ПК магазина"),
            ("🔄", "Сброс сессии", "Сбрасывает зависшую\nRMS-сессию пользователя"),
            ("📄", "Логи Cubic", "Просмотр логов кассовой\nпрограммы Cubic"),
            ("🩺", "Диагностика", "Проверка системы:\nдиск, память, процессор"),
        ]:
            _c = QWidget()
            _c.setStyleSheet("QWidget{background:rgba(255,255,255,0.04);"
                             "border:1px solid rgba(255,255,255,0.08);border-radius:10px;}")
            _c.setFixedWidth(160)
            _cl = QVBoxLayout(_c); _cl.setContentsMargins(12, 10, 12, 10); _cl.setSpacing(4)
            _ci = QLabel(_ico); _ci.setStyleSheet("font-size:20px;background:transparent;border:none;")
            _ct = QLabel(_ttl); _ct.setStyleSheet(
                "color:#e2e8f0;font-size:12px;font-weight:700;background:transparent;border:none;")
            _cd = QLabel(_dsc); _cd.setStyleSheet(
                "color:#475569;font-size:11px;background:transparent;border:none;")
            _cd.setWordWrap(True)
            _cl.addWidget(_ci); _cl.addWidget(_ct); _cl.addWidget(_cd)
            pc_cards.addWidget(_c)
        pc_cards.addStretch()
        phl.addLayout(pc_cards)
        phl.addStretch(2)
        self._pc_stack.addWidget(pc_hint)        # index 0 — подсказка

        self.pc_console = QTextEdit()
        self.pc_console.setReadOnly(True)
        self.pc_console.setObjectName("console")

        self._pc_log_view = QTextEdit()
        self._pc_log_view.setReadOnly(True)
        self._pc_log_view.setObjectName("console")

        self._pc_stack.addWidget(self.pc_console)    # index 1 — пинг
        self._pc_stack.addWidget(self._pc_log_view)  # index 2 — логи
        right_lay.addWidget(self._pc_stack, 1)

        def _switch_to_ping():
            self._pc_mode_ping_btn.setChecked(True)
            self._pc_mode_log_btn.setChecked(False)
            self._pc_stack.setCurrentIndex(1)
            self._pc_log_file_combo.setVisible(False)
            self._pc_log_refresh_btn.setVisible(False)

        def _switch_to_log():
            self._pc_mode_log_btn.setChecked(True)
            self._pc_mode_ping_btn.setChecked(False)
            self._pc_stack.setCurrentIndex(2)
            self._pc_log_file_combo.setVisible(True)
            self._pc_log_refresh_btn.setVisible(True)
            self._pc_load_log()

        self._pc_mode_ping_btn.clicked.connect(_switch_to_ping)
        self._pc_mode_log_btn.clicked.connect(_switch_to_log)
        self._pc_log_file_combo.currentTextChanged.connect(lambda _: self._pc_load_log())

        body_row.addWidget(right_panel, 1)
        lay.addLayout(body_row, 1)

        lay.addWidget(lbl(
            "💡Пица, п*рно и Ютуб будут добавлены в обновлении 35.12.51",
            "color:#334155;font-size:11px;"
        ))

        # Заглушки чтобы не ломать остальной код
        self.pc_ping_btn = QPushButton()
        self.pc_copy_btn = QPushButton()

        w._sent = 0
        w._recv = 0
        w._was_failing = False
        self._pc_tab_widget = w
        return w

    def _pc_refresh(self, num):
        hostname = "tp%s-1" % num
        self.pc_title_lbl.setText("🖥️  ПК МАГАЗИНА " + num)
        self.pc_hostname_lbl.setText(hostname)
        self.pc_ip_lbl.setText("…")
        self._pc_stack.setCurrentIndex(0)  # показать подсказку
        self.pc_ip_lbl.setStyleSheet("color:#64748b;font-size:16px;font-weight:700;font-family:Consolas,monospace;")
        self.pc_status_lbl.setText("—")
        self.pc_status_lbl.setStyleSheet("color:#64748b;font-size:16px;font-weight:700;")

        import concurrent.futures as _cf
        ex = _cf.ThreadPoolExecutor(max_workers=1)

        def _resolve():
            try:
                return socket.gethostbyname(hostname)
            except Exception:
                return "не найден"

        def _done(f):
            ip = f.result()
            self.pc_ip_lbl.setText(ip)
            if ip != "не найден":
                self.pc_ip_lbl.setStyleSheet(
                    "color:#f1f5f9;font-size:16px;font-weight:700;font-family:Consolas,monospace;"
                )
            else:
                self.pc_ip_lbl.setStyleSheet("color:#ef4444;font-size:16px;font-weight:700;")

        ex.submit(_resolve).add_done_callback(_done)
        ex.shutdown(wait=False)

    def _pc_do_ping(self, continuous=False):
        num = self.shop_input.text().strip()
        if not num:
            self.show_error("Введи номер магазина"); return
        hostname = "tp%s-1" % num
        self._pc_stop_ping()
        self.pc_console.clear()
        tw = self._pc_tab_widget
        tw._sent = 0
        tw._recv = 0
        tw._was_failing = False
        self.pc_ping_stats.setText("")
        self.pc_status_lbl.setText("⏳ Пингую…")
        self.pc_status_lbl.setStyleSheet("color:#f59e0b;font-size:16px;font-weight:700;")
        self.pc_ping_stop_btn.setEnabled(True)

        worker = PingWorker(hostname, None, continuous=continuous, single_host=True)
        thread = PingThread(worker)
        self._pc_ping_worker = worker
        self._pc_ping_thread = thread

        def on_line(line):
            self.pc_console.append(line)
            self.pc_console.verticalScrollBar().setValue(
                self.pc_console.verticalScrollBar().maximum()
            )
            line_up = line.upper()
            is_ok   = "TTL=" in line_up
            is_fail = any(x in line_up for x in (
                "ПРЕВЫШЕН", "REQUEST", "НЕДОСТУПЕН", "TIMED OUT", "UNREACHABLE"
            ))
            if is_ok:
                tw._sent += 1; tw._recv += 1
                self.pc_status_lbl.setText("🟢  Доступен")
                self.pc_status_lbl.setStyleSheet("color:#22c55e;font-size:16px;font-weight:700;")
                tw._was_failing = False
            elif is_fail:
                tw._sent += 1
                self.pc_status_lbl.setText("🔴  Нет ответа")
                self.pc_status_lbl.setStyleSheet("color:#ef4444;font-size:16px;font-weight:700;")
                tw._was_failing = True
            loss = 0 if tw._sent == 0 else int((1 - tw._recv / tw._sent) * 100)
            self.pc_ping_stats.setText("↑%d  ↓%d  loss:%d%%" % (tw._sent, tw._recv, loss))

        def on_done(int_ok, ext_ok):
            self.pc_ping_stop_btn.setEnabled(False)
            if int_ok:
                self.pc_status_lbl.setText("✅  Доступен")
                self.pc_status_lbl.setStyleSheet("color:#22c55e;font-size:16px;font-weight:700;")
            else:
                self.pc_status_lbl.setText("❌  Недоступен")
                self.pc_status_lbl.setStyleSheet("color:#ef4444;font-size:16px;font-weight:700;")
            s = tw._sent; r = tw._recv
            lost = s - r
            loss = 0 if s == 0 else int((1 - r / s) * 100)
            self.pc_console.append("")
            self.pc_console.append("─── Статистика Ping ───")
            self.pc_console.append(
                "Пакетов: отправлено = %d, получено = %d, потеряно = %d (%d%% потерь)"
                % (s, r, lost, loss)
            )

        worker.line_int.connect(on_line)
        worker.done.connect(on_done)
        thread.start()

    def _pc_stop_ping(self):
        w = getattr(self, '_pc_ping_worker', None)
        t = getattr(self, '_pc_ping_thread', None)
        if w:
            w.stop()
        if t and t.isRunning():
            t.quit()
            if not t.wait(2000):
                t.terminate()
                t.wait(500)
        self._pc_ping_worker = None
        self._pc_ping_thread = None
        self.pc_ping_stop_btn.setEnabled(False)

    CUBIC_LOG_DIR   = r"C:\Program Files\Cubic Music Player\log"
    CUBIC_LOG_FILES = ["WS","play","net","music","common","diag","app","api"]
    RMS_PASSWORDS   = ["sg124r3r", "12345678"]
    CUBIC_LOG_TAIL  = 300
    PC_ADMIN_USER   = "tpuser"
    PC_ADMIN_PASS   = "VguaEccEii76"

    def _pc_open_logs(self):
        """Переключает правую панель в режим логов."""
        self._achv_track("cubic_logs_read")
        self._pc_mode_log_btn.setChecked(True)
        self._pc_mode_ping_btn.setChecked(False)
        self._pc_stack.setCurrentIndex(2)
        self._pc_log_file_combo.setVisible(True)
        self._pc_log_refresh_btn.setVisible(True)
        self._pc_load_log()

    def _pc_run_diag(self):
        """Проверяет наличие RMS и пинг хоста — без реального подключения."""
        num = self.shop_input.text().strip()
        if not num:
            self._pc_log_view.setPlainText("⚠  Введи номер магазина")
            return
        hostname = "tp%s-1" % num
        self._pc_mode_log_btn.setChecked(True)
        self._pc_mode_ping_btn.setChecked(False)
        self._pc_stack.setCurrentIndex(2)
        self._pc_log_file_combo.setVisible(True)
        self._pc_log_refresh_btn.setVisible(True)

        lines = ["=== ДИАГНОСТИКА для %s ===" % hostname, ""]

        # 1. RMS exe
        lines.append("1. RMS Viewer (rutview.exe):")
        import shutil as _sh
        exe = self.RMS_EXE
        if not os.path.exists(exe):
            found = _sh.which("rutview.exe")
            if found:
                exe = found
        if os.path.exists(exe):
            lines.append("   ✅ Найден: %s" % exe)
        else:
            lines.append("   ❌ Не найден: %s" % self.RMS_EXE)
            lines.append("   Установи RMS Viewer или положи rutview.exe рядом с программой")
        lines.append("")

        # 2. Доступ к c$ удалённого ПК
        lines.append("2. Подключение к c$ (%s):" % hostname)
        try:
            unc_share = r"\\%s\c$" % hostname
            net_cmd = 'net use "%s" /user:%s\\%s %s' % (
                unc_share, hostname, self.PC_ADMIN_USER, self.PC_ADMIN_PASS
            )
            r2 = subprocess.run(
                net_cmd, shell=True, capture_output=True,
                creationflags=NO_WINDOW, encoding="cp866", errors="replace", timeout=10
            )
            if r2.returncode == 0 or "уже подключен" in r2.stdout or "already" in r2.stdout.lower():
                lines.append("   ✅ c$ доступен")
                subprocess.run('net use "%s" /delete /yes' % unc_share,
                               shell=True, capture_output=True, creationflags=NO_WINDOW, timeout=15)
            else:
                lines.append("   ❌ Ошибка: %s" % r2.stdout.strip())
        except Exception as e:
            lines.append("   ❌ %s" % e)
        lines.append("")

        # 3. Пинг хоста
        lines.append("3. Пинг %s:" % hostname)
        try:
            r = subprocess.run(
                ["ping", "-n", "1", "-w", "2000", hostname],
                capture_output=True, text=True, timeout=5,
                creationflags=NO_WINDOW, encoding="cp866", errors="replace"
            )
            if r.returncode == 0:
                lines.append("   ✅ ПК доступен")
            else:
                lines.append("   ❌ ПК не пингуется — проверь что магазин онлайн")
        except Exception as e:
            lines.append("   ❌ %s" % e)
        lines.append("")
        lines.append("Если всё ✅ — нажми «📄 Логи Cubic» для теста реального чтения.")

        self._pc_log_view.setPlainText("\n".join(lines))

    def _pc_load_log(self):
        """Читает лог с удалённого ПК напрямую через c$ и показывает в окне."""
        num = self.shop_input.text().strip()
        if not num:
            self._pc_log_view.setPlainText("⚠  Введи номер магазина")
            return
        hostname = "tp%s-1" % num
        log_name = self._pc_log_file_combo.currentText()

        self._pc_log_view.setPlainText(
            "⏳  Читаю %s.log с %s...\n\n"
            "Подключаюсь к c$ ПК магазина, подождите." % (log_name, hostname)
        )
        self._pc_log_refresh_btn.setEnabled(False)
        self._pc_log_file_combo.setEnabled(False)

        worker = LogReaderWorker(hostname, log_name, self.PC_ADMIN_USER, self.PC_ADMIN_PASS)
        thread = LogReaderThread(worker)
        worker.done.connect(self._pc_log_done)
        # Держим ссылки чтобы не удалил GC
        self._log_reader_worker = worker
        self._log_reader_thread = thread
        thread.start()

    def _pc_log_done(self, content, err, log_name, hostname):
        """Вызывается из главного потока после загрузки лога."""
        logging.info("_pc_log_done called content=%s err=%s", bool(content), err)
        self._pc_log_refresh_btn.setEnabled(True)
        self._pc_log_file_combo.setEnabled(True)

        # Убеждаемся что показывается вкладка логов
        self._pc_stack.setCurrentIndex(2)
        self._pc_mode_log_btn.setChecked(True)
        self._pc_mode_ping_btn.setChecked(False)

        if err:
            self._pc_log_view.setPlainText(
                "❌  Ошибка\n\n%s\n\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "💡 Проверь:\n"
                "  • ПК магазина доступен в сети\n"
                "  • Cubic Music Player установлен на ПК магазина\n"
                "  • Запусти «🔧 Диагностика» для деталей"
                % (err, )
            )
            return

        # Берём последние CUBIC_LOG_TAIL строк если файл большой
        lines = content.splitlines()
        tail  = lines[-self.CUBIC_LOG_TAIL:] if len(lines) > self.CUBIC_LOG_TAIL else lines

        header = "═══ %s.log  │  %s  │  %s  │  строк показано: %d из %d ═══\n\n" % (
            log_name, hostname, datetime.now().strftime("%H:%M:%S"), len(tail), len(lines)
        )
        self._pc_log_view.setPlainText(header + "\n".join(tail))
        logging.info("_pc_log_done UI updated, lines=%d", len(tail))

        # Прокручиваем вниз к последним записям
        sb = self._pc_log_view.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _pc_connect_rms(self):
        num = self.shop_input.text().strip()
        if not num:
            self.show_error("Введи номер магазина"); return
        hostname = "tp%s-1" % num
        import shutil
        exe = self.RMS_EXE
        if not os.path.exists(exe):
            found = shutil.which("rutview.exe")
            if found:
                exe = found
            else:
                self.show_error("RMS Viewer не найден: %s" % self.RMS_EXE)
                return

        # ── Запускаем анимацию ────────────────────────────────────────
        self.pc_rms_btn.setEnabled(False)
        self._rms_anim_step = 0
        frames = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

        self._rms_anim_timer = QTimer(self)
        def _tick():
            self._rms_anim_step = (self._rms_anim_step + 1) % len(frames)
            self.pc_rms_btn.setText("%s  Подключаюсь…" % frames[self._rms_anim_step])
        self._rms_anim_timer.timeout.connect(_tick)
        self._rms_anim_timer.start(100)

        def _stop_anim(success=True):
            if self._rms_anim_timer:
                self._rms_anim_timer.stop()
                self._rms_anim_timer = None
            if success:
                self.pc_rms_btn.setText("✅  Подключено")
                self.pc_rms_btn.setStyleSheet(
                    "QPushButton{background:#065f46;border:1px solid #22c55e;"
                    "color:#86efac;border-radius:6px;font-weight:700;}"
                )
            else:
                self.pc_rms_btn.setText("❌  Ошибка")
                self.pc_rms_btn.setStyleSheet(
                    "QPushButton{background:#7f1d1d;border:1px solid #ef4444;"
                    "color:#fca5a5;border-radius:6px;font-weight:700;}"
                )
            self.pc_rms_btn.setEnabled(True)
            # Через 3 секунды возвращаем кнопку в исходное состояние
            QTimer.singleShot(3000, self._pc_rms_btn_reset)

        cmd = [
            exe,
            "-create",
            "-name:%s" % num,
            "-host:%s" % hostname,
            "-fullcontrol",
            "-password:sg124r3r",
            "-minimize",
        ]
        try:
            self._spawn(cmd, creationflags=NO_WINDOW)
            logging.info("RMS запущен для %s", hostname)
            self._achv_track("pc_connected")
            # Даём 1.5 сек "загрузки" — потом показываем успех
            QTimer.singleShot(1500, lambda: _stop_anim(True))
        except Exception as e:
            logging.error("RMS: %s", e)
            _stop_anim(False)
            self.show_error("Ошибка запуска RMS: %s" % e)

    def _pc_rms_btn_reset(self):
        self.pc_rms_btn.setText("🖥️  Подключиться RMS")
        self.pc_rms_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;border:1px solid #3b82f6;"
            "color:#fff;border-radius:6px;font-weight:700;}"
            "QPushButton:hover{background:#2563eb;}"
        )


    # ── SIP ───────────────────────────────────────────────────────────
    def _start_sip_watcher(self):
        self.sip_worker = MicroSIPWatcher()
        self.sip_worker.incoming.connect(self._on_incoming_call)
        self.sip_worker.start()
        self.sip_thread = MicroSIPThread(self.sip_worker)
        self.sip_thread.start()

    def _open_line_window(self):
        if not hasattr(self, '_line_window') or self._line_window is None:
            self._line_window = LineWindow(self.config, save_config, self)
        anim_window_show(self._line_window)

    def _toggle_sip(self, checked):
        if checked:
            self.sip_worker.start()
            if not self.sip_thread.isRunning():
                self.sip_thread = MicroSIPThread(self.sip_worker)
                self.sip_thread.start()
            self.sip_toggle_btn.setText("📞")
            self.sip_toggle_btn.setStyleSheet(_SIP_ON_SS)
            self.sip_toggle_btn.setToolTip(_SIP_ON_TIP)
        else:
            self.sip_worker.stop()
            self.sip_toggle_btn.setText("📵")
            self.sip_toggle_btn.setStyleSheet(_SIP_OFF_SS)
            self.sip_toggle_btn.setToolTip(_SIP_OFF_TIP)

    def _update_shop_btn_labels(self, text=None):
        """Обновляет подписи кнопок в реальном времени при вводе номера магазина."""
        raw = self.shop_input.text().strip()
        # Берём первый номер (если введено несколько через пробел)
        num = raw.split()[0] if raw else ""

        # Скан
        if hasattr(self, 'scan_btn'):
            if num:
                self.scan_btn.setText("🔭  Сканировать сеть магазина " + num)
            else:
                self.scan_btn.setText("🔭  Начать сканирование")

        # Пинг
        if hasattr(self, 'ping_btn'):
            if num:
                self.ping_btn.setText("📡  Пинг rt%s (4 пакета)" % num)
            else:
                self.ping_btn.setText("📡  Пинг (4 пакета)")
        if hasattr(self, 'ping_cont_btn'):
            if num:
                self.ping_cont_btn.setText("🔁  Непрерывный пинг rt%s" % num)
            else:
                self.ping_cont_btn.setText("🔁  Непрерывный пинг")

        # ПК — hostname
        if hasattr(self, 'pc_hostname_lbl'):
            if num:
                self.pc_hostname_lbl.setText("tp%s-1" % num)
            else:
                self.pc_hostname_lbl.setText("—")

        # DVR — автозаполнение номера магазина
        if hasattr(self, '_dvr_shop'):
            try:
                self._dvr_shop.setText(num)
            except RuntimeError:
                pass

    def _show_copied_toast(self, btn, original_text=""):
        """Временно меняет текст кнопки на '✓ Скопировано'."""
        orig = original_text or btn.text()
        btn.setText("\u2713 Скопировано")
        btn.setEnabled(False)
        QTimer.singleShot(1500, lambda: (btn.setText(orig), btn.setEnabled(True)))

    def _on_incoming_call(self, shop_num):
        try:
            self._sd_call_overlay(shop_num)
        except Exception as e:
            logging.error("sd call overlay: %s", e)
        self.shop_input.setText(shop_num)
        # Обновляем подписи кнопок
        self.ping_btn.setText("📡  Пинг rt%s (4 пакета)" % shop_num)
        self.ping_cont_btn.setText("🔁  Непрерывный пинг rt%s" % shop_num)
        self.scan_btn.setText("🔭  Сканировать сеть магазина " + shop_num)
        self.error_lbl.setText("")
        self._pc_refresh(shop_num)
        self._load_card()
        self.showNormal(); self.raise_(); self.activateWindow()
        self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
        self._tab_by_label("Карточка")



# -*- coding: utf-8 -*-
# MAoS · модуль «mw_routers» — главное окно: вкладка «Роутеры».
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwRouters:
    """Часть MainWindow (вкладка «Роутеры»). Методы работают как методы главного окна."""


    # ── Вкладка Видеорегистраторы ────────────────────────────────────────

    # ── Вкладка ИИ ────────────────────────────────────────────────────────────
    def _tab_routers(self):
        w = QWidget(); w.setStyleSheet("background:transparent;")
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(10)

        # ── Верхняя панель ────────────────────────────────────────────
        top = QHBoxLayout(); top.setSpacing(8)
        top.addWidget(lbl("Магазин:", "color:#64748b;font-size:12px;"))
        self._router_shop = QLineEdit()
        self._router_shop.setPlaceholderText("Номер магазина")
        self._router_shop.setFixedHeight(32)
        self._router_shop.setFixedWidth(110)
        raw = self.shop_input.text().strip()
        if raw: self._router_shop.setText(raw.split()[0])
        self.shop_input.textChanged.connect(lambda t: self._router_shop.setText(
            t.strip().split()[0] if t.strip() else ""))
        top.addWidget(self._router_shop)

        connect_btn = QPushButton("🌐  Открыть в браузере")
        connect_btn.setFixedHeight(32)
        connect_btn.clicked.connect(self._router_open_web)
        top.addWidget(connect_btn)

        # Кнопка входа — открывает диалог логин/пароль
        self._router_login_btn = QPushButton("🔑  Войти")
        self._router_login_btn.setFixedHeight(32)
        self._router_login_btn.setStyleSheet(
            "QPushButton{background:#1e3a5f;border:1px solid #3b82f6;"
            "color:#93c5fd;border-radius:8px;font-size:13px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#1d4ed8;color:#fff;}"
        )
        self._router_login_btn.clicked.connect(self._router_ask_credentials)
        top.addWidget(self._router_login_btn)

        config_btn = QPushButton("⚙️  Конфиги")
        config_btn.setFixedHeight(32)
        config_btn.setStyleSheet(
            "QPushButton{background:#1a2e1a;border:1px solid #22c55e;"
            "color:#86efac;border-radius:8px;font-size:13px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#15803d;color:#fff;}"
        )
        config_btn.clicked.connect(self._router_open_config_dialog)
        top.addWidget(config_btn)
        top.addStretch()
        lay.addLayout(top)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background:rgba(255,255,255,0.08);max-height:1px;border:none;")
        lay.addWidget(sep)

        # ── Карточка роутера ──────────────────────────────────────────
        self._router_card = QFrame()
        self._router_card.setStyleSheet(
            "QFrame{background:rgba(30,33,48,0.85);border-radius:12px;"
            "border:1px solid rgba(255,255,255,0.07);}"
        )
        card_lay = QVBoxLayout(self._router_card)
        card_lay.setContentsMargins(20, 16, 20, 16); card_lay.setSpacing(8)

        # Имя + иконка
        name_row = QHBoxLayout(); name_row.setSpacing(10)
        self._router_icon_lbl = QLabel("📡")
        self._router_icon_lbl.setStyleSheet("font-size:28px;background:transparent;border:none;")
        self._router_name_lbl = QLabel("Роутер не определён")
        self._router_name_lbl.setStyleSheet(
            "color:#e2e8f0;font-size:17px;font-weight:700;background:transparent;border:none;")
        name_row.addWidget(self._router_icon_lbl)
        name_row.addWidget(self._router_name_lbl)
        name_row.addStretch()

        self._winbox_btn = QPushButton("🔧  Winbox")
        self._winbox_btn.setFixedHeight(28)
        self._winbox_btn.setStyleSheet(
            "QPushButton{background:#1e3a5f;border:1px solid #3b82f6;"
            "color:#93c5fd;border-radius:6px;font-size:11px;font-weight:600;padding:0 10px;}"
            "QPushButton:hover{background:#1d4ed8;color:#fff;}"
        )
        self._winbox_btn.clicked.connect(self._router_open_winbox)
        self._winbox_btn.hide()
        name_row.addWidget(self._winbox_btn)
        card_lay.addLayout(name_row)

        self._router_url_lbl = QLabel("Введи номер магазина")
        self._router_url_lbl.setStyleSheet(
            "color:#64748b;font-size:11px;background:transparent;border:none;")
        card_lay.addWidget(self._router_url_lbl)

        self._router_status_lbl = QLabel("")
        self._router_status_lbl.setStyleSheet(
            "color:#94a3b8;font-size:11px;background:transparent;border:none;")
        card_lay.addWidget(self._router_status_lbl)

        lay.addWidget(self._router_card)

        # ── Панель Hongdian (скрыта пока не определён) ────────────────
        self._hongdian_panel = QFrame()
        self._hongdian_panel.setStyleSheet(
            "QFrame{background:rgba(20,25,40,0.9);border-radius:12px;"
            "border:1px solid rgba(255,255,255,0.07);}"
        )
        hp_lay = QVBoxLayout(self._hongdian_panel)
        hp_lay.setContentsMargins(20, 16, 20, 16); hp_lay.setSpacing(12)
        self._hongdian_panel.hide()

        # ── Строка 1: IP + Uptime ─────────────────────────────────────
        info_row = QHBoxLayout(); info_row.setSpacing(16)

        def _info_tile(icon, caption):
            f = QFrame()
            f.setStyleSheet(
                "QFrame{background:rgba(30,33,48,0.9);border-radius:8px;"
                "border:1px solid rgba(255,255,255,0.06);}"
            )
            fl = QVBoxLayout(f); fl.setContentsMargins(12, 10, 12, 10); fl.setSpacing(2)
            top_r = QHBoxLayout(); top_r.setSpacing(6)
            top_r.addWidget(lbl(icon, "font-size:14px;background:transparent;border:none;"))
            top_r.addWidget(lbl(caption, "color:#475569;font-size:10px;font-weight:700;"
                                "letter-spacing:1px;background:transparent;border:none;"))
            top_r.addStretch()
            val = QLabel("—")
            val.setStyleSheet("color:#f1f5f9;font-size:14px;font-weight:700;"
                              "background:transparent;border:none;font-family:Consolas,monospace;")
            fl.addLayout(top_r)
            fl.addWidget(val)
            return f, val

        tile_intip, self._hd_intip   = _info_tile("🏠", "ВНУТРЕННИЙ IP")
        tile_extip, self._hd_extip   = _info_tile("🌐", "ВНЕШНИЙ IP")
        tile_uptime, self._hd_uptime = _info_tile("⏱️", "UPTIME")
        for t in [tile_intip, tile_extip, tile_uptime]:
            info_row.addWidget(t, 1)
        hp_lay.addLayout(info_row)

        # ── Строка 1b: Реквизиты провайдера (один блок) ──────────────
        prov_frame = QFrame()
        prov_frame.setStyleSheet(
            "QFrame{background:rgba(30,33,48,0.9);border-radius:8px;"
            "border:1px solid rgba(255,255,255,0.06);}"
        )
        prov_lay = QVBoxLayout(prov_frame)
        prov_lay.setContentsMargins(12, 10, 12, 10); prov_lay.setSpacing(6)
        prov_lay.addWidget(lbl("🌐  СЕТЕВЫЕ РЕКВИЗИТЫ",
                               "color:#64748b;font-size:10px;font-weight:700;"
                               "letter-spacing:1px;background:transparent;border:none;"))
        prov_grid = QHBoxLayout(); prov_grid.setSpacing(32)

        for attr, caption in [("_hd_wan_ip", "IP WAN"),
                               ("_hd_wan_mask", "Маска"),
                               ("_hd_wan_gw", "Шлюз провайдера"),
                               ("_hd_wan_dns1", "DNS-1"),
                               ("_hd_wan_dns2", "DNS-2")]:
            col = QVBoxLayout(); col.setSpacing(2)
            col.addWidget(lbl(caption, "color:#475569;font-size:10px;font-weight:600;"
                              "background:transparent;border:none;"))
            val = QLabel("—")
            val.setStyleSheet("color:#f1f5f9;font-size:14px;font-weight:700;"
                              "background:transparent;border:none;"
                              "font-family:Consolas,monospace;")
            setattr(self, attr, val)
            col.addWidget(val)
            prov_grid.addLayout(col)

        prov_grid.addStretch()
        prov_lay.addLayout(prov_grid)
        hp_lay.addWidget(prov_frame)

        # ── Строка 2: Трафик WAN + LAN ───────────────────────────────
        traffic_row = QHBoxLayout(); traffic_row.setSpacing(16)

        def _traffic_tile(title):
            f = QFrame()
            f.setStyleSheet(
                "QFrame{background:rgba(30,33,48,0.9);border-radius:8px;"
                "border:1px solid rgba(255,255,255,0.06);}"
            )
            fl = QVBoxLayout(f); fl.setContentsMargins(12, 10, 12, 10); fl.setSpacing(6)
            fl.addWidget(lbl(title, "color:#64748b;font-size:10px;font-weight:700;"
                             "letter-spacing:1px;background:transparent;border:none;"))
            grid = QHBoxLayout(); grid.setSpacing(20)
            up_col = QVBoxLayout(); up_col.setSpacing(2)
            dn_col = QVBoxLayout(); dn_col.setSpacing(2)
            up_col.addWidget(lbl("▲ Upload", "color:#f87171;font-size:10px;"
                                 "background:transparent;border:none;"))
            dn_col.addWidget(lbl("▼ Download", "color:#60a5fa;font-size:10px;"
                                 "background:transparent;border:none;"))
            vals_up = []; vals_dn = []
            for period in ["5 мин", "10 мин", "15 мин"]:
                ru = QLabel("—"); ru.setStyleSheet(
                    "color:#fca5a5;font-size:12px;font-weight:600;"
                    "background:transparent;border:none;font-family:Consolas,monospace;")
                rd = QLabel("—"); rd.setStyleSheet(
                    "color:#93c5fd;font-size:12px;font-weight:600;"
                    "background:transparent;border:none;font-family:Consolas,monospace;")
                pl = lbl(period, "color:#334155;font-size:10px;"
                         "background:transparent;border:none;")
                up_col.addWidget(ru); dn_col.addWidget(rd)
                vals_up.append(ru); vals_dn.append(rd)
            grid.addLayout(up_col); grid.addLayout(dn_col)
            fl.addLayout(grid)
            return f, vals_up, vals_dn

        tile_wan, self._hd_wan_up, self._hd_wan_dn = _traffic_tile("WAN ТРАФИК  (avg Kb/s)")
        tile_lan, self._hd_lan_up, self._hd_lan_dn = _traffic_tile("LAN ТРАФИК  (avg Kb/s)")
        traffic_row.addWidget(tile_wan, 1)
        traffic_row.addWidget(tile_lan, 1)
        hp_lay.addLayout(traffic_row)

        # ── Кнопки управления ─────────────────────────────────────────
        btn_row = QHBoxLayout(); btn_row.setSpacing(10)

        self._hd_refresh_btn = QPushButton("🔄  Обновить")
        self._hd_refresh_btn.setFixedHeight(32)
        self._hd_refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #334155;"
            "color:#94a3b8;border-radius:8px;font-size:12px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#2d3748;color:#e2e8f0;}"
        )
        self._hd_refresh_btn.clicked.connect(lambda: self._hd_refresh(force=True))

        self._hd_reboot_btn = QPushButton("⚡  Перезагрузить роутер")
        self._hd_reboot_btn.setFixedHeight(32)
        self._hd_reboot_btn.setStyleSheet(
            "QPushButton{background:#450a0a;border:1px solid #ef4444;"
            "color:#fca5a5;border-radius:8px;font-size:12px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#7f1d1d;color:#fff;}"
        )
        self._hd_reboot_btn.clicked.connect(self._hd_reboot)

        self._hd_last_update = QLabel("")
        self._hd_last_update.setStyleSheet(
            "color:#334155;font-size:10px;background:transparent;border:none;")

        btn_row.addWidget(self._hd_refresh_btn)
        btn_row.addWidget(self._hd_reboot_btn)
        btn_row.addStretch()
        btn_row.addWidget(self._hd_last_update)
        hp_lay.addLayout(btn_row)

        lay.addWidget(self._hongdian_panel)

        # ── Панель MikroTik ───────────────────────────────────────────
        self._mikrotik_panel = QFrame()
        self._mikrotik_panel.setStyleSheet(
            "QFrame{background:rgba(20,25,40,0.9);border-radius:12px;"
            "border:1px solid rgba(255,255,255,0.07);}"
        )
        mp_lay = QVBoxLayout(self._mikrotik_panel)
        mp_lay.setContentsMargins(20, 16, 20, 16); mp_lay.setSpacing(12)
        self._mikrotik_panel.hide()

        # Строка 1: IP + Uptime + CPU + RAM
        mt_info_row = QHBoxLayout(); mt_info_row.setSpacing(16)

        def _mt_tile(icon, caption):
            f = QFrame()
            f.setStyleSheet(
                "QFrame{background:rgba(30,33,48,0.9);border-radius:8px;"
                "border:1px solid rgba(255,255,255,0.06);}"
            )
            fl = QVBoxLayout(f); fl.setContentsMargins(12, 10, 12, 10); fl.setSpacing(2)
            tr = QHBoxLayout(); tr.setSpacing(6)
            tr.addWidget(lbl(icon, "font-size:14px;background:transparent;border:none;"))
            tr.addWidget(lbl(caption, "color:#475569;font-size:10px;font-weight:700;"
                             "letter-spacing:1px;background:transparent;border:none;"))
            tr.addStretch()
            val = QLabel("—")
            val.setStyleSheet("color:#f1f5f9;font-size:14px;font-weight:700;"
                              "background:transparent;border:none;font-family:Consolas,monospace;")
            fl.addLayout(tr); fl.addWidget(val)
            return f, val

        _, self._mt_intip   = _mt_tile("🏠", "ВНУТРЕННИЙ IP")
        _, self._mt_extip   = _mt_tile("🌐", "ВНЕШНИЙ IP")
        _, self._mt_uptime  = _mt_tile("⏱️", "UPTIME")
        _, self._mt_cpu     = _mt_tile("⚙️", "CPU")
        _, self._mt_ram     = _mt_tile("🧠", "RAM")
        mt_tiles = [_mt_tile("🏠","ВНУТРЕННИЙ IP"), _mt_tile("🌐","ВНЕШНИЙ IP"),
                    _mt_tile("⏱️","UPTIME"), _mt_tile("⚙️","CPU"), _mt_tile("🧠","RAM")]

        # Пересоздаём правильно
        mt_info_row2 = QHBoxLayout(); mt_info_row2.setSpacing(16)
        for icon, caption, attr in [
            ("🏠","ВНУТРЕННИЙ IP","_mt_intip"),
            ("🌐","ВНЕШНИЙ IP",   "_mt_extip"),
            ("⏱️","UPTIME",       "_mt_uptime"),
            ("⚙️","CPU",          "_mt_cpu"),
            ("🧠","RAM",          "_mt_ram"),
        ]:
            f, val = _mt_tile(icon, caption)
            setattr(self, attr, val)
            mt_info_row2.addWidget(f, 1)
        mp_lay.addLayout(mt_info_row2)

        # Блок реквизитов провайдера
        mt_prov = QFrame()
        mt_prov.setStyleSheet(
            "QFrame{background:rgba(30,33,48,0.9);border-radius:8px;"
            "border:1px solid rgba(255,255,255,0.06);}"
        )
        mt_prov_lay = QVBoxLayout(mt_prov)
        mt_prov_lay.setContentsMargins(12, 10, 12, 10); mt_prov_lay.setSpacing(6)
        mt_prov_lay.addWidget(lbl("🌐  СЕТЕВЫЕ РЕКВИЗИТЫ",
                                  "color:#64748b;font-size:10px;font-weight:700;"
                                  "letter-spacing:1px;background:transparent;border:none;"))
        mt_prov_grid = QHBoxLayout(); mt_prov_grid.setSpacing(32)
        for attr, caption in [("_mt_wan_ip", "IP WAN"),
                               ("_mt_wan_mask", "Маска"),
                               ("_mt_wan_gw", "Шлюз провайдера"),
                               ("_mt_wan_dns1", "DNS-1"),
                               ("_mt_wan_dns2", "DNS-2")]:
            col = QVBoxLayout(); col.setSpacing(2)
            col.addWidget(lbl(caption, "color:#475569;font-size:10px;font-weight:600;"
                              "background:transparent;border:none;"))
            val = QLabel("—")
            val.setStyleSheet("color:#f1f5f9;font-size:14px;font-weight:700;"
                              "background:transparent;border:none;font-family:Consolas,monospace;")
            setattr(self, attr, val)
            col.addWidget(val)
            mt_prov_grid.addLayout(col)
        mt_prov_grid.addStretch()
        mt_prov_lay.addLayout(mt_prov_grid)
        mp_lay.addWidget(mt_prov)

        # Строка 2: Трафик
        mt_traf_row = QHBoxLayout(); mt_traf_row.setSpacing(16)

        def _mt_traf_tile(title):
            f = QFrame()
            f.setStyleSheet(
                "QFrame{background:rgba(30,33,48,0.9);border-radius:8px;"
                "border:1px solid rgba(255,255,255,0.06);}"
            )
            fl = QVBoxLayout(f); fl.setContentsMargins(12, 10, 12, 10); fl.setSpacing(4)
            fl.addWidget(lbl(title, "color:#64748b;font-size:10px;font-weight:700;"
                             "letter-spacing:1px;background:transparent;border:none;"))
            row = QHBoxLayout(); row.setSpacing(20)
            up_lbl = QLabel("—"); dn_lbl = QLabel("—")
            for l, color, arrow in [(up_lbl,"#fca5a5","▲"), (dn_lbl,"#93c5fd","▼")]:
                col = QVBoxLayout(); col.setSpacing(2)
                col.addWidget(lbl("%s Tx" % arrow if arrow=="▲" else "%s Rx" % arrow,
                                  "color:%s;font-size:10px;background:transparent;border:none;" % color))
                l.setStyleSheet("color:%s;font-size:13px;font-weight:700;"
                                "background:transparent;border:none;font-family:Consolas,monospace;" % color)
                col.addWidget(l)
                row.addLayout(col)
            fl.addLayout(row)
            return f, up_lbl, dn_lbl

        tile_wan, self._mt_wan_tx, self._mt_wan_rx = _mt_traf_tile("WAN ТРАФИК")
        mt_traf_row.addWidget(tile_wan, 1)
        mp_lay.addLayout(mt_traf_row)

        # Кнопки
        mt_btn_row = QHBoxLayout(); mt_btn_row.setSpacing(10)
        self._mt_refresh_btn = QPushButton("🔄  Обновить")
        self._mt_refresh_btn.setFixedHeight(32)
        self._mt_refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #334155;"
            "color:#94a3b8;border-radius:8px;font-size:12px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#2d3748;color:#e2e8f0;}"
        )
        self._mt_refresh_btn.clicked.connect(self._mt_refresh)

        self._mt_reboot_btn = QPushButton("⚡  Перезагрузить роутер")
        self._mt_reboot_btn.setFixedHeight(32)
        self._mt_reboot_btn.setStyleSheet(
            "QPushButton{background:#450a0a;border:1px solid #ef4444;"
            "color:#fca5a5;border-radius:8px;font-size:12px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#7f1d1d;color:#fff;}"
        )
        self._mt_reboot_btn.clicked.connect(self._mt_reboot)

        self._mt_last_update = QLabel("")
        self._mt_last_update.setStyleSheet(
            "color:#334155;font-size:10px;background:transparent;border:none;")

        mt_btn_row.addWidget(self._mt_refresh_btn)
        mt_btn_row.addWidget(self._mt_reboot_btn)
        mt_btn_row.addStretch()
        mt_btn_row.addWidget(self._mt_last_update)
        mp_lay.addLayout(mt_btn_row)

        lay.addWidget(self._mikrotik_panel)

        # ── Панель ASUS ───────────────────────────────────────────────
        self._asus_panel = QFrame()
        self._asus_panel.setStyleSheet(
            "QFrame{background:rgba(20,25,40,0.9);border-radius:12px;"
            "border:1px solid rgba(255,255,255,0.07);}"
        )
        ap_lay = QVBoxLayout(self._asus_panel)
        ap_lay.setContentsMargins(20, 16, 20, 16); ap_lay.setSpacing(12)
        self._asus_panel.hide()

        # Тайлы
        as_info_row = QHBoxLayout(); as_info_row.setSpacing(16)
        for icon, caption, attr in [
            ("🏠","ВНУТРЕННИЙ IP","_as_intip"),
            ("🌐","ВНЕШНИЙ IP",   "_as_extip"),
            ("⏱️","UPTIME",       "_as_uptime"),
            ("⚙️","CPU",          "_as_cpu"),
            ("🧠","RAM",          "_as_ram"),
        ]:
            f = QFrame()
            f.setStyleSheet(
                "QFrame{background:rgba(30,33,48,0.9);border-radius:8px;"
                "border:1px solid rgba(255,255,255,0.06);}"
            )
            fl = QVBoxLayout(f); fl.setContentsMargins(12,10,12,10); fl.setSpacing(2)
            tr = QHBoxLayout(); tr.setSpacing(6)
            tr.addWidget(lbl(icon,"font-size:14px;background:transparent;border:none;"))
            tr.addWidget(lbl(caption,"color:#475569;font-size:10px;font-weight:700;"
                             "letter-spacing:1px;background:transparent;border:none;"))
            tr.addStretch()
            val = QLabel("—")
            val.setStyleSheet("color:#f1f5f9;font-size:14px;font-weight:700;"
                              "background:transparent;border:none;font-family:Consolas,monospace;")
            fl.addLayout(tr); fl.addWidget(val)
            setattr(self, attr, val)
            as_info_row.addWidget(f, 1)
        ap_lay.addLayout(as_info_row)

        # Блок реквизитов провайдера
        as_prov = QFrame()
        as_prov.setStyleSheet(
            "QFrame{background:rgba(30,33,48,0.9);border-radius:8px;"
            "border:1px solid rgba(255,255,255,0.06);}"
        )
        as_prov_lay = QVBoxLayout(as_prov)
        as_prov_lay.setContentsMargins(12, 10, 12, 10); as_prov_lay.setSpacing(6)
        as_prov_lay.addWidget(lbl("🌐  СЕТЕВЫЕ РЕКВИЗИТЫ",
                                  "color:#64748b;font-size:10px;font-weight:700;"
                                  "letter-spacing:1px;background:transparent;border:none;"))
        as_prov_grid = QHBoxLayout(); as_prov_grid.setSpacing(32)
        for attr, caption in [("_as_wan_ip", "IP WAN"),
                               ("_as_wan_mask", "Маска"),
                               ("_as_wan_gw", "Шлюз провайдера"),
                               ("_as_wan_dns1", "DNS-1"),
                               ("_as_wan_dns2", "DNS-2")]:
            col = QVBoxLayout(); col.setSpacing(2)
            col.addWidget(lbl(caption, "color:#475569;font-size:10px;font-weight:600;"
                              "background:transparent;border:none;"))
            val = QLabel("—")
            val.setStyleSheet("color:#f1f5f9;font-size:14px;font-weight:700;"
                              "background:transparent;border:none;font-family:Consolas,monospace;")
            setattr(self, attr, val)
            col.addWidget(val)
            as_prov_grid.addLayout(col)
        as_prov_grid.addStretch()
        as_prov_lay.addLayout(as_prov_grid)
        ap_lay.addWidget(as_prov)

        # Кнопки
        as_btn_row = QHBoxLayout(); as_btn_row.setSpacing(10)
        self._as_refresh_btn = QPushButton("🔄  Обновить")
        self._as_refresh_btn.setFixedHeight(32)
        self._as_refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #334155;"
            "color:#94a3b8;border-radius:8px;font-size:12px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#2d3748;color:#e2e8f0;}"
        )
        self._as_refresh_btn.clicked.connect(self._as_refresh)

        self._as_reboot_btn = QPushButton("⚡  Перезагрузить роутер")
        self._as_reboot_btn.setFixedHeight(32)
        self._as_reboot_btn.setStyleSheet(
            "QPushButton{background:#450a0a;border:1px solid #ef4444;"
            "color:#fca5a5;border-radius:8px;font-size:12px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#7f1d1d;color:#fff;}"
        )
        self._as_reboot_btn.clicked.connect(self._as_reboot)

        self._as_last_update = QLabel("")
        self._as_last_update.setStyleSheet(
            "color:#334155;font-size:10px;background:transparent;border:none;")

        as_btn_row.addWidget(self._as_refresh_btn)
        as_btn_row.addWidget(self._as_reboot_btn)
        as_btn_row.addStretch()
        as_btn_row.addWidget(self._as_last_update)
        ap_lay.addLayout(as_btn_row)

        lay.addWidget(self._asus_panel)
        lay.addStretch(1)

        # ── Таймер и инициализация ────────────────────────────────────
        self._router_shop_ref   = self._router_shop
        self._router_creds_hongdian = {
            "login":    self.config.get("router_hongdian_login", ""),
            "password": self.config.get("router_hongdian_password", ""),
        }
        self._router_creds_mikrotik = {
            "login":    self.config.get("router_mikrotik_login", ""),
            "password": self.config.get("router_mikrotik_password", ""),
        }
        self._router_creds_asus = {
            "login":    self.config.get("router_asus_login", ""),
            "password": self.config.get("router_asus_password", ""),
        }
        self._router_type = ""   # текущий тип: "hongdian"/"mikrotik"/...
        self._hd_token          = ""
        self._hd_opener         = None
        self._hd_session_taken  = False   # True, если сессию перехватили (кто-то в веб-морде)
        self._hd_auto_timer     = QTimer()
        self._hd_auto_timer.setInterval(30000)
        self._hd_auto_timer.timeout.connect(self._hd_refresh)

        self._hd_pause_timer    = QTimer()
        self._hd_pause_timer.setSingleShot(True)
        self._hd_pause_timer.timeout.connect(self._hd_resume_after_pause)

        self._mt_auto_timer     = QTimer()
        self._mt_auto_timer.setInterval(30000)
        self._mt_auto_timer.timeout.connect(self._mt_refresh)

        self._as_auto_timer     = QTimer()
        self._as_auto_timer.setInterval(30000)
        self._as_auto_timer.timeout.connect(self._as_refresh)

        self._router_detect_timer = QTimer(); self._router_detect_timer.setSingleShot(True)
        self._router_detect_timer.timeout.connect(self._router_detect)
        self._router_shop.textChanged.connect(
            lambda t: self._router_detect_timer.start(600)
            if len(t.strip()) >= 5 else self._router_set_unknown("Введи номер магазина"))
        if self._router_shop.text().strip():
            QTimer.singleShot(300, self._router_detect)

        return w

    # ── Определение роутера ───────────────────────────────────────────

    def _router_detect(self):
        num = self._router_shop.text().strip()
        if not num:
            self._router_set_unknown("Введи номер магазина")
            return
        self._achv_track("router_detects")
        self._router_status_lbl.setText("⏳ Определяю тип роутера…")
        self._router_name_lbl.setText("Определяю…")
        self._router_url_lbl.setText("http://rt%s/" % num)
        self._router_icon_lbl.setText("🔍")
        self._hongdian_panel.hide()
        self._hd_auto_timer.stop()

        worker = _RouterDetectWorker(num)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(lambda rtype, url: self._router_on_detected(rtype, url))
        worker.result.connect(lambda *_: thread.quit())
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        thread.start()
        self._router_detect_thread = thread
        self._router_detect_worker = worker

    def _router_on_detected(self, rtype, url):
        ROUTER_META = {
            "hongdian": ("🟢", "Hongdian",  "#22c55e"),
            "asus":     ("🔵", "ASUS",       "#3b82f6"),
            "mikrotik": ("🔴", "MikroTik",   "#ef4444"),
            "unknown":  ("⚪", "Неизвестно", "#64748b"),
        }
        ico, name, color = ROUTER_META.get(rtype, ROUTER_META["unknown"])
        self._router_type = rtype
        self._router_icon_lbl.setText(ico)
        self._router_name_lbl.setText(name)
        self._router_name_lbl.setStyleSheet(
            "color:%s;font-size:17px;font-weight:700;background:transparent;border:none;" % color)
        self._router_url_lbl.setText(url)
        if rtype == "unknown":
            self._router_status_lbl.setText("⚠️  Не удалось определить тип — откроем по умолчанию")
        else:
            self._router_status_lbl.setText("✅  Тип определён")
        self._winbox_btn.setVisible(rtype == "mikrotik")

        if rtype == "hongdian":
            self._hongdian_panel.show()
            self._mikrotik_panel.hide()
            self._asus_panel.hide()
            self._mt_auto_timer.stop()
            self._as_auto_timer.stop()
            if self._router_creds_hongdian.get("login"):
                QTimer.singleShot(200, self._hd_refresh)
        elif rtype == "mikrotik":
            self._mikrotik_panel.show()
            self._hongdian_panel.hide()
            self._asus_panel.hide()
            self._hd_auto_timer.stop()
            self._as_auto_timer.stop()
            if self._router_creds_mikrotik.get("login"):
                QTimer.singleShot(200, self._mt_refresh)
        elif rtype == "asus":
            self._asus_panel.show()
            self._hongdian_panel.hide()
            self._mikrotik_panel.hide()
            self._hd_auto_timer.stop()
            self._mt_auto_timer.stop()
            if self._router_creds_asus.get("login"):
                QTimer.singleShot(200, self._as_refresh)
        else:
            self._hongdian_panel.hide()
            self._mikrotik_panel.hide()
            self._asus_panel.hide()

    def _router_set_unknown(self, msg=""):
        self._router_icon_lbl.setText("📡")
        self._router_name_lbl.setText("Роутер не определён")
        self._router_name_lbl.setStyleSheet(
            "color:#e2e8f0;font-size:17px;font-weight:700;background:transparent;border:none;")
        self._router_url_lbl.setText(msg)
        self._router_status_lbl.setText("")
        self._winbox_btn.hide()
        self._hongdian_panel.hide()
        self._mikrotik_panel.hide()
        self._asus_panel.hide()
        self._hd_auto_timer.stop()
        self._mt_auto_timer.stop()
        self._as_auto_timer.stop()

    def _router_ask_credentials(self):
        """Диалог ввода логин/пароль для роутера."""
        rtype = self._router_type
        # Берём сохранённые из конфига, потом из сессионного кэша
        saved_login = self.config.get("router_%s_login" % rtype, "")
        saved_pass  = self.config.get("router_%s_password" % rtype, "")
        creds_mem   = getattr(self, "_router_creds_%s" % rtype, {}) if rtype else {}
        login_def   = creds_mem.get("login", "") or saved_login or "admin"
        pass_def    = creds_mem.get("password", "") or saved_pass

        dlg = QDialog(self)
        dlg.setWindowTitle("Авторизация роутера (%s)" % rtype.capitalize() if rtype else "Авторизация роутера")
        dlg.setFixedWidth(320)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;}"
            "QLabel{color:#e2e8f0;font-size:13px;background:transparent;}"
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "padding:6px 10px;color:#f1f5f9;font-size:13px;}"
            "QLineEdit:focus{border-color:#3b82f6;}"
            "QPushButton{background:#1d4ed8;border:none;color:#fff;border-radius:6px;"
            "font-weight:700;padding:7px 20px;}"
            "QPushButton:hover{background:#2563eb;}"
            "QCheckBox{color:#94a3b8;font-size:11px;}"
        )
        vl = QVBoxLayout(dlg); vl.setSpacing(10); vl.setContentsMargins(20, 20, 20, 20)
        vl.addWidget(lbl("Логин и пароль роутера", "color:#94a3b8;font-size:11px;"))
        login_e = QLineEdit(login_def)
        login_e.setPlaceholderText("Логин")
        pass_e  = QLineEdit(pass_def)
        pass_e.setPlaceholderText("Пароль")
        pass_e.setEchoMode(QLineEdit.Password)
        save_cb = QCheckBox("Сохранить в настройках")
        save_cb.setChecked(bool(saved_login or saved_pass))
        vl.addWidget(login_e); vl.addWidget(pass_e); vl.addWidget(save_cb)
        ok_btn = QPushButton("Войти")
        ok_btn.clicked.connect(dlg.accept)
        vl.addWidget(ok_btn)
        if dlg.exec_() == QDialog.Accepted:
            new_creds = {
                "login":    login_e.text().strip(),
                "password": pass_e.text(),
            }
            if rtype == "hongdian":
                self._router_creds_hongdian = new_creds
                self._hd_token  = ""
                self._hd_opener = None
                self._hd_session_taken = False
                self._hd_pause_timer.stop()
                if save_cb.isChecked():
                    self.config["router_hongdian_login"]    = new_creds["login"]
                    self.config["router_hongdian_password"] = new_creds["password"]
                    save_config(self.config)
                QTimer.singleShot(100, lambda: self._hd_refresh(force=True))
            elif self._router_type == "mikrotik":
                self._router_creds_mikrotik = new_creds
                if save_cb.isChecked():
                    self.config["router_mikrotik_login"]    = new_creds["login"]
                    self.config["router_mikrotik_password"] = new_creds["password"]
                    save_config(self.config)
            elif self._router_type == "asus":
                self._router_creds_asus = new_creds
                if save_cb.isChecked():
                    self.config["router_asus_login"]    = new_creds["login"]
                    self.config["router_asus_password"] = new_creds["password"]
                    save_config(self.config)
                QTimer.singleShot(100, self._as_refresh)

    def _router_open_winbox(self):
        num = self._router_shop.text().strip()
        if not num:
            self.show_error("Введи номер магазина"); return
        import shutil
        winbox = self.config.get("winbox_path", "").strip()
        if not winbox or not os.path.exists(winbox):
            winbox = shutil.which("winbox") or shutil.which("winbox.exe") or ""
        if not winbox:
            self.show_error("Winbox не найден.\nУкажи путь в Настройки → Пути → Winbox.")
            return
        self._spawn([winbox, "rt%s" % num], creationflags=NO_WINDOW)

    def _router_open_config_dialog(self):
        """Диалог генерации конфига роутера (Hongdian / MikroTik)."""
        from PyQt5.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout,
                                     QLabel, QLineEdit, QPushButton,
                                     QComboBox, QStackedWidget, QFileDialog,
                                     QFormLayout, QFrame, QWidget)
        from PyQt5.QtCore import Qt

        # ── Вспомогательная функция: блок с заголовком ────────────────
        def _make_block(title, color_border):
            frame = QFrame()
            frame.setStyleSheet(
                "QFrame#cfg_block{background:rgba(255,255,255,0.03);"
                "border:1px solid %s;border-radius:8px;}" % color_border
            )
            frame.setObjectName("cfg_block")
            vlay = QVBoxLayout(frame)
            vlay.setContentsMargins(14, 10, 14, 12)
            vlay.setSpacing(8)
            title_lbl = QLabel(title)
            title_lbl.setStyleSheet(
                "color:%s;font-size:11px;font-weight:700;"
                "letter-spacing:1px;background:transparent;border:none;" % color_border
            )
            vlay.addWidget(title_lbl)
            form = QFormLayout()
            form.setSpacing(8)
            form.setContentsMargins(0, 0, 0, 0)
            form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
            vlay.addLayout(form)
            return frame, form

        def _field(placeholder, readonly=False):
            f = QLineEdit()
            f.setPlaceholderText(placeholder)
            if readonly:
                f.setReadOnly(True)
                f.setStyleSheet(
                    "QLineEdit{background:#161a27;border:1px solid #2d3748;"
                    "border-radius:6px;color:#94a3b8;padding:6px 10px;font-size:13px;"
                    "font-style:italic;}"
                )
            return f

        def _lbl(text):
            l = QLabel(text)
            l.setStyleSheet("color:#94a3b8;font-size:12px;background:transparent;border:none;")
            return l

        # ── Диалог ───────────────────────────────────────────────────
        dlg = QDialog(self)
        dlg.setWindowTitle("Генератор конфига роутера")
        dlg.setMinimumWidth(500)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;}"
            "QLabel{color:#e2e8f0;font-size:13px;}"
            "QLineEdit{background:#1e2130;border:1px solid #334155;border-radius:6px;"
            "color:#f1f5f9;padding:6px 10px;font-size:13px;}"
            "QLineEdit:focus{border:1px solid #3b82f6;}"
            "QComboBox{background:#1e2130;border:1px solid #334155;border-radius:6px;"
            "color:#f1f5f9;padding:6px 10px;font-size:13px;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#f1f5f9;}"
        )

        main_lay = QVBoxLayout(dlg)
        main_lay.setSpacing(12)
        main_lay.setContentsMargins(20, 20, 20, 20)

        # ── Выбор типа роутера ────────────────────────────────────────
        type_row = QHBoxLayout()
        type_row.addWidget(QLabel("Тип роутера:"))
        combo = QComboBox()
        combo.addItems(["Hongdian", "MikroTik"])
        combo.setFixedHeight(34)
        type_row.addWidget(combo)
        type_row.addStretch()
        main_lay.addLayout(type_row)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background:rgba(255,255,255,0.08);max-height:1px;border:none;")
        main_lay.addWidget(sep)

        # ── Стек форм ─────────────────────────────────────────────────
        stack = QStackedWidget()
        main_lay.addWidget(stack)

        # ──── Форма Hongdian ──────────────────────────────────────────
        hd_widget = QWidget()
        hd_outer = QVBoxLayout(hd_widget)
        hd_outer.setContentsMargins(0, 0, 0, 0)
        hd_outer.setSpacing(8)

        # ── Читаем IP из активной панели роутера ─────────────────────
        rtype = getattr(self, "_router_type", "")
        if rtype == "hongdian":
            auto_ext_ip  = getattr(self._hd_extip,    "text", lambda: "")()
            auto_int_ip  = getattr(self._hd_intip,    "text", lambda: "")()
            auto_dns1    = getattr(self._hd_wan_dns1, "text", lambda: "")()
            auto_dns2    = getattr(self._hd_wan_dns2, "text", lambda: "")()
            auto_gw      = getattr(self._hd_wan_gw,  "text", lambda: "")()
            auto_mask    = getattr(self._hd_wan_mask, "text", lambda: "")()
        elif rtype == "mikrotik":
            auto_ext_ip  = getattr(self._mt_extip,    "text", lambda: "")()
            auto_int_ip  = getattr(self._mt_intip,    "text", lambda: "")()
            auto_dns1    = getattr(self._mt_wan_dns1, "text", lambda: "")()
            auto_dns2    = getattr(self._mt_wan_dns2, "text", lambda: "")()
            auto_gw      = getattr(self._mt_wan_gw,  "text", lambda: "")()
            auto_mask    = getattr(self._mt_wan_mask, "text", lambda: "")()
        elif rtype == "asus":
            auto_ext_ip  = getattr(self._as_extip,    "text", lambda: "")()
            auto_int_ip  = getattr(self._as_intip,    "text", lambda: "")()
            auto_dns1    = getattr(self._as_wan_dns1, "text", lambda: "")()
            auto_dns2    = getattr(self._as_wan_dns2, "text", lambda: "")()
            auto_gw      = getattr(self._as_wan_gw,  "text", lambda: "")()
            auto_mask    = getattr(self._as_wan_mask, "text", lambda: "")()
        else:
            auto_ext_ip = auto_int_ip = auto_dns1 = auto_dns2 = auto_gw = auto_mask = ""
        for v in ["auto_ext_ip", "auto_int_ip", "auto_dns1", "auto_dns2", "auto_gw", "auto_mask"]:
            if locals()[v] == "—": exec("%s = ''" % v)
        # ── Блок 1: Номер магазина (красный, отдельно) ────────────────
        blk1, frm1 = _make_block("🏪  МАГАЗИН", "#ef4444")
        hd_shop = _field("например: 01234")
        shop_val = self._router_shop.text().strip()
        if shop_val:
            hd_shop.setText(shop_val)
        frm1.addRow(_lbl("Номер магазина:"), hd_shop)
        hd_outer.addWidget(blk1)

        # ── Блок 2: WAN + Сеть + DNS (синий) ─────────────────────────
        blk2, frm2 = _make_block("🌐  СЕТЬ / WAN / DNS", "#3b82f6")

        hd_ip     = _field(auto_ext_ip if auto_ext_ip else "например: 10.10.10.2",
                           readonly=bool(auto_ext_ip))
        if auto_ext_ip:
            hd_ip.setText(auto_ext_ip)
        hd_gw     = _field(auto_gw   if auto_gw   else "например: 10.10.10.1",   readonly=bool(auto_gw))
        if auto_gw:   hd_gw.setText(auto_gw)
        # Конвертируем маску в префикс если есть
        auto_prefix = ""
        if auto_mask and auto_mask != "—":
            try:
                parts = [int(o) for o in auto_mask.split(".")]
                bits = sum(bin(o).count("1") for o in parts)
                auto_prefix = str(bits)
            except Exception:
                pass

        hd_prefix = _field(auto_prefix if auto_prefix else "например: 30", readonly=bool(auto_prefix))
        if auto_prefix:
            hd_prefix.setText(auto_prefix)
        hd_dns1   = _field(auto_dns1 if auto_dns1 else "например: 192.168.200.20", readonly=bool(auto_dns1))
        if auto_dns1: hd_dns1.setText(auto_dns1)
        hd_dns2   = _field(auto_dns2 if auto_dns2 else "например: 192.168.200.10", readonly=bool(auto_dns2))
        if auto_dns2: hd_dns2.setText(auto_dns2)
        hd_lan    = _field(auto_int_ip if auto_int_ip else "например: 192.168.1.1",
                           readonly=bool(auto_int_ip))
        if auto_int_ip:
            hd_lan.setText(auto_int_ip)

        for ltext, field in [
            ("IP-адрес WAN:", hd_ip),
            ("Шлюз провайдера:", hd_gw),
            ("Префикс маски:", hd_prefix),
            ("DNS-1:", hd_dns1),
            ("DNS-2:", hd_dns2),
            ("Локальный IP:", hd_lan),
        ]:
            frm2.addRow(_lbl(ltext), field)

        hd_outer.addWidget(blk2)

        # ── Блок 3: VPN (красный) ─────────────────────────────────────
        blk3, frm3 = _make_block("🔒  VPN", "#ef4444")
        hd_vpnlog = _field("логин VPN")
        hd_vpnpas = _field("пароль VPN")
        frm3.addRow(_lbl("Логин VPN:"),  hd_vpnlog)
        frm3.addRow(_lbl("Пароль VPN:"), hd_vpnpas)
        hd_outer.addWidget(blk3)

        stack.addWidget(hd_widget)

        # ──── Форма MikroTik (заглушка) ───────────────────────────────
        mt_widget = QWidget()
        mt_lay = QVBoxLayout(mt_widget)
        mt_lay.setContentsMargins(0, 0, 0, 0)
        mt_placeholder = QLabel("⚙️  Шаблон для MikroTik пока не добавлен.\nДобавь .conf шаблон и поля по аналогии с Hongdian.")
        mt_placeholder.setStyleSheet("color:#64748b;font-size:13px;")
        mt_placeholder.setAlignment(Qt.AlignCenter)
        mt_lay.addWidget(mt_placeholder)
        stack.addWidget(mt_widget)

        combo.currentIndexChanged.connect(stack.setCurrentIndex)

        # ── Кнопки ────────────────────────────────────────────────────
        sep2 = QFrame(); sep2.setFrameShape(QFrame.HLine)
        sep2.setStyleSheet("background:rgba(255,255,255,0.08);max-height:1px;border:none;")
        main_lay.addWidget(sep2)

        btn_row = QHBoxLayout(); btn_row.setSpacing(10)
        btn_row.addStretch()

        cancel_btn = QPushButton("Отмена")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #334155;"
            "color:#94a3b8;border-radius:8px;font-size:13px;padding:0 18px;}"
            "QPushButton:hover{background:#2d3748;color:#e2e8f0;}"
        )
        cancel_btn.clicked.connect(dlg.reject)

        gen_btn = QPushButton("💾  Создать файл")
        gen_btn.setFixedHeight(34)
        gen_btn.setStyleSheet(
            "QPushButton{background:#1a2e1a;border:1px solid #22c55e;"
            "color:#86efac;border-radius:8px;font-size:13px;font-weight:600;padding:0 18px;}"
            "QPushButton:hover{background:#15803d;color:#fff;}"
        )

        btn_row.addWidget(cancel_btn)
        btn_row.addWidget(gen_btn)
        main_lay.addLayout(btn_row)

        # ── Генерация файла ───────────────────────────────────────────
        HONGDIAN_TEMPLATE = """\
!
! CLI configuration saved from vty
!   {DATE}
!
hostname rt{SHOP}
password i9elgqq9u9U=
!
interface eth0
 work mode wan
 gateway {GW}
 ip address {IP}/{PREFIX}
!
interface eth0.3
 work mode lan
!
interface br0
 ip address {LAN}/25
!
ip route 0.0.0.0/0 eth0
ipv6 route ::/0 modem
!
access-list ip input permit all any 68 interface br0 67
access-list ip input permit all any 1-65535 any 1-65535
access-list ip input permit icmp any any
access-list ip input permit all host 127.0.0.1 any
access-list ip input permit all 10.0.0.0/8 any
access-list ip input permit all 172.16.0.0/12 any
access-list ip input permit all 192.168.0.0/16 any
access-list ip input permit all host 92.242.41.228 any
access-list ip input permit all host 185.9.229.30 any
access-list ip input permit all host 213.221.11.234 any
access-list ip input permit all host 81.26.146.50 any
access-list ip input permit all host 85.12.223.67 any
access-list ip input permit all host 37.98.241.160 any
access-list ip input deny all any any
access-list ip input permit udp host 51.250.29.249 any
access-list ip input permit udp host 178.20.233.86 any
access-list ip input permit udp host 185.99.8.4 any
!
!
line vty
 exec-timeout 60 0
 fail-retry 5
 fail-timeout 5
 web-timeout 60
 cpu-limit 95
 mem-limit 95
!
interface modem 0
 dail_fun dhcp
 protocol ipv4v6
 simcard 1
 keepalive_switch off
 network-mode auto
 shutdown
!
!
!
!
!
!
!
service m2m
 login retry 5
 task retransmit 5
 heartbeat interval 60
 task timeout 40
 source interface default
 mode mqtt
 encryption off
 mqtt cert off
 auth off
 mqtt host 47.88.149.108
 mqtt port 55555
 shutdown
!
service snmp
 snmp port 161
 community u6CxgKrXoJi9pMGbsZnZtQ==
 mode SNMPv2c
 source interface default
 trap loopback 0
!
service syslog
 file size 1024
 logsize modem 1024
 destination 192.168.8.100
 server port 514
 shutdown
!
service ntp
 handwork date {NTP_DATE} time {NTP_TIME}
!
!
!
!
service dhcp
 domain name kari.local
 ipv6 mode stateful
 ipv6 state disable
 set ipv6 pool 2001:d0b0:3000:3001::2 2001:d0b0:3000:3001::ffff
 ipv6 lease time 86400
 set ip pool br0
 lease time 86400
 set dns 192.168.200.20 192.168.200.10
!
!
ip nat source interface modem masq
ip nat source interface eth0 masq
ip nat source interface vpdnpppoe masq
ip nat source interface eth0.3 masq
!
ip dns server {DNS1} {DNS2} 8.8.8.8 8.8.4.4
ipv6 dns server modem
!
!
!
!
interface wlan
 mode ap
 ip dhcp client
 ssid-space kari
 channel auto
 network bgn
 bandwidth 40M
 txpower 100
 security wpa2 encryption aes uomLmpStnoWFwb/FqKGql5KiqomWr4iHr6OkxqaOooK9pM/V
!
service webadmin
 admin username def password ida1jJGxt5GpiaTB
 admin username kadmin password vKGlx6mJp9q1mZnFtraEk6SZoq2mqdnO
 admin username 1line password vIq+waWfnq+2tpG9s6qA1A==
 port 80
!
service gps
 shutdown
!
!
interface loopback
!
interface wlanv0
 ssid-space kari_corp
 channel auto
 network b
 bandwidth 20M
 auth type 802.1X
 destination 192.168.201.228
 server port 50051
 server secret so6hu7+xvL+2mKDDsqfd0KnEpraj2JzCop6Vx72xg6ykoai/qquFgQ==
 shutdown
!
interface wlanv1
!
interface wlanv2
!
interface wlan_ac
 mode ap
 ip dhcp client
 ssid-space kari_5g
 channel auto
 bandwidth 80M
 country-code RU
 txpower 100
 security wpa2 encryption aes uomLmpStnoWFwb/FqKGql5KiqomWr4iHr6OkxqaOooK9pM/V
!
interface wlan1v0
 ssid-space kari_corp_5g
 channel auto
 bandwidth 20M
 auth type 802.1X
 destination 192.168.201.228
 server port 50051
 server secret so6hu7+xvL+2mKDDsqfd0KnEpraj2JzCop6Vx72xg6ykoai/qquFgQ==
 shutdown
!
!
!
service openvpn rule 0
 mode client
 dev tun
 protocol udp
 destination 185.99.8.4
 port 1206
 compress NONE
 nobind true
 authentication auth
 ca SPN01-ca.crt
 tls SPN01-ta.key
 direction Normal
 cipher AES-256-CBC
 encrypt SHA512
 username {VPN_LOGIN}
 password {VPN_PASS}
 keepalive 10
 running_mode none
 setting tun-mtu 1360
!
service openvpn rule 1
 mode client
 dev tun
 protocol udp
 destination 84.23.61.130
 port 1194
 compress NONE
 nobind true
 authentication auth
 ca SPN02-ca.crt
 tls SPN02-ta.key
 direction Normal
 cipher AES-256-CBC
 encrypt SHA512
 username {VPN_LOGIN}
 password {VPN_PASS}
 keepalive 10
 running_mode backup
 check dest_ip 172.16.252.10
 check interval 10
 check retry 2
 setting tun-mtu 1360
 shutdown
!
select openvpn interface
 main interface eth0
 back interface modem
!
!
!
!
!
!
service mc
 shutdown
!
service remote-access
 interface eth0 port 5123,23,80,443
 interface wlan0 port 5123,23,80,443
 interface modem port 5123,23,80,443
 interface pppoe port 5123,23,80,443
!
!
service ddos
!
service port-scan
!
!
!
!
!
!
service portal
!
!
service spi-filter
 limit ddos on
 limit port scan on
 limit ip spoof off
 limit land attack off
 limit syn flood off
 limit proxy off
 limit cookies off
 limit activeX off
 limit java applets off
 limit multicast off
 limit ident off
 limit wan snmp off
 limit nat redirection off
!
"""

        def _generate():
            import datetime
            router_type = combo.currentText()

            if router_type == "Hongdian":
                shop   = hd_shop.text().strip()
                gw     = hd_gw.text().strip()
                ip     = hd_ip.text().strip()
                prefix = hd_prefix.text().strip()
                lan    = hd_lan.text().strip()
                dns1   = hd_dns1.text().strip()
                dns2   = hd_dns2.text().strip()
                vpnlog = hd_vpnlog.text().strip()
                vpnpas = hd_vpnpas.text()

                missing = [n for n, v in [
                    ("Номер магазина", shop), ("Шлюз провайдера", gw),
                    ("IP-адрес WAN", ip), ("Префикс маски", prefix),
                    ("Локальный IP", lan), ("DNS-1", dns1), ("DNS-2", dns2),
                    ("Логин VPN", vpnlog), ("Пароль VPN", vpnpas),
                ] if not v]

                if missing:
                    from PyQt5.QtWidgets import QMessageBox
                    QMessageBox.warning(dlg, "Не заполнено",
                                        "Заполни поля:\n" + "\n".join(missing))
                    return

                now = datetime.datetime.now()
                date_str  = now.strftime("%Y/%m/%d %H:%M:%S")
                ntp_date  = now.strftime("%m%d%Y")
                ntp_time  = now.strftime("%H%M%S")

                content = HONGDIAN_TEMPLATE.format(
                    DATE=date_str, SHOP=shop,
                    GW=gw, IP=ip, PREFIX=prefix, LAN=lan,
                    DNS1=dns1, DNS2=dns2,
                    NTP_DATE=ntp_date, NTP_TIME=ntp_time,
                    VPN_LOGIN=vpnlog, VPN_PASS=vpnpas,
                )
                filename = "%s.conf" % shop
            else:
                from PyQt5.QtWidgets import QMessageBox
                QMessageBox.information(dlg, "MikroTik",
                                        "Шаблон MikroTik пока не добавлен.")
                return

            save_path, _ = QFileDialog.getSaveFileName(
                dlg, "Сохранить конфиг", filename,
                "Config files (*.conf);;All files (*)"
            )
            if not save_path:
                return

            with open(save_path, "w", encoding="utf-8") as f:
                f.write(content)

            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.information(dlg, "Готово",
                                    "Файл сохранён:\n%s" % save_path)
            dlg.accept()

        gen_btn.clicked.connect(_generate)
        dlg.exec_()

    def _router_open_web(self):
        num = self._router_shop.text().strip()
        if not num:
            self.show_error("Введи номер магазина"); return

        rtype = getattr(self, "_router_type", "")
        url_text = self._router_url_lbl.text().strip()
        base = url_text if url_text.startswith("http") else "http://rt%s" % num

        if rtype == "asus":
            # ASUS Tomato — Basic Auth прямо в URL
            creds = self._router_creds_asus
            login = creds.get("login", "")
            pwd   = creds.get("password", "")
            if login and pwd:
                from urllib.parse import quote
                auth_base = base.replace("http://", "http://%s:%s@" % (
                    quote(login, safe=""), quote(pwd, safe="")))
                QDesktopServices.openUrl(QUrl(auth_base))
            else:
                QDesktopServices.openUrl(QUrl(base))

        elif rtype == "hongdian":
            # Hongdian — открываем страницу после авторизации через временный HTML
            import tempfile, os
            creds = self._router_creds_hongdian
            login = creds.get("login", "")
            pwd   = creds.get("password", "")
            if login and pwd:
                # Создаём временный HTML который автоматически сабмитит форму логина
                html = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>Вход...</title></head>
<body onload="document.forms[0].submit()">
<form method="post" action="{base}/gui/login.cgi">
<input type="hidden" name="user" value="{login}">
<input type="hidden" name="pass" value="{pwd}">
</form>
<p>Выполняется вход...</p>
</body></html>""".format(base=base, login=login, pwd=pwd)
                tmp = tempfile.NamedTemporaryFile(
                    suffix=".html", delete=False,
                    mode="w", encoding="utf-8"
                )
                tmp.write(html); tmp.close()
                QDesktopServices.openUrl(QUrl.fromLocalFile(tmp.name))
            else:
                QDesktopServices.openUrl(QUrl(base))

        elif rtype == "mikrotik":
            # MikroTik WebFig — Basic Auth в URL
            creds = self._router_creds_mikrotik
            login = creds.get("login", "")
            pwd   = creds.get("password", "")
            if login and pwd:
                from urllib.parse import quote
                auth_base = base.replace("http://", "http://%s:%s@" % (
                    quote(login, safe=""), quote(pwd, safe="")))
                QDesktopServices.openUrl(QUrl(auth_base))
            else:
                QDesktopServices.openUrl(QUrl(base))

        else:
            QDesktopServices.openUrl(QUrl(base))

    # ── Hongdian — обновление данных ─────────────────────────────────

    def _hd_refresh(self, force=False):
        num = self._router_shop.text().strip()
        if not num: return
        login    = self._router_creds_hongdian.get("login", "")
        password = self._router_creds_hongdian.get("password", "")
        if not login:
            self._router_status_lbl.setText("⚠️  Нажми «Войти» чтобы ввести логин/пароль")
            return

        if self._hd_session_taken and not force:
            # Сессию сейчас держит кто-то другой (зашли напрямую в веб-морду).
            # Не долбимся логином каждые 30 сек — само попробует переподключиться
            # позже (см. _hd_pause_timer), либо жми «Обновить», чтобы забрать
            # сессию себе прямо сейчас.
            return

        if force:
            self._hd_session_taken = False
            self._hd_pause_timer.stop()
            self._hd_opener = None   # форсируем честный релогин, забираем сессию себе

        # Получаем внутренний и внешний IP (из кэша карточки магазина если есть)
        try:
            int_ip = socket.gethostbyname("rt" + num)
        except Exception:
            int_ip = ""
        ext_ip = get_external_ip(num) or ""
        self._hd_intip.setText(int_ip or "—")
        self._hd_extip.setText(ext_ip or "—")

        worker = _HongdianWorker(num, login, password, self._hd_token, self._hd_opener)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(self._hd_on_result)
        worker.token_updated.connect(lambda t: setattr(self, "_hd_token", t))
        worker.opener_updated.connect(lambda o: setattr(self, "_hd_opener", o))
        worker.result.connect(lambda *_: thread.quit())
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        thread.start()
        self._hd_worker_thread = thread
        self._hd_worker = worker
        self._router_status_lbl.setText("⏳ Загружаю данные…")

    def _hd_resume_after_pause(self):
        """Пробуем автоматически переподключиться после паузы —
        возможно, человек уже закрыл веб-морду роутера."""
        self._hd_session_taken = False
        if self._router_type == "hongdian":
            self._hd_refresh()

    def _hd_on_result(self, data: dict):
        if data.get("session_taken"):
            # Сессию перехватили (кто-то зашёл в веб-морду роутера напрямую).
            # Уступаем и не долбимся логином — ждём паузу, потом попробуем сами,
            # либо пользователь нажмёт «Обновить».
            self._hd_opener = None
            self._hd_session_taken = True
            self._hd_auto_timer.stop()
            self._router_status_lbl.setText(
                "⏸  В веб-морду роутера зашли напрямую — уступаю сессию. "
                "Попробую снова через 3 мин, либо нажми «Обновить»."
            )
            self._hd_pause_timer.start(180000)
            return

        err = data.get("error", "")
        if err:
            self._hd_opener = None
            self._router_status_lbl.setText("❌  %s" % err)
            return

        self._hd_session_taken = False

        self._router_status_lbl.setText("✅  Тип определён")
        self._hd_uptime.setText(data.get("uptime", "—"))
        self._hd_wan_ip.setText(data.get("wan_ip",   "—"))
        self._hd_wan_mask.setText(data.get("wan_mask", "—"))
        self._hd_wan_gw.setText(data.get("wan_gw",   "—"))
        self._hd_wan_dns1.setText(data.get("wan_dns1", "—"))
        self._hd_wan_dns2.setText(data.get("wan_dns2", "—"))

        def _fmt(kb):
            try:
                v = int(kb)
                if v >= 1024: return "%.1f Mb/s" % (v / 1024)
                return "%d Kb/s" % v
            except Exception:
                return str(kb)

        for i, (lbl_up, lbl_dn) in enumerate(
                zip(self._hd_wan_up, self._hd_wan_dn)):
            lbl_up.setText(_fmt(data.get("wan_up_%d" % i, "0")))
            lbl_dn.setText(_fmt(data.get("wan_dn_%d" % i, "0")))

        for i, (lbl_up, lbl_dn) in enumerate(
                zip(self._hd_lan_up, self._hd_lan_dn)):
            lbl_up.setText(_fmt(data.get("lan_up_%d" % i, "0")))
            lbl_dn.setText(_fmt(data.get("lan_dn_%d" % i, "0")))

        from datetime import datetime as _dt
        self._hd_last_update.setText("Обновлено: %s" % _dt.now().strftime("%H:%M:%S"))
        if not self._hd_auto_timer.isActive():
            self._hd_auto_timer.start()

    def _hd_reboot(self):
        import logging as _log
        num = self._router_shop.text().strip()
        login    = self._router_creds_hongdian.get("login", "")
        password = self._router_creds_hongdian.get("password", "")
        _log.warning("HD reboot called: num=%r login=%r", num, bool(login))
        if not num: return
        if not login:
            self._router_status_lbl.setText("⚠️  Нажми «Войти» чтобы ввести логин/пароль")
            return
        reply = QMessageBox.question(
            self, "Перезагрузка роутера",
            "Перезагрузить роутер магазина %s?\n\nМагазин потеряет связь на ~1-2 минуты." % num,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        _log.warning("HD reboot dialog answer: %r", reply == QMessageBox.Yes)
        if reply != QMessageBox.Yes: return

        worker = _HongdianRebootWorker(num, login, password, self._hd_token, self._hd_opener)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(lambda ok, msg: self._router_status_lbl.setText(
            ("✅  " if ok else "❌  ") + msg))
        # роутер сейчас уйдёт в перезагрузку — старая сессия в любом случае умрёт
        worker.result.connect(lambda *_: setattr(self, "_hd_opener", None))
        worker.opener_updated.connect(lambda o: setattr(self, "_hd_opener", o))
        worker.result.connect(lambda *_: thread.quit())
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        self._hd_reboot_worker = worker   # держим ссылку
        self._hd_reboot_thread = thread
        thread.start()
        _log.warning("HD reboot thread started: %r", thread.isRunning())
        self._hd_auto_timer.stop()
        self._router_status_lbl.setText("⏳ Отправляю команду перезагрузки…")

    # ── ASUS — обновление данных ─────────────────────────────────────

    def _as_refresh(self):
        num      = self._router_shop.text().strip()
        if not num: return
        login    = self._router_creds_asus.get("login", "")
        password = self._router_creds_asus.get("password", "")
        if not login:
            self._router_status_lbl.setText("⚠️  Нажми «Войти» чтобы ввести логин/пароль")
            return

        worker = _AsusWorker(num, login, password)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(self._as_on_result)
        worker.result.connect(lambda *_: thread.quit())
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        self._as_worker = worker
        self._as_thread = thread
        thread.start()
        self._router_status_lbl.setText("⏳ Загружаю данные…")

    def _as_on_result(self, data: dict):
        err = data.get("error", "")
        if err:
            self._router_status_lbl.setText("❌  %s" % err)
            return
        self._router_status_lbl.setText("✅  Тип определён")
        self._as_intip.setText(data.get("int_ip", "—"))
        self._as_extip.setText(data.get("ext_ip", "—"))
        self._as_uptime.setText(data.get("uptime", "—"))
        self._as_cpu.setText(data.get("cpu", "—"))
        self._as_ram.setText(data.get("ram", "—"))
        self._as_wan_ip.setText(data.get("ext_ip",   "—"))
        self._as_wan_mask.setText(data.get("wan_mask", "—"))
        self._as_wan_gw.setText(data.get("wan_gw",   "—"))
        self._as_wan_dns1.setText(data.get("wan_dns1", "—"))
        self._as_wan_dns2.setText(data.get("wan_dns2", "—"))
        from datetime import datetime as _dt
        self._as_last_update.setText("Обновлено: %s" % _dt.now().strftime("%H:%M:%S"))
        if not self._as_auto_timer.isActive():
            self._as_auto_timer.start()

    def _as_reboot(self):
        num      = self._router_shop.text().strip()
        if not num: return
        login    = self._router_creds_asus.get("login", "")
        password = self._router_creds_asus.get("password", "")
        if not login:
            self._router_status_lbl.setText("⚠️  Нажми «Войти» чтобы ввести логин/пароль")
            return
        reply = QMessageBox.question(
            self, "Перезагрузка роутера",
            "Перезагрузить роутер магазина %s?\n\nМагазин потеряет связь на ~1-2 минуты." % num,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes: return

        worker = _AsusWorker(num, login, password, reboot=True)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(lambda d: self._router_status_lbl.setText(
            "✅  Команда перезагрузки отправлена" if not d.get("error")
            else "❌  " + d.get("error", "")))
        worker.result.connect(lambda *_: thread.quit())
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        self._as_reboot_worker = worker
        self._as_reboot_thread = thread
        thread.start()
        self._as_auto_timer.stop()
        self._router_status_lbl.setText("⏳ Отправляю команду перезагрузки…")

    # ── MikroTik — обновление данных ────────────────────────────────

    def _mt_refresh(self):
        num      = self._router_shop.text().strip()
        if not num: return
        login    = self._router_creds_mikrotik.get("login", "")
        password = self._router_creds_mikrotik.get("password", "")
        if not login:
            self._router_status_lbl.setText("⚠️  Нажми «Войти» чтобы ввести логин/пароль")
            return

        try:
            int_ip = socket.gethostbyname("rt" + num)
        except Exception:
            int_ip = ""
        ext_ip = get_external_ip(num) or ""
        self._mt_intip.setText(int_ip or "—")
        self._mt_extip.setText(ext_ip or "—")

        worker = _MikroTikWorker(num, login, password)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(self._mt_on_result)
        worker.result.connect(lambda *_: thread.quit())
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        self._mt_worker = worker
        self._mt_thread = thread
        thread.start()
        self._router_status_lbl.setText("⏳ Загружаю данные…")

    def _mt_on_result(self, data: dict):
        err = data.get("error", "")
        if err:
            self._router_status_lbl.setText("❌  %s" % err)
            return

        self._router_status_lbl.setText("✅  Тип определён")
        self._mt_uptime.setText(data.get("uptime", "—"))
        self._mt_cpu.setText(data.get("cpu", "—"))
        self._mt_ram.setText(data.get("ram", "—"))
        self._mt_wan_tx.setText(data.get("wan_tx", "—"))
        self._mt_wan_rx.setText(data.get("wan_rx", "—"))
        self._mt_wan_ip.setText(data.get("wan_ip",   "—"))
        self._mt_wan_mask.setText(data.get("wan_mask", "—"))
        self._mt_wan_gw.setText(data.get("wan_gw",   "—"))
        self._mt_wan_dns1.setText(data.get("wan_dns1", "—"))
        self._mt_wan_dns2.setText(data.get("wan_dns2", "—"))

        from datetime import datetime as _dt
        self._mt_last_update.setText("Обновлено: %s" % _dt.now().strftime("%H:%M:%S"))
        if not self._mt_auto_timer.isActive():
            self._mt_auto_timer.start()

    def _mt_reboot(self):
        num      = self._router_shop.text().strip()
        if not num: return
        login    = self._router_creds_mikrotik.get("login", "")
        password = self._router_creds_mikrotik.get("password", "")
        if not login:
            self._router_status_lbl.setText("⚠️  Нажми «Войти» чтобы ввести логин/пароль")
            return
        reply = QMessageBox.question(
            self, "Перезагрузка роутера",
            "Перезагрузить роутер магазина %s?\n\nМагазин потеряет связь на ~1-2 минуты." % num,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes: return

        worker = _MikroTikWorker(num, login, password, reboot=True)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.result.connect(lambda d: self._router_status_lbl.setText(
            "✅  Команда перезагрузки отправлена" if not d.get("error")
            else "❌  " + d.get("error", "")))
        worker.result.connect(lambda *_: thread.quit())
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        self._mt_reboot_worker = worker
        self._mt_reboot_thread = thread
        thread.start()
        self._mt_auto_timer.stop()
        self._router_status_lbl.setText("⏳ Отправляю команду перезагрузки…")



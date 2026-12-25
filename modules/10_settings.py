# -*- coding: utf-8 -*-
# MAoS · модуль «settings» — панель настроек.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class SettingsPanel(QWidget):
    theme_applied  = pyqtSignal(dict)
    creds_saved    = pyqtSignal(dict)
    paths_saved    = pyqtSignal(dict)
    config_changed = pyqtSignal(dict)  # реалтайм изменение темы
    pet_action     = pyqtSignal(str)   # «покормить», «принести мем», «вернуть мышку»

    def __init__(self, config: dict, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.config = config
        self._build()

    def _build(self):
        self.setFixedWidth(620)
        self.setStyleSheet("""
            QWidget  { background:#0f1117; color:#e2e8f0;
                       font-family:'Segoe UI'; font-size:13px; }
            QLineEdit { background:#1e2130; border:1px solid #2d3748;
                        border-radius:6px; padding:5px 10px;
                        color:#f1f5f9; font-size:13px; }
            QLineEdit:focus { border-color:#3b82f6; }
            QPushButton { background:#1e2130; border:1px solid #2d3748;
                          border-radius:6px; color:#e2e8f0;
                          font-size:13px; font-weight:600; padding:5px 12px; }
            QPushButton:hover { background:#2d3748; }
            QScrollArea { border:none; background:transparent; }
            QScrollBar:vertical { background:transparent; width:8px; margin:2px; }
            QScrollBar:horizontal { background:transparent; height:8px; margin:2px; }
            QScrollBar::handle { background:#2d3748; border-radius:3px; min-height:24px; min-width:24px; }
            QScrollBar::handle:hover { background:#475569; }
            QScrollBar::add-line, QScrollBar::sub-line { width:0; height:0; }
            QScrollBar::add-page, QScrollBar::sub-page { background:transparent; }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)

        # ── Заголовок ─────────────────────────────────────────────────
        hdr = QWidget(); hdr.setFixedHeight(40)
        hdr.setStyleSheet("background:#161b27;border-bottom:1px solid #1e2130;")
        hl = QHBoxLayout(hdr); hl.setContentsMargins(16, 0, 8, 0)
        t = QLabel("⚙️  Настройки")
        t.setStyleSheet("font-size:13px;font-weight:700;color:#e2e8f0;background:transparent;")
        hl.addWidget(t); hl.addStretch()
        cls = QPushButton("✕"); cls.setFixedSize(28, 26)
        cls.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#64748b;font-size:13px;}"
            "QPushButton:hover{background:#ef4444;color:#fff;border-radius:6px;}"
        )
        cls.clicked.connect(self.hide)
        hl.addWidget(cls)
        root.addWidget(hdr)

        # ── Тело: сайдбар + контент ───────────────────────────────────
        body = QHBoxLayout(); body.setContentsMargins(0, 0, 0, 0); body.setSpacing(0)

        # Левый навбар
        nav = QWidget(); nav.setFixedWidth(150)
        nav.setStyleSheet("background:#0a0d14;border-right:1px solid #1e2130;")
        nav_lay = QVBoxLayout(nav); nav_lay.setContentsMargins(6, 12, 6, 12); nav_lay.setSpacing(2)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("background:transparent;")

        tabs = [
            ("🎨  Тема",         self._tab_theme()),
            ("🖥  Интерфейс",    self._tab_interface()),
            ("🐭  Питомец",      self._tab_pet()),
            ("🖱  Поведение",    self._tab_behavior()),
            ("🔑  Авторизация",  self._tab_auth()),
            ("📁  Пути",         self._tab_paths()),
            ("⬇  Загрузки",     self._tab_downloads()),
        ]

        self._nav_btns = []
        self._nav_lay = nav_lay
        self._nav_hooks = {}
        for i, (label, widget) in enumerate(tabs):
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setFixedHeight(36)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            btn.setCursor(QCursor(Qt.PointingHandCursor))
            btn.setStyleSheet(
                "QPushButton{background:transparent;color:#64748b;"
                "font-size:12px;font-weight:500;text-align:left;padding-left:12px;"
                "border:none;border-left:3px solid transparent;border-radius:6px;}"
                "QPushButton:hover{background:rgba(255,255,255,0.05);color:#cbd5e1;}"
            )
            btn.clicked.connect(lambda _, idx=i: self._nav_switch(idx))
            nav_lay.addWidget(btn)
            self.stack.addWidget(self._scrollable(widget))
            self._nav_btns.append(btn)

        nav_lay.addStretch()
        # кто разработчик
        dev = QLabel('<span style="color:#475569;font-size:10px;">MAoS v%s</span><br>'
                     '<span style="color:#64748b;font-size:10px;">Разработчик:</span><br>'
                     '<a href="https://t.me/%s" style="color:#60a5fa;font-size:12px;font-weight:700;'
                     'text-decoration:none;">✈&nbsp;@%s</a>' % (APP_VERSION, DEV_TG, DEV_TG))
        dev.setWordWrap(True)
        dev.setTextFormat(Qt.RichText)
        dev.setOpenExternalLinks(True)
        dev.setToolTip("Написать разработчику в Telegram")
        dev.setStyleSheet("background:transparent;border:none;padding:6px 8px;")
        nav_lay.addWidget(dev)
        nav_sc = QScrollArea()                 # на крупном размере интерфейса меню тоже прокручивается
        nav_sc.setWidgetResizable(True)
        nav_sc.setFixedWidth(150)
        nav_sc.setFrameShape(QFrame.NoFrame)
        nav_sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        nav_sc.setStyleSheet("QScrollArea{background:#0a0d14;border:none;border-right:1px solid #1e2130;}")
        nav.setFixedWidth(148)
        nav_sc.setWidget(nav)
        body.addWidget(nav_sc)

        # Контент с отступами
        content_wrap = QWidget()
        content_wrap.setStyleSheet("background:#0f1117;")
        cw_lay = QVBoxLayout(content_wrap)
        cw_lay.setContentsMargins(20, 16, 20, 16); cw_lay.setSpacing(0)
        cw_lay.addWidget(self.stack)
        body.addWidget(content_wrap, 1)

        root.addLayout(body)
        self._nav_switch(0)

    @staticmethod
    def _scrollable(widget):
        """Раздел в прокрутке: на крупном размере интерфейса настройки не влезают в экран."""
        if isinstance(widget, QScrollArea):
            return widget
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)       # по ширине — всегда вписываем
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        widget.setMinimumWidth(0)
        widget.setSizePolicy(QSizePolicy.Ignored, widget.sizePolicy().verticalPolicy())  # ширина = ширине окна
        # длинные подписи — с переносом, иначе раздел шире окна и уезжает вправо
        for l_ in widget.findChildren(QLabel):
            if not l_.wordWrap() and len(l_.text()) > 45 and "<img" not in l_.text():
                l_.setWordWrap(True)
                l_.setMinimumWidth(0)
        sc.setWidget(widget)
        sc.viewport().setAutoFillBackground(False)
        widget.setAutoFillBackground(False)
        return sc

    def add_page(self, label, widget, pos=None, on_open=None):
        """Добавить раздел снаружи (например, «Достижения» из главного окна)."""
        widget = self._scrollable(widget)
        pos = len(self._nav_btns) if pos is None else max(0, min(pos, len(self._nav_btns)))
        btn = QPushButton(label)
        btn.setCheckable(True)
        btn.setFixedHeight(36)
        btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        btn.setCursor(QCursor(Qt.PointingHandCursor))
        btn.setStyleSheet(self._nav_btns[0].styleSheet() if self._nav_btns else "")
        self._nav_lay.insertWidget(pos, btn)
        self.stack.insertWidget(pos, widget)
        self._nav_btns.insert(pos, btn)
        if on_open is not None:
            self._nav_hooks[id(widget)] = on_open
        cur = self.stack.currentWidget()
        for i, b in enumerate(self._nav_btns):
            try:
                b.clicked.disconnect()
            except TypeError:
                pass
            b.clicked.connect(lambda _, idx=i: self._nav_switch(idx))
        self._nav_switch(max(0, self.stack.indexOf(cur)))

    def open_tab(self, keyword):
        for i, b in enumerate(self._nav_btns):
            if keyword in b.text():
                self._nav_switch(i)
                return True
        return False

    def _nav_switch(self, idx):
        self.stack.setCurrentIndex(idx)
        hook = getattr(self, "_nav_hooks", {}).get(id(self.stack.widget(idx)))
        if hook is not None:
            try:
                hook()
            except Exception:
                pass
        accent = self.config.get("accent", "#3b82f6")
        for i, btn in enumerate(self._nav_btns):
            if i == idx:
                c = QColor(accent)
                rgba = "rgba(%d,%d,%d,0.12)" % (c.red(), c.green(), c.blue())
                btn.setChecked(True)
                btn.setStyleSheet(
                    "QPushButton{background:%s;color:#ffffff;"
                    "font-size:12px;font-weight:700;text-align:left;padding-left:12px;"
                    "border:none;border-left:3px solid %s;border-radius:6px;}" % (rgba, accent)
                )
            else:
                btn.setChecked(False)
                btn.setStyleSheet(
                    "QPushButton{background:transparent;color:#64748b;"
                    "font-size:12px;font-weight:500;text-align:left;padding-left:12px;"
                    "border:none;border-left:3px solid transparent;border-radius:6px;}"
                    "QPushButton:hover{background:rgba(255,255,255,0.05);color:#cbd5e1;}"
                )

    # ── вкладка Тема ──────────────────────────────────────────────────
    # Готовые темы (цвета + акцент) и фон окна. Всё применяется сразу по
    # клику, без кнопки «Применить».
    def _tab_theme(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(4, 4, 4, 4); lay.setSpacing(8)

        lay.addWidget(self._sep("ТЕМА"))
        grid = QGridLayout(); grid.setSpacing(8)
        self._theme_cards = {}
        for i, t in enumerate(_theme.THEMES):
            card = _ThemePickCard(t["id"], t["name"], _theme.theme_preview(t["id"], 128, 70))
            card.clicked.connect(lambda _, tid=t["id"]: self._pick_theme(tid))
            grid.addWidget(card, i // 3, i % 3)
            self._theme_cards[t["id"]] = card
        lay.addLayout(grid)

        lay.addSpacing(6)
        lay.addWidget(self._sep("ФОН ОКНА"))
        bgrid = QGridLayout(); bgrid.setSpacing(8)
        self._bg_cards = {}
        for i, (mode, title) in enumerate(_theme.BACKGROUNDS):
            card = _ThemePickCard(mode, title, None, height=46)
            card.clicked.connect(lambda _, m=mode: self._pick_bg_mode(m))
            bgrid.addWidget(card, i // 3, i % 3)
            self._bg_cards[mode] = card
        lay.addLayout(bgrid)

        img_row = QHBoxLayout(); img_row.setSpacing(6)
        self._img_lbl = QLabel()
        self._img_lbl.setStyleSheet("color:#64748b;font-size:11px;")
        self._img_lbl.setWordWrap(True)
        self._img_pick_btn = QPushButton("📂  Выбрать файл…")
        self._img_pick_btn.setFixedHeight(26)
        self._img_pick_btn.setMinimumWidth(150)
        self._img_pick_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#cbd5e1;font-size:11px;font-weight:600;padding:0 10px;}"
            "QPushButton:hover{border-color:#3b82f6;color:#ffffff;}")
        self._img_pick_btn.clicked.connect(self._pick_image)
        self._img_clr_btn = QPushButton("✕")
        self._img_clr_btn.setFixedSize(26, 26)
        self._img_clr_btn.setToolTip("Убрать свою картинку")
        self._img_clr_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #7f1d1d;"
            "color:#f87171;border-radius:6px;font-size:11px;padding:0;}"
            "QPushButton:hover{background:#7f1d1d;}")
        self._img_clr_btn.clicked.connect(self._clear_image)
        img_row.addWidget(self._img_lbl, 1)
        img_row.addWidget(self._img_pick_btn)
        img_row.addWidget(self._img_clr_btn)
        lay.addLayout(img_row)

        lay.addLayout(self._overlay_row())
        self._cb_bg_anim = QCheckBox("Анимировать фон и мышку, когда MAoS в фоне")
        self._cb_bg_anim.setStyleSheet("QCheckBox{color:#e2e8f0;font-size:12px;}")
        self._cb_bg_anim.setChecked(bool(self.config.get("anim_in_background", False)))
        self._cb_bg_anim.toggled.connect(self._on_bg_anim)
        lay.addWidget(self._cb_bg_anim)
        hint = QLabel("Выключено — живые фоны, GIF и мышка замирают, когда ты переключаешься "
                      "в другое окно, и не нагружают компьютер. Свёрнутое окно не анимируется никогда.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(hint)
        lay.addStretch()

        self._refresh_theme_tab()
        return w

    def _sep(self, text):
        l = QLabel(text)
        l.setStyleSheet("color:#475569;font-size:10px;font-weight:700;letter-spacing:1px;")
        return l

    def _overlay_row(self):
        row = QHBoxLayout(); row.setSpacing(8)
        cap = QLabel("Затемнение фона:")
        cap.setStyleSheet("color:#94a3b8;font-size:12px;")
        row.addWidget(cap)
        self._ov_slider = QSlider(Qt.Horizontal)
        self._ov_slider.setRange(0, 95)
        self._ov_slider.setValue(int(self.config.get("overlay_opacity", 60)))
        self._ov_slider.setStyleSheet(
            "QSlider::groove:horizontal{background:#2d3748;height:4px;border-radius:2px;}"
            "QSlider::handle:horizontal{background:#3b82f6;width:14px;height:14px;"
            "margin:-5px 0;border-radius:7px;}"
            "QSlider::sub-page:horizontal{background:#3b82f6;border-radius:2px;}")
        self._ov_lbl = QLabel("%d%%" % self._ov_slider.value())
        self._ov_lbl.setFixedWidth(34)
        self._ov_lbl.setStyleSheet("color:#94a3b8;font-size:12px;")
        self._ov_slider.valueChanged.connect(self._on_overlay)
        row.addWidget(self._ov_slider, 1); row.addWidget(self._ov_lbl)
        return row

    def _on_bg_anim(self, on):
        self.config["anim_in_background"] = bool(on)
        self.config_changed.emit(dict(self.config))

    # ── вкладка Питомец ──────────────────────────────────────────────
    def _tab_pet(self):
        w = QWidget()
        self._pet_tab_root = w
        lay = QVBoxLayout(w); lay.setContentsMargins(4, 4, 4, 4); lay.setSpacing(9)
        cb_ss = "QCheckBox{color:#e2e8f0;font-size:12px;}"
        cmb_ss = ("QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
                  "padding:2px 8px;color:#e2e8f0;font-size:12px;}"
                  "QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;"
                  "selection-background-color:#3b82f6;border:1px solid #2d3748;}")
        cap_ss = "color:#94a3b8;font-size:12px;"
        btn_ss = ("QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
                  "color:#e2e8f0;font-size:12px;font-weight:600;padding:5px 12px;}"
                  "QPushButton:hover{border-color:#3b82f6;color:#ffffff;}")

        lay.addWidget(self._sep("МЫШКА"))
        self._cb_pet = QCheckBox("Показывать мышку в окне MAoS")
        self._cb_pet.setStyleSheet(cb_ss)
        self._cb_pet.setChecked(bool(self.config.get("pet_enabled", True)))
        self._cb_pet.toggled.connect(lambda on: self._pet_set("pet_enabled", bool(on)))
        lay.addWidget(self._cb_pet)

        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Имя:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_name = QLineEdit(self.config.get("pet_name", "") or "")
        self._pet_name.setPlaceholderText(pet_default_name(self.config))
        self._pet_name.setMaxLength(20)
        self._pet_name.setFixedHeight(28)
        self._pet_name.editingFinished.connect(
            lambda: self._pet_set("pet_name", self._pet_name.text().strip()))
        row.addWidget(self._pet_name, 1)
        lay.addLayout(row)

        lay.addSpacing(4)
        lay.addWidget(self._sep("ОТНОШЕНИЯ"))
        self._rel_bar = _PetRelBar(float(self.config.get("pet_rel", 40.0)))
        lay.addWidget(self._rel_bar)
        rh = QLabel("Радуют: погладить, сыр, игры и твоя работа. Злят: мемы чаще трёх за 10 минут, схватить по дороге "
                    "к сыру, швырять, трясти окно. Чем хуже отношения — тем резче фразы, чаще пакости и "
                    "тем неохотнее даётся гладиться. Без обид отношения сами потихоньку налаживаются.")
        rh.setWordWrap(True); rh.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(rh)
        self._cb_swear = QCheckBox("Ругается матом (с цензурой: п**ец, бл*)")
        self._cb_swear.setStyleSheet(cb_ss)
        self._cb_swear.setChecked(bool(self.config.get("pet_swear", True)))
        self._cb_swear.setToolTip("Чем хуже отношения — тем чаще. Без звёздочек не ругается никогда.")
        self._cb_swear.toggled.connect(lambda on: self._pet_set("pet_swear", bool(on)))
        lay.addWidget(self._cb_swear)
        row = QHBoxLayout(); row.setSpacing(8)
        b = QPushButton("📔  Дневник мышки"); b.setStyleSheet(btn_ss); b.setFixedHeight(30)
        b.clicked.connect(lambda: self.pet_action.emit("diary"))
        row.addWidget(b)
        dh = QLabel("Каждый день пишет, как ты работал, сколько гладил и что творил. "
                    "Радуется твоей работе и пугается ошибок.")
        dh.setWordWrap(True); dh.setStyleSheet("color:#475569;font-size:10px;")
        row.addWidget(dh, 1)
        lay.addLayout(row)

        # ── гардероб
        lay.addSpacing(4)
        self._wardrobe_sep = self._sep("ГАРДЕРОБ")
        lay.addWidget(self._wardrobe_sep)
        wrow = QHBoxLayout(); wrow.setSpacing(10)
        self._pet_prev = PetLookPreview(self.config.get("pet_look", {}))
        wrow.addWidget(self._pet_prev, 0, Qt.AlignTop)
        wcol = QVBoxLayout(); wcol.setSpacing(6)
        self._pet_wcmb = {}
        for slot, cap in (("species", "Кто"), ("fur", "Окрас"), ("hat", "Голова"), ("neck", "Шея"),
                          ("face", "Мордочка"), ("size", "Размер")):
            r = QHBoxLayout(); r.setSpacing(6)
            c = QLabel(cap + ":"); c.setStyleSheet(cap_ss); c.setFixedWidth(66); r.addWidget(c)
            cb = QComboBox(); cb.setFixedHeight(26); cb.setStyleSheet(cmb_ss)
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(10)
            cb.view().setMinimumWidth(260)
            cb.currentIndexChanged.connect(lambda _i, sl=slot: self._pet_look_changed(sl))
            r.addWidget(cb, 1)
            wcol.addLayout(r)
            self._pet_wcmb[slot] = cb
        wrow.addLayout(wcol, 1)
        lay.addLayout(wrow)
        self._pet_unl_lbl = QLabel()
        self._pet_unl_lbl.setWordWrap(True); self._pet_unl_lbl.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(self._pet_unl_lbl)
        self._cb_season = QCheckBox("Праздничные наряды (колпак и шарф)")
        self._cb_season.setStyleSheet(cb_ss)
        self._cb_season.setToolTip("С 15 декабря по 10 января — колпак и шарф, если ничего не надето")
        self._cb_season.setChecked(bool(self.config.get("pet_seasonal", True)))
        self._cb_season.toggled.connect(lambda on: (self._pet_set("pet_seasonal", bool(on)),
                                                    self._pet_fill_wardrobe()))
        lay.addWidget(self._cb_season)
        self._pet_fill_wardrobe()

        # ── характер
        lay.addSpacing(4)
        lay.addWidget(self._sep("ХАРАКТЕР И РАСПОРЯДОК"))
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Напоминать о перерыве:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_brk = QComboBox(); self._pet_brk.setFixedHeight(28); self._pet_brk.setStyleSheet(cmb_ss)
        for key, title in (("off", "Не напоминать"), ("90", "Через 1,5 часа"), ("120", "Через 2 часа"),
                           ("180", "Через 3 часа")):
            self._pet_brk.addItem(title, key)
        self._pet_brk.setCurrentIndex(max(0, self._pet_brk.findData(str(self.config.get("pet_breaks", "120")))))
        self._pet_brk.currentIndexChanged.connect(lambda _i: self._pet_set("pet_breaks", self._pet_brk.currentData()))
        row.addWidget(self._pet_brk, 1)
        lay.addLayout(row)
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("График:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_smode = QComboBox(); self._pet_smode.setFixedHeight(28); self._pet_smode.setStyleSheet(cmb_ss)
        self._pet_smode.addItem("Дневной", "day")
        self._pet_smode.addItem("Ночной: 20:00–08:00 по Москве 🦉", "night")
        self._pet_smode.setCurrentIndex(max(0, self._pet_smode.findData(self.config.get("pet_shift_mode", "day"))))
        self._pet_smode.currentIndexChanged.connect(self._pet_smode_changed)
        row.addWidget(self._pet_smode, 1)
        lay.addLayout(row)
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Конец смены:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_shift = QComboBox(); self._pet_shift.setFixedHeight(28); self._pet_shift.setStyleSheet(cmb_ss)
        self._pet_shift.addItem("Не провожать", "off")
        for hh in range(15, 23):
            for mm in (0, 30):
                self._pet_shift.addItem("%d:%02d" % (hh, mm), "%d:%02d" % (hh, mm))
        self._pet_shift.setCurrentIndex(max(0, self._pet_shift.findData(str(self.config.get("pet_shift_end", "18:00")))))
        self._pet_shift.currentIndexChanged.connect(
            lambda _i: self._pet_set("pet_shift_end", self._pet_shift.currentData()))
        row.addWidget(self._pet_shift, 1)
        lay.addLayout(row)
        self._pet_night_hint = QLabel("Ночная смена: питомец живёт по московскому времени — в 20:00 бодр, "
                                      "к 4 утра клюёт носом, в 8:00 провожает домой, а итоги недели "
                                      "покажет в субботу утром. День в дневнике — это ночь целиком. "
                                      "Ночным специалистам подойдёт сова: Гардероб → Кто → Сова 🦉")
        self._pet_night_hint.setWordWrap(True)
        self._pet_night_hint.setStyleSheet("color:#a78bfa;font-size:10px;")
        lay.addWidget(self._pet_night_hint)
        self._pet_smode_changed()
        ch = QLabel("Утром сонная, после обеда ленивая, в пятницу весёлая, в понедельник страдает. "
                    "В конце смены надевает рюкзачок и машет лапкой, а если засиделся — ворчит. "
                    "В пятницу вечером сама показывает итоги недели. Помнит, во сколько ты обычно "
                    "приходишь, и отмечает юбилеи знакомства.")
        ch.setWordWrap(True); ch.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(ch)

        # ── задание дня
        lay.addSpacing(4)
        lay.addWidget(self._sep("ЗАДАНИЕ ДНЯ"))
        self._pet_quest_lbl = QLabel("—")
        self._pet_quest_lbl.setWordWrap(True); self._pet_quest_lbl.setStyleSheet("color:#cbd5e1;font-size:12px;")
        lay.addWidget(self._pet_quest_lbl)
        qh = QLabel("Каждый день новое: одно про заботу, одно про работу. За выполненное отношения растут, "
                    "а за каждые три — мышка открывает новую вещь в гардеробе.")
        qh.setWordWrap(True); qh.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(qh)

        lay.addSpacing(4)
        lay.addWidget(self._sep("ПАКОСТИ"))
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Как часто:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_mis = QComboBox(); self._pet_mis.setFixedHeight(28); self._pet_mis.setStyleSheet(cmb_ss)
        for key, title in (("off", "Не пакостит"), ("rare", "Редко (~раз в 10 мин)"),
                           ("sometimes", "Иногда (~раз в 4 мин)"), ("often", "Часто (~раз в 1,5 мин)")):
            self._pet_mis.addItem(title, key)
        i = self._pet_mis.findData(self.config.get("pet_mischief", "sometimes"))
        self._pet_mis.setCurrentIndex(max(0, i))
        self._pet_mis.currentIndexChanged.connect(
            lambda _i: self._pet_set("pet_mischief", self._pet_mis.currentData()))
        row.addWidget(self._pet_mis, 1)
        lay.addLayout(row)
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Вредность:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_lvl = QComboBox(); self._pet_lvl.setFixedHeight(28); self._pet_lvl.setStyleSheet(cmb_ss)
        for key, title in (("low", "Низкая 😇"), ("medium", "Средняя 😼"), ("high", "Высокая 😈")):
            self._pet_lvl.addItem(title, key)
        i = self._pet_lvl.findData(self.config.get("pet_mischief_level", "medium"))
        self._pet_lvl.setCurrentIndex(max(0, i))
        row.addWidget(self._pet_lvl, 1)
        lay.addLayout(row)
        self._pet_lvl_hint = QLabel()
        self._pet_lvl_hint.setWordWrap(True)
        self._pet_lvl_hint.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(self._pet_lvl_hint)

        def _lvl_changed(_i=None):
            key = self._pet_lvl.currentData()
            self._pet_lvl_hint.setText(PET_MISCHIEF_LEVELS.get(key, "") +
                                       " Ничего не нажимает и не меняет в данных.")
            if _i is not None:
                self._pet_set("pet_mischief_level", key)
        self._pet_lvl.currentIndexChanged.connect(_lvl_changed)
        _lvl_changed()

        lay.addSpacing(4)
        lay.addWidget(self._sep("МЕМЫ"))
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Приносить:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_meme = QComboBox(); self._pet_meme.setFixedHeight(28); self._pet_meme.setStyleSheet(cmb_ss)
        for mins, title in ((0, "Только по просьбе"), (15, "Раз в ~15 минут"),
                            (30, "Раз в ~30 минут"), (60, "Раз в ~час")):
            self._pet_meme.addItem(title, mins)
        i = self._pet_meme.findData(int(self.config.get("pet_meme_minutes", 30) or 0))
        self._pet_meme.setCurrentIndex(max(0, i))
        self._pet_meme.currentIndexChanged.connect(
            lambda _i: self._pet_set("pet_meme_minutes", self._pet_meme.currentData()))
        row.addWidget(self._pet_meme, 1)
        lay.addLayout(row)


        share = QLabel("Общая папка мемов: <b>%s</b> — картинки и GIF, которые туда положишь, "
                       "мышка будет приносить всем. Плюс %d встроенных текстовых мемов." % (
                           PET_MEMES_DIR, len(PET_TEXT_MEMES)))
        share.setWordWrap(True); share.setTextFormat(Qt.RichText)
        share.setStyleSheet("color:#64748b;font-size:10px;")
        lay.addWidget(share)
        row = QHBoxLayout(); row.setSpacing(6)
        self._pet_dir_lbl = QLabel(); self._pet_dir_lbl.setWordWrap(True)
        self._pet_dir_lbl.setStyleSheet("color:#64748b;font-size:11px;")
        row.addWidget(self._pet_dir_lbl, 1)
        b = QPushButton("📂  Своя папка…"); b.setStyleSheet(btn_ss); b.setFixedHeight(28)
        b.clicked.connect(self._pet_pick_dir); row.addWidget(b)
        self._pet_dir_clr = QPushButton("✕"); self._pet_dir_clr.setFixedSize(28, 28)
        self._pet_dir_clr.setStyleSheet(btn_ss.replace("padding:5px 12px", "padding:0"))
        self._pet_dir_clr.clicked.connect(lambda: (self._pet_set("pet_memes_dir", ""), self._pet_refresh_dir()))
        row.addWidget(self._pet_dir_clr)
        lay.addLayout(row)
        self._pet_refresh_dir()

        lay.addSpacing(4)
        lay.addWidget(self._sep("ИГРЫ"))
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Предлагает поиграть:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_play = QComboBox(); self._pet_play.setFixedHeight(28); self._pet_play.setStyleSheet(cmb_ss)
        for key, title in (("off", "Никогда"), ("rare", "Редко (~раз в 30 мин)"),
                           ("sometimes", "Иногда (~раз в 15 мин)"), ("often", "Часто (~раз в 7 мин)")):
            self._pet_play.addItem(title, key)
        i = self._pet_play.findData(self.config.get("pet_play", "sometimes"))
        self._pet_play.setCurrentIndex(max(0, i))
        self._pet_play.currentIndexChanged.connect(
            lambda _i: self._pet_set("pet_play", self._pet_play.currentData()))
        row.addWidget(self._pet_play, 1)
        lay.addLayout(row)
        grow = QGridLayout(); grow.setSpacing(6)
        for k, (gid, ico, name, _inv) in enumerate(PET_GAMES):
            b = QPushButton("%s  %s" % (ico, name)); b.setStyleSheet(btn_ss); b.setFixedHeight(30)
            b.clicked.connect(lambda _, g=gid: self.pet_action.emit("game:" + g))
            grow.addWidget(b, k // 3, k % 3)
        lay.addLayout(grow)
        recs = []
        if self.config.get("pet_catch_best"):
            recs.append("поймать мышку — %d" % self.config["pet_catch_best"])
        if self.config.get("pet_hide_best"):
            hb = int(self.config["pet_hide_best"])
            recs.append("прятки — %d:%02d" % (hb // 60, hb % 60))
        if self.config.get("pet_pairs_best"):
            recs.append("пары — %d ходов" % self.config["pet_pairs_best"])
        if self.config.get("pet_mines_best"):
            mb = int(self.config["pet_mines_best"])
            recs.append("сапёр — %d:%02d" % (mb // 60, mb % 60))
        if recs:
            rl = QLabel("Рекорды: " + ", ".join(recs))
            rl.setStyleSheet("color:#64748b;font-size:10px;")
            lay.addWidget(rl)

        # ── коллеги
        lay.addSpacing(4)
        lay.addWidget(self._sep("МЫШКИ КОЛЛЕГ"))
        self._cb_social = QCheckBox("Ходить в гости и принимать гостей")
        self._cb_social.setStyleSheet(cb_ss)
        self._cb_social.setChecked(bool(self.config.get("pet_social", True)))
        self._cb_social.toggled.connect(lambda on: self._pet_set("pet_social", bool(on)))
        lay.addWidget(self._cb_social)
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Сама ходит в гости:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_vis = QComboBox(); self._pet_vis.setFixedHeight(28); self._pet_vis.setStyleSheet(cmb_ss)
        for key, title in (("off", "Только когда попросишь"), ("rare", "Редко (~раз в час)"),
                           ("sometimes", "Иногда (~раз в 35 мин)"), ("often", "Часто (~раз в 15 мин)")):
            self._pet_vis.addItem(title, key)
        self._pet_vis.setCurrentIndex(max(0, self._pet_vis.findData(self.config.get("pet_visits", "sometimes"))))
        self._pet_vis.currentIndexChanged.connect(lambda _i: self._pet_set("pet_visits", self._pet_vis.currentData()))
        row.addWidget(self._pet_vis, 1)
        lay.addLayout(row)
        row = QHBoxLayout(); row.setSpacing(8)
        c = QLabel("Как тебя зовут коллеги:"); c.setStyleSheet(cap_ss); row.addWidget(c)
        self._pet_owner = QLineEdit(self.config.get("pet_owner", "") or "")
        self._pet_owner.setPlaceholderText(getpass.getuser())
        self._pet_owner.setMaxLength(24); self._pet_owner.setFixedHeight(28)
        self._pet_owner.editingFinished.connect(lambda: self._pet_set("pet_owner", self._pet_owner.text().strip()))
        row.addWidget(self._pet_owner, 1)
        lay.addLayout(row)
        self._pet_online_lbl = QLabel("Ищу мышек коллег…")
        self._pet_online_lbl.setProperty("_ptSkip", True)
        self._pet_online_lbl.setWordWrap(True); self._pet_online_lbl.setStyleSheet("color:#cbd5e1;font-size:11px;")
        lay.addWidget(self._pet_online_lbl)
        sh = QLabel("Мышки видят друг друга через общую папку %s\\Pets. Гостья приходит со своим "
                    "нарядом и именем, здоровается, приносит мем, сыр или записку и уходит. "
                    "Отправить свою в гости вручную — правый клик по мышке → «В гости»." % TETRIS_RECORDS_DIR)
        sh.setWordWrap(True); sh.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(sh)

        lay.addSpacing(6)
        row = QHBoxLayout(); row.setSpacing(6)
        for text, act in (("🧀  Покормить", "feed"), ("🖼  Принести мем", "meme"),
                          ("🐭  Вернуть мышку", "summon")):
            b = QPushButton(text); b.setStyleSheet(btn_ss); b.setFixedHeight(30)
            b.clicked.connect(lambda _, a=act: self.pet_action.emit(a))
            row.addWidget(b)
        lay.addLayout(row)
        tip = QLabel("Гладь — води курсором по мышке туда-сюда. Перетащи и отпусти — упадёт на пол. "
                     "Двойной клик — сбегает за мемом (мем приезжает на хвосте; ✕ на стикере — убрать). "
                     "Правый клик — меню.")
        tip.setWordWrap(True); tip.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(tip)
        lay.addStretch()
        # вкладка длинная — прокрутка, чтобы ничего не сжималось
        w.setStyleSheet("background:transparent;")
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}"
                         "QScrollBar:vertical{background:transparent;width:6px;margin:2px;}"
                         "QScrollBar::handle:vertical{background:#2d3748;border-radius:3px;min-height:30px;}"
                         "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}")
        sc.viewport().setStyleSheet("background:transparent;")
        sc.setWidget(w)
        return sc

    def refresh_pet_rel(self, value):
        bar = getattr(self, "_rel_bar", None)
        if bar is not None:
            bar.set_value(value)

    def _pet_set(self, key, value):
        self.config[key] = value
        self.config_changed.emit(dict(self.config))

    # ── гардероб ────────────────────────────────────────────────────
    def _pet_fill_wardrobe(self):
        look = pet_look_clean(self.config.get("pet_look", {}))
        unl = set(self.config.get("pet_unlocked", []) or [])
        self._pet_wfill = True
        total = locked = 0
        for slot, tab in PET_WARDROBE:
            cb = self._pet_wcmb[slot]
            cb.blockSignals(True)
            cb.clear()
            for k, it in tab.items():
                how = it[-1]
                ok = how is None or "%s:%s" % (slot, k) in unl
                total += 1
                if not ok:
                    locked += 1
                cb.addItem(it[0] if ok else "🔒 %s — %s" % (it[0], PET_UNLOCK_HOW[how]), k)
                if not ok:
                    m = cb.model()
                    itm = m.item(cb.count() - 1)
                    if itm is not None:
                        itm.setEnabled(False)
            cb.setCurrentIndex(max(0, cb.findData(look[slot])))
            cb.blockSignals(False)
        cb = self._pet_wcmb["size"]
        cb.blockSignals(True); cb.clear()
        for k, (name, _sc) in PET_SIZES.items():
            cb.addItem(name, k)
        cb.setCurrentIndex(max(0, cb.findData(look["size"])))
        cb.blockSignals(False)
        cb = self._pet_wcmb["species"]
        cb.blockSignals(True); cb.clear()
        for k, name in PET_SPECIES.items():
            cb.addItem(name, k)
        cb.setCurrentIndex(max(0, cb.findData(look.get("species", "mouse"))))
        cb.blockSignals(False)
        self._pet_wfill = False
        self._pet_unl_lbl.setText("Открыто вещей: %d из %d. Остальные мышка дарит сама — при хороших "
                                  "отношениях, на юбилеи знакомства и за задания дня." % (total - locked, total))
        self._pet_preview_update()

    def _pet_smode_changed(self, *_):
        night = self._pet_smode.currentData() == "night"
        if self.config.get("pet_shift_mode", "day") != self._pet_smode.currentData():
            self._pet_set("pet_shift_mode", self._pet_smode.currentData())
        self._pet_shift.setEnabled(not night)
        self._pet_night_hint.setVisible(night)
        _PET_NIGHT[0] = night
        pet_retext(getattr(self, "_pet_tab_root", None))

    def _pet_preview_update(self):
        look = pet_look_clean(self.config.get("pet_look", {}))
        if look["hat"] == "none" and self.config.get("pet_seasonal", True) and pet_is_new_year():
            look["hat"] = "santa"
        if look["neck"] == "none" and self.config.get("pet_seasonal", True) and pet_is_new_year():
            look["neck"] = "scarf"
        self._pet_prev.set_look(look)

    def _pet_look_changed(self, slot):
        if getattr(self, "_pet_wfill", False):
            return
        look = pet_look_clean(self.config.get("pet_look", {}))
        look[slot] = self._pet_wcmb[slot].currentData()
        if slot == "species" and look.get("fur") in ("gray", "brown", "ginger"):
            # у каждого вида свой привычный окрас: лиса рыжая, сова коричневая, мышка серая
            look["fur"] = PET_SPECIES_FUR.get(look["species"], "gray")
            cbf = self._pet_wcmb["fur"]
            cbf.blockSignals(True); cbf.setCurrentIndex(max(0, cbf.findData(look["fur"]))); cbf.blockSignals(False)
        self._pet_set("pet_look", look)
        self._pet_preview_update()
        if slot == "species":
            self._pet_name.setPlaceholderText(pet_default_name(self.config))
            _PET_SPECIES_NOW[0] = look.get("species", "mouse")
            pet_retext(getattr(self, "_pet_tab_root", None))

    def scroll_to_wardrobe(self):
        w = getattr(self, "_wardrobe_sep", None)
        if w is None:
            return
        sc = w.parentWidget()
        while sc is not None and not isinstance(sc, QScrollArea):
            sc = sc.parentWidget()
        if sc is not None:
            QTimer.singleShot(50, lambda: (sc.ensureWidgetVisible(w, 0, 10),
                                           sc.horizontalScrollBar().setValue(0)))

    def refresh_pet_extra(self, pet):
        """Мышка сообщает новости: задание дня, коллеги в сети, открытые вещи."""
        try:
            ql = pet.quest_lines()
            if ql:
                done = all(h >= n for _t, h, n in ql)
                txt = ("⭐ Выполнено! " if done else "") + "  ".join(
                    "%s %s (%d/%d)" % ("✔" if h >= n else "•", t, h, n) for t, h, n in ql)
                self._pet_quest_lbl.setText(txt + "\nВсего выполнено: %d" % int(self.config.get("pet_quests_done", 0) or 0))
            cols = pet.colleagues()
            if not self.config.get("pet_social", True):
                self._pet_online_lbl.setText("Выключено.")
            elif pet._social.ok is False:
                self._pet_online_lbl.setText("Нет доступа к общей папке — гости не придут, пока она недоступна.")
            elif cols:
                self._pet_online_lbl.setText("Сейчас в сети: " + ", ".join(
                    "🐭 %s (%s)" % (c.get("name") or "Мышка", c.get("owner") or c.get("user")) for c in cols[:12]))
            else:
                self._pet_online_lbl.setText("Сейчас никого из коллег с мышкой в сети нет.")
            self._pet_fill_wardrobe()
            pet_retext(getattr(self, "_pet_tab_root", None))
            i = self._pet_smode.findData(self.config.get("pet_shift_mode", "day"))
            if i >= 0 and i != self._pet_smode.currentIndex():
                self._pet_smode.blockSignals(True)
                self._pet_smode.setCurrentIndex(i)
                self._pet_smode.blockSignals(False)
                self._pet_smode_changed()
        except (RuntimeError, AttributeError):
            pass

    def _pet_refresh_dir(self):
        d = self.config.get("pet_memes_dir", "") or ""
        self._pet_dir_lbl.setText("Своя папка: " + d if d else "Своя папка не выбрана")
        self._pet_dir_clr.setVisible(bool(d))

    def _pet_pick_dir(self):
        with _faulthandler_paused():
            d = QFileDialog.getExistingDirectory(self, "Папка с мемами",
                                                 self.config.get("pet_memes_dir", "") or "")
        if d:
            self._pet_set("pet_memes_dir", d)
        self._pet_refresh_dir()
        self.show()

    def open_pet_tab(self):
        for i, b in enumerate(self._nav_btns):
            if "Питомец" in b.text():
                self._nav_switch(i)
                break

    def _on_overlay(self, v):
        self._ov_lbl.setText("%d%%" % v)
        self.config["overlay_opacity"] = v
        self.config_changed.emit(dict(self.config))

    def _refresh_theme_tab(self):
        cur = self.config.get("theme", _theme.DEFAULT_THEME)
        mode = self.config.get("bg_mode", "none")
        img = self.config.get("bg_image", "") or ""
        for tid, card in self._theme_cards.items():
            card.set_selected(tid == cur)
        for m, card in self._bg_cards.items():
            if m == "image":
                pix = None
                if img and os.path.exists(img):
                    src = QPixmap(img)
                    if not src.isNull():
                        pix = _theme.background_preview("none", cur, 128, 46)
                        pp = QPainter(pix)
                        sc = src.scaled(pix.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                        clip = QPainterPath(); clip.addRoundedRect(QRectF(pix.rect()), 6, 6)
                        pp.setClipPath(clip)
                        pp.drawPixmap((pix.width() - sc.width()) // 2, (pix.height() - sc.height()) // 2, sc)
                        pp.end()
                card.set_pixmap(pix or _theme.background_preview("none", cur, 128, 46))
            else:
                card.set_pixmap(_theme.background_preview(m, cur, 128, 46))
            card.set_selected(m == mode)
        if img:
            name = os.path.basename(img)
            if not os.path.exists(img):
                name += "  (файл не найден)"
            elif img.lower().endswith(".gif"):
                name += "  · GIF"
            self._img_lbl.setText("Своя картинка: " + name)
        else:
            self._img_lbl.setText("Своя картинка не выбрана")
        self._img_clr_btn.setVisible(bool(img))

    def _pick_theme(self, tid):
        if self.config.get("theme") == tid:
            return
        self.config["theme"] = tid
        self.config_changed.emit(dict(self.config))
        self._refresh_theme_tab()

    def _pick_bg_mode(self, mode):
        if mode == "image":
            img = self.config.get("bg_image", "")
            if not img or not os.path.exists(img):
                self._pick_image()
                return
        self.config["bg_mode"] = mode
        self.config_changed.emit(dict(self.config))
        self._refresh_theme_tab()

    def _pick_image(self):
        with _faulthandler_paused():
            path, _ = QFileDialog.getOpenFileName(
                self, "Выбери фон или GIF", "",
                "Изображения (*.png *.jpg *.jpeg *.bmp *.webp *.gif)"
            )
        if path:
            self.config["bg_image"] = path
            self.config["bg_mode"] = "image"
            self.config_changed.emit(dict(self.config))
        self._refresh_theme_tab()
        self.show()

    def _clear_image(self):
        self.config["bg_image"] = ""
        if self.config.get("bg_mode") == "image":
            self.config["bg_mode"] = "none"
        self.config_changed.emit(dict(self.config))
        self._refresh_theme_tab()

    # ── вкладка Интерфейс ────────────────────────────────────────────────
    def _tab_interface(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(14, 16, 14, 14); lay.setSpacing(10)
        _cb_ss = "QCheckBox{color:#e2e8f0;font-size:12px;}"

        lay.addWidget(self._sep("Автозапуск"))
        self._cb_autostart = QCheckBox("Запускать MAoS при входе в Windows")
        self._cb_autostart.setChecked(is_autostart_enabled())
        self._cb_autostart.setStyleSheet(_cb_ss)
        lay.addWidget(self._cb_autostart)

        lay.addWidget(self._sep("Окно"))
        self._cb_tray = QCheckBox("Сворачивать в трей вместо закрытия")
        self._cb_tray.setChecked(bool(self.config.get("minimize_to_tray", False)))
        self._cb_tray.setStyleSheet(_cb_ss)
        lay.addWidget(self._cb_tray)

        self._cb_geometry = QCheckBox("Запоминать позицию и размер окна между запусками")
        self._cb_geometry.setChecked(bool(self.config.get("remember_geometry", True)))
        self._cb_geometry.setStyleSheet(_cb_ss)
        lay.addWidget(self._cb_geometry)

        self._cb_anim = QCheckBox("Анимации интерфейса (вкладки, панели, окна, пинг)")
        self._cb_anim.setChecked(bool(self.config.get("ui_animations", True)))
        self._cb_anim.setStyleSheet(_cb_ss)
        lay.addWidget(self._cb_anim)

        anim_row = QHBoxLayout(); anim_row.setSpacing(8)
        _al = QLabel("Анимация вкладок:"); _al.setStyleSheet("color:#94a3b8;font-size:12px;")
        self._cmb_tab_anim = QComboBox()
        for key, name in TAB_ANIMS:
            self._cmb_tab_anim.addItem(name, key)
        cur = self.config.get("tab_anim", "vslide")
        self._cmb_tab_anim.setCurrentIndex(max(0, [k for k, _n in TAB_ANIMS].index(cur) if cur in [k for k, _n in TAB_ANIMS] else 0))
        self._cmb_tab_anim.setFixedHeight(28)
        self._cmb_tab_anim.setStyleSheet(
            "QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;"
            "font-size:12px;padding:0 8px;min-width:200px;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;selection-background-color:#3b82f6;}")
        self._cmb_tab_anim.setToolTip("Как сменяются вкладки бокового меню. Применяется сразу — переключи вкладку")
        # применяем сразу, чтобы можно было попробовать, не закрывая настройки
        self._cmb_tab_anim.currentIndexChanged.connect(
            lambda _i: _UI_ANIM.__setitem__("tab", self._cmb_tab_anim.currentData()))
        self._cb_anim.toggled.connect(self._cmb_tab_anim.setEnabled)
        self._cmb_tab_anim.setEnabled(self._cb_anim.isChecked())
        anim_row.addSpacing(22); anim_row.addWidget(_al); anim_row.addWidget(self._cmb_tab_anim); anim_row.addStretch()
        lay.addLayout(anim_row)

        self._cb_splash = QCheckBox("Показывать заставку при запуске")
        self._cb_splash.setChecked(bool(self.config.get("show_splash", True)))
        self._cb_splash.setStyleSheet(_cb_ss)
        lay.addWidget(self._cb_splash)

        lay.addWidget(self._sep("Размер интерфейса"))
        zoom_row = QHBoxLayout(); zoom_row.setSpacing(10)
        self._cmb_zoom = QComboBox()
        for title_, z_ in UI_ZOOMS:
            self._cmb_zoom.addItem(title_, z_)
        cur_z = float(self.config.get("ui_zoom", 1.0) or 1.0)
        if cur_z <= 1.0 and self.config.get("ui_compact"):
            cur_z = 0.0
        self._cmb_zoom.setCurrentIndex(min(range(len(UI_ZOOMS)), key=lambda i: abs(UI_ZOOMS[i][1] - cur_z)))
        self._cmb_zoom.setToolTip("Крупные — масштабируют всё: текст, кнопки, отступы, иконки, мышку\n"
                                  "(для слабовидящих, применяются после перезапуска).\n"
                                  "Компактный — мелкий текст, больше влезает на экран (сразу, без перезапуска).")

        def _zoom_pick(_i):
            if self._cmb_zoom.currentData() == 0.0:          # компактный — сразу двигаем «Размер текста»
                self._ui_scale_slider.setValue(UI_COMPACT_TEXT)
            elif self._ui_scale_slider.value() == UI_COMPACT_TEXT and self.config.get("ui_compact"):
                self._ui_scale_slider.setValue(100)
        self._cmb_zoom.currentIndexChanged.connect(_zoom_pick)
        self._cmb_zoom.setStyleSheet("QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
                                     "padding:3px 8px;color:#e2e8f0;font-size:12px;}" + combo_arrow_css())
        zoom_row.addWidget(self._cmb_zoom, 1)
        lay.addLayout(zoom_row)
        lay.addWidget(lbl("Крупные меняют размер всего окна целиком — нужен перезапуск, MAoS предложит сделать его сам. "
                          "Компактный уменьшает текст сразу.", "color:#475569;font-size:10px;"))
        lay.addWidget(self._sep("Размер текста"))
        scale_row = QHBoxLayout(); scale_row.setSpacing(10)
        self._ui_scale_slider = QSlider(Qt.Horizontal)
        self._ui_scale_slider.setRange(80, 150)
        self._ui_scale_slider.setValue(int(self.config.get("ui_scale", 100)))
        self._ui_scale_slider.setStyleSheet(
            "QSlider::groove:horizontal{height:4px;background:#2d3748;border-radius:2px;}"
            "QSlider::handle:horizontal{width:14px;height:14px;margin:-5px 0;"
            "background:#3b82f6;border-radius:7px;}"
            "QSlider::sub-page:horizontal{background:#3b82f6;border-radius:2px;}"
        )
        self._ui_scale_lbl = lbl("%d%%" % self._ui_scale_slider.value(),
                                  "color:#64748b;font-size:11px;min-width:40px;")
        self._ui_scale_slider.valueChanged.connect(lambda v: self._ui_scale_lbl.setText("%d%%" % v))
        scale_row.addWidget(self._ui_scale_slider, 1)
        scale_row.addWidget(self._ui_scale_lbl)
        lay.addLayout(scale_row)
        lay.addWidget(lbl(
            "Масштабирует размер текста везде — применяется сразу, без перезапуска. "
            "Кнопки/поля фиксированной высоты при этом не меняются, так что на "
            "больших значениях текст может визуально теснее вписываться.",
            "color:#475569;font-size:10px;"
        ))


        lay.addStretch()

        btn = QPushButton("💾  Сохранить")
        btn.setStyleSheet(
            "QPushButton{background:#065f46;border:1px solid #22c55e;"
            "color:#86efac;border-radius:6px;font-weight:700;padding:8px;}"
            "QPushButton:hover{background:#047857;}"
        )
        btn.clicked.connect(self._save_interface)
        lay.addWidget(btn)
        return w

    def _save_interface(self):
        set_autostart(self._cb_autostart.isChecked())
        self.config["minimize_to_tray"]  = self._cb_tray.isChecked()
        self.config["remember_geometry"] = self._cb_geometry.isChecked()
        self.config["show_splash"] = self._cb_splash.isChecked()
        self.config["ui_animations"] = self._cb_anim.isChecked()
        _UI_ANIM["on"] = self._cb_anim.isChecked()
        self.config["tab_anim"] = self._cmb_tab_anim.currentData()
        _UI_ANIM["tab"] = self.config["tab_anim"]
        self.config["ui_scale"]          = self._ui_scale_slider.value()
        old_zoom = float(self.config.get("ui_zoom", 1.0) or 1.0)
        pick = float(self._cmb_zoom.currentData())
        self.config["ui_compact"] = pick == 0.0
        _UI_COMPACT[0] = self.config["ui_compact"]
        for b_ in getattr(self.parent(), "_side_btns", []) or []:
            b_.setFixedHeight(SideTabButton.H_COMPACT if _UI_COMPACT[0] else SideTabButton.H_NORMAL)
        new_zoom = 1.0 if pick == 0.0 else pick
        self.config["ui_zoom"] = new_zoom
        self.config_changed.emit(dict(self.config))
        self.hide()
        if abs(new_zoom - old_zoom) > 0.001:
            win = self.parent()
            save_config(self.config)
            r = QMessageBox.question(win, "Размер интерфейса",
                                     "Новый размер интерфейса применится после перезапуска MAoS.\n\nПерезапустить сейчас?",
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if r == QMessageBox.Yes:
                app_restart(win)

    # ── вкладка Поведение ────────────────────────────────────────────────
    def _tab_behavior(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(14, 16, 14, 14); lay.setSpacing(10)
        _spin_ss = ("QSpinBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
                    "padding:3px 6px;color:#e2e8f0;font-size:12px;}")

        lay.addWidget(self._sep("При нажатии Enter в поле «Магазин»"))
        self._enter_behavior_combo = QComboBox()
        self._enter_behavior_combo.setFixedHeight(30)
        self._enter_behavior_combo.setStyleSheet(
            "QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "padding:2px 8px;color:#e2e8f0;font-size:12px;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;"
            "selection-background-color:#3b82f6;border:1px solid #2d3748;}"
        )
        behaviors = [
            ("card",           "Только открыть карточку"),
            ("card_ping",      "Карточка + пинг"),
            ("card_ping_scan", "Карточка + пинг + сканирование сети"),
        ]
        for key, label in behaviors:
            self._enter_behavior_combo.addItem(label, key)
        cur = self.config.get("enter_behavior", "card")
        idx = next((i for i, (k, _) in enumerate(behaviors) if k == cur), 0)
        self._enter_behavior_combo.setCurrentIndex(idx)
        lay.addWidget(self._enter_behavior_combo)

        lay.addWidget(self._sep("Сетевые таймауты"))

        row1 = QHBoxLayout(); row1.setSpacing(8)
        row1.addWidget(lbl("Таймаут пинга (мс):", "color:#94a3b8;font-size:12px;"))
        self._ping_timeout_spin = QSpinBox()
        self._ping_timeout_spin.setRange(200, 5000)
        self._ping_timeout_spin.setSingleStep(100)
        self._ping_timeout_spin.setValue(int(self.config.get("ping_timeout_ms", 1000)))
        self._ping_timeout_spin.setStyleSheet(_spin_ss)
        row1.addWidget(self._ping_timeout_spin)
        row1.addStretch()
        lay.addLayout(row1)

        row2 = QHBoxLayout(); row2.setSpacing(8)
        row2.addWidget(lbl("Таймаут подключения к архиву DVR (сек):", "color:#94a3b8;font-size:12px;"))
        self._dvr_timeout_spin = QSpinBox()
        self._dvr_timeout_spin.setRange(2, 60)
        self._dvr_timeout_spin.setValue(int(self.config.get("dvr_connect_timeout", 8)))
        self._dvr_timeout_spin.setStyleSheet(_spin_ss)
        row2.addWidget(self._dvr_timeout_spin)
        row2.addStretch()
        lay.addLayout(row2)

        lay.addWidget(lbl(
            "Остальные сетевые запросы (роутеры, регистраторы, БД) пока используют "
            "фиксированные таймауты.",
            "color:#475569;font-size:10px;"
        ))

        lay.addStretch()

        btn = QPushButton("💾  Сохранить")
        btn.setStyleSheet(
            "QPushButton{background:#065f46;border:1px solid #22c55e;"
            "color:#86efac;border-radius:6px;font-weight:700;padding:8px;}"
            "QPushButton:hover{background:#047857;}"
        )
        btn.clicked.connect(self._save_behavior)
        lay.addWidget(btn)
        return w

    def _save_behavior(self):
        self.config["enter_behavior"]      = self._enter_behavior_combo.currentData()
        self.config["ping_timeout_ms"]      = self._ping_timeout_spin.value()
        self.config["dvr_connect_timeout"] = self._dvr_timeout_spin.value()
        apply_runtime_settings(self.config)
        self.config_changed.emit(dict(self.config))
        self.hide()

    # ── вкладка Авторизация ───────────────────────────────────────────
    def _tab_auth(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(14, 16, 14, 14); lay.setSpacing(10)

        lay.addWidget(self._sep("ПОРТАЛ МАГАЗИНОВ  (i.api.kari.com)"))
        self._card_login = QLineEdit(self.config.get("card_login", ""))
        self._card_login.setPlaceholderText("Логин")
        self._card_pass = QLineEdit(self.config.get("card_password", ""))
        self._card_pass.setPlaceholderText("Пароль")
        self._card_pass.setEchoMode(QLineEdit.Password)
        lay.addWidget(self._card_login)
        lay.addWidget(self._card_pass)

        lay.addSpacing(6)
        lay.addWidget(self._sep("SQL SERVER"))
        self._sql_server_edit = QLineEdit(self.config.get("sql_server", "CL01SQL"))
        self._sql_server_edit.setPlaceholderText("Имя сервера (например: CL01SQL)")
        lay.addWidget(self._sql_server_edit)
        lay.addWidget(lbl(
            "Подключение через Windows Authentication (текущий пользователь)",
            "color:#475569;font-size:10px;"
        ))

        lay.addSpacing(6)
        lay.addWidget(self._sep("РОУТЕРЫ"))

        for router_type, label in [("hongdian", "Hongdian"), ("asus", "ASUS"), ("mikrotik", "MikroTik")]:
            lay.addWidget(lbl("🔵  %s" % label, "color:#94a3b8;font-size:11px;font-weight:700;"))
            login_e = QLineEdit(self.config.get("router_%s_login" % router_type, ""))
            login_e.setPlaceholderText("Логин")
            pass_e  = QLineEdit(self.config.get("router_%s_password" % router_type, ""))
            pass_e.setPlaceholderText("Пароль")
            pass_e.setEchoMode(QLineEdit.Password)
            lay.addWidget(login_e)
            lay.addWidget(pass_e)
            setattr(self, "_router_%s_login" % router_type, login_e)
            setattr(self, "_router_%s_pass"  % router_type, pass_e)

        lay.addStretch()

        btn = QPushButton("💾  Сохранить")
        btn.setStyleSheet(
            "QPushButton{background:#065f46;border:1px solid #22c55e;"
            "color:#86efac;border-radius:6px;font-weight:700;padding:8px;}"
            "QPushButton:hover{background:#047857;}"
        )
        btn.clicked.connect(self._save_creds)
        lay.addWidget(btn)
        return w

    def _save_creds(self):
        creds = {
            "card_login":    self._card_login.text(),
            "card_password": self._card_pass.text(),
            "sql_server":    self._sql_server_edit.text().strip() or "CL01SQL",
        }
        for router_type in ("hongdian", "asus", "mikrotik"):
            creds["router_%s_login"    % router_type] = getattr(self, "_router_%s_login" % router_type).text().strip()
            creds["router_%s_password" % router_type] = getattr(self, "_router_%s_pass"  % router_type).text()
        self.config.update(creds)
        self.creds_saved.emit(creds)
        self.hide()

    # ── вкладка Пути ─────────────────────────────────────────────────
    def _tab_downloads(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(16, 16, 16, 16); lay.setSpacing(12)

        title = QLabel("⬇  Загрузки")
        title.setStyleSheet("font-size:14px;font-weight:700;color:#e2e8f0;")
        lay.addWidget(title)

        def _desc(text):
            l = QLabel(text)
            l.setWordWrap(True)
            l.setStyleSheet("color:#64748b;font-size:11px;margin-bottom:4px;")
            return l

        # ── Полная версия ZIP ─────────────────────────────────────────
        lay.addWidget(_desc("Полный пакет — exe + все зависимости. Используй при первой установке или если exe не запускается."))
        btn_zip = QPushButton("📦  Скачать MAoS_full.zip")
        btn_zip.setStyleSheet(
            "QPushButton{background:#1a2e1a;border:1px solid #22c55e;"
            "border-radius:8px;color:#86efac;font-size:13px;font-weight:700;padding:10px 16px;}"
            "QPushButton:hover{background:#15803d;color:#fff;}"
        )
        btn_zip.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GH_DOWNLOAD_ZIP_URL)))
        lay.addWidget(btn_zip)

        # ── Только EXE ────────────────────────────────────────────────
        lay.addWidget(_desc("Только исполняемый файл. Используй для обновления если уже установлена полная версия."))
        btn_exe = QPushButton("⚙️  Скачать MAoS.exe")
        btn_exe.setStyleSheet(
            "QPushButton{background:#1e2d4a;border:1px solid #3b82f6;"
            "border-radius:8px;color:#93c5fd;font-size:13px;font-weight:700;padding:10px 16px;}"
            "QPushButton:hover{background:#1d4ed8;color:#fff;}"
        )
        btn_exe.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(GH_DOWNLOAD_URL)))
        lay.addWidget(btn_exe)

        # ── Страница релизов ──────────────────────────────────────────
        lay.addWidget(_desc("Все версии и список изменений."))
        btn_rel = QPushButton("🔗  Открыть страницу релизов")
        btn_rel.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #334155;"
            "border-radius:8px;color:#94a3b8;font-size:13px;font-weight:600;padding:10px 16px;}"
            "QPushButton:hover{background:#2d3748;color:#e2e8f0;}"
        )
        btn_rel.clicked.connect(lambda: QDesktopServices.openUrl(
            QUrl("https://github.com/%s/releases" % GH_REPO)))
        lay.addWidget(btn_rel)

        lay.addStretch()
        return w

    def _tab_paths(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(14, 16, 14, 14); lay.setSpacing(10)

        lay.addWidget(self._sep("WINBOX  (MikroTik)"))

        row = QHBoxLayout(); row.setSpacing(6)
        self._winbox_path = QLineEdit(self.config.get("winbox_path", ""))
        self._winbox_path.setPlaceholderText("Путь до Winbox.exe...")
        pick_btn = QPushButton("📂")
        pick_btn.setFixedSize(30, 30)
        pick_btn.setToolTip("Выбрать файл")
        pick_btn.clicked.connect(self._pick_winbox)
        row.addWidget(self._winbox_path, 1)
        row.addWidget(pick_btn)
        lay.addLayout(row)
        lay.addWidget(lbl(
            "Если не задан — попробуем найти Winbox в PATH автоматически",
            "color:#475569;font-size:10px;"
        ))

        lay.addStretch()

        btn = QPushButton("💾  Сохранить")
        btn.setStyleSheet(
            "QPushButton{background:#065f46;border:1px solid #22c55e;"
            "color:#86efac;border-radius:6px;font-weight:700;padding:8px;}"
            "QPushButton:hover{background:#047857;}"
        )
        btn.clicked.connect(self._save_paths)
        lay.addWidget(btn)
        return w

    def _pick_winbox(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Выбери Winbox", "",
            "Исполняемые файлы (*.exe);;Все файлы (*)"
        )
        if path:
            self._winbox_path.setText(path)

    def _save_paths(self):
        paths = {"winbox_path": self._winbox_path.text().strip()}
        self.config.update(paths)
        self.paths_saved.emit(paths)
        self.hide()

    def show_below(self, btn: QPushButton):
        pos = btn.mapToGlobal(btn.rect().bottomRight())
        self.adjustSize()
        # не больше экрана (крупный размер интерфейса): разделы прокручиваются
        try:
            ag = (btn.screen() or QApplication.primaryScreen()).availableGeometry()
            self.setFixedWidth(min(620, ag.width() - 16))
            w = self.width()
            h = min(max(self.height(), 520), ag.height() - 16)
            self.resize(w, h)
            x = max(ag.left() + 8, min(pos.x() - w, ag.right() - w - 8))
            y = max(ag.top() + 8, min(pos.y() + 4, ag.bottom() - h - 8))
            anim_popup_show(self, QPoint(x, y))
        except Exception:
            anim_popup_show(self, QPoint(pos.x() - self.width(), pos.y() + 4))


# Кнопка АОН в шапке — только значок, состояние видно по цвету и подсказке
_SIP_ON_SS = "QPushButton#sipBtn{padding:0;font-size:14px;}"
_SIP_OFF_SS = ("QPushButton#sipBtn{padding:0;font-size:14px;background:#7f1d1d;"
               "border:1px solid #ef4444;color:#fca5a5;}")
_SIP_ON_TIP = ("АОН включён: позвонит магазин в MicroSIP — MAoS сам откроет его карточку.\n"
               "Нажми, чтобы выключить.")
_SIP_OFF_TIP = "АОН выключен: входящие звонки карточку не открывают.\nНажми, чтобы включить."


class AchievementsPanel(QWidget):
    """Всплывающая панель достижений — тот же паттерн, что у SettingsPanel
    (Qt.Popup, показывается под кнопкой в шапке), а не отдельная вкладка."""
    def __init__(self, main_window):
        super().__init__(None, Qt.Popup | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFixedSize(380, 560)
        self.setStyleSheet("background:#0f1117;border:1px solid #2d3748;border-radius:10px;")
        self._main_window = main_window
        lay = QVBoxLayout(self); lay.setContentsMargins(2, 2, 2, 2)
        lay.addWidget(main_window._build_achievements_content())

    def show_below(self, btn: QPushButton):
        # Перестраиваем список — с прошлого показа могли разблокироваться
        # новые достижения (счётчики обновляются в фоне обычных действий).
        self._main_window._achv_render_mine_list()
        pos = btn.mapToGlobal(btn.rect().bottomRight())
        self.adjustSize()
        anim_popup_show(self, QPoint(pos.x() - self.width(), pos.y() + 4))

# -*- coding: utf-8 -*-
# MAoS · модуль «mw_dvr» — главное окно: вкладка «Видеореги».
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwDvr:
    """Часть MainWindow (вкладка «Видеореги»). Методы работают как методы главного окна."""



    def _tab_dvr(self):
        """Вкладка просмотра камер с регистраторов."""
        _inp = (
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;padding:0 8px;height:30px;}"
            "QLineEdit:focus{border-color:#3b82f6;}"
        )
        _cmb = (
            "QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "padding:2px 8px;color:#e2e8f0;font-size:12px;height:30px;}"
            "QComboBox::drop-down{border:none;width:20px;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;"
            "selection-background-color:#3b82f6;border:1px solid #2d3748;}"
        )
        _btn = (
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;height:30px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )

        # ── Обёртка: общая шапка + переключатель «Живое видео» / «Архив» ─
        outer = QWidget()
        outer_lay = QVBoxLayout(outer); outer_lay.setContentsMargins(0, 8, 0, 0); outer_lay.setSpacing(6)

        # ── Общая верхняя панель — видна и в «Живом видео», и в «Архиве» ─
        top = QHBoxLayout(); top.setSpacing(6)

        # Как подключаться: по номеру магазина (vr<N>.kari.com) или напрямую по IP
        self._dvr_src = QComboBox()
        self._dvr_src.addItems(["По магазину", "По IP"])
        self._dvr_src.setFixedHeight(30)
        self._dvr_src.setFixedWidth(115)
        self._dvr_src.setStyleSheet(_cmb)
        self._dvr_src.currentIndexChanged.connect(self._dvr_src_changed)
        top.addWidget(self._dvr_src)

        # Номер магазина
        self._dvr_shop_lbl = lbl("Магазин:", "color:#64748b;font-size:12px;")
        top.addWidget(self._dvr_shop_lbl)
        self._dvr_shop = QLineEdit()
        self._dvr_shop.setFixedHeight(30)
        self._dvr_shop.setFixedWidth(70)
        self._dvr_shop.setPlaceholderText("11987")
        self._dvr_shop.setStyleSheet(_inp)
        # Автозаполнение из главного поля
        raw = self.shop_input.text().strip()
        if raw:
            self._dvr_shop.setText(raw.split()[0])
        self._dvr_shop.textChanged.connect(self._dvr_update_host)
        top.addWidget(self._dvr_shop)

        # Выбор регистратора
        self._dvr_reg_lbl = lbl("Рег.:", "color:#64748b;font-size:12px;")
        top.addWidget(self._dvr_reg_lbl)
        self._dvr_reg = QComboBox()
        for _i in range(DVR_REG_COUNT):
            _rp, _dp = dvr_reg_ports(_i)
            self._dvr_reg.addItem("%d  (vr…%s · %d)" % (_i + 1, "" if _i == 0 else "-%d" % (_i + 1), _dp[0]))
            self._dvr_reg.setItemData(_i, "vr<магазин>%s.kari.com — RTSP %d, XM (DVRIP) %s" % (
                "" if _i == 0 else "-%d" % (_i + 1), _rp, " / ".join(map(str, _dp))), Qt.ToolTipRole)
        self._dvr_reg.setToolTip("Какой регистратор магазина: 1 — vr<магазин>.kari.com, "
                                 "2 — vr<магазин>-2.kari.com и т.д.")
        self._dvr_reg.setFixedHeight(30)
        self._dvr_reg.setFixedWidth(150)
        self._dvr_reg.setStyleSheet(_cmb)
        self._dvr_reg.currentIndexChanged.connect(self._dvr_update_host)
        top.addWidget(self._dvr_reg)

        # Прямое подключение по IP (видно только в режиме «По IP»)
        self._dvr_ip_lbl = lbl("IP:", "color:#64748b;font-size:12px;")
        self._dvr_ip = QLineEdit()
        self._dvr_ip.setFixedHeight(30)
        self._dvr_ip.setFixedWidth(115)
        self._dvr_ip.setPlaceholderText("10.20.143.50")
        self._dvr_ip.setToolTip("IP или имя регистратора. Порт можно вписать сюда же: 10.20.143.50:1024")
        self._dvr_ip.setStyleSheet(_inp)
        self._dvr_ip.textChanged.connect(self._dvr_update_host)
        self._dvr_ip.editingFinished.connect(self._dvr_ip_normalize)
        self._dvr_ip_port_lbl = lbl("Порт:", "color:#64748b;font-size:12px;")
        self._dvr_ip_port = QLineEdit("554")
        self._dvr_ip_port.setFixedHeight(30)
        self._dvr_ip_port.setFixedWidth(56)
        self._dvr_ip_port.setStyleSheet(_inp)
        self._dvr_ip_port.textChanged.connect(self._dvr_update_host)
        for _w in (self._dvr_ip_lbl, self._dvr_ip, self._dvr_ip_port_lbl, self._dvr_ip_port):
            top.addWidget(_w)
            _w.setVisible(False)

        # Скрытые поля хоста и порта — заполняются автоматически
        self._dvr_host = QLineEdit()
        self._dvr_host.setVisible(False)
        self._dvr_port = QLineEdit("554")
        self._dvr_port.setVisible(False)
        self._dvr_dports = QLineEdit(",".join(map(str, DVRIP_PORTS)))   # порты XM (DVRIP) этого регистратора
        self._dvr_dports.setVisible(False)

        # Автоопределение типа — теперь только внутри «Подключить» (кнопка не показывается)
        self._dvr_detect_btn = QPushButton("🔍")
        self._dvr_detect_btn.setFixedSize(42, 30)
        self._dvr_detect_btn.setToolTip("Автоматически определить тип регистратора по веб-интерфейсу")
        self._dvr_detect_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
            "border-radius:6px;font-size:18px;padding:0;}"
            "QPushButton:hover{background:#1e3a5f;border-color:#3b82f6;color:#fff;}"
        )
        self._dvr_detect_btn.clicked.connect(self._dvr_auto_detect)
        self._dvr_detect_btn.setVisible(False)

        # Логин
        top.addWidget(lbl("Логин:", "color:#64748b;font-size:12px;"))
        self._dvr_user = QLineEdit(self.config.get("dvr_user", "admin"))
        self._dvr_user.setFixedHeight(30)
        self._dvr_user.setStyleSheet(_inp)
        self._dvr_user.setFixedWidth(80)
        top.addWidget(self._dvr_user)

        # Пароль
        top.addWidget(lbl("Пароль:", "color:#64748b;font-size:12px;"))
        self._dvr_pwd = QLineEdit(self.config.get("dvr_pwd", ""))
        self._dvr_pwd.setFixedHeight(30)
        self._dvr_pwd.setEchoMode(QLineEdit.Password)
        self._dvr_pwd.setStyleSheet(_inp)
        self._dvr_pwd.setFixedWidth(100)
        top.addWidget(self._dvr_pwd)

        # Тип — определяется сам при подключении; список скрыт, но хранит найденный тип
        self._dvr_type = __import__('PyQt5.QtWidgets', fromlist=['QComboBox']).QComboBox()
        self._dvr_type.setFixedHeight(30)
        self._dvr_type.setFixedWidth(160)
        for t in DVR_TYPES:
            self._dvr_type.addItem(t)
        self._dvr_type.setStyleSheet(_cmb)
        self._dvr_type.setVisible(False)

        top.addStretch()
        outer_lay.addLayout(top)

        # ── Переключатель «Живое видео» / «Архив» ────────────────────────
        mode_row = QHBoxLayout(); mode_row.setSpacing(6)
        self._dvr_mode_live_btn = QPushButton("🔴  Живое видео")
        self._dvr_mode_arch_btn = QPushButton("📼  Архив")
        for b in (self._dvr_mode_live_btn, self._dvr_mode_arch_btn):
            b.setFixedHeight(28)
            b.setCheckable(True)
        self._dvr_mode_live_btn.setChecked(True)
        self._dvr_mode_live_btn.clicked.connect(lambda: self._dvr_set_mode(0))
        self._dvr_mode_arch_btn.clicked.connect(lambda: self._dvr_set_mode(1))
        mode_row.addWidget(self._dvr_mode_live_btn)
        mode_row.addWidget(self._dvr_mode_arch_btn)
        mode_row.addStretch()
        outer_lay.addLayout(mode_row)

        # ── Страница «Живое видео» ────────────────────────────────────────
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 8, 0, 0); lay.setSpacing(6)

        # ── Вторая строка: сетка, FPS, пресеты, кнопки ───────────────
        row2 = QHBoxLayout(); row2.setSpacing(6)

        row2.addWidget(lbl("Сетка:", "color:#64748b;font-size:12px;"))
        self._dvr_grid = __import__('PyQt5.QtWidgets', fromlist=['QComboBox']).QComboBox()
        self._dvr_grid.setFixedHeight(30)
        self._dvr_grid.setFixedWidth(90)
        for g in ["4×4 (16)", "3×3 (9)", "2×4 (8)", "2×2 (4)", "1×1 (1)"]:
            self._dvr_grid.addItem(g)
        self._dvr_grid.setStyleSheet(_cmb)
        self._dvr_grid.currentIndexChanged.connect(self._dvr_rebuild_grid)
        row2.addWidget(self._dvr_grid)

        row2.addWidget(lbl("FPS:", "color:#64748b;font-size:12px;"))
        self._dvr_fps = __import__('PyQt5.QtWidgets', fromlist=['QComboBox']).QComboBox()
        self._dvr_fps.setFixedHeight(30)
        self._dvr_fps.setFixedWidth(65)
        for f in ["5", "8", "10", "15"]:
            self._dvr_fps.addItem(f)
        self._dvr_fps.setCurrentIndex(1)
        self._dvr_fps.setStyleSheet(_cmb)
        row2.addWidget(self._dvr_fps)

        # Субпоток
        self._dvr_sub = __import__('PyQt5.QtWidgets', fromlist=['QCheckBox']).QCheckBox("Субпоток")
        self._dvr_sub.setChecked(True)
        self._dvr_sub.setToolTip("Использовать субпоток (меньше нагрузка, рекомендуется для 16 камер)")
        self._dvr_sub.setStyleSheet("QCheckBox{color:#94a3b8;font-size:12px;}")
        row2.addWidget(self._dvr_sub)

        row2.addStretch()

        row2.addSpacing(8)

        self._dvr_connect_btn = QPushButton("▶  Подключить")
        self._dvr_connect_btn.setFixedHeight(30)
        self._dvr_connect_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;border:none;color:#fff;"
            "border-radius:6px;font-size:12px;font-weight:700;padding:0 14px;}"
            "QPushButton:hover{background:#2563eb;}"
        )
        self._dvr_connect_btn.clicked.connect(self._dvr_connect)
        row2.addWidget(self._dvr_connect_btn)

        self._dvr_stop_btn = QPushButton("⏹  Стоп")
        self._dvr_stop_btn.setFixedHeight(30)
        self._dvr_stop_btn.setEnabled(False)
        self._dvr_stop_btn.setStyleSheet(
            "QPushButton{background:#7f1d1d;border:1px solid #ef4444;color:#fca5a5;"
            "border-radius:6px;font-size:12px;font-weight:700;padding:0 14px;}"
            "QPushButton:hover{background:#991b1b;}"
            "QPushButton:disabled{background:#1e2130;border-color:#2d3748;color:#475569;}"
        )
        self._dvr_stop_btn.clicked.connect(self._dvr_stop)
        row2.addWidget(self._dvr_stop_btn)

        lay.addLayout(row2)

        # ── Строка звука (кам. 1) ─────────────────────────────────────
        row3 = QHBoxLayout(); row3.setSpacing(8)

        self._dvr_audio_btn = QPushButton("🔇  Звук кам. 1")
        self._dvr_audio_btn.setFixedHeight(28)
        self._dvr_audio_btn.setCheckable(True)
        self._dvr_audio_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
            "border-radius:6px;font-size:11px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
            "QPushButton:checked{background:#065f46;border-color:#22c55e;color:#86efac;}"
        )
        self._dvr_audio_btn.toggled.connect(self._dvr_audio_toggle)
        row3.addWidget(self._dvr_audio_btn)

        row3.addWidget(lbl("🔊", "font-size:14px;background:transparent;border:none;"))
        self._dvr_volume = QSlider(Qt.Horizontal)
        self._dvr_volume.setRange(0, 100)
        self._dvr_volume.setValue(70)
        self._dvr_volume.setFixedWidth(120)
        self._dvr_volume.setFixedHeight(20)
        self._dvr_volume.setStyleSheet(
            "QSlider::groove:horizontal{height:4px;background:#2d3748;border-radius:2px;}"
            "QSlider::handle:horizontal{width:14px;height:14px;margin:-5px 0;"
            "background:#22c55e;border-radius:7px;}"
            "QSlider::sub-page:horizontal{background:#22c55e;border-radius:2px;}"
        )
        self._dvr_volume.valueChanged.connect(self._dvr_volume_changed)
        row3.addWidget(self._dvr_volume)

        self._dvr_vol_lbl = lbl("70%", "color:#64748b;font-size:11px;min-width:32px;")
        row3.addWidget(self._dvr_vol_lbl)
        row3.addStretch()
        lay.addLayout(row3)

        self._dvr_audio_proc = None  # (устарело, оставлено для совместимости проверок hasattr)
        self._dvr_audio_worker = None; self._dvr_audio_out = None; self._dvr_audio_io = None
        self._dvr_audio_backlog = bytearray()

        # ── Сетка камер ───────────────────────────────────────────────
        self._dvr_grid_widget = QWidget()
        self._dvr_grid_widget.setStyleSheet("background:#060810;border-radius:6px;")
        self._dvr_grid_layout = __import__('PyQt5.QtWidgets', fromlist=['QGridLayout']).QGridLayout(
            self._dvr_grid_widget
        )
        self._dvr_grid_layout.setSpacing(3)
        self._dvr_grid_layout.setContentsMargins(3, 3, 3, 3)
        lay.addWidget(self._dvr_grid_widget, 1)

        # Статус внизу
        self._dvr_status = lbl("", "color:#475569;font-size:11px;padding:2px 0;")
        st_row = QHBoxLayout(); st_row.setSpacing(6)
        st_row.addWidget(self._dvr_status, 1)
        self._dvr_log_btn = QPushButton("📋 Журнал подбора")
        self._dvr_log_btn.setFixedHeight(22)
        self._dvr_log_btn.setToolTip("Какие форматы адреса проверялись и что ответил регистратор (пароль скрыт)")
        self._dvr_log_btn.setStyleSheet("QPushButton{background:#1e2130;border:1px solid #2d3748;color:#94a3b8;"
                                        "border-radius:5px;font-size:11px;padding:0 8px;}QPushButton:hover{color:#fff;}")
        self._dvr_log_btn.clicked.connect(self._dvr_show_probe_log)
        st_row.addWidget(self._dvr_log_btn)
        lay.addLayout(st_row)

        # Инициализация
        self._dvr_cells = []
        self._dvr_rebuild_grid(0)

        self._dvr_stack = QStackedWidget()
        self._dvr_stack.addWidget(w)                          # страница 0 — живое видео
        self._dvr_stack.addWidget(self._tab_dvr_archive())    # страница 1 — архив
        outer_lay.addWidget(self._dvr_stack, 1)

        self._dvr_update_mode_btn_styles()
        return outer

    def _dvr_update_mode_btn_styles(self):
        active = ("QPushButton{background:#1d4ed8;color:#fff;border:none;border-radius:6px;"
                  "font-size:12px;font-weight:700;padding:0 14px;}")
        inactive = ("QPushButton{background:#1e2130;color:#94a3b8;border:none;border-radius:6px;"
                    "font-size:12px;font-weight:600;padding:0 14px;}"
                    "QPushButton:hover{background:#2d3748;color:#fff;}")
        self._dvr_mode_live_btn.setStyleSheet(active if self._dvr_mode_live_btn.isChecked() else inactive)
        self._dvr_mode_arch_btn.setStyleSheet(active if self._dvr_mode_arch_btn.isChecked() else inactive)

    def _dvr_set_mode(self, idx):
        self._dvr_stack.setCurrentIndex(idx)
        self._dvr_mode_live_btn.setChecked(idx == 0)
        self._dvr_mode_arch_btn.setChecked(idx == 1)
        self._dvr_update_mode_btn_styles()

    # ── Архив ────────────────────────────────────────────────────────────
    def _tab_dvr_archive(self):
        _dvr_ensure_archive_dir()
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 0, 0, 0); lay.setSpacing(6)

        _inp = (
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;padding:0 8px;height:30px;}"
            "QLineEdit:focus{border-color:#3b82f6;}"
        )
        _dt = (
            "QDateTimeEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;padding:0 6px;height:30px;}"
            "QDateTimeEdit:focus{border-color:#3b82f6;}"
        )
        _btn = (
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;height:30px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )

        top = QHBoxLayout(); top.setSpacing(6)
        top.addWidget(lbl("Канал:", "color:#64748b;font-size:12px;"))
        self._dvr_arch_ch = QLineEdit("1")
        self._dvr_arch_ch.setFixedWidth(36); self._dvr_arch_ch.setFixedHeight(30)
        self._dvr_arch_ch.setStyleSheet(_inp)
        top.addWidget(self._dvr_arch_ch)

        top.addWidget(lbl("С:", "color:#64748b;font-size:12px;"))
        self._dvr_arch_from = QDateTimeEdit(QDateTime.currentDateTime().addSecs(-3600))
        self._dvr_arch_from.setDisplayFormat("dd.MM.yyyy HH:mm")
        self._dvr_arch_from.setCalendarPopup(True)
        self._dvr_arch_from.setFixedHeight(30)
        self._dvr_arch_from.setStyleSheet(_dt)
        top.addWidget(self._dvr_arch_from)

        top.addWidget(lbl("По:", "color:#64748b;font-size:12px;"))
        self._dvr_arch_to = QDateTimeEdit(QDateTime.currentDateTime())
        self._dvr_arch_to.setDisplayFormat("dd.MM.yyyy HH:mm")
        self._dvr_arch_to.setCalendarPopup(True)
        self._dvr_arch_to.setFixedHeight(30)
        self._dvr_arch_to.setStyleSheet(_dt)
        top.addWidget(self._dvr_arch_to)

        quick_hour = QPushButton("Час"); quick_hour.setStyleSheet(_btn)
        quick_today = QPushButton("Сегодня"); quick_today.setStyleSheet(_btn)
        quick_hour.clicked.connect(lambda: self._dvr_arch_quick_range(hours=1))
        quick_today.clicked.connect(lambda: self._dvr_arch_quick_range(today=True))
        top.addWidget(quick_hour); top.addWidget(quick_today)

        search_btn = QPushButton("🔍  Найти записи")
        search_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;color:#fff;border:none;border-radius:6px;"
            "font-size:12px;font-weight:700;padding:0 14px;height:30px;}"
            "QPushButton:hover{background:#2563eb;}"
        )
        search_btn.clicked.connect(self._dvr_arch_search)
        self._dvr_arch_search_btn = search_btn
        top.addWidget(search_btn)

        probe_btn = QPushButton("🔬  Проверить порты")
        probe_btn.setStyleSheet(_btn)
        probe_btn.clicked.connect(self._dvr_arch_probe_ports)
        self._dvr_arch_probe_btn = probe_btn
        top.addWidget(probe_btn)

        top.addStretch()
        lay.addLayout(top)

        self._dvr_arch_status = lbl("", "color:#64748b;font-size:11px;")
        lay.addWidget(self._dvr_arch_status)

        # ── Список найденных записей ────────────────────────────────────
        self._dvr_arch_list = QListWidget()
        self._dvr_arch_list.setStyleSheet(
            "QListWidget{background:#1e2130;border:1px solid #2d3748;border-radius:8px;}"
            "QListWidget::item{border-bottom:1px solid #2d3748;}"
        )
        lay.addWidget(self._dvr_arch_list, 1)

        # Состояние архива для этой вкладки
        self._dvr_arch_segments   = []   # найденные сегменты (dict)
        self._dvr_arch_worker     = None
        self._dvr_arch_backend    = "hik"   # какой протокол реально сработал: hik/dahua/xm
        self._dvr_arch_hik_port   = 80      # на каком порту сработал Hikvision ISAPI
        self._dvr_arch_xm_port    = DVRIP_PORT   # на каком порту сработал DVRIP
        self._dvr_arch_conn       = None
        self._dvr_arch_probe_worker = None

        return w

    def _dvr_arch_quick_range(self, hours=None, today=False):
        now = QDateTime.currentDateTime()
        if today:
            start = QDateTime(now.date())
        else:
            start = now.addSecs(-3600 * hours)
        self._dvr_arch_from.setDateTime(start)
        self._dvr_arch_to.setDateTime(now)

    def _dvr_arch_probe_ports(self):
        host = self._dvr_host.text().strip()
        if not host:
            self._dvr_arch_status.setText("⚠️  Сначала укажи магазин/регистратор на вкладке «Живое видео»")
            return
        self._dvr_arch_probe_btn.setEnabled(False)
        self._dvr_arch_status.setText("⏳ Проверяю порты на %s…" % host)
        worker = _DvrPortProbeWorker(host)
        worker.result.connect(self._dvr_arch_on_probe_result)
        worker.finished.connect(lambda: self._dvr_arch_probe_btn.setEnabled(True))
        self._dvr_arch_probe_worker = worker
        worker.start()

    def _dvr_arch_on_probe_result(self, results):
        open_ports = [(p, d) for p, d, ok in results if ok]
        closed_ports = [p for p, d, ok in results if not ok]
        if not open_ports:
            self._dvr_arch_status.setText(
                "❌  Ни один из проверенных портов не открыт (%s) — "
                "либо регистратор недоступен, либо архивный API совсем на другом порту"
                % ", ".join(str(p) for p in closed_ports))
            return
        txt = "✅ Открыты: " + ", ".join("%d (%s)" % (p, d) for p, d in open_ports)
        txt += "   |   ❌ Закрыты: " + ", ".join(str(p) for p in closed_ports)
        self._dvr_arch_status.setText(txt)

    def _dvr_arch_search(self):
        host = self._dvr_host.text().strip()
        user = self._dvr_user.text().strip()
        pwd  = self._dvr_pwd.text()
        if not host:
            self._dvr_arch_status.setText("⚠️  Сначала укажи магазин/регистратор на вкладке «Живое видео»")
            return
        self._achv_track("dvr_archive_searches")
        try:
            channel = int(self._dvr_arch_ch.text().strip() or "1")
        except ValueError:
            channel = 1

        dt_start = self._dvr_arch_from.dateTime().toPyDateTime()
        dt_end   = self._dvr_arch_to.dateTime().toPyDateTime()
        typ = self._dvr_type.currentText()

        self._dvr_arch_list.clear()
        self._dvr_arch_segments = []
        self._dvr_arch_search_btn.setEnabled(False)
        self._dvr_arch_status.setText("⏳ Ищу записи…")

        self._dvr_arch_conn = (host, user, pwd, channel, dt_start, dt_end)

        logging.info("DVR archive: старт поиска host=%s channel=%s type=%s период=%s..%s",
                      host, channel, typ, dt_start, dt_end)

        cache = (self.config.get("dvr_stream_cache") or {}).get(host)
        if cache and cache[0] == "DVRIP" and int(cache[1]) != DVRIP_PORT:
            # живое видео уже нашло DVRIP на нестандартном порту (обычно 8000) — с него и начинаем
            self._dvr_arch_backend = "xm"
            logging.info("DVR archive: [1] пробую XM DVRIP:%s (найден при подключении)", cache[1])
            self._dvr_arch_status.setText("⏳ Ищу записи по протоколу XM (DVRIP:%s)…" % cache[1])
            worker = _XmArchiveSearchWorker(host, user, pwd, channel, dt_start, dt_end, port=int(cache[1]))
            worker.result.connect(self._dvr_arch_on_xm8000_search_result if int(cache[1]) == 8000
                                  else self._dvr_arch_on_dahua_search_result)
            self._dvr_arch_worker = worker
            worker.start()
            return
        if typ == "HiWatch / Hikvision":
            self._dvr_arch_backend = "hik"
            self._dvr_arch_hik_port = 80
            logging.info("DVR archive: [1] пробую Hikvision ISAPI:80")
            worker = _HikArchiveSearchWorker(host, user, pwd, channel, dt_start, dt_end, port=80)
            worker.result.connect(self._dvr_arch_on_hik80_search_result)
            # finished-сигнал включит кнопку обратно только после ФИНАЛЬНОЙ
            # попытки (порт 8000), см. _dvr_arch_on_hik80_search_result
        else:
            # Тип "Китайский (Dahua/XM)" объединяет два разных архивных API:
            # настоящий Dahua (HTTP RPC2) и XM/Xiongmai-клоны (бинарный DVRIP).
            # Пробуем сперва RPC2, и если он не подходит устройству —
            # автоматически пробуем DVRIP, без переспрашивания пользователя.
            self._dvr_arch_backend = "dahua"
            logging.info("DVR archive: [1] пробую Dahua RPC2")
            worker = _DahuaArchiveSearchWorker(host, user, pwd, channel, dt_start, dt_end)
            worker.result.connect(self._dvr_arch_on_dahua_search_result)
            # finished-сигнал включит кнопку обратно только после ФИНАЛЬНОЙ
            # попытки (см. _dvr_arch_on_dahua_search_result)
        self._dvr_arch_worker = worker
        worker.start()

    def _dvr_arch_on_dahua_search_result(self, segments, err):
        if err and not segments:
            logging.warning("DVR archive: [1] Dahua RPC2 не подошёл: %s", err)
            # Похоже, это не настоящий Dahua RPC2 — пробуем DVRIP (XM-клоны),
            # стандартный порт 34567
            logging.info("DVR archive: [2] пробую XM DVRIP:%d", DVRIP_PORT)
            self._dvr_arch_status.setText("⏳ RPC2 не подошёл, пробую протокол XM-клонов (DVRIP:34567)…")
            host, user, pwd, channel, dt_start, dt_end = self._dvr_arch_conn
            worker = _XmArchiveSearchWorker(host, user, pwd, channel, dt_start, dt_end, port=DVRIP_PORT)
            worker.result.connect(lambda s, e: self._dvr_arch_on_xm_search_result(s, e))
            self._dvr_arch_worker = worker
            worker.start()
            return
        logging.info("DVR archive: [1] Dahua RPC2 сработал, найдено записей: %d", len(segments))
        self._dvr_arch_search_btn.setEnabled(True)
        self._dvr_arch_on_search_result(segments, err)

    def _dvr_arch_on_xm_search_result(self, segments, err):
        if not err or segments:
            logging.info("DVR archive: [2] XM DVRIP:%d сработал, найдено записей: %d", DVRIP_PORT, len(segments))
            self._dvr_arch_backend = "xm"
            self._dvr_arch_xm_port = DVRIP_PORT
            self._dvr_arch_search_btn.setEnabled(True)
            self._dvr_arch_on_search_result(segments, err)
            return
        logging.warning("DVR archive: [2] XM DVRIP:%d не подошёл: %s", DVRIP_PORT, err)
        # Стандартный порт 34567 не подошёл — у некоторых прошивок DVRIP
        # висит на другом порту (см. настройки сети регистратора → "Media
        # Port"; часто это 8000).
        logging.info("DVR archive: [3] пробую XM DVRIP:8000")
        self._dvr_arch_status.setText("⏳ DVRIP:34567 не подошёл, пробую DVRIP на порту 8000 (Media Port)…")
        host, user, pwd, channel, dt_start, dt_end = self._dvr_arch_conn
        worker = _XmArchiveSearchWorker(host, user, pwd, channel, dt_start, dt_end, port=8000)
        worker.result.connect(lambda s, e: self._dvr_arch_on_xm8000_search_result(s, e))
        self._dvr_arch_worker = worker
        worker.start()

    def _dvr_arch_on_xm8000_search_result(self, segments, err):
        if not err or segments:
            logging.info("DVR archive: [3] XM DVRIP:8000 сработал, найдено записей: %d", len(segments))
            self._dvr_arch_backend = "xm"
            self._dvr_arch_xm_port = 8000
            self._dvr_arch_search_btn.setEnabled(True)
            self._dvr_arch_on_search_result(segments, err)
            return
        logging.warning("DVR archive: [3] XM DVRIP:8000 не подошёл: %s", err)
        # Ни Dahua, ни XM/DVRIP (на двух портах) не подошли — пробуем
        # Hikvision ISAPI на 80, затем на 8000, на всякий случай.
        logging.info("DVR archive: [4] пробую Hikvision ISAPI:80")
        self._dvr_arch_status.setText("⏳ DVRIP не подошёл, пробую Hikvision ISAPI (порт 80)…")
        host, user, pwd, channel, dt_start, dt_end = self._dvr_arch_conn
        worker = _HikArchiveSearchWorker(host, user, pwd, channel, dt_start, dt_end, port=80)
        worker.result.connect(lambda s, e: self._dvr_arch_on_hik80_search_result(s, e))
        self._dvr_arch_worker = worker
        worker.start()

    def _dvr_arch_on_hik80_search_result(self, segments, err):
        if not err or segments:
            logging.info("DVR archive: [4] Hikvision ISAPI:80 сработал, найдено записей: %d", len(segments))
            self._dvr_arch_backend = "hik"
            self._dvr_arch_hik_port = 80
            self._dvr_arch_search_btn.setEnabled(True)
            self._dvr_arch_on_search_result(segments, err)
            return
        logging.warning("DVR archive: [4] Hikvision ISAPI:80 не подошёл: %s", err)
        logging.info("DVR archive: [5] пробую Hikvision ISAPI:8000")
        self._dvr_arch_status.setText("⏳ ISAPI:80 не подошёл, пробую ISAPI на порту 8000…")
        host, user, pwd, channel, dt_start, dt_end = self._dvr_arch_conn
        worker = _HikArchiveSearchWorker(host, user, pwd, channel, dt_start, dt_end, port=8000)
        worker.result.connect(lambda s, e: self._dvr_arch_on_hik8000_search_result(s, e))
        worker.finished.connect(lambda: self._dvr_arch_search_btn.setEnabled(True))
        self._dvr_arch_worker = worker
        worker.start()

    def _dvr_arch_on_hik8000_search_result(self, segments, err):
        if not err or segments:
            logging.info("DVR archive: [5] Hikvision ISAPI:8000 сработал, найдено записей: %d", len(segments))
            self._dvr_arch_backend = "hik"
            self._dvr_arch_hik_port = 8000
        else:
            logging.warning("DVR archive: [5] Hikvision ISAPI:8000 не подошёл: %s", err)
            logging.warning("DVR archive: все протоколы исчерпаны, ни один не подошёл")
            err = "Hikvision ISAPI не подошёл ни на порту 80, ни на 8000. Последняя ошибка: %s" % err
        self._dvr_arch_on_search_result(segments, err)

    def _dvr_arch_on_search_result(self, segments, err):
        backend = getattr(self, "_dvr_arch_backend", "?")
        backend_name = {
            "hik": "Hikvision ISAPI (порт %d)" % getattr(self, "_dvr_arch_hik_port", 80),
            "dahua": "Dahua RPC2",
            "xm": "XM/Xiongmai DVRIP (порт %d)" % getattr(self, "_dvr_arch_xm_port", DVRIP_PORT),
        }.get(backend, backend)
        if err:
            self._dvr_arch_status.setText("❌  %s" % err)
            return
        if not segments:
            diag = getattr(self._dvr_arch_worker, "diagnostic", "")
            self._dvr_arch_status.setText(
                "Протокол %s ответил без ошибки, но записей за этот период не нашёл.%s"
                % (backend_name, ("  " + diag) if diag else ""))
            return
        self._dvr_arch_segments = segments
        self._dvr_arch_status.setText("[%s]  Найдено записей: %d" % (backend_name, len(segments)))
        for i, seg in enumerate(segments):
            item = QListWidgetItem()
            row = QWidget()
            rl = QHBoxLayout(row); rl.setContentsMargins(8, 6, 8, 6); rl.setSpacing(8)
            info = QVBoxLayout(); info.setSpacing(2)
            info.addWidget(lbl("%s  →  %s" % (seg.get("start", "?"), seg.get("end", "?")),
                                "color:#e2e8f0;font-size:12px;font-weight:600;background:transparent;border:none;"))
            size = seg.get("size", 0)
            try:
                size = float(size)
            except (TypeError, ValueError):
                size = 0
            size_txt = ("%.1f МБ" % (size / 1048576)) if size else ""
            info.addWidget(lbl(size_txt, "color:#64748b;font-size:10px;background:transparent;border:none;"))
            rl.addLayout(info, 1)
            item.setSizeHint(row.sizeHint())
            self._dvr_arch_list.addItem(item)
            self._dvr_arch_list.setItemWidget(item, row)
            item.setData(Qt.UserRole, i)

    def _dvr_rebuild_grid(self, _=None):
        """Пересобирает сетку ячеек камер под выбранный размер."""
        self._dvr_stop()
        # Очищаем
        while self._dvr_grid_layout.count():
            it = self._dvr_grid_layout.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._dvr_cells = []

        grid_map = {
            "4×4 (16)": (4, 4),
            "3×3 (9)":  (3, 3),
            "2×4 (8)":  (2, 4),
            "2×2 (4)":  (2, 2),
            "1×1 (1)":  (1, 1),
        }
        text = self._dvr_grid.currentText()
        rows, cols = grid_map.get(text, (4, 4))
        ch = 1
        for r in range(rows):
            for c in range(cols):
                cell = CameraCell(ch)
                cell.clicked.connect(self._dvr_fullscreen)
                self._dvr_grid_layout.addWidget(cell, r, c)
                self._dvr_cells.append(cell)
                ch += 1

    def _dvr_detect_type(self, host, user, pwd):
        """Определяет производителя регистратора (см. detect_dvr_type)."""
        return detect_dvr_type(host)

    def _dvr_auto_detect(self):
        """Запускает автоопределение типа регистратора в фоне."""
        host = self._dvr_host.text().strip()
        if not host:
            self._dvr_status.setText("⚠️ Введи хост для определения типа")
            return

        self._dvr_detect_btn.setEnabled(False)
        self._dvr_detect_btn.setText("⏳")
        self._dvr_status.setText("Определяю тип регистратора: %s …" % host)

        class _DetectWorker(_SafeThread):
            done = pyqtSignal(object)   # str или None
            def __init__(self, h): super().__init__(); self.h = h
            def run(self): self.done.emit(detect_dvr_type(self.h))

        worker = _DetectWorker(host)

        def _on_done(result, _w=worker):
            self._dvr_detect_btn.setEnabled(True)
            self._dvr_detect_btn.setText("🔍")
            if result:
                idx = self._dvr_type.findText(result)
                if idx >= 0:
                    self._dvr_type.setCurrentIndex(idx)
                self._dvr_status.setText("✅ Похоже на %s — точный формат потока подберётся при подключении" % result)
            else:
                self._dvr_status.setText("ℹ️ По странице регистратора тип не понять — формат потока "
                                         "подберётся автоматически при подключении")

        worker.done.connect(_on_done, Qt.QueuedConnection)
        worker.start()
        # Держим ссылку
        if not hasattr(self, '_dvr_detect_workers'):
            self._dvr_detect_workers = []
        self._dvr_detect_workers.append(worker)

    def _dvr_connect(self):
        """Подключает все камеры согласно текущим настройкам."""
        host = self._dvr_host.text().strip()
        user = self._dvr_user.text().strip()
        pwd  = self._dvr_pwd.text()
        fps  = int(self._dvr_fps.currentText())
        sub  = self._dvr_sub.isChecked()
        port = self._dvr_port.text().strip() or "554"

        if not host:
            self._dvr_status.setText("⚠️ Укажи хост регистратора")
            return

        self._achv_track("dvr_connected")

        # Сохраняем логин/пароль/порт в конфиг
        self.config["dvr_user"] = user
        self.config["dvr_pwd"]  = pwd
        self.config["dvr_port"] = port
        save_config(self.config)

        self._dvr_connect_btn.setEnabled(False)
        self._dvr_stop_btn.setEnabled(True)
        self._dvr_status.setText("🔍 Определяю тип регистратора %s…" % host)

        # Останавливаем текущие потоки, собираем живые для ожидания
        old_workers = []
        for cell in self._dvr_cells:
            if cell._worker and cell._worker.isRunning():
                old_workers.append(cell._worker)
            cell.stop_stream()

        # Автоопределение типа в фоне — не блокирует UI
        class _DetectWorker(_SafeThread):
            done = pyqtSignal(object)  # (тип по странице, тип, вариант, причина)
            step = pyqtSignal(str)     # ход подбора — в строку состояния
            def __init__(self, parent_win, h, u, p, wait_for, port="554", typ=None, dports=DVRIP_PORTS):
                super().__init__()
                self._w = parent_win; self._h = h; self._u = u; self._p = p; self._port = port
                self._dports = tuple(dports or DVRIP_PORTS)
                self._typ = dvr_type_key(typ) if typ else None
                self._had_streams = bool(wait_for)
            def run(self):
                import concurrent.futures as _cf
                t0 = time.monotonic()
                if self._had_streams:
                    time.sleep(1.0)          # регистратор ещё держит только что закрытые сессии
                cache = (self._w.config.get("dvr_stream_cache") or {}).get(self._h)
                verified = bool(cache) and len(cache) >= 3 and cache[2] == "ok"
                jlog = self._w._dvr_probe_log = ["Регистратор %s, порт RTSP %s, порты XM %s, логин %s" % (
                    self._h, self._port, ", ".join(map(str, self._dports)), self._u)]
                if verified:                                     # формат уже проверен — без определения типа
                    v, idx, reason = dvr_probe_stream(self._h, self._port, self._u, self._p, None,
                                                      prefer=cache[:2], verified=True, progress=self.step.emit,
                                                      log=jlog, dvrip_ports=self._dports)
                    if v is not None or "XM ответил" in (reason or ""):
                        self.done.emit((None, v, idx, reason))      # производитель не проверялся — пишем про формат
                        return
                # всё сразу: визитка, тип по странице и вход по XM (DVRIP) — XM отвечает за доли секунды
                self.step.emit("смотрю, что за регистратор…")
                ex = _cf.ThreadPoolExecutor(max_workers=3)
                dlog = []
                f_fp = ex.submit(dvr_fingerprint, self._h, self._port)
                f_dt = ex.submit(detect_dvr_type, self._h)
                f_dv = ex.submit(dvr_dvrip_probe, self._h, self._u, self._p, self._dports, dlog, 3.0)
                try:
                    p_d, _info, dwhy = f_dv.result()
                except Exception as e:
                    p_d, dwhy = None, "ошибка: %s" % e
                xm = "XM / NETSurveillance"
                if p_d:
                    ex.shutdown(wait=False)
                    jlog.extend(dlog)
                    jlog.append("подбор занял %.1f с" % (time.monotonic() - t0))
                    self.done.emit((xm, "DVRIP", p_d, ""))
                    return
                if "XM ответил" in (dwhy or ""):
                    # это точно XM, но вход не принят — другие способы с тем же паролем
                    # ничего не дадут, а лишние попытки блокируют учётную запись
                    ex.shutdown(wait=False)
                    jlog.extend(dlog)
                    self.done.emit((xm, None, None, "по протоколу XM (DVRIP) %s" % dwhy))
                    return
                fp_vendor = None
                try:
                    lines, opened, title, rserv = f_fp.result()
                    jlog.extend(lines)
                    r = (rserv or "").lower()
                    if "hikvision" in r or "hiwatch" in r:
                        fp_vendor = "HiWatch / Hikvision"
                    elif "dahua" in r:
                        fp_vendor = "Dahua"
                    elif 34567 in opened:
                        fp_vendor = xm
                except Exception as e:
                    jlog.append("Визитка регистратора: не получилась (%s)" % e)
                try:
                    vendor = f_dt.result() or fp_vendor
                except Exception:
                    vendor = fp_vendor
                ex.shutdown(wait=False)
                jlog.extend(dlog)
                jlog.append("Тип по странице/портам: %s" % (vendor or "не определён"))
                v, idx, reason = dvr_probe_stream(self._h, self._port, self._u, self._p, vendor,
                                                  prefer=cache[:2] if cache else None, progress=self.step.emit, log=jlog,
                                                  preferred_type=self._typ, dvrip_ports=self._dports,
                                                  dvrip_pre=(None, dwhy))
                self.done.emit((vendor, v, idx, reason))

        def _on_detected(res, _host=host, _user=user, _pwd=pwd, _fps=fps, _sub=sub, _port=port):
            vendor, v, idx, reason = res
            if v is None:
                if reason == "не найден ffmpeg":
                    v, idx = dvr_type_key(self._dvr_type.currentText()), 0      # проверить нечем — пробуем как есть
                else:
                    self._dvr_status.setText("❌ %s%s" % (("%s: " % vendor) if vendor else "", reason))
                    self._dvr_connect_btn.setEnabled(True)
                    self._dvr_stop_btn.setEnabled(False)
                    return
            k = self._dvr_type.findText(v) if v in DVR_TYPES else -1
            if k >= 0:
                self._dvr_type.blockSignals(True)
                self._dvr_type.setCurrentIndex(k)
                self._dvr_type.blockSignals(False)
            self._dvr_tpl = (_host, v, idx)                                   # для полноэкранного и звука
            if reason not in ("same", "unverified"):   # проверенным считаем только «каналы разные»
                self.config.setdefault("dvr_stream_cache", {})[_host] = [v, idx, "ok"]
            else:
                (self.config.get("dvr_stream_cache") or {}).pop(_host, None)
            save_config(self.config)
            if v == "DVRIP":
                xi = self._dvr_type.findText("XM / NETSurveillance")
                if xi >= 0:
                    self._dvr_type.blockSignals(True)
                    self._dvr_type.setCurrentIndex(xi)
                    self._dvr_type.blockSignals(False)
                nch = 0
                for ln in getattr(self, "_dvr_probe_log", []) or []:
                    m = re.match(r"DVRIP порт\s+%d\s+вход выполнен, каналов: (\d+)" % idx, ln)
                    if m:
                        nch = int(m.group(1))
                if nch:
                    self.__dict__.setdefault("_dvr_dvrip_channels", {})[_host] = nch
                head = "✅ XM / NETSurveillance по протоколу DVRIP, порт %d%s" % (
                    idx, (", каналов: %d" % nch) if nch else "")
            elif v == "ONVIF":
                head = "✅ Адреса каналов получены от самого регистратора (ONVIF): %d кан." % len(idx)
            elif reason == "unverified":
                head = ("⚠️ Видео есть (формат «%s», вариант %d), но регистратор не дал проверить, что каналы разные — "
                        "если картинки одинаковые, открой «📋 Журнал подбора»" % (v, idx + 1))
            elif reason == "same":
                head = ("⚠️ Регистратор во всех известных форматах отдаёт одну и ту же камеру, а по ONVIF не ответил. "
                        "Пришли модель регистратора — добавлю его формат")
            elif vendor == v:
                head = "✅ %s, формат %d" % (v, idx + 1)
            else:
                # многие китайские регистраторы понимают адреса «чужого» формата (часто Hikvision)
                head = "✅ Регистратор отдаёт видео по адресам формата «%s» (вариант %d)%s" % (
                    v, idx + 1, (", по странице похож на %s" % vendor) if vendor else "")
            if v == "ONVIF":
                n_cams = min(len(self._dvr_cells), len(idx))
            elif v == "DVRIP" and getattr(self, "_dvr_dvrip_channels", {}).get(_host):
                n_cams = min(len(self._dvr_cells), self._dvr_dvrip_channels[_host])
            else:
                n_cams = len(self._dvr_cells)
            self._dvr_status.setText("%s  |  Подключаю %d камер…" % (head, n_cams))
            for cell in self._dvr_cells:
                url = self._dvr_url(_host, _port, _user, _pwd, cell.channel, main=not _sub)
                if url:
                    cell.start_stream(url, fps=_fps)

        self._dvr_status.setText("🔍 Подключаюсь к %s…" % host)
        _dp = tuple(int(x) for x in re.findall(r"\d+", self._dvr_dports.text())) if hasattr(self, "_dvr_dports") else ()
        self._dvr_detect_thread = _DetectWorker(self, host, user, pwd, old_workers, port, self._dvr_type.currentText(),
                                                _dp or DVRIP_PORTS)
        self._dvr_detect_thread.done.connect(_on_detected, Qt.QueuedConnection)
        self._dvr_detect_thread.step.connect(
            lambda t, _h=host: self._dvr_status.setText("🔍 %s: %s" % (_h, t)), Qt.QueuedConnection)
        self._dvr_detect_thread.start()

    def _dvr_show_probe_log(self):
        text = "\n".join(getattr(self, "_dvr_probe_log", None) or ["Подбора ещё не было — нажми «Подключить»."])
        dlg = QDialog(self)
        dlg.setWindowTitle("Журнал подбора формата видео")
        dlg.resize(820, 600)
        v = QVBoxLayout(dlg)
        box = QTextEdit(); box.setReadOnly(True); box.setPlainText(text)
        box.setStyleSheet("font-family:Consolas,monospace;font-size:12px;")
        v.addWidget(box, 1)
        if DVR_LAST_FRAMES:                         # какие кадры сравнивались (последние проверки)
            v.addWidget(QLabel("Что сравнивалось (кадры каналов, как их видит проверка):"))
            sc = QScrollArea(); sc.setWidgetResizable(True); sc.setFixedHeight(190)
            inner = QWidget(); grid = QVBoxLayout(inner); grid.setSpacing(4)
            for addr, frames in DVR_LAST_FRAMES[-4:]:
                row = QHBoxLayout()
                cap = QLabel(addr[-60:]); cap.setFixedWidth(330); cap.setStyleSheet("font-size:10px;")
                row.addWidget(cap)
                for chn, f in frames:
                    img = QImage(bytes(f), DVR_CMP_W, DVR_CMP_H, DVR_CMP_W, QImage.Format_Grayscale8).copy()
                    pic = QLabel(); pic.setPixmap(QPixmap.fromImage(img).scaled(96, 54))
                    pic.setToolTip("канал %d" % chn)
                    col = QVBoxLayout(); col.addWidget(pic); col.addWidget(QLabel("к%d" % chn))
                    row.addLayout(col)
                row.addStretch()
                grid.addLayout(row)
            sc.setWidget(inner)
            v.addWidget(sc)
        row = QHBoxLayout()
        cp = QPushButton("📋 Скопировать"); cp.clicked.connect(lambda: QApplication.clipboard().setText(text))
        cl = QPushButton("Закрыть"); cl.clicked.connect(dlg.accept)
        row.addWidget(cp); row.addStretch(); row.addWidget(cl)
        v.addLayout(row)
        dlg.exec_()

    def _dvr_url(self, host, port, user, pwd, ch, main=True, typ=None):
        """Адрес канала: подобранный при подключении (формат или готовые адреса ONVIF),
        запомненный для регистратора или по выбранному типу. None — такого канала нет."""
        sel = getattr(self, "_dvr_tpl", None)
        if not (sel and sel[0] == host):
            cache = (self.config.get("dvr_stream_cache") or {}).get(host)
            sel = (host, cache[0], cache[1]) if cache else None
        if sel and sel[1] == "ONVIF":
            lst = sel[2]
            return lst[ch - 1][0 if main else 1] if 0 < ch <= len(lst) else None
        if sel and sel[1] == "DVRIP":
            nch = getattr(self, "_dvr_dvrip_channels", {}).get(host, 0)
            if nch and ch > nch:
                return None
            return dvrip_url(host, sel[2], user, pwd, ch, main=main)
        if sel and sel[1] in DVR_TYPES and isinstance(sel[2], int) and sel[2] < len(DVR_TYPES[sel[1]]["cands"]):
            tpl = DVR_TYPES[sel[1]]["cands"][sel[2]][0 if main else 1]
        else:
            tpl = DVR_TYPES[dvr_type_key(typ or self._dvr_type.currentText())]["cands"][0][0 if main else 1]
        return dvr_format_url(tpl, host, port, user, pwd, ch)

    def _dvr_audio_start(self):
        """Звук с канала 1: ffmpeg → PCM → QAudioOutput (колонки по умолчанию)."""
        self._dvr_audio_stop()
        host = self._dvr_host.text().strip()
        user = self._dvr_user.text().strip()
        pwd  = self._dvr_pwd.text()
        port = self._dvr_port.text().strip() or "554"
        typ  = self._dvr_type.currentText()

        if not host:
            self._dvr_audio_fail("сначала укажи магазин/регистратор")
            return

        url = self._dvr_url(host, port, user, pwd, 1, main=True, typ=typ)
        if not url:
            self._dvr_audio_fail("сначала нажми «Подключить» — MAoS подберёт способ связи с регистратором")
            return

        try:
            from PyQt5.QtMultimedia import QAudioOutput, QAudioFormat, QAudioDeviceInfo
        except Exception as e:
            self._dvr_audio_fail("QtMultimedia недоступен (%s)" % e)
            return

        dev = QAudioDeviceInfo.defaultOutputDevice()
        if dev.isNull():
            self._dvr_audio_fail("не найдено устройство вывода звука")
            return
        fmt = QAudioFormat()
        fmt.setCodec("audio/pcm")
        fmt.setSampleRate(48000)
        fmt.setChannelCount(2)
        fmt.setSampleSize(16)
        fmt.setByteOrder(QAudioFormat.LittleEndian)
        fmt.setSampleType(QAudioFormat.SignedInt)
        if not dev.isFormatSupported(fmt):
            fmt = dev.nearestFormat(fmt)
        if (fmt.sampleSize() != 16 or fmt.sampleType() != QAudioFormat.SignedInt
                or fmt.byteOrder() != QAudioFormat.LittleEndian):
            self._dvr_audio_fail("устройство вывода не поддерживает 16-bit PCM")
            return

        rate, ch = fmt.sampleRate(), fmt.channelCount()
        self._dvr_audio_frame = ch * 2                  # байт на кадр
        self._dvr_audio_bps   = rate * ch * 2           # байт в секунду
        out = QAudioOutput(dev, fmt, self)
        out.setBufferSize(int(self._dvr_audio_bps * 0.4))   # ~400 мс
        out.setVolume(self._dvr_volume.value() / 100.0)
        io = out.start()
        if io is None:
            out.deleteLater()
            self._dvr_audio_fail("не удалось открыть устройство вывода звука")
            return
        self._dvr_audio_out = out
        self._dvr_audio_io = io
        self._dvr_audio_backlog = bytearray()
        self._dvr_audio_src_off = 0

        worker = (DvripAudioWorker if url.startswith("dvrip://") else DvrAudioWorker)(url, rate, ch)
        worker.chunk.connect(self._dvr_audio_on_chunk)
        worker.error.connect(self._dvr_audio_on_error)
        self._dvr_audio_worker = worker

        if getattr(self, "_dvr_audio_timer", None) is None:
            self._dvr_audio_timer = QTimer(self)
            self._dvr_audio_timer.setInterval(15)
            self._dvr_audio_timer.timeout.connect(self._dvr_audio_pump)
        self._dvr_audio_timer.start()

        self._dvr_audio_btn.setText("🔊  Звук кам. 1")
        self._dvr_status.setText("🔊 Звук: подключаюсь к камере 1…")
        worker.start()

    def _dvr_audio_on_chunk(self, data):
        if self._dvr_status.text().startswith("🔊 Звук: подключаюсь"):
            self._dvr_status.setText("🔊 Звук камеры 1 включён")
        self._dvr_audio_backlog += data
        self._dvr_audio_pump()

    def _dvr_audio_pump(self):
        out = getattr(self, "_dvr_audio_out", None)
        io = getattr(self, "_dvr_audio_io", None)
        backlog = getattr(self, "_dvr_audio_backlog", None)
        if out is None or io is None or not backlog:
            return
        fr = self._dvr_audio_frame
        off = self._dvr_audio_src_off   # сколько байт уже убрано с начала потока
        # Не копим задержку: если накопилось больше ~1 с — выбрасываем самое
        # старое, оставляем ~0.5 с. Выбрасываем так, чтобы следующий байт
        # пришёлся на границу кадра (иначе каналы поменяются местами).
        if len(backlog) > self._dvr_audio_bps:
            drop = len(backlog) - self._dvr_audio_bps // 2
            drop -= (off + drop) % fr
            if drop > 0:
                del backlog[:drop]
                self._dvr_audio_src_off = off = off + drop
        free = out.bytesFree()
        free -= free % fr
        if free <= 0:
            return
        n = io.write(bytes(backlog[:free]))
        if n and n > 0:
            del backlog[:n]
            self._dvr_audio_src_off = off + n

    def _dvr_audio_on_error(self, msg):
        self._dvr_audio_fail(msg)

    def _dvr_audio_fail(self, msg):
        """Останавливает звук, отжимает кнопку и показывает причину."""
        self._dvr_audio_stop()
        self._dvr_audio_btn.blockSignals(True)
        self._dvr_audio_btn.setChecked(False)
        self._dvr_audio_btn.blockSignals(False)
        self._dvr_status.setText("❌ Звук: %s" % msg)

    def _dvr_audio_stop(self):
        """Останавливает воспроизведение звука."""
        t = getattr(self, "_dvr_audio_timer", None)
        if t is not None:
            t.stop()
        w = getattr(self, "_dvr_audio_worker", None)
        if w is not None:
            for sig in (w.chunk, w.error):
                try:
                    sig.disconnect()
                except Exception:
                    pass
            w.stop()   # поток доживает сам — его держит реестр _SafeThread
            self._dvr_audio_worker = None
        out = getattr(self, "_dvr_audio_out", None)
        if out is not None:
            try:
                out.stop()
            except Exception:
                pass
            out.deleteLater()
            self._dvr_audio_out = None
            self._dvr_audio_io = None
        self._dvr_audio_backlog = bytearray()
        self._dvr_audio_btn.setText("🔇  Звук кам. 1")

    def _dvr_audio_toggle(self, checked):
        if checked and not self._feature_guard("dvr_audio"):
            self._dvr_audio_btn.blockSignals(True)
            self._dvr_audio_btn.setChecked(False)
            self._dvr_audio_btn.blockSignals(False)
            return
        if checked:
            self._dvr_audio_start()
        else:
            self._dvr_audio_stop()

    def _dvr_volume_changed(self, value):
        self._dvr_vol_lbl.setText("%d%%" % value)
        # Громкость меняется на лету, поток звука не перезапускаем
        out = getattr(self, "_dvr_audio_out", None)
        if out is not None:
            out.setVolume(value / 100.0)

    @staticmethod
    def _dvr_parse_addr(text, port_text):
        """Из того, что ввёл пользователь, делает (host, port): убирает схему
        (rtsp://, http://), путь и логин:пароль@, понимает «ip:порт»."""
        host = (text or "").strip()
        low = host.lower()
        for pre in ("rtsp://", "http://", "https://"):
            if low.startswith(pre):
                host = host[len(pre):]
                break
        host = host.split("/")[0]
        if "@" in host:
            host = host.rsplit("@", 1)[1]
        port = (port_text or "").strip()
        if host.count(":") == 1:
            h, _, p = host.partition(":")
            if p.isdigit():
                host, port = h, p
        if not port.isdigit():
            port = "554"
        return host, port

    def _dvr_src_changed(self, idx):
        """Переключатель «По магазину» / «По IP»."""
        ip_mode = (idx == 1)
        for w in (self._dvr_shop_lbl, self._dvr_shop, self._dvr_reg_lbl, self._dvr_reg):
            w.setVisible(not ip_mode)
        for w in (self._dvr_ip_lbl, self._dvr_ip, self._dvr_ip_port_lbl, self._dvr_ip_port):
            w.setVisible(ip_mode)
        self._dvr_update_host()

    def _dvr_ip_normalize(self):
        """Когда закончили ввод IP: «ip:порт» раскладываем по двум полям."""
        host, port = self._dvr_parse_addr(self._dvr_ip.text(), self._dvr_ip_port.text())
        for w, t in ((self._dvr_ip, host), (self._dvr_ip_port, port)):
            w.blockSignals(True)
            w.setText(t)
            w.blockSignals(False)
        self._dvr_update_host()

    def _dvr_update_host(self):
        """Обновляет скрытые поля хоста и порта: по IP (режим «По IP») или по
        номеру магазина и выбору регистратора."""
        dp = getattr(self, "_dvr_dports", None)
        if hasattr(self, '_dvr_src') and self._dvr_src.currentIndex() == 1:
            host, port = self._dvr_parse_addr(self._dvr_ip.text(), self._dvr_ip_port.text())
            rport, dports = dvr_split_port(port)
            self._dvr_host.setText(host)
            self._dvr_port.setText(rport)
            if dp is not None:
                dp.setText(",".join(map(str, dports)))
            return
        num = self._dvr_shop.text().strip() if hasattr(self, '_dvr_shop') else ""
        idx = self._dvr_reg.currentIndex() if hasattr(self, '_dvr_reg') else 0
        idx = max(0, idx)
        rport, dports = dvr_reg_ports(idx)
        if dp is not None:
            dp.setText(",".join(map(str, dports)))
        self._dvr_port.setText(str(rport))
        if not num:
            self._dvr_host.setText("")
            return
        self._dvr_host.setText("vr%s%s.kari.com" % (num, "" if idx == 0 else "-%d" % (idx + 1)))

    def _dvr_stop(self):
        """Останавливает все потоки — мгновенно (без ожидания)."""
        if not hasattr(self, '_dvr_cells'):
            return
        for cell in self._dvr_cells:
            cell.stop_stream()
        # Останавливаем аудио
        if hasattr(self, '_dvr_audio_proc'):
            self._dvr_audio_stop()
        if hasattr(self, '_dvr_audio_btn') and self._dvr_audio_btn.isChecked():
            self._dvr_audio_btn.blockSignals(True)
            self._dvr_audio_btn.setChecked(False)
            self._dvr_audio_btn.blockSignals(False)
        if hasattr(self, '_dvr_detect_thread') and self._dvr_detect_thread:
            try:
                self._dvr_detect_thread.quit()
            except Exception:
                pass
            self._dvr_detect_thread = None
        self._dvr_connect_btn.setEnabled(True)
        self._dvr_stop_btn.setEnabled(False)
        self._dvr_status.setText("Остановлено")

    def _dvr_fullscreen(self, channel):
        """Открывает одну камеру на весь экран в отдельном окне."""
        host = self._dvr_host.text().strip()
        user = self._dvr_user.text().strip()
        pwd  = self._dvr_pwd.text()
        typ  = self._dvr_type.currentText()
        sub  = self._dvr_sub.isChecked()
        port = self._dvr_port.text().strip() or "554"

        if not host:
            return

        url = self._dvr_url(host, port, user, pwd, channel, main=True, typ=typ)   # полноэкранный — основной поток
        if not url:
            return

        win = QWidget(self, Qt.Window)
        win.setWindowTitle("Камера %d  —  %s" % (channel, host))
        win.resize(1280, 720)
        win.setStyleSheet("background:#000;")
        wl = QVBoxLayout(win); wl.setContentsMargins(0, 0, 0, 0)

        video_lbl = QLabel("⏳  Подключение…")
        video_lbl.setAlignment(Qt.AlignCenter)
        video_lbl.setStyleSheet("color:#64748b;font-size:16px;background:#000;")
        wl.addWidget(video_lbl, 1)

        status = lbl("", "color:#475569;font-size:11px;background:#111;padding:3px 8px;")
        wl.addWidget(status)

        worker = make_frame_worker(url, 25)

        def _on_frame(qi, _lbl=video_lbl, _w=win):
            sz = _lbl.size()
            px = __import__('PyQt5.QtGui', fromlist=['QPixmap']).QPixmap.fromImage(qi)
            _lbl.setPixmap(px.scaled(sz, Qt.KeepAspectRatio, Qt.FastTransformation))

        def _on_err(msg, _s=status):
            _s.setText("❌ " + msg)
            _s.setStyleSheet("color:#ef4444;font-size:11px;background:#111;padding:3px 8px;")

        worker.frame_ready.connect(_on_frame)
        worker.error.connect(_on_err)

        # Держим ссылку на worker чтобы GC не убил раньше времени
        win._rtsp_worker = worker

        def _on_close(*args, _w=worker):
            # destroyed передаёт QObject* как аргумент — игнорируем его через *args
            try:
                _w.stop()
                _w.quit()
                _w.wait(1000)
            except Exception:
                pass

        win.destroyed.connect(_on_close)
        worker.start()

        status.setText("▶  %s  |  Камера %d  (основной поток)" % (host, channel))
        win.show()

    def _dvr_save_preset(self):
        name, ok = QInputDialog.getText(self, "Сохранить пресет", "Название пресета:")
        if not ok or not name.strip():
            return
        preset = {
            "name": name.strip(),
            "host": self._dvr_host.text().strip(),
            "port": self._dvr_port.text().strip() or "554",
            "user": self._dvr_user.text().strip(),
            "pwd":  self._dvr_pwd.text(),
            "type": self._dvr_type.currentText(),
            "grid": self._dvr_grid.currentText(),
            "fps":  self._dvr_fps.currentText(),
            "sub":  self._dvr_sub.isChecked(),
        }
        # Обновить если уже есть с таким именем
        for i, p in enumerate(self._dvr_presets):
            if p.get("name") == preset["name"]:
                self._dvr_presets[i] = preset
                break
        else:
            self._dvr_presets.append(preset)
        save_dvr_presets(self._dvr_presets)
        self._dvr_reload_presets()
        idx = self._dvr_preset_combo.findText(preset["name"])
        if idx >= 0:
            self._dvr_preset_combo.blockSignals(True)
            self._dvr_preset_combo.setCurrentIndex(idx)
            self._dvr_preset_combo.blockSignals(False)

    def _dvr_delete_preset(self):
        name = self._dvr_preset_combo.currentText()
        if not name or name == "— выбрать —":
            return
        if QMessageBox.question(self, "Удалить", "Удалить пресет «%s»?" % name,
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        self._dvr_presets = [p for p in self._dvr_presets if p.get("name") != name]
        save_dvr_presets(self._dvr_presets)
        self._dvr_reload_presets()

    def _dvr_reload_presets(self):
        self._dvr_preset_combo.blockSignals(True)
        self._dvr_preset_combo.clear()
        self._dvr_preset_combo.addItem("— выбрать —")
        for p in self._dvr_presets:
            self._dvr_preset_combo.addItem(p.get("name", "?"))
        self._dvr_preset_combo.blockSignals(False)

    def _dvr_load_preset(self, idx):
        if idx <= 0 or idx - 1 >= len(self._dvr_presets):
            return
        p = self._dvr_presets[idx - 1]
        # Пресет хранит готовый адрес — переключаемся в режим «По IP» и
        # раскладываем хост/порт по полям (порт в старых пресетах не
        # сохранялся — тогда оставляем текущий).
        host = p.get("host", "")
        port = str(p.get("port") or self._dvr_port.text().strip() or "554")
        self._dvr_src.blockSignals(True)
        self._dvr_src.setCurrentIndex(1)
        self._dvr_src.blockSignals(False)
        for w, t in ((self._dvr_ip, host), (self._dvr_ip_port, port)):
            w.blockSignals(True)
            w.setText(t)
            w.blockSignals(False)
        self._dvr_src_changed(1)
        self._dvr_user.setText(p.get("user", "admin"))
        self._dvr_pwd.setText(p.get("pwd", ""))
        i = self._dvr_type.findText(p.get("type", ""))
        if i >= 0: self._dvr_type.setCurrentIndex(i)
        i = self._dvr_grid.findText(p.get("grid", "4×4 (16)"))
        if i >= 0: self._dvr_grid.setCurrentIndex(i)
        i = self._dvr_fps.findText(p.get("fps", "8"))
        if i >= 0: self._dvr_fps.setCurrentIndex(i)
        self._dvr_sub.setChecked(p.get("sub", True))



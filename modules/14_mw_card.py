# -*- coding: utf-8 -*-
# MAoS · модуль «mw_card» — главное окно: карточка магазина.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwCard:
    """Часть MainWindow (карточка магазина). Методы работают как методы главного окна."""


    # ── Вкладка Карточка ──────────────────────────────────────────────
    def _tab_card(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 10, 0, 0); lay.setSpacing(8)

        hdr = QHBoxLayout()
        self.card_title_lbl = lbl("", "color:#64748b;font-size:11px;font-weight:700;")
        self.card_refresh_btn = QPushButton("🔄  Обновить")
        self.card_refresh_btn.setFixedHeight(32); self.card_refresh_btn.setFixedWidth(140)
        self.card_refresh_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;border-color:#3b82f6;}"
            "QPushButton:disabled{color:#334155;border-color:#1e2130;}"
        )
        self.card_refresh_btn.clicked.connect(self._load_card)

        self.card_comments_btn = QPushButton("💬  Комментарии")
        self.card_comments_btn.setFixedHeight(32); self.card_comments_btn.setFixedWidth(180)
        self.card_comments_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;border-color:#3b82f6;}"
        )
        self.card_comments_btn.clicked.connect(self._open_comments_dialog)

        self.card_timeline_btn = QPushButton("🕓  Хронология")
        self.card_timeline_btn.setFixedHeight(32); self.card_timeline_btn.setFixedWidth(150)
        self.card_timeline_btn.setToolTip("Комментарии, кто открывал карточку и когда пропадала связь — одной лентой (Ctrl+K → «хронология»)")
        self.card_timeline_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;border-color:#3b82f6;}"
        )
        self.card_timeline_btn.clicked.connect(self._open_timeline_dialog)

        self.card_diag_btn = QPushButton("🩺  Диагностика")
        self.card_diag_btn.setFixedHeight(32); self.card_diag_btn.setFixedWidth(150)
        self.card_diag_btn.setToolTip("Пинг всех адресов магазина, порты роутера и готовый текст для заявки")
        self.card_diag_btn.setStyleSheet(self.card_timeline_btn.styleSheet())
        self.card_diag_btn.clicked.connect(self._open_diag_dialog)

        self.card_mail_btn = QPushButton("✉  Письмо")
        self.card_mail_btn.setFixedHeight(32); self.card_mail_btn.setFixedWidth(120)
        self.card_mail_btn.setToolTip("Готовое письмо по шаблону: данные магазина подставятся сами (Ctrl+K → «письмо»)")
        self.card_mail_btn.setStyleSheet(self.card_timeline_btn.styleSheet())
        self.card_mail_btn.clicked.connect(self._open_mail_dialog)

        hdr.addWidget(self.card_title_lbl); hdr.addStretch()
        hdr.addWidget(self.card_mail_btn)
        hdr.addWidget(self.card_diag_btn)
        hdr.addWidget(self.card_timeline_btn)
        hdr.addWidget(self.card_comments_btn); hdr.addWidget(self.card_refresh_btn)
        lay.addLayout(hdr)
        # Шапка подстраивается под ширину: не хватает места — кнопки показывают только значок
        # (подпись — во всплывающей подсказке), иначе кнопки наезжают друг на друга
        self._card_hdr_btns = [(b, b.text(), b.width()) for b in (
            self.card_mail_btn, self.card_diag_btn, self.card_timeline_btn, self.card_comments_btn, self.card_refresh_btn)]
        for b, _t, _w in self._card_hdr_btns:
            b.setProperty("_tip", b.toolTip())
        self._card_hdr_compact = None
        self._card_hdr_host = w
        # заголовок не задаёт минимальную ширину окна (иначе окно не ужимается и компактный режим не включается)
        self.card_title_lbl.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
        self.card_title_lbl.setMinimumWidth(120)      # своя ширина, пока есть место; сжимается только при нехватке
        w.installEventFilter(self)

        self.card_status_lbl = lbl("", "color:#64748b;font-size:12px;")
        lay.addWidget(self.card_status_lbl)

        # Контейнер: scroll + placeholder + спиннер — стек на одном месте
        self._card_stack = QStackedWidget()
        # QStackedWidget красит себе непрозрачный фон через палитру по
        # умолчанию — явно делаем прозрачным, иначе он перекрывает фоновое
        # изображение темы, даже если все дочерние виджеты сами прозрачны.
        self._card_stack.setStyleSheet("background:transparent;")

        # 0 — заглушка с подсказками (показывается пока нет данных)
        self._card_placeholder = CardPlaceholder()
        self._card_stack.addWidget(self._card_placeholder)

        # 1 — скролл с контентом карточки
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        # QScrollArea тоже красит непрозрачный фон и себе, и своему viewport —
        # оба нужно явно обнулить.
        scroll.setStyleSheet("background:transparent;")
        scroll.viewport().setStyleSheet("background:transparent;")
        self.card_inner = QWidget()
        self.card_inner.setStyleSheet("background:transparent;")
        self.card_body  = QVBoxLayout(self.card_inner)
        self.card_body.setContentsMargins(0, 0, 0, 0); self.card_body.setSpacing(8)
        self.card_body.addStretch()
        scroll.setWidget(self.card_inner)
        self._card_stack.addWidget(scroll)

        self._card_stack.setCurrentIndex(0)
        lay.addWidget(self._card_stack, 1)

        # Спиннер поверх стека (абсолютное позиционирование)
        self._card_spinner = CardSpinner(self._card_stack)
        return w

    def _load_card(self):
        num   = self.shop_input.text().strip()
        login = self.config.get("card_login", "").strip()
        pwd   = self.config.get("card_password", "").strip()
        if not num:
            self.card_status_lbl.setText("⚠️ Введи номер магазина"); return
        if not login or not pwd:
            self.card_status_lbl.setText("⚠️ Укажи логин и пароль портала в ⚙️ Настройки → Авторизация"); return
        self.card_refresh_btn.setEnabled(False)
        self.card_status_lbl.setText("")
        self.card_title_lbl.setText("🏪 КАРТОЧКА МАГАЗИНА " + num)
        self._set_comments_badge(0)
        self._card_clear()
        # Показываем спиннер поверх текущего экрана
        self._card_spinner.start("Загружаю карточку магазина %s…" % num)
        self.card_worker = ShopCardWorker(login, pwd, num)
        self.card_worker.progress.connect(
            lambda msg: self._card_spinner.start(msg)
        )
        self.card_worker.result.connect(self._on_card_result)
        self.card_worker.error.connect(lambda e: [
            self._card_spinner.stop(),
            self._card_stack.setCurrentIndex(0),
            self.card_status_lbl.setText("❌ " + e),
            self.card_refresh_btn.setEnabled(True),
        ])
        self.card_thread = ShopCardThread(self.card_worker)
        self.card_thread.start()

    def _card_clear(self):
        timer = getattr(self, "_card_time_timer", None)
        if timer is not None:
            timer.stop()
            self._card_time_timer = None
        pt = getattr(self, "_card_ping_timer", None)
        if pt is not None:
            pt.stop()
        self._card_ping_dots = {}
        self._card_ping_state = {}     # ip → подтверждённое состояние (для событий хронологии)
        self._card_ping_names = {}     # ip → подпись в карточке
        def _wipe(layout):
            # удаляем и вложенные раскладки с их виджетами — иначе их кнопки остаются
            # «призраками» на старых местах и копятся при каждой загрузке карточки
            while layout.count():
                it = layout.takeAt(0)
                if it.widget():
                    it.widget().hide()
                    it.widget().deleteLater()
                elif it.layout():
                    _wipe(it.layout())
                    it.layout().deleteLater()
        _wipe(self.card_body)

    def _on_card_result(self, d):
        self.card_refresh_btn.setEnabled(True)
        self.card_status_lbl.setText("✅ Загружено")
        self._card_spinner.stop()
        self._card_stack.setCurrentIndex(1)   # показать скролл с контентом
        self._card_clear()
        self._card_data = dict(d)            # для диагностики

        # Сохраняем IP карточки для использования в других вкладках
        self._card_int_ip = d.get("int_ip", "") or ""
        self._card_ext_ip = d.get("ext_ip", "") or ""

        accent = self.config.get("accent", "#3b82f6")

        def section(title):
            lw = lbl(title, "color:%s;font-size:11px;font-weight:700;letter-spacing:2px;" % accent)
            lw.setContentsMargins(0, 10, 0, 4)
            sep = QFrame(); sep.setFrameShape(QFrame.HLine)
            sep.setStyleSheet("background:%s;max-height:1px;border:none;margin-bottom:4px;" % accent)
            self.card_body.addWidget(lw)
            self.card_body.addWidget(sep)

        def row_item(icon, caption, value, copyable=True, mono=False):
            rw = QWidget(); rw.setStyleSheet("QWidget{background:transparent;border:none;}")
            rl = QHBoxLayout(rw); rl.setContentsMargins(4, 4, 4, 4); rl.setSpacing(12)
            ico_lbl = lbl(icon, "font-size:20px;background:transparent;border:none;")
            ico_lbl.setFixedWidth(28)
            inf = QVBoxLayout(); inf.setSpacing(2)
            inf.addWidget(lbl(caption,
                "color:#64748b;font-size:11px;font-weight:600;"
                "background:transparent;border:none;letter-spacing:1px;"))
            val_style = (
                "color:#f1f5f9;font-size:15px;font-weight:700;"
                "background:transparent;border:none;font-family:Consolas,monospace;"
                if mono else
                "color:#f1f5f9;font-size:15px;font-weight:700;"
                "background:transparent;border:none;"
            )
            inf.addWidget(lbl(value or "—", val_style))
            rl.addWidget(ico_lbl); rl.addLayout(inf); rl.addStretch()
            if copyable and value:
                cb = QPushButton("📋"); cb.setFixedSize(36, 36)
                cb.setStyleSheet(
                    "QPushButton{background:transparent;border:none;font-size:16px;}"
                    "QPushButton:hover{background:rgba(255,255,255,0.09);border-radius:6px;}"
                )
                cb.clicked.connect(lambda _, v=value, _b=cb: [QApplication.clipboard().setText(v), self._show_copied_toast(_b)])
                rl.addWidget(cb); rl.addSpacing(8)
            self.card_body.addWidget(rw)

        section("ОСНОВНАЯ ИНФОРМАЦИЯ")
        row_item("🏪", "НОМЕР МАГАЗИНА", d["shop_num"])
        city_addr = ", ".join(filter(None, [d["city"], d["address"]]))
        row_item("📍", "АДРЕС", city_addr if city_addr else "не найден")

        # ── Текущее время в магазине (по городу из адреса) ────────────
        shop_city = d.get("city", "") or ""
        _now, _offset, _matched = get_shop_time(shop_city)

        time_row = QWidget(); time_row.setStyleSheet("QWidget{background:transparent;border:none;}")
        time_rl = QHBoxLayout(time_row); time_rl.setContentsMargins(4, 4, 4, 4); time_rl.setSpacing(12)
        time_ico = lbl("🕐", "font-size:20px;background:transparent;border:none;")
        time_ico.setFixedWidth(28)
        time_inf = QVBoxLayout(); time_inf.setSpacing(2)
        time_inf.addWidget(lbl("ВРЕМЯ В МАГАЗИНЕ",
            "color:#64748b;font-size:11px;font-weight:600;"
            "background:transparent;border:none;letter-spacing:1px;"))
        self._card_time_lbl = lbl("", "color:#f1f5f9;font-size:15px;font-weight:700;"
                                       "background:transparent;border:none;")
        time_inf.addWidget(self._card_time_lbl)
        time_rl.addWidget(time_ico); time_rl.addLayout(time_inf); time_rl.addStretch()
        self.card_body.addWidget(time_row)

        def _update_card_time():
            now, offset, matched = get_shop_time(shop_city)
            sign = "+" if offset >= 0 else ""
            text = "%s  (UTC%s%d)" % (now.strftime("%H:%M"), sign, offset)
            self._card_time_lbl.setText(text)
            self._card_time_lbl.setToolTip(
                "" if matched else
                "Город не распознан — показано московское время (UTC+3)"
            )

        _update_card_time()
        self._card_time_timer = QTimer(self)
        self._card_time_timer.setInterval(30000)   # обновляем раз в 30 сек
        self._card_time_timer.timeout.connect(_update_card_time)
        self._card_time_timer.start()

        section("СЕТЬ")

        # ── Вспомогательная функция: строка IP с кружком статуса ──────
        def _ping_dot():
            """Кружок доступности: пока ждёт — «дышит» серым, потом зелёный/красный с волной."""
            dot = PulseDot(16)
            dot.setToolTip("Проверяю доступность…")
            return dot

        def _start_ping(ip, dot, size=16, caption=""):
            """Регистрирует кружок — его состояние обновляет общий таймер
            карточки (_card_ping_tick), пока карточка открыта."""
            if not ip:
                return
            self._card_ping_dots.setdefault(ip, []).append((dot, size))
            if caption:
                self._card_ping_names.setdefault(ip, caption)

        def row_item_ip(icon, caption, value, shop_num=""):
            """Строка IP с кружком доступности слева от значения."""
            rw = QWidget(); rw.setStyleSheet("QWidget{background:transparent;border:none;}")
            rl = QHBoxLayout(rw); rl.setContentsMargins(4, 4, 4, 4); rl.setSpacing(12)
            ico_lbl = lbl(icon, "font-size:20px;background:transparent;border:none;")
            ico_lbl.setFixedWidth(28)
            inf = QVBoxLayout(); inf.setSpacing(2)
            inf.addWidget(lbl(caption,
                "color:#64748b;font-size:11px;font-weight:600;"
                "background:transparent;border:none;letter-spacing:1px;"))
            val_row = QHBoxLayout(); val_row.setSpacing(6); val_row.setContentsMargins(0,0,0,0)
            dot = _ping_dot()
            val_lbl = lbl(value or "—",
                "color:#f1f5f9;font-size:15px;font-weight:700;"
                "background:transparent;border:none;font-family:Consolas,monospace;")
            val_row.addWidget(dot)
            val_row.addWidget(val_lbl)
            val_row.addStretch()
            inf.addLayout(val_row)
            rl.addWidget(ico_lbl); rl.addLayout(inf); rl.addStretch()
            if value and value != "не найден":
                cb = QPushButton("📋"); cb.setFixedSize(36, 36)
                cb.setStyleSheet(
                    "QPushButton{background:transparent;border:none;font-size:16px;}"
                    "QPushButton:hover{background:rgba(255,255,255,0.09);border-radius:6px;}"
                )
                cb.clicked.connect(lambda _, v=value, _b=cb: [QApplication.clipboard().setText(v), self._show_copied_toast(_b)])
                rl.addWidget(cb); rl.addSpacing(8)
            self.card_body.addWidget(rw)
            # Запускаем пинг если есть реальный IP
            raw_ip = value.split(":")[0] if value and value != "не найден" else ""
            if raw_ip:
                _start_ping(raw_ip, dot, caption=caption)

        row_item_ip("🏠", "ВНУТРЕННИЙ IP  (rt%s)" % d["shop_num"],
                    d["int_ip"] if d["int_ip"] else "не найден")
        row_item_ip("🌐", "ВНЕШНИЙ IP",
                    d["ext_ip"] if d["ext_ip"] else "не найден")
        net_btn = QPushButton("🌐  Сетевые реквизиты")
        net_btn.setFixedHeight(30)
        net_btn.setCursor(Qt.PointingHandCursor)
        net_btn.setToolTip("IP, маска, шлюз и DNS из shops_settings.xlsx (копия на шаре)")
        net_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #2d3748;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 14px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;border-color:%s;}" % accent)
        net_btn.clicked.connect(lambda _=False, sn=d["shop_num"]: self._open_net_settings(sn))
        nb_box = QWidget(); nb_box.setStyleSheet("background:transparent;")
        nb_row = QHBoxLayout(nb_box); nb_row.setContentsMargins(4, 2, 4, 4)
        nb_row.addWidget(net_btn); nb_row.addStretch()
        self.card_body.addWidget(nb_box)

        section("КОНТАКТЫ")
        if self.df is not None:
            found = [
                r for r in self.df
                if r.get("ID_STORE") == d["shop_num"]
                and r.get("DT_QUIT") == ""
                and any(role in r.get("NAME_DOLG", "").lower() for role in ALLOWED)
            ]
            if not found:
                self.card_body.addWidget(lbl(
                    "Директор / администратор не найдены",
                    "color:#64748b;font-size:13px;padding:4px 0;"
                ))
            else:
                for r in found:
                    dolg  = r["NAME_DOLG"]
                    icon2 = "👔" if "директор" in dolg.lower() else "🧑‍💼"
                    name  = "%s %s" % (r["FAMILY"], r["NAME"])
                    phone = r["MOB_TEL"] or "—"
                    rw = QWidget(); rw.setStyleSheet("QWidget{background:transparent;border:none;}")
                    rl = QHBoxLayout(rw); rl.setContentsMargins(4, 4, 4, 4); rl.setSpacing(12)
                    ic2 = lbl(icon2, "font-size:20px;background:transparent;border:none;")
                    ic2.setFixedWidth(28)
                    inf = QVBoxLayout(); inf.setSpacing(2)
                    inf.addWidget(lbl(dolg.upper(),
                        "color:#64748b;font-size:11px;font-weight:600;"
                        "background:transparent;border:none;letter-spacing:1px;"))
                    inf.addWidget(lbl(name,
                        "color:#f1f5f9;font-size:15px;font-weight:700;"
                        "background:transparent;border:none;"))
                    # Телефон — кликабельная кнопка-ссылка
                    phone_btn = QPushButton(phone)
                    phone_btn.setFlat(True)
                    phone_btn.setCursor(QCursor(Qt.PointingHandCursor))
                    phone_btn.setStyleSheet(
                        "QPushButton{background:transparent;border:none;"
                        "color:%s;font-size:14px;font-weight:600;"
                        "text-align:left;padding:0;}"
                        "QPushButton:hover{color:#ffffff;text-decoration:underline;}" % accent
                    )
                    if phone and phone != "—":
                        phone_btn.clicked.connect(lambda _, p=phone: self._call_microsip(p))
                    inf.addWidget(phone_btn)
                    rl.addWidget(ic2); rl.addLayout(inf); rl.addStretch()
                    if phone and phone != "—":
                        # Кнопка звонка
                        call_btn = QPushButton("📞"); call_btn.setFixedSize(51, 36)
                        call_btn.setToolTip("Позвонить через MicroSIP")
                        call_btn.setStyleSheet(
                            "QPushButton{background:transparent;border:none;font-size:16px;}"
                            "QPushButton:hover{background:rgba(34,197,94,0.16);border-radius:6px;}"
                        )
                        call_btn.clicked.connect(lambda _, p=phone: self._call_microsip(p))
                        rl.addWidget(call_btn)
                        # Кнопка копирования
                        cb = QPushButton("📋"); cb.setFixedSize(36, 36)
                        cb.setStyleSheet(
                            "QPushButton{background:transparent;border:none;font-size:16px;}"
                            "QPushButton:hover{background:rgba(255,255,255,0.09);border-radius:6px;}"
                        )
                        cb.clicked.connect(lambda _, p=phone, _b=cb: [QApplication.clipboard().setText(p), self._show_copied_toast(_b)])
                        rl.addWidget(cb); rl.addSpacing(8)
                    self.card_body.addWidget(rw)
        else:
            self.card_body.addWidget(lbl(
                "Файл сотрудников не загружен",
                "color:#64748b;font-size:13px;padding:4px 0;"
            ))

        # ── Директор подразделения (по PODR_IS магазина) ─────────────
        if self.df is not None:
            # Шаг 1: узнаём PODR_IS и REG_IS магазина из любой строки с этим ID_STORE
            shop_row = next((r for r in self.df
                             if r.get("ID_STORE") == d["shop_num"]
                             and r.get("PODR_IS", "").strip()), None)
            podr_is = shop_row.get("PODR_IS", "").strip() if shop_row else ""
            region  = shop_row.get("REG_IS", "").strip() if shop_row else ""

            if podr_is:
                # Шаг 2: ищем Директора подразделения по PODR_IS
                # (у него нет ID_STORE магазина — ищем по всей таблице)
                dir_pod = [
                    r for r in self.df
                    if r.get("PODR_IS", "").strip() == podr_is
                    and r.get("DT_QUIT") == ""
                    and r.get("NAME_DOLG", "").strip() == "Директор подразделения"
                ]
                if dir_pod:
                    section("ДИРЕКТОР ПОДРАЗДЕЛЕНИЯ")
                    if region:
                        row_item("🌍", "РЕГИОН", region)
                    row_item("🏢", "ПОДРАЗДЕЛЕНИЕ", podr_is)
                    for r in dir_pod[:1]:  # берём первого
                        name  = "%s %s" % (r["FAMILY"], r["NAME"])
                        phone = r["MOB_TEL"] or "—"
                        rw = QWidget(); rw.setStyleSheet("QWidget{background:transparent;border:none;}")
                        rl = QHBoxLayout(rw); rl.setContentsMargins(4, 4, 4, 4); rl.setSpacing(12)
                        ic2 = lbl("🏢", "font-size:20px;background:transparent;border:none;")
                        ic2.setFixedWidth(28)
                        inf = QVBoxLayout(); inf.setSpacing(2)
                        inf.addWidget(lbl("ДИРЕКТОР ПОДРАЗДЕЛЕНИЯ",
                            "color:#64748b;font-size:11px;font-weight:600;"
                            "background:transparent;border:none;letter-spacing:1px;"))
                        inf.addWidget(lbl(name,
                            "color:#f1f5f9;font-size:15px;font-weight:700;"
                            "background:transparent;border:none;"))
                        phone_btn = QPushButton(phone)
                        phone_btn.setFlat(True)
                        phone_btn.setCursor(QCursor(Qt.PointingHandCursor))
                        phone_btn.setStyleSheet(
                            "QPushButton{background:transparent;border:none;"
                            "color:%s;font-size:14px;font-weight:600;"
                            "text-align:left;padding:0;}"
                            "QPushButton:hover{color:#ffffff;text-decoration:underline;}" % accent
                        )
                        if phone and phone != "—":
                            phone_btn.clicked.connect(lambda _, p=phone: self._call_microsip(p))
                        inf.addWidget(phone_btn)
                        rl.addWidget(ic2); rl.addLayout(inf); rl.addStretch()
                        if phone and phone != "—":
                            call_btn = QPushButton("📞"); call_btn.setFixedSize(51, 36)
                            call_btn.setToolTip("Позвонить через MicroSIP")
                            call_btn.setStyleSheet(
                                "QPushButton{background:transparent;border:none;font-size:16px;}"
                                "QPushButton:hover{background:rgba(34,197,94,0.16);border-radius:6px;}"
                            )
                            call_btn.clicked.connect(lambda _, p=phone: self._call_microsip(p))
                            rl.addWidget(call_btn)
                            cb = QPushButton("📋"); cb.setFixedSize(36, 36)
                            cb.setStyleSheet(
                                "QPushButton{background:transparent;border:none;font-size:16px;}"
                                "QPushButton:hover{background:rgba(255,255,255,0.09);border-radius:6px;}"
                            )
                            cb.clicked.connect(lambda _, p=phone, _b=cb: [QApplication.clipboard().setText(p), self._show_copied_toast(_b)])
                            rl.addWidget(cb); rl.addSpacing(8)
                        self.card_body.addWidget(rw)

                        email = r.get("EMAIL", "").strip()
                        if email:
                            row_item("✉️", "ПОЧТА ДП", email)

        section("КАССЫ / ККМ / ТЕРМИНАЛЫ")
        if d["devices"]:
            hdr_w = QWidget(); hdr_w.setStyleSheet("background:transparent;")
            hdr_l = QHBoxLayout(hdr_w)
            hdr_l.setContentsMargins(40, 0, 38, 0); hdr_l.setSpacing(0)
            for cap, stretch in [("КАССА", 2), ("IP ТЕРМИНАЛА", 3), ("IP ККМ", 3)]:
                hdr_l.addWidget(
                    lbl(cap, "color:#64748b;font-size:10px;font-weight:700;letter-spacing:1px;"),
                    stretch
                )
            self.card_body.addWidget(hdr_w)
            for dev in d["devices"]:
                dw = QWidget(); dw.setStyleSheet("QWidget{background:transparent;border:none;}")
                dl = QHBoxLayout(dw); dl.setContentsMargins(4, 2, 4, 2); dl.setSpacing(0)
                dl.addWidget(lbl("🖥️", "font-size:18px;background:transparent;border:none;"))
                dl.addWidget(lbl(dev["kassa"],
                    "color:#f1f5f9;font-size:14px;font-weight:700;"
                    "background:transparent;border:none;"), 2)
                for val, stretch, is_kkm in [
                    (dev["terminal_ip"], 3, False),
                    (dev["kkm_ip"],      3, True),
                ]:
                    cw = QWidget(); cw.setStyleSheet("background:transparent;border:none;")
                    cl = QHBoxLayout(cw); cl.setContentsMargins(0, 0, 0, 0); cl.setSpacing(4)
                    raw_ip = val.split(":")[0] if val else ""
                    ip_lbl = lbl(val or "—",
                        "color:%s;font-size:14px;font-weight:600;"
                        "background:transparent;border:none;"
                        "font-family:Consolas,monospace;" % (accent if val else "#475569"))
                    if raw_ip:
                        ip_lbl.setCursor(QCursor(Qt.PointingHandCursor))
                        if is_kkm:
                            ip_lbl.setToolTip("Click — открыть ТестДрайвер Атол\nCtrl+Click — пинговать")
                        else:
                            ip_lbl.setToolTip("Ctrl+Click — пинговать %s" % raw_ip)

                        def _make_click(ip, kkm, kassa_name):
                            import re as _re2
                            m = _re2.search(r'\d+', kassa_name)
                            num = m.group(0) if m else ""
                            label = ("ККМ" if kkm else "БТ") + num

                            def _click(event, _ip=ip, _kkm=kkm, _lbl=label):
                                if event.button() != Qt.LeftButton:
                                    return
                                if int(event.modifiers()) & int(Qt.ControlModifier):
                                    self._open_device_ping(_ip, _lbl)
                                elif _kkm:
                                    self._open_atol_testdriver(_ip)
                            return _click

                        ip_lbl.mousePressEvent = _make_click(raw_ip, is_kkm, dev["kassa"])

                    # Кружок статуса
                    dev_dot = lbl("●",
                        "font-size:14px;color:#475569;background:transparent;border:none;")
                    dev_dot.setFixedWidth(16)
                    dev_dot.setToolTip("Проверяю…")
                    cl.addWidget(dev_dot)
                    cl.addWidget(ip_lbl)
                    if val:
                        cb = QPushButton("⎘"); cb.setFixedSize(22, 22)
                        cb.setToolTip("Копировать " + val)
                        cb.setStyleSheet(
                            "QPushButton{background:#2d3748;border:1px solid #475569;"
                            "border-radius:4px;color:#94a3b8;font-size:13px;padding:0;}"
                            "QPushButton:hover{background:#3b82f6;border-color:#3b82f6;color:#fff;}"
                        )
                        cb.clicked.connect(lambda _, v=val: QApplication.clipboard().setText(v))
                        cl.addWidget(cb)
                    cl.addStretch()
                    dl.addWidget(cw, stretch)
                    if raw_ip:
                        _start_ping(raw_ip, dev_dot, 14,
                                    "%s — %s" % (dev["kassa"], "ККМ" if is_kkm else "терминал"))
                self.card_body.addWidget(dw)

            hint = lbl(
                "💡 Click по IP ККМ — открыть ТестДрайвер Атол  |  Ctrl+Click — пинг",
                "color:#334155;font-size:11px;padding:4px 0;"
            )
            self.card_body.addWidget(hint)

        self._card_current_shop = d["shop_num"]
        self._timeline_log_view(d["shop_num"])
        self._achv_track("cards_opened")
        self._check_comments_badge(d["shop_num"])
        self._card_ping_restart()
        self._sd_card_section(d["shop_num"])



# -*- coding: utf-8 -*-
# MAoS · модуль «mw_sd» — главное окно: SD — значок, уведомления, настройки.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwSd:
    """Часть MainWindow (SD — значок, уведомления, настройки). Методы работают как методы главного окна."""


    # ═════════════════════════════════════════════════════════════════
    #  SD (Naumen): мои заявки, заявки магазина в карточке, настройки
    # ═════════════════════════════════════════════════════════════════
    def _sd_ext_update(self):
        """Кладёт новую версию расширения в его папку; расширение перезагрузится само.
        Если через 3 минуты в браузере всё ещё старая сборка — подсказать нажать «Обновить»."""
        if not sd_ext_autoupdate(self.config):
            QTimer.singleShot(90 * 1000, self._sd_ext_verify)      # и проверить, что работает актуальная
            return
        QTimer.singleShot(3 * 60 * 1000, self._sd_ext_verify)

    def _sd_ext_verify(self):
        br = sd_bridge()
        cur = globals().get("SD_EXT_BUILD", "")
        if br.ext_build and br.ext_build != cur and not br.alive():
            # было на связи со старой сборкой, а после обновления замолчало — Chrome мог его выключить
            tray = getattr(self, "_tray_icon", None)
            if tray is not None:
                tray.showMessage("Расширение MAoS не отвечает",
                                 "После обновления расширение не перезапустилось. Открой chrome://extensions, "
                                 "включи «MAoS — мост к SD и шаблоны» и нажми «Обновить» (↻).",
                                 QSystemTrayIcon.Warning, 12000)
            return
        if not br.ext_outdated():
            return
        logging.info("расширение: в браузере сборка %s, в папке %s — прошу нажать «Обновить»",
                     br.ext_build, globals().get("SD_EXT_BUILD"))
        tray = getattr(self, "_tray_icon", None)
        if tray is not None:
            tray.showMessage("Расширение MAoS обновлено",
                             "Новая версия уже в папке расширения. Если шаблоны работают по-старому — "
                             "chrome://extensions → «Обновить» (↻) на «MAoS — мост к SD и шаблоны».",
                             QSystemTrayIcon.Information, 10000)

    def _sd_start(self):
        """Включает/выключает фоновый опрос «моих заявок» по настройке."""
        on = bool(self.config.get("sd_on", False))
        btn = getattr(self, "_sd_btn", None)
        if btn is not None:
            btn.setVisible(on)
        if self.config.get("sd_bridge", True):
            # мост нужен и без заявок SD: через него расширение берёт отбивки и тему MAoS
            sd_bridge().start()                   # ждём расширение браузера на 127.0.0.1
        if not getattr(self, "_sd_ext_checked", False):
            self._sd_ext_checked = True
            QTimer.singleShot(3000, self._sd_ext_update)   # новая версия расширения — в его папку
        w = getattr(self, "_sd_poll", None)
        if w is not None and (not on or not self.config.get("sd_me")):
            w.stop()
            self._sd_poll = w = None
        if not on:
            return
        if not self.config.get("sd_me"):
            if btn is not None:
                btn.setText("🎫 ?")
                btn.setToolTip("SD: не знаю, кто ты — ⚙️ Настройки → 🎫 SD → «Найти себя»")
            return
        if w is None:
            w = self._sd_poll = SdPollWorker(self.config)
            w.tickets.connect(self._sd_on_tickets, Qt.QueuedConnection)
            w.resolved_today.connect(self._sd_on_resolved, Qt.QueuedConnection)
            w.new_ticket.connect(self._sd_on_new, Qt.QueuedConnection)
            w.closed_ticket.connect(self._sd_on_closed, Qt.QueuedConnection)
            w.failed.connect(self._sd_on_fail, Qt.QueuedConnection)
            w.busy.connect(self._sd_on_busy, Qt.QueuedConnection)
            w.start()
        else:
            w.poke()

    def _sd_on_resolved(self, lst):
        self._sd_done_list = list(lst)
        self._sd_done_today = len(lst)
        self._sd_update_badge()
        dlg = getattr(self, "_sd_dlg", None)
        if dlg is not None and dlg.isVisible() and dlg.mode == "done":
            dlg.fill(getattr(self, "_sd_my", None))

    def _sd_visible(self, lst):
        """Заявки без скрытых статусов (фильтр «Мои заявки» — он же для значка)."""
        # пока в «Мои заявки» включена «Эскалация», фильтр статусов временный — значок считает по обычному
        cfg = self.config
        hide = set((cfg["sd_esc_prev_hide"] if "sd_esc_prev_hide" in cfg else cfg.get("sd_hide_states")) or [])
        return [t for t in (lst or []) if t.get("state") not in hide]

    def _sd_update_badge(self):
        btn = getattr(self, "_sd_btn", None)
        lst = getattr(self, "_sd_my", None)
        if btn is None or lst is None:
            return
        vis = self._sd_visible(lst)
        n = len(vis)
        late = sum(1 for t in vis if self._sd_overdue(t))
        esc = sum(1 for t in lst if sd_escalation(t, self.config)[0])
        done = getattr(self, "_sd_done_today", None)
        btn.setText("🎫 %d" % n)
        btn.setStyleSheet(self._sd_btn_ss(late))
        btn.setToolTip("Мои открытые заявки в SD: %d%s%s%s%s\nОбновлено %s" % (
            n, ("  (+%d скрыто фильтром)" % (len(lst) - n)) if len(lst) != n else "",
            ("\nПросрочено: %d" % late) if late else "",
            ("\n🔺 Требуется эскалация: %d" % esc) if esc else "",
            ("\nЗакрыто сегодня: %d" % done) if done is not None else "", time.strftime("%H:%M")) +
            ("\nДанные: через браузер (расширение)" if (_SD_CLIENT[0] and _SD_CLIENT[0].how == "через браузер")
             else ""))

    def _sd_esc_notify(self, lst):
        """Раз в день на заявку — уведомление «требуется эскалация»."""
        cfg = self.config
        if not cfg.get("sd_esc_notify", True):
            return
        day = datetime.now().strftime("%Y-%m-%d")
        seen = cfg.get("sd_esc_notified") or {}
        fresh = [t for t in lst if sd_escalation(t, cfg)[0] and seen.get(t.get("UUID")) != day]
        if not fresh:
            return
        for t in fresh:
            seen[t.get("UUID")] = day
        cfg["sd_esc_notified"] = {u: d for u, d in seen.items() if d == day}
        save_config(cfg)
        if len(fresh) == 1:
            t = fresh[0]
            self._sd_notify("🔺 Требуется эскалация: №%s" % t.get("number", "?"),
                            "%s — %d дн. без твоего комментария" % (sd_text_line(t, 80), sd_escalation(t, cfg)[1]))
        else:
            self._sd_notify("🔺 Требуется эскалация: %d заявок" % len(fresh),
                            ", ".join("№%s" % t.get("number", "?") for t in fresh[:6]))

    def _sd_on_tickets(self, lst):
        self._sd_my = list(lst)
        self._sd_my_err = ""
        try:
            self._sd_esc_notify(lst)
        except Exception as e:
            logging.warning("sd esc notify: %s", e)
        btn = getattr(self, "_sd_btn", None)
        if btn is None:
            return
        self._sd_update_badge()
        dlg = getattr(self, "_sd_dlg", None)
        if dlg is not None and dlg.isVisible():
            dlg.fill(self._sd_my)

    def _sd_on_busy(self, msg):
        """Уступаем SD браузеру: показываем последние данные, значок — на паузе."""
        self._sd_my_err = ""
        btn = getattr(self, "_sd_btn", None)
        if btn is not None:
            n = len(self._sd_visible(getattr(self, "_sd_my", None) or []))
            btn.setText("🎫 %s ⏸" % (n if getattr(self, "_sd_my", None) is not None else ""))
            btn.setToolTip("⏸ " + msg)
        dlg = getattr(self, "_sd_dlg", None)
        if dlg is not None and dlg.isVisible():
            dlg.status.setText("⏸ " + msg)

    def _sd_call_overlay(self, shop, demo=False):
        """Звонок магазина → оверлей с последними заявками магазина."""
        cfg = self.config
        if not demo and not (cfg.get("sd_on", False) and cfg.get("sd_ov_on", True)):
            return
        shop = str(shop or "").strip()
        if not shop.isdigit():
            return
        ov = SdCallOverlay.get(self)
        ov.show_loading(shop)
        wk = SdCallWorker(cfg, lambda c, _s=shop: c.shop_tickets(_s, 10))
        wk.done.connect(lambda res, err, _s=shop: ov.show_result(_s, res, err), Qt.QueuedConnection)
        self._sd_ov_worker = wk
        wk.start()

    def _sd_force_refresh(self):
        sd_client(self.config).force()
        w = getattr(self, "_sd_poll", None)
        if w is not None:
            w.poke()
        else:
            self._sd_start()

    def _sd_on_fail(self, msg):
        self._sd_my_err = msg
        btn = getattr(self, "_sd_btn", None)
        if btn is not None:
            btn.setText("🎫 !")
            btn.setToolTip("SD: %s" % msg)
        dlg = getattr(self, "_sd_dlg", None)
        if dlg is not None and dlg.isVisible():
            dlg.status.setText("❌ " + msg)

    @staticmethod
    def _sd_overdue(t):
        d = sd_parse_dt(t.get("deadLineTime"))
        return d is not None and d < datetime.now()

    @staticmethod
    def _sd_btn_ss(late=False):
        return ("QPushButton{background:%s;border:none;border-radius:6px;color:%s;font-size:12px;"
                "font-weight:700;padding:0 10px;}QPushButton:hover{background:#1d4ed8;color:#fff;}"
                % (("#7f1d1d", "#fecaca") if late else ("#1e3a5f", "#93c5fd")))

    def _sd_notify(self, title, text):
        try:
            if hasattr(self, "_tray_icon") and self._tray_icon:
                self._tray_icon.showMessage(title, text, QSystemTrayIcon.Information, 6000)
        except Exception:
            pass

    def _sd_on_new(self, t):
        shop = sd_shop_of(t)
        if sd_is_urgent(t, self.config):
            SdUrgentPopup.pop(self, t)
            _pet_notify_work("sd_urgent")
        elif self.config.get("sd_notify_new", True):
            self._sd_notify("🎫 Новая заявка №%s" % t.get("number", "?"),
                            "%s%s" % (("Магазин %s — " % shop) if shop else "",
                                      sd_text_line(t, 120)))
        self._achv_track("sd_new")

    def _sd_on_closed(self, t):
        day = datetime.now().date().isoformat()
        st = self.config.setdefault("sd_closed_days", {})
        st[day] = st.get(day, 0) + 1
        for k in sorted(st)[:-60]:                    # храним два месяца
            st.pop(k, None)
        save_config(self.config)
        if self.config.get("sd_notify_closed", True):
            self._sd_notify("✅ Заявка №%s: %s" % (t.get("number", "?"), sd_state_title(t.get("state"))),
                            "Сегодня закрыто: %d" % st[day])
        self._achv_track("sd_closed")

    def _sd_closed_stats(self):
        st = self.config.get("sd_closed_days", {}) or {}
        today = datetime.now().date()
        week = sum(v for k, v in st.items() if k >= (today - timedelta(days=6)).isoformat())
        live = getattr(self, "_sd_done_today", None)        # из SD: перешли в «выполнен» сегодня
        return (live if live is not None else st.get(today.isoformat(), 0)), week

    def _sd_open_my(self):
        if not self.config.get("sd_me"):
            self._settings_panel.show_below(self.settings_btn)
            self._settings_panel.open_tab("SD")
            return
        dlg = getattr(self, "_sd_dlg", None)
        if dlg is None:
            dlg = self._sd_dlg = SdMyDialog(self)
        dlg.fill(getattr(self, "_sd_my", None))
        if getattr(self, "_sd_my_err", ""):
            dlg.status.setText("❌ " + self._sd_my_err)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _sd_open_shop(self, shop):
        if not shop:
            return
        self.shop_input.setText(str(shop))
        try:
            self._tab_by_label("Карточка")
        except Exception:
            pass
        self._load_card()

    # ── Заявки магазина в карточке ────────────────────────────────────
    def _sd_card_section(self, shop):
        if not self.config.get("sd_on", False):
            return
        accent = self.config.get("accent", "#3b82f6")
        box = QWidget()
        box.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        box.setStyleSheet("QWidget{background:transparent;border:none;}")
        bl = QVBoxLayout(box); bl.setContentsMargins(0, 10, 0, 4); bl.setSpacing(4)
        head = QHBoxLayout()
        head.addWidget(lbl("ЗАЯВКИ SD", "color:%s;font-size:11px;font-weight:700;letter-spacing:2px;" % accent))
        head.addStretch()
        allb = QPushButton("🌐 Все в SD")
        allb.setVisible(False)
        allb.setStyleSheet("QPushButton{background:transparent;border:none;color:#93c5fd;font-size:11px;}"
                           "QPushButton:hover{color:#fff;}")
        head.addWidget(allb)
        bl.addLayout(head)
        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("background:%s;max-height:1px;border:none;margin-bottom:4px;" % accent)
        bl.addWidget(sep)
        status = lbl("⏳ Загружаю заявки магазина из SD…", "color:#64748b;font-size:12px;")
        bl.addWidget(status)
        rows = QVBoxLayout(); rows.setSpacing(2)
        bl.addLayout(rows)
        self.card_body.addWidget(box)

        def done(res, err, _shop=shop):
            if getattr(self, "_card_current_shop", None) != _shop:
                return
            try:
                status.isVisible()
            except RuntimeError:
                return                                   # карточку уже перерисовали
            if err:
                if "в браузере" in err:
                    status.setText("⏸ SD открыт у тебя в браузере — заявки магазина не гружу, чтобы не выбить сессию.")
                    allb.setText("⬇ Загрузить всё равно")
                    allb.setVisible(True)
                    allb.clicked.connect(lambda: (sd_client(self.config).force(), box.hide(),
                                                  self._sd_card_section(_shop)))
                else:
                    status.setText("❌ SD: %s" % err)
                return
            acc, ts = res
            if acc is None:
                status.setText("В SD не нашёл учётку магазина %s" % _shop)
                return
            allb.setVisible(True)
            allb.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(sd_ticket_url(acc["UUID"]))))
            opened = acc.get("openCalls")
            status.setText("Открытых заявок: %s · последние %d из %d" % (
                opened if opened is not None else "?", len(ts), len(acc.get("serviceCalls") or [])))
            for t in ts:
                rows.addWidget(self._sd_ticket_row(t, show_shop=False))
        wk = SdCallWorker(self.config, lambda c, _s=shop: c.shop_tickets(_s))
        wk.done.connect(done, Qt.QueuedConnection)
        self._sd_card_worker = wk
        wk.start()

    def _sd_ticket_row(self, t, show_shop=True):
        """Строка заявки: номер, статус цветом, магазин, текст. Клик — открыть в SD."""
        st = t.get("state")
        done = st in SD_DONE_STATES
        w = QPushButton()
        w.setCursor(QCursor(Qt.PointingHandCursor))
        w.setStyleSheet("QPushButton{background:rgba(255,255,255,0.03);border:none;border-radius:6px;"
                        "text-align:left;padding:0;}QPushButton:hover{background:rgba(59,130,246,0.18);}")
        hl = QHBoxLayout(w); hl.setContentsMargins(8, 5, 8, 5); hl.setSpacing(10)
        num = lbl("№%s" % t.get("number", "?"),
                  "color:%s;font-size:13px;font-weight:700;font-family:Consolas,monospace;background:transparent;"
                  % ("#64748b" if done else "#f1f5f9"))
        num.setFixedWidth(84)
        hl.addWidget(num)
        chip = lbl(sd_state_title(st), "color:%s;background:%s;border-radius:4px;padding:1px 6px;font-size:11px;"
                   % (sd_state_fg(st), sd_state_color(st)))
        chip.setFixedWidth(190)
        chip.setToolTip(sd_state_title(st))
        hl.addWidget(chip)
        if show_shop:
            shop = sd_shop_of(t)
            sl = lbl(shop or "—", "color:#93c5fd;font-size:12px;font-weight:700;background:transparent;")
            sl.setFixedWidth(54)
            hl.addWidget(sl)
        txt = sd_text_line(t, 160)
        tl = lbl(txt, "color:%s;font-size:12px;background:transparent;" % ("#64748b" if done else "#cbd5e1"))
        tl.setToolTip("\n\n".join(x for x in sd_texts(t) if x)[:1500])
        tl.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)   # длинный текст не сдвигает колонки
        hl.addWidget(tl, 1)
        resp = sd_responsible(t, short=True)
        rl = lbl(("👤 " + resp) if resp else "👤 —", "color:%s;font-size:11px;background:transparent;"
                 % ("#64748b" if done else "#a5b4fc"))
        rl.setFixedWidth(130)
        rl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        rl.setToolTip("Ответственный: %s" % (sd_responsible(t) or "не назначен"))
        hl.addWidget(rl)
        late = not done and self._sd_overdue(t)
        dl = lbl(("⏰ срок " + sd_dt_short(t.get("deadLineTime"))) if late else sd_dt_short(t.get("registrationDate")),
                 "color:%s;font-size:11px;background:transparent;" % ("#f87171" if late else "#64748b"))
        dl.setFixedWidth(128)
        dl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if t.get("deadLineTime"):
            dl.setToolTip("Зарегистрирована: %s\nСрок: %s" % (sd_dt_short(t.get("registrationDate")),
                                                             sd_dt_short(t.get("deadLineTime"))))
        hl.addWidget(dl)
        for c in (num, chip, tl, rl, dl):
            c.setAttribute(Qt.WA_TransparentForMouseEvents)
        w.setFixedHeight(34)
        w.clicked.connect(lambda _, u=t.get("UUID"): QDesktopServices.openUrl(QUrl(sd_ticket_url(u))))
        return w

    # ── Раздел настроек «🎫 SD» ───────────────────────────────────────
    def _sd_build_settings(self):
        cfg = self.config
        page = QWidget()
        page.setStyleSheet("background:transparent;")
        v = QVBoxLayout(page); v.setContentsMargins(4, 4, 4, 4); v.setSpacing(8)
        title = lbl("🎫 Заявки Naumen SD", "font-size:15px;font-weight:700;")
        v.addWidget(title)
        hint = lbl("MAoS входит в SD под твоей учёткой Windows (как браузер) и только читает: "
                   "твои открытые заявки — значок 🎫 в шапке, заявки магазина — внизу карточки. "
                   "Уведомит о новых и закрытых заявках.", "color:#94a3b8;font-size:12px;")
        hint.setWordWrap(True)
        v.addWidget(hint)
        on = QCheckBox("Включить заявки из SD")
        on.setChecked(bool(cfg.get("sd_on", False)))
        v.addWidget(on)
        g = QGridLayout(); g.setHorizontalSpacing(8); g.setVerticalSpacing(6)
        g.addWidget(lbl("Кто я в SD:", "color:#94a3b8;"), 0, 0)
        name = QLineEdit(cfg.get("sd_name", ""))
        name.setPlaceholderText("Фамилия Имя — как в SD")
        g.addWidget(name, 0, 1)
        findb = QPushButton("🔎 Найти себя")
        g.addWidget(findb, 0, 2)
        me_lbl = lbl(("✅ " + cfg.get("sd_me_title", "")) if cfg.get("sd_me") else "ещё не найден",
                     "color:#94a3b8;font-size:12px;")
        g.addWidget(me_lbl, 1, 1, 1, 2)
        g.addWidget(lbl("Проверять каждые:", "color:#94a3b8;"), 2, 0)
        poll = QComboBox()
        for m in (1, 2, 5, 10):
            poll.addItem("%d мин" % m, m)
        poll.setCurrentIndex(max(0, poll.findData(int(cfg.get("sd_poll_min", 2) or 2))))
        poll.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        g.addWidget(poll, 2, 1)
        v.addLayout(g)
        nn = QCheckBox("Уведомлять о новых заявках на мне")
        nn.setChecked(bool(cfg.get("sd_notify_new", True)))
        nc = QCheckBox("Уведомлять о закрытых")
        nc.setChecked(bool(cfg.get("sd_notify_closed", True)))
        v.addWidget(nn); v.addWidget(nc)
        uo = QCheckBox("🚨 Срочные — всплывашка поверх всех окон")
        uo.setToolTip("Висит, пока не нажмёшь, со звуком. Только для новых заявок на тебе.")
        uo.setChecked(bool(cfg.get("sd_urgent_on", True)))
        v.addWidget(uo)
        v.addWidget(lbl("Срочные приоритеты:", "color:#94a3b8;font-size:12px;"))
        urow = QHBoxLayout()
        loadp = QPushButton("⬇ Загрузить из SD")
        urow.addWidget(loadp)
        demo = QPushButton("👁 Пример")
        urow.addWidget(demo)
        v.addLayout(urow)
        pbox = QWidget()
        pgrid = QGridLayout(pbox); pgrid.setContentsMargins(12, 0, 0, 0); pgrid.setVerticalSpacing(2)
        v.addWidget(pbox)
        pcb = {}

        def fill_prios():
            while pgrid.count():
                it = pgrid.takeAt(0)
                if it.widget():
                    it.widget().deleteLater()
            pcb.clear()
            # только основная шкала «0 (срочный)» … «4 (очень низкий)»; сроки-приоритеты вроде
            # «Обслуживание магазина (7 дней)» срочность не означают — их не показываем
            pr = [x for x in (cfg.get("sd_priorities") or []) if sd_main_priority(x[1])]
            if not pr:
                pgrid.addWidget(lbl("список ещё не загружен — нажми «Загрузить из SD»",
                                    "color:#64748b;font-size:12px;"), 0, 0)
                return
            chosen = set(cfg.get("sd_urgent_codes") or []) & {c for c, _t in pr}
            if chosen != set(cfg.get("sd_urgent_codes") or []):     # убираем отметки со скрытых приоритетов
                cfg["sd_urgent_codes"] = sorted(chosen)
                save_config(cfg)
            cb_fm = QFontMetrics(pbox.font())
            for i, (code, ttl) in enumerate(pr):
                cb = QCheckBox(cb_fm.elidedText(ttl, Qt.ElideRight, 280))
                cb.setToolTip("%s\nкод в SD: %s" % (ttl, code))
                cb.setChecked(code in chosen)
                cb.toggled.connect(lambda *_: save_urgent())
                pcb[code] = cb
                pgrid.addWidget(cb, i, 0)          # в один столбец: названия приоритетов бывают длинными

        def save_urgent():
            cfg["sd_urgent_on"] = uo.isChecked()
            cfg["sd_urgent_codes"] = [c for c, cb in pcb.items() if cb.isChecked()]
            save_config(cfg)
        uo.toggled.connect(lambda *_: save_urgent())
        fill_prios()

        def load_prios():
            loadp.setEnabled(False)
            loadp.setText("⏳ гружу…")

            def done(res, err):
                loadp.setEnabled(True)
                loadp.setText("⬇ Загрузить из SD")
                if err:
                    log.setPlainText("❌ приоритеты: " + err)
                    return
                first = not cfg.get("sd_priorities")
                cfg["sd_priorities"] = [list(x) for x in res]
                if first and not cfg.get("sd_urgent_codes"):
                    cfg["sd_urgent_codes"] = [c for c, ttl in res
                                              if sd_main_priority(ttl) and any(w in ttl.lower() for w in SD_URGENT_WORDS)]
                save_config(cfg)
                fill_prios()
                log.setPlainText("✅ приоритетов: %d — отметь, какие срочные" % sum(1 for x in res if sd_main_priority(x[1])))
            wk = SdCallWorker(cfg, lambda c: c.priorities())
            wk.done.connect(done, Qt.QueuedConnection)
            self._sd_prio_worker = wk
            wk.start()
        loadp.clicked.connect(load_prios)
        demo.clicked.connect(lambda: SdUrgentPopup.pop(self, {
            "UUID": "serviceCall$0", "number": "0000000", "clientEmployee": {"title": "11030"},
            "priority": {"title": "Пример приоритета", "code": "demo"},
            "deadLineTime": datetime.now().strftime("%Y.%m.%d %H:%M:%S"),
            "description": "Так будет выглядеть срочная заявка: висит поверх всех окон, пока не нажмёшь."}))
        yrow = QHBoxLayout()
        yb = QCheckBox("Не выбивать сессию браузера на")
        yb.setToolTip("SD пускает одну сессию на учётку. Если MAoS видит, что ты зашёл в SD в браузере\n"
                      "(или вкладка SD на виду), он не входит заново это время, а показывает последние данные.")
        yb.setChecked(bool(cfg.get("sd_yield", True)))
        ym = QComboBox()
        for mnt in (10, 20, 30, 60, 120):
            ym.addItem("%d мин" % mnt, mnt)
        ym.setCurrentIndex(max(0, ym.findData(int(cfg.get("sd_yield_min", 20)))))
        ym.setMinimumWidth(96)
        yrow.addWidget(yb); yrow.addWidget(ym); yrow.addStretch()
        v.addLayout(yrow)

        def save_yield(*_):
            cfg["sd_yield"] = yb.isChecked()
            cfg["sd_yield_min"] = ym.currentData()
            save_config(cfg)
            sd_client(cfg)
        yb.toggled.connect(save_yield)
        ym.currentIndexChanged.connect(save_yield)
        v.addWidget(lbl("🧩 Через браузер — без второго входа", "font-size:13px;font-weight:700;padding-top:6px;"))
        v.addWidget(lbl("Расширение для Chrome / Edge / Яндекс.Браузера: MAoS берёт данные через твою открытую "
                        "сессию SD и сам в SD не входит — ничего не вылетает.", "color:#94a3b8;font-size:12px;",
                        wrap=True))
        brc = QCheckBox("Брать данные через расширение")
        brc.setToolTip("Когда расширение подключено и вкладка SD открыта — MAoS не входит в SD сам")
        brc.setChecked(bool(cfg.get("sd_bridge", True)))
        v.addWidget(brc)
        br_st = lbl("", "color:#cbd5e1;font-size:12px;", wrap=True)
        v.addWidget(br_st)
        brow = QHBoxLayout()
        br_save = QPushButton("📦 Сохранить расширение…")
        brow.addWidget(br_save); brow.addStretch()
        v.addLayout(brow)
        br_help = lbl("Установка (один раз):<br>1. Открой <b>chrome://extensions</b> (в Edge — <b>edge://extensions</b>, "
                      "в Яндексе — <b>browser://extensions</b>).<br>2. Включи <b>«Режим разработчика»</b>.<br>"
                      "3. <b>«Загрузить распакованное»</b> → выбери сохранённую папку.<br>"
                      "4. Открой SD во вкладке — статус выше станет 🟢.",
                      "color:#94a3b8;font-size:12px;", wrap=True)
        br_help.setTextFormat(Qt.RichText)
        v.addWidget(br_help)

        def br_refresh():
            if not cfg.get("sd_bridge", True):
                br_st.setText("⚪ выключено — MAoS входит в SD сам")
            elif not cfg.get("sd_on", False):
                br_st.setText("⚪ включи заявки из SD")
            else:
                br_st.setText(sd_bridge().describe())
        br_timer = QTimer(page)
        br_timer.timeout.connect(lambda: br_refresh() if page.isVisible() else None)
        br_timer.start(2000)
        br_refresh()

        def br_toggle(val):
            cfg["sd_bridge"] = val
            save_config(cfg)
            sd_client(cfg)
            self._sd_start()
            br_refresh()
        brc.toggled.connect(br_toggle)

        def br_do_save():
            base = os.path.join(os.path.expanduser("~"), "Documents")
            folder = QFileDialog.getExistingDirectory(self, "Куда сохранить расширение", base if os.path.isdir(base)
                                                      else os.path.expanduser("~"))
            if not folder:
                return
            try:
                out = sd_bridge_save(os.path.join(folder, "MAoS SD bridge"))
            except Exception as e:
                log.setPlainText("❌ не сохранилось: %s" % e)
                return
            self.config["sd_ext_dir"] = out          # сюда MAoS будет класть обновления расширения
            save_config(self.config)
            log.setPlainText("✅ расширение «мост к SD и шаблоны» сохранено в:\n%s\n\n"
                             "Первый раз — «Загрузить распакованное» в браузере (шаги выше).\n"
                             "Дальше расширение обновляется само вместе с MAoS — ничего нажимать не нужно.\n"
                             "Отдельное расширение «Закрытие заявок: шаблон» удали, иначе будет две кнопки." % out)
            try:
                if os.name == "nt":
                    os.startfile(out)
            except Exception:
                pass
        br_save.clicked.connect(br_do_save)
        v.addWidget(lbl("Ключ доступа SD (accessKey) — если выдадут админы SD: MAoS ходит по нему и вообще не "
                        "занимает твою сессию:", "color:#94a3b8;font-size:12px;", wrap=True))
        key_e = QLineEdit(_diag_unprotect(cfg.get("sd_key", "")) if cfg.get("sd_key") else "")
        key_e.setEchoMode(QLineEdit.Password)
        key_e.setPlaceholderText("accessKey (необязательно)")

        def save_key():
            cfg["sd_key"] = _diag_protect(key_e.text().strip()) if key_e.text().strip() else ""
            save_config(cfg)
            sd_client(cfg)
        key_e.editingFinished.connect(save_key)
        v.addWidget(key_e)
        v.addWidget(lbl("📞 Оверлей при звонке магазина", "font-size:13px;font-weight:700;padding-top:6px;"))
        ovo = QCheckBox("Показывать заявки при звонке магазина")
        ovo.setToolTip("Последние заявки магазина — поверх всех окон, сразу при входящем звонке")
        ovo.setChecked(bool(cfg.get("sd_ov_on", True)))
        v.addWidget(ovo)
        og = QGridLayout(); og.setHorizontalSpacing(8); og.setVerticalSpacing(6)

        def combo(items, key, default):
            cb = QComboBox()
            for title_, data_ in items:
                cb.addItem(title_, data_)
            cb.setCurrentIndex(max(0, cb.findData(cfg.get(key, default))))
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.currentIndexChanged.connect(lambda *_: (cfg.__setitem__(key, cb.currentData()), save_config(cfg)))
            return cb
        ov_cnt = combo([("%d" % i, i) for i in range(1, 6)], "sd_ov_count", 3)
        ov_corner = combo([("справа сверху", "top-right"), ("слева сверху", "top-left"), ("по центру сверху", "top-center"),
                           ("справа снизу", "bottom-right"), ("слева снизу", "bottom-left"),
                           ("где перетащил мышкой", "custom")], "sd_ov_corner", "top-right")
        ov_mon = combo([("монитор %d" % (i + 1), i) for i in range(len(QApplication.screens()))], "sd_ov_monitor", 0)
        ov_hide = combo([("не скрывать", 0), ("через 10 с", 10), ("через 20 с", 20), ("через 30 с", 30),
                         ("через 1 мин", 60), ("через 2 мин", 120)], "sd_ov_hide", 30)
        ov_size = combo([("компактный", "small"), ("обычный", "normal"), ("крупный", "big")], "sd_ov_size", "normal")
        ov_op = combo([("%d%%" % i, i) for i in (100, 95, 90, 80, 70, 60)], "sd_ov_opacity", 95)
        for r_, (cap, w_) in enumerate((("Сколько заявок:", ov_cnt), ("Где:", ov_corner), ("Экран:", ov_mon),
                                         ("Скрывать:", ov_hide), ("Размер:", ov_size), ("Непрозрачность:", ov_op))):
            og.addWidget(lbl(cap, "color:#94a3b8;"), r_, 0); og.addWidget(w_, r_, 1)
        og.setColumnStretch(1, 1)
        v.addLayout(og)
        oor = QHBoxLayout()
        ovopen = QCheckBox("Только открытые заявки")
        ovopen.setChecked(bool(cfg.get("sd_ov_open_only", False)))
        ovopen.toggled.connect(lambda val: (cfg.__setitem__("sd_ov_open_only", val), save_config(cfg)))
        oor.addWidget(ovopen); oor.addStretch()
        ovdemo = QPushButton("👁 Пример")
        ovdemo.setToolTip("Показать оверлей для магазина из поля «Магазин»")
        ovdemo.clicked.connect(lambda: self._sd_call_overlay(
            (self.shop_input.text().strip().split() or ["13089"])[0], demo=True))
        oor.addWidget(ovdemo)
        v.addLayout(oor)
        ovo.toggled.connect(lambda val: (cfg.__setitem__("sd_ov_on", val), save_config(cfg)))
        v.addWidget(lbl("Оверлей можно перетащить мышкой — место запомнится. Пока мышь над ним, он не прячется.",
                        "color:#64748b;font-size:11px;", wrap=True))
        v.addWidget(lbl("🔺 Эскалация", "font-size:13px;font-weight:700;padding-top:6px;"))
        eon = QCheckBox("Следить за «Ожиданием реакции подрядчика»")
        eon.setToolTip("Если твой последний комментарий в такой заявке старше N дней — "
                       "она помечается «🔺 Требуется эскалация»")
        eon.setChecked(bool(cfg.get("sd_esc_on", True)))
        v.addWidget(eon)
        erow = QHBoxLayout()
        erow.addWidget(lbl("без моего комментария дольше:", "color:#94a3b8;font-size:12px;"))
        edays = QComboBox()
        for d_ in (1, 2, 3, 4, 5, 7, 10, 14):
            edays.addItem("%d дн." % d_, d_)
        edays.setCurrentIndex(max(0, edays.findData(int(cfg.get("sd_esc_days", 3)))))
        edays.setMinimumWidth(80)
        erow.addWidget(edays); erow.addStretch()
        v.addLayout(erow)
        enot = QCheckBox("Уведомлять (раз в день на заявку)")
        enot.setChecked(bool(cfg.get("sd_esc_notify", True)))
        v.addWidget(enot)
        exrow = QHBoxLayout()
        ex_lbl = lbl("", "color:#94a3b8;font-size:12px;")
        exrow.addWidget(ex_lbl); exrow.addStretch()
        ex_clear = QPushButton("Очистить исключения")
        exrow.addWidget(ex_clear)
        v.addLayout(exrow)

        def ex_refresh():
            n_ = len(cfg.get("sd_esc_ignore") or [])
            ex_lbl.setText("Исключений: %d" % n_)
            ex_lbl.setToolTip("Добавляются кнопкой «🙈 Не эскалировать» в «Мои заявки»")
            ex_clear.setEnabled(n_ > 0)

        def esc_save(*_):
            cfg["sd_esc_on"] = eon.isChecked()
            cfg["sd_esc_days"] = edays.currentData()
            cfg["sd_esc_notify"] = enot.isChecked()
            save_config(cfg)
            self._sd_update_badge()
            dlg_ = getattr(self, "_sd_dlg", None)
            if dlg_ is not None and dlg_.isVisible():
                dlg_.fill(dlg_._last)
        eon.toggled.connect(esc_save)
        edays.currentIndexChanged.connect(esc_save)
        enot.toggled.connect(esc_save)

        def ex_do_clear():
            cfg["sd_esc_ignore"] = []
            save_config(cfg)
            ex_refresh()
            esc_save()
        ex_clear.clicked.connect(ex_do_clear)
        ex_refresh()
        page._ex_refresh = ex_refresh
        v.addWidget(lbl("Запасной вход (только если под Windows не пускает):", "color:#94a3b8;font-size:12px;",
                        wrap=True))
        g2 = QGridLayout(); g2.setHorizontalSpacing(8)
        lg = QLineEdit(cfg.get("sd_login", ""))
        lg.setPlaceholderText("логин SD")
        pw = QLineEdit(_diag_unprotect(cfg.get("sd_pwd", "")) if cfg.get("sd_pwd") else "")
        pw.setEchoMode(QLineEdit.Password)
        pw.setPlaceholderText("пароль SD")
        g2.addWidget(lg, 0, 0); g2.addWidget(pw, 0, 1)
        v.addLayout(g2)
        row = QHBoxLayout()
        testb = QPushButton("🔧 Проверить подключение")
        row.addWidget(testb); row.addStretch()
        v.addLayout(row)
        stats = lbl("", "color:#94a3b8;font-size:12px;", wrap=True)
        v.addWidget(stats)
        log = QTextEdit(); log.setReadOnly(True); log.setFixedHeight(120)
        log.setStyleSheet("font-family:Consolas,monospace;font-size:11px;")
        v.addWidget(log)
        v.addStretch()
        page._ptSkip = True

        def save():
            cfg["sd_on"] = on.isChecked()
            cfg["sd_name"] = name.text().strip()
            cfg["sd_poll_min"] = poll.currentData()
            cfg["sd_notify_new"] = nn.isChecked()
            cfg["sd_notify_closed"] = nc.isChecked()
            cfg["sd_login"] = lg.text().strip()
            cfg["sd_pwd"] = _diag_protect(pw.text()) if pw.text() else ""
            save_config(cfg)
        for wdg, sig in ((on, on.toggled), (poll, poll.currentIndexChanged), (nn, nn.toggled), (nc, nc.toggled)):
            sig.connect(lambda *_: (save(), self._sd_start()))
        for le in (name, lg, pw):
            le.editingFinished.connect(save)

        def refresh_stats():
            try:
                page._ex_refresh()
            except Exception:
                pass
            d, w = self._sd_closed_stats()
            stats.setText("Закрыто тобой сегодня: %d (по SD — статус «Запрос требует уточнения или выполнен»)"
                          % d)
        refresh_stats()

        def find_me():
            save()
            nm = name.text().strip()
            me_lbl.setText("⏳ ищу…")
            findb.setEnabled(False)

            def fn(c, _nm=nm):
                c.force()
                return c.find_me(names=[_nm], logins=[cfg.get("sd_login", ""), getpass.getuser()])

            def done(res, err):
                findb.setEnabled(True)
                if err:
                    me_lbl.setText("❌ " + err)
                    return
                uuid, txt = res
                if uuid:
                    cfg["sd_me"], cfg["sd_me_title"] = uuid, txt
                    save_config(cfg)
                    me_lbl.setText("✅ " + txt)
                    if not on.isChecked():
                        on.setChecked(True)               # нашёл себя — значит, хочет пользоваться
                    self._sd_start()
                    if not cfg.get("sd_priorities"):
                        load_prios()
                else:
                    me_lbl.setText("❌ " + txt)
            wk = SdCallWorker(cfg, fn)
            wk.done.connect(done, Qt.QueuedConnection)
            self._sd_set_worker = wk
            wk.start()
        findb.clicked.connect(find_me)

        def test():
            save()
            log.setPlainText("⏳ проверяю…")

            def fn(c):
                out = []
                if c.key:
                    c.find("priority", {}, ["UUID"])
                    out.append("✅ вход: ключ доступа (сессия не занимается)")
                else:
                    c.force()
                    c.ok = False
                    c.login()
                    out.append("✅ вход: %s" % c.how)
                me = cfg.get("sd_me", "")
                if me:
                    lst = c.my_open(me)
                    out.append("✅ мои открытые заявки: %d" % len(lst))
                    by = {}
                    for t in lst:
                        by[t.get("state")] = by.get(t.get("state"), 0) + 1
                    for k, n in sorted(by.items(), key=lambda x: -x[1]):
                        out.append("     %-12s %-34s %d" % (k, sd_state_title(k), n))
                    sb = [t for t in lst if t.get("state") == SD_ESC_STATE]
                    if sb:
                        try:
                            lc = c.last_my_comment(sb[0]["UUID"], me)
                            out.append("✅ комментарии читаются: №%s — мой последний: %s" % (
                                sb[0].get("number"), sd_dt_short(lc) if lc else "нет"))
                        except SdError as e:
                            out.append("❌ комментарии не читаются: %s" % e)
                else:
                    out.append("⚠ себя в SD ещё не нашёл — «Найти себя»")
                shop = (self.shop_input.text().strip().split() or [""])[0]
                if shop.isdigit():
                    acc, ts = c.shop_tickets(shop, limit=5)
                    out.append(("✅ магазин %s: заявок %d, открытых %s, последние прочитаны: %d" % (
                        shop, len(acc.get("serviceCalls") or []), acc.get("openCalls"), len(ts)))
                               if acc else "⚠ магазин %s в SD не найден" % shop)
                return "\n".join(out)

            def done(res, err):
                log.setPlainText(res if not err else "❌ " + err)
            wk = SdCallWorker(cfg, fn)
            wk.done.connect(done, Qt.QueuedConnection)
            self._sd_test_worker = wk
            wk.start()
        testb.clicked.connect(test)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)   # на крупном шрифте — прокрутка, а не обрезка
        page.setMinimumWidth(0)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        sc.setWidget(page)
        self._settings_panel.add_page("🎫  SD", sc, None, refresh_stats)



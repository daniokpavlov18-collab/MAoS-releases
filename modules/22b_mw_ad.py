# -*- coding: utf-8 -*-
# MAoS · модуль «mw_ad» — главное окно: вкладка «AD».
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwAd:
    """Часть MainWindow (вкладка «AD»). Методы работают как методы главного окна."""

    _AD_CARD_SS = "QWidget#adCard{background:#1e2130;border:1px solid #2d3748;border-radius:8px;}"
    _AD_CAP_SS = "color:#64748b;font-size:10px;font-weight:700;letter-spacing:1px;background:transparent;border:none;"
    _AD_VAL_SS = "color:#e2e8f0;font-size:12px;background:transparent;border:none;"
    _AD_BTN_SS = ("QPushButton{background:#1e2130;border:1px solid #2d3748;color:#cbd5e1;border-radius:6px;"
                  "font-size:12px;font-weight:600;padding:0 12px;}"
                  "QPushButton:hover{background:#2d3748;color:#fff;}"
                  "QPushButton:disabled{color:#475569;}")
    _AD_EDIT_SS = ("QLineEdit{background:#0f1117;border:1px solid #2d3748;border-radius:6px;color:#f1f5f9;"
                   "font-size:13px;padding:0 10px;}QLineEdit:focus{border-color:#3b82f6;}")

    def _tab_ad(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 10, 0, 0)
        lay.setSpacing(10)
        lay.addWidget(lbl("👤  ACTIVE DIRECTORY — ПОЛЬЗОВАТЕЛИ", "color:#64748b;font-size:11px;font-weight:700;letter-spacing:2px;"))

        row = QHBoxLayout(); row.setSpacing(8)
        self.ad_input = QLineEdit()
        self.ad_input.setPlaceholderText("Логин, ФИО или почта — например d.pavlov или Павлов Данил")
        self.ad_input.setFixedHeight(36)
        self.ad_input.setStyleSheet(self._AD_EDIT_SS)
        self.ad_input.returnPressed.connect(self._ad_search)
        row.addWidget(self.ad_input, 1)
        self.ad_find_btn = QPushButton("🔍  Найти")
        self.ad_find_btn.setFixedHeight(36)
        self.ad_find_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;border:1px solid #3b82f6;color:#fff;border-radius:6px;"
            "font-weight:700;font-size:12px;padding:0 16px;}QPushButton:hover{background:#2563eb;}"
            "QPushButton:disabled{background:#1e293b;color:#64748b;border-color:#334155;}")
        self.ad_find_btn.clicked.connect(self._ad_search)
        row.addWidget(self.ad_find_btn)
        lay.addLayout(row)

        srow = QHBoxLayout(); srow.setSpacing(8)
        self.ad_status = lbl("Введи учётку пользователя и нажми Enter.", "color:#64748b;font-size:12px;")
        self.ad_status.setWordWrap(True)
        srow.addWidget(self.ad_status, 1)
        self.ad_as_lbl = lbl("", "color:#94a3b8;font-size:11px;")
        srow.addWidget(self.ad_as_lbl)
        adm = QPushButton("🔐  Админская учётка")
        adm.setFixedHeight(28)
        adm.setStyleSheet(self._AD_BTN_SS)
        adm.setToolTip("Учётка, под которой смотреть AD и менять пароли (вместо своей)")
        adm.clicked.connect(self._ad_admin_dialog)
        srow.addWidget(adm)
        lay.addLayout(srow)
        self._ad_as_refresh()

        # список, если нашлось несколько
        self.ad_list = QListWidget()
        self.ad_list.setStyleSheet(
            "QListWidget{background:#0f1117;border:1px solid #2d3748;border-radius:8px;color:#e2e8f0;font-size:12px;}"
            "QListWidget::item{padding:6px 8px;border-bottom:1px solid #1e2130;}"
            "QListWidget::item:hover{background:#1e2130;}QListWidget::item:selected{background:#1d4ed8;}")
        self.ad_list.itemActivated.connect(self._ad_pick)
        self.ad_list.itemClicked.connect(self._ad_pick)
        self.ad_list.setVisible(False)
        lay.addWidget(self.ad_list, 1)

        # карточка пользователя
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self.ad_card = QWidget()
        self.ad_card.setStyleSheet("background:transparent;")
        sc.setWidget(self.ad_card)
        self.ad_card_lay = QVBoxLayout(self.ad_card)
        self.ad_card_lay.setContentsMargins(0, 0, 4, 0)
        self.ad_card_lay.setSpacing(10)
        self.ad_scroll = sc
        sc.setVisible(False)
        lay.addWidget(sc, 1)

        self.ad_hist_box = QWidget()
        hl = QVBoxLayout(self.ad_hist_box); hl.setContentsMargins(0, 0, 0, 0); hl.setSpacing(4)
        hl.addWidget(lbl("🕘  ПОСЛЕДНИЕ СМЕНЫ ПАРОЛЕЙ (ТВОИ)", self._AD_CAP_SS))
        self.ad_hist_lbl = lbl("", "color:#94a3b8;font-size:11px;font-family:Consolas,monospace;")
        self.ad_hist_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        hl.addWidget(self.ad_hist_lbl)
        lay.addWidget(self.ad_hist_box)
        self._ad_hist_refresh()
        lay.addStretch(0)
        self._ad_user = None
        self._ad_busy = False
        return w

    # ── поиск ─────────────────────────────────────────────────────────
    def _ad_call(self, fn, args, on_done):
        worker = AdWorker(fn, *args)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)

        def finish(res, err):
            thread.quit()
            on_done(res, err)
        worker.done.connect(finish)
        self._ad_keep = (worker, thread)
        thread.start()

    def _ad_search(self, query=None):
        if self._ad_busy:
            return
        q = (query if isinstance(query, str) else self.ad_input.text()).strip()
        if not q:
            self.ad_status.setText("Введи логин, ФИО или почту.")
            return
        self._ad_busy = True
        self.ad_find_btn.setEnabled(False)
        self.ad_status.setStyleSheet("color:#94a3b8;font-size:12px;")
        self.ad_status.setText("⏳  Ищу в AD «%s»…" % q)
        self._ad_call(ad_find, (q, ad_creds(self.config)), self._ad_found)

    def _ad_found(self, r, err):
        self._ad_busy = False
        self.ad_find_btn.setEnabled(True)
        if err:
            self.ad_status.setStyleSheet("color:#f87171;font-size:12px;")
            self.ad_status.setText("❌  " + err)
            return
        users = r.get("users") or []
        self.ad_status.setStyleSheet("color:#64748b;font-size:12px;")
        if not users:
            self.ad_list.setVisible(False); self.ad_scroll.setVisible(False)
            self.ad_status.setText("Никого не нашлось. Попробуй фамилию или часть логина.")
            return
        if len(users) == 1:
            self._ad_show(ad_user_view(users[0], r.get("extra")))
            return
        self.ad_scroll.setVisible(False)
        self.ad_list.clear()
        for u in sorted(users, key=lambda x: (x.get("displayName") or "").lower()):
            v = ad_user_view(u)
            flags = (" ⛔" if v["disabled"] else "") + (" 🔒" if v["locked"] else "")
            it = QListWidgetItem("%s%s   ·   %s   ·   %s" % (v["name"] or v["login"], flags, v["login"],
                                                         " / ".join(x for x in (v["title"], v["department"]) if x) or v["ou"]))
            it.setData(Qt.UserRole, v["login"])
            self.ad_list.addItem(it)
        self.ad_list.setVisible(True)
        more = " (показаны первые 30 — уточни запрос)" if len(users) >= 30 else ""
        self.ad_status.setText("Нашлось %d — выбери нужного%s." % (len(users), more))

    def _ad_pick(self, item):
        login = item.data(Qt.UserRole)
        if login:
            self.ad_input.setText(login)
            self._ad_search(login)

    # ── карточка ──────────────────────────────────────────────────────
    def _ad_box(self, title):
        box = QWidget(); box.setObjectName("adCard"); box.setStyleSheet(self._AD_CARD_SS)
        bl = QVBoxLayout(box); bl.setContentsMargins(14, 10, 14, 12); bl.setSpacing(6)
        bl.addWidget(lbl(title, self._AD_CAP_SS))
        return box, bl

    def _ad_grid(self, rows):
        g = QGridLayout(); g.setHorizontalSpacing(14); g.setVerticalSpacing(5)
        for i, (cap, val) in enumerate(rows):
            c = lbl(cap, "color:#64748b;font-size:11px;background:transparent;border:none;")
            c.setAlignment(Qt.AlignRight | Qt.AlignTop)
            v = lbl(val if val else "—", self._AD_VAL_SS)
            v.setWordWrap(True)
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)
            g.addWidget(c, i, 0); g.addWidget(v, i, 1)
        g.setColumnStretch(1, 1)
        return g

    @staticmethod
    def _ad_dt(d, with_ago=False):
        if not d:
            return ""
        s = d.strftime("%d.%m.%Y %H:%M")
        if with_ago:
            days = (datetime.now() - d).days
            s += " (сегодня)" if days == 0 else (" (вчера)" if days == 1 else " (%d дн. назад)" % days)
        return s

    def _ad_show(self, v):
        self._ad_user = v
        self.ad_list.setVisible(False)
        while self.ad_card_lay.count():
            it = self.ad_card_lay.takeAt(0)
            wdg = it.widget()
            if wdg is not None:
                wdg.deleteLater()
        self.ad_status.setText("")

        # шапка: имя, логин, плашки статуса
        head, hl = self._ad_box("👤  ПОЛЬЗОВАТЕЛЬ")
        name = lbl(v["name"] or v["login"], "color:#f1f5f9;font-size:18px;font-weight:700;background:transparent;border:none;")
        name.setTextInteractionFlags(Qt.TextSelectableByMouse)
        hl.addWidget(name)
        sub = lbl("%s   ·   %s" % (v["login"], " / ".join(x for x in (v["title"], v["department"]) if x) or "—"),
                  "color:#94a3b8;font-size:12px;font-family:Consolas,monospace;background:transparent;border:none;")
        sub.setTextInteractionFlags(Qt.TextSelectableByMouse)
        hl.addWidget(sub)
        pills = QHBoxLayout(); pills.setSpacing(6)

        def pill(text, fg, bg):
            p_ = lbl(text, "color:%s;background:%s;border-radius:9px;padding:2px 9px;font-size:11px;font-weight:700;" % (fg, bg))
            pills.addWidget(p_)
        pill("⛔ Отключена" if v["disabled"] else "✅ Включена",
             "#fecaca" if v["disabled"] else "#bbf7d0", "#7f1d1d" if v["disabled"] else "#14532d")
        if v["locked"]:
            pill("🔒 Заблокирована" + (" с " + v["lock_time"].strftime("%H:%M %d.%m") if v["lock_time"] else ""),
                 "#fde68a", "#78350f")
        else:
            pill("🔓 Не заблокирована", "#cbd5e1", "#334155")
        if v["must_change"]:
            pill("🔑 Сменит пароль при входе", "#bfdbfe", "#1e3a8a")
        elif v["pwd_never"]:
            pill("♾ Пароль бессрочный", "#cbd5e1", "#334155")
        elif v["pwd_expired"]:
            pill("⌛ Пароль истёк", "#fecaca", "#7f1d1d")
        elif v["pwd_exp"]:
            left = (v["pwd_exp"] - datetime.now()).days
            pill("⏳ Пароль: ещё %d дн." % left, "#fde68a" if left <= 7 else "#cbd5e1", "#78350f" if left <= 7 else "#334155")
        if v["acc_exp"] and v["acc_exp"] < datetime.now():
            pill("📅 Срок учётки истёк", "#fecaca", "#7f1d1d")
        pills.addStretch()
        hl.addLayout(pills)
        self.ad_card_lay.addWidget(head)

        cols = QHBoxLayout(); cols.setSpacing(10)
        main, ml = self._ad_box("📇  ОСНОВНОЕ")
        ml.addLayout(self._ad_grid([
            ("ФИО", v["name"]), ("Логин", v["login"]), ("UPN", v["upn"]), ("Должность", v["title"]),
            ("Отдел", v["department"]), ("Компания", v["company"]), ("Почта", v["mail"]), ("Телефон", v["phone"]),
            ("Офис", v["office"]), ("Описание", v["description"]), ("Табельный №", v["employee_id"]),
            ("Где в AD", v["ou"]),
        ]))
        ml.addStretch()
        cols.addWidget(main, 3)
        st, sl = self._ad_box("🛡  УЧЁТКА И ПАРОЛЬ")
        if v["must_change"]:
            exp = "при следующем входе"
        elif v["pwd_never"]:
            exp = "никогда (бессрочный)"
        else:
            exp = self._ad_dt(v["pwd_exp"]) or "—"
        bad = "%d" % v["bad_count"] + (", последняя %s" % self._ad_dt(v["bad_time"]) if v["bad_time"] and v["bad_count"] else "")
        sl.addLayout(self._ad_grid([
            ("Пароль сменён", self._ad_dt(v["pwd_set"], True) if not v["must_change"] else "сброшен, сменит при входе"),
            ("Пароль истекает", exp),
            ("Последний вход", (self._ad_dt(v["last_logon"], True) + "  (точность ±2 недели)") if v["last_logon"] else "не входил"),
            ("Неудачные входы", bad),
            ("Срок учётки", self._ad_dt(v["acc_exp"]) or "бессрочная"),
            ("Руководитель", v["manager"] + ("  (%s)" % v["manager_login"] if v["manager_login"] else "")),
            ("Создана", self._ad_dt(v["created"])), ("Изменена", self._ad_dt(v["changed"], True)),
        ]))
        sl.addStretch()
        cols.addWidget(st, 3)
        cw = QWidget(); cw.setStyleSheet("background:transparent;"); cw.setLayout(cols)
        self.ad_card_lay.addWidget(cw)

        # смена пароля
        pw, pl = self._ad_box("🔑  СМЕНА ПАРОЛЯ")
        r1 = QHBoxLayout(); r1.setSpacing(6)
        self.ad_pwd1 = QLineEdit(); self.ad_pwd1.setEchoMode(QLineEdit.Password)
        self.ad_pwd1.setPlaceholderText("Новый пароль"); self.ad_pwd1.setFixedHeight(32)
        self.ad_pwd2 = QLineEdit(); self.ad_pwd2.setEchoMode(QLineEdit.Password)
        self.ad_pwd2.setPlaceholderText("Ещё раз"); self.ad_pwd2.setFixedHeight(32)
        for e in (self.ad_pwd1, self.ad_pwd2):
            e.setStyleSheet(self._AD_EDIT_SS + "QLineEdit{font-family:Consolas,monospace;}")
            e.textChanged.connect(self._ad_pwd_check)
            r1.addWidget(e, 1)
        self.ad_eye = QPushButton("👁"); self.ad_eye.setCheckable(True); self.ad_eye.setFixedSize(36, 32)
        self.ad_eye.setToolTip("Показать пароль"); self.ad_eye.setStyleSheet(self._AD_BTN_SS)
        self.ad_eye.toggled.connect(lambda on: [e.setEchoMode(QLineEdit.Normal if on else QLineEdit.Password)
                                                for e in (self.ad_pwd1, self.ad_pwd2)])
        r1.addWidget(self.ad_eye)
        gen = QPushButton("🎲  Придумать"); gen.setFixedHeight(32); gen.setStyleSheet(self._AD_BTN_SS)
        gen.setToolTip("Случайный пароль по настройкам (⚙ рядом)")
        gen.clicked.connect(self._ad_gen)
        r1.addWidget(gen)
        gset = QPushButton("⚙"); gset.setFixedSize(36, 32); gset.setStyleSheet(self._AD_BTN_SS)
        gset.setToolTip("Настройки случайного пароля: длина, спецсимволы…")
        gset.clicked.connect(self._ad_gen_settings)
        r1.addWidget(gset)
        pl.addLayout(r1)
        r2 = QHBoxLayout(); r2.setSpacing(10)
        self.ad_must = QCheckBox("Сменить пароль при следующем входе")
        self.ad_must.setChecked(True)
        self.ad_must.setStyleSheet("QCheckBox{color:#cbd5e1;font-size:12px;background:transparent;border:none;}")
        r2.addWidget(self.ad_must)
        r2.addStretch()
        self.ad_pwd_hint = lbl("", "color:#94a3b8;font-size:11px;background:transparent;border:none;")
        r2.addWidget(self.ad_pwd_hint)
        self.ad_set_btn = QPushButton("🔑  Сменить пароль"); self.ad_set_btn.setFixedHeight(34)
        self.ad_set_btn.setStyleSheet(
            "QPushButton{background:#b45309;border:1px solid #f59e0b;color:#fff;border-radius:6px;font-weight:700;"
            "font-size:12px;padding:0 16px;}QPushButton:hover{background:#d97706;}"
            "QPushButton:disabled{background:#1e293b;color:#64748b;border-color:#334155;}")
        self.ad_set_btn.setEnabled(False)
        self.ad_set_btn.clicked.connect(self._ad_set_pwd)
        r2.addWidget(self.ad_set_btn)
        pl.addLayout(r2)
        self.ad_pwd_res = lbl("", "color:#94a3b8;font-size:12px;background:transparent;border:none;")
        self.ad_pwd_res.setWordWrap(True)
        self.ad_pwd_res.setTextInteractionFlags(Qt.TextSelectableByMouse)
        pl.addWidget(self.ad_pwd_res)
        self.ad_copy_btn = QPushButton("📋  Скопировать пароль"); self.ad_copy_btn.setFixedHeight(28)
        self.ad_copy_btn.setStyleSheet(self._AD_BTN_SS); self.ad_copy_btn.setVisible(False)
        self.ad_copy_btn.clicked.connect(self._ad_copy_pwd)
        pl.addWidget(self.ad_copy_btn, 0, Qt.AlignLeft)
        self.ad_card_lay.addWidget(pw)

        # группы
        gr, gl = self._ad_box("👥  ГРУППЫ (%d)" % len(v["groups"]))
        gf = QLineEdit(); gf.setPlaceholderText("Фильтр по группам"); gf.setFixedHeight(28); gf.setStyleSheet(self._AD_EDIT_SS)
        gl.addWidget(gf)
        glist = QListWidget(); glist.addItems(v["groups"] or ["— ни в одной группе —"])
        glist.setStyleSheet("QListWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;color:#cbd5e1;"
                            "font-size:12px;}QListWidget::item{padding:3px 6px;}")
        glist.setMinimumHeight(min(260, 26 + 22 * max(1, len(v["groups"]))))
        gf.textChanged.connect(lambda t: [glist.item(i).setHidden(t.lower() not in glist.item(i).text().lower())
                                          for i in range(glist.count())])
        gl.addWidget(glist)
        self.ad_card_lay.addWidget(gr)
        self.ad_card_lay.addStretch()
        msg = getattr(self, "_ad_done_msg", None)
        if msg and msg[0] == v["login"]:
            self.ad_pwd_res.setStyleSheet("color:#4ade80;font-size:12px;background:transparent;border:none;")
            self.ad_pwd_res.setText(msg[1])
            self.ad_copy_btn.setVisible(True)
        else:
            self._ad_pwd_sent = ""                   # другой пользователь — пароль из памяти убираем
        self._ad_done_msg = None
        self.ad_scroll.setVisible(True)
        self.ad_scroll.verticalScrollBar().setValue(0)

    # ── пароль ────────────────────────────────────────────────────────
    def _ad_gen(self):
        pwd = ad_gen_password(ad_gen_opts(self.config))
        self.ad_pwd1.setText(pwd); self.ad_pwd2.setText(pwd)
        self.ad_eye.setChecked(True)

    def _ad_pwd_check(self, *_):
        a, b = self.ad_pwd1.text(), self.ad_pwd2.text()
        v = self._ad_user or {}
        if not a:
            self.ad_pwd_hint.setText(""); self.ad_set_btn.setEnabled(False)
            return
        probs = ad_pwd_problems(a, v.get("login", ""), v.get("name", ""))
        if b and a != b:
            probs.insert(0, "пароли не совпадают")
        elif not b:
            probs.insert(0, "повтори пароль")
        self.ad_pwd_hint.setStyleSheet("color:%s;font-size:11px;background:transparent;border:none;"
                                       % ("#fbbf24" if probs else "#4ade80"))
        self.ad_pwd_hint.setText(("⚠ " + "; ".join(probs)) if probs else "✓ можно менять")
        self.ad_set_btn.setEnabled(not probs or probs == ["русские буквы — пользователь может не набрать их на входе"])

    def _ad_set_pwd(self):
        v = self._ad_user
        if not v or self._ad_busy:
            return
        pwd = self.ad_pwd1.text()
        if pwd != self.ad_pwd2.text():
            return
        must = self.ad_must.isChecked()
        creds = ad_creds(self.config)
        r = QMessageBox.question(self, "Смена пароля в AD",
                                 "Сменить пароль пользователю\n\n%s  (%s)\n\nпод учёткой: %s\n%s" % (
                                     v["name"], v["login"], creds[0] or "своей",
                                     "При следующем входе он должен будет придумать свой." if must else
                                     "Пароль будет действовать как обычный."),
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r != QMessageBox.Yes:
            return
        self._ad_busy = True
        self.ad_set_btn.setEnabled(False)
        self.ad_pwd_res.setStyleSheet("color:#94a3b8;font-size:12px;background:transparent;border:none;")
        self.ad_pwd_res.setText("⏳  Меняю пароль…")
        self._ad_pwd_sent = pwd

        def done(_res, err):
            self._ad_busy = False
            ad_journal_add({"login": v["login"], "name": v["name"], "must": must, "ok": not err, "err": err or "",
                            "as": creds[0]})
            self._ad_hist_refresh()
            if err:
                self.ad_pwd_res.setStyleSheet("color:#f87171;font-size:12px;background:transparent;border:none;")
                self.ad_pwd_res.setText("❌  " + err)
                self._ad_pwd_check()
                return
            # карточку перечитываем (дата смены, статус), а итог показываем уже в новой
            self._ad_done_msg = (v["login"], "✅  Пароль для %s сменён%s. Сообщи его пользователю." % (
                v["login"], " — при входе он придумает свой" if must else ""))
            self._ad_search(v["login"])
        self._ad_call(ad_set_password, (v["login"], v["dn"], pwd, must, creds), done)

    def _ad_copy_pwd(self):
        pwd = getattr(self, "_ad_pwd_sent", "")
        if pwd:
            QApplication.clipboard().setText(pwd)
            self.ad_copy_btn.setText("✅  Скопирован")
            QTimer.singleShot(1500, lambda: self.ad_copy_btn.setText("📋  Скопировать пароль"))

    def _ad_hist_refresh(self):
        rows = ad_journal_read(5)
        if not rows:
            self.ad_hist_box.setVisible(False)
            return
        self.ad_hist_box.setVisible(True)
        self.ad_hist_lbl.setText("\n".join("%s  %s  %-16s %s" % (
            "%s.%s %s" % (r.get("t", "")[8:10], r.get("t", "")[5:7], r.get("t", "")[11:16]), "✅" if r.get("ok") else "❌", r.get("login", ""),
            (r.get("name", "") + (" · сменит при входе" if r.get("must") and r.get("ok") else "")
             + ("" if r.get("ok") else " · " + r.get("err", "")))[:70]) for r in rows))

    # ── админская учётка ──────────────────────────────────────────────
    def _ad_as_refresh(self):
        login = self.config.get("ad_admin_login", "")
        on = bool(self.config.get("ad_use_admin")) and bool(login)
        if on and not ad_creds(self.config)[1]:
            self.ad_as_lbl.setText("🔐 %s — нужен пароль" % login)
            self.ad_as_lbl.setStyleSheet("color:#fbbf24;font-size:11px;")
        elif on:
            self.ad_as_lbl.setText("🔐 под %s" % login)
            self.ad_as_lbl.setStyleSheet("color:#fbbf24;font-size:11px;font-weight:700;")
        else:
            self.ad_as_lbl.setText("👤 под своей учёткой")
            self.ad_as_lbl.setStyleSheet("color:#94a3b8;font-size:11px;")

    def _ad_admin_dialog(self):
        cfg = self.config
        dlg = QDialog(self)
        dlg.setWindowTitle("Админская учётка AD")
        dlg.setFixedWidth(440)
        dlg.setStyleSheet("QDialog{background:#0f1117;}QLabel{color:#cbd5e1;background:transparent;}"
                          "QCheckBox{color:#cbd5e1;}")
        vl = QVBoxLayout(dlg); vl.setContentsMargins(20, 18, 20, 18); vl.setSpacing(8)
        vl.addWidget(lbl("🔐  Админская учётка AD", "color:#f1f5f9;font-size:14px;font-weight:700;"))
        info = lbl("Под ней MAoS ищет пользователей и меняет пароли. Пароль хранится зашифрованным "
                   "средствами Windows (DPAPI): расшифровать его можно только под твоей учёткой на этом ПК.",
                   "color:#94a3b8;font-size:11px;")
        info.setWordWrap(True)
        vl.addWidget(info)
        use = QCheckBox("Работать под админской учёткой")
        use.setChecked(bool(cfg.get("ad_use_admin")))
        vl.addWidget(use)
        le_login = QLineEdit(cfg.get("ad_admin_login", ""))
        le_login.setPlaceholderText("KARI\\adm.логин  или  adm.логин@kari.local")
        le_pwd = QLineEdit()
        le_pwd.setEchoMode(QLineEdit.Password)
        has_pwd = bool(cfg.get("ad_admin_pwd") or _AD_SESSION_PWD[0])
        le_pwd.setPlaceholderText("пароль сохранён — оставь пустым, чтобы не менять" if has_pwd else "Пароль")
        for e in (le_login, le_pwd):
            e.setFixedHeight(32)
            e.setStyleSheet(self._AD_EDIT_SS)
            vl.addWidget(e)
        res = lbl("", "color:#94a3b8;font-size:12px;")
        res.setWordWrap(True)
        vl.addWidget(res)
        row = QHBoxLayout(); row.setSpacing(8)
        b_check = QPushButton("🔎  Проверить"); b_forget = QPushButton("🗑  Забыть")
        b_save = QPushButton("💾  Сохранить")
        for b in (b_check, b_forget, b_save):
            b.setFixedHeight(32); b.setStyleSheet(self._AD_BTN_SS)
        b_save.setStyleSheet("QPushButton{background:#1d4ed8;border:1px solid #3b82f6;color:#fff;border-radius:6px;"
                             "font-weight:700;font-size:12px;padding:0 14px;}QPushButton:hover{background:#2563eb;}")
        row.addWidget(b_check); row.addWidget(b_forget); row.addStretch(); row.addWidget(b_save)
        vl.addLayout(row)

        def cur_pwd():
            return le_pwd.text() or (_AD_SESSION_PWD[0] or _diag_unprotect(cfg.get("ad_admin_pwd", "")) if has_pwd else "")

        def check():
            login, pwd = le_login.text().strip(), cur_pwd()
            if not login or not pwd:
                res.setStyleSheet("color:#fbbf24;font-size:12px;"); res.setText("Впиши логин и пароль.")
                return
            b_check.setEnabled(False)
            res.setStyleSheet("color:#94a3b8;font-size:12px;"); res.setText("⏳  Проверяю вход в AD…")

            def done(r, err):
                b_check.setEnabled(True)
                if err:
                    res.setStyleSheet("color:#f87171;font-size:12px;"); res.setText("❌  " + err)
                else:
                    res.setStyleSheet("color:#4ade80;font-size:12px;")
                    res.setText("✅  Вход выполнен: %s%s" % (ad_ou_path(r.get("domain", "")).strip(" ›"),
                                                         (" · DC " + r["dc"]) if r.get("dc") else ""))
            self._ad_call(ad_check_creds, (login, pwd), done)

        def save():
            login = le_login.text().strip()
            if use.isChecked() and not login:
                res.setStyleSheet("color:#fbbf24;font-size:12px;"); res.setText("Впиши логин админской учётки.")
                return
            cfg["ad_use_admin"] = use.isChecked() and bool(login)
            saved = True
            if le_pwd.text():
                saved = ad_store_admin(cfg, login, le_pwd.text())
            else:
                cfg["ad_admin_login"] = login
            save_config(cfg)
            logging.info("[AD] админская учётка: %s, %s", login or "—", "включена" if cfg["ad_use_admin"] else "выключена")
            self._ad_as_refresh()
            if not saved:
                QMessageBox.information(dlg, "Админская учётка AD",
                                        "Шифрование Windows недоступно — пароль запомнен только до выхода из MAoS "
                                        "и в файл не записан.")
            dlg.accept()

        def forget():
            cfg.pop("ad_admin_pwd", None); cfg.pop("ad_admin_login", None)
            cfg["ad_use_admin"] = False
            _AD_SESSION_PWD[0] = ""
            save_config(cfg)
            self._ad_as_refresh()
            dlg.accept()
        b_check.clicked.connect(check)
        b_save.clicked.connect(save)
        b_forget.clicked.connect(forget)
        le_pwd.returnPressed.connect(save)
        dlg.exec_()

    def _ad_gen_settings(self):
        o = ad_gen_opts(self.config)
        dlg = QDialog(self)
        dlg.setWindowTitle("Случайный пароль")
        dlg.setFixedWidth(400)
        dlg.setStyleSheet("QDialog{background:#0f1117;}QLabel{color:#cbd5e1;background:transparent;}"
                          "QCheckBox{color:#cbd5e1;font-size:12px;}"
                          "QSpinBox{background:#0f1117;border:1px solid #2d3748;border-radius:6px;color:#f1f5f9;"
                          "padding:0 6px;font-size:13px;}")
        vl = QVBoxLayout(dlg); vl.setContentsMargins(20, 18, 20, 18); vl.setSpacing(8)
        vl.addWidget(lbl("🎲  Настройки случайного пароля", "color:#f1f5f9;font-size:14px;font-weight:700;"))
        r = QHBoxLayout()
        r.addWidget(lbl("Длина:", "color:#cbd5e1;font-size:12px;"))
        sp = QSpinBox(); sp.setRange(6, 32); sp.setValue(o["length"]); sp.setFixedHeight(30); sp.setFixedWidth(80)
        r.addWidget(sp); r.addWidget(lbl("символов", "color:#94a3b8;font-size:12px;")); r.addStretch()
        vl.addLayout(r)
        cb = {}
        for key, text in (("upper", "Заглавные буквы  A–Z"), ("lower", "Строчные буквы  a–z"), ("digits", "Цифры  0–9"),
                          ("special", "Спецсимволы:"), ("no_ambiguous", "Без похожих символов  (0 и O, 1, l и I)"),
                          ("dashes", "Дефисы через 4 знака — легче диктовать")):
            c = QCheckBox(text); c.setChecked(bool(o[key])); cb[key] = c
            if key == "special":
                row = QHBoxLayout(); row.addWidget(c)
                spe = QLineEdit(o["special_chars"]); spe.setFixedHeight(28); spe.setMaxLength(32)
                spe.setStyleSheet(self._AD_EDIT_SS + "QLineEdit{font-family:Consolas,monospace;}")
                row.addWidget(spe, 1); vl.addLayout(row)
            else:
                vl.addWidget(c)
        prev = lbl("", "color:#f1f5f9;font-size:16px;font-family:Consolas,monospace;font-weight:700;")
        prev.setTextInteractionFlags(Qt.TextSelectableByMouse)
        warn = lbl("", "color:#fbbf24;font-size:11px;"); warn.setWordWrap(True)

        def cur():
            d = {k: c.isChecked() for k, c in cb.items()}
            d.update(length=sp.value(), special_chars=spe.text())
            return d

        def refresh(*_):
            d = cur()
            pwd = ad_gen_password(d)
            prev.setText("Пример:  " + pwd)
            probs = [x for x in ad_pwd_problems(pwd) if "русские" not in x]
            if not any(d[k] for k in ("upper", "lower", "digits", "special")):
                probs = ["выбери хотя бы один вид символов"]
            warn.setText(("⚠ Домен может не принять: " + "; ".join(probs)) if probs else "")
        for c in cb.values():
            c.toggled.connect(refresh)
        sp.valueChanged.connect(refresh); spe.textChanged.connect(refresh)
        vl.addSpacing(4)
        pr = QHBoxLayout(); pr.addWidget(prev, 1)
        again = QPushButton("🎲"); again.setFixedSize(34, 30); again.setStyleSheet(self._AD_BTN_SS)
        again.clicked.connect(refresh); pr.addWidget(again)
        vl.addLayout(pr)
        vl.addWidget(warn)
        br = QHBoxLayout()
        b_def = QPushButton("По умолчанию"); b_def.setFixedHeight(32); b_def.setStyleSheet(self._AD_BTN_SS)
        b_ok = QPushButton("💾  Сохранить"); b_ok.setFixedHeight(32)
        b_ok.setStyleSheet("QPushButton{background:#1d4ed8;border:1px solid #3b82f6;color:#fff;border-radius:6px;"
                           "font-weight:700;font-size:12px;padding:0 14px;}QPushButton:hover{background:#2563eb;}")
        br.addWidget(b_def); br.addStretch(); br.addWidget(b_ok)
        vl.addLayout(br)

        def defaults():
            d = AD_GEN_DEFAULT
            sp.setValue(d["length"]); spe.setText(d["special_chars"])
            for k, c in cb.items():
                c.setChecked(bool(d[k]))
            refresh()

        def ok():
            d = cur()
            if not any(d[k] for k in ("upper", "lower", "digits", "special")):
                return
            self.config["ad_pwd_gen"] = d
            save_config(self.config)
            dlg.accept()
            if getattr(self, "ad_pwd1", None) is not None and self._ad_user:
                self._ad_gen()                       # сразу новый пароль по новым правилам
        b_def.clicked.connect(defaults); b_ok.clicked.connect(ok)
        refresh()
        dlg.exec_()

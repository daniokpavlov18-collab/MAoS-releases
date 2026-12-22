# -*- coding: utf-8 -*-
# MAoS · модуль «mw_card_comments» — главное окно: сеть магазина, письма, лента, комментарии.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwCardExtra:
    """Часть MainWindow (сеть магазина, письма, лента, комментарии). Методы работают как методы главного окна."""


    # ── Кружки доступности в карточке — обновляются в реальном времени ──
    def _card_ping_restart(self):
        self._card_ping_gen = getattr(self, "_card_ping_gen", 0) + 1
        self._card_ping_busy = False
        t = getattr(self, "_card_ping_timer", None)
        if t is None:
            t = QTimer(self)
            t.setInterval(5000)
            t.timeout.connect(self._card_ping_tick)
            self._card_ping_timer = t
        t.start()
        self._card_ping_tick()

    def _card_ping_tick(self):
        if not feature_on("card_ping"):
            return
        dots = getattr(self, "_card_ping_dots", None)
        if not dots or getattr(self, "_card_ping_busy", False):
            return
        # Пока карточка не на экране (другая вкладка / свёрнуто / в трее) —
        # не жжём пинги впустую.
        if not self._card_stack.isVisible() or self.isMinimized():
            return
        self._card_ping_busy = True
        gen = self._card_ping_gen
        worker = PingBatchWorker(list(dots.keys()))
        thread = _SimpleWorkerThread(worker)

        def _done(res, g=gen):
            if g == self._card_ping_gen:
                self._card_ping_busy = False
                self._card_ping_apply(res)
        worker.done.connect(_done)
        # deleteLater здесь НЕ вешаем: потоки лежат в списке, и isRunning()
        # на уже удалённом C++-объекте падает с RuntimeError. Завершившиеся
        # потоки просто выбрасываем из списка — Python освободит их сам.
        alive = []
        for t in getattr(self, "_card_ping_threads", []):
            try:
                if t.isRunning():
                    alive.append(t)
            except RuntimeError:
                pass
        self._card_ping_threads = alive + [thread]
        thread.start()

    def _card_ping_apply(self, res):
        self._card_ping_track(res)
        stamp = datetime.now().strftime("%H:%M:%S")
        for ip, ok in res.items():
            for dot, size in self._card_ping_dots.get(ip, []):
                try:
                    if dot.property("_up") == ok:
                        dot.setToolTip(("В сети ✅" if ok else "Недоступен ❌")
                                       + "  (проверено %s)" % stamp)
                        continue
                    dot.setProperty("_up", ok)
                    if hasattr(dot, "set_state"):
                        dot.set_state(ok)
                    else:
                        dot.setStyleSheet(
                            "font-size:%dpx;color:%s;background:transparent;border:none;"
                            % (size, "#22c55e" if ok else "#ef4444"))
                    dot.setToolTip(("В сети ✅" if ok else "Недоступен ❌")
                                   + "  (проверено %s)" % stamp)
                except RuntimeError:
                    pass   # кружок уже удалён (карточку перерисовали)

    # ── Сетевые реквизиты ───────────────────────────────────────────────
    def _net_sync_tick(self, force=False, on_done=None):
        if not feature_on("net_sync"):
            if on_done:
                on_done("копирование временно отключено администратором")
            return
        if self._net_sync_busy:
            return
        self._net_sync_busy = True
        worker = NetSyncWorker(force)
        thread = _SimpleWorkerThread(worker)

        def _done(msg):
            self._net_sync_busy = False
            if on_done:
                on_done(msg)
        worker.done.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._net_sync_thread = thread
        thread.start()

    _NET_FIELDS = [("ip", "IP"), ("mask", "Маска"), ("gateway", "Шлюз"), ("dns1", "DNS1"), ("dns2", "DNS2")]

    def _open_net_settings(self, shop_num):
        dlg = QDialog(self)
        dlg.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dlg.resize(460, 420)
        dlg.setStyleSheet("QDialog{background:#0f1117;border:1px solid #2d3748;}"
                          "QScrollArea{background:transparent;border:none;}")
        outer = QVBoxLayout(dlg); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        outer.addWidget(_DialogTitleBar(dlg, "Сетевые реквизиты — магазин %s" % shop_num))
        content = QWidget()
        lay = QVBoxLayout(content); lay.setContentsMargins(14, 12, 14, 12); lay.setSpacing(8)
        outer.addWidget(content, 1)
        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background:transparent;")
        scroll.viewport().setStyleSheet("background:transparent;")
        inner = QWidget(); inner.setStyleSheet("background:transparent;")
        body = QVBoxLayout(inner); body.setContentsMargins(0, 0, 4, 0); body.setSpacing(8)
        body.addWidget(lbl("⏳ Загружаю…", "color:#475569;font-size:12px;"))
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
        foot = lbl("", "color:#475569;font-size:10px;")
        foot.setWordWrap(True)
        lay.addWidget(foot)
        brow = QHBoxLayout(); brow.setSpacing(6)
        sync_btn = QPushButton("🔄  Обновить копию сейчас")
        close_btn = QPushButton("Закрыть")
        for b in (sync_btn, close_btn):
            b.setFixedHeight(30)
            b.setStyleSheet("QPushButton{background:#1e2130;border:1px solid #2d3748;color:#cbd5e1;"
                            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
                            "QPushButton:hover{background:#2d3748;color:#fff;}"
                            "QPushButton:disabled{color:#475569;}")
        sync_btn.setToolTip("Скопировать shops_settings.xlsx на шару прямо сейчас (если у тебя есть доступ к Z:\\IT)")
        close_btn.clicked.connect(dlg.accept)
        brow.addWidget(sync_btn); brow.addStretch(); brow.addWidget(close_btn)
        lay.addLayout(brow)

        def _clear():
            while body.count():
                it = body.takeAt(0)
                if it.widget():
                    it.widget().deleteLater()

        def _field(caption, value):
            row = QHBoxLayout(); row.setSpacing(8)
            row.addWidget(lbl(caption, "color:#64748b;font-size:11px;font-weight:700;"
                                       "letter-spacing:1px;min-width:52px;"))
            row.addWidget(lbl(value or "—", "color:#f1f5f9;font-size:14px;font-weight:700;"
                                            "font-family:Consolas,monospace;"), 1)
            if value:
                cb = QPushButton("⎘"); cb.setFixedSize(24, 24); cb.setToolTip("Копировать " + value)
                cb.setStyleSheet("QPushButton{background:#2d3748;border:1px solid #475569;border-radius:4px;"
                                 "color:#94a3b8;font-size:13px;padding:0;}"
                                 "QPushButton:hover{background:#3b82f6;border-color:#3b82f6;color:#fff;}")
                cb.clicked.connect(lambda _=False, v=value, b=cb: [QApplication.clipboard().setText(v),
                                                                    self._show_copied_toast(b)])
                row.addWidget(cb)
            return row

        def _show(rows, mtime, err):
            try:
                _clear()
                if err:
                    body.addWidget(lbl("⚠️ " + err[0].upper() + err[1:], "color:#fbbf24;font-size:12px;"))
                elif not rows:
                    body.addWidget(lbl("Магазина %s нет в shops_settings.xlsx" % shop_num,
                                       "color:#94a3b8;font-size:12px;"))
                for k, rec in enumerate(rows):
                    card = QFrame()
                    card.setStyleSheet("QFrame{background:#161b27;border:1px solid #1f2937;border-radius:8px;}"
                                       "QLabel{border:none;background:transparent;}")
                    cl = QVBoxLayout(card); cl.setContentsMargins(12, 10, 12, 10); cl.setSpacing(6)
                    title = rec.get("name") or "Магазин %s" % shop_num
                    if len(rows) > 1:
                        # у повторяющихся записей отличаются роутеры — показываем, где какая
                        title += "   (запись %d из %d%s)" % (k + 1, len(rows), (" · роутер %s" % rec["router_ip"])
                                                             if rec.get("router_ip") else "")
                    cl.addWidget(lbl(title, "color:#93c5fd;font-size:12px;font-weight:700;"))
                    for f, cap in self._NET_FIELDS:
                        cl.addLayout(_field(cap, rec.get(f, "")))
                    text = "\n".join(["Магазин %s%s" % (shop_num, (" — " + rec["name"]) if rec.get("name") else "")]
                                     + ["%s: %s" % (cap, rec.get(f, "") or "—") for f, cap in self._NET_FIELDS])
                    allb = QPushButton("📋  Скопировать всё")
                    allb.setFixedHeight(26)
                    allb.setStyleSheet("QPushButton{background:#1e3a5f;border:1px solid #3b82f6;color:#bfdbfe;"
                                       "border-radius:6px;font-size:11px;font-weight:600;padding:0 10px;}"
                                       "QPushButton:hover{background:#1d4ed8;color:#fff;}")
                    allb.clicked.connect(lambda _=False, t=text, b=allb: [QApplication.clipboard().setText(t),
                                                                          self._show_copied_toast(b)])
                    cl.addWidget(allb, 0, Qt.AlignLeft)
                    body.addWidget(card)
                body.addStretch()
                foot.setText(("Копия от %s · обновляется автоматически, если исходный файл изменился"
                              % datetime.fromtimestamp(mtime).strftime("%d.%m.%Y %H:%M")) if mtime else
                             "Копия появится, когда МАоС у кого-то с доступом к %s скопирует файл" % NET_SRC_FILE)
            except RuntimeError:
                pass     # окно уже закрыли

        def _load():
            worker = NetSettingsLoadWorker(shop_num)
            thread = _SimpleWorkerThread(worker)
            worker.result.connect(_show)
            thread.finished.connect(thread.deleteLater)
            self._net_load_thread = thread
            thread.start()

        def _sync_now():
            sync_btn.setEnabled(False); sync_btn.setText("⏳  Копирую…")

            def _after(msg):
                try:
                    sync_btn.setEnabled(True); sync_btn.setText("🔄  Обновить копию сейчас")
                    foot.setText("Результат: %s" % msg)
                    _load()
                except RuntimeError:
                    pass
            if self._net_sync_busy:
                _after("копирование уже идёт, попробуй через минуту")
                return
            self._net_sync_tick(force=True, on_done=_after)
        sync_btn.clicked.connect(_sync_now)
        _load()
        dlg.exec_()

    # ── Диагностика магазина ────────────────────────────────────────────
    def eventFilter(self, obj, ev):
        if obj is getattr(self, "_card_hdr_host", None) and ev.type() in (QEvent.Resize, QEvent.Show):
            self._card_hdr_fit()
        return super().eventFilter(obj, ev)

    def _card_hdr_fit(self):
        """Кнопки шапки карточки: целиком, если помещаются рядом с заголовком, иначе — только значки."""
        btns = getattr(self, "_card_hdr_btns", None)
        if not btns:
            return
        title = self.card_title_lbl.sizeHint().width()
        need = title + sum(wd for _b, _t, wd in btns) + 8 * (len(btns) + 1)
        compact = self._card_hdr_host.width() < need
        if compact == self._card_hdr_compact:
            return
        self._card_hdr_compact = compact
        for b, text, wd in btns:
            if compact:
                num = re.search(r"\((\d+)\)", text)                # «Комментарии (3)» → «💬 3»
                b.setText(text.split()[0] + (" " + num.group(1) if num else ""))
                b.setFixedWidth(56 if num else 40)
                b.setToolTip(text.split(None, 1)[-1] + (("\n" + b.property("_tip")) if b.property("_tip") else ""))
            else:
                b.setText(text)
                b.setFixedWidth(wd)
                b.setToolTip(b.property("_tip") or "")

    def _mail_context(self):
        """Данные для подстановки в шаблоны: из карточки и списка сотрудников."""
        import getpass
        d = getattr(self, "_card_data", None) or {}
        shop = str(d.get("shop_num", "") or "")
        ctx = {"shop": shop, "city": (d.get("city") or "").strip().rstrip(","),
               "address": (d.get("address") or "").strip(), "today": datetime.now().strftime("%d.%m.%Y"),
               "user": getpass.getuser(), "admin_phone": "", "director_phone": "", "director_name": "",
               "director_email": "", "contact_phone": ""}
        for r in (self.df or []) if self.df is not None else []:
            if r.get("ID_STORE") != shop or r.get("DT_QUIT", "") != "":
                continue
            dolg = (r.get("NAME_DOLG") or "").lower()
            phone = (r.get("MOB_TEL") or "").strip()
            if "администратор" in dolg and phone and not ctx["admin_phone"]:
                ctx["admin_phone"] = phone
            if "директор" in dolg:
                if phone and not ctx["director_phone"]:
                    ctx["director_phone"] = phone
                ctx["director_name"] = ctx["director_name"] or ("%s %s" % (r.get("FAMILY", ""), r.get("NAME", ""))).strip()
                ctx["director_email"] = ctx["director_email"] or (r.get("EMAIL") or "").strip()
        if ctx["admin_phone"]:
            ctx["contact_phone"] = "Администратор: + %s" % ctx["admin_phone"]
        elif ctx["director_phone"]:
            ctx["contact_phone"] = "Директор: + %s" % ctx["director_phone"]
        ph = re.sub(r"\D", "", ctx["admin_phone"] or ctx["director_phone"])
        ctx["shop_phone"] = ("+" + ph) if ph else ""
        ctx["net"] = ""                            # реквизиты подгружаются в фоне (см. _open_mail_dialog)
        return ctx

    def _open_mail_dialog(self):
        """Письмо по шаблону: поля слева (подставлены из карточки), живой предпросмотр справа;
        «Открыть в почтовике» — готовое неотправленное письмо (.eml), «Скопировать» — таблица с оформлением."""
        if not getattr(self, "_card_data", None):
            self.show_error("Сначала загрузи карточку магазина — из неё подставятся город, адрес и телефон")
            return
        ctx = self._mail_context()
        templates = mail_load_templates()
        recent = self.config.setdefault("mail_recent", {})
        memory = self.config.setdefault("mail_memory", {})
        net_state = {"done": False, "err": ""}

        def _load_net():                                    # в фоне: копия Excel лежит на шаре
            try:
                rows, _mt, err = load_net_settings(ctx["shop"])
                net_state["text"], net_state["err"] = mail_net_text(rows), (err or ("" if rows else "магазина нет в таблице"))
            except Exception as e:
                net_state["text"], net_state["err"] = "", str(e)
            net_state["done"] = True
        if any("{net}" in str(f.get("value", "")) for t in templates for f in t.get("fields", [])):
            threading.Thread(target=_load_net, daemon=True).start()
        dlg = QDialog(self)
        dlg.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dlg.resize(1080, 720)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;}"
            "QLineEdit,QPlainTextEdit,QComboBox{background:#161b27;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;padding:4px 8px;}"
            "QLineEdit:focus,QPlainTextEdit:focus,QComboBox:focus{border-color:#3b82f6;}"
            "QLineEdit[bad=\"true\"],QPlainTextEdit[bad=\"true\"],QComboBox[bad=\"true\"]{border-color:#ef4444;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;selection-background-color:#3b82f6;}"
            "QScrollArea{background:transparent;border:none;}" + combo_arrow_css())
        outer = QVBoxLayout(dlg); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        outer.addWidget(_DialogTitleBar(dlg, "Письмо по шаблону — магазин %s" % ctx["shop"], icon="✉"))
        body = QHBoxLayout(); body.setContentsMargins(14, 12, 14, 12); body.setSpacing(14)
        outer.addLayout(body, 1)
        # ── слева: выбор шаблона и поля ──
        left = QVBoxLayout(); left.setSpacing(8)
        tpl_cb = QComboBox()
        for t in templates:
            tpl_cb.addItem(t["name"])
        last = self.config.get("mail_last_template")
        if last and tpl_cb.findText(last) >= 0:
            tpl_cb.setCurrentIndex(tpl_cb.findText(last))
        tpl_cb.setFixedHeight(32)
        left.addWidget(lbl("Шаблон", "color:#94a3b8;font-size:11px;font-weight:700;"))
        left.addWidget(tpl_cb)
        form_host = QScrollArea(); form_host.setWidgetResizable(True)
        form_host.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        left.addWidget(form_host, 1)
        body.addLayout(left, 5)
        # ── справа: адресаты, тема, предпросмотр ──
        right = QVBoxLayout(); right.setSpacing(6)
        hdr_lbl = QLabel(); hdr_lbl.setWordWrap(True); hdr_lbl.setTextFormat(Qt.RichText)
        hdr_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        hdr_lbl.setStyleSheet("color:#cbd5e1;font-size:12px;background:#161b27;border:1px solid #2d3748;"
                              "border-radius:6px;padding:8px 10px;")
        right.addWidget(hdr_lbl)
        preview = QTextBrowser()
        preview.setStyleSheet("QTextBrowser{background:#ffffff;color:#000000;border:1px solid #2d3748;border-radius:6px;}")
        right.addWidget(preview, 1)
        hint = lbl("", "color:#64748b;font-size:11px;")
        hint.setWordWrap(True)
        right.addWidget(hint)
        btns = QHBoxLayout(); btns.setSpacing(8)
        open_btn = QPushButton("✉  Открыть в почтовике")
        copy_btn = QPushButton("📋  Скопировать письмо")
        subj_btn = QPushButton("Тема")
        to_btn = QPushButton("Адреса")
        for b in (open_btn, copy_btn, subj_btn, to_btn):
            b.setFixedHeight(34)
            b.setStyleSheet("QPushButton{background:#1e2130;border:1px solid #2d3748;color:#cbd5e1;border-radius:6px;"
                            "font-size:12px;font-weight:600;padding:0 12px;}QPushButton:hover{background:#2d3748;color:#fff;}")
        open_btn.setStyleSheet("QPushButton{background:#1d4ed8;border:none;color:#fff;border-radius:6px;font-size:13px;"
                               "font-weight:700;padding:0 16px;}QPushButton:hover{background:#2563eb;}")
        subj_btn.setToolTip("Скопировать тему"); to_btn.setToolTip("Скопировать «Кому» и «Копия»")
        client_btn = QPushButton("▾")
        client_btn.setFixedSize(30, 34)
        client_btn.setToolTip("Чем открывать письмо: почтовик Windows, Outlook или своя программа (например, ExMail)")
        client_btn.setStyleSheet("QPushButton{background:#1e40af;border:none;color:#fff;border-radius:6px;font-size:14px;"
                                 "font-weight:700;padding:0;}QPushButton:hover{background:#2563eb;}")
        opn = QHBoxLayout(); opn.setSpacing(2); opn.addWidget(open_btn); opn.addWidget(client_btn)
        btns.addLayout(opn); btns.addWidget(copy_btn); btns.addStretch(); btns.addWidget(subj_btn); btns.addWidget(to_btn)

        def client_label():
            open_btn.setText("✉  Открыть в %s" % mail_client_name(self.config.get("mail_client")))

        def set_client(client):
            self.config["mail_client"] = client
            if client.get("kind") == "program":
                progs = [p for p in self.config.get("mail_client_programs", []) if p != client["path"]]
                self.config["mail_client_programs"] = ([client["path"]] + progs)[:5]
            save_config(self.config)
            client_label()
            hint.setStyleSheet("color:#94a3b8;font-size:11px;")
            hint.setText("Письма будут открываться в: %s" % mail_client_name(client).replace("почтовике",
                                                                                          "почтовике Windows по умолчанию"))

        def pick_program():
            with _faulthandler_paused():                     # окно выбора файла (COM)
                path, _f = QFileDialog.getOpenFileName(
                    dlg, "Почтовая программа", "", "Программы (*.exe *.py *.pyw *.bat *.cmd);;Все файлы (*)")
            if path:
                set_client({"kind": "program", "path": os.path.normpath(path)})

        def client_menu():
            cur = self.config.get("mail_client") or {"kind": "default"}
            menu = QMenu(dlg)
            menu.setStyleSheet("QMenu{background:#1e2130;color:#e2e8f0;border:1px solid #2d3748;}"
                               "QMenu::item{padding:6px 18px;}QMenu::item:selected{background:#3b82f6;}"
                               "QMenu::separator{height:1px;background:#2d3748;margin:4px 6px;}")
            mark = lambda on: "✓  " if on else "     "
            a = menu.addAction(mark(cur.get("kind", "default") == "default") + "Почтовик Windows по умолчанию")
            a.triggered.connect(lambda: set_client({"kind": "default"}))
            a = menu.addAction(mark(cur.get("kind") == "outlook") + "Outlook")
            a.triggered.connect(lambda: set_client({"kind": "outlook"}))
            progs = self.config.get("mail_client_programs", [])
            if progs:
                menu.addSeparator()
            for p in progs:
                c = {"kind": "program", "path": p}
                on = cur.get("kind") == "program" and cur.get("path") == p
                a = menu.addAction(mark(on) + "%s  (%s)" % (mail_client_name(c), p))
                a.triggered.connect(lambda _=False, c=c: set_client(c))
            menu.addSeparator()
            menu.addAction("     Выбрать программу…").triggered.connect(pick_program)
            menu.exec_(client_btn.mapToGlobal(QPoint(0, client_btn.height())))

        client_btn.clicked.connect(client_menu)
        client_label()
        right.addLayout(btns)
        body.addLayout(right, 6)
        st = {"tpl": None, "widgets": {}}

        def raw_value(w):
            if isinstance(w, QPlainTextEdit):
                return w.toPlainText()
            if isinstance(w, QComboBox):
                return w.currentText()
            if isinstance(w, QLineEdit):
                return w.text()
            return w.property("value") or ""

        def values():
            return {f["key"]: mail_field_value(f, raw_value(st["widgets"][f["key"]])) for f in st["tpl"]["fields"]}

        def refresh():
            tpl = st["tpl"]
            vals = values()
            subject, html, _plain = mail_render(tpl, vals)
            import html as _h
            to, cc = mail_recipients(tpl, vals)
            hdr_lbl.setText("<b>Кому:</b> %s<br><b>Копия:</b> %s<br><b>Тема:</b> %s" % (
                _h.escape("; ".join(to)) or "—", _h.escape("; ".join(cc)) or "—", _h.escape(subject) or "—"))
            bar = preview.verticalScrollBar().value()
            preview.setHtml(html)
            preview.verticalScrollBar().setValue(bar)
            for f in tpl["fields"]:
                w = st["widgets"][f["key"]]
                if isinstance(w, (QLineEdit, QPlainTextEdit, QComboBox)) and w.property("bad"):
                    if raw_value(w).strip():
                        w.setProperty("bad", False); w.style().unpolish(w); w.style().polish(w)

        def set_value(w, v):
            if isinstance(w, QPlainTextEdit):
                w.setPlainText(v)
            elif isinstance(w, QComboBox):
                k = w.findText(v)
                if k >= 0:
                    w.setCurrentIndex(k)
                else:
                    w.setCurrentText(v)
            elif isinstance(w, QLineEdit):
                w.setText(v)

        def apply_rules(*_a):
            """Правила шаблона: «если в поле when есть слово из match — поле set = to».
            Когда условие перестало выполняться, поле возвращается к значению, которое было до правила
            (если его с тех пор не меняли вручную)."""
            for n, rule in enumerate(st["tpl"].get("rules", [])):
                src_w = st["widgets"].get(rule.get("when"))
                dst_w = st["widgets"].get(rule.get("set"))
                if src_w is None or dst_w is None:
                    continue
                v = raw_value(src_w).lower()
                hit = any(str(k).lower() in v for k in rule.get("match", []))
                cur = raw_value(dst_w)
                if hit and n not in st["auto"]:
                    if cur != rule.get("to"):
                        st["auto"][n] = cur
                        set_value(dst_w, rule.get("to", ""))
                elif not hit and n in st["auto"]:
                    prev = st["auto"].pop(n)
                    if cur == rule.get("to"):
                        set_value(dst_w, prev)

        def defaults_for(tpl):
            """Значения по умолчанию: подстановки из карточки, затем запомненное (remember_by)."""
            mem = memory.get(tpl["name"], {})
            out = {f["key"]: mail_fill(f.get("value", ""), ctx).strip().strip(",").strip() for f in tpl["fields"]}
            for _pass in (1, 2):                       # «договор по почте», а «почта по магазину» — два шага
                for f in tpl["fields"]:
                    by = f.get("remember_by")
                    if by:
                        saved = mem.get(f["key"], {}).get(out.get(by, "").strip())
                        if saved:
                            out[f["key"]] = saved
            return out

        def on_dep_changed(src_key):
            """Сменили почту провайдера — подставить запомненный для неё договор (если поле не правили)."""
            mem = memory.get(st["tpl"]["name"], {})
            byv = raw_value(st["widgets"][src_key]).strip()
            for f in st["tpl"]["fields"]:
                if f.get("remember_by") != src_key:
                    continue
                w = st["widgets"][f["key"]]
                saved = mem.get(f["key"], {}).get(byv, "")
                cur = raw_value(w).strip()
                # подставленное программой (не вписанное вручную) заменяем — в том числе пустым:
                # договор одного провайдера не должен уйти другому
                if not cur or cur == st["autofill"].get(f["key"]):
                    set_value(w, saved)
                    st["autofill"][f["key"]] = saved

        def apply_net():
            """Реквизиты из Excel прочитались — подставить в поля с {net}, если их ещё не правили."""
            for f in (st["tpl"] or {}).get("fields", []):
                if "{net}" not in str(f.get("value", "")):
                    continue
                w = st["widgets"].get(f["key"])
                if w is None:
                    continue
                new = mail_fill(f["value"], ctx).strip()
                cur = raw_value(w).strip()
                if not cur or cur == st["autofill"].get(f["key"], ""):
                    set_value(w, new)
                    st["autofill"][f["key"]] = new
                if isinstance(w, QPlainTextEdit):
                    w.setPlaceholderText(f.get("placeholder", "") if not net_state.get("err")
                                         else "реквизиты не найдены (%s) — впиши вручную" % net_state["err"])

        def build(i):
            tpl = templates[i]
            st["tpl"] = tpl
            st["widgets"] = {}
            st["autofill"] = {}
            defs = defaults_for(tpl)
            form = QWidget(); form.setStyleSheet("background:transparent;")
            fl = QVBoxLayout(form); fl.setContentsMargins(0, 0, 8, 0); fl.setSpacing(4)
            for f in tpl["fields"]:
                cap = f["label"] + (" *" if f.get("required") else "")
                fl.addWidget(lbl(cap, "color:%s;font-size:11px;font-weight:600;margin-top:4px;"
                                      % ("#f87171" if f.get("red") else "#94a3b8")))
                default = defs.get(f["key"], "")
                st["autofill"][f["key"]] = default
                kind = f.get("kind", "text")
                if kind == "fixed":
                    w = lbl(default or "—", "color:#e2e8f0;font-size:12px;padding:4px 2px;")
                    w.setProperty("value", default)
                elif kind == "multiline":
                    w = QPlainTextEdit(default); w.setFixedHeight(96)
                    w.setPlaceholderText(f.get("placeholder", ""))
                    if "{net}" in str(f.get("value", "")) and not net_state.get("done"):
                        w.setPlaceholderText("⏳ загружаю сетевые реквизиты из таблицы…")
                    w.textChanged.connect(refresh)
                    if f.get("append"):
                        fl.addWidget(w)
                        w2 = lbl("+ к тексту добавится: " + f["append"].split("\n")[0][:70] + "…",
                                 "color:#475569;font-size:10px;")
                        w2.setToolTip(f["append"])
                        st["widgets"][f["key"]] = w
                        fl.addWidget(w2)
                        continue
                elif kind == "choice" or f.get("history") or f.get("options") or f.get("groups"):
                    w = QComboBox(); w.setEditable(kind != "choice"); w.setFixedHeight(30)
                    w.setMaxVisibleItems(24)
                    # оформление прямо списку: всплывающий список — отдельное окно и стиль диалога не наследует
                    w.view().setStyleSheet("QAbstractItemView{background:#1e2130;color:#e2e8f0;border:1px solid #2d3748;"
                                           "selection-background-color:#3b82f6;selection-color:#ffffff;outline:none;}")
                    w.view().window().setStyleSheet("background:#1e2130;border:1px solid #2d3748;")
                    if f.get("groups"):                          # только список шаблона, без истории
                        for gname, items in f["groups"]:
                            if w.count():
                                w.insertSeparator(w.count())
                            w.addItem("— %s —" % gname)
                            it = w.model().item(w.count() - 1)
                            it.setEnabled(False)                    # заголовок группы — не выбирается
                            fnt = it.font(); fnt.setBold(True); it.setFont(fnt)
                            it.setForeground(QColor("#60a5fa"))
                            w.addItems(items)
                    else:
                        opts = list(dict.fromkeys(list(recent.get(f["key"], [])) + list(f.get("options", []))))
                        w.addItems(opts)
                        if f.get("history") and not f.get("options"):
                            w.setCurrentIndex(-1)                   # история — подсказкой, не выбором по умолчанию
                    if kind == "choice":
                        if default and w.findText(default) >= 0:
                            w.setCurrentIndex(w.findText(default))
                        w.currentIndexChanged.connect(refresh)
                    else:
                        w.setCurrentText(default)
                        w.lineEdit().setPlaceholderText(f.get("placeholder", ""))
                        w.currentTextChanged.connect(refresh)
                else:
                    w = QLineEdit(default); w.setFixedHeight(30)
                    w.setPlaceholderText(f.get("placeholder", ""))
                    w.textChanged.connect(refresh)
                st["widgets"][f["key"]] = w
                fl.addWidget(w)
            fl.addStretch()
            for f in tpl["fields"]:                         # зависимые поля (договор ← почта провайдера)
                if any(g.get("remember_by") == f["key"] for g in tpl["fields"]):
                    w = st["widgets"][f["key"]]
                    sig = w.currentTextChanged if isinstance(w, QComboBox) else getattr(w, "textChanged", None)
                    if sig is not None:
                        sig.connect(lambda *_a, k=f["key"]: on_dep_changed(k))
            st["auto"] = {}
            for rule in tpl.get("rules", []):
                src_w = st["widgets"].get(rule.get("when"))
                if isinstance(src_w, QComboBox):
                    src_w.currentTextChanged.connect(apply_rules)
                elif isinstance(src_w, QLineEdit):
                    src_w.textChanged.connect(apply_rules)
            old = form_host.takeWidget()
            if old is not None:
                old.deleteLater()
            form_host.setWidget(form)
            refresh()
            first = next((st["widgets"][f["key"]] for f in tpl["fields"]
                          if f.get("required") and not raw_value(st["widgets"][f["key"]]).strip()), None)
            if first is not None:
                QTimer.singleShot(0, first.setFocus)

        def check():
            """Обязательные поля заполнены? Пустые подсвечиваются красным."""
            bad = []
            for f in st["tpl"]["fields"]:
                w = st["widgets"][f["key"]]
                v = raw_value(w).strip()
                wrong_mail = f.get("email") and v and not all(
                    re.search(r"[^@\s<>]+@[^@\s<>]+\.[^@\s<>]+", p) for p in re.split(r"[;,]", v) if p.strip())
                if (f.get("required") and not v) or wrong_mail:
                    bad.append(f["label"] + (" (не похоже на адрес почты)" if wrong_mail else ""))
                    w.setProperty("bad", True); w.style().unpolish(w); w.style().polish(w)
            if bad:
                hint.setStyleSheet("color:#f87171;font-size:11px;")
                hint.setText("Заполни: " + ", ".join(bad))
                st["widgets"][next(f["key"] for f in st["tpl"]["fields"] if bad[0].startswith(f["label"]))].setFocus()
                return False
            return True

        def remember():
            for f in st["tpl"]["fields"]:
                if f.get("history"):
                    v = raw_value(st["widgets"][f["key"]]).strip()
                    if v:
                        lst = [x for x in recent.get(f["key"], []) if x != v]
                        recent[f["key"]] = ([v] + lst)[:15]
            mem = memory.setdefault(st["tpl"]["name"], {})
            for f in st["tpl"]["fields"]:
                by = f.get("remember_by")
                if by:
                    byv = raw_value(st["widgets"][by]).strip()
                    v = raw_value(st["widgets"][f["key"]]).strip()
                    if byv and v:
                        mem.setdefault(f["key"], {})[byv] = v
            self.config["mail_last_template"] = st["tpl"]["name"]
            vals = values()
            if str(vals.get("sd_id", "")).strip():         # для будущей эскалации: что и кому отправляли
                to_, cc_ = mail_recipients(st["tpl"], vals)
                sent = self.config.setdefault("mail_sent", {})
                sent[str(vals["sd_id"]).strip()] = {
                    "tpl": st["tpl"]["name"], "values": vals, "to": to_, "cc": cc_,
                    "subject": mail_render(st["tpl"], vals)[0], "date": datetime.now().strftime("%d.%m.%Y %H:%M")}
                for k in list(sent)[:-300]:
                    sent.pop(k, None)
            save_config(self.config)

        def do_open():
            if not check():
                return
            subject, html, plain = mail_render(st["tpl"], values())
            try:
                import tempfile
                folder = os.path.join(tempfile.gettempdir(), "MAoS_mail")
                os.makedirs(folder, exist_ok=True)
                safe = re.sub(r'[\\/:*?"<>|]+', "_", subject)[:80] or "Письмо"
                path = os.path.join(folder, safe + ".eml")
                with open(path, "wb") as fh:
                    fh.write(mail_build_eml(st["tpl"], subject, html, plain, values()))
                client = self.config.get("mail_client") or {"kind": "default"}
                mail_open_eml(path, client)
                remember()
                hint.setStyleSheet("color:#86efac;font-size:11px;")
                hint.setText("✅ Письмо открыто в %s — проверь и нажми «Отправить». "
                             "Если открылось не для редактирования, нажми «Скопировать письмо» и вставь в новое письмо."
                             % mail_client_name(client))
            except Exception as e:
                logging.error("Письмо по шаблону: %s", e)
                hint.setStyleSheet("color:#f87171;font-size:11px;")
                hint.setText("Не удалось открыть письмо (%s). Выбери другой почтовик кнопкой «▾» "
                             "или нажми «Скопировать письмо» и вставь в новое письмо." % e)

        def do_copy():
            if not check():
                return
            subject, html, plain = mail_render(st["tpl"], values())
            md = QMimeData(); md.setHtml(html); md.setText(plain)
            QApplication.clipboard().setMimeData(md)
            remember()
            hint.setStyleSheet("color:#86efac;font-size:11px;")
            hint.setText("📋 Таблица скопирована с оформлением — вставь её в новое письмо (Ctrl+V). "
                         "Тему и адреса можно скопировать кнопками справа.")

        def copy_text(text, what):
            QApplication.clipboard().setText(text)
            hint.setStyleSheet("color:#86efac;font-size:11px;")
            hint.setText("📋 %s скопирована" % what if what == "Тема" else "📋 %s скопированы" % what)

        open_btn.clicked.connect(do_open)
        copy_btn.clicked.connect(do_copy)
        subj_btn.clicked.connect(lambda: copy_text(mail_render(st["tpl"], values())[0], "Тема"))
        to_btn.clicked.connect(lambda: copy_text("Кому: %s\nКопия: %s" % tuple(
            "; ".join(x) for x in mail_recipients(st["tpl"], values())), "Адреса"))
        tpl_cb.currentIndexChanged.connect(build)
        build(tpl_cb.currentIndex())

        net_timer = QTimer(dlg); net_timer.setInterval(150)

        def _net_poll():
            if net_state.get("done"):
                net_timer.stop()
                ctx["net"] = net_state.get("text", "")
                apply_net()
                refresh()
        net_timer.timeout.connect(_net_poll)
        if any("{net}" in str(f.get("value", "")) for t in templates for f in t["fields"]):
            # реквизиты могли прочитаться мгновенно (таблица уже в памяти — например, после «Сетевых
            # реквизитов» в карточке): тогда подставляем сразу, иначе ждём фоновое чтение
            if net_state.get("done"):
                _net_poll()
            else:
                net_timer.start()
        if not ctx["contact_phone"]:
            hint.setText("Телефон администратора не найден в списке сотрудников — впиши вручную.")
        self._mail_dlg = dlg
        dlg.exec_()

    def _open_diag_dialog(self):
        d = getattr(self, "_card_data", None)
        if not d:
            self.show_error("Сначала загрузи карточку магазина")
            return
        import getpass
        shop = d.get("shop_num", "")
        dlg = QDialog(self)
        dlg.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dlg.resize(620, 520)
        dlg.setStyleSheet("QDialog{background:#0f1117;border:1px solid #2d3748;}QScrollArea{background:transparent;border:none;}")
        outer = QVBoxLayout(dlg); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        outer.addWidget(_DialogTitleBar(dlg, "Диагностика — магазин %s" % shop))
        content = QWidget(); lay = QVBoxLayout(content); lay.setContentsMargins(14, 12, 14, 12); lay.setSpacing(6)
        outer.addWidget(content, 1)
        addr = ", ".join(filter(None, [d.get("city", ""), d.get("address", "")]))
        lay.addWidget(lbl(addr or " ", "color:#94a3b8;font-size:12px;"))
        body = QVBoxLayout(); body.setSpacing(4)
        lay.addLayout(body, 1)
        btns = QHBoxLayout(); btns.setSpacing(6)
        copy_btn, again_btn, close_btn = QPushButton("📋  Скопировать отчёт"), QPushButton("🔄  Повторить"), QPushButton("Закрыть")
        for b in (copy_btn, again_btn, close_btn):
            b.setFixedHeight(30)
            b.setStyleSheet("QPushButton{background:#1e2130;border:1px solid #2d3748;color:#cbd5e1;border-radius:6px;"
                            "font-size:12px;font-weight:600;padding:0 12px;}QPushButton:hover{background:#2d3748;color:#fff;}"
                            "QPushButton:disabled{color:#475569;}")
        copy_btn.setEnabled(False)
        btns.addWidget(copy_btn); btns.addWidget(again_btn); btns.addStretch(); btns.addWidget(close_btn)
        lay.addLayout(btns)
        close_btn.clicked.connect(dlg.accept)
        report = {"text": ""}
        icons = {"ok": "✅", "warn": "⚠️", "fail": "❌"}
        colors = {"ok": "#86efac", "warn": "#fde68a", "fail": "#fca5a5"}

        def _clear():
            while body.count():
                it = body.takeAt(0)
                if it.widget():
                    it.widget().hide()
                    it.widget().deleteLater()

        def _show(rows, extra):
            try:
                _clear()
                for r in rows:
                    row = QFrame()
                    row.setStyleSheet("QFrame{background:#161b27;border:1px solid #1f2937;border-radius:6px;}"
                                      "QLabel{border:none;background:transparent;}")
                    rl = QHBoxLayout(row); rl.setContentsMargins(10, 5, 10, 5); rl.setSpacing(8)
                    rl.addWidget(lbl(icons[r["st"]], "font-size:13px;"))
                    nm = lbl(r["name"], "color:#e2e8f0;font-size:12px;font-weight:700;"); nm.setFixedWidth(190)
                    rl.addWidget(nm)
                    ipl = lbl(r["ip"], "color:#94a3b8;font-size:12px;font-family:Consolas,monospace;"); ipl.setFixedWidth(110)
                    rl.addWidget(ipl)
                    rl.addWidget(lbl(r["detail"], "color:%s;font-size:12px;" % colors[r["st"]]), 1)
                    body.addWidget(row)
                for key, title in (("last_drop", "Последний обрыв связи"), ("last_comment", "Последний комментарий")):
                    if extra.get(key):
                        t = lbl("%s: %s" % (title, extra[key]), "color:#94a3b8;font-size:11px;")
                        t.setWordWrap(True)
                        body.addWidget(t)
                body.addStretch()
                fails = sum(1 for r in rows if r["st"] == "fail")
                warns = sum(1 for r in rows if r["st"] == "warn")
                head = ("Диагностика магазина %s%s — %s, %s" % (shop, (" (%s)" % addr) if addr else "",
                        datetime.now().strftime("%d.%m.%Y %H:%M"), getpass.getuser()))
                lines = [head, "Итог: %s" % ("всё отвечает" if not fails and not warns else
                                             "не отвечает: %d, с проблемами: %d" % (fails, warns))]
                lines += ["%s %s %s: %s" % (icons[r["st"]], r["name"], r["ip"], r["detail"]) for r in rows]
                lines += ["%s: %s" % (t, extra[k]) for k, t in (("last_drop", "Последний обрыв связи"),
                                                               ("last_comment", "Последний комментарий")) if extra.get(k)]
                report["text"] = "\n".join(lines)
                copy_btn.setEnabled(True); again_btn.setEnabled(True)
            except RuntimeError:
                pass

        def _run():
            again_btn.setEnabled(False); copy_btn.setEnabled(False)
            _clear(); body.addWidget(lbl("⏳ Проверяю: пинг всех адресов (по 4 пакета) и порты роутера…",
                                         "color:#94a3b8;font-size:12px;"))
            worker = ShopDiagWorker(d)
            thread = _SimpleWorkerThread(worker)
            worker.result.connect(_show)
            thread.finished.connect(thread.deleteLater)
            self._diag_thread = thread
            thread.start()
        copy_btn.clicked.connect(lambda: [QApplication.clipboard().setText(report["text"]), self._show_copied_toast(copy_btn)])
        again_btn.clicked.connect(_run)
        _run()
        dlg.exec_()

    # ── Проблемные магазины ─────────────────────────────────────────────
    def _open_problem_shops(self):
        dlg = QDialog(self)
        dlg.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dlg.resize(860, 600)
        dlg.setStyleSheet("QDialog{background:#0f1117;border:1px solid #2d3748;}")
        outer = QVBoxLayout(dlg); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        outer.addWidget(_DialogTitleBar(dlg, "Проблемные магазины"))
        content = QWidget(); lay = QVBoxLayout(content); lay.setContentsMargins(14, 12, 14, 12); lay.setSpacing(8)
        outer.addWidget(content, 1)
        top = QHBoxLayout(); top.setSpacing(6)
        period_btns = {}
        for days, text in ((1, "Сутки"), (7, "Неделя"), (30, "Месяц")):
            b = QPushButton(text); b.setCheckable(True); b.setFixedHeight(28)
            b.setStyleSheet("QPushButton{background:#1e2130;border:none;color:#94a3b8;border-radius:6px;font-size:12px;"
                            "font-weight:600;padding:0 12px;}QPushButton:hover{background:#2d3748;color:#fff;}"
                            "QPushButton:checked{background:#1e3a5f;border:1px solid #3b82f6;color:#93c5fd;}")
            top.addWidget(b); period_btns[days] = b
        info = lbl("", "color:#94a3b8;font-size:12px;")
        top.addWidget(info, 1)
        lay.addLayout(top)
        t = QTableWidget()
        t.setColumnCount(7)
        t.setHorizontalHeaderLabels(["#", "Магазин", "Обрывов связи", "Простой", "Комментариев", "Смотрели (чел.)", "Последнее событие"])
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        t.setShowGrid(False)
        hh = t.horizontalHeader()
        for c, wdt in ((0, 40), (2, 110), (3, 100), (4, 110), (5, 120), (6, 140)):
            hh.setSectionResizeMode(c, QHeaderView.Fixed); t.setColumnWidth(c, wdt)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        t.setStyleSheet(
            "QTableWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;font-size:12px;}"
            "QTableWidget::item{padding:4px 6px;border-bottom:1px solid #161b27;}"
            "QTableWidget::item:selected{background:#1e3a5f;color:#fff;}"
            "QHeaderView::section{background:#1e2130;color:#94a3b8;font-size:11px;font-weight:600;padding:6px;"
            "border:none;border-bottom:1px solid #2d3748;}")
        lay.addWidget(t, 1)
        lay.addWidget(lbl("Обрывы связи и простой — по наблюдениям из открытых карточек (хронология). Двойной клик — открыть "
                          "карточку магазина. 🔴 — связь пропала в последний час и ещё не вернулась.",
                          "color:#475569;font-size:10px;"))

        def _fmt_dur(sec):
            sec = int(sec)
            if sec < 60:
                return "—" if sec == 0 else "<1 мин"
            h, m = divmod(sec // 60, 60)
            return ("%d ч %02d мин" % (h, m)) if h else ("%d мин" % m)

        def _show(rows, err):
            try:
                if err:
                    info.setText("⚠️ Не удалось прочитать данные: %s" % err)
                else:
                    info.setText("Магазинов с событиями: %d" % len(rows))
                t.setRowCount(len(rows))
                for i, r in enumerate(rows):
                    vals = [str(i + 1), ("🔴 " if r["down_now"] else "") + r["shop"], str(r["downs"]), _fmt_dur(r["downtime"]),
                            str(r["comments"]), str(r["viewers"]),
                            r["last"].strftime("%d.%m %H:%M") if r["last"] else "—"]
                    for c, v in enumerate(vals):
                        it = QTableWidgetItem(v)
                        it.setData(Qt.UserRole, r["shop"])
                        if c != 1:
                            it.setTextAlignment(Qt.AlignCenter)
                        else:
                            f = it.font(); f.setBold(True); it.setFont(f)
                        if c == 2 and r["downs"] >= 5:
                            it.setForeground(QColor("#f87171"))
                        t.setItem(i, c, it)
            except RuntimeError:
                pass

        def _load(days):
            for dd, b in period_btns.items():
                b.setChecked(dd == days)
            info.setText("⏳ Собираю данные хронологии всех магазинов…")
            worker = ProblemShopsWorker(days)
            thread = _SimpleWorkerThread(worker)
            worker.result.connect(_show)
            thread.finished.connect(thread.deleteLater)
            self._problem_thread = thread
            thread.start()

        def _open(item):
            shop = item.data(Qt.UserRole)
            if shop:
                dlg.accept()
                self._tab_by_label("Карточка")
                self.shop_input.setText(str(shop))
                self.search()
        t.itemDoubleClicked.connect(_open)
        for days, b in period_btns.items():
            b.clicked.connect(lambda _=False, dd=days: _load(dd))
        _load(7)
        dlg.exec_()

    # ── Хронология магазина ─────────────────────────────────────────────
    def _timeline_log_event(self, shop_num, etype, text):
        if not feature_on("timeline"):
            return
        worker = ShopEventAddWorker(shop_num, etype, text)
        thread = _SimpleWorkerThread(worker)
        thread.finished.connect(thread.deleteLater)
        self._timeline_add_thread = thread
        thread.start()

    def _timeline_log_view(self, shop_num):
        last = self.__dict__.setdefault("_tl_view_last", {})
        now = time.time()
        if now - last.get(str(shop_num), 0) < SHOP_VIEW_LOG_SEC:
            return
        last[str(shop_num)] = now
        self._timeline_log_event(shop_num, "view", "открыл карточку")

    def _card_ping_track(self, res):
        """Пишет в хронологию смену доступности адресов карточки. Смена считается
        настоящей, только если подтвердилась двумя проверками подряд — так одиночная
        потеря пакета не превращается в «пропала связь». Начальное состояние при
        открытии карточки событием не считается."""
        shop = getattr(self, "_card_current_shop", None)
        st = self.__dict__.setdefault("_card_ping_state", {})
        names = getattr(self, "_card_ping_names", {})
        for ip, ok in res.items():
            s = st.get(ip)
            if s is None:
                st[ip] = {"conf": ok, "cand": ok, "n": 0}
                continue
            if ok == s["conf"]:
                s["cand"], s["n"] = ok, 0
                continue
            s["n"] = s["n"] + 1 if s["cand"] == ok else 1
            s["cand"] = ok
            if s["n"] >= 2:
                s["conf"], s["n"] = ok, 0
                if shop:
                    self._timeline_log_event(shop, "ping_up" if ok else "ping_down",
                                             "%s — %s" % (names.get(ip, "адрес"), ip))

    _TL_FILTERS = [("all", "Всё"), ("comment", "💬  Комментарии"), ("ping", "📡  Связь"), ("view", "👁  Просмотры")]

    def _open_timeline_dialog(self):
        shop_num = getattr(self, "_card_current_shop", "") or ""
        if not shop_num:
            self.show_error("Сначала загрузи карточку магазина")
            return
        dlg = QDialog(self)
        dlg.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dlg.resize(600, 640)
        dlg.setStyleSheet("QDialog{background:#0f1117;border:1px solid #2d3748;}"
                          "QScrollArea{background:transparent;border:none;}")
        outer = QVBoxLayout(dlg); outer.setContentsMargins(0, 0, 0, 0); outer.setSpacing(0)
        outer.addWidget(_DialogTitleBar(dlg, "Хронология — магазин %s" % shop_num))
        content = QWidget()
        lay = QVBoxLayout(content); lay.setContentsMargins(14, 12, 14, 14); lay.setSpacing(8)
        outer.addWidget(content, 1)

        self._tl_now_lbl = lbl("", "color:#fbbf24;font-size:12px;font-weight:600;")
        self._tl_now_lbl.setWordWrap(True)
        self._tl_now_lbl.hide()
        lay.addWidget(self._tl_now_lbl)

        frow = QHBoxLayout(); frow.setSpacing(6)
        self._tl_filter_btns = {}
        for key, text in self._TL_FILTERS:
            b = QPushButton(text)
            b.setCheckable(True); b.setFixedHeight(28)
            b.setStyleSheet(
                "QPushButton{background:#1e2130;border:none;color:#94a3b8;border-radius:6px;"
                "font-size:12px;font-weight:600;padding:0 12px;}"
                "QPushButton:hover{background:#2d3748;color:#fff;}"
                "QPushButton:checked{background:#1e3a5f;border:1px solid #3b82f6;color:#93c5fd;}")
            b.clicked.connect(lambda _=False, k=key: self._tl_set_filter(k))
            frow.addWidget(b)
            self._tl_filter_btns[key] = b
        frow.addStretch()
        lay.addLayout(frow)

        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background:transparent;")
        scroll.viewport().setStyleSheet("background:transparent;")
        inner = QWidget(); inner.setStyleSheet("background:transparent;")
        self._tl_list_lay = QVBoxLayout(inner)
        self._tl_list_lay.setContentsMargins(0, 0, 4, 0); self._tl_list_lay.setSpacing(4)
        self._tl_list_lay.addWidget(lbl("⏳ Загружаю хронологию…", "color:#475569;font-size:11px;"))
        self._tl_list_lay.addStretch()
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)
        lay.addWidget(lbl("Связь отмечается, пока у кого-нибудь открыта карточка магазина. "
                          "Хранится %d дней." % SHOP_EVENTS_KEEP_DAYS, "color:#475569;font-size:10px;"))

        self._tl_items, self._tl_shop, self._tl_filter = [], shop_num, "all"
        self._tl_set_filter("all", render=False)
        worker = ShopTimelineLoadWorker(shop_num)
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(lambda comments, events, sn=shop_num: self._tl_loaded(sn, comments, events))
        thread.finished.connect(thread.deleteLater)
        self._tl_thread = thread
        thread.start()
        dlg.exec_()

    def _tl_loaded(self, shop_num, comments, events):
        import getpass
        items = []
        for c in comments:
            try:
                dt = datetime.strptime(c.get("ts", ""), "%Y-%m-%dT%H:%M:%S")
            except Exception:
                continue
            items.append({"dt": dt, "kind": "comment", "user": c.get("author", "?"),
                          "text": (c.get("text") or "").strip(), "photos": c.get("photos") or []})
        for e in events:
            kind = {"view": "view", "ping_down": "ping", "ping_up": "ping"}.get(e.get("type"))
            if kind:
                items.append({"dt": e["_dt"], "kind": kind, "type": e.get("type"),
                              "user": e.get("user", "?"), "text": e.get("text", "")})
        items.sort(key=lambda it: it["dt"], reverse=True)
        self._tl_items = items
        # кто ещё сейчас смотрит этот магазин (последние 30 минут, кроме меня)
        me = getpass.getuser().lower()
        recent = {}
        for it in items:
            if it["kind"] == "view" and it["user"].lower() != me and \
                    (datetime.now() - it["dt"]).total_seconds() < SHOP_VIEW_LOG_SEC:
                recent.setdefault(it["user"], it["dt"])
        try:
            if recent:
                self._tl_now_lbl.setText("👀  За последние 30 минут карточку открывали: " + ", ".join(
                    "%s (%s)" % (u, d.strftime("%H:%M")) for u, d in recent.items()) + " — возможно, магазином уже занимаются")
                self._tl_now_lbl.show()
            self._tl_render()
        except RuntimeError:
            pass   # окно уже закрыли

    def _tl_set_filter(self, key, render=True):
        self._tl_filter = key
        for k, b in self._tl_filter_btns.items():
            b.setChecked(k == key)
        if render:
            self._tl_render()

    def _tl_render(self):
        lay = self._tl_list_lay
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        items = [it for it in self._tl_items if self._tl_filter in ("all", it["kind"])][:400]
        if not items:
            lay.addWidget(lbl("Пока пусто" if not self._tl_items else "Нет событий этого типа",
                              "color:#475569;font-size:12px;padding:8px 0;"))
        today = datetime.now().date()
        day = None
        for it in items:
            d = it["dt"].date()
            if d != day:
                day = d
                title = "Сегодня" if d == today else ("Вчера" if (today - d).days == 1 else d.strftime("%d.%m.%Y"))
                lay.addWidget(lbl(title, "color:#64748b;font-size:11px;font-weight:700;"
                                         "letter-spacing:1px;padding:8px 0 2px 0;"))
            if it["kind"] == "comment":
                icon, color = "💬", "#e2e8f0"
            elif it["kind"] == "view":
                icon, color = "👁", "#64748b"
            else:
                icon, color = ("🔴", "#fca5a5") if it.get("type") == "ping_down" else ("🟢", "#86efac")
            row = QFrame()
            row.setStyleSheet("QFrame{background:#161b27;border:1px solid #1f2937;border-radius:6px;}"
                              "QLabel{border:none;background:transparent;}")
            rl = QHBoxLayout(row); rl.setContentsMargins(10, 6, 10, 6); rl.setSpacing(10)
            rl.addWidget(lbl(it["dt"].strftime("%H:%M"), "color:#64748b;font-size:11px;font-family:Consolas,monospace;"),
                         0, Qt.AlignTop)
            rl.addWidget(lbl(icon, "font-size:13px;"), 0, Qt.AlignTop)
            body = QVBoxLayout(); body.setSpacing(2)
            if it["kind"] == "comment":
                body.addWidget(lbl(it["user"], "color:#93c5fd;font-size:11px;font-weight:700;"))
                if it["text"]:
                    t = lbl(it["text"], "color:%s;font-size:12px;" % color)
                    t.setWordWrap(True); t.setTextInteractionFlags(Qt.TextSelectableByMouse)
                    body.addWidget(t)
                if it["photos"]:
                    pb = QPushButton("📷  %d фото" % len(it["photos"]))
                    pb.setFixedHeight(22); pb.setCursor(Qt.PointingHandCursor)
                    pb.setStyleSheet("QPushButton{background:#1e2130;border:1px solid #2d3748;color:#94a3b8;"
                                     "border-radius:5px;font-size:11px;padding:0 8px;}"
                                     "QPushButton:hover{background:#2d3748;color:#fff;}")
                    pb.clicked.connect(lambda _=False, ps=it["photos"], sn=self._tl_shop:
                                       ShopPhotoViewer(self, sn, ps, 0).exec_())
                    body.addWidget(pb, 0, Qt.AlignLeft)
            elif it["kind"] == "view":
                body.addWidget(lbl("%s открыл карточку" % it["user"], "color:%s;font-size:12px;" % color))
            else:
                what = "Пропала связь" if it.get("type") == "ping_down" else "Связь восстановилась"
                body.addWidget(lbl("%s: %s" % (what, it["text"]), "color:%s;font-size:12px;font-weight:600;" % color))
                body.addWidget(lbl("заметил %s" % it["user"], "color:#475569;font-size:10px;"))
            rl.addLayout(body, 1)
            lay.addWidget(row)
        lay.addStretch()

    def _check_comments_badge(self, shop_num):
        """Проверяет в фоне, есть ли уже комментарии к магазину, и если да —
        подсвечивает кнопку «Комментарии», чтобы было видно не открывая окно."""
        worker = ShopCommentsLoadWorker(shop_num)
        thread = _SimpleWorkerThread(worker)
        def _done(comments, sn=shop_num):
            # Мог уже открыть другой магазин, пока грузилось
            if getattr(self, "_card_current_shop", None) != sn:
                return
            self._set_comments_badge(len(comments))
        worker.result.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._comments_badge_thread = thread
        thread.start()

    def _set_comments_badge(self, count):
        full = "💬  Комментарии (%d)" % count if count > 0 else "💬  Комментарии"
        btns = getattr(self, "_card_hdr_btns", None)
        if btns:                               # шапка в компактном режиме — запоминаем полный текст, показываем значок
            self._card_hdr_btns = [(b, full if b is self.card_comments_btn else t, wd) for b, t, wd in btns]
        if getattr(self, "_card_hdr_compact", False):
            self.card_comments_btn.setText("💬 %d" % count if count > 0 else "💬")
            self.card_comments_btn.setToolTip(full.split(None, 1)[-1])
        if count > 0 and not getattr(self, "_card_hdr_compact", False):
            self.card_comments_btn.setText(full)
        if count > 0:
            self.card_comments_btn.setStyleSheet(
                "QPushButton{background:#78350f;border:1px solid #fbbf24;color:#fde68a;"
                "border-radius:6px;font-size:12px;font-weight:700;padding:0 12px;}"
                "QPushButton:hover{background:#92400e;color:#fff;}"
            )
        else:
            if not getattr(self, "_card_hdr_compact", False):
                self.card_comments_btn.setText(full)
            self.card_comments_btn.setStyleSheet(
                "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
                "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
                "QPushButton:hover{background:#2d3748;color:#fff;border-color:#3b82f6;}"
            )

    def _open_comments_dialog(self):
        """Комментарии магазина — отдельное окно по кнопке рядом с «Обновить»,
        а не в самом низу скролла карточки."""
        shop_num = getattr(self, "_card_current_shop", "") or self.shop_input.text().strip().split()[:1]
        if isinstance(shop_num, list):
            shop_num = shop_num[0] if shop_num else ""
        if not shop_num:
            self.show_error("Сначала загрузи карточку магазина")
            return

        accent = self.config.get("accent", "#3b82f6")

        dlg = QDialog(self)
        dlg.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dlg.resize(520, 600)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;}"
            "QScrollArea{background:transparent;border:none;}"
        )
        outer_lay = QVBoxLayout(dlg); outer_lay.setContentsMargins(0, 0, 0, 0); outer_lay.setSpacing(0)

        titlebar = _DialogTitleBar(dlg, "Комментарии — магазин %s" % shop_num)
        outer_lay.addWidget(titlebar)

        content = QWidget()
        dlay = QVBoxLayout(content); dlay.setContentsMargins(14, 14, 14, 14); dlay.setSpacing(10)
        outer_lay.addWidget(content, 1)

        scroll = QScrollArea(); scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("background:transparent;")
        scroll.viewport().setStyleSheet("background:transparent;")
        inner = QWidget(); inner.setStyleSheet("background:transparent;")
        self._comments_list_lay = QVBoxLayout(inner)
        self._comments_list_lay.setContentsMargins(0, 0, 0, 0); self._comments_list_lay.setSpacing(6)
        self._comments_list_lay.addStretch()
        scroll.setWidget(inner)
        dlay.addWidget(scroll, 1)

        self._comments_status = lbl("⏳ Загружаю комментарии…", "color:#475569;font-size:11px;")
        self._comments_list_lay.insertWidget(0, self._comments_status)

        # Полоска вложенных фото (появляется, когда что-то прикрепили)
        self._comment_attach = []
        self._comment_attach_box = QWidget()
        self._comment_attach_lay = QHBoxLayout(self._comment_attach_box)
        self._comment_attach_lay.setContentsMargins(0, 0, 0, 0); self._comment_attach_lay.setSpacing(6)
        self._comment_attach_box.hide()
        dlay.addWidget(self._comment_attach_box)

        add_row = QHBoxLayout(); add_row.setSpacing(8)
        self._comment_input = CommentTextEdit()
        self._comment_input.setPlaceholderText("Написать комментарий… (Enter — отправить, Shift+Enter — новая строка, "
                                               "Ctrl+V — вставить скриншот)")
        self._comment_input.imagesPasted.connect(self._comment_add_images)
        self._comment_input.setFixedHeight(60)
        self._comment_input.setStyleSheet(
            "QTextEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;padding:6px 10px;}"
            "QTextEdit:focus{border-color:%s;}" % accent
        )
        self._comment_input.submitted.connect(lambda: self._submit_comment(shop_num))
        add_row.addWidget(self._comment_input, 1)

        send_btn = QPushButton("Отправить")
        send_btn.setFixedHeight(34)
        send_btn.setStyleSheet(
            "QPushButton{background:%s;border:none;color:#fff;"
            "border-radius:6px;font-size:12px;font-weight:700;padding:0 14px;}" % accent
        )
        send_btn.clicked.connect(lambda: self._submit_comment(shop_num))
        self._comment_send_btn = send_btn
        attach_btn = QPushButton("📎  Фото")
        attach_btn.setFixedHeight(22)
        attach_btn.setToolTip("Прикрепить фото (до %d). Скриншот можно вставить Ctrl+V прямо в поле "
                              "или перетащить файлы мышкой." % SHOP_COMMENT_PHOTO_MAX)
        attach_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #2d3748;color:#94a3b8;"
            "border-radius:6px;font-size:11px;font-weight:600;padding:0 8px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}")
        attach_btn.clicked.connect(self._comment_pick_files)
        side = QVBoxLayout(); side.setSpacing(4)
        side.addWidget(send_btn); side.addWidget(attach_btn)
        add_row.addLayout(side)
        dlay.addLayout(add_row)

        self._load_comments(shop_num)
        dlg.exec_()

    def _load_comments(self, shop_num):
        worker = ShopCommentsLoadWorker(shop_num)
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(lambda comments: self._render_comments(shop_num, comments))
        thread.finished.connect(thread.deleteLater)
        self._comments_thread = thread   # держим ссылку, чтобы поток не собрал GC
        thread.start()

    def _render_comments(self, shop_num, comments):
        self._comment_thumb_labels = {}
        while self._comments_list_lay.count():
            it = self._comments_list_lay.takeAt(0)
            if it.widget(): it.widget().deleteLater()

        if not comments:
            self._comments_list_lay.addWidget(
                lbl("Пока нет комментариев — будь первым.", "color:#475569;font-size:11px;"))
            self._comments_list_lay.addStretch()
            return

        for c in comments:
            row = QWidget()
            row.setStyleSheet(
                "QWidget{background:#1e2130;border:1px solid #2d3748;border-radius:6px;}")
            row.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            rl = QVBoxLayout(row); rl.setContentsMargins(10, 6, 10, 6); rl.setSpacing(2)
            head = lbl("%s  ·  %s" % (c.get("author", "?"), c.get("ts", "")[:16].replace("T", " ")),
                       "color:#64748b;font-size:10px;font-weight:600;background:transparent;border:none;")
            head.setTextInteractionFlags(Qt.TextSelectableByMouse)
            # Мягкий перенос для "слов" без пробелов длиннее 40 символов —
            # обычный word-wrap в QLabel не может разбить непрерывную строку
            # без пробелов, из-за чего она просто выходила за границы окна.
            raw_text = c.get("text", "")
            safe_text = re.sub(r"(\S{40})(?=\S)", lambda m: m.group(1) + "\u200b", raw_text)
            rl.addWidget(head)
            if safe_text.strip():
                body = lbl(safe_text, "color:#e2e8f0;font-size:12px;background:transparent;border:none;")
                body.setWordWrap(True)
                body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                body.setTextInteractionFlags(Qt.TextSelectableByMouse)
                body.setCursor(Qt.IBeamCursor)
                rl.addWidget(body)
            photos = [p for p in (c.get("photos") or []) if isinstance(p, str)]
            if photos:
                grid = QGridLayout(); grid.setSpacing(6); grid.setContentsMargins(0, 4, 0, 0)
                for k, name in enumerate(photos):
                    th = _CommentThumb("🖼")
                    th.setFixedSize(108, 80)
                    th.setAlignment(Qt.AlignCenter)
                    th.setCursor(Qt.PointingHandCursor)
                    th.setToolTip("Открыть фото")
                    th.setStyleSheet("background:#0f1117;border:1px solid #2d3748;border-radius:4px;"
                                     "color:#475569;font-size:20px;")
                    th.clicked.connect(lambda ps=photos, i=k, sn=shop_num:
                                       ShopPhotoViewer(self, sn, ps, i).exec_())
                    grid.addWidget(th, k // 4, k % 4, Qt.AlignLeft)
                    self._comment_thumb_labels.setdefault(name, []).append(th)
                grid.setColumnStretch(4, 1)
                rl.addLayout(grid)
            self._comments_list_lay.addWidget(row)
        self._comments_list_lay.addStretch()
        if self._comment_thumb_labels:
            self._load_comment_thumbs(shop_num, list(self._comment_thumb_labels))

    def _load_comment_thumbs(self, shop_num, names):
        worker = ShopCommentThumbsWorker(shop_num, names)
        thread = _SimpleWorkerThread(worker)

        def _done(thumbs):
            for name, labels in getattr(self, "_comment_thumb_labels", {}).items():
                img = thumbs.get(name)
                for th in labels:
                    try:
                        if img is None:
                            th.setText("⚠️")
                            th.setToolTip("Фото не найдено на шаре")
                        else:
                            th.setPixmap(QPixmap.fromImage(img).scaled(
                                104, 76, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                    except RuntimeError:
                        pass     # окно комментариев уже закрыли
        worker.result.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._comment_thumbs_thread = thread
        thread.start()

    def _comment_pick_files(self):
        if not self._feature_guard("photos"):
            return
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Фото к комментарию", os.path.join(os.path.expanduser("~"), "Pictures"),
            "Изображения (*.png *.jpg *.jpeg *.bmp *.gif *.webp)")
        imgs, bad = [], []
        for p in paths:
            img = QImage(p)
            (bad if img.isNull() else imgs).append(os.path.basename(p) if img.isNull() else img)
        if bad:
            QMessageBox.warning(self, "Не все файлы открылись", "Не удалось прочитать: " + ", ".join(bad))
        if imgs:
            self._comment_add_images(imgs)

    def _comment_add_images(self, imgs):
        if not self._feature_guard("photos"):
            return
        room = SHOP_COMMENT_PHOTO_MAX - len(self._comment_attach)
        if room <= 0 or len(imgs) > room:
            QMessageBox.information(self, "Слишком много фото",
                                    "К одному комментарию можно прикрепить не больше %d фото." % SHOP_COMMENT_PHOTO_MAX)
        self._comment_attach.extend([im for im in imgs if not im.isNull()][:max(0, room)])
        self._comment_render_attach()
        self._comment_input.setFocus()

    def _comment_remove_image(self, idx):
        if 0 <= idx < len(self._comment_attach):
            self._comment_attach.pop(idx)
        self._comment_render_attach()

    def _comment_render_attach(self):
        lay = self._comment_attach_lay
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for i, img in enumerate(self._comment_attach):
            tile = QLabel()
            tile.setFixedSize(64, 64)
            tile.setAlignment(Qt.AlignCenter)
            tile.setStyleSheet("background:#0f1117;border:1px solid #2d3748;border-radius:4px;")
            tile.setPixmap(QPixmap.fromImage(img.scaled(60, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
            x = QPushButton("✕", tile)
            x.setFixedSize(18, 18)
            x.move(45, 1)
            x.setToolTip("Убрать фото")
            x.setStyleSheet("QPushButton{background:#7f1d1d;color:#fff;border:none;border-radius:9px;"
                            "font-size:10px;font-weight:700;padding:0;}QPushButton:hover{background:#dc2626;}")
            x.clicked.connect(lambda _=False, k=i: self._comment_remove_image(k))
            lay.addWidget(tile)
        if self._comment_attach:
            lay.addWidget(lbl("%d из %d фото" % (len(self._comment_attach), SHOP_COMMENT_PHOTO_MAX),
                              "color:#64748b;font-size:11px;"))
        lay.addStretch(1)
        self._comment_attach_box.setVisible(bool(self._comment_attach))

    def _submit_comment(self, shop_num):
        import getpass
        text = self._comment_input.toPlainText().strip()
        images = list(getattr(self, "_comment_attach", []))
        if not text and not images:
            return
        self._comment_send_btn.setEnabled(False)
        if images:
            self._comment_send_btn.setText("⏳")
        worker = ShopCommentsAddWorker(shop_num, getpass.getuser(), text, images)
        thread = _SimpleWorkerThread(worker)
        def _done(ok, info):
            self._comment_send_btn.setEnabled(True)
            self._comment_send_btn.setText("Отправить")
            if ok:
                self._comment_input.clear()
                self._comment_attach = []
                self._comment_render_attach()
                self._load_comments(shop_num)
                self._achv_track("comments_posted")
                self._check_comments_badge(shop_num)
            else:
                QMessageBox.warning(self, "Комментарий не сохранён", str(info))
        worker.result.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._comments_add_thread = thread
        thread.start()



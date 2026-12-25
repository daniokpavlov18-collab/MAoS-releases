# -*- coding: utf-8 -*-
# MAoS · модуль «mw_radio» — главное окно: мини-плеер радио под вкладками и окно радио.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _RadioMini(QFrame):
    """Плеер радио в шапке: ▶/❚❚, название (бегущей строкой, клик — окно радио), ⏭, 🎧 N."""
    open_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("radioMini")
        self.setFixedHeight(30)
        self.setStyleSheet(
            "QFrame#radioMini{background:#1a1d29;border:1px solid #2d3748;border-radius:15px;}"
            "QLabel{background:transparent;border:none;}"
            "QPushButton#side{background:transparent;border:none;color:#94a3b8;font-size:13px;padding:0;}"
            "QPushButton#side:hover{color:#fff;}QPushButton#side:disabled{color:#3b4458;}"
            "QPushButton#play{background:#3b82f6;border:none;border-radius:12px;color:#fff;font-size:11px;"
            "padding:0 0 1px 2px;}"
            "QPushButton#play:hover{background:#2563eb;}"
            "QPushButton#play[on=\"true\"]{background:#1e293b;border:2px solid #3b82f6;padding:0;"
            "font-size:9px;font-weight:900;}")
        row = QHBoxLayout(self)
        row.setContentsMargins(3, 2, 10, 2)
        row.setSpacing(6)
        self.play = QPushButton("▶"); self.play.setObjectName("play")
        self.play.setFixedSize(24, 24)
        self.play.setCursor(Qt.PointingHandCursor)
        self.play.setToolTip("Включить общее радио")
        row.addWidget(self.play)
        self.title = QLabel("Радио")
        self.title.setStyleSheet("color:#cbd5e1;font-size:12px;")
        self.title.setCursor(Qt.PointingHandCursor)
        self.title.setToolTip("Радио: очередь, поставить свой трек, выбор станции")
        self.title.setMinimumWidth(70)             # в узком окне сжимается, в широком — до 190
        self.title.setMaximumWidth(190)
        self.title.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        row.addWidget(self.title)
        self.skip = QPushButton("⏭"); self.skip.setObjectName("side")
        self.skip.setFixedSize(20, 24)
        self.skip.setCursor(Qt.PointingHandCursor)
        self.skip.setToolTip("Голосовать за пропуск трека")
        self.skip.setEnabled(False)
        row.addWidget(self.skip)
        self.lst = QLabel("")
        self.lst.setStyleSheet("color:#64748b;font-size:10px;")
        row.addWidget(self.lst)
        self._full = ""
        self._scroll = 0
        self._t = QTimer(self)
        self._t.setInterval(260)
        self._t.timeout.connect(self._tick)
        self._t.start()

    def set_on(self, on):
        """Вид кнопки: выключено — синяя ▶, играет — ❚❚ в синей обводке."""
        self.play.setText("❚❚" if on else "▶")
        self.play.setProperty("on", "true" if on else "false")
        self.play.style().unpolish(self.play)
        self.play.style().polish(self.play)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.title.geometry().contains(e.pos()):
            self.open_requested.emit()
        super().mousePressEvent(e)

    def set_text(self, text):
        if text != self._full:
            self._full, self._scroll = text, 0
            self._tick()

    def _tick(self):
        fm = self.title.fontMetrics()
        w = max(10, self.title.width())
        t = self._full
        if fm.horizontalAdvance(t) <= w:
            self.title.setText(t)
            return
        s = t + "     ·     "                       # бегущая строка для длинных названий
        self._scroll = (self._scroll + 1) % len(s)
        self.title.setText((s[self._scroll:] + s[:self._scroll]))


class _MwRadio:
    """Часть MainWindow (общее радио). Методы работают как методы главного окна."""

    # ── сборка ────────────────────────────────────────────────────────
    def _radio_build_mini(self):
        self._radio_mini = _RadioMini()
        self._radio_mini.play.clicked.connect(self._radio_toggle)
        self._radio_mini.skip.clicked.connect(self._radio_vote)
        self._radio_mini.open_requested.connect(self._radio_open)
        self._radio_on = bool(self.config.get("radio_on", False))
        self._radio_state = None
        self._radio_busy = False
        self._radio_player = None
        self._radio_err_key = None
        self._radio_timer = QTimer(self)
        self._radio_timer.timeout.connect(self._radio_poll)
        self._radio_apply_on()
        return self._radio_mini

    def _radio_ensure_player(self):
        if self._radio_player is None:
            self._radio_player = RadioPlayer(self)
            self._radio_player.set_volume(self.config.get("radio_volume", 60) / 100.0)
            self._radio_player.ended.connect(self._radio_on_ended)
            self._radio_player.failed.connect(lambda m: self._radio_mini.set_text("⚠ " + m))
        return self._radio_player

    def _radio_apply_on(self):
        m = self._radio_mini
        m.set_on(self._radio_on)
        m.play.setToolTip("Выключить радио" if self._radio_on else "Включить общее радио")
        if self._radio_on:
            m.set_text("подключаюсь…")
            self._radio_timer.start(2500)
            QTimer.singleShot(50, self._radio_poll)
        else:
            m.set_text("📻 Радио")
            m.skip.setEnabled(False)
            m.lst.setText("")
            if self._radio_player:
                self._radio_player.stop()
            dlg = getattr(self, "_radio_dlg", None)
            if dlg is not None and dlg.isVisible():
                self._radio_timer.start(5000)        # окно открыто — показываем очередь и без звука
            else:
                self._radio_timer.stop()
            threading.Thread(target=radio_heartbeat, args=(False,), daemon=True).start()

    def _radio_toggle(self):
        self._radio_on = not self._radio_on
        self.config["radio_on"] = self._radio_on
        save_config(self.config)
        self._radio_apply_on()

    # ── опрос шары и синхронизация ────────────────────────────────────
    def _radio_poll(self):
        if self._radio_busy:
            return
        self._radio_busy = True
        worker = RadioPollWorker(self._radio_on)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)

        def done(st):
            thread.quit()
            self._radio_busy = False
            self._radio_on_state(st)
        worker.done.connect(done)
        self._radio_keep = (worker, thread)
        thread.start()

    def _radio_on_state(self, st):
        m = self._radio_mini
        if st.get("error"):
            m.set_text("⚠ шара радио недоступна")
            return
        self._radio_state = st
        cur, stn = st["current"], st["station"]
        n = len(st["listeners"])
        m.lst.setText("🎧 %d" % n if n else "")
        m.lst.setToolTip("Слушают: " + ", ".join(st["listeners"]) if n else "")
        if cur:
            text = "🎵 %s · %s" % (cur.get("title"), cur.get("user"))
        elif stn:
            text = "📡 %s" % stn["name"]
        else:
            text = "📡 станция не выбрана"
        if self._radio_on:
            m.set_text(text)
            voted = cur and _radio_me().lower() in st["votes"]
            m.skip.setEnabled(bool(cur) and not voted)
            m.skip.setToolTip("Пропустить: %d из %d голосов" % (len(st["votes"]), st["need_votes"]) if cur else "")
            self._radio_sync(st)
        dlg = getattr(self, "_radio_dlg", None)
        if dlg is not None and dlg.isVisible():
            self._radio_dlg_fill(st)

    def _radio_sync(self, st):
        pl = self._radio_ensure_player()
        cur, stn = st["current"], st["station"]
        if cur:
            key = "track:" + cur["id"]
            if key == self._radio_err_key:
                return
            if pl.key != key:
                off = max(0.0, time.time() - cur["_s"])
                pl.play(key, _rd("tracks", cur["file"]), off, live=False)
        elif stn and stn.get("url"):
            key = "station:%s:%s" % (stn["id"], stn["url"])
            if key == self._radio_err_key:
                return
            pl.play(key, stn["url"], live=True)
        else:
            pl.stop()

    def _radio_on_ended(self, key):
        if not self._radio_on or not self._radio_player or self._radio_player.key != key:
            return
        st = self._radio_state or {}
        cur = st.get("current")
        if key.startswith("station:"):
            # поток оборвался или не открылся — не долбим станцию каждые 2,5 с, подождём минуту
            self._radio_err_key = key
            self._radio_mini.set_text("⚠ станция не отвечает")
            QTimer.singleShot(60000, lambda: setattr(self, "_radio_err_key", None))
        else:
            self._radio_err_key = key                 # трек доиграл (или не прочитался) — не начинать его заново
        self._radio_player.key = None

    def _radio_vote(self):
        st = self._radio_state or {}
        cur = st.get("current")
        if not cur:
            return
        self._radio_mini.skip.setEnabled(False)

        def run(rid=cur["id"]):
            try:
                radio_vote_skip(rid)
            except Exception as e:
                logging.warning("радио: голос: %s", e)
        threading.Thread(target=run, daemon=True).start()
        QTimer.singleShot(700, self._radio_poll)

    def _radio_set_volume(self, v):
        self.config["radio_volume"] = int(v)
        save_config(self.config)
        if self._radio_player:
            self._radio_player.set_volume(v / 100.0)

    # ── окно радио ────────────────────────────────────────────────────
    _RADIO_BTN = ("QPushButton{background:#1e2130;border:1px solid #2d3748;color:#cbd5e1;border-radius:6px;"
                  "font-size:12px;font-weight:600;padding:0 12px;}QPushButton:hover{background:#2d3748;color:#fff;}"
                  "QPushButton:disabled{color:#475569;}")

    def _radio_open(self):
        dlg = getattr(self, "_radio_dlg", None)
        if dlg is None:
            dlg = self._radio_dlg = QDialog(self)
            dlg.setWindowTitle("📻 Радио MAoS")
            dlg.resize(560, 600)
            dlg.setStyleSheet("QDialog{background:#0f1117;}QLabel{color:#cbd5e1;background:transparent;}")
            v = QVBoxLayout(dlg); v.setContentsMargins(18, 16, 18, 16); v.setSpacing(10)
            self._rd_now_cap = lbl("СЕЙЧАС ИГРАЕТ", "color:#64748b;font-size:10px;font-weight:800;letter-spacing:2px;")
            v.addWidget(self._rd_now_cap)
            self._rd_now = lbl("", "color:#f1f5f9;font-size:17px;font-weight:700;")
            self._rd_now.setWordWrap(True)
            v.addWidget(self._rd_now)
            self._rd_sub = lbl("", "color:#94a3b8;font-size:12px;")
            v.addWidget(self._rd_sub)
            self._rd_bar = QProgressBar(); self._rd_bar.setTextVisible(False); self._rd_bar.setFixedHeight(5)
            self._rd_bar.setStyleSheet("QProgressBar{background:#1e2130;border:none;border-radius:2px;}"
                                       "QProgressBar::chunk{background:#3b82f6;border-radius:2px;}")
            v.addWidget(self._rd_bar)
            ctl = QHBoxLayout(); ctl.setSpacing(8)
            self._rd_play = QPushButton(); self._rd_play.setFixedHeight(32); self._rd_play.setStyleSheet(self._RADIO_BTN)
            self._rd_play.clicked.connect(lambda: (self._radio_toggle(), self._radio_dlg_fill(self._radio_state)))
            ctl.addWidget(self._rd_play)
            self._rd_skip = QPushButton("⏭  Пропустить"); self._rd_skip.setFixedHeight(32)
            self._rd_skip.setStyleSheet(self._RADIO_BTN); self._rd_skip.clicked.connect(self._radio_vote)
            ctl.addWidget(self._rd_skip)
            ctl.addSpacing(10)
            ctl.addWidget(lbl("🔊", "font-size:14px;"))
            vol = QSlider(Qt.Horizontal); vol.setRange(0, 100); vol.setValue(int(self.config.get("radio_volume", 60)))
            vol.setFixedWidth(130); vol.valueChanged.connect(self._radio_set_volume)
            ctl.addWidget(vol)
            ctl.addStretch()
            self._rd_lst = lbl("", "color:#94a3b8;font-size:11px;")
            ctl.addWidget(self._rd_lst)
            v.addLayout(ctl)

            qh = QHBoxLayout()
            qh.addWidget(lbl("ОЧЕРЕДЬ", "color:#64748b;font-size:10px;font-weight:800;letter-spacing:2px;"))
            qh.addStretch()
            add = QPushButton("➕  Поставить свой трек (mp3)"); add.setFixedHeight(30)
            add.setStyleSheet("QPushButton{background:#1d4ed8;border:1px solid #3b82f6;color:#fff;border-radius:6px;"
                              "font-weight:700;font-size:12px;padding:0 14px;}QPushButton:hover{background:#2563eb;}")
            add.clicked.connect(self._radio_add)
            qh.addWidget(add)
            v.addLayout(qh)
            self._rd_q = QListWidget()
            self._rd_q.setStyleSheet(
                "QListWidget{background:#0b0d13;border:1px solid #1e2130;border-radius:8px;color:#e2e8f0;font-size:12px;}"
                "QListWidget::item{padding:6px 8px;border-bottom:1px solid #161a24;}")
            self._rd_q.setContextMenuPolicy(Qt.CustomContextMenu)
            self._rd_q.customContextMenuRequested.connect(self._radio_q_menu)
            v.addWidget(self._rd_q, 1)
            self._rd_hint = lbl("mp3 до %d МБ · до %d треков от одного человека · правый клик по своему треку — "
                                "убрать · 📱 трек можно прислать и боту (в личку, хоть с телефона), "
                                "/radio — что играет" % (RADIO_MAX_MB, RADIO_PER_USER),
                                "color:#475569;font-size:11px;")
            self._rd_hint.setWordWrap(True)
            v.addWidget(self._rd_hint)

            # станция — выбирает админ
            sb = QHBoxLayout(); sb.setSpacing(8)
            sb.addWidget(lbl("📡 Когда очередь пуста:", "color:#94a3b8;font-size:12px;"))
            self._rd_st = QComboBox(); self._rd_st.setMinimumWidth(220)
            self._rd_st.activated.connect(self._radio_pick_station)
            sb.addWidget(self._rd_st, 1)
            self._rd_st_edit = QPushButton("⚙"); self._rd_st_edit.setFixedSize(32, 28)
            self._rd_st_edit.setStyleSheet(self._RADIO_BTN); self._rd_st_edit.setToolTip("Ссылки станций")
            self._rd_st_edit.clicked.connect(self._radio_stations_dialog)
            sb.addWidget(self._rd_st_edit)
            v.addLayout(sb)
            self._rd_tick = QTimer(dlg); self._rd_tick.setInterval(1000)
            self._rd_tick.timeout.connect(lambda: self._radio_dlg_fill(self._radio_state, light=True))
            dlg.finished.connect(lambda *_: (self._rd_tick.stop(),
                                              None if self._radio_on else self._radio_timer.stop()))
        self._rd_tick.start()
        if not self._radio_on:
            self._radio_timer.start(5000)
        self._radio_dlg_fill(self._radio_state)
        self._radio_poll()
        dlg.show(); dlg.raise_(); dlg.activateWindow()

    @staticmethod
    def _radio_mmss(sec):
        sec = max(0, int(sec))
        return "%d:%02d" % (sec // 60, sec % 60)

    def _radio_dlg_fill(self, st, light=False):
        if not st or not getattr(self, "_radio_dlg", None):
            return
        now = time.time()
        cur, stn = st.get("current"), st.get("station")
        if cur and now >= cur["_e"]:
            cur = None                                # трек доиграл, ждём свежий опрос
        self._rd_play.setText("⏸  Выключить" if self._radio_on else "▶  Включить радио")
        if cur:
            self._rd_now.setText("🎵 " + cur.get("title", ""))
            self._rd_sub.setText("поставил %s  ·  %s / %s" % (cur.get("user"), self._radio_mmss(now - cur["_s"]),
                                                            self._radio_mmss(cur["_e"] - cur["_s"])))
            self._rd_bar.setVisible(True)
            self._rd_bar.setRange(0, 1000)
            self._rd_bar.setValue(int(1000 * (now - cur["_s"]) / max(1, cur["_e"] - cur["_s"])))
        else:
            self._rd_now.setText("📡 " + (stn["name"] if stn else "станция не выбрана"))
            self._rd_sub.setText((stn.get("desc", "") + " · прямой эфир") if stn else "")
            self._rd_bar.setVisible(False)
        voted = bool(cur) and _radio_me().lower() in st.get("votes", [])
        self._rd_skip.setEnabled(bool(cur) and self._radio_on and not voted)
        self._rd_skip.setText("⏭  Пропустить  %d/%d" % (len(st.get("votes", [])), st.get("need_votes", 1))
                              if cur else "⏭  Пропустить")
        ls = st.get("listeners", [])
        self._rd_lst.setText("🎧 слушают: %d" % len(ls))
        self._rd_lst.setToolTip(", ".join(ls))
        if light:
            return
        self._rd_q.clear()
        me = _radio_me().lower()
        for it in st.get("upcoming", []):
            mine = it.get("user", "").lower() == me
            row = QListWidgetItem("%s   %s   ·   %s%s   (%s)" % (
                time.strftime("%H:%M", time.localtime(it["_s"])), it.get("title"), it.get("user"),
                "  — твой" if mine else "", self._radio_mmss(it["duration"])))
            row.setData(Qt.UserRole, it["id"])
            row.setData(Qt.UserRole + 1, mine)
            self._rd_q.addItem(row)
        if not st.get("upcoming"):
            empty = QListWidgetItem("Очередь пуста — поставь свой трек, он заиграет у всех через пару секунд")
            empty.setFlags(Qt.NoItemFlags)
            self._rd_q.addItem(empty)
        cfg = st.get("config") or {}
        self._rd_st.blockSignals(True)
        self._rd_st.clear()
        for s in cfg.get("stations", []):
            self._rd_st.addItem(("%s" if s.get("url") else "%s  (нет ссылки)") % s["name"], s["id"])
        self._rd_st.setCurrentIndex(max(0, self._rd_st.findData(cfg.get("station"))))
        self._rd_st.blockSignals(False)
        admin = is_admin_user()
        self._rd_st.setEnabled(admin)
        self._rd_st_edit.setVisible(admin)
        self._rd_st.setToolTip("" if admin else "Станцию выбирает админ MAoS")

    def _radio_add(self):
        path, _ = QFileDialog.getOpenFileName(self._radio_dlg, "Поставить трек в очередь", "", "MP3 (*.mp3)")
        if not path:
            return
        self._rd_hint.setText("⏳  Загружаю «%s»…" % os.path.basename(path))

        def run():
            try:
                it = radio_enqueue(path)
                msg = "✅  «%s» в очереди" % it["title"]
            except Exception as e:
                msg = "❌  " + str(e)
            QTimer.singleShot(0, lambda: (self._rd_hint.setText(msg), self._radio_poll()))
        threading.Thread(target=run, daemon=True).start()

    def _radio_q_menu(self, pos):
        it = self._rd_q.itemAt(pos)
        if not it or not it.data(Qt.UserRole):
            return
        mine, admin = it.data(Qt.UserRole + 1), is_admin_user()
        if not (mine or admin):
            return
        menu = QMenu(self._rd_q)
        act = menu.addAction("🗑  Убрать из очереди" + ("" if mine else " (админ)"))
        if menu.exec_(self._rd_q.mapToGlobal(pos)) == act:
            rid = it.data(Qt.UserRole)

            def run():
                try:
                    radio_remove(rid)
                except Exception as e:
                    QTimer.singleShot(0, lambda: self._rd_hint.setText("❌  " + str(e)))
                QTimer.singleShot(0, self._radio_poll)
            threading.Thread(target=run, daemon=True).start()

    def _radio_pick_station(self, idx):
        sid = self._rd_st.itemData(idx)
        st = next((s for s in (self._radio_state or {}).get("config", {}).get("stations", []) if s["id"] == sid), None)
        if not st or not st.get("url"):
            QMessageBox.information(self._radio_dlg, "Радио", "У станции «%s» нет ссылки на поток. "
                                    "Нажми ⚙ — там можно найти её автоматически или вписать." % (st or {}).get("name", sid))
            self._radio_dlg_fill(self._radio_state)
            return
        threading.Thread(target=lambda: (radio_save_config(station=sid), QTimer.singleShot(0, self._radio_poll)),
                         daemon=True).start()
        logging.info("[радио] станция: %s", st["name"])

    def _radio_stations_dialog(self):
        cfg = radio_config()
        dlg = QDialog(self._radio_dlg)
        dlg.setWindowTitle("Станции радио")
        dlg.resize(620, 560)
        dlg.setStyleSheet("QDialog{background:#0f1117;}QLabel{color:#cbd5e1;background:transparent;}")
        v = QVBoxLayout(dlg); v.setContentsMargins(16, 14, 16, 14); v.setSpacing(8)
        info = lbl("Ссылки на поток станций. «Найти потоки» подбирает адреса вида "
                   "turbo-stream.ru/t/gta-…/256k.m3u8. Если какую-то не найдёт: открой станцию на dfm.ru, "
                   "F12 → Network → фильтр «m3u8» и скопируй адрес …/256k.m3u8 сюда.", "color:#94a3b8;font-size:11px;")
        info.setWordWrap(True)
        v.addWidget(info)
        sc = QScrollArea(); sc.setWidgetResizable(True); sc.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        box = QWidget(); box.setStyleSheet("background:transparent;")
        g = QGridLayout(box); g.setHorizontalSpacing(8); g.setVerticalSpacing(4)
        edits = {}
        for i, s in enumerate(cfg["stations"]):
            g.addWidget(lbl(s["name"], "color:#e2e8f0;font-size:12px;"), i, 0)
            e = QLineEdit(s.get("url", "")); e.setPlaceholderText("https://turbo-stream.ru/t/gta-…/256k.m3u8")
            e.setStyleSheet("QLineEdit{background:#0b0d13;border:1px solid #2d3748;border-radius:5px;color:#f1f5f9;"
                            "font-size:11px;padding:3px 6px;}")
            g.addWidget(e, i, 1)
            edits[s["id"]] = e
        g.setColumnStretch(1, 1)
        sc.setWidget(box)
        v.addWidget(sc, 1)
        res = lbl("", "color:#94a3b8;font-size:12px;"); res.setWordWrap(True)
        v.addWidget(res)
        row = QHBoxLayout()
        b_find = QPushButton("🔎  Найти потоки"); b_save = QPushButton("💾  Сохранить")
        for b in (b_find, b_save):
            b.setFixedHeight(32); b.setStyleSheet(self._RADIO_BTN)
        row.addWidget(b_find); row.addStretch(); row.addWidget(b_save)
        v.addLayout(row)

        def find():
            b_find.setEnabled(False)
            todo = [dict(s, url=edits[s["id"]].text().strip()) for s in cfg["stations"]]

            def run():
                prog = lambda i, n, name: QTimer.singleShot(0, lambda: res.setText("⏳  %d/%d  %s…" % (i + 1, n, name)))
                found = radio_find_streams(todo, prog)

                def show():
                    for k, u in found.items():
                        edits[k].setText(u)
                    res.setText("Найдено: %d из %d. Не забудь «Сохранить»." % (
                        len(found), sum(1 for s in todo if not s.get("url"))))
                    b_find.setEnabled(True)
                QTimer.singleShot(0, show)
            threading.Thread(target=run, daemon=True).start()

        def save():
            default_urls = {s["id"]: s.get("url", "") for s in RADIO_STATIONS_DEFAULT}
            urls = {k: e.text().strip() for k, e in edits.items()
                    if e.text().strip() and e.text().strip() != default_urls.get(k)}
            try:
                radio_save_config(urls=urls)
            except Exception as e:
                res.setText("❌  не сохранилось: %s" % e)
                return
            dlg.accept()
            self._radio_poll()
        b_find.clicked.connect(find)
        b_save.clicked.connect(save)
        dlg.exec_()

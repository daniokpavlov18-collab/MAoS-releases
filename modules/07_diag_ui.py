# -*- coding: utf-8 -*-
# MAoS · модуль «diag_ui» — агент диагностики: окно.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class DiagAgentWorker(_SafeThread):
    """Забирает задания, выполняет, кладёт зашифрованные ответы."""
    log = pyqtSignal(str)
    status = pyqtSignal(str)

    def __init__(self, store, key, ctx_fn, done_ids):
        super().__init__()
        self.store, self.key, self.ctx_fn = store, key, ctx_fn
        self.done = set(done_ids or [])
        self._active = True
        self.new_done = []
        self.inbox = []                    # задания, вставленные из буфера: (имя, шифр)
        self._lock = threading.Lock()

    def enqueue(self, name, blob):
        with self._lock:
            self.inbox.append((name, blob))

    def stop(self):
        self._active = False

    def run(self):
        self.status.emit("🟢 На связи — жду заданий")
        t_hello = 0.0
        while self._active:
            try:
                now = time.time()
                if now - t_hello > 300:
                    t_hello = now
                    self.store.put("agent/status.bin", diag_seal(self.key, {
                        "ts": now, "user": getpass.getuser(), "version": APP_VERSION,
                        "snap": self.ctx_fn().allow_snap, "sd": self.ctx_fn().allow_sd}), "status")
                with self._lock:
                    pasted, self.inbox = self.inbox, []
                todo = [(n, b) for n, b in pasted]
                if not pasted:
                    todo = [(n, None) for n, _sha in self.store.list("jobs")]
                for name, blob in todo:
                    if not self._active:
                        break
                    if not name.endswith(".bin") or name in self.done:
                        if blob is not None:
                            self.log.emit("ℹ️ %s уже выполнялось" % name[:8])
                        continue
                    self.done.add(name)
                    self.new_done.append(name)
                    try:
                        job = diag_open(self.key, blob if blob is not None else self.store.get("jobs/" + name))
                    except Exception:
                        self.log.emit("⛔ %s — не открылось этим ключом, пропускаю" % name)
                        continue
                    if abs(time.time() - float(job.get("ts", 0))) > 24 * 3600:
                        self.log.emit("⌛ %s — задание старше суток, пропускаю" % name)
                        continue
                    checks = (job.get("checks") or [])[:40]
                    self.log.emit("▶ задание %s: %s" % (name[:8], ", ".join(
                        "%s %s" % (x.get("type"), x.get("host") or x.get("url", "")[:40]) for x in checks)[:300]))
                    self.status.emit("🟡 Выполняю задание (%d проверок)…" % len(checks))
                    ctx = self.ctx_fn()
                    results = []
                    for ch in checks:
                        if not self._active:
                            break
                        r = diag_run_check(ch, ctx)
                        results.append(r)
                        self.log.emit("   %s %s — %s (%d мс)" % ("✔" if r.get("ok") else "✖", r.get("type"),
                                                                 "ок" if r.get("ok") else r.get("error", "")[:120], r.get("ms", 0)))
                    self.store.put("results/" + name, diag_seal(self.key, {
                        "id": job.get("id"), "ts": time.time(), "results": results, "agent": APP_VERSION}), "result")
                    self.log.emit("✅ ответ отправлен")
                    self.status.emit("🟢 На связи — жду заданий")
            except Exception as e:
                self.status.emit("🔴 Нет связи с репозиторием: %s" % str(e)[:120])
            for _ in range(int(DIAG_POLL * 4)):
                if not self._active:
                    break
                time.sleep(0.25)
        self.status.emit("⏹ Остановлен")


class DiagAgentDialog(QDialog):
    """Окно агента: видно, что он делает; закрыл окно — агент остановлен."""

    def __init__(self, win):
        super().__init__(win, Qt.Window)
        self.win = win
        self.worker = None
        self.setWindowTitle("Удалённая диагностика регистраторов")
        self.resize(760, 560)
        self.setStyleSheet(
            "QDialog{background:#0f1117;} QLabel{color:#cbd5e1;font-size:12px;}"
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;padding:4px 8px;}"
            "QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;"
            "font-weight:600;padding:5px 12px;} QPushButton:hover{border-color:#3b82f6;}"
            "QCheckBox{color:#e2e8f0;} QListWidget{background:#131722;border:1px solid #232a3a;"
            "border-radius:8px;color:#cbd5e1;font-family:Consolas,monospace;font-size:12px;}")
        cfg = win.config
        lay = QVBoxLayout(self); lay.setContentsMargins(14, 12, 14, 14); lay.setSpacing(8)
        t = QLabel("🛰  Удалённая диагностика регистраторов")
        t.setStyleSheet("color:#e2e8f0;font-size:15px;font-weight:800;")
        lay.addWidget(t)
        info = QLabel("Агент забирает из приватного репозитория GitHub зашифрованные задания, выполняет "
                      "проверки из сети Kari и кладёт туда зашифрованные ответы. Только проверки из списка "
                      "(порты, веб-страница, RTSP, ответ на байты, DVRIP-чтение, подбор MAoS, кадр), только к "
                      "*.kari.com и внутренним адресам. Пароли — из вкладки «Видеореги», в ответах скрыты. "
                      "Закрыл окно — агент остановлен.")
        info.setWordWrap(True); info.setStyleSheet("color:#64748b;font-size:11px;")
        lay.addWidget(info)
        grid = QGridLayout(); grid.setHorizontalSpacing(8); grid.setVerticalSpacing(6)
        self.repo = QLineEdit(cfg.get("diag_repo", "") or "")
        self.repo.setPlaceholderText("владелец/репозиторий, например daniokpavlov18-collab/maos-diag")
        self.token = QLineEdit(_diag_unprotect(cfg.get("diag_token", "")))
        self.token.setEchoMode(QLineEdit.Password)
        self.token.setPlaceholderText("fine-grained токен: только этот репозиторий, Contents — Read and write")
        self.key = QLineEdit(_diag_unprotect(cfg.get("diag_key", "")))
        self.key.setEchoMode(QLineEdit.Password)
        kb = QPushButton("🎲 Новый ключ"); kb.clicked.connect(self._new_key)
        kc = QPushButton("📋 Копировать"); kc.clicked.connect(lambda: QApplication.clipboard().setText(self.key.text()))
        kshow = QPushButton("👁"); kshow.setFixedWidth(36)
        kshow.clicked.connect(lambda: self.key.setEchoMode(
            QLineEdit.Normal if self.key.echoMode() == QLineEdit.Password else QLineEdit.Password))
        grid.addWidget(QLabel("Репозиторий:"), 0, 0); grid.addWidget(self.repo, 0, 1, 1, 4)
        grid.addWidget(QLabel("Токен GitHub:"), 1, 0); grid.addWidget(self.token, 1, 1, 1, 4)
        grid.addWidget(QLabel("Ключ шифрования:"), 2, 0); grid.addWidget(self.key, 2, 1)
        grid.addWidget(kshow, 2, 2); grid.addWidget(kb, 2, 3); grid.addWidget(kc, 2, 4)
        lay.addLayout(grid)
        self.snap = QCheckBox("Разрешить снимки с камер (один кадр по заданию — на кадре могут быть люди)")
        self.snap.setChecked(bool(cfg.get("diag_snap", False)))
        lay.addWidget(self.snap)
        self.sdcb = QCheckBox("Разрешить чтение Naumen SD под моей учёткой (уходит только структура: "
                              "поля и коды, без текста заявок и ФИО)")
        self.sdcb.setChecked(bool(cfg.get("diag_sd", False)))
        lay.addWidget(self.sdcb)
        row = QHBoxLayout()
        self.state = QLabel("⏹ Остановлен")
        self.state.setStyleSheet("color:#e2e8f0;font-weight:700;")
        row.addWidget(self.state, 1)
        self.paste_btn = QPushButton("📋  Задание из буфера")
        self.paste_btn.setToolTip("Скопируй строку maosjob1:… из чата и нажми — агент выполнит и положит ответ в репозиторий")
        self.paste_btn.clicked.connect(self._paste_job)
        row.addWidget(self.paste_btn)
        self.btn = QPushButton("▶  Запустить")
        self.btn.clicked.connect(self._toggle)
        row.addWidget(self.btn)
        lay.addLayout(row)
        self.logw = QListWidget()
        lay.addWidget(self.logw, 1)

    def _new_key(self):
        if self.key.text().strip() and QMessageBox.question(
                self, "Новый ключ", "Заменить ключ? Старые задания и ответы этим ключом уже не откроются.") \
                != QMessageBox.Yes:
            return
        self.key.setText(diag_key_new())
        self.key.setEchoMode(QLineEdit.Normal)

    def _paste_job(self):
        txt = re.sub(r"\s+", "", QApplication.clipboard().text() or "")
        m = re.search(re.escape(DIAG_JOB_PREFIX) + r"([A-Za-z0-9_\-]+)", txt)
        if not m:
            self._add("⚠️ В буфере нет задания (строка должна начинаться с %s)" % DIAG_JOB_PREFIX)
            return
        if self.worker is None:
            self._toggle()
            if self.worker is None:
                return
        raw = m.group(1)
        try:
            blob = base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4))
            job = diag_open(diag_key_bytes(self.key.text()), blob)
        except Exception:
            self._add("⛔ Задание из буфера не открылось этим ключом — пропускаю")
            return
        name = "%s.bin" % re.sub(r"[^0-9a-f]", "", str(job.get("id", "")))[:32]
        self.worker.enqueue(name, blob)
        self._add("📋 задание %s из буфера принято" % name[:8])

    def _ctx(self):
        cfg = self.win.config
        return _DiagCtx(cfg.get("dvr_user", ""), cfg.get("dvr_pwd", ""), self.snap.isChecked(), self.sdcb.isChecked())

    def _add(self, text):
        self.logw.addItem("%s  %s" % (time.strftime("%H:%M:%S"), text))
        self.logw.scrollToBottom()
        if self.logw.count() > 800:
            self.logw.takeItem(0)

    def _toggle(self):
        if self.worker is not None:
            self._stop()
            return
        try:
            key = diag_key_bytes(self.key.text())
        except Exception as e:
            self._add("⚠️ Ключ: %s — нажми «Новый ключ»" % e)
            return
        repo, token = self.repo.text().strip(), self.token.text().strip()
        if "/" not in repo or not token:
            self._add("⚠️ Укажи репозиторий (владелец/имя) и токен")
            return
        cfg = self.win.config
        cfg["diag_repo"] = repo
        cfg["diag_token"] = _diag_protect(token)
        cfg["diag_key"] = _diag_protect(self.key.text().strip())
        cfg["diag_snap"] = self.snap.isChecked()
        cfg["diag_sd"] = self.sdcb.isChecked()
        save_config(cfg)
        store = DiagLocal(repo[6:]) if repo.startswith("local:") else DiagGithub(repo, token)
        self.worker = DiagAgentWorker(store, key, self._ctx, cfg.get("diag_done", []))
        self.worker.log.connect(self._add)
        self.worker.status.connect(self.state.setText)
        self.worker.start()
        self.btn.setText("⏹  Остановить")
        for w in (self.repo, self.token, self.key):
            w.setEnabled(False)
        self._add("агент запущен: %s" % repo)

    def _stop(self):
        w = self.worker
        self.worker = None
        if w is not None:
            w.stop()
            w.wait(5000)
            done = list(dict.fromkeys(list(self.win.config.get("diag_done", [])) + w.new_done))[-500:]
            self.win.config["diag_done"] = done
            save_config(self.win.config)
        self.btn.setText("▶  Запустить")
        for x in (self.repo, self.token, self.key):
            x.setEnabled(True)
        self.state.setText("⏹ Остановлен")

    def closeEvent(self, e):
        self._stop()
        super().closeEvent(e)


def open_diag_agent(win):
    if not is_admin_user():
        return
    dlg = getattr(win, "_diag_dlg", None)
    try:
        if dlg is not None and dlg.isVisible():
            dlg.raise_(); dlg.activateWindow()
            return
    except RuntimeError:
        pass
    win._diag_dlg = DiagAgentDialog(win)
    win._diag_dlg.show()

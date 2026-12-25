# -*- coding: utf-8 -*-
# MAoS · модуль «mw_main» — главное окно: создание, обновления, хоткеи, трей, вкладки.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class MainWindow(_MwAchvAdmin, _MwCard, _MwSd, _MwCardExtra, _MwRouters, _MwDvr, _MwPingScanPc, _MwTools, _MwOtbivki, _MwSql, _MwAd, _MwRadio, QMainWindow):

    RMS_EXE     = r"C:\Program Files (x86)\Remote Manipulator System - Viewer\rutview.exe"
    ATOL_EXE    = r"C:\Program Files (x86)\ATOL\Drivers10\KKT\bin\fptr10_t.exe"
    MICROSIP_LNK = r"C:\ProgramData\Microsoft\Windows\Start Menu\Programs\MicroSIP"

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setWindowTitle("MAoS")
        if os.path.exists(ICON_FILE):
            self.setWindowIcon(QIcon(ICON_FILE))
        # при крупном размере интерфейса окно не должно требовать больше, чем есть на экране
        try:
            _ag = QApplication.primaryScreen().availableGeometry()
            _aw, _ah = _ag.width(), _ag.height()
        except Exception:
            _aw, _ah = 1920, 1080
        _mw, _mh = min(880, _aw - 20), min(660, _ah - 20)
        self.setMinimumSize(_mw, _mh)
        self.resize(max(_mw, min(1060, _aw - 40)), max(_mh, min(760, _ah - 40)))
        self._resizing   = False
        self._resize_dir = None
        self._MARGIN     = 6

        self.df             = None
        self.config         = _theme.migrate_config(load_config())
        _UI_COMPACT[0] = bool(self.config.get("ui_compact", False))
        # Тема включается ДО построения интерфейса — виджеты сразу
        # создаются в её цветах (а не перекрашиваются потом).
        try:
            _theme.set_theme(self.config.get("theme"),
                             int(self.config.get("ui_scale", 100)) / 100.0)
        except Exception:
            pass
        _UI_ANIM["on"] = bool(self.config.get("ui_animations", True))   # анимации интерфейса
        _UI_ANIM["tab"] = self.config.get("tab_anim", "vslide")
        apply_runtime_settings(self.config)

        # Восстанавливаем позицию/размер окна, если включено в настройках
        # (по умолчанию включено) и есть что восстанавливать. ВАЖНО: если
        # сохранённые координаты не попадают ни на один текущий монитор
        # (отключили второй экран, сменили разрешение и т.п.) — окно
        # безрамочное, вытащить его обратно руками нельзя, поэтому в этом
        # случае просто игнорируем сохранённое и остаёмся на дефолтной,
        # гарантированно видимой позиции.
        if self.config.get("remember_geometry", True):
            geo = self.config.get("window_geometry")
            if geo and isinstance(geo, dict):
                try:
                    from PyQt5.QtCore import QRect as _QRect
                    candidate = _QRect(int(geo["x"]), int(geo["y"]), int(geo["w"]), int(geo["h"]))
                    fits = (candidate.width() >= 400 and candidate.height() >= 300 and
                            any(screen.geometry().intersects(candidate)
                                for screen in QApplication.screens()))
                    if fits:
                        self.setGeometry(candidate)
                    else:
                        logging.warning("Сохранённая геометрия окна вне экрана, игнорирую: %s", geo)
                except Exception:
                    pass

        self.scan_thread    = None
        self.scan_worker    = None
        self.sip_worker     = None
        self.sip_thread     = None
        self.card_thread    = None
        self.card_worker    = None
        self._scan_found    = 0
        self._drag_pos      = None
        self._ping_sessions = {}
        self._pc_ping_worker = None
        self._pc_ping_thread = None

        # ── Хоткеи ───────────────────────────────────────────────────
        self._hotkeys          = load_hotkeys()
        self._hk_registered_ids = []
        self._hk_id_map         = {}
        self._hk_armed          = None   # хоткей, ожидающий второе сочетание цепочки
        self._hk_chord_timer    = None

        # Достижения — счётчики и уже показанные разблокировки локально,
        # плюс копия разблокировок на общей шаре для лидерборда. ВАЖНО:
        # это должно быть готово ДО _build_ui() — вкладка «Достижения»
        # строится прямо внутри него и сразу читает self._achv_my_unlocked.
        self._achv_counters, self._achv_my_unlocked = _achv_load_local()

        self._build_ui()
        self._child_procs = []   # все дочерние Popen-процессы
        self.setMouseTracking(True)
        self.centralWidget().setMouseTracking(True)
        self._apply_static_styles()
        self.theme = ThemeEngine(self)
        self.theme.apply(self.config)
        self._pet = None
        QTimer.singleShot(1500, self._pet_apply)      # мышка прибегает чуть позже окна

        self._setup_tray_icon()

        # Достижения, продолжение: показ тоста для достижений по времени
        # запуска — делаем уже после того, как окно полностью готово,
        # чтобы AchvToast мог корректно встать в угол готового окна.
        self._achv_init_launch_time()

        # Синхронизация логов на общую шару — для админ-панели, чтобы можно
        # было посмотреть логи/краши любого пользователя удалённо.
        self._admin_sync_logs()
        self._admin_sync_timer = QTimer(self)
        self._admin_sync_timer.setInterval(10 * 60 * 1000)   # раз в 10 минут
        self._admin_sync_timer.timeout.connect(self._admin_sync_logs)
        self._admin_sync_timer.start()

        # Присутствие: раз в минуту отмечаемся на шаре — админка показывает,
        # кто сейчас в программе.
        self._presence_started = time.time()
        self._presence_beat()
        self._presence_timer = QTimer(self)
        self._presence_timer.setInterval(PRESENCE_BEAT_SEC * 1000)
        self._presence_timer.timeout.connect(self._presence_beat)
        self._presence_timer.start()

        # Сетевые реквизиты: копия Excel на шаре (первая проверка через минуту
        # после запуска, дальше — раз в NET_SYNC_CHECK_SEC)
        self._net_sync_busy = False
        self._net_sync_timer = QTimer(self)
        self._net_sync_timer.setInterval(NET_SYNC_CHECK_SEC * 1000)
        self._net_sync_timer.timeout.connect(self._net_sync_tick)
        self._net_sync_timer.start()

        # Аварийные выключатели: опрос файла на шаре раз в 2 минуты
        self._flags_busy = False
        self._flags_timer = QTimer(self)
        self._flags_timer.setInterval(120 * 1000)
        self._flags_timer.timeout.connect(self._flags_poll)
        self._flags_timer.start()
        QTimer.singleShot(5 * 1000, self._flags_poll)
        QTimer.singleShot(60 * 1000, self._net_sync_tick)

        self._startup_worker = StartupWorker()
        self._startup_thread = StartupThread(self._startup_worker)
        self._startup_worker.done.connect(self._on_startup_done)
        self._startup_thread.start()

        self._start_sip_watcher()
        # Регистрируем сохранённые хоткеи (после того как у окна появится HWND)
        QTimer.singleShot(1000, self._hk_register_all)
        # Проверка обновлений в фоне (через 3 сек после запуска)
        QTimer.singleShot(3000, self._check_for_updates)
        # ...и затем периодически — на случай, если первая проверка
        # не удалась из-за сетевого сбоя (таймаут/SSL на корпоративной сети).
        self._upd_periodic_timer = QTimer(self)
        self._upd_periodic_timer.setInterval(25 * 60 * 1000)  # 25 минут
        self._upd_periodic_timer.timeout.connect(self._check_for_updates)
        self._upd_periodic_timer.start()

    def _on_startup_done(self, df, err):
        if df is not None:
            self.df = df
        elif err:
            self.show_error(str(err))

    # ── Автообновление ────────────────────────────────────────────────
    def _check_for_updates(self):
        # Обновление уже найдено и баннер показан — не дёргаем GitHub заново.
        if getattr(self, "_update_banner", None) is not None and self._update_banner.isVisible():
            return
        # Предыдущая проверка ещё не завершилась — не запускаем вторую поверх.
        prev_thread = getattr(self, "_upd_thread", None)
        if prev_thread is not None and prev_thread.isRunning():
            return
        self._upd_worker = UpdateChecker()
        self._upd_thread = UpdateThread(self._upd_worker)
        self._upd_worker.update_available.connect(self._on_update_available)
        self._upd_thread.start()

    def _on_update_available(self, new_ver, changelog, full_update=False, zip_version="", mode=""):
        self._update_text_lbl.setText("🆕  Доступно обновление  %s  →  %s" % (APP_VERSION, new_ver))
        short_log = (changelog[:80] + "…") if len(changelog) > 80 else changelog
        self._update_log_lbl.setText(short_log)
        self._update_new_ver  = new_ver
        self._update_full     = full_update
        self._update_zip_ver  = zip_version or new_ver
        self._update_mode     = mode or ("full" if full_update else "exe")
        if self._update_mode == "modules":
            self._update_text_lbl.setText(
                "🆕  Обновление %s → %s  (быстрое — только изменённые модули)" % (APP_VERSION, new_ver))
        elif full_update:
            self._update_text_lbl.setText(
                "🆕  Обновление %s → %s  (полная переустановка)" % (APP_VERSION, new_ver))
        self._update_banner.setVisible(True)
        if getattr(self, "_upd_periodic_timer", None) is not None:
            self._upd_periodic_timer.stop()

    # ── Обновление по модулям ───────────────────────────────────────────
    def _do_module_update(self):
        """Качает с GitHub только изменённые модули (обычно сотни КБ), кладёт их
        в папку modules_upd рядом с exe и предлагает перезапуск."""
        boot = maos_boot_info()
        if not boot:
            self._update_mode = "full"; self._update_full = True
            return self._do_update()
        want = getattr(self, "_update_new_ver", "")
        dlg = QDialog(self)
        dlg.setWindowTitle("Обновление MAoS")
        dlg.setFixedWidth(420)
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowCloseButtonHint)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;}"
            "QLabel{color:#e2e8f0;background:transparent;}"
            "QProgressBar{background:#1e2130;border:none;border-radius:6px;height:18px;}"
            "QProgressBar::chunk{background:#3b82f6;border-radius:6px;}")
        vl = QVBoxLayout(dlg); vl.setContentsMargins(24, 24, 24, 24); vl.setSpacing(12)
        title_lbl = QLabel("⬇️  Скачиваю изменённые модули…")
        title_lbl.setStyleSheet("font-size:14px;font-weight:700;color:#f1f5f9;")
        vl.addWidget(title_lbl)
        file_lbl = QLabel("Подготовка…")
        file_lbl.setStyleSheet("font-size:11px;color:#64748b;")
        vl.addWidget(file_lbl)
        bar = QProgressBar(); bar.setRange(0, 100); bar.setValue(0)
        vl.addWidget(bar)
        dlg.show(); QApplication.processEvents()

        worker = ModuleUpdateWorker(boot, want)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        self._modupd_keep = (worker, thread)

        def _on_progress(pct, text):
            bar.setValue(pct); file_lbl.setText(text)

        def _on_done(ok, text):
            thread.quit()
            dlg.close()
            if not ok:
                QMessageBox.warning(self, "Обновление MAoS",
                                    "Не получилось скачать модули:\n%s\n\n"
                                    "Попробуй ещё раз через пару минут или скачай полный пакет "
                                    "(⚙️ Настройки → Загрузки)." % text)
                return
            self._update_banner.setVisible(False)
            r = QMessageBox.question(self, "Обновление MAoS",
                                     "✅  Обновление %s скачано (%s).\n\nПерезапустить MAoS сейчас?" % (want, text),
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
            if r == QMessageBox.Yes:
                app_restart(self)

        worker.progress.connect(_on_progress)
        worker.done.connect(_on_done)
        thread.start()

    def _modules_rollback(self):
        """Убирает скачанные модули — при следующем запуске MAoS работает на тех,
        что пришли с полным пакетом."""
        boot = maos_boot_info() or {}
        d = boot.get("override_dir")
        r = QMessageBox.question(self, "Откат обновления",
                                 "Вернуть версию %s (из полного пакета) и перезапустить MAoS?"
                                 % boot.get("bundled_version", "?"),
                                 QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r != QMessageBox.Yes or not d:
            return
        try:
            bad = d + ".bad"
            if os.path.isdir(bad):
                shutil.rmtree(bad, ignore_errors=True)
            if os.path.isdir(d):
                os.rename(d, bad)
        except Exception as e:
            QMessageBox.warning(self, "Откат обновления", "Не получилось: %s" % e)
            return
        app_restart(self)

    # ── Хоткеи (глобальные горячие клавиши) ─────────────────────────────
    def nativeEvent(self, eventType, message):
        try:
            if eventType in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
                import ctypes.wintypes as _wintypes
                msg = _wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    if msg.wParam == _HK_CHORD_ID:
                        self._hk_chord_fire()
                    else:
                        hk = self._hk_id_map.get(msg.wParam)
                        if hk:
                            if hk.get("vk2"):
                                self._hk_arm_chord(hk)
                            else:
                                self._hk_run(hk)
        except Exception as e:
            logging.warning("nativeEvent (hotkeys): %s", e)
        return super().nativeEvent(eventType, message)

    def _hk_unregister_all(self):
        user32 = ctypes.windll.user32
        hwnd = int(self.winId())
        self._hk_chord_cancel()
        for hk_id in self._hk_registered_ids:
            user32.UnregisterHotKey(hwnd, hk_id)
        self._hk_registered_ids = []
        self._hk_id_map = {}

    def _hk_register_all(self):
        """Перерегистрирует первые сочетания всех включённых хоткеев (второе,
        цепочное сочетание регистрируется временно — см. _hk_arm_chord).
        Вызывать после любого изменения списка."""
        self._hk_unregister_all()
        user32 = ctypes.windll.user32
        hwnd = int(self.winId())
        next_id = 1
        failed = []
        for hk in self._hotkeys:
            if not hk.get("enabled", True):
                continue
            ok = user32.RegisterHotKey(hwnd, next_id, hk.get("mods", 0), hk.get("vk", 0))
            if ok:
                self._hk_id_map[next_id] = hk
                self._hk_registered_ids.append(next_id)
            else:
                failed.append(hk.get("combo_text", "?"))
            next_id += 1
        if failed and hasattr(self, "_hk_status_lbl"):
            self._hk_status_lbl.setText(
                "⚠️  Не удалось занять: %s (уже используется другой программой)" % ", ".join(failed))
        elif hasattr(self, "_hk_status_lbl"):
            self._hk_status_lbl.setText("")

    def _hk_arm_chord(self, hk):
        """Первое сочетание цепочки сработало — временно регистрируем второе
        и ждём его в течение _HK_CHORD_TIMEOUT_MS, иначе отменяем."""
        self._hk_chord_cancel()   # снимаем предыдущее ожидание, если было
        user32 = ctypes.windll.user32
        hwnd = int(self.winId())
        ok = user32.RegisterHotKey(hwnd, _HK_CHORD_ID, hk.get("mods2", 0), hk.get("vk2", 0))
        if not ok:
            logging.warning("Не удалось временно занять второе сочетание цепочки %s", hk.get("combo2_text"))
            return
        self._hk_armed = hk
        if hasattr(self, "_hk_status_lbl"):
            self._hk_status_lbl.setText("⌨  Жду второе сочетание: %s…" % hk.get("combo2_text", "?"))
        if getattr(self, "_hk_chord_timer", None) is None:
            self._hk_chord_timer = QTimer(self)
            self._hk_chord_timer.setSingleShot(True)
            self._hk_chord_timer.timeout.connect(self._hk_chord_cancel)
        self._hk_chord_timer.start(_HK_CHORD_TIMEOUT_MS)

    def _hk_chord_fire(self):
        """Второе сочетание цепочки нажато вовремя — выполняем действие."""
        hk = self._hk_armed
        self._hk_chord_disarm()
        if hk:
            self._hk_run(hk)

    def _hk_chord_cancel(self):
        """Тайм-аут ожидания второго сочетания истёк — просто снимаем ожидание."""
        if self._hk_armed is not None and hasattr(self, "_hk_status_lbl"):
            self._hk_status_lbl.setText("")
        self._hk_chord_disarm()

    def _hk_chord_disarm(self):
        if getattr(self, "_hk_chord_timer", None) is not None:
            self._hk_chord_timer.stop()
        if self._hk_armed is not None:
            try:
                ctypes.windll.user32.UnregisterHotKey(int(self.winId()), _HK_CHORD_ID)
            except Exception:
                pass
        self._hk_armed = None

    def _hk_run(self, hk):
        """Запускает выполнение шагов хоткея в фоновом потоке (не блокируя GUI)."""
        steps = hk.get("steps", [])
        if not steps:
            return
        t = threading.Thread(target=self._hk_execute_steps, args=(list(steps),), daemon=True)
        t.start()

    @staticmethod
    def _hk_execute_steps(steps):
        import time as _time
        # Пользователь может ещё физически держать Ctrl/Alt/Shift (которыми
        # был нажат сам хоткей) — принудительно отпускаем их на уровне ОС,
        # иначе весь текст ниже прожмётся как сочетания клавиш, а не введётся.
        _release_stuck_modifiers()
        _time.sleep(0.05)
        for step in steps:
            st = step.get("type")
            try:
                if st == "text":
                    _send_text_ahk(step.get("value", ""))
                elif st == "key":
                    vk = VK_CODES.get(str(step.get("value", "")).lower())
                    if vk:
                        _send_vk_press(vk)
                elif st == "delay":
                    ms = int(step.get("value", 0) or 0)
                    _time.sleep(max(0, ms) / 1000.0)
            except Exception as e:
                logging.warning("Hotkey step failed (%s): %s", st, e)
            _time.sleep(0.01)

    def _hk_refresh_list(self):
        self._hk_list.clear()
        for i, hk in enumerate(self._hotkeys):
            steps_preview = " → ".join(
                ("«%s»" % (s.get("value", "")[:12] + ("…" if len(s.get("value", "")) > 12 else ""))
                 if s.get("type") == "text" else
                 s.get("value", "") if s.get("type") == "key" else
                 "%sмс" % s.get("value", 0))
                for s in hk.get("steps", [])
            )
            combo_display = hk.get("combo_text", "?")
            if hk.get("vk2"):
                combo_display += "  →  " + hk.get("combo2_text", "?")

            item = QListWidgetItem()
            row = QWidget()
            rl = QHBoxLayout(row); rl.setContentsMargins(8, 6, 8, 6); rl.setSpacing(10)

            chk = QCheckBox()
            chk.setChecked(hk.get("enabled", True))
            chk.stateChanged.connect(lambda state, idx=i: self._hk_toggle(idx, state))
            rl.addWidget(chk)

            info = QVBoxLayout(); info.setSpacing(2)
            combo_lbl = lbl(combo_display,
                            "color:#3b82f6;font-size:13px;font-weight:700;background:transparent;border:none;")
            steps_lbl = lbl(steps_preview or "(нет шагов)",
                             "color:#94a3b8;font-size:11px;background:transparent;border:none;")
            info.addWidget(combo_lbl); info.addWidget(steps_lbl)
            rl.addLayout(info, 1)

            edit_btn = QPushButton("Изм."); edit_btn.setFixedSize(52, 30)
            del_btn  = QPushButton("Удал."); del_btn.setFixedSize(52, 30)
            for b in (edit_btn, del_btn):
                b.setStyleSheet(
                    "QPushButton{background:#2d3748;border:none;color:#e2e8f0;"
                    "font-size:11px;font-weight:600;border-radius:6px;padding:0;}"
                    "QPushButton:hover{background:#3b4759;color:#fff;}")
            edit_btn.clicked.connect(lambda _, idx=i: self._hk_edit(idx))
            del_btn.clicked.connect(lambda _, idx=i: self._hk_delete(idx))
            rl.addWidget(edit_btn); rl.addWidget(del_btn)

            item.setSizeHint(row.sizeHint())
            self._hk_list.addItem(item)
            self._hk_list.setItemWidget(item, row)

    def _hk_toggle(self, idx, state):
        if 0 <= idx < len(self._hotkeys):
            self._hotkeys[idx]["enabled"] = bool(state)
            save_hotkeys(self._hotkeys)
            self._hk_register_all()

    def _hk_add(self):
        dlg = _HotkeyEditDialog(parent=self)
        if dlg.exec_() == QDialog.Accepted:
            hk = dlg.get_result()
            hk["enabled"] = True
            # Не даём повесить два действия на одну и ту же (первую) комбинацию
            for existing in self._hotkeys:
                if existing.get("mods") == hk["mods"] and existing.get("vk") == hk["vk"]:
                    QMessageBox.warning(self, "Занято",
                        "Комбинация %s уже используется другим хоткеем." % hk["combo_text"])
                    return
            self._hotkeys.append(hk)
            save_hotkeys(self._hotkeys)
            self._hk_refresh_list()
            self._hk_register_all()
            self._achv_track("hotkeys_created")

    def _hk_edit(self, idx):
        if not (0 <= idx < len(self._hotkeys)): return
        dlg = _HotkeyEditDialog(hotkey=self._hotkeys[idx], parent=self)
        if dlg.exec_() == QDialog.Accepted:
            hk = dlg.get_result()
            hk["enabled"] = self._hotkeys[idx].get("enabled", True)
            for j, existing in enumerate(self._hotkeys):
                if j != idx and existing.get("mods") == hk["mods"] and existing.get("vk") == hk["vk"]:
                    QMessageBox.warning(self, "Занято",
                        "Комбинация %s уже используется другим хоткеем." % hk["combo_text"])
                    return
            self._hotkeys[idx] = hk
            save_hotkeys(self._hotkeys)
            self._hk_refresh_list()
            self._hk_register_all()

    def _hk_delete(self, idx):
        if not (0 <= idx < len(self._hotkeys)): return
        hk = self._hotkeys[idx]
        reply = QMessageBox.question(
            self, "Удалить хоткей",
            "Удалить хоткей %s?" % hk.get("combo_text", "?"),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes: return
        del self._hotkeys[idx]
        save_hotkeys(self._hotkeys)
        self._hk_refresh_list()
        self._hk_register_all()

    def _tab_hotkeys(self):
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 10, 0, 0); lay.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.addWidget(lbl("⌨️  ХОТКЕИ", "color:#64748b;font-size:11px;font-weight:700;letter-spacing:2px;"))
        hdr.addStretch()
        add_btn = QPushButton("➕  Добавить хоткей")
        add_btn.setFixedHeight(32)
        add_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;color:#fff;border:none;border-radius:6px;"
            "font-size:12px;font-weight:700;padding:0 14px;}"
            "QPushButton:hover{background:#2563eb;}"
        )
        add_btn.clicked.connect(self._hk_add)
        hdr.addWidget(add_btn)
        lay.addLayout(hdr)

        hint = lbl(
            "Глобальные горячие клавиши — работают в любом окне (как в AutoHotkey). "
            "Задай сочетание клавиш и последовательность действий: напечатать текст, "
            "нажать клавишу (например Tab) или подождать. Любая клавиша (не только Num), "
            "а если комбинация занята другой программой — сделай цепочку из двух сочетаний "
            "(«Ctrl+K, затем Ctrl+D»), как в VS Code.",
            "color:#475569;font-size:11px;background:transparent;border:none;", wrap=True
        )
        lay.addWidget(hint)

        self._hk_status_lbl = lbl("", "color:#f59e0b;font-size:11px;background:transparent;border:none;")
        lay.addWidget(self._hk_status_lbl)

        self._hk_list = QListWidget()
        self._hk_list.setStyleSheet(
            "QListWidget{background:#1e2130;border:1px solid #2d3748;border-radius:8px;}"
            "QListWidget::item{border-bottom:1px solid #2d3748;}"
        )
        lay.addWidget(self._hk_list, 1)

        self._hk_refresh_list()
        return w

    def _do_update(self):
        """Скачивает обновление с GitHub и перезапускает приложение."""
        if getattr(self, "_update_mode", "") == "modules":
            return self._do_module_update()
        full_update = getattr(self, '_update_full', False)

        if getattr(sys, 'frozen', False):
            dst_exe = sys.executable
        else:
            dst_exe = os.path.join(BASE_DIR, UPDATE_EXE_NAME)
        dst_dir = os.path.dirname(dst_exe)

        download_url  = ("https://github.com/%s/releases/download/%s/MAoS_full.zip" % (
            GH_REPO, getattr(self, '_update_zip_ver', ''))) if full_update else GH_DOWNLOAD_URL
        download_name = "MAoS_full.zip" if full_update else UPDATE_EXE_NAME

        # ── Диалог прогресса ─────────────────────────────────────────
        dlg = QDialog(self)
        dlg.setWindowTitle("Обновление MAoS")
        dlg.setFixedWidth(420)
        dlg.setWindowFlags(dlg.windowFlags() & ~Qt.WindowCloseButtonHint)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;}"
            "QLabel{color:#e2e8f0;background:transparent;}"
            "QProgressBar{background:#1e2130;border:none;border-radius:6px;height:18px;}"
            "QProgressBar::chunk{background:#3b82f6;border-radius:6px;}"
        )
        vl = QVBoxLayout(dlg); vl.setContentsMargins(24, 24, 24, 24); vl.setSpacing(12)

        title_lbl = QLabel("⬇️  Скачиваю%s с GitHub…" % (" полное обновление" if full_update else " обновление"))
        title_lbl.setStyleSheet("font-size:14px;font-weight:700;color:#f1f5f9;background:transparent;")
        vl.addWidget(title_lbl)

        file_lbl = QLabel("Подготовка…")
        file_lbl.setStyleSheet("font-size:11px;color:#64748b;background:transparent;")
        vl.addWidget(file_lbl)

        bar = QProgressBar()
        bar.setRange(0, 100); bar.setValue(0)
        bar.setTextVisible(True); bar.setFormat("%p%")
        vl.addWidget(bar)

        speed_lbl = QLabel("")
        speed_lbl.setStyleSheet("font-size:11px;color:#475569;background:transparent;")
        vl.addWidget(speed_lbl)

        dlg.show(); QApplication.processEvents()

        # ── Воркер скачивания ─────────────────────────────────────────
        class _DownloadWorker(QObject):
            progress = pyqtSignal(int, str, str)
            done     = pyqtSignal(bool, str)

            def __init__(self, url, dst_exe):
                super().__init__()
                self._url    = url
                self._dst    = dst_exe

            def run(self):
                import urllib.request as _ur
                import ssl as _ssl
                import time as _t

                # SSL контекст — GitHub требует TLS, игнорируем проверку сертификата
                ctx = _ssl.create_default_context()
                ctx.check_hostname = False
                ctx.verify_mode    = _ssl.CERT_NONE

                MAX_RETRIES = 3
                last_err    = None

                for attempt in range(1, MAX_RETRIES + 1):
                    try:
                        req  = _ur.Request(self._url, headers={"User-Agent": "MAoS-Updater"})
                        resp = _ur.urlopen(req, timeout=30, context=ctx)
                        total = int(resp.headers.get("Content-Length", 0))
                        tmp   = self._dst + ".new"
                        downloaded = 0; chunk = 1024 * 256
                        t0 = _t.time()
                        self.progress.emit(0, "⬇️  MAoS.exe", "")
                        with open(tmp, "wb") as f:
                            while True:
                                buf = resp.read(chunk)
                                if not buf: break
                                f.write(buf)
                                downloaded += len(buf)
                                elapsed = _t.time() - t0 or 0.001
                                speed_b = downloaded / elapsed
                                if speed_b >= 1024*1024:
                                    speed = "%.1f MB/s" % (speed_b/1024/1024)
                                else:
                                    speed = "%.0f KB/s" % (speed_b/1024)
                                pct = int(downloaded / total * 100) if total else 0
                                self.progress.emit(pct, "⬇️  MAoS.exe  (%s / %s)" % (
                                    "%.1f MB" % (downloaded/1024/1024),
                                    "%.1f MB" % (total/1024/1024) if total else "?"
                                ), speed)
                        self.progress.emit(100, "✅  Готово!", "")
                        self.done.emit(True, tmp)
                        return  # успех — выходим
                    except Exception as e:
                        last_err = e
                        if attempt < MAX_RETRIES:
                            self.progress.emit(0, "⚠️  Попытка %d из %d…" % (attempt + 1, MAX_RETRIES), "")
                            _t.sleep(2)

                self.done.emit(False, str(last_err))

        worker = _DownloadWorker(download_url, dst_exe)
        import logging as _log
        _log.warning("Update download URL: %r, full=%r", download_url, full_update)
        thread = _SafeThread()
        worker.moveToThread(thread)
        thread.started.connect(worker.run)

        def _on_progress(pct, fname, speed):
            bar.setValue(pct); file_lbl.setText(fname); speed_lbl.setText(speed)
            QApplication.processEvents()

        def _on_done(ok, result):
            thread.quit()
            if not ok:
                dlg.close()
                QMessageBox.critical(self, "Ошибка обновления", result)
                return
            tmp_file = result
            title_lbl.setText("🔄  Перезапускаю…")
            file_lbl.setText("Приложение перезапустится автоматически")
            speed_lbl.setText(""); QApplication.processEvents()

            pid = os.getpid()
            import tempfile
            bat = ["@echo off", ":wait_loop",
                'tasklist /FI "PID eq %d" /NH 2>nul | find "%d" >nul' % (pid, pid),
                "if not errorlevel 1 (", "    timeout /t 1 /nobreak >nul", "    goto wait_loop", ")",
                "timeout /t 1 /nobreak >nul",
                "taskkill /F /IM chromedriver.exe >nul 2>&1",
            ]
            if full_update:
                # Создаём PS1 скрипт для распаковки
                import tempfile as _tf2
                ps1_path = os.path.join(_tf2.gettempdir(), "maos_unzip.ps1")
                ps1_content = (
                    "Add-Type -Assembly System.IO.Compression.FileSystem\n"
                    "$zip = [System.IO.Compression.ZipFile]::OpenRead('%s')\n"
                    "foreach ($entry in $zip.Entries) {\n"
                    "    $dest = [IO.Path]::Combine('%s', $entry.FullName)\n"
                    "    [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($dest)) | Out-Null\n"
                    "    if ($entry.Name -ne '') {\n"
                    "        [System.IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $dest, $true)\n"
                    "    }\n"
                    "}\n"
                    "$zip.Dispose()\n"
                ) % (tmp_file.replace(chr(92), "/"), dst_dir.replace(chr(92), "/"))
                with open(ps1_path, "w", encoding="utf-8") as _f:
                    _f.write(ps1_content)
                bat += [
                    'powershell -NoProfile -ExecutionPolicy Bypass -File "%s"' % ps1_path,
                    'del /F /Q "%s"' % tmp_file,
                ]
            else:
                bat += ['move /Y "%s" "%s" >nul 2>&1' % (tmp_file, dst_exe)]
            bat += ['start "" "%s"' % dst_exe, 'del "%~f0"']

            bat_path = os.path.join(tempfile.gettempdir(), "maos_update.bat")
            with open(bat_path, "w", encoding="cp1251") as f:
                f.write("\r\n".join(bat))
            subprocess.Popen(bat_path,
                creationflags=subprocess.CREATE_NEW_CONSOLE | subprocess.CREATE_NEW_PROCESS_GROUP,
                close_fds=True, shell=True)

            for proc in list(getattr(self, "_child_procs", [])):
                try:
                    if proc.poll() is None: proc.kill()
                except Exception: pass
            try:
                global _card_session; _card_session.quit()
            except Exception: pass
            QApplication.quit()

        worker.progress.connect(_on_progress)
        worker.done.connect(_on_done)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)
        self._upd_copy_worker = worker
        self._upd_copy_thread = thread
        thread.start()

        thread.start()


    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            d = self._get_resize_dir(e.pos())
            if d:
                self._resizing          = True
                self._resize_dir        = d
                self._resize_start_pos  = e.globalPos()
                self._resize_start_geom = self.geometry()
            else:
                self._resizing = False
                self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._resizing and e.buttons() == Qt.LeftButton:
            self._do_resize(e.globalPos())
        elif e.buttons() == Qt.LeftButton and self._drag_pos:
            self.move(e.globalPos() - self._drag_pos)
        else:
            d = self._get_resize_dir(e.pos())
            cursors = {
                'l': Qt.SizeHorCursor,  'r': Qt.SizeHorCursor,
                't': Qt.SizeVerCursor,  'b': Qt.SizeVerCursor,
                'tl': Qt.SizeFDiagCursor, 'br': Qt.SizeFDiagCursor,
                'tr': Qt.SizeBDiagCursor, 'bl': Qt.SizeBDiagCursor,
            }
            self.setCursor(QCursor(cursors[d]) if d else QCursor(Qt.ArrowCursor))

    def _get_resize_dir(self, pos):
        x, y, w, h, m = pos.x(), pos.y(), self.width(), self.height(), self._MARGIN
        left   = x < m
        right  = x > w - m
        top    = y < m
        bottom = y > h - m
        if top    and left:  return 'tl'
        if top    and right: return 'tr'
        if bottom and left:  return 'bl'
        if bottom and right: return 'br'
        if left:   return 'l'
        if right:  return 'r'
        if top:    return 't'
        if bottom: return 'b'
        return None

    def _do_resize(self, global_pos):
        d  = self._resize_dir
        dx = global_pos.x() - self._resize_start_pos.x()
        dy = global_pos.y() - self._resize_start_pos.y()
        g  = self._resize_start_geom
        x, y, w, h = g.x(), g.y(), g.width(), g.height()
        min_w, min_h = self.minimumWidth(), self.minimumHeight()
        if 'r' in d: w = max(min_w, w + dx)
        if 'b' in d: h = max(min_h, h + dy)
        if 'l' in d:
            new_w = max(min_w, w - dx); x = x + w - new_w; w = new_w
        if 't' in d:
            new_h = max(min_h, h - dy); y = y + h - new_h; h = new_h
        self.setGeometry(x, y, w, h)

    def mouseReleaseEvent(self, e):
        self._drag_pos   = None
        self._resizing   = False
        self._resize_dir = None
        self.setCursor(QCursor(Qt.ArrowCursor))

    def _spawn(self, *args, **kwargs):
        """subprocess.Popen с авторегистрацией в _child_procs для clean shutdown."""
        proc = subprocess.Popen(*args, **kwargs)
        self._child_procs.append(proc)
        # Чистим завершённые процессы чтобы список не рос
        self._child_procs = [p for p in self._child_procs if p.poll() is None]
        return proc

    def _setup_tray_icon(self):
        """Иконка в трее — используется настройкой «Сворачивать в трей
        вместо закрытия». Создаём всегда (недорого), а решает, срабатывать
        ли при закрытии, сам closeEvent по значению config."""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            self._tray_icon = None
            return
        icon = QIcon(ICON_FILE) if os.path.exists(ICON_FILE) else self.windowIcon()
        self._tray_icon = QSystemTrayIcon(icon, self)
        self._tray_icon.setToolTip("MAoS — Manager Assist of Support")

        menu = QMenu()
        act_open = menu.addAction("Открыть MAoS")
        act_open.triggered.connect(self._tray_restore)
        if abs(float(self.config.get("ui_zoom", 1.0) or 1.0) - 1.0) > 0.001:
            act_zoom = menu.addAction("Обычный размер интерфейса (перезапуск)")
            act_zoom.triggered.connect(self._reset_zoom)
        if (maos_boot_info() or {}).get("source") == "override":
            act_rb = menu.addAction("Откатить обновление модулей (перезапуск)")
            act_rb.triggered.connect(self._modules_rollback)
        menu.addSeparator()
        act_quit = menu.addAction("Выход")
        act_quit.triggered.connect(self._tray_quit)
        self._tray_icon.setContextMenu(menu)

        def _on_activated(reason):
            if reason == QSystemTrayIcon.Trigger or reason == QSystemTrayIcon.DoubleClick:
                self._tray_restore()
        self._tray_icon.activated.connect(_on_activated)
        self._tray_icon.show()

    def _reset_zoom(self):
        self.config["ui_zoom"] = 1.0
        save_config(self.config)
        app_restart(self)

    def _tray_restore(self):
        self.showNormal()
        self.activateWindow()
        self.raise_()

    def _tray_quit(self):
        self._really_quit = True
        self.close()

    def closeEvent(self, event):
        # «Свернуть в трей вместо закрытия» — если включено и это не выход
        # через пункт трея «Выход» (тот сначала ставит _really_quit=True).
        if self.config.get("minimize_to_tray", False) and not getattr(self, "_really_quit", False):
            event.ignore()
            self.hide()
            if hasattr(self, "_tray_icon") and self._tray_icon:
                self._tray_icon.showMessage(
                    "MAoS", "Свёрнуто в трей — программа продолжает работать в фоне.",
                    QSystemTrayIcon.Information, 2000)
            return

        event.accept()
        try:                                         # радио: тишина и «я больше не слушаю»
            if getattr(self, "_radio_player", None):
                self._radio_player.stop()
            if getattr(self, "_radio_on", False):
                radio_heartbeat(False)
        except Exception:
            pass

        if hasattr(self, "_common_otb_timer"):
            self._common_otb_timer.stop()
        if hasattr(self, "_admin_sync_timer"):
            self._admin_sync_timer.stop()
        if hasattr(self, "_card_ping_timer"):
            self._card_ping_timer.stop()
        if hasattr(self, "_presence_timer"):
            self._presence_timer.stop()
        try:
            if getattr(self, "_afk_win", None) is not None:
                self._afk_win._save()
        except Exception:
            pass
        # Убираем свою отметку, чтобы в админке пропасть сразу, а не через
        # пару минут. Отдельным потоком с ограничением по времени — чтобы
        # недоступная шара не задерживала закрытие программы.
        try:
            _t = threading.Thread(target=remove_presence, daemon=True)
            _t.start()
            _t.join(1.5)
        except Exception:
            pass

        # Запоминаем позицию/размер окна (если включено — по умолчанию да)
        if self.config.get("remember_geometry", True):
            try:
                g = self.geometry()
                self.config["window_geometry"] = {"x": g.x(), "y": g.y(), "w": g.width(), "h": g.height()}
            except Exception:
                pass

        # Снимаем глобальные хоткеи
        try:
            self._hk_unregister_all()
        except Exception:
            pass

        # Сохраняем конфиг при закрытии
        try:
            self.config["tab_order"] = [btn.text().strip() for btn in self._side_btns]
            save_config(self.config)
        except Exception:
            pass

        # Закрываем окно Линия и оверлей
        if hasattr(self, '_line_window') and self._line_window:
            try:
                if hasattr(self._line_window, '_overlay') and self._line_window._overlay:
                    self._line_window._overlay.close()
                self._line_window._timer.stop()
                self._line_window.close()
            except Exception:
                pass

        # Останавливаем всех воркеров
        if self.sip_worker:
            self.sip_worker.stop()
        self._pc_stop_ping()
        for s in self._ping_sessions.values():
            if s.get('worker'): s['worker'].stop()
        if self.scan_worker:
            self.scan_worker.stop()

        # Закрываем браузеры, дочерние процессы и потоки
        def _cleanup():
            global _card_session

            # 1. Убиваем все отслеживаемые дочерние процессы (putty, cmd, rms, atol...)
            for proc in list(getattr(self, '_child_procs', [])):
                try:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=2)
                except Exception:
                    pass

            # 2. Корректно закрываем Selenium-сессию карточки
            try: _card_session.quit()
            except Exception: pass
            try:
                # Здесь мы не в GUI-потоке — только останавливаем процесс
                w = getattr(self, "_dvr_audio_worker", None)
                if w is not None:
                    w.stop()
            except Exception: pass

            # 3. Принудительно убиваем chromedriver и chrome (headless)
            for exe_name in ("chromedriver.exe",):
                try:
                    subprocess.run(
                        ["taskkill", "/F", "/IM", exe_name],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        creationflags=NO_WINDOW, timeout=5
                    )
                except Exception: pass

            # 4. Ждём QThread-потоки максимум 2 сек каждый
            for t in (
                getattr(self, 'sip_thread',      None),
                getattr(self, '_pc_ping_thread', None),
                getattr(self, 'scan_thread',     None),
                getattr(self, 'card_thread',     None),
                getattr(self, '_startup_thread', None),
            ):
                if t and t.isRunning():
                    if not t.wait(2000):
                        t.terminate()
                        t.wait(500)

        import threading as _threading
        _threading.Thread(target=_cleanup, daemon=True).start()

    def _on_theme_applied(self, cfg):
        """Настройки изменились (тема, фон, затемнение, масштаб…).
        Цвета интерфейса переводит theme.py — здесь только сохраняем и
        передаём движку темы."""
        self.config.update(cfg)
        save_config(self.config)
        apply_runtime_settings(self.config)
        self.theme.apply(self.config)
        self._pet_apply()

    # ── мышка-питомец ────────────────────────────────────────────────
    def _pet_apply(self):
        want = bool(self.config.get("pet_enabled", True))
        pet = getattr(self, "_pet", None)
        if want and pet is None:
            try:
                self._pet = PetMouse(self)
            except Exception as ex:
                logging.warning("Мышка: %s", ex)
                self._pet = None
        elif not want and pet is not None:
            pet.shutdown()
            self._pet = None
        elif pet is not None:
            pet.apply_config()

    def _pet_action(self, act):
        if act == "summon":
            if self._pet is not None:
                self._pet.shutdown(); self._pet = None
            self.config["pet_enabled"] = True
            save_config(self.config)
            self._pet_apply()
            return
        pet = getattr(self, "_pet", None)
        if pet is None:
            return
        if act == "feed":
            pet.feed()
        elif act == "meme":
            pet.fetch_meme(asked=True)
        elif act == "wardrobe":
            sp = getattr(self, "_settings_panel", None)
            if sp is not None:
                try:
                    sp.show_below(self.settings_btn)
                    sp.open_pet_tab()
                    sp.scroll_to_wardrobe()
                except Exception:
                    pass
        elif act == "diary":
            sp = getattr(self, "_settings_panel", None)
            if sp is not None and sp.isVisible():
                sp.hide()
            pet.open_diary()
        elif act.startswith("game:"):
            sp = getattr(self, "_settings_panel", None)
            if sp is not None and sp.isVisible():
                sp.hide()
            pet.start_game(act[5:])

    def moveEvent(self, e):
        super().moveEvent(e)
        pet = getattr(self, "_pet", None)
        if pet is not None and not self.isMaximized():
            try:
                d = e.pos() - e.oldPos()
                if abs(d.x()) < 400 and abs(d.y()) < 400:      # не реагируем на прыжки между мониторами
                    pet.on_window_moved(d.x(), d.y())
            except RuntimeError:
                pass

    def resizeEvent(self, e):
        super().resizeEvent(e)
        pet = getattr(self, "_pet", None)
        if pet is not None:
            try:
                pet.on_resize()
            except RuntimeError:
                pass

    def _apply_static_styles(self):
        """Стили виджетов, которые задаются не при создании, а здесь — один
        раз после построения интерфейса. Цвета — классические: в цвета
        выбранной темы их переводит theme.py (как и все остальные стили)."""
        accent, card, border = "#3b82f6", "#1e2130", "#2d3748"
        input_bg, console_bg = "#0a0d14", "#0a0d14"
        accent_light = "#60a5fa"
        input_hover = "#2d3748"

        sep_ss  = "background:%s;max-width:1px;border:none;margin:4px 6px;" % border
        sep2_ss = "background:%s;max-width:1px;border:none;" % border
        card_ss = "QWidget{background:%s;border:1px solid %s;border-radius:8px;}" % (card, border)
        inp_ss  = ("QLineEdit{background:%s;border:1px solid %s;border-radius:6px;"
                   "color:#e2e8f0;font-size:13px;padding:0 10px;}"
                   "QLineEdit:focus{border-color:%s;}") % (input_bg, border, accent)
        cmb_ss  = ("QComboBox{background:%s;border:1px solid %s;border-radius:6px;"
                   "padding:2px 10px;color:#e2e8f0;font-size:12px;}"
                   "QComboBox::drop-down{border:none;width:20px;}"
                   "QComboBox QAbstractItemView{background:%s;color:#e2e8f0;"
                   "selection-background-color:%s;border:1px solid %s;}") % (
                       card, border, card, accent, border)
        btn_primary = ("QPushButton{background:%s;border:none;color:#fff;"
                       "border-radius:6px;font-weight:700;}"
                       "QPushButton:hover{background:%s;}"
                       "QPushButton:disabled{background:%s;color:#475569;border:1px solid %s;}") % (
                           accent, accent_light, card, border)
        btn_ss  = ("QPushButton{background:%s;border:1px solid %s;color:#e2e8f0;"
                   "border-radius:6px;font-size:12px;}"
                   "QPushButton:hover{background:%s;color:#fff;border-color:%s;}"
                   "QPushButton:disabled{color:#475569;}") % (
                       card, border, input_bg, accent)

        # ── Разделители ───────────────────────────────────────────────
        for attr in ('_sep_hotbar', '_sep_sidebar'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(sep_ss if attr == '_sep_hotbar' else sep2_ss)

        # ── ПК вкладка ────────────────────────────────────────────────
        pc_card_ss = "QWidget{background:%s;border:1px solid %s;border-radius:8px;}" % (card, border)
        for attr in ('_pc_hw', '_pc_ipw', '_pc_stw'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(pc_card_ss)
        # Кнопки ПК вкладки
        if hasattr(self, 'pc_rms_btn'):
            self.pc_rms_btn.setStyleSheet(
                "QPushButton{background:%s;border:none;color:#fff;border-radius:6px;"
                "font-weight:700;font-size:13px;}"
                "QPushButton:hover{background:%s;}" % (
                    accent, accent_light))
        for attr in ('pc_ping_btn', 'pc_copy_btn'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(btn_ss)
        # Левая панель кнопок ПК
        if hasattr(self, '_pc_tab_widget'):
            for btn in self._pc_tab_widget.findChildren(QPushButton):
                if btn.objectName() not in ('pc_rms_btn',):
                    btn.setStyleSheet(btn_ss)

        # ── Хотбар кнопки (правильные имена) ────────────────────────
        hb_btn_ss = (
            "QPushButton{background:%scc;border:1px solid %s;color:#e2e8f0;"
            "border-radius:8px;font-size:12px;font-weight:600;padding:6px 10px;}"
            "QPushButton:hover{background:%s;border-color:%s;color:#fff;}" % (
                card, border, input_bg, accent))
        for attr in ('hb_ping_btn', 'hb_rms_btn', 'hb_scan_btn', 'hb_otb_btn',
                     'hb_sql_btn', 'hb_dvr_btn'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(hb_btn_ss)

        # ── SQL вкладка ───────────────────────────────────────────────
        for attr in ('_sql_run_btn',):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(btn_primary)
        for attr in ('_sql_type_combo',):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(cmb_ss)
        for inp in ('_sql_p_store', '_sql_p_route', '_sql_t_order', '_sql_r_removal'):
            w = getattr(self, inp, None)
            if w: w.setStyleSheet(inp_ss)

        # ── Кнопки вкладки Пинг ──────────────────────────────────────
        ping_btn_ss = (
            "QPushButton{background:%s;border:none;border-radius:8px;"
            "color:#e2e8f0;font-size:13px;font-weight:600;padding:6px 14px;}"
            "QPushButton:hover{background:%s;color:#ffffff;}"
            "QPushButton:pressed{background:%s;color:#ffffff;}"
        ) % (input_bg, input_hover, accent)
        for attr in ('ping_btn', 'ping_cont_btn', 'ping_ip_btn', 'ping_ip_cont_btn'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(ping_btn_ss)

        # ── Пинг / Скан QTabWidget ───────────────────────────────────
        tab_ss = (
            "QTabWidget::pane{border:none;background:transparent;padding:0;}"
            "QTabBar{background:transparent;}"
            "QTabBar::tab{background:rgba(255,255,255,0.06);color:#94a3b8;"
            "padding:5px 14px;border-radius:6px 6px 0 0;margin-right:3px;"
            "font-size:12px;min-width:90px;border-bottom:2px solid transparent;}"
            "QTabBar::tab:selected{background:rgba(255,255,255,0.12);color:#ffffff;"
            "font-weight:700;border-bottom:2px solid %s;}"
            "QTabBar::tab:hover{background:rgba(255,255,255,0.09);color:#e2e8f0;}"
        ) % accent
        for attr in ('ping_tabs', 'scan_tabs'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(tab_ss)

        # ── Скан вкладка ──────────────────────────────────────────────
        for attr in ('scan_btn', 'scan_stop_btn'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(btn_primary if attr == 'scan_btn' else btn_ss)
        for attr in ('_scan_store_input', '_scan_from', '_scan_to'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(inp_ss)

        # ── DVR вкладка ───────────────────────────────────────────────
        for attr in ('_dvr_connect_btn',):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(btn_primary)
        for attr in ('_dvr_stop_btn',):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(
                "QPushButton{background:#7f1d1d;border:1px solid #ef4444;color:#fca5a5;"
                "border-radius:6px;font-size:12px;font-weight:700;}"
                "QPushButton:hover{background:#991b1b;}"
                "QPushButton:disabled{background:%s;border-color:%s;color:#475569;}" % (card, border))
        for attr in ('_dvr_host', '_dvr_user', '_dvr_pwd', '_dvr_shop', '_dvr_ip', '_dvr_ip_port'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(inp_ss)
        for attr in ('_dvr_reg', '_dvr_src', '_dvr_type', '_dvr_fps'):
            w = getattr(self, attr, None)
            if w: w.setStyleSheet(cmb_ss)
        # DVR grid combo — ищем по имени
        if hasattr(self, '_dvr_grid'):
            self._dvr_grid.setStyleSheet(cmb_ss)

        # ── Отбивки — список ─────────────────────────────────────────
        if hasattr(self, '_otb_list'):
            self._otb_list.setStyleSheet(
                "QTreeWidget{background:%s;border:1px solid %s;border-radius:6px;}"
                "QTreeWidget::item{padding:6px 8px;color:#e2e8f0;border-radius:4px;}"
                "QTreeWidget::item:selected{background:%s;color:#fff;}"
                "QTreeWidget::item:hover{background:%s88;}"
                "QTreeWidget::branch{background:transparent;}" % (
                    console_bg, border, accent, input_bg))

        # ── Отбивки — панель поиска ───────────────────────────────────
        if hasattr(self, '_otb_search'):
            self._otb_search.setStyleSheet(inp_ss)

        # ── Сайдбар кнопки ────────────────────────────────────────────
        if hasattr(self, '_sidebar_btns'):
            for btn in self._sidebar_btns:
                checked = btn.isChecked()
                btn.setStyleSheet(
                    "QPushButton{background:%s;border:none;border-left:3px solid %s;"
                    "color:%s;font-size:12px;border-radius:0;text-align:left;padding:8px 12px;}"
                    "QPushButton:hover{background:%s88;color:#fff;border-left-color:%s;}"
                    "QPushButton:checked{background:%s22;border-left-color:%s;color:%s;font-weight:700;}" % (
                        "transparent", accent if checked else "transparent",
                        "#ffffff" if checked else "#94a3b8",
                        input_bg, border,
                        accent, accent, accent))

        # ── Футер версии ─────────────────────────────────────────────
        if hasattr(self, '_ver_lbl'):
            self._ver_lbl.setStyleSheet(
                "color:%s;font-size:10px;background:transparent;border:none;" % border)

    def _on_creds_saved(self, creds: dict):
        self.config.update(creds)
        save_config(self.config)

    def _on_paths_saved(self, paths: dict):
        self.config.update(paths)
        save_config(self.config)

    def _open_ssh(self, ip):
        import shutil
        putty = shutil.which("putty")
        if putty:
            self._spawn([putty, ip], creationflags=NO_WINDOW); return
        ssh = shutil.which("ssh")
        if ssh:
            self._spawn(["cmd", "/c", "start", "cmd", "/k", "ssh", ip], creationflags=NO_WINDOW); return
        QDesktopServices.openUrl(QUrl("ssh://" + ip))

    # ── Build UI ──────────────────────────────────────────────────────
    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        main = QVBoxLayout(root)
        main.setContentsMargins(0, 0, 0, 0); main.setSpacing(0)

        titlebar = QWidget(); titlebar.setObjectName("titlebar"); titlebar.setFixedHeight(42)
        tb = QHBoxLayout(titlebar); tb.setContentsMargins(16, 0, 8, 0); tb.setSpacing(8)
        tb.addWidget(lbl("🐭", "font-size:16px;background:transparent;"))
        self._title_lbl = lbl("MAoS  —  Manager Assist of Support",
            "font-size:14px;font-weight:700;color:#e2e8f0;background:transparent;")
        tb.addWidget(self._title_lbl)
        tb.addStretch()

        # Тетрис и Дурак перенесены во вкладку Развлечения

        self.sip_toggle_btn = QPushButton("📞")
        self.sip_toggle_btn.setFixedSize(34, 26)
        self.sip_toggle_btn.setObjectName("sipBtn")
        self.sip_toggle_btn.setStyleSheet(_SIP_ON_SS)
        self.sip_toggle_btn.setToolTip(_SIP_ON_TIP)
        self.sip_toggle_btn.setCheckable(True)
        self.sip_toggle_btn.setChecked(True)
        self.sip_toggle_btn.clicked.connect(self._toggle_sip)
        tb.addWidget(self._radio_build_mini())            # общее радио — в шапке
        tb.addSpacing(6)
        tb.addWidget(self.sip_toggle_btn)

        self._line_btn = QPushButton("📋  Линия")
        self._line_btn.setFixedHeight(26)
        self._line_btn.setStyleSheet(
            "QPushButton{background:#1e3a5f;border:none;"
            "border-radius:6px;color:#93c5fd;font-size:12px;font-weight:600;padding:0 10px;}"
            "QPushButton:hover{background:#1d4ed8;color:#fff;}"
        )
        self._line_btn.clicked.connect(self._open_line_window)
        tb.addWidget(self._line_btn)

        self._sd_btn = QPushButton("🎫")
        self._sd_btn.setFixedHeight(26)
        self._sd_btn.setStyleSheet(self._sd_btn_ss())
        self._sd_btn.setToolTip("Мои заявки в SD")
        self._sd_btn.clicked.connect(self._sd_open_my)
        self._sd_btn.setVisible(bool(self.config.get("sd_on", False)))
        tb.addWidget(self._sd_btn)

        # Достижения — вкладка в настройках; проблемные магазины — Ctrl+K → «проблемные»

        self._help_btn = QPushButton("❓")
        self._help_btn.setObjectName("tbBtn")
        self._help_btn.setFixedSize(34, 28)
        self._help_btn.setToolTip("Справка  [F1]")
        self._help_btn.clicked.connect(lambda: open_help(self))
        tb.addWidget(self._help_btn)
        self.settings_btn = QPushButton("⚙️  Настройки")
        self.settings_btn.setFixedHeight(26)
        self.settings_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;"
            "border-radius:6px;color:#cbd5e1;font-size:12px;font-weight:600;padding:0 10px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        self._settings_panel = SettingsPanel(self.config)
        self._settings_panel.theme_applied.connect(self._on_theme_applied)
        self._settings_panel.creds_saved.connect(self._on_creds_saved)
        self._settings_panel.paths_saved.connect(self._on_paths_saved)
        self._settings_panel.config_changed.connect(self._on_theme_applied)
        self._settings_panel.pet_action.connect(self._pet_action)
        achv_page = QWidget()
        achv_page.setStyleSheet("background:transparent;")
        _al = QVBoxLayout(achv_page); _al.setContentsMargins(0, 0, 0, 0)
        _al.addWidget(self._build_achievements_content())
        self._settings_panel.add_page("🏆  Достижения", achv_page, 3, self._achv_render_mine_list)
        self._sd_build_settings()
        QTimer.singleShot(4000, self._sd_start)
        self.settings_btn.clicked.connect(
            lambda: self._settings_panel.show_below(self.settings_btn)
        )
        tb.addWidget(self.settings_btn)

        for sym, obj_name, slot in [
            ("—", "tbBtn",      self.showMinimized),
            ("□", "tbBtn",      lambda: self.showNormal() if self.isMaximized() else self.showMaximized()),
            ("✕", "tbBtnClose", self.close),
        ]:
            w = 40 if obj_name == "tbBtnClose" else 32
            b = QPushButton(sym); b.setFixedSize(w, 28); b.setObjectName(obj_name)
            b.clicked.connect(slot); tb.addWidget(b)
        main.addWidget(titlebar)

        # ── Баннер обновления (скрыт по умолчанию) ──────────────────────
        self._update_banner = QWidget()
        self._update_banner.setFixedHeight(42)
        self._update_banner.setStyleSheet(
            "QWidget{background:#1a3a1a;border-bottom:1px solid #22c55e;}"
        )
        self._update_banner.setVisible(False)
        ub_lay = QHBoxLayout(self._update_banner)
        ub_lay.setContentsMargins(16, 0, 16, 0); ub_lay.setSpacing(10)

        self._update_icon_lbl = QLabel("🔄")
        self._update_icon_lbl.setStyleSheet("background:transparent;font-size:16px;")
        self._update_text_lbl = QLabel("Доступно обновление!")
        self._update_text_lbl.setStyleSheet(
            "background:transparent;color:#86efac;font-size:12px;font-weight:600;"
        )
        self._update_log_lbl = QLabel("")
        self._update_log_lbl.setStyleSheet(
            "background:transparent;color:#4ade80;font-size:11px;"
        )
        self._update_btn = QPushButton("⬇  Обновить")
        self._update_btn.setFixedHeight(28)
        self._update_btn.setStyleSheet(
            "QPushButton{background:#16a34a;border:none;color:#fff;"
            "border-radius:6px;font-weight:700;font-size:12px;padding:0 16px;}"
            "QPushButton:hover{background:#22c55e;}"
        )
        self._update_btn.clicked.connect(self._do_update)

        self._update_close_btn = QPushButton("✕")
        self._update_close_btn.setFixedSize(22, 22)
        self._update_close_btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#4ade80;font-size:12px;}"
            "QPushButton:hover{color:#fff;}"
        )
        self._update_close_btn.clicked.connect(lambda: self._update_banner.setVisible(False))

        ub_lay.addWidget(self._update_icon_lbl)
        ub_lay.addWidget(self._update_text_lbl)
        ub_lay.addWidget(self._update_log_lbl, 1)
        ub_lay.addWidget(self._update_btn)
        ub_lay.addWidget(self._update_close_btn)
        main.addWidget(self._update_banner)

        content = QWidget()
        content.setStyleSheet("background:transparent;")
        self._content_widget = content
        inner = QVBoxLayout(content); inner.setContentsMargins(0, 0, 0, 0); inner.setSpacing(0)
        main.addWidget(content, 1)

        # ── Футер с версией ───────────────────────────────────────────────
        footer = QWidget()
        footer.setFixedHeight(20)
        footer.setStyleSheet("background:transparent;border:none;")
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(12, 0, 12, 0)
        fl.setSpacing(0)
        fl.addStretch()
        ver_lbl = QLabel("v" + APP_VERSION)
        ver_lbl.setStyleSheet(
            "color:#475569;font-size:10px;background:transparent;border:none;"
        )
        fl.addWidget(ver_lbl)
        _bi = maos_boot_info()
        if _bi:
            ver_lbl.setToolTip("Модули: %s (%s)\nЯдро: %s · полный пакет: %s" % (
                _bi.get("version"), "обновление" if _bi.get("source") == "override" else "из полного пакета",
                _bi.get("core"), _bi.get("bundled_version")))
        self._ver_lbl = ver_lbl
        main.addWidget(footer)

        # ── Поле магазина + горячие клавиши ─────────────────────────────
        # shop_input создаём здесь, но добавляем в titlebar (tb уже построен выше)
        self.shop_input = QLineEdit()
        self.shop_input.setPlaceholderText("Номера через Space")
        self.shop_input.setFixedHeight(30)
        self.shop_input.setFixedWidth(180)
        self.shop_input.setObjectName("searchInput")
        self.shop_input.returnPressed.connect(self.search)
        self.shop_input.textChanged.connect(lambda _: self.error_lbl.setText(""))
        self.shop_input.textChanged.connect(self._update_shop_btn_labels)
        self.shop_input._click_count = 0

        def _update_dvr_host(text):
            nums = text.strip().split()
            num = nums[0] if nums else ""
            if num.isdigit() and hasattr(self, '_dvr_host'):
                self._dvr_host.setText("vr%s.kari.com" % num)
        self.shop_input.textChanged.connect(_update_dvr_host)

        def _shop_focus(e, w=self.shop_input):
            QLineEdit.focusInEvent(w, e)
            w._click_count = 0
        def _shop_click(e, w=self.shop_input):
            w._click_count += 1
            QLineEdit.mousePressEvent(w, e)
            if w._click_count == 1:
                QTimer.singleShot(0, w.selectAll)
            elif w._click_count == 2:
                QTimer.singleShot(0, w.deselect)
        self.shop_input.focusInEvent    = _shop_focus
        self.shop_input.mousePressEvent = _shop_click

        self.find_btn = QPushButton()  # заглушка для совместимости
        self.find_btn.hide()

        # Вставляем поле магазина в titlebar (после заголовка, до кнопок управления)
        tb.insertWidget(2, lbl("Магазин:", "color:#64748b;font-size:12px;background:transparent;"))
        tb.insertWidget(3, self.shop_input)

        # RMS к ПК магазина — кнопка в шапке рядом с номером (то же, что Ctrl+R)
        self.hb_rms_btn = QPushButton("🖥 ПК")
        self.hb_rms_btn.setFixedHeight(30)
        self.hb_rms_btn.setCursor(Qt.PointingHandCursor)
        self.hb_rms_btn.setToolTip("Подключиться к ПК магазина по RMS (tp<номер>-1)  ·  Ctrl+R")
        self.hb_rms_btn.clicked.connect(self._hotbar_rms)
        tb.insertWidget(4, self.hb_rms_btn)

        self.error_lbl = lbl("", "background:transparent;color:#f87171;font-size:12px;"
                                  "qproperty-alignment:AlignCenter;", wrap=True)
        inner.addWidget(self.error_lbl)

        # ── Горячие клавиши ──────────────────────────────────────────────
        QShortcut(QKeySequence("Ctrl+E"), self).activated.connect(self._hotbar_ping)
        QShortcut(QKeySequence("Ctrl+R"), self).activated.connect(self._hotbar_rms)
        QShortcut(QKeySequence("Ctrl+T"), self).activated.connect(self._hotbar_scan)
        QShortcut(QKeySequence("Ctrl+G"), self).activated.connect(self._hotbar_otbivki)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self._hotbar_sql)
        QShortcut(QKeySequence("Ctrl+K"), self).activated.connect(self._open_palette)
        QShortcut(QKeySequence("F1"), self).activated.connect(lambda: open_help(self))

        body = QHBoxLayout(); body.setContentsMargins(0, 0, 0, 0); body.setSpacing(0)
        sidebar = QWidget(); sidebar.setObjectName("sidebar"); sidebar.setFixedWidth(170)
        sidebar.setStyleSheet("QWidget#sidebar{background:rgba(15,17,23,0.35);}")
        self._sidebar_widget = sidebar
        side_lay = QVBoxLayout(sidebar); side_lay.setContentsMargins(6, 14, 6, 12); side_lay.setSpacing(6)
        self.stack = QStackedWidget()
        # Тот же самый Qt-баг, что и с _card_stack: QStackedWidget красит себе
        # непрозрачный фон через палитру по умолчанию. Этот стек общий для
        # ВСЕХ вкладок сайдбара, поэтому без явной прозрачности он перекрывает
        # фоновое изображение темы вообще везде, не только на "Карточке".
        self.stack.setStyleSheet("background:transparent;")

        tab_defs_default = [
            ("🏪  Карточка",    self._tab_card()),
            ("📡  Пинг",        self._tab_ping()),
            ("🔭  Сканер",      self._tab_scan()),
            ("🖥️  ПК",          self._tab_pc()),
            ("📋  Отбивки",     self._tab_otbivki()),
            ("🗄️  SQL",          self._tab_sql()),
            ("📷  Видеореги",    self._tab_dvr()),
            ("🎮  Развлечения",  self._tab_games()),
            ("📡  Роутеры",      self._tab_routers()),
            ("⌨️  Хоткеи",       self._tab_hotkeys()),
            ("👤  AD",           self._tab_ad()),
        ]
        if is_admin_user():
            tab_defs_default.append(("🛡️  Админка", self._tab_admin()))

        # Восстанавливаем сохранённый порядок если есть
        # (вкладки, которых больше нет, пропускаем; новые — в конец, порядок не теряется)
        saved_order = self.config.get("tab_order", [])
        label_to_widget = {l: w for l, w in tab_defs_default}
        if saved_order and any(l in label_to_widget for l in saved_order):
            tab_defs = [(l, label_to_widget[l]) for l in saved_order if l in label_to_widget]
            tab_defs += [(l, w) for l, w in tab_defs_default if l not in saved_order]
        else:
            tab_defs = tab_defs_default

        # Сохраняем: label -> widget (для перестройки при drag)
        self._tab_widgets = {l: w for l, w in tab_defs}

        self._side_btns  = []
        self._side_lay   = side_lay   # сохраняем для перестройки
        for i, (label, widget) in enumerate(tab_defs):
            btn = SideTabButton(label)
            btn.clicked.connect(lambda _, idx=i: self._switch_tab(idx))
            btn.move_requested.connect(self._sidebar_move_tab)
            side_lay.addWidget(btn)
            self.stack.addWidget(widget)
            self._side_btns.append(btn)
        side_lay.addStretch()
        self._switch_tab(0)

        body.addWidget(sidebar)
        self._sep_sidebar = QFrame()  # заглушка для совместимости
        # Контейнер для стека с внутренними отступами
        stack_wrap = QWidget()
        stack_wrap.setStyleSheet("background:transparent;")
        sw_lay = QVBoxLayout(stack_wrap)
        sw_lay.setContentsMargins(20, 16, 20, 16)
        sw_lay.setSpacing(0)
        sw_lay.addWidget(self.stack)
        body.addWidget(stack_wrap, 1)
        inner.addLayout(body, 1)

    def _switch_tab(self, idx):
        old_idx = self.stack.currentIndex()
        tr = getattr(self, "_page_tr", None)
        if tr is not None:
            tr.stop()                                   # предыдущий переход ещё шёл — завершаем сразу
            self._page_tr = None
        old_pm = None
        if _UI_ANIM["on"] and _UI_ANIM.get("tab") != "none" and idx != old_idx \
                and self.stack.isVisible() and self.stack.currentWidget() is not None:
            try:
                old_pm = self._stack_snapshot()
            except Exception:
                old_pm = None
        self.stack.setCurrentIndex(idx)
        for i, btn in enumerate(self._side_btns):
            btn.setChecked(i == idx)
        pet = getattr(self, "_pet", None)
        if pet is not None and idx != old_idx:
            try:
                pet.on_tab_changed()
            except RuntimeError:
                pass
        if old_pm is not None and self.stack.currentWidget() is not None:
            try:
                new_pm = self._stack_snapshot()
                # вкладка ниже по меню — «прокрутка вниз», выше — «вверх»
                self._page_tr = _PageTransition(self.stack, old_pm, new_pm,
                                                direction=1 if idx > old_idx else -1, steps=abs(idx - old_idx),
                                                mode=_UI_ANIM.get("tab", "vslide"))
            except Exception as ex:
                logging.debug("переход вкладок: %s", ex)

    def _stack_snapshot(self):
        """Снимок страницы БЕЗ фона окна (прозрачный там, где страница прозрачна).
        Фон под анимацией рисует сам _PageTransition — поэтому фон (картинка, живой
        фон) стоит на месте, а уезжают только страницы."""
        return self.stack.grab()

    def _sidebar_move_tab(self, from_btn, to_btn):
        """Меняет местами вкладки при drag-and-drop в боковой панели."""
        if from_btn is to_btn:
            return

        from_idx = self._side_btns.index(from_btn)
        to_idx   = self._side_btns.index(to_btn)

        # Запоминаем какая вкладка активна сейчас
        current_idx = self.stack.currentIndex()

        # ── 1. Переставляем кнопки в списке ──────────────────────────
        self._side_btns.pop(from_idx)
        self._side_btns.insert(to_idx, from_btn)

        # ── 2. Переставляем виджеты в QStackedWidget ─────────────────
        widget = self.stack.widget(from_idx)
        self.stack.removeWidget(widget)
        self.stack.insertWidget(to_idx, widget)

        # ── 3. Перестраиваем layout боковой панели ────────────────────
        # Убираем все кнопки из layout (кроме stretch в конце)
        while self._side_lay.count() > 0:
            it = self._side_lay.takeAt(0)
            if it.widget():
                it.widget().setParent(None)

        for i, btn in enumerate(self._side_btns):
            btn.clicked.disconnect()
            btn.clicked.connect(lambda _, idx=i: self._switch_tab(idx))
            self._side_lay.addWidget(btn)

        self._side_lay.addStretch()

        # ── 4. Восстанавливаем активную вкладку ──────────────────────
        # Новый индекс текущей вкладки после перестановки
        if current_idx == from_idx:
            new_current = to_idx
        elif from_idx < to_idx:
            new_current = current_idx - 1 if from_idx < current_idx <= to_idx else current_idx
        else:
            new_current = current_idx + 1 if to_idx <= current_idx < from_idx else current_idx

        new_current = max(0, min(new_current, len(self._side_btns) - 1))
        self._switch_tab(new_current)

        # ── 5. Сохраняем новый порядок в конфиг ──────────────────────
        self.config["tab_order"] = [btn.text().strip() for btn in self._side_btns]
        save_config(self.config)

    def _open_device_ping(self, ip, label=""):
        if not hasattr(self, '_device_ping_win') or \
                not self._device_ping_win or \
                not self._device_ping_win.isVisible():
            self._device_ping_win = DevicePingWindow()
            anim_window_show(self._device_ping_win)
        self._device_ping_win.add_ip(ip, label)
        self._device_ping_win.raise_()
        self._device_ping_win.activateWindow()

    def _open_atol_testdriver(self, ip):
        QApplication.clipboard().setText(ip)
        # Ищем по двум путям
        candidates = [
            r"C:\Program Files (x86)\ATOL\Drivers10\KKT\bin\fptr10_t.exe",
            r"C:\Program Files\ATOL\Drivers10\KKT\bin\fptr10_t.exe",
        ]
        exe = next((p for p in candidates if os.path.exists(p)), None)
        if exe:
            try:
                self._spawn([exe], creationflags=NO_WINDOW)
            except Exception as e:
                self.show_error("Ошибка запуска ТестДрайвер: %s" % e)
        else:
            self.show_error("ТестДрайвер Атол не найден.\nОжидаемые пути:\n" + "\n".join(candidates))

    def _call_microsip(self, phone):
        """Открывает MicroSIP и набирает номер через sip: URI."""
        # Оставляем только цифры и +
        digits = re.sub(r"[^\d+]", "", phone)
        if not digits:
            self.show_error("Некорректный номер: %s" % phone)
            return
        # Пробуем запустить через sip: URI — MicroSIP регистрирует этот протокол
        sip_uri = QUrl("sip:%s" % digits)
        opened = QDesktopServices.openUrl(sip_uri)
        if not opened:
            # Fallback: запускаем exe напрямую с номером в аргументе
            lnk = self.MICROSIP_LNK
            # Ищем .lnk или .exe
            exe = None
            for ext in (".lnk", ".exe", ""):
                candidate = lnk + ext if ext else lnk
                if os.path.exists(candidate):
                    exe = candidate
                    break
            if exe:
                try:
                    self._spawn([exe, digits], creationflags=NO_WINDOW)
                except Exception as e:
                    self.show_error("Ошибка запуска MicroSIP: %s" % e)
            else:
                # Последний fallback — просто копируем в буфер
                QApplication.clipboard().setText(digits)
                self.show_error(
                    "MicroSIP не найден.\nНомер скопирован в буфер: %s" % digits
                )

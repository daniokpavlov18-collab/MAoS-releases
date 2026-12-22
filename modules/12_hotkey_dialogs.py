# -*- coding: utf-8 -*-
# MAoS · модуль «hotkey_dialogs» — диалоги хоткеев.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class _HotkeyCaptureDialog(QDialog):
    """Модальное окно: 'нажми нужное сочетание клавиш' — как в биндинге игр."""
    def __init__(self, parent=None):
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint)
        self.setFixedSize(380, 180)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(
            "_HotkeyCaptureDialog{background:#0f1117;border:2px solid #3b82f6;border-radius:10px;}")
        self.result_mods = 0
        self.result_vk   = 0
        self.result_text = ""

        vl = QVBoxLayout(self); vl.setContentsMargins(24, 22, 24, 22); vl.setSpacing(8)
        title = lbl("⌨  Нажми нужное сочетание клавиш",
                    "color:#e2e8f0;font-size:14px;font-weight:700;background:transparent;border:none;")
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        vl.addWidget(title)
        self._preview = lbl("…", "color:#3b82f6;font-size:22px;font-weight:700;"
                                  "background:transparent;border:none;")
        self._preview.setAlignment(Qt.AlignCenter)
        vl.addWidget(self._preview)
        self._error_lbl = lbl("", "color:#f59e0b;font-size:11px;background:transparent;border:none;")
        self._error_lbl.setAlignment(Qt.AlignCenter)
        self._error_lbl.setWordWrap(True)
        vl.addWidget(self._error_lbl)
        vl.addStretch()
        hint = lbl("Esc — отмена", "color:#475569;font-size:11px;background:transparent;border:none;")
        hint.setAlignment(Qt.AlignCenter)
        vl.addWidget(hint)
        self.setFocusPolicy(Qt.StrongFocus)

    def showEvent(self, e):
        super().showEvent(e)
        self.setFocus()

    def keyPressEvent(self, e):
        key = e.key()
        if key == Qt.Key_Escape:
            self.result_vk = 0
            self.reject()
            return
        # Ждём основную клавишу — чистые модификаторы игнорируем
        if key in (Qt.Key_Control, Qt.Key_Alt, Qt.Key_Shift, Qt.Key_Meta):
            return

        mods = e.modifiers()
        win_mods = 0
        parts = []
        if mods & Qt.ControlModifier: win_mods |= MOD_CONTROL; parts.append("Ctrl")
        if mods & Qt.AltModifier:     win_mods |= MOD_ALT;     parts.append("Alt")
        if mods & Qt.ShiftModifier:   win_mods |= MOD_SHIFT;   parts.append("Shift")
        if mods & Qt.MetaModifier:    win_mods |= MOD_WIN;     parts.append("Win")

        vk, name = _qt_key_to_vk(key, mods)
        if vk is None:
            self._error_lbl.setText("Эту клавишу нельзя использовать")
            return
        if not win_mods:
            self._error_lbl.setText("Нужен хотя бы один модификатор (Ctrl/Alt/Shift/Win)")
            return

        parts.append(name)
        self.result_mods = win_mods
        self.result_vk   = vk
        self.result_text = "+".join(parts)
        self.accept()


class _HotkeyEditDialog(QDialog):
    """Редактор одного хоткея: комбинация клавиш + последовательность шагов."""
    def __init__(self, hotkey=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Хоткей")
        self.setFixedSize(480, 620)
        self.setStyleSheet(
            "QDialog{background:#0f1117;}"
            "QLabel{color:#e2e8f0;font-size:12px;background:transparent;}"
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "padding:6px 10px;color:#f1f5f9;font-size:13px;}"
            "QLineEdit:focus{border-color:#3b82f6;}"
            "QListWidget{background:#1e2130;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;}"
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:6px 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        self._mods  = 0
        self._vk    = 0
        self._combo_text = ""
        self._mods2 = 0
        self._vk2   = 0
        self._combo2_text = ""
        self._steps = []

        if hotkey:
            self._mods  = hotkey.get("mods", 0)
            self._vk    = hotkey.get("vk", 0)
            self._combo_text = hotkey.get("combo_text", "")
            self._mods2 = hotkey.get("mods2", 0)
            self._vk2   = hotkey.get("vk2", 0)
            self._combo2_text = hotkey.get("combo2_text", "")
            self._steps = [dict(s) for s in hotkey.get("steps", [])]

        vl = QVBoxLayout(self); vl.setContentsMargins(20, 20, 20, 20); vl.setSpacing(10)

        vl.addWidget(lbl("Сочетание клавиш", "color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;"))
        combo_row = QHBoxLayout()
        self._combo_edit = QLineEdit(self._combo_text)
        self._combo_edit.setReadOnly(True)
        self._combo_edit.setPlaceholderText("не задано")
        rec_btn = QPushButton("🎥  Записать")
        rec_btn.clicked.connect(self._record_combo)
        combo_row.addWidget(self._combo_edit, 1)
        combo_row.addWidget(rec_btn)
        vl.addLayout(combo_row)

        vl.addWidget(lbl(
            "Второе сочетание (необязательно) — цепочка вида «Ctrl+K, затем Ctrl+D», "
            "как в VS Code. Позволяет использовать любые клавиши, не боясь конфликтов "
            "с другими программами: занята постоянно только первая комбинация.",
            "color:#64748b;font-size:10px;", wrap=True))
        combo2_row = QHBoxLayout()
        self._combo2_edit = QLineEdit(self._combo2_text)
        self._combo2_edit.setReadOnly(True)
        self._combo2_edit.setPlaceholderText("не задано")
        rec2_btn = QPushButton("🎥  Записать")
        rec2_btn.clicked.connect(self._record_combo2)
        clear2_btn = QPushButton("✕")
        clear2_btn.setFixedWidth(32)
        clear2_btn.setToolTip("Убрать второе сочетание")
        clear2_btn.clicked.connect(self._clear_combo2)
        combo2_row.addWidget(self._combo2_edit, 1)
        combo2_row.addWidget(rec2_btn)
        combo2_row.addWidget(clear2_btn)
        vl.addLayout(combo2_row)

        vl.addWidget(lbl("Шаги (выполняются по порядку)",
                          "color:#94a3b8;font-size:11px;font-weight:700;letter-spacing:1px;"))
        self._steps_list = QListWidget()
        self._steps_list.setSelectionMode(QListWidget.SingleSelection)
        vl.addWidget(self._steps_list, 1)

        add_row = QHBoxLayout(); add_row.setSpacing(6)
        add_text_btn  = QPushButton("📝 + Текст")
        add_key_btn   = QPushButton("⌨️ + Клавиша")
        add_delay_btn = QPushButton("⏱ + Задержка")
        add_text_btn.clicked.connect(self._add_text_step)
        add_key_btn.clicked.connect(self._add_key_step)
        add_delay_btn.clicked.connect(self._add_delay_step)
        add_row.addWidget(add_text_btn); add_row.addWidget(add_key_btn); add_row.addWidget(add_delay_btn)
        vl.addLayout(add_row)

        edit_row = QHBoxLayout(); edit_row.setSpacing(6)
        up_btn   = QPushButton("▲"); down_btn = QPushButton("▼")
        edit_btn = QPushButton("Изменить"); del_btn = QPushButton("Удалить")
        up_btn.setFixedWidth(36); down_btn.setFixedWidth(36)
        up_btn.clicked.connect(lambda: self._move_step(-1))
        down_btn.clicked.connect(lambda: self._move_step(1))
        edit_btn.clicked.connect(self._edit_selected_step)
        del_btn.clicked.connect(self._delete_selected_step)
        edit_row.addWidget(up_btn); edit_row.addWidget(down_btn)
        edit_row.addStretch()
        edit_row.addWidget(edit_btn); edit_row.addWidget(del_btn)
        vl.addLayout(edit_row)

        bot_row = QHBoxLayout()
        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        save_btn = QPushButton("💾 Сохранить")
        save_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;color:#fff;border-radius:6px;"
            "font-weight:700;padding:8px 20px;}"
            "QPushButton:hover{background:#2563eb;}"
        )
        save_btn.clicked.connect(self._on_save)
        bot_row.addWidget(cancel_btn); bot_row.addStretch(); bot_row.addWidget(save_btn)
        vl.addLayout(bot_row)

        self._refresh_steps_list()

    # ── Запись комбинации ───────────────────────────────────────────
    def _record_combo(self):
        dlg = _HotkeyCaptureDialog(self)
        dlg.move(self.geometry().center() - dlg.rect().center())
        if dlg.exec_() == QDialog.Accepted and dlg.result_vk:
            self._mods = dlg.result_mods
            self._vk   = dlg.result_vk
            self._combo_text = dlg.result_text
            self._combo_edit.setText(self._combo_text)

    def _record_combo2(self):
        dlg = _HotkeyCaptureDialog(self)
        dlg.move(self.geometry().center() - dlg.rect().center())
        if dlg.exec_() == QDialog.Accepted and dlg.result_vk:
            self._mods2 = dlg.result_mods
            self._vk2   = dlg.result_vk
            self._combo2_text = dlg.result_text
            self._combo2_edit.setText(self._combo2_text)

    def _clear_combo2(self):
        self._mods2 = 0
        self._vk2   = 0
        self._combo2_text = ""
        self._combo2_edit.setText("")

    # ── Шаги ─────────────────────────────────────────────────────────
    def _step_display(self, step):
        st = step.get("type")
        if st == "text":
            v = step.get("value", "")
            preview = v if len(v) <= 40 else v[:40] + "…"
            return "📝 Текст: %s" % preview.replace("\n", "⏎")
        if st == "key":
            return "⌨️ Клавиша: %s" % step.get("value", "")
        if st == "delay":
            return "⏱ Задержка: %s мс" % step.get("value", 0)
        return "?"

    def _refresh_steps_list(self):
        self._steps_list.clear()
        for step in self._steps:
            self._steps_list.addItem(self._step_display(step))

    def _add_text_step(self):
        text, ok = QInputDialog.getMultiLineText(self, "Текст", "Что напечатать:")
        if ok and text:
            self._steps.append({"type": "text", "value": text})
            self._refresh_steps_list()

    def _add_key_step(self):
        names = sorted(VK_CODES.keys())
        name, ok = QInputDialog.getItem(self, "Клавиша", "Какую клавишу нажать:", names, 0, False)
        if ok and name:
            self._steps.append({"type": "key", "value": name})
            self._refresh_steps_list()

    def _add_delay_step(self):
        ms, ok = QInputDialog.getInt(self, "Задержка", "Сколько миллисекунд ждать:", 200, 0, 60000, 50)
        if ok:
            self._steps.append({"type": "delay", "value": ms})
            self._refresh_steps_list()

    def _edit_selected_step(self):
        idx = self._steps_list.currentRow()
        if idx < 0: return
        step = self._steps[idx]
        if step["type"] == "text":
            text, ok = QInputDialog.getMultiLineText(self, "Текст", "Что напечатать:", step.get("value", ""))
            if ok:
                step["value"] = text
        elif step["type"] == "key":
            names = sorted(VK_CODES.keys())
            cur = step.get("value", "")
            start_idx = names.index(cur) if cur in names else 0
            name, ok = QInputDialog.getItem(self, "Клавиша", "Какую клавишу нажать:", names, start_idx, False)
            if ok and name:
                step["value"] = name
        elif step["type"] == "delay":
            ms, ok = QInputDialog.getInt(self, "Задержка", "Сколько миллисекунд ждать:",
                                          int(step.get("value", 200)), 0, 60000, 50)
            if ok:
                step["value"] = ms
        self._refresh_steps_list()
        self._steps_list.setCurrentRow(idx)

    def _delete_selected_step(self):
        idx = self._steps_list.currentRow()
        if idx < 0: return
        del self._steps[idx]
        self._refresh_steps_list()

    def _move_step(self, direction):
        idx = self._steps_list.currentRow()
        new_idx = idx + direction
        if idx < 0 or not (0 <= new_idx < len(self._steps)): return
        self._steps[idx], self._steps[new_idx] = self._steps[new_idx], self._steps[idx]
        self._refresh_steps_list()
        self._steps_list.setCurrentRow(new_idx)

    def _on_save(self):
        if not self._vk:
            QMessageBox.warning(self, "Не заполнено", "Сначала запиши сочетание клавиш.")
            return
        if not self._steps:
            QMessageBox.warning(self, "Не заполнено", "Добавь хотя бы один шаг.")
            return
        self.accept()

    def get_result(self):
        return {
            "mods": self._mods,
            "vk": self._vk,
            "combo_text": self._combo_text,
            "mods2": self._mods2,
            "vk2": self._vk2,
            "combo2_text": self._combo2_text,
            "steps": self._steps,
        }

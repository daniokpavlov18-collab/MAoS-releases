# -*- coding: utf-8 -*-
# MAoS · модуль «mw_otbivki» — главное окно: отбивки.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.

class _MwOtbivki:
    """Часть MainWindow (отбивки). Методы работают как методы главного окна."""


    # ── Вкладка Отбивки ──────────────────────────────────────────────

    def _otb_load(self):
        """Загружает отбивки из файла."""
        try:
            with open(OTBIVKI_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {
                "categories": ["ТСД", "Планшет", "ПК", "ИБП", "WI-FI"],
                "items": []
            }

    def _otb_save(self, data):
        try:
            with open(OTBIVKI_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logging.error("otbivki save: %s", e)
        try:
            _otb_refresh_bg()          # шаблоны в браузере увидят правку сразу
        except Exception:
            pass

    def _tab_otbivki(self):
        import base64
        w = QWidget()
        lay = QVBoxLayout(w); lay.setContentsMargins(0, 10, 0, 0); lay.setSpacing(8)

        # Заголовок + кнопка новой отбивки
        hdr = QHBoxLayout()
        hdr.addWidget(lbl("📋  ОТБИВКИ", "color:#64748b;font-size:11px;font-weight:700;letter-spacing:2px;"))
        hdr.addStretch()
        # Добавление отбивок только через ПКМ и двойной клик
        # Управление папками только через ПКМ

        _io_ss = (
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 10px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        exp_btn = QPushButton("📤  Экспорт")
        exp_btn.setFixedHeight(30)
        exp_btn.setStyleSheet(_io_ss)
        exp_btn.setToolTip("Экспортировать отбивки и категории в ZIP-файл")
        exp_btn.clicked.connect(self._otb_export)

        imp_btn = QPushButton("📥  Импорт")
        imp_btn.setFixedHeight(30)
        imp_btn.setStyleSheet(_io_ss)
        imp_btn.setToolTip("Импортировать отбивки из ZIP-файла")
        imp_btn.clicked.connect(self._otb_import)

        txt_btn = QPushButton("📄  Из TXT")
        txt_btn.setFixedHeight(30)
        txt_btn.setStyleSheet(_io_ss)
        txt_btn.setToolTip("Добавить отбивку из TXT-файла")
        txt_btn.clicked.connect(self._otb_import_txt)

        self._otb_share_all_btn = QPushButton("🌐  Поделиться всеми")
        self._otb_share_all_btn.setFixedHeight(30)
        self._otb_share_all_btn.setToolTip("Опубликовать ВСЕ свои отбивки в общие — видно всем пользователям МАоС")
        self._otb_share_all_btn.setStyleSheet(_io_ss)
        self._otb_share_all_btn.clicked.connect(self._otb_share_all)
        hdr.addWidget(imp_btn); hdr.addWidget(txt_btn); hdr.addWidget(exp_btn); hdr.addWidget(self._otb_share_all_btn)
        lay.addLayout(hdr)

        self._otb_mode = "personal"
        self._cotb_cache = []
        self._otb_current_common = None

        # Скрытый QComboBox для совместимости с _otb_refresh/_otb_save_order
        self._otb_cat_combo = QComboBox()
        self._otb_cat_combo.hide()

        # Поиск
        search_row = QHBoxLayout(); search_row.setSpacing(6)
        search_row.addWidget(lbl("🔍", "color:#64748b;font-size:13px;"))
        self._otb_search = QLineEdit()
        self._otb_search.setFixedHeight(30)
        self._otb_search.setPlaceholderText("Поиск по названию и содержимому...")
        self._otb_search.setStyleSheet(
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "padding:2px 10px;color:#e2e8f0;font-size:12px;}"
            "QLineEdit:focus{border-color:#3b82f6;}"
        )
        self._otb_search.textChanged.connect(
            lambda: self._otb_render_common_tree() if self._otb_mode == "common" else self._otb_refresh())
        clr_btn = QPushButton("✕")
        clr_btn.setFixedSize(30, 30)
        clr_btn.setToolTip("Очистить поиск")
        clr_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#64748b;"
            "border-radius:6px;font-size:11px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        clr_btn.clicked.connect(lambda: self._otb_search.clear())
        search_row.addWidget(self._otb_search, 1)
        search_row.addWidget(clr_btn)
        lay.addLayout(search_row)

        # Список отбивок слева + просмотр справа
        split = QHBoxLayout(); split.setSpacing(8)

        # Левая панель — переключатель режима прямо над деревом + список
        left = QWidget()
        left.setFixedWidth(220)
        left_lay = QVBoxLayout(left); left_lay.setContentsMargins(0,0,0,0); left_lay.setSpacing(4)

        mode_row = QHBoxLayout(); mode_row.setSpacing(4)
        self._otb_mode_personal_btn = QPushButton("👤  Личные")
        self._otb_mode_common_btn   = QPushButton("🌐  Общие")
        for b in (self._otb_mode_personal_btn, self._otb_mode_common_btn):
            b.setFixedHeight(28); b.setCheckable(True)
            b.setStyleSheet(
                "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
                "border-radius:6px;font-size:12px;font-weight:600;padding:0 10px;}"
                "QPushButton:hover{background:#2d3748;color:#fff;}"
                "QPushButton:checked{background:#1e3a5f;border:1px solid #3b82f6;color:#93c5fd;}"
            )
        self._otb_mode_personal_btn.setChecked(True)
        self._otb_mode_personal_btn.clicked.connect(lambda: self._otb_set_mode("personal"))
        self._otb_mode_common_btn.clicked.connect(lambda: self._otb_set_mode("common"))
        mode_row.addWidget(self._otb_mode_personal_btn, 1)
        mode_row.addWidget(self._otb_mode_common_btn, 1)
        left_lay.addLayout(mode_row)

        self._otb_list = OtbListWidget()
        self._otb_list.setColumnCount(1)
        self._otb_list.setHeaderHidden(True)
        self._otb_list.setRootIsDecorated(False)
        self._otb_list.setIndentation(12)
        self._otb_list.setStyleSheet(
            "QTreeWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;}"
            "QTreeWidget::item{padding:6px 8px;color:#e2e8f0;border-radius:4px;}"
            "QTreeWidget::item:selected{background:#3b82f6;color:#fff;}"
            "QTreeWidget::item:hover{background:#1e2130;}"
            "QTreeWidget::branch{background:transparent;color:#ffffff;}"
            "QTreeWidget::branch:closed:has-children{"
            "  image:none;"
            "}"
            "QTreeWidget::branch:open:has-children{"
            "  image:none;"
            "}"
        )
        # Белые стрелки через кастомный стиль
        from PyQt5.QtWidgets import QProxyStyle, QStyle
        from PyQt5.QtGui import QPainter, QPen, QColor as _QC
        from PyQt5.QtCore import QRect as _QR

        class _WhiteBranchStyle(QProxyStyle):
            def drawPrimitive(self, element, option, painter, widget=None):
                if element in (QStyle.PE_IndicatorArrowRight, QStyle.PE_IndicatorArrowDown,
                               QStyle.PE_IndicatorBranch):
                    if element == QStyle.PE_IndicatorArrowRight:
                        painter.save()
                        painter.setRenderHint(QPainter.Antialiasing)
                        pen = QPen(_QC("#ffffff")); pen.setWidth(2)
                        painter.setPen(pen)
                        r = option.rect
                        cx, cy = r.center().x(), r.center().y()
                        painter.drawLine(cx - 3, cy - 4, cx + 3, cy)
                        painter.drawLine(cx + 3, cy, cx - 3, cy + 4)
                        painter.restore()
                        return
                    elif element == QStyle.PE_IndicatorArrowDown:
                        painter.save()
                        painter.setRenderHint(QPainter.Antialiasing)
                        pen = QPen(_QC("#ffffff")); pen.setWidth(2)
                        painter.setPen(pen)
                        r = option.rect
                        cx, cy = r.center().x(), r.center().y()
                        painter.drawLine(cx - 4, cy - 2, cx, cy + 3)
                        painter.drawLine(cx, cy + 3, cx + 4, cy - 2)
                        painter.restore()
                        return
                    elif element == QStyle.PE_IndicatorBranch:
                        return  # убираем стандартные линии
                super().drawPrimitive(element, option, painter, widget)

        self._otb_list.setStyle(_WhiteBranchStyle(self._otb_list.style()))
        self._otb_list.itemClicked.connect(self._otb_on_select)
        self._otb_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self._otb_list.customContextMenuRequested.connect(self._otb_ctx)
        # Drag & Drop для изменения порядка отбивок
        self._otb_list.setDragDropMode(OtbListWidget.DragDrop)
        self._otb_list.setDefaultDropAction(Qt.MoveAction)
        self._otb_list.model().rowsMoved.connect(self._otb_save_order)
        self._otb_list.item_moved.connect(self._otb_move_to_category)
        self._otb_list.dropped_on_item.connect(self._otb_reorder_before)
        self._otb_list.order_changed.connect(self._otb_save_order)
        left_lay.addWidget(self._otb_list)
        split.addWidget(left)

        # Правая панель — просмотр/редактирование
        right = QWidget()
        right_lay = QVBoxLayout(right); right_lay.setContentsMargins(0,0,0,0); right_lay.setSpacing(6)

        # Заголовок отбивки
        self._otb_title_lbl = lbl("", "color:#f1f5f9;font-size:14px;font-weight:700;")
        right_lay.addWidget(self._otb_title_lbl)

        # Просмотр — HTML-ридер (текст + картинки в одном месте)
        self._otb_text_view = QTextEdit()
        self._otb_text_view.setReadOnly(True)
        self._otb_text_view.setStyleSheet(
            "QTextEdit{background:#0f1117;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:13px;padding:8px;}"
        )
        # Ctrl+C: если есть выделение — копируем только его, иначе весь контент
        def _otb_smart_copy():
            cursor = self._otb_text_view.textCursor()
            if cursor.hasSelection():
                # Есть выделенный текст — копируем только его, но с инверсией цветов
                sel_html = cursor.selection().toHtml()
                fixed_html = self._otb_fix_colors_for_clipboard(sel_html)
                tmp = QTextEdit()
                tmp.setHtml(fixed_html)
                tmp.selectAll()
                tmp.copy()
            else:
                # Нет выделения — копируем всю отбивку (с картинками)
                self._otb_copy()
        QShortcut(QKeySequence("Ctrl+C"), self._otb_text_view).activated.connect(_otb_smart_copy)
        right_lay.addWidget(self._otb_text_view, 1)

        # Кнопки редактирования
        btn_row = QHBoxLayout(); btn_row.setSpacing(6)
        self._otb_edit_btn = QPushButton("Редактировать")
        self._otb_edit_btn.setFixedHeight(32)
        self._otb_edit_btn.setEnabled(False)
        self._otb_edit_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#065f46;border-color:#22c55e;color:#86efac;}"
            "QPushButton:disabled{color:#475569;background:#1e2130;}"
        )
        def _on_otb_edit():
            if self._otb_mode == "common":
                QMessageBox.information(
                    self, "Общая отбивка",
                    "Общие отбивки нельзя редактировать напрямую — измени свою личную версию "
                    "и поделись ей заново, это обновит общую копию."
                )
                return
            self._otb_edit()
        self._otb_edit_btn.clicked.connect(_on_otb_edit)
        self._otb_copy_btn = QPushButton("Копировать")
        self._otb_copy_btn.setFixedHeight(32)
        self._otb_copy_btn.setEnabled(False)
        self._otb_copy_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#065f46;border-color:#22c55e;color:#86efac;}"
            "QPushButton:disabled{color:#475569;background:#1e2130;border-color:#2d3748;}"
        )
        def _on_otb_copy():
            if self._otb_mode == "common":
                if self._otb_current_common:
                    html = self._otb_current_common.get("html", "")
                    if html:
                        tmp = QTextEdit()
                        tmp.setHtml(self._otb_fix_colors_for_clipboard(html))
                        tmp.selectAll(); tmp.copy()
                    else:
                        QApplication.clipboard().setText(self._otb_current_common.get("text", ""))
            else:
                self._otb_copy()
            self._show_copied_toast(self._otb_copy_btn, "Копировать")
        self._otb_copy_btn.clicked.connect(_on_otb_copy)

        self._otb_del_btn = QPushButton("Удалить")
        self._otb_del_btn.setFixedHeight(32)
        self._otb_del_btn.setEnabled(False)
        self._otb_del_btn.setStyleSheet(
            "QPushButton{background:#7f1d1d;border:1px solid #ef4444;color:#fca5a5;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#991b1b;}"
            "QPushButton:disabled{color:#475569;background:#1e2130;border-color:#2d3748;}"
        )
        def _on_otb_delete():
            if self._otb_mode == "common":
                self._otb_delete_common()
            else:
                self._otb_delete()
        self._otb_del_btn.clicked.connect(_on_otb_delete)

        btn_row.addWidget(self._otb_edit_btn)
        btn_row.addWidget(self._otb_copy_btn)
        btn_row.addWidget(self._otb_del_btn)
        btn_row.addStretch()

        # Кнопка «Открыть PDF» — видна только у отбивок с PDF-вложением
        self._otb_open_pdf_btn = QPushButton("📄  Открыть PDF")
        self._otb_open_pdf_btn.setFixedHeight(32)
        self._otb_open_pdf_btn.setVisible(False)
        self._otb_open_pdf_btn.setStyleSheet(
            "QPushButton{background:#1e3a5f;border:1px solid #3b82f6;color:#93c5fd;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#1d4ed8;border-color:#60a5fa;color:#fff;}"
        )
        self._otb_open_pdf_btn.clicked.connect(self._otb_view_pdf)

        # Кнопка «Сохранить как PDF» — экспортирует отбивку в PDF-файл
        self._otb_save_pdf_btn = QPushButton("💾  В PDF")
        self._otb_save_pdf_btn.setFixedHeight(32)
        self._otb_save_pdf_btn.setEnabled(False)
        self._otb_save_pdf_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:#2d3748;border-color:#94a3b8;color:#fff;}"
            "QPushButton:disabled{color:#475569;background:#1e2130;border-color:#2d3748;}"
        )
        self._otb_save_pdf_btn.setToolTip("Сохранить отбивку как PDF-файл")
        self._otb_save_pdf_btn.clicked.connect(self._otb_save_as_pdf)

        btn_row.addWidget(self._otb_open_pdf_btn)
        btn_row.addWidget(self._otb_save_pdf_btn)
        right_lay.addLayout(btn_row)
        split.addWidget(right, 1)
        lay.addLayout(split, 1)

        self._otb_current_id = None
        self._otb_data = self._otb_load()
        self._otb_rebuild_cats()

        self._common_otb_timer = QTimer(self)
        self._common_otb_timer.setInterval(15000)   # реалтайм-опрос общей шары
        self._common_otb_timer.timeout.connect(self._otb_refresh_common_silent)
        self._common_otb_timer.start()

        return w

    def _otb_rebuild_cats(self):
        """Перестраивает комбобокс категорий."""
        cur = self._otb_cat_combo.currentText()
        self._otb_cat_combo.blockSignals(True)
        self._otb_cat_combo.clear()
        self._otb_cat_combo.addItem("Все")
        for c in self._otb_data.get("categories", []):
            self._otb_cat_combo.addItem(c)
        # Восстанавливаем выбор
        idx = self._otb_cat_combo.findText(cur)
        self._otb_cat_combo.setCurrentIndex(idx if idx >= 0 else 0)
        self._otb_cat_combo.blockSignals(False)
        self._otb_refresh()

    def _otb_refresh(self):
        """Перестраивает список отбивок в виде папок (категорий) как в Obsidian."""
        query = self._otb_search.text().strip().lower()
        prev_query = getattr(self, "_otb_last_query", "")

        # Текущее (живое) раскрытое состояние дерева — по имени категории, а
        # не по тексту, т.к. в тексте папки есть счётчик "(N)", который
        # меняется при каждой перестройке и ломает сравнение. ВАЖНО: читаем
        # это ДО очистки дерева, иначе дерево уже пустое и читать нечего.
        live_expanded = set()
        root = self._otb_list.invisibleRootItem()
        for i in range(root.childCount()):
            ch = root.child(i)
            if ch.data(0, Qt.UserRole) is None and ch.isExpanded():
                cat_name = ch.data(0, Qt.UserRole + 1)
                if cat_name:
                    live_expanded.add(cat_name)

        if query and not prev_query:
            # Поиск только начался — запоминаем состояние ДО поиска, чтобы
            # потом восстановить именно его, а не то, что нараскрывалось
            # автоматически по совпадениям.
            self._otb_expanded_before_search = set(live_expanded)

        if not query and prev_query and getattr(self, "_otb_expanded_before_search", None) is not None:
            # Поле поиска только что очистили — возвращаем папки в то
            # состояние, какое было до того, как начали искать.
            expanded = self._otb_expanded_before_search
            self._otb_expanded_before_search = None
        else:
            # Во время самого поиска (или обычный режим без поиска вовсе)
            # работаем с живым состоянием, чтобы раскрытые вручную папки не
            # закрывались при каждом новом символе.
            expanded = live_expanded

        self._otb_last_query = query

        self._otb_list.clear()
        items  = self._otb_data.get("items", [])
        cats   = self._otb_data.get("categories", [])

        # Обновляем скрытый combo для совместимости с _otb_save_order
        self._otb_cat_combo.blockSignals(True)
        self._otb_cat_combo.clear()
        self._otb_cat_combo.addItem("Все")
        for c in cats:
            self._otb_cat_combo.addItem(c)
        self._otb_cat_combo.blockSignals(False)

        # Цвета папок
        _folder_bg   = QColor(45, 38, 10)    # тёмно-жёлтый фон
        _folder_fg   = QColor(250, 204, 21)   # жёлтый текст
        _folder_font = QFont()
        _folder_font.setBold(True)
        _folder_font.setPointSize(10)

        # Строим дерево: папка → отбивки
        folder_items = {}

        # Сначала создаём все папки в порядке из categories
        for cat in cats:
            # Считаем сколько отбивок в этой категории
            count = sum(1 for it in items if it.get("category") == cat)
            if count == 0 and not query:
                # Пустые папки показываем только без поиска
                pass
            folder_text = "📁  %s" % cat
            fi = QTreeWidgetItem([folder_text])
            fi.setData(0, Qt.UserRole, None)   # папка — нет id
            fi.setData(0, Qt.UserRole + 1, cat) # храним имя категории
            fi.setForeground(0, _folder_fg)
            fi.setBackground(0, _folder_bg)
            fi.setFont(0, _folder_font)
            fi.setFlags(fi.flags() | Qt.ItemIsEnabled)  # не выбираемая
            self._otb_list.addTopLevelItem(fi)
            folder_items[cat] = fi

        # Добавляем отбивки в папки + отбивки без категории
        no_cat_items = []
        for item in items:
            cat = item.get("category", "")
            if query:
                title = item.get("title", "").lower()
                text  = item.get("text",  "").lower()
                html  = item.get("html",  "").lower()
                if query not in title and query not in text and query not in html:
                    continue
            _title = item.get("title", "Без названия")
            if item.get("pdf_b64"):
                _title = "📄 " + _title
            wi = QTreeWidgetItem(["   " + _title])
            wi.setData(0, Qt.UserRole, item.get("id"))
            wi.setForeground(0, QColor("#e2e8f0"))
            if cat in folder_items:
                folder_items[cat].addChild(wi)
            else:
                no_cat_items.append(wi)

        # Обновляем счётчики папок, скрываем пустые при поиске
        for cat, fi in folder_items.items():
            cnt = fi.childCount()
            if query and cnt == 0:
                # При поиске скрываем папки без совпадений
                idx = self._otb_list.indexOfTopLevelItem(fi)
                if idx >= 0:
                    self._otb_list.takeTopLevelItem(idx)
                continue
            fi.setText(0, "📁  %s  (%d)" % (cat, cnt))
            was_open = cat in expanded
            fi.setExpanded(was_open or bool(query and cnt > 0))

        # Отбивки без категории добавляем в конец
        if no_cat_items:
            for wi in no_cat_items:
                self._otb_list.addTopLevelItem(wi)

        # Настраиваем чтобы папки нельзя было выбрать как отбивку
        self._otb_list.setRootIsDecorated(True)

        # Сброс правой панели
        self._otb_title_lbl.setText("")
        self._otb_text_view.clear()
        self._otb_edit_btn.setEnabled(False)
        self._otb_copy_btn.setEnabled(False)
        self._otb_del_btn.setEnabled(False)
        self._otb_open_pdf_btn.setVisible(False)
        self._otb_save_pdf_btn.setEnabled(False)
        self._otb_current_id = None

    def _otb_save_order(self):
        """Сохраняет новый порядок отбивок (и их папку, если отбивку
        перетащили между категориями) после drag&drop."""
        query = self._otb_search.text().strip().lower()
        items = self._otb_data.get("items", [])
        items_by_id = {x.get("id"): x for x in items}

        # Обходим дерево в текущем визуальном порядке: папка → её дети,
        # либо отбивка без категории прямо на верхнем уровне.
        visible_order = []   # [(id, category_name), ...]
        root = self._otb_list.invisibleRootItem()
        for i in range(root.childCount()):
            top = root.child(i)
            top_id = top.data(0, Qt.UserRole)
            if top_id is None:
                # Верхнеуровневый элемент без id — это папка-категория
                cat_name = top.data(0, Qt.UserRole + 1) or ""
                for j in range(top.childCount()):
                    child = top.child(j)
                    cid = child.data(0, Qt.UserRole)
                    if cid is not None:
                        visible_order.append((cid, cat_name))
            else:
                visible_order.append((top_id, ""))

        visible_ids = {cid for cid, _ in visible_order}
        # Отбивки, скрытые текущим поиском — не трогаем, оставляем на месте
        hidden = [x for x in items if x.get("id") not in visible_ids]

        reordered = []
        for cid, cat_name in visible_order:
            it = items_by_id.get(cid)
            if it is not None:
                it["category"] = cat_name   # перенос между папками, если был
                reordered.append(it)

        if query:
            # При активном поиске видна только часть списка — вставляем
            # видимые блоки на их прежние позиции, остальное не трогаем.
            all_items = list(items)
            visible_positions = [i for i, x in enumerate(all_items) if x.get("id") in visible_ids]
            for pos, item in zip(visible_positions, reordered):
                all_items[pos] = item
            self._otb_data["items"] = all_items
        else:
            self._otb_data["items"] = reordered + hidden

        self._otb_save(self._otb_data)

    def _otb_on_dblclick(self, item, col):
        """Двойной клик: на папке — новая отбивка в эту папку, на отбивке — в ту же папку."""
        if item is None:
            self._otb_new()
            return
        uid = item.data(0, Qt.UserRole)
        if uid is None:
            # Двойной клик на папке — новая отбивка в эту папку
            cat = item.data(0, Qt.UserRole + 1)
            self._otb_new(category=cat)
        else:
            # Двойной клик на отбивке — новая отбивка в ту же папку
            items = self._otb_data.get("items", [])
            found = next((x for x in items if x.get("id") == uid), None)
            cat = found.get("category", "") if found else ""
            self._otb_new(category=cat if cat else None)

    def _otb_on_select(self, item, col):
        if self._otb_mode == "common":
            self._otb_on_select_common(item)
            return
        uid = item.data(0, Qt.UserRole)
        # Клик на папку — только раскрыть/закрыть
        if uid is None:
            item.setExpanded(not item.isExpanded())
            return
        self._otb_current_id = uid
        items = self._otb_data.get("items", [])
        found = next((x for x in items if x.get("id") == uid), None)
        if not found:
            return
        cat = found.get("category", "")
        self._otb_title_lbl.setText("%s  |  🗂 %s" % (found.get("title", ""), cat))
        # Контент хранится как HTML (с base64-картинками внутри)
        html = found.get("html", "")
        if html:
            # Оборачиваем в белый цвет чтобы текст не был чёрным на тёмном фоне
            html_fixed = re.sub(
                r"color:\s*#000000|color:\s*black|color:\s*rgb\(0,\s*0,\s*0\)",
                "color:#e2e8f0", html
            )
            wrapped = (
                "<html><body style='color:#e2e8f0;background:transparent;"
                "font-family:Segoe UI;font-size:13px;'>%s</body></html>" % html_fixed
            )
            self._otb_text_view.setHtml(wrapped)
        else:
            self._otb_text_view.setPlainText(found.get("text", ""))
        self._otb_edit_btn.setEnabled(True)
        self._otb_copy_btn.setEnabled(True)
        self._otb_del_btn.setEnabled(True)
        # Показываем/скрываем кнопки PDF
        has_pdf = bool(found.get("pdf_b64"))
        self._otb_open_pdf_btn.setVisible(has_pdf)
        self._otb_save_pdf_btn.setEnabled(True)

    # ── Переключение «Личные» / «Общие» ────────────────────────────────
    def _otb_set_mode(self, mode):
        self._otb_mode = mode
        self._otb_mode_personal_btn.setChecked(mode == "personal")
        self._otb_mode_common_btn.setChecked(mode == "common")
        self._otb_share_all_btn.setVisible(mode == "personal")
        self._otb_current_id = None
        self._otb_current_common = None
        self._otb_title_lbl.setText("")
        self._otb_text_view.clear()
        self._otb_edit_btn.setEnabled(False)
        self._otb_copy_btn.setEnabled(False)
        self._otb_del_btn.setEnabled(False)
        self._otb_open_pdf_btn.setVisible(False)
        self._otb_save_pdf_btn.setEnabled(False)
        if mode == "common":
            self._otb_refresh_common()
        else:
            self._otb_refresh()

    def _otb_refresh_common(self):
        worker = CommonOtbLoadWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._otb_on_common_loaded)
        thread.finished.connect(thread.deleteLater)
        self._cotb_load_thread = thread
        thread.start()

    def _otb_refresh_common_silent(self):
        """Фоновый реалтайм-опрос — обновляет кэш, но перерисовывает дерево
        только если сейчас реально открыт режим «Общие»."""
        worker = CommonOtbLoadWorker()
        thread = _SimpleWorkerThread(worker)
        def _done(items):
            self._cotb_cache = items
            if self._otb_mode == "common":
                self._otb_render_common_tree()
        worker.result.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._cotb_silent_thread = thread
        thread.start()

    def _otb_on_common_loaded(self, items):
        self._cotb_cache = items
        self._otb_render_common_tree()

    def _otb_render_common_tree(self):
        query = self._otb_search.text().strip().lower()

        def _matches(it):
            if not query:
                return True
            if query in it.get("title", "").lower() or query in it.get("text", "").lower():
                return True
            html = it.get("html", "")
            if html:
                doc = QTextDocument()
                doc.setHtml(html)
                if query in doc.toPlainText().lower():
                    return True
            return False

        # Запоминаем текущее раскрытие по надёжному ключу (имя автора/папки,
        # не по тексту с счётчиком) — иначе дерево полностью сворачивалось
        # при каждом фоновом опросе шары, что неудобно.
        expanded_authors = set()
        expanded_cats = set()
        root = self._otb_list.invisibleRootItem()
        for i in range(root.childCount()):
            a_item = root.child(i)
            if a_item.isExpanded():
                expanded_authors.add(a_item.data(0, Qt.UserRole + 1))
            for j in range(a_item.childCount()):
                c_item = a_item.child(j)
                if c_item.isExpanded():
                    expanded_cats.add(c_item.data(0, Qt.UserRole + 1))

        self._otb_list.clear()
        by_author = {}
        for it in self._cotb_cache:
            if not _matches(it):
                continue
            author = it.get("author") or "?"
            cat = it.get("category") or "Без категории"
            by_author.setdefault(author, {}).setdefault(cat, []).append(it)

        for author in sorted(by_author.keys()):
            cats = by_author[author]
            total = sum(len(v) for v in cats.values())
            author_item = QTreeWidgetItem(["👤 %s  (%d)" % (author, total)])
            author_item.setData(0, Qt.UserRole, None)
            author_item.setData(0, Qt.UserRole + 1, author)
            self._otb_list.addTopLevelItem(author_item)
            for cat in sorted(cats.keys()):
                cat_key = "%s\x1f%s" % (author, cat)
                cat_item = QTreeWidgetItem(["📁 %s  (%d)" % (cat, len(cats[cat]))])
                cat_item.setData(0, Qt.UserRole, None)
                cat_item.setData(0, Qt.UserRole + 1, cat_key)
                author_item.addChild(cat_item)
                for it in sorted(cats[cat], key=lambda x: x.get("title", "")):
                    child = QTreeWidgetItem([it.get("title", "(без названия)")])
                    child.setData(0, Qt.UserRole, it.get("id"))
                    cat_item.addChild(child)
                cat_item.setExpanded(bool(query) or cat_key in expanded_cats)
            author_item.setExpanded(bool(query) or author in expanded_authors)

    def _otb_on_select_common(self, item):
        uid = item.data(0, Qt.UserRole)
        if uid is None:
            item.setExpanded(not item.isExpanded())
            return
        found = next((x for x in self._cotb_cache if x.get("id") == uid), None)
        if not found:
            return
        self._otb_current_common = found
        self._otb_title_lbl.setText(
            "%s  |  🗂 %s  ·  от %s" % (found.get("title", ""), found.get("category", ""), found.get("author", "?")))
        html = found.get("html", "")
        if html:
            html_fixed = re.sub(
                r"color:\s*#000000|color:\s*black|color:\s*rgb\(0,\s*0,\s*0\)",
                "color:#e2e8f0", html
            )
            wrapped = (
                "<html><body style='color:#e2e8f0;background:transparent;"
                "font-family:Segoe UI;font-size:13px;'>%s</body></html>" % html_fixed
            )
            self._otb_text_view.setHtml(wrapped)
        else:
            self._otb_text_view.setPlainText(found.get("text", ""))
        self._otb_edit_btn.setEnabled(False)   # общие правятся только через переиздание своей копии
        self._otb_copy_btn.setEnabled(True)
        import getpass
        is_owner = found.get("author") == getpass.getuser()
        self._otb_del_btn.setEnabled(is_owner)
        self._otb_del_btn.setToolTip("" if is_owner else "Удалить может только тот, кто добавил эту отбивку")
        self._otb_open_pdf_btn.setVisible(False)
        self._otb_save_pdf_btn.setEnabled(False)

    def _otb_delete_common(self):
        if not self._otb_current_common:
            return
        import getpass
        if self._otb_current_common.get("author") != getpass.getuser():
            QMessageBox.warning(self, "Нельзя удалить", "Удалить может только тот, кто добавил эту отбивку.")
            return
        reply = QMessageBox.question(
            self, "Убрать из общих",
            "Убрать «%s» из общих отбивок? Будет убрано у всех." % self._otb_current_common.get("title", ""),
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        worker = CommonOtbDeleteWorker(self._otb_current_common.get("id"))
        thread = _SimpleWorkerThread(worker)
        def _done(ok):
            if not ok:
                QMessageBox.warning(self, "Ошибка", "Не удалось убрать — проверь доступ к шаре.")
            self._otb_current_common = None
            self._otb_title_lbl.setText(""); self._otb_text_view.clear()
            self._otb_copy_btn.setEnabled(False); self._otb_del_btn.setEnabled(False)
            self._otb_refresh_common()
        worker.result.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._cotb_del_thread = thread
        thread.start()

    # ── Поделиться (личная отбивка → общая библиотека) ─────────────────
    def _otb_share_batch(self, items, confirm_msg=None):
        if not items:
            return
        if confirm_msg and QMessageBox.question(
            self, "Поделиться", confirm_msg, QMessageBox.Yes | QMessageBox.No
        ) != QMessageBox.Yes:
            return
        import getpass
        author = getpass.getuser()
        now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
        payload = []
        for it in items:
            payload.append({
                "id": it.get("id"), "category": it.get("category", "") or "Без категории",
                "title": it.get("title", ""), "text": it.get("text", ""), "html": it.get("html", ""),
                "author": author, "created_at": now, "updated_at": now,
            })
        worker = CommonOtbBatchShareWorker(payload)
        thread = _SimpleWorkerThread(worker)
        def _done(ok_count, total):
            if ok_count > 0:
                self._achv_track("otb_shared", ok_count)
            if ok_count < total:
                QMessageBox.warning(self, "Готово частично",
                                     "Опубликовано %d из %d — проверь доступ к шаре." % (ok_count, total))
            else:
                orig = self._otb_share_all_btn.text()
                self._otb_share_all_btn.setText("✓  Опубликовано")
                QTimer.singleShot(1500, lambda: self._otb_share_all_btn.setText(orig))
            if self._otb_mode == "common":
                self._otb_refresh_common()
        worker.done.connect(_done)
        thread.finished.connect(thread.deleteLater)
        self._otb_share_thread = thread
        thread.start()

    def _otb_share_one(self, otb_id):
        items = self._otb_data.get("items", [])
        found = next((x for x in items if x.get("id") == otb_id), None)
        if found:
            self._otb_share_batch([found])

    def _otb_share_category(self, category):
        items = [x for x in self._otb_data.get("items", []) if x.get("category", "") == category]
        self._otb_share_batch(
            items, "Опубликовать все %d отбивки из папки «%s» в общие?" % (len(items), category)
        )

    def _otb_share_all(self):
        items = self._otb_data.get("items", [])
        self._otb_share_batch(
            items, "Опубликовать ВСЕ свои отбивки (%d шт.) в общие? Их увидят все пользователи МАоС." % len(items)
        )

    def _otb_new(self, category=None):
        """Создаёт новую отбивку. category — папка куда добавить."""
        self._otb_open_editor(existing=None, default_category=category)

    def _otb_edit(self):
        if not self._otb_current_id:
            return
        items = self._otb_data.get("items", [])
        found = next((x for x in items if x.get("id") == self._otb_current_id), None)
        self._otb_open_editor(existing=found)

    def _otb_open_editor(self, existing=None, default_category=None):
        import base64
        from PyQt5.QtGui import QTextImageFormat, QTextCursor, QImage
        from PyQt5.QtCore import QByteArray, QBuffer, QIODevice

        # ── Rich-editor с поддержкой вставки картинок в курсор ─────────
        class RichEditor(QTextEdit):
            """QTextEdit с поддержкой Ctrl+V для картинок из буфера обмена."""
            def __init__(self, parent=None):
                super().__init__(parent)
                self.setAcceptDrops(True)

            def _insert_image_from_pixmap(self, pixmap):
                if pixmap.width() > 600:
                    pixmap = pixmap.scaledToWidth(600, Qt.SmoothTransformation)
                ba = QByteArray()
                buf = QBuffer(ba)
                buf.open(QIODevice.WriteOnly)
                pixmap.save(buf, "PNG")
                b64 = ba.toBase64().data().decode()
                cursor = self.textCursor()
                cursor.insertHtml(
                    '<img src="data:image/png;base64,%s" />' % b64
                )

            def keyPressEvent(self, e):
                if e.key() == Qt.Key_V and (e.modifiers() & Qt.ControlModifier):
                    cb = QApplication.clipboard()
                    pix = cb.pixmap()
                    if not pix.isNull():
                        self._insert_image_from_pixmap(pix)
                        return
                    img = cb.image()
                    if not img.isNull():
                        from PyQt5.QtGui import QPixmap as _Pix
                        self._insert_image_from_pixmap(QPixmap.fromImage(img))
                        return
                    text = cb.text()
                    if text:
                        self.textCursor().insertText(text)
                        return
                super().keyPressEvent(e)

            def insertFromMimeData(self, source):
                if source.hasImage():
                    pix = QPixmap.fromImage(source.imageData())
                    if not pix.isNull():
                        self._insert_image_from_pixmap(pix)
                        return
                if source.hasUrls():
                    for url in source.urls():
                        path = url.toLocalFile()
                        if path.lower().endswith(('.png','.jpg','.jpeg','.bmp','.webp','.gif')):
                            pix = QPixmap(path)
                            if not pix.isNull():
                                self._insert_image_from_pixmap(pix)
                                return
                if source.hasText():
                    self.textCursor().insertText(source.text())

            def dragEnterEvent(self, e):
                if e.mimeData().hasUrls() or e.mimeData().hasImage():
                    e.acceptProposedAction()
                else:
                    super().dragEnterEvent(e)

            def dropEvent(self, e):
                if e.mimeData().hasImage():
                    pix = QPixmap.fromImage(e.mimeData().imageData())
                    if not pix.isNull():
                        self._insert_image_from_pixmap(pix); return
                if e.mimeData().hasUrls():
                    for url in e.mimeData().urls():
                        path = url.toLocalFile()
                        if path.lower().endswith(
                                ('.png','.jpg','.jpeg','.bmp','.webp','.gif')):
                            pix = QPixmap(path)
                            if not pix.isNull():
                                self._insert_image_from_pixmap(pix); return
                super().dropEvent(e)

        # ── Диалог ──────────────────────────────────────────────────────
        dlg = QDialog(self)
        dlg.setWindowTitle("Отбивка" if not existing else "Редактировать")
        dlg.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        dlg.setMinimumWidth(680)
        dlg.setMinimumHeight(580)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;border-radius:8px;}"
            "QLabel{color:#e2e8f0;font-size:12px;}"
            "QLineEdit,QTextEdit{background:#1e2130;border:1px solid #2d3748;"
            "border-radius:6px;color:#e2e8f0;font-size:13px;padding:6px;}"
            "QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "padding:4px 10px;color:#e2e8f0;font-size:12px;}"
            "QComboBox::drop-down{border:none;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;"
            "selection-background-color:#3b82f6;border:1px solid #2d3748;}"
        )

        lay = QVBoxLayout(dlg); lay.setContentsMargins(20,16,20,16); lay.setSpacing(10)

        # ── Перетаскивание диалога за верхнюю зону (первые 48px) ────────
        dlg._drag_pos = None
        _DRAG_ZONE = 48   # высота зоны перетаскивания в пикселях

        def _dlg_mouse_press(e):
            if e.button() == Qt.LeftButton and e.pos().y() <= _DRAG_ZONE:
                dlg._drag_pos = e.globalPos() - dlg.frameGeometry().topLeft()
            else:
                dlg._drag_pos = None
        def _dlg_mouse_move(e):
            if e.buttons() == Qt.LeftButton and dlg._drag_pos is not None:
                dlg.move(e.globalPos() - dlg._drag_pos)
        def _dlg_mouse_release(e):
            dlg._drag_pos = None

        dlg.mousePressEvent   = _dlg_mouse_press
        dlg.mouseMoveEvent    = _dlg_mouse_move
        dlg.mouseReleaseEvent = _dlg_mouse_release

        # Заголовок диалога
        title_row = QHBoxLayout()
        title_lbl = QLabel("✏️  " + ("Новая отбивка" if not existing else "Редактировать"))
        title_lbl.setStyleSheet("color:#e2e8f0;font-size:13px;font-weight:600;")
        title_row.addWidget(title_lbl)
        title_row.addStretch()
        close_btn = QPushButton("✕"); close_btn.setFixedSize(28,28)
        close_btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#94a3b8;font-size:14px;}"
            "QPushButton:hover{background:#ef4444;color:#fff;border-radius:6px;}"
        )
        close_btn.clicked.connect(dlg.reject)
        title_row.addWidget(close_btn)
        lay.addLayout(title_row)

        # Название + категория в одну строку
        meta_row = QHBoxLayout(); meta_row.setSpacing(8)
        name_edit = QLineEdit(existing.get("title", "") if existing else "")
        name_edit.setPlaceholderText("Название отбивки")
        # Категория — скрытый ComboBox, пользователь не выбирает
        cat_edit = QComboBox()
        cat_edit.setVisible(False)
        for c in self._otb_data.get("categories", []):
            cat_edit.addItem(c)
        if existing:
            idx = cat_edit.findText(existing.get("category", ""))
            if idx >= 0: cat_edit.setCurrentIndex(idx)
        elif default_category:
            idx = cat_edit.findText(default_category)
            if idx >= 0: cat_edit.setCurrentIndex(idx)
        meta_row.addWidget(name_edit, 1)
        lay.addLayout(meta_row)

        # ── Панель форматирования текста ────────────────────────────────
        from PyQt5.QtGui import QPalette, QColor as _QC, QTextCharFormat as _QTCF, QFont as _QFont

        _fmt_btn_ss = (
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:5px;font-size:12px;min-width:28px;max-width:38px;padding:0 4px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
            "QPushButton:checked{background:#3b82f6;border-color:#3b82f6;color:#fff;}"
        )
        _btn_ss = (
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:5px;font-size:12px;padding:0 8px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )

        fmt_bar = QHBoxLayout(); fmt_bar.setSpacing(4)

        # Шрифт
        font_combo = QFontComboBox()
        font_combo.setFixedWidth(140)
        font_combo.setFixedHeight(28)
        font_combo.setStyleSheet(
            "QFontComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:5px;"
            "color:#e2e8f0;font-size:12px;padding:0 4px;}"
            "QFontComboBox::drop-down{border:none;width:18px;}"
            "QAbstractItemView{background:#1e2130;color:#e2e8f0;selection-background-color:#3b82f6;}"
        )

        # Размер шрифта
        size_spin = QSpinBox()
        size_spin.setRange(6, 72)
        size_spin.setValue(12)
        size_spin.setFixedWidth(52)
        size_spin.setFixedHeight(28)
        size_spin.setStyleSheet(
            "QSpinBox{background:#1e2130;border:1px solid #2d3748;border-radius:5px;"
            "color:#e2e8f0;font-size:12px;padding:0 4px;}"
            "QSpinBox::up-button,QSpinBox::down-button{width:14px;}"
        )

        # Разделитель
        def _sep():
            s = QFrame(); s.setFrameShape(QFrame.VLine)
            s.setStyleSheet("color:#2d3748;"); s.setFixedWidth(1)
            return s

        bold_btn   = QPushButton("B"); bold_btn.setCheckable(True)
        bold_btn.setFixedHeight(28)
        bold_btn.setStyleSheet(_fmt_btn_ss + "QPushButton{font-weight:700;}")

        italic_btn = QPushButton("I"); italic_btn.setCheckable(True)
        italic_btn.setFixedHeight(28)
        italic_btn.setStyleSheet(_fmt_btn_ss + "QPushButton{font-style:italic;}")

        under_btn  = QPushButton("U"); under_btn.setCheckable(True)
        under_btn.setFixedHeight(28)
        under_btn.setStyleSheet(_fmt_btn_ss + "QPushButton{text-decoration:underline;}")

        strike_btn = QPushButton("S̶"); strike_btn.setCheckable(True)
        strike_btn.setFixedHeight(28)
        strike_btn.setStyleSheet(_fmt_btn_ss)

        # Кнопки цвета текста — левая: применить текущий, правая: выбрать
        _color_apply_ss = (
            "QPushButton{background:#1e2130;border:none;color:#e2e8f0;"
            "border-radius:5px 0 0 5px;font-size:11px;padding:0 7px;min-width:44px;}"
            "QPushButton:hover{background:#2d3748;}"
        )
        _color_pick_ss = (
            "QPushButton{background:#1e2130;border:none;border-left:none;color:#94a3b8;"
            "border-radius:0 5px 5px 0;font-size:11px;padding:0 5px;min-width:20px;max-width:24px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )
        txt_color_apply_btn = QPushButton("A ■")
        txt_color_apply_btn.setFixedHeight(28)
        txt_color_apply_btn.setStyleSheet(_color_apply_ss)
        txt_color_apply_btn.setToolTip("Применить текущий цвет к выделению")

        txt_color_pick_btn = QPushButton("▾")
        txt_color_pick_btn.setFixedHeight(28)
        txt_color_pick_btn.setFixedWidth(22)
        txt_color_pick_btn.setStyleSheet(_color_pick_ss)
        txt_color_pick_btn.setToolTip("Выбрать цвет текста")

        # Цвет фона текста (выделение)
        bg_color_btn = QPushButton("🖍 фон")
        bg_color_btn.setFixedHeight(28)
        bg_color_btn.setStyleSheet(_btn_ss)
        bg_color_btn.setToolTip("Цвет фона выделенного текста")

        # Белый фон — просмотр всего диалога
        white_bg_btn = QPushButton("☀ Белый фон")
        white_bg_btn.setCheckable(True)
        white_bg_btn.setFixedHeight(28)
        white_bg_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#cbd5e1;"
            "border-radius:5px;font-size:12px;padding:0 8px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
            "QPushButton:checked{background:#f1f5f9;border-color:#94a3b8;color:#0f172a;font-weight:600;}"
        )
        white_bg_btn.setToolTip("Переключить белый фон для проверки читаемости (цвет букв инвертируется)")

        ins_img_btn = QPushButton("🖼 Фото")
        ins_img_btn.setFixedHeight(28)
        ins_img_btn.setStyleSheet(_btn_ss)

        ins_pdf_btn = QPushButton("📄 PDF")
        ins_pdf_btn.setFixedHeight(28)
        ins_pdf_btn.setStyleSheet(_btn_ss)
        ins_pdf_btn.setToolTip("Прикрепить PDF-файл к отбивке (будет открываться кнопкой «Открыть PDF»)")

        # Метка прикреплённого PDF (обновляется при выборе файла)
        _attached_pdf = [existing.get("pdf_name", "") if existing else ""]
        _attached_pdf_b64 = [existing.get("pdf_b64", "") if existing else ""]

        pdf_lbl = QLabel(
            ("📄 " + _attached_pdf[0]) if _attached_pdf[0] else ""
        )
        pdf_lbl.setStyleSheet("color:#93c5fd;font-size:11px;max-width:160px;")

        fmt_bar.addWidget(font_combo)
        fmt_bar.addWidget(size_spin)
        fmt_bar.addWidget(_sep())
        fmt_bar.addWidget(bold_btn)
        fmt_bar.addWidget(italic_btn)
        fmt_bar.addWidget(under_btn)
        fmt_bar.addWidget(strike_btn)
        fmt_bar.addWidget(_sep())
        fmt_bar.addWidget(txt_color_apply_btn)
        fmt_bar.addWidget(txt_color_pick_btn)
        fmt_bar.addWidget(bg_color_btn)
        fmt_bar.addWidget(_sep())
        fmt_bar.addWidget(white_bg_btn)
        fmt_bar.addStretch()
        fmt_bar.addWidget(pdf_lbl)
        fmt_bar.addWidget(ins_pdf_btn)
        fmt_bar.addWidget(ins_img_btn)

        lay.addLayout(fmt_bar)

        # Подсказка
        hint_lbl = QLabel("💡 Ctrl+V — вставить картинку из буфера")
        hint_lbl.setStyleSheet("color:#475569;font-size:10px;")
        lay.addWidget(hint_lbl)

        # Rich-editor
        text_edit = RichEditor()
        text_edit.setStyleSheet(
            "QTextEdit{background:#1e2130;color:#e2e8f0;"
            "border:1px solid #2d3748;border-radius:6px;font-size:13px;padding:6px;}"
        )
        text_edit.setPlaceholderText("Ctrl+V для вставки картинки из буфера, перетащивание файла или кнопка выше")
        text_edit.setMinimumHeight(300)
        if existing:
            html = existing.get("html", "")
            if html:
                text_edit.setHtml(html)
            elif existing.get("text"):
                text_edit.setPlainText(existing.get("text", ""))
        lay.addWidget(text_edit, 1)

        # ── Логика форматирования ────────────────────────────────────────
        _current_txt_color = ["#e2e8f0"]   # mutable container

        def _apply_fmt():
            fmt = _QTCF()
            f = _QFont(font_combo.currentFont())
            f.setPointSize(size_spin.value())
            f.setBold(bold_btn.isChecked())
            f.setItalic(italic_btn.isChecked())
            f.setUnderline(under_btn.isChecked())
            f.setStrikeOut(strike_btn.isChecked())
            fmt.setFont(f)
            fmt.setForeground(QColor(_current_txt_color[0]))
            text_edit.mergeCurrentCharFormat(fmt)
            text_edit.setFocus()

        def _on_cursor_changed():
            """Синхронизируем кнопки с форматом в позиции курсора."""
            fmt = text_edit.currentCharFormat()
            f = fmt.font()
            bold_btn.blockSignals(True); italic_btn.blockSignals(True)
            under_btn.blockSignals(True); strike_btn.blockSignals(True)
            font_combo.blockSignals(True); size_spin.blockSignals(True)
            bold_btn.setChecked(f.bold())
            italic_btn.setChecked(f.italic())
            under_btn.setChecked(f.underline())
            strike_btn.setChecked(f.strikeOut())
            if f.family():
                font_combo.setCurrentFont(f)
            if f.pointSize() > 0:
                size_spin.setValue(f.pointSize())
            bold_btn.blockSignals(False); italic_btn.blockSignals(False)
            under_btn.blockSignals(False); strike_btn.blockSignals(False)
            font_combo.blockSignals(False); size_spin.blockSignals(False)

        text_edit.cursorPositionChanged.connect(_on_cursor_changed)

        def _toggle_bold():
            fmt = _QTCF()
            fmt.setFontWeight(_QFont.Bold if bold_btn.isChecked() else _QFont.Normal)
            text_edit.mergeCurrentCharFormat(fmt)
            text_edit.setFocus()

        def _toggle_italic():
            fmt = _QTCF()
            fmt.setFontItalic(italic_btn.isChecked())
            text_edit.mergeCurrentCharFormat(fmt)
            text_edit.setFocus()

        def _toggle_under():
            fmt = _QTCF()
            fmt.setFontUnderline(under_btn.isChecked())
            text_edit.mergeCurrentCharFormat(fmt)
            text_edit.setFocus()

        def _toggle_strike():
            fmt = _QTCF()
            fmt.setFontStrikeOut(strike_btn.isChecked())
            text_edit.mergeCurrentCharFormat(fmt)
            text_edit.setFocus()

        def _change_font(font):
            fmt = _QTCF()
            fmt.setFontFamily(font.family())
            text_edit.mergeCurrentCharFormat(fmt)
            text_edit.setFocus()

        def _change_size(val):
            fmt = _QTCF()
            fmt.setFontPointSize(val)
            text_edit.mergeCurrentCharFormat(fmt)
            text_edit.setFocus()

        def _pick_txt_color():
            """Открывает диалог выбора цвета и сохраняет выбранный цвет."""
            col = QColorDialog.getColor(
                QColor(_current_txt_color[0]), dlg, "Цвет текста"
            )
            if col.isValid():
                _current_txt_color[0] = col.name()
                # Обновляем кнопку-индикатор цвета
                txt_color_apply_btn.setStyleSheet(
                    "QPushButton{background:#1e2130;border:none;"
                    "border-radius:5px 0 0 5px;font-size:11px;padding:0 7px;min-width:44px;"
                    "color:%s;}" % col.name() +
                    "QPushButton:hover{background:#2d3748;}"
                )
                # Сразу применяем к выделению
                fmt = _QTCF()
                fmt.setForeground(col)
                text_edit.mergeCurrentCharFormat(fmt)
                text_edit.setFocus()

        def _apply_txt_color():
            """Применяет текущий выбранный цвет к выделению без открытия диалога."""
            fmt = _QTCF()
            fmt.setForeground(QColor(_current_txt_color[0]))
            text_edit.mergeCurrentCharFormat(fmt)
            text_edit.setFocus()

        def _pick_bg_color():
            col = QColorDialog.getColor(QColor("#1e2130"), dlg, "Цвет фона текста")
            if col.isValid():
                fmt = _QTCF()
                fmt.setBackground(col)
                text_edit.mergeCurrentCharFormat(fmt)
                text_edit.setFocus()

        def _toggle_white_bg(checked):
            if checked:
                text_edit.setStyleSheet(
                    "QTextEdit{background:#ffffff;color:#0f172a;"
                    "border:1px solid #2d3748;border-radius:6px;font-size:13px;padding:6px;}"
                )
            else:
                text_edit.setStyleSheet(
                    "QTextEdit{background:#1e2130;color:#e2e8f0;"
                    "border:1px solid #2d3748;border-radius:6px;font-size:13px;padding:6px;}"
                )

        bold_btn.toggled.connect(_toggle_bold)
        italic_btn.toggled.connect(_toggle_italic)
        under_btn.toggled.connect(_toggle_under)
        strike_btn.toggled.connect(_toggle_strike)
        font_combo.currentFontChanged.connect(_change_font)
        size_spin.valueChanged.connect(_change_size)
        txt_color_apply_btn.clicked.connect(_apply_txt_color)
        txt_color_pick_btn.clicked.connect(_pick_txt_color)
        bg_color_btn.clicked.connect(_pick_bg_color)
        white_bg_btn.toggled.connect(_toggle_white_bg)

        def _ins_img_from_file():
            path, _ = QFileDialog.getOpenFileName(
                dlg, "Выбери картинку", "",
                "Изображения (*.png *.jpg *.jpeg *.bmp *.webp)"
            )
            if path:
                pix = QPixmap(path)
                if not pix.isNull():
                    text_edit._insert_image_from_pixmap(pix)

        ins_img_btn.clicked.connect(_ins_img_from_file)

        def _attach_pdf_file():
            path, _ = QFileDialog.getOpenFileName(
                dlg, "Выбери PDF-файл", "",
                "PDF-документы (*.pdf)"
            )
            if not path:
                return
            try:
                with open(path, "rb") as f:
                    data = f.read()
                _attached_pdf_b64[0] = base64.b64encode(data).decode("ascii")
                _attached_pdf[0] = os.path.basename(path)
                pdf_lbl.setText("📄 " + _attached_pdf[0])
            except Exception as _e:
                QMessageBox.critical(dlg, "Ошибка", "Не удалось прочитать PDF:\n%s" % _e)

        ins_pdf_btn.clicked.connect(_attach_pdf_file)

        # Кнопки сохранить/отмена
        bot = QHBoxLayout(); bot.setSpacing(8)
        cancel_btn = QPushButton("Отмена")
        cancel_btn.setFixedHeight(34)
        cancel_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #475569;color:#94a3b8;"
            "border-radius:6px;padding:0 16px;}"
            "QPushButton:hover{background:#2d3748;}"
        )
        cancel_btn.clicked.connect(dlg.reject)
        save_btn = QPushButton("💾  Сохранить")
        save_btn.setFixedHeight(34)
        save_btn.setStyleSheet(
            "QPushButton{background:#1d4ed8;border:none;color:#fff;"
            "border-radius:6px;font-weight:700;padding:0 20px;}"
            "QPushButton:hover{background:#2563eb;}"
        )

        def _save():
            title = name_edit.text().strip()
            if not title:
                name_edit.setStyleSheet(
                    "QLineEdit{background:#1e2130;border:1px solid #ef4444;"
                    "border-radius:6px;color:#e2e8f0;font-size:13px;padding:6px;}"
                )
                return
            uid = existing.get("id") if existing else str(int(__import__('time').time() * 1000))
            new_item = {
                "id":       uid,
                "title":    title,
                "category": cat_edit.currentText(),
                "html":     __import__("re").sub(
                    r"color:\s*#000000|color:\s*black|color:\s*rgb\(0,\s*0,\s*0\)",
                    "color:#e2e8f0",
                    text_edit.toHtml()
                ),
            }
            # Сохраняем PDF если был прикреплён
            if _attached_pdf_b64[0]:
                new_item["pdf_b64"]  = _attached_pdf_b64[0]
                new_item["pdf_name"] = _attached_pdf[0]
            elif existing and existing.get("pdf_b64"):
                # Сохраняем старый PDF если новый не прикрепляли
                new_item["pdf_b64"]  = existing["pdf_b64"]
                new_item["pdf_name"] = existing.get("pdf_name", "document.pdf")
            items = self._otb_data.get("items", [])
            if existing:
                for i, x in enumerate(items):
                    if x.get("id") == uid:
                        items[i] = new_item; break
            else:
                items.append(new_item)
            self._otb_data["items"] = items
            self._otb_save(self._otb_data)
            self._otb_rebuild_cats()
            dlg.accept()

        save_btn.clicked.connect(_save)
        bot.addStretch(); bot.addWidget(cancel_btn); bot.addWidget(save_btn)
        lay.addLayout(bot)
        dlg.exec_()

    def _otb_view_pdf(self):
        """Открывает прикреплённый PDF во внешней программе (через временный файл)."""
        if not self._otb_current_id:
            return
        items = self._otb_data.get("items", [])
        found = next((x for x in items if x.get("id") == self._otb_current_id), None)
        if not found or not found.get("pdf_b64"):
            return
        import base64, tempfile, os as _os
        try:
            raw = base64.b64decode(found["pdf_b64"] + "==")
            pdf_name = found.get("pdf_name", "document.pdf")
            # Создаём временный файл с именем как у оригинала
            tmp_dir = tempfile.gettempdir()
            tmp_path = _os.path.join(tmp_dir, "maos_otb_" + pdf_name)
            with open(tmp_path, "wb") as f:
                f.write(raw)
            # Открываем стандартной программой Windows
            _os.startfile(tmp_path)
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", "Не удалось открыть PDF:\n%s" % e)

    def _otb_save_as_pdf(self):
        """Сохраняет текущую отбивку как PDF.\n        Если есть прикреплённый PDF — предлагает сохранить его.\n        Иначе — экспортирует текст/HTML через reportlab.\n        """
        if not self._otb_current_id:
            return
        items = self._otb_data.get("items", [])
        found = next((x for x in items if x.get("id") == self._otb_current_id), None)
        if not found:
            return


        # Если есть прикреплённый PDF — просто даём его сохранить
        if found.get("pdf_b64"):
            import base64
            default_name = found.get("pdf_name", found.get("title", "otbivka") + ".pdf")
            path, _ = QFileDialog.getSaveFileName(
                self, "Сохранить PDF", default_name,
                "PDF-документы (*.pdf)"
            )
            if not path:
                return
            try:
                raw = base64.b64decode(found["pdf_b64"] + "==")
                with open(path, "wb") as f:
                    f.write(raw)
                QMessageBox.information(self, "Готово", "PDF сохранён:\n%s" % path)
            except Exception as e:
                QMessageBox.critical(self, "Ошибка", str(e))
            return

        # Нет прикреплённого PDF — генерируем из HTML через встроенный Qt (QPrinter)
        # Никаких внешних зависимостей — работает на любом ПК с PyQt5
        default_name = found.get("title", "otbivka") + ".pdf"
        path, _ = QFileDialog.getSaveFileName(
            self, "Сохранить отбивку как PDF", default_name,
            "PDF-документы (*.pdf)"
        )
        if not path:
            return

        try:
            from PyQt5.QtPrintSupport import QPrinter
            from PyQt5.QtGui import QTextDocument as _QTD

            # Собираем HTML с белым фоном и нормальными цветами для печати
            title   = found.get("title", "Без названия")
            cat     = found.get("category", "")
            html_src = found.get("html", "")

            # Нормализуем цвета: убираем светлые цвета на белом фоне
            html_clean = re.sub(
                r"color\s*:\s*#e2e8f0|color\s*:\s*#f1f5f9|color\s*:\s*#cbd5e1"
                r"|color\s*:\s*#94a3b8|color\s*:\s*#64748b",
                "color:#1e293b",
                html_src
            )
            # Убираем тёмные фоны
            html_clean = re.sub(
                r"background\s*:\s*#[0-9a-fA-F]{3,6}|"
                r"background-color\s*:\s*#[0-9a-fA-F]{3,6}",
                "background:transparent",
                html_clean
            )

            cat_line = (
                "<p style='margin:0 0 4px 0;font-size:10px;color:#64748b;'>"
                "Категория: %s</p>" % cat
            ) if cat else ""

            full_html = """\n<html>\n<head>\n<meta charset="utf-8"/>\n<style>\n  body {{\n    font-family: 'Segoe UI', Arial, sans-serif;\n    font-size: 9px;\n    color: #1e293b;\n    background: white;\n    margin: 0; padding: 0;\n  }}\n  h1 {{\n    font-size: 13px;\n    color: #1e3a5f;\n    margin: 0 0 3px 0;\n    padding-bottom: 4px;\n    border-bottom: 1px solid #3b82f6;\n  }}\n  p {{ margin: 1px 0; padding: 0; }}\n  .meta {{ font-size: 8px; color: #64748b; margin-bottom: 8px; }}\n  .content {{ margin-top: 6px; line-height: 1.4; }}\n  img {{ max-width: 480px; height: auto; display: inline; margin: 0; padding: 0; vertical-align: top; }}\n  table {{ font-size: 8px; border-collapse: collapse; width: 100%; }}\n  td, th {{ padding: 2px 4px; border: 1px solid #cbd5e1; }}\n</style>\n</head>\n<body>\n  <h1>{title}</h1>\n  {cat_line}\n  <div class="content">{body}</div>\n</body>\n</html>\n""".format(
                title=title.replace("<", "&lt;").replace(">", "&gt;"),
                cat_line=cat_line,
                body=html_clean if html_clean else (
                    found.get("text", "").replace("\n", "<br/>")
                )
            )

            # Генерируем PDF через QPrinter + QTextDocument
            # A4 в пунктах: 595 x 842 pt, поля 56 pt (≈20мм)
            from PyQt5.QtCore import QSizeF, QRectF
            from PyQt5.QtGui import QPainter

            # A4: 210x297 мм → в пунктах (1pt = 1/72 inch, 1 inch = 25.4 мм)
            # 210мм = 595.28pt, 297мм = 841.89pt
            DPI = 96
            MM_PER_INCH = 25.4
            # Только ширина контента — высота определяется автоматически содержимым
            content_w_px = (210 - 30) / MM_PER_INCH * DPI   # ~680px

            printer = QPrinter()
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(path)
            printer.setPageSize(QPrinter.A4)
            printer.setPageMargins(15, 15, 15, 15, QPrinter.Millimeter)
            printer.setResolution(DPI)

            doc = QTextDocument()
            doc.setHtml(full_html)
            # Высота -1 = автоматически по содержимому (без искусственных разрывов)
            doc.setPageSize(QSizeF(content_w_px, -1))
            doc.setDefaultFont(QFont('Segoe UI', 9))

            doc.print_(printer)

            QMessageBox.information(self, "Готово", "PDF сохранён:\n%s" % path)

        except Exception as e:
            QMessageBox.critical(self, "Ошибка генерации PDF", str(e))

    def _otb_fix_colors_for_clipboard(self, html):
        """Заменяет светлые (белые) цвета текста на чёрный для вставки в Word."""

        def _is_light(hex_color):
            c = hex_color.strip().lstrip('#')
            if len(c) == 3:
                c = c[0]*2 + c[1]*2 + c[2]*2
            if len(c) != 6:
                return False
            try:
                r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
                return (0.2126 * r + 0.7152 * g + 0.0722 * b) > 128
            except Exception:
                return False

        def _fix_color_value(color_val):
            """Возвращает '#000000' если цвет светлый, иначе исходный."""
            color_val = color_val.strip()
            if color_val.startswith('#'):
                return '#000000' if _is_light(color_val) else color_val
            light_named = {'white', 'whitesmoke', 'snow', 'ivory', 'ghostwhite',
                           'floralwhite', 'aliceblue', 'lavender', 'honeydew',
                           'mintcream', 'seashell', 'linen'}
            if color_val.lower() in light_named:
                return '#000000'
            return color_val

        def _fix_style_attr(m):
            style = m.group(1)
            def _repl_hex(cm):
                fixed = _fix_color_value(cm.group(1))
                return 'color:' + fixed
            style = re.sub(r'color\s*:\s*(#[0-9a-fA-F]{3,6})', _repl_hex, style)
            def _repl_named(cm):
                fixed = _fix_color_value(cm.group(1))
                return 'color:' + fixed
            style = re.sub(
                r'color\s*:\s*(white|whitesmoke|snow|ivory|ghostwhite|'
                r'floralwhite|aliceblue|lavender|honeydew|mintcream|seashell|linen)',
                _repl_named, style, flags=re.IGNORECASE
            )
            return 'style="' + style + '"'

        html = re.sub(r'style="([^"]*)"', _fix_style_attr, html)
        # color="..." атрибут (старый HTML)
        html = re.sub(
            r'color="(#[0-9a-fA-F]{3,6})"',
            lambda m: 'color="#000000"' if _is_light(m.group(1)) else m.group(0),
            html
        )
        return html

    def _otb_copy(self):
        if not self._otb_current_id:
            return
        items = self._otb_data.get("items", [])
        found = next((x for x in items if x.get("id") == self._otb_current_id), None)
        if not found:
            return

        html = found.get("html", "")
        if not html:
            QApplication.clipboard().setText(found.get("text", ""))
            return

        # Инвертируем светлые цвета перед копированием — чтобы белый текст стал чёрным в Word
        html_for_clipboard = self._otb_fix_colors_for_clipboard(html)

        # Рендерим HTML в скрытый QTextEdit и копируем через стандартный Qt механизм
        # — так же как это делает Word
        tmp = QTextEdit()
        tmp.setHtml(html_for_clipboard)
        tmp.selectAll()
        tmp.copy()  # Qt сам формирует CF_HTML с картинками в правильном формате

    def _otb_delete(self):
        if not self._otb_current_id:
            return
        items = self._otb_data.get("items", [])
        found = next((x for x in items if x.get("id") == self._otb_current_id), None)
        if not found:
            return
        reply = QMessageBox.question(
            self, "Удалить",
            "Удалить отбивку «%s»?" % found.get("title", ""),
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            self._otb_data["items"] = [x for x in items if x.get("id") != self._otb_current_id]
            self._otb_save(self._otb_data)
            self._otb_refresh()

    def _otb_manage_categories(self):

        dlg = QDialog(self)
        dlg.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        dlg.setFixedSize(380, 420)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;border-radius:8px;}"
            "QLabel{color:#e2e8f0;font-size:12px;}"
            "QListWidget{background:#0a0d14;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:13px;outline:none;}"
            "QListWidget::item{padding:7px 10px;border-radius:4px;}"
            "QListWidget::item:selected{background:#3b82f6;color:#fff;}"
            "QListWidget::item:hover{background:#1e2130;}"
        )
        lay = QVBoxLayout(dlg); lay.setContentsMargins(16,14,16,14); lay.setSpacing(10)

        # Заголовок
        hdr = QHBoxLayout()
        hdr.addWidget(lbl("Управление категориями",
                          "color:#f1f5f9;font-size:13px;font-weight:700;"))
        hdr.addStretch()
        cls_btn = QPushButton("x"); cls_btn.setFixedSize(26,26)
        cls_btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#64748b;font-size:13px;}"
            "QPushButton:hover{background:#ef4444;color:#fff;border-radius:5px;}"
        )
        cls_btn.clicked.connect(dlg.accept)
        hdr.addWidget(cls_btn)
        lay.addLayout(hdr)

        # Список категорий
        lst = QListWidget()
        def _reload():
            lst.clear()
            for cat in self._otb_data.get("categories", []):
                item = QListWidgetItem(cat)
                lst.addItem(item)

        _reload()
        lay.addWidget(lst, 1)

        # Кнопки действий
        _btn_ss = (
            "QPushButton{background:#1e2130;border:none;color:#e2e8f0;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:5px 12px;}"
            "QPushButton:hover{background:#2d3748;color:#fff;}"
        )

        btn_row = QHBoxLayout(); btn_row.setSpacing(6)

        add_btn = QPushButton("+ Добавить")
        add_btn.setStyleSheet(_btn_ss)
        def _add():
            name, ok = QInputDialog.getText(dlg, "Новая категория", "Название:")
            if not ok or not name.strip(): return
            name = name.strip()
            cats = self._otb_data.setdefault("categories", [])
            if name not in cats:
                cats.append(name)
                self._otb_save(self._otb_data)
                _reload()
        add_btn.clicked.connect(_add)

        ren_btn = QPushButton("Переим-вать")
        ren_btn.setStyleSheet(_btn_ss)
        def _rename():
            item = lst.currentItem()
            if not item: return
            old_name = item.text()
            new_name, ok = QInputDialog.getText(dlg, "Переименовать", "Новое название:", text=old_name)
            if not ok or not new_name.strip() or new_name.strip() == old_name: return
            new_name = new_name.strip()
            cats = self._otb_data.get("categories", [])
            if new_name in cats:
                QMessageBox.warning(dlg, "Ошибка", "Категория с таким именем уже существует.")
                return
            # Переименовываем в списке и в отбивках
            idx = cats.index(old_name)
            cats[idx] = new_name
            for itm in self._otb_data.get("items", []):
                if itm.get("category") == old_name:
                    itm["category"] = new_name
            self._otb_save(self._otb_data)
            _reload()
        ren_btn.clicked.connect(_rename)

        del_btn = QPushButton("Удалить")
        del_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:none;color:#94a3b8;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:5px 12px;}"
            "QPushButton:hover{background:#7f1d1d;border-color:#ef4444;color:#fca5a5;}"
        )
        def _delete():
            item = lst.currentItem()
            if not item: return
            cat = item.text()
            items_in = [x for x in self._otb_data.get("items", []) if x.get("category") == cat]
            msg = "Удалить категорию «%s»?" % cat
            if items_in:
                msg += "В ней %d отбивок — они останутся без категории." % len(items_in)
            if QMessageBox.question(dlg, "Удалить", msg,
                                    QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
                return
            cats = self._otb_data.get("categories", [])
            if cat in cats: cats.remove(cat)
            self._otb_save(self._otb_data)
            _reload()
        del_btn.clicked.connect(_delete)

        btn_row.addWidget(add_btn)
        btn_row.addWidget(ren_btn)
        btn_row.addWidget(del_btn)
        btn_row.addStretch()
        ok_btn = QPushButton("OK")
        ok_btn.setStyleSheet(_btn_ss)
        ok_btn.setFixedWidth(70)
        ok_btn.clicked.connect(dlg.accept)
        btn_row.addWidget(ok_btn)
        lay.addLayout(btn_row)


        dlg.exec_()
        # Обновляем комбобокс после закрытия диалога
        self._otb_rebuild_cats()

    def _otb_delete_category(self):
        cat = self._otb_cat_combo.currentText()
        if cat == "Все":
            QMessageBox.warning(self, "Удаление", "Нельзя удалить категорию «Все».")
            return
        # Проверяем есть ли отбивки в этой категории
        items_in_cat = [x for x in self._otb_data.get("items", []) if x.get("category") == cat]
        msg = "Удалить категорию «%s»?" % cat
        if items_in_cat:
            msg += "В ней %d отбивок — они останутся без категории." % len(items_in_cat)
        reply = QMessageBox.question(self, "Удалить категорию", msg,
                                     QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes:
            return
        # Убираем категорию
        cats = self._otb_data.get("categories", [])
        if cat in cats:
            cats.remove(cat)
        self._otb_data["categories"] = cats
        self._otb_save(self._otb_data)
        self._otb_rebuild_cats()

    def _otb_add_category(self):
        name, ok = QInputDialog.getText(self, "Новая категория", "Название категории:")
        if ok and name.strip():
            name = name.strip()
            if name not in self._otb_data.get("categories", []):
                self._otb_data.setdefault("categories", []).append(name)
                self._otb_save(self._otb_data)
                self._otb_rebuild_cats()
                # Переключаемся на новую категорию
                idx = self._otb_cat_combo.findText(name)
                if idx >= 0:
                    self._otb_cat_combo.setCurrentIndex(idx)

    def _otb_export(self):
        """Экспортирует все отбивки и категории в ZIP-файл."""
        import zipfile, json as _json

        path, _ = QFileDialog.getSaveFileName(
            self, "Экспорт отбивок", "otbivki_export.zip",
            "ZIP-архив (*.zip)"
        )
        if not path:
            return
        try:
            data = self._otb_data
            with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as zf:
                # Сохраняем основной JSON
                zf.writestr("otbivki.json", _json.dumps(data, ensure_ascii=False, indent=2))
            QMessageBox.information(
                self, "Экспорт завершён",
                "Экспортировано: категорий %d, отбивок %dФайл: %s" % (
                    len(data.get("categories", [])),
                    len(data.get("items", [])),
                    path
                )
            )
        except Exception as e:
            QMessageBox.critical(self, "Ошибка экспорта", str(e))

    def _otb_import(self):
        """Импортирует отбивки из ZIP-файла с выбором режима слияния."""
        import zipfile, json as _json

        path, _ = QFileDialog.getOpenFileName(
            self, "Импорт отбивок", "",
            "ZIP-архив (*.zip)"
        )
        if not path:
            return

        # Читаем архив
        try:
            with zipfile.ZipFile(path, 'r') as zf:
                if "otbivki.json" not in zf.namelist():
                    QMessageBox.critical(self, "Ошибка", "Файл не содержит otbivki.json")
                    return
                imported = _json.loads(zf.read("otbivki.json").decode("utf-8"))
        except Exception as e:
            QMessageBox.critical(self, "Ошибка чтения", str(e))
            return

        imp_cats  = imported.get("categories", [])
        imp_items = imported.get("items", [])

        # Диалог выбора режима
        dlg = QDialog(self)
        dlg.setWindowTitle("Режим импорта")
        dlg.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        dlg.setFixedWidth(420)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;border-radius:8px;}"
            "QLabel{color:#e2e8f0;font-size:13px;}"
        )
        lay = QVBoxLayout(dlg); lay.setContentsMargins(20,16,20,16); lay.setSpacing(12)

        title_row = QHBoxLayout()
        title_row.addWidget(QLabel("📥  Импорт отбивок"))
        title_row.addStretch()
        cls = QPushButton("✕"); cls.setFixedSize(28,28)
        cls.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:#94a3b8;font-size:14px;}"
            "QPushButton:hover{background:#ef4444;color:#fff;border-radius:6px;}"
        )
        cls.clicked.connect(dlg.reject)
        title_row.addWidget(cls)
        lay.addLayout(title_row)

        info = QLabel(
            "Найдено в файле: категорий %d, отбивок %d.Выберите режим импорта:" % (
                len(imp_cats), len(imp_items)
            )
        )
        info.setStyleSheet("color:#94a3b8;font-size:12px;")
        lay.addWidget(info)

        _btn_ss = (
            "QPushButton{background:#1e2130;border:none;color:#e2e8f0;"
            "border-radius:6px;font-size:12px;font-weight:600;padding:8px 14px;"
            "text-align:left;}"
            "QPushButton:hover{background:#2d3748;border-color:#3b82f6;}"
        )

        mode = [None]

        def _pick(m):
            mode[0] = m
            dlg.accept()

        merge_btn = QPushButton("🔀  Объединить  —  добавить к существующим")
        merge_btn.setStyleSheet(_btn_ss)
        merge_btn.clicked.connect(lambda: _pick("merge"))
        lay.addWidget(merge_btn)

        replace_btn = QPushButton("♻️  Заменить  —  удалить всё и загрузить новые")
        replace_btn.setStyleSheet(_btn_ss)
        replace_btn.clicked.connect(lambda: _pick("replace"))
        lay.addWidget(replace_btn)

        cancel_btn = QPushButton("Отмена")
        cancel_btn.setFixedHeight(32)
        cancel_btn.setStyleSheet(
            "QPushButton{background:transparent;border:1px solid #475569;"
            "color:#64748b;border-radius:6px;padding:0 16px;}"
            "QPushButton:hover{border-color:#94a3b8;color:#e2e8f0;}"
        )
        cancel_btn.clicked.connect(dlg.reject)
        bot = QHBoxLayout(); bot.addStretch(); bot.addWidget(cancel_btn)
        lay.addLayout(bot)

        dlg.exec_()
        if mode[0] is None:
            return

        current = self._otb_data

        if mode[0] == "replace":
            self._otb_data = imported
        else:
            # Объединяем категории (без дублей)
            existing_cats = current.get("categories", [])
            for c in imp_cats:
                if c not in existing_cats:
                    existing_cats.append(c)
            # Объединяем отбивки — по id не дублируем, новые добавляем
            existing_ids = {x.get("id") for x in current.get("items", [])}
            merged_items = list(current.get("items", []))
            added = 0
            for item in imp_items:
                if item.get("id") not in existing_ids:
                    merged_items.append(item)
                    added += 1
            self._otb_data = {
                "categories": existing_cats,
                "items": merged_items,
            }

        self._otb_save(self._otb_data)
        self._otb_rebuild_cats()

        n_added = len(imp_items) if mode[0] == "replace" else added
        QMessageBox.information(
            self, "Импорт завершён",
            "Импортировано: отбивок %d, категорий %d" % (n_added, len(imp_cats))
        )

    def _otb_import_txt(self):
        """Импортирует один или несколько TXT-файлов как отбивки."""
        import os

        paths, _ = QFileDialog.getOpenFileNames(
            self, "Выберите TXT-файлы", "",
            "Текстовые файлы (*.txt);;Все файлы (*)"
        )
        if not paths:
            return

        data  = self._otb_load()
        items = data.get("items", [])
        cats  = data.get("categories", [])

        # Диалог: выбор категории для импортируемых файлов
        from PyQt5.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QComboBox, QLabel, QPushButton, QLineEdit
        from PyQt5.QtCore import Qt

        dlg = QDialog(self)
        dlg.setWindowTitle("Импорт TXT")
        dlg.setFixedWidth(380)
        dlg.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;border-radius:8px;}"
            "QLabel{color:#e2e8f0;font-size:13px;background:transparent;}"
            "QComboBox{background:#1e2130;border:1px solid #334155;border-radius:6px;"
            "color:#f1f5f9;padding:5px 10px;font-size:13px;}"
            "QComboBox QAbstractItemView{background:#1e2130;color:#f1f5f9;}"
            "QLineEdit{background:#1e2130;border:1px solid #334155;border-radius:6px;"
            "color:#f1f5f9;padding:5px 10px;font-size:13px;}"
        )
        vl = QVBoxLayout(dlg); vl.setContentsMargins(20, 16, 20, 16); vl.setSpacing(10)

        vl.addWidget(QLabel("Найдено файлов: <b>%d</b>" % len(paths)))

        vl.addWidget(QLabel("Добавить в категорию:"))
        cat_combo = QComboBox()
        cat_combo.addItem("— без категории —", "")
        for c in cats:
            cat_combo.addItem(c, c)
        cat_combo.addItem("+ Новая категория…", "__new__")
        vl.addWidget(cat_combo)

        new_cat_edit = QLineEdit()
        new_cat_edit.setPlaceholderText("Название новой категории")
        new_cat_edit.hide()
        vl.addWidget(new_cat_edit)

        def _on_cat_change(idx):
            new_cat_edit.setVisible(cat_combo.currentData() == "__new__")
            dlg.adjustSize()
        cat_combo.currentIndexChanged.connect(_on_cat_change)

        btn_row = QHBoxLayout(); btn_row.setSpacing(8); btn_row.addStretch()
        ok_btn = QPushButton("✅  Добавить")
        ok_btn.setFixedHeight(32)
        ok_btn.setStyleSheet(
            "QPushButton{background:#1a2e1a;border:1px solid #22c55e;"
            "color:#86efac;border-radius:6px;font-size:13px;font-weight:600;padding:0 16px;}"
            "QPushButton:hover{background:#15803d;color:#fff;}"
        )
        cancel_btn = QPushButton("Отмена")
        cancel_btn.setFixedHeight(32)
        cancel_btn.setStyleSheet(
            "QPushButton{background:#1e2130;border:1px solid #334155;"
            "color:#94a3b8;border-radius:6px;font-size:13px;padding:0 16px;}"
            "QPushButton:hover{background:#2d3748;}"
        )
        ok_btn.clicked.connect(dlg.accept)
        cancel_btn.clicked.connect(dlg.reject)
        btn_row.addWidget(cancel_btn); btn_row.addWidget(ok_btn)
        vl.addLayout(btn_row)

        if dlg.exec_() != QDialog.Accepted:
            return

        # Определяем категорию
        chosen_cat = cat_combo.currentData()
        if chosen_cat == "__new__":
            chosen_cat = new_cat_edit.text().strip()
            if chosen_cat and chosen_cat not in cats:
                cats.append(chosen_cat)
        elif chosen_cat == "":
            chosen_cat = ""

        # Импортируем файлы
        import uuid as _uuid, datetime as _dt
        added = 0
        for path in paths:
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
            except Exception:
                continue

            title = os.path.splitext(os.path.basename(path))[0]
            # Не дублируем по заголовку в той же категории
            if any(it.get("title") == title and it.get("category", "") == chosen_cat for it in items):
                title = title + " (%s)" % _dt.datetime.now().strftime("%d.%m %H:%M")

            items.append({
                "id":       str(_uuid.uuid4()),
                "category": chosen_cat,
                "title":    title,
                "text":     content,
            })
            added += 1

        data["categories"] = cats
        data["items"]      = items
        self._otb_save(data)
        self._otb_data = data
        self._otb_refresh()

        QMessageBox.information(
            self, "Готово",
            "Добавлено отбивок: %d" % added
        )

    def _otb_move_to_category(self, uid, new_cat):
        """Перемещает отбивку в другую категорию при drag&drop на папку."""
        items = self._otb_data.get("items", [])
        for item in items:
            if item.get("id") == uid:
                item["category"] = new_cat if new_cat else ""
                break
        self._otb_save(self._otb_data)
        self._otb_refresh()

    def _otb_reorder_before(self, dragged_uid, target_uid, target_cat):
        """Отбивку перетащили прямо на другую отбивку — вставляем dragged
        на место target (target и всё, что ниже, сдвигается вниз), вместо
        того чтобы вкладывать её как дочерний элемент."""
        if dragged_uid == target_uid:
            return
        items = self._otb_data.get("items", [])
        dragged_item = next((x for x in items if x.get("id") == dragged_uid), None)
        if dragged_item is None:
            return
        items.remove(dragged_item)
        dragged_item["category"] = target_cat if target_cat else ""
        target_idx = next((i for i, x in enumerate(items) if x.get("id") == target_uid), len(items))
        items.insert(target_idx, dragged_item)
        self._otb_data["items"] = items
        self._otb_save(self._otb_data)
        self._otb_refresh()

    def _otb_ctx(self, pos):
        if self._otb_mode == "common":
            return   # в общих — только кнопки снизу (Копировать/Убрать)
        item = self._otb_list.itemAt(pos)
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu{background:#1e2130;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;}"
            "QMenu::item{padding:6px 20px;}"
            "QMenu::item:selected{background:#3b82f6;border-radius:4px;}"
            "QMenu::separator{height:1px;background:#2d3748;margin:4px 8px;}"
        )
        cats = self._otb_data.get("categories", [])

        if item:
            uid = item.data(0, Qt.UserRole)
            is_folder = uid is None

            if is_folder:
                # ПКМ на папке
                cat_name = item.data(0, Qt.UserRole + 1)
                a_new_in = QAction("➕  Новая отбивка в папку", self)
                a_new_in.triggered.connect(lambda _, c=cat_name: self._otb_new(category=c))
                a_share_folder = QAction("🌐  Поделиться папкой в общие", self)
                a_share_folder.triggered.connect(lambda _, c=cat_name: self._otb_share_category(c))
                a_rename = QAction("✏️  Переименовать папку", self)
                a_rename.triggered.connect(lambda _, c=cat_name: self._otb_rename_category(c))
                a_del_cat = QAction("🗑  Удалить папку", self)
                a_del_cat.triggered.connect(lambda _, c=cat_name: self._otb_delete_category_ctx(c))
                a_new_folder_f = QAction("📁  Новая папка", self)
                a_new_folder_f.triggered.connect(self._otb_add_category_ctx)
                menu.addAction(a_new_in)
                menu.addAction(a_new_folder_f)
                menu.addSeparator()
                menu.addAction(a_share_folder)
                menu.addSeparator()
                menu.addAction(a_rename)
                menu.addSeparator()
                menu.addAction(a_del_cat)
            else:
                # ПКМ на отбивке — определяем её категорию
                items_list = self._otb_data.get("items", [])
                found_item = next((x for x in items_list if x.get("id") == uid), None)
                item_cat = found_item.get("category", "") if found_item else ""

                a_new_here = QAction("➕  Новая отбивка в эту папку", self)
                a_new_here.triggered.connect(lambda _, c=item_cat: self._otb_new(category=c if c else None))
                a_new_folder_n = QAction("📁  Новая папка", self)
                a_new_folder_n.triggered.connect(self._otb_add_category_ctx)
                menu.addAction(a_new_here)
                menu.addAction(a_new_folder_n)
                menu.addSeparator()

                a_edit = QAction("✏️  Редактировать", self)
                a_edit.triggered.connect(self._otb_edit)
                menu.addAction(a_edit)

                a_share_one = QAction("🌐  Поделиться в общие", self)
                a_share_one.triggered.connect(lambda _, u=uid: self._otb_share_one(u))
                menu.addAction(a_share_one)

                # Подменю "Переместить в папку"
                if cats:
                    move_menu = QMenu("📁  Переместить в папку", menu)
                    move_menu.setStyleSheet(menu.styleSheet())
                    for cat in cats:
                        a_move = QAction(cat, move_menu)
                        a_move.triggered.connect(lambda _, c=cat, u=uid: self._otb_move_to_category(u, c))
                        move_menu.addAction(a_move)
                    move_menu.addSeparator()
                    a_no_cat = QAction("— Без категории —", move_menu)
                    a_no_cat.triggered.connect(lambda _, u=uid: self._otb_move_to_category(u, ""))
                    move_menu.addAction(a_no_cat)
                    menu.addMenu(move_menu)

                menu.addSeparator()
                a_del = QAction("🗑  Удалить отбивку", self)
                a_del.triggered.connect(self._otb_delete)
                menu.addAction(a_del)
        else:
            # ПКМ на пустом месте
            a_new = QAction("➕  Новая отбивка", self)
            a_new.triggered.connect(self._otb_new)
            menu.addAction(a_new)
            menu.addSeparator()
            a_new_cat = QAction("📁  Новая папка", self)
            a_new_cat.triggered.connect(self._otb_add_category_ctx)
            menu.addAction(a_new_cat)

        menu.exec_(QCursor.pos())

    def _otb_add_category_ctx(self):
        """Создать новую папку через ПКМ."""
        name, ok = QInputDialog.getText(self, "Новая папка", "Название папки:")
        if ok and name.strip():
            name = name.strip()
            cats = self._otb_data.setdefault("categories", [])
            if name not in cats:
                cats.append(name)
                self._otb_save(self._otb_data)
                self._otb_rebuild_cats()
                self._otb_refresh()

    def _otb_rename_category(self, old_name):
        """Переименовать папку через ПКМ."""
        new_name, ok = QInputDialog.getText(self, "Переименовать папку",
                                             "Новое название:", text=old_name)
        if ok and new_name.strip() and new_name.strip() != old_name:
            new_name = new_name.strip()
            cats = self._otb_data.get("categories", [])
            if old_name in cats:
                cats[cats.index(old_name)] = new_name
            for item in self._otb_data.get("items", []):
                if item.get("category") == old_name:
                    item["category"] = new_name
            self._otb_save(self._otb_data)
            self._otb_rebuild_cats()
            self._otb_refresh()

    def _otb_delete_category_ctx(self, cat_name):
        """Удалить папку — с выбором: удалить отбивки или оставить без категории."""
        count = sum(1 for it in self._otb_data.get("items", [])
                    if it.get("category") == cat_name)
        if count > 0:
            from PyQt5.QtWidgets import QMessageBox as _MB
            mb = _MB(self)
            mb.setWindowTitle("Удалить папку")
            mb.setText("Папка «%s» содержит %d отбивок." % (cat_name, count))
            mb.setInformativeText("Что сделать с отбивками?")
            btn_del  = mb.addButton("🗑  Удалить всё", _MB.DestructiveRole)
            btn_keep = mb.addButton("📋  Оставить без папки", _MB.AcceptRole)
            mb.addButton("Отмена", _MB.RejectRole)
            mb.exec_()
            clicked = mb.clickedButton()
            if clicked == btn_del:
                self._otb_data["items"] = [
                    it for it in self._otb_data.get("items", [])
                    if it.get("category") != cat_name
                ]
            elif clicked == btn_keep:
                for it in self._otb_data.get("items", []):
                    if it.get("category") == cat_name:
                        it["category"] = ""
            else:
                return  # Отмена
        cats = self._otb_data.get("categories", [])
        if cat_name in cats:
            cats.remove(cat_name)
        self._otb_save(self._otb_data)
        self._otb_rebuild_cats()
        self._otb_refresh()



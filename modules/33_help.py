# -*- coding: utf-8 -*-
# MAoS · модуль «help» — справка.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class HelpWindow(QDialog):
    """База знаний MAoS: темы слева, статья справа, поиск сверху."""

    def __init__(self, win):
        super().__init__(win, Qt.Window)
        self.win = win
        self.setWindowTitle("Справка MAoS")
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.resize(1040, 720)
        self.setStyleSheet(
            "QDialog{background:#0f1117;}"
            "QLineEdit{background:#1e2130;border:1px solid #2d3748;border-radius:8px;color:#e2e8f0;"
            "padding:0 10px;font-size:13px;}"
            "QLineEdit:focus{border-color:#3b82f6;}"
            "QTreeWidget{background:#131722;border:1px solid #232a3a;border-radius:10px;color:#cbd5e1;"
            "font-size:13px;outline:none;padding:6px;show-decoration-selected:0;}"
            "QTreeWidget::item{padding:5px 4px;border-radius:6px;}"
            "QTreeWidget::item:selected{background:#1e3a5f;color:#ffffff;}"
            "QTreeWidget::item:hover{background:#1a2133;}"
            "QTreeWidget::branch{background:transparent;}"
            "QTreeWidget::branch:selected{background:transparent;}"
            "QTextBrowser{background:#131722;border:1px solid #232a3a;border-radius:10px;color:#cbd5e1;"
            "font-size:14px;padding:14px 18px;}"
            "QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:8px;color:#e2e8f0;"
            "font-size:12px;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{border-color:#3b82f6;}")
        lay = QVBoxLayout(self); lay.setContentsMargins(14, 12, 14, 14); lay.setSpacing(10)
        head = QHBoxLayout(); head.setSpacing(10)
        t = QLabel("📖  Справка MAoS")
        t.setStyleSheet("color:#e2e8f0;font-size:16px;font-weight:800;")
        head.addWidget(t)
        head.addSpacing(10)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Поиск по справке: «пинг», «отбивка», «камеры»…")
        self.search.setFixedHeight(34)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._open_first)
        head.addWidget(self.search, 1)
        self.back_b = QPushButton("◀"); self.back_b.setFixedSize(34, 34)
        self.back_b.setToolTip("Назад")
        self.fwd_b = QPushButton("▶"); self.fwd_b.setFixedSize(34, 34)
        self.fwd_b.setToolTip("Вперёд")
        head.addWidget(self.back_b); head.addWidget(self.fwd_b)
        lay.addLayout(head)
        body = QHBoxLayout(); body.setSpacing(10)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setFixedWidth(270)
        self.tree.setIndentation(12)
        self.tree.setRootIsDecorated(False)
        self.tree.itemClicked.connect(self._on_item)
        self.tree.currentItemChanged.connect(lambda cur, _prev: self._on_item(cur))
        body.addWidget(self.tree)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        fnt = QFont("Segoe UI"); fnt.setPixelSize(14)
        self.view.document().setDefaultFont(fnt)
        self.view.anchorClicked.connect(self._on_link)
        body.addWidget(self.view, 1)
        lay.addLayout(body, 1)
        self.back_b.clicked.connect(self.view.backward)
        self.fwd_b.clicked.connect(self.view.forward)
        self.view.backwardAvailable.connect(self.back_b.setEnabled)
        self.view.forwardAvailable.connect(self.fwd_b.setEnabled)
        self.back_b.setEnabled(False); self.fwd_b.setEnabled(False)
        self._items = {}
        self._cur = None
        self._build_tree()
        QShortcut(QKeySequence("Ctrl+F"), self).activated.connect(lambda: (self.search.setFocus(),
                                                                          self.search.selectAll()))
        QShortcut(QKeySequence("Esc"), self).activated.connect(self.close)

    def _articles(self):
        adm = False
        try:
            adm = bool(is_admin_user())
        except Exception:
            pass
        return [a for a in HELP_ARTICLES if adm or not a.get("admin")]

    def _build_tree(self):
        self.tree.clear()
        self._items = {}
        groups = {}
        for g in HELP_GROUPS:
            it = QTreeWidgetItem([g])
            f = it.font(0); f.setBold(True); it.setFont(0, f)
            it.setFlags(Qt.ItemIsEnabled)
            it.setForeground(0, QBrush(QColor("#64748b")))
            self.tree.addTopLevelItem(it)
            groups[g] = it
        for a in self._articles():
            it = QTreeWidgetItem(["%s  %s" % (a.get("icon", "•"), a["title"])])
            it.setData(0, Qt.UserRole, a["id"])
            groups[a["group"]].addChild(it)
            self._items[a["id"]] = it
        self.tree.expandAll()

    @staticmethod
    def _plain(a):
        return re.sub(r"<[^>]+>|%\([a-z0-9]+\)s", " ", a["title"] + " " + a["body"]).lower()

    def _filter(self, text):
        q = text.strip().lower()
        words = [w for w in re.split(r"\s+", q) if w]
        for aid, it in self._items.items():
            a = HELP_BY_ID[aid]
            ok = not words or all(w in self._plain(a) for w in words)
            it.setHidden(not ok)
        for i in range(self.tree.topLevelItemCount()):
            g = self.tree.topLevelItem(i)
            g.setHidden(all(g.child(j).isHidden() for j in range(g.childCount())))

    def _open_first(self):
        for aid, it in self._items.items():
            if not it.isHidden():
                self.open(aid)
                return

    def _on_item(self, it):
        if it is None:
            return
        aid = it.data(0, Qt.UserRole)
        if aid and aid != self._cur:
            self.open(aid)

    def _on_link(self, url):
        s = url.toString()
        if s.startswith("help:"):
            self.open(s[5:])
        elif s.startswith("tab:"):
            name = s[4:]
            try:
                self.win._tab_by_label(name)
                self.win.raise_(); self.win.activateWindow()
            except Exception:
                pass
        elif s.startswith("http"):
            QDesktopServices.openUrl(url)

    def _css(self):
        return ("body{font-family:'Segoe UI','Arial',sans-serif;font-size:14px;color:#cbd5e1;}"
                "h1{color:#e2e8f0;font-size:22px;font-weight:800;margin-top:6px;margin-bottom:8px;}"
                "h2{color:#93c5fd;font-size:16px;font-weight:700;margin-top:14px;margin-bottom:4px;}"
                "h3{color:#e2e8f0;font-size:14px;font-weight:700;margin-top:12px;margin-bottom:2px;}"
                "p{margin-top:4px;margin-bottom:6px;line-height:140%;}"
                "li{margin-bottom:4px;}"
                "a{color:#60a5fa;text-decoration:none;font-weight:600;}"
                "code{background-color:#1e2130;color:#93c5fd;font-family:Consolas,monospace;}"
                ".legend{color:#cbd5e1;}")

    def open(self, aid):
        a = HELP_BY_ID.get(aid)
        if a is None:
            return
        self._cur = aid
        it = self._items.get(aid)
        if it is not None and self.tree.currentItem() is not it:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(it)
            self.tree.blockSignals(False)
        if it is not None and it.parent() is not None and it.parent().indexOfChild(it) == 0:
            self.tree.scrollToItem(it.parent())          # первая статья группы — показать и заголовок
        doc = self.view.document()
        html = a["body"]
        if "{shot}" in html:
            img, legend = help_shot(self.win, a)
            if img is not None:
                url = QUrl("shot://%s/%d" % (aid, int(time.time() * 1000)))
                doc.addResource(QTextDocument.ImageResource, url, img)
                leg = ""
                if legend:
                    rows = "".join(
                        '<tr><td width="26" valign="top"><span style="background-color:#3b82f6;'
                        'color:#ffffff;font-weight:800;">&nbsp;%d&nbsp;</span></td><td>%s</td></tr>' % (n, t)
                        for n, t in enumerate(legend, 1))
                    leg = '<table cellpadding="3" cellspacing="0" class="legend">%s</table>' % rows
                shot = ('<p align="center" style="line-height:100%%;"><img src="%s" width="%d" height="%d"></p>%s'
                        % (url.toString(), img.width(), img.height(), leg))
            else:
                shot = "<p><i>(вкладка сейчас недоступна — снимка нет)</i></p>"
            html = html.replace("{shot}", shot)
        for m in re.findall(r"\{pic:([a-z_]+)\}", html):
            img = help_pic(m)
            if img is None:
                html = html.replace("{pic:%s}" % m, "")
                continue
            url = QUrl("pic://%s" % m)
            doc.addResource(QTextDocument.ImageResource, url, img)
            html = html.replace("{pic:%s}" % m, '<p align="center" style="line-height:100%%;"><img src="%s" width="%d" height="%d"></p>'
                                % (url.toString(), img.width(), img.height()))
        # связанные статьи из той же группы
        same = [x for x in self._articles() if x["group"] == a["group"] and x["id"] != aid]
        if same:
            html += ('<hr><p style="color:#64748b;">Ещё в разделе «%s»: %s</p>'
                     % (a["group"], " · ".join(_see(x["id"], x["title"]) for x in same)))
        html = html.replace("%%", "%")
        full = "<html><head><style>%s</style></head><body>%s</body></html>" % (self._css(), html)
        try:
            full = _theme.current().map_text(full)
        except Exception:
            pass
        self.view.setHtml(full)
        self.view.verticalScrollBar().setValue(0)
        q = self.search.text().strip()
        if q:
            self.view.find(q.split()[0])


def open_help(win, aid=None):
    """Открыть справку (если уже открыта — поднять) на статье aid или по текущей вкладке."""
    dlg = getattr(win, "_help_win", None)
    try:
        if dlg is None or not dlg.isVisible():
            raise RuntimeError
    except RuntimeError:
        dlg = HelpWindow(win)
        win._help_win = dlg
        g = win.geometry()
        dlg.move(g.center().x() - dlg.width() // 2, g.center().y() - dlg.height() // 2)
    if aid is None:
        aid = "start"
        try:
            idx = win.stack.currentIndex()
            page = win.stack.widget(idx)
            for label, wdg in win._tab_widgets.items():
                if wdg is page:
                    for key, art in HELP_TAB_MAP.items():
                        if key in label:
                            aid = art
        except Exception:
            pass
    dlg.show()
    dlg.raise_()
    dlg.activateWindow()
    dlg.open(aid)
    return dlg

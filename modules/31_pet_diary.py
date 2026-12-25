# -*- coding: utf-8 -*-
# MAoS · модуль «pet_diary» — питомец: дневник.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class PetDiary:
    """Дневник мышки: счётчики за день и короткие записи с временем.
    Хранится отдельно от конфига — ~/.maos_pet_diary.json."""

    def __init__(self, path=None):
        self.path = path or PET_DIARY_FILE
        self.days = {}
        self._dirty_t = 0.0
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data.get("days"), dict):
                self.days = data["days"]
        except Exception:
            pass

    @staticmethod
    def key_now():
        """Ключ дня. У ночной смены день — это дата начала смены (ночь с 18 на 19 — «18-е»)."""
        if _PET_NIGHT[0]:
            return (pet_msk_now() - timedelta(hours=12)).strftime("%Y-%m-%d")
        return time.strftime("%Y-%m-%d")

    @staticmethod
    def hm():
        return pet_now().strftime("%H:%M")

    def today(self, rel=None):
        k = self.key_now()
        d = self.days.get(k)
        if d is None:
            hm = self.hm()
            d = {"c": {}, "ev": [], "first": hm, "last": hm, "rel0": rel, "rel1": rel}
            if _PET_NIGHT[0]:
                d["night"] = True
            self.days[k] = d
            if len(self.days) > PET_DIARY_KEEP:
                for old in sorted(self.days)[:-PET_DIARY_KEEP]:
                    self.days.pop(old, None)
            self._dirty()
        return d

    def _dirty(self):
        if not self._dirty_t:
            self._dirty_t = time.time()

    def touch(self, rel):
        d = self.today(rel)
        hm = self.hm()
        r = round(float(rel), 1)
        if d.get("rel0") is None:
            d["rel0"] = r
        if d.get("last") != hm or d.get("rel1") != r:
            d["last"] = hm
            d["rel1"] = r
            self._dirty()

    def count(self, key, n=1):
        c = self.today()["c"]
        c[key] = c.get(key, 0) + n
        self._dirty()
        return c[key]

    def get(self, key):
        return self.today()["c"].get(key, 0)

    def note(self, kind, text=None, merge=600):
        """Запись в дневник. Одинаковые подряд (в пределах merge секунд)
        склеиваются: «… ×3»."""
        d = self.today()
        ev = d["ev"]
        now = time.time()
        if ev and ev[-1][1] == kind and now - ev[-1][3] < merge:
            ev[-1][4] += 1
            ev[-1][3] = now
            self._dirty()
            return
        if len(ev) >= PET_DIARY_MAX_EV:
            return
        if text is None:
            lst = PET_DIARY_NOTES.get(kind) or [kind]
            text = random.choice(lst)
        ev.append([self.hm(), kind, text, now, 1])
        self._dirty()

    def save(self, force=False):
        if not self._dirty_t and not force:
            return
        self._dirty_t = 0.0
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"days": self.days}, f, ensure_ascii=False)
            os.replace(tmp, self.path)
        except Exception:
            pass

    def save_due(self):
        if self._dirty_t and time.time() - self._dirty_t > 30:
            self.save()


def _pet_rel_key(rel):
    for lo, key, _t in PET_REL_LEVELS:
        if rel >= lo:
            return key
    return "furious"


def pet_diary_compose(day_key, d, name, swear=False):
    """Страница дневника: заголовок, настроение и абзацы от лица мышки."""
    rnd = random.Random(day_key)
    c = d.get("c", {})
    rel1 = d.get("rel1")
    rel1 = 40.0 if rel1 is None else float(rel1)
    rel0 = d.get("rel0")
    rel0 = rel1 if rel0 is None else float(rel0)
    tier = _pet_rel_key(rel1)
    night = bool(d.get("night"))
    try:
        dt = datetime.strptime(day_key, "%Y-%m-%d")
        if night:
            d2 = dt + timedelta(days=1)
            title = "🌙 Ночь с %s на %s, %d–%d %s" % (PET_DAYS_SHORT[dt.weekday()], PET_DAYS_SHORT[d2.weekday()],
                                                    dt.day, d2.day, PET_MONTHS[d2.month - 1])
        else:
            title = "%s, %d %s" % (PET_WEEKDAYS[dt.weekday()], dt.day, PET_MONTHS[dt.month - 1])
    except Exception:
        title = day_key
    today = day_key == PetDiary.key_now()
    mood = {"love": "💕", "friend": "😊", "neutral": "😐", "angry": "😠", "furious": "💢"}[tier]
    paras = []

    opens = {
        "love":    ["Дорогой дневник! Сегодня был чудесный день 💕", "Милый дневничок, я счастлива!"],
        "friend":  ["Дорогой дневник, день прошёл неплохо.", "Привет, дневник! Сегодня было хорошо."],
        "neutral": ["Дневник. День как день.", "Ну что, дневник, обычный день."],
        "angry":   ["Дневник, я злюсь.", "Дневник, сегодня мной пренебрегали."],
        "furious": ["ДНЕВНИК. Я В ЯРОСТИ.", "Дневник, это был худший день."],
    }[tier]
    if swear and tier in ("angry", "furious"):
        opens = opens + (["ДНЕВНИК. ЭТО П**ЕЦ."] if tier == "furious" else ["Дневник, день был х**вый."])
    s = rnd.choice(opens)
    first, last = d.get("first", "?"), d.get("last", "?")
    if today:
        s += " Он пришёл в %s." % first
    else:
        s += " Он пришёл в %s, ушёл в %s." % (first, last)
    try:
        h1 = int(first.split(":")[0]); h2 = int(last.split(":")[0])
        if night:
            if 9 <= h2 < 18 and not today:
                s += " Засиделся после смены — до %s." % last
            h1, h2 = 12, 12                         # у ночной смены «рано/поздно» считаются иначе
        if h1 < 8:
            s += " Рано! Трудоголик?"
        if (h2 >= 20 or h2 < 4) and not night:
            s += " Засиделся допоздна."
    except Exception:
        pass
    paras.append(s)

    # работа
    w = []
    def add(key, f):
        n = c.get("w_" + key, 0)
        if n:
            w.append(f(n))
    add("cards_opened", lambda n: "открыл %d %s магазинов" % (n, _ru_plural(n, "карточку", "карточки", "карточек")))
    add("comments_posted", lambda n: "оставил %d %s" % (n, _ru_plural(n, "комментарий", "комментария", "комментариев")))
    add("pc_connected", lambda n: "подключался к ПК %s" % _ru_times(n))
    add("pings", lambda n: "запустил %d %s" % (n, _ru_plural(n, "пинг", "пинга", "пингов")))
    add("scans", lambda n: "сканировал сеть %s" % _ru_times(n))
    add("sql_queries", lambda n: "выполнил %d SQL-%s" % (n, _ru_plural(n, "запрос", "запроса", "запросов")))
    add("dvr_connected", lambda n: "смотрел камеры %s" % _ru_times(n))
    add("dvr_archive_searches", lambda n: "рылся в архиве камер %s" % _ru_times(n))
    add("router_detects", lambda n: "определил %d %s" % (n, _ru_plural(n, "роутер", "роутера", "роутеров")))
    add("otb_shared", lambda n: "поделился %d %s" % (n, _ru_plural(n, "отбивкой", "отбивками", "отбивками")))
    add("hotkeys_created", lambda n: "сделал %d %s" % (n, _ru_plural(n, "хоткей", "хоткея", "хоткеев")))
    add("cubic_logs_read", lambda n: "читал логи %s" % _ru_times(n))
    add("sd_closed", lambda n: "закрыл %d %s в SD" % (n, _ru_plural(n, "заявку", "заявки", "заявок")))
    score = sum(PET_WORK.get(k[2:], {}).get("w", 0) * v for k, v in c.items() if k.startswith("w_"))
    memes = c.get("meme_asked", 0)
    if w:
        s = "Работал: " + ", ".join(w) + "."
        if score >= 30:
            s += " " + rnd.choice(["Пахал как конь. Я горжусь 💪", "Настоящий герой поддержки!"])
        elif score >= 10:
            s += " " + rnd.choice(["Неплохо поработал.", "Нормально так потрудился."])
        else:
            s += " " + rnd.choice(["Маловато, если честно.", "Мог бы и побольше."])
    else:
        s = rnd.choice(["Работы я сегодня не видела.", "Работал? Не заметила."]) if not today else \
            "Работы пока не видела."
    if c.get("w_afk_opened"):
        s += " Зато в АФК Героя заходил %s 😏" % _ru_times(c["w_afk_opened"])
    if memes >= 5 and score < 10:
        s += " А мемов попросил %d. Работничек." % memes
    elif memes:
        s += " Мемов попросил: %d." % memes
    paras.append(s)

    # хорошее
    good = []
    if c.get("petted"):
        good.append("гладил меня %s" % _ru_times(c["petted"]))
    if c.get("fed"):
        good.append("угостил сыром %s" % _ru_times(c["fed"]))
    if c.get("games"):
        g = c["games"]; won = c.get("games_won", 0)
        good.append("играли %s (он выиграл %d, я — %d)" % (_ru_times(g), won, g - won))
    if good:
        s = "Ещё он " + ", ".join(good) + "."
        if c.get("petted", 0) >= 10:
            s += " Мррр 💕"
    else:
        s = "Ни разу не погладил. Обидно." if not today else "Пока ни разу не погладил. Жду."
    paras.append(s)

    # плохое
    bad = []
    if c.get("thrown"):
        bad.append("швырял меня %s" % _ru_times(c["thrown"]))
    if c.get("shaken"):
        bad.append("тряс окно %s" % _ru_times(c["shaken"]))
    if c.get("teased"):
        bad.append("отнимал меня у сыра %s" % _ru_times(c["teased"]))
    if bad:
        s = "Но ещё он " + ", ".join(bad) + ". " + rnd.choice(["Я всё помню.", "Я это запомнила.", "Не прощу."])
        if swear and len(bad) >= 2:
            s += " П**ец, короче."
        paras.append(s)

    misc = []
    if c.get("mischief"):
        misc.append("А я напакостила %s 😈" % _ru_times(c["mischief"]))
    if c.get("errors"):
        misc.append("Ошибок было %d — я каждый раз пугалась." % c["errors"])
    if c.get("memes"):
        misc.append("Принесла %d %s." % (c["memes"], _ru_plural(c["memes"], "мем", "мема", "мемов")))
    if misc:
        paras.append(" ".join(misc))

    delta = rel1 - rel0
    if delta >= 8:
        s = "Мы стали ближе (%+d). Хороший он всё-таки." % round(delta)
    elif delta <= -8:
        s = "Отношения испортились (%+d). Завтра буду пакостить." % round(delta)
    else:
        s = rnd.choice(["В целом ничего не изменилось.", "Живём дальше."])
    paras.append(s)

    events = []
    for ev in d.get("ev", []):
        txt = ev[2] + (" ×%d" % ev[4] if ev[4] > 1 else "")
        events.append((ev[0], txt))
    return {"title": title, "mood": mood, "rel": rel1, "paras": paras,
            "events": events, "sign": "— %s %s" % (name, "🦉" if _PET_SPECIES_NOW[0] == "owl" else "🐭")}


_PET_FAMS = []


def _pet_hand_font(px):
    if not _PET_FAMS:
        from PyQt5.QtGui import QFontDatabase
        _PET_FAMS.append(set(QFontDatabase().families()))
    fams = _PET_FAMS[0]
    for fam in ("Segoe Print", "Comic Sans MS", "Ink Free", "Segoe Script"):
        if fam in fams:
            f = QFont(fam)
            break
    else:
        f = QFont()
    f.setPixelSize(px)
    return f


class PetDiaryPage(QWidget):
    """Тетрадный лист: линейки, поля, текст «от руки»."""
    LINE = 27
    LEFT = 54
    RIGHT = 20
    TOP = 22

    def __init__(self, parent=None):
        super().__init__(parent)
        self.page = None
        self.font_body = _pet_hand_font(15)
        self.font_title = _pet_hand_font(20)
        self.font_title.setBold(True)
        self.font_small = _pet_hand_font(13)
        self._lines = []
        self.setMinimumWidth(480)

    def set_page(self, page):
        self.page = page
        self._layout()
        self.update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._layout()

    @staticmethod
    def _wrap(fm, text, width):
        out, cur = [], ""
        for word in text.split(" "):
            t = word if not cur else cur + " " + word
            if fm.horizontalAdvance(t) <= width or not cur:
                cur = t
            else:
                out.append(cur)
                cur = word
        if cur:
            out.append(cur)
        return out

    def _layout(self):
        """Раскладывает текст по строкам тетради: (строка, x, шрифт, цвет, текст)."""
        self._lines = []
        if self.page is None:
            return
        width = self.width() - self.LEFT - self.RIGHT
        fb, ft, fs = (QFontMetrics(self.font_body), QFontMetrics(self.font_title),
                      QFontMetrics(self.font_small))
        row = 0
        ink, blue, gray, red = "ink", "blue", "gray", "red"
        self._lines.append((row, 0, "title", ink, self.page["title"]))
        self._lines.append((row, -1, "title", red, "%s %+d" % (self.page["mood"], round(self.page["rel"]))))
        row += 2
        for para in self.page["paras"]:
            for i, ln in enumerate(self._wrap(fb, para, width - 18)):
                self._lines.append((row, 18 if i == 0 else 0, "body", ink, ln))
                row += 1
        if self.page["events"]:
            row += 1
            self._lines.append((row, 0, "body", blue, "Заметки на полях:"))
            row += 1
            tw = fs.horizontalAdvance("00:00  ")
            for hm, txt in self.page["events"]:
                self._lines.append((row, 0, "small", gray, hm))
                for i, ln in enumerate(self._wrap(fs, txt, width - tw)):
                    self._lines.append((row, tw, "small", blue, ln))
                    row += 1
        row += 1
        self._lines.append((row, -1, "body", ink, self.page["sign"]))
        row += 2
        self.setMinimumHeight(self.TOP + row * self.LINE + 10)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        w, h = self.width(), self.height()
        p.fillRect(self.rect(), RawQColor(251, 247, 234))
        p.setPen(QPen(RawQColor(186, 206, 232), 1))
        y = self.TOP + self.LINE
        while y < h:
            p.drawLine(0, y, w, y)
            y += self.LINE
        p.setPen(QPen(RawQColor(232, 128, 128), 1.4))
        p.drawLine(self.LEFT - 12, 0, self.LEFT - 12, h)
        # дырочки под кольца
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(222, 214, 196))
        yy = 40
        while yy < h:
            p.drawEllipse(QPointF(18, yy), 6, 6)
            yy += 90
        cols = {"ink": RawQColor(38, 46, 92), "blue": RawQColor(48, 86, 170),
                "gray": RawQColor(130, 130, 140), "red": RawQColor(196, 64, 64)}
        fonts = {"body": self.font_body, "title": self.font_title, "small": self.font_small}
        for row, x, fk, ck, text in self._lines:
            f = fonts[fk]
            p.setFont(f)
            p.setPen(cols[ck])
            fm = QFontMetrics(f)
            base = self.TOP + (row + 1) * self.LINE - 6
            if fk == "title" and row == 0:
                base += self.LINE // 2
            if x < 0:
                xx = w - self.RIGHT - fm.horizontalAdvance(text)
            else:
                xx = self.LEFT + x
            p.drawText(QPointF(xx, base), text)
        p.end()


class PetDiaryDialog(QDialog):
    """Окно дневника: листаем дни стрелками."""

    def __init__(self, pet):
        super().__init__(pet.win, Qt.FramelessWindowHint | Qt.Dialog)
        self.pet = pet
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setModal(False)
        self.resize(600, 640)
        self.setStyleSheet(
            "QDialog{background:#0f1117;border:1px solid #2d3748;border-radius:10px;}"
            "QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:13px;font-weight:600;padding:4px 10px;}"
            "QPushButton:hover{border-color:#3b82f6;color:#ffffff;}"
            "QPushButton:disabled{color:#475569;border-color:#1e2130;}")
        lay = QVBoxLayout(self); lay.setContentsMargins(14, 12, 14, 12); lay.setSpacing(10)
        head = QHBoxLayout()
        t = QLabel("📔  Дневник: %s" % pet.name)
        t.setStyleSheet("color:#e2e8f0;font-size:13px;font-weight:700;")
        head.addWidget(t); head.addStretch()
        self.prev_b = QPushButton("◀"); self.prev_b.setFixedSize(34, 28)
        self.day_lbl = QLabel(); self.day_lbl.setStyleSheet("color:#94a3b8;font-size:12px;")
        self.next_b = QPushButton("▶"); self.next_b.setFixedSize(34, 28)
        self.prev_b.clicked.connect(lambda: self.step(-1))
        self.next_b.clicked.connect(lambda: self.step(+1))
        self.week_b = QPushButton("📊 Неделя"); self.week_b.setFixedHeight(28)
        self.week_b.clicked.connect(lambda: self.set_week(not self.week))
        head.addWidget(self.week_b); head.addSpacing(6)
        head.addWidget(self.prev_b); head.addWidget(self.day_lbl); head.addWidget(self.next_b)
        head.addSpacing(8)
        x = QPushButton("✕"); x.setFixedSize(28, 26); x.clicked.connect(self.close)
        x.setStyleSheet("QPushButton{background:transparent;border:none;color:#94a3b8;font-size:13px;padding:0;}"
                        "QPushButton:hover{background:#ef4444;color:#ffffff;border-radius:6px;}")
        head.addWidget(x)
        lay.addLayout(head)
        self.sc = QScrollArea(); self.sc.setWidgetResizable(True)
        self.sc.setFrameShape(QFrame.NoFrame)
        self.sc.setStyleSheet("QScrollArea{background:transparent;border:none;}")
        self.page_w = PetDiaryPage()
        self.sc.setWidget(self.page_w)
        lay.addWidget(self.sc, 1)
        self.week = False
        self.keys = []
        self.i = 0
        self.reload(to_end=True)
        win = pet.win
        g = win.geometry()
        self.move(g.center().x() - self.width() // 2, g.center().y() - self.height() // 2)

    def reload(self, to_end=False):
        dia = self.pet.diary
        dia.touch(self.pet.rel)
        self.keys = sorted(dia.days)
        if to_end or self.i >= len(self.keys):
            self.i = len(self.keys) - 1
        self.show_day()

    def step(self, d):
        if self.week:
            # листаем по неделям: прыгаем на 7 дней
            try:
                cur = datetime.strptime(self.keys[self.i], "%Y-%m-%d") + timedelta(days=7 * d)
                ck = cur.strftime("%Y-%m-%d")
                cand = [i for i, k in enumerate(self.keys) if (k <= ck if d > 0 else k <= ck)]
                self.i = max(0, min(len(self.keys) - 1, cand[-1] if cand else 0))
            except Exception:
                pass
        else:
            self.i = max(0, min(len(self.keys) - 1, self.i + d))
        self.show_day()

    def set_week(self, on):
        self.week = bool(on)
        self.week_b.setText("📔 День" if self.week else "📊 Неделя")
        self.show_day()

    def show_day(self):
        if not self.keys:
            return
        k = self.keys[self.i]
        sw = bool(self.pet.cfg("pet_swear", True))
        if self.week:
            page = pet_diary_week_compose(self.pet.diary.days, k, self.pet.name, sw)
        else:
            page = pet_diary_compose(k, self.pet.diary.days[k], self.pet.name, sw)
            page["night"] = bool(self.pet.diary.days[k].get("night"))
            ql = pet_quest_lines(self.pet.diary.days[k])
            if ql:
                done = all(h >= n for _t, h, n in ql)
                page["paras"].append(("Задание дня ⭐ выполнено: " if done else "Задание дня: ") +
                                     "; ".join("%s (%d/%d)" % (t, h, n) for t, h, n in ql) + ".")
        nt = page.get("night", False)
        page["title"] = pet_txt(page["title"], night=nt)
        page["paras"] = [pet_txt(x, night=nt) for x in page["paras"]]
        page["events"] = [(hm, pet_txt(x, night=nt)) for hm, x in page["events"]]
        page["sign"] = pet_txt(page["sign"], night=nt)
        self.page_w.set_page(page)
        self.week_b.setText(pet_txt("📔 День", night=_PET_NIGHT[0]) if self.week else "📊 Неделя")
        self.day_lbl.setText("%d / %d" % (self.i + 1, len(self.keys)))
        self.prev_b.setEnabled(self.i > 0)
        self.next_b.setEnabled(self.i < len(self.keys) - 1)
        self.sc.verticalScrollBar().setValue(0)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        elif e.key() == Qt.Key_Left:
            self.step(-1)
        elif e.key() == Qt.Key_Right:
            self.step(+1)
        else:
            super().keyPressEvent(e)


# ═════════════════════════════════════════════════════════════════════
#  ГАРДЕРОБ
# ═════════════════════════════════════════════════════════════════════
# unlock: None — доступно сразу; "gift" — дарит мышка при хороших
# отношениях; "anniv" — юбилеи знакомства; "quest" — каждые 3 задания дня.
PET_UNLOCK_HOW = {"gift": "подарок мышки", "anniv": "юбилей знакомства", "quest": "за задания дня"}

PET_FURS = {   # ключ: (название, шерсть, тень, животик, как открыть)
    "gray":   ("Серая",      (156, 163, 175), (107, 114, 128), (209, 213, 219), None),
    "white":  ("Белая",      (241, 245, 249), (196, 205, 218), (255, 255, 255), None),
    "brown":  ("Коричневая", (150, 108, 76),  (112, 78, 54),   (216, 188, 160), None),
    "black":  ("Чёрная",     (62, 66, 78),    (34, 38, 46),    (118, 124, 136), None),
    "ginger": ("Рыжая",      (236, 152, 74),  (196, 112, 46),  (252, 216, 172), None),
    "cream":  ("Кремовая",   (236, 222, 194), (200, 182, 152), (250, 245, 232), None),
    "smoky":  ("Дымчатая",   (124, 142, 164), (88, 104, 126),  (192, 206, 222), None),
    "pink":   ("Розовая",    (244, 172, 202), (222, 122, 162), (252, 224, 236), "gift"),
    "mint":   ("Мятная",     (150, 214, 190), (98, 170, 146),  (214, 242, 230), "gift"),
    "lilac":  ("Сиреневая",  (196, 170, 232), (150, 120, 200), (232, 220, 250), "quest"),
    "gold":   ("Золотая",    (234, 192, 82),  (192, 148, 42),  (250, 228, 152), "anniv"),
}
PET_HATS = {
    "none":       ("Без шапки", None),
    "santa":      ("Колпак Деда Мороза", None),
    "ushanka":    ("Ушанка", None),
    "beanie":     ("Шапочка с помпоном", None),
    "cap":        ("Кепка", None),
    "bow":        ("Бантик", None),
    "helmet":     ("Каска айтишника", None),
    "headphones": ("Наушники", "quest"),
    "party":      ("Праздничный колпачок", "anniv"),
    "crown":      ("Корона", "anniv"),
    "tophat":     ("Цилиндр", "gift"),
    "cowboy":     ("Ковбойская шляпа", "gift"),
    "wizard":     ("Шляпа волшебника", "quest"),
}
PET_NECKS = {
    "none":   ("Ничего", None),
    "scarf":  ("Шарф", None),
    "bowtie": ("Бабочка", None),
    "bell":   ("Колокольчик", None),
    "badge":  ("Бейджик «Поддержка»", None),
    "tie":    ("Галстук", "gift"),
    "chain":  ("Золотая цепь", "anniv"),
    "medal":  ("Медаль", "quest"),
}
PET_FACES = {
    "none":       ("Ничего", None),
    "glasses":    ("Очки", None),
    "sunglasses": ("Тёмные очки", "gift"),
    "monocle":    ("Монокль", "quest"),
    "blush":      ("Румянец", None),
}
PET_SIZES = {"s": ("Маленькая", 0.86), "m": ("Обычная", 1.0), "l": ("Пухленькая", 1.14)}
PET_LOOK_DEFAULT = {"species": "mouse", "fur": "gray", "hat": "none", "neck": "none", "face": "none", "size": "m"}
PET_WARDROBE = (("fur", PET_FURS), ("hat", PET_HATS), ("neck", PET_NECKS), ("face", PET_FACES))


def pet_item_unlock(slot, key):
    tab = dict(PET_WARDROBE)[slot]
    it = tab.get(key)
    return None if it is None else it[-1]


def pet_look_clean(look):
    out = dict(PET_LOOK_DEFAULT)
    if isinstance(look, dict):
        for slot, tab in PET_WARDROBE:
            if look.get(slot) in tab:
                out[slot] = look[slot]
        if look.get("size") in PET_SIZES:
            out["size"] = look["size"]
        if look.get("species") in ("mouse", "owl", "fox", "bee"):
            out["species"] = look["species"]
        try:
            f = float(look.get("fat", 0) or 0)
            if f > 0.01:
                out["fat"] = round(max(0.0, min(1.0, f)), 2)      # упитанность (видят и коллеги)
        except (TypeError, ValueError):
            pass
    return out


def pet_is_new_year(d=None):
    d = d or datetime.now()
    return (d.month == 12 and d.day >= 15) or (d.month == 1 and d.day <= 10)


def pet_draw_figure(p, st, t, look, vy=0.0, state_t=1.0, holding=False, happy=0.0,
                    blink=0.0, rel=40.0, backpack=False):
    """Рисует мышку в точке (0,0) — лапки, смотрит вправо. Общая для своей
    мышки, гостей от коллег и превью в гардеробе."""
    look = look or PET_LOOK_DEFAULT
    if look.get("species") == "owl":
        return pet_draw_owl(p, st, t, look, vy=vy, state_t=state_t, holding=holding, happy=happy,
                            blink=blink, rel=rel, backpack=backpack)
    _n, c_fur, c_fd, c_bel, _u = PET_FURS.get(look.get("fur"), PET_FURS["gray"])
    fur, fur_d, belly = RawQColor(*c_fur), RawQColor(*c_fd), RawQColor(*c_bel)
    fat = max(0.0, min(1.0, float(look.get("fat", 0) or 0)))
    pink = RawQColor(249, 168, 212)
    pink_d = RawQColor(236, 72, 153)
    dark = RawQColor(17, 24, 39)
    size = PET_SIZES.get(look.get("size"), PET_SIZES["m"])[1]

    moving = st in ("walk", "run")
    sp = 14 if st == "run" else (6 if st == "stroll" else 9)
    if st == "stroll":
        moving = True
    bob = abs(math.sin(t * sp)) * (2.2 if st == "run" else 1.4) if moving else 0.0
    breathe = math.sin(t * 2.2) * 0.6 if not moving else 0.0
    squash = 1.0
    if st == "sleep":
        squash = 0.82
    elif st in ("fall", "jump"):
        squash = 1.08 if vy < 0 else 0.96
    elif st == "boop":
        squash = 0.9 + 0.1 * min(1.0, state_t / 0.3)
    elif st == "stretch":
        squash = 1.0 + 0.12 * math.sin(min(1.0, state_t / 1.2) * math.pi)

    p.save()
    p.scale(size, size)
    p.translate(0, -bob)

    # хвост
    wag = math.sin(t * (6 if st in ("pet", "present", "eat", "wave") else 2.4))
    if holding:
        wag *= 0.15
    tail = QPainterPath()
    tx0 = -18 - 5 * fat                     # толстой — хвост от круглого бока, но не шире окошка
    tl = 1.0 - 0.22 * fat
    tail.moveTo(tx0, -9 - 3 * fat)
    tail.cubicTo(tx0 - 14 * tl, -6 + wag * 3, tx0 - 20 * tl, -22 - wag * 6, tx0 - 28 * tl, -16 + wag * 8)
    p.setPen(QPen(pink, 2.6, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawPath(tail)

    # лапки
    p.setPen(Qt.NoPen)
    p.setBrush(pink)
    if st == "drag":
        for fx_, fy in ((-9, 4 + math.sin(t * 12) * 2), (9, 4 + math.cos(t * 12) * 2)):
            p.drawEllipse(QPointF(fx_, fy), 3.2, 2.6)
    elif st != "sleep" and st != "hide":
        k = math.sin(t * sp) * (4 if moving else 0) * (1 - 0.5 * fat)
        p.drawEllipse(QPointF(-9 - 5 * fat + k, -1.5), 4, 2.4)
        p.drawEllipse(QPointF(9 + 5 * fat - k, -1.5), 4, 2.4)

    # тело (упитанность: шире и выше — до шарика; низ остаётся на лапках)
    bw, bh = 21 + 9 * fat, 14 + 12 * fat
    p.save()
    p.scale(1.0, squash)
    p.setBrush(fur)
    p.drawEllipse(QPointF(-2, -1 - bh - breathe), bw, bh + breathe)
    p.setBrush(belly)
    p.drawEllipse(QPointF(4 + 2 * fat, -10 - 9 * fat - breathe * 0.5), 12 + 7 * fat, 7 + 9 * fat)
    p.restore()

    if backpack:
        p.setPen(QPen(RawQColor(30, 64, 175), 1.2))
        p.setBrush(RawQColor(59, 130, 246))
        p.drawRoundedRect(QRectF(-25, -31 * squash, 15, 17), 4, 4)
        p.setBrush(RawQColor(37, 99, 235))
        p.drawRoundedRect(QRectF(-24, -22 * squash, 13, 6), 2, 2)
        p.setPen(QPen(RawQColor(30, 64, 175), 2))
        p.drawLine(QPointF(-12, -29 * squash), QPointF(-2, -22 * squash))

    hy = (-22 - 13 * fat) * squash - breathe
    hx = 15 + 7 * fat
    # лапка машет
    if st == "wave":
        ang = math.sin(t * 10) * 25
        p.save()
        p.translate(8, -20 * squash)
        p.rotate(-60 + ang)
        p.setPen(Qt.NoPen); p.setBrush(fur)
        p.drawRoundedRect(QRectF(-3, -16, 6, 16), 3, 3)
        p.setBrush(pink)
        p.drawEllipse(QPointF(0, -16), 3.6, 3.2)
        p.restore()
        p.setPen(Qt.NoPen)
    # уши
    ear_tw = math.sin(t * 13) * 1.5 if st in ("pet", "boop") else 0.0
    p.setBrush(fur_d)
    p.drawEllipse(QPointF(hx - 9, hy - 10 + ear_tw), 8.5, 8.5)
    p.setBrush(fur)
    p.drawEllipse(QPointF(hx - 1, hy - 12 - ear_tw), 9, 9)
    p.setBrush(pink)
    p.drawEllipse(QPointF(hx - 1, hy - 12 - ear_tw), 5.6, 5.6)

    # голова
    p.setBrush(fur)
    head = QPainterPath()
    head.addEllipse(QPointF(hx, hy), 11.5, 10.5)
    snout = QPainterPath()
    snout.moveTo(hx + 4, hy - 6)
    snout.quadTo(hx + 17, hy - 1, hx + 18, hy + 2.5)
    snout.quadTo(hx + 12, hy + 8, hx + 2, hy + 8)
    snout.closeSubpath()
    p.drawPath(head.united(snout))
    p.setBrush(pink_d)
    p.drawEllipse(QPointF(hx + 18, hy + 2.2), 2.6, 2.3)
    if happy > 0.2 or st in ("pet", "eat", "present", "wave") or look.get("face") == "blush" or fat > 0.5:
        p.setBrush(RawQColor(244, 114, 182, 150 if look.get("face") == "blush" else 110))
        p.drawEllipse(QPointF(hx + 3, hy + 4), 3.6 + 1.6 * fat, 2.4 + 1.2 * fat)   # пухлые щёчки

    # шея (рисуем до глаза — бабочка и шарф под мордочкой)
    _pet_draw_neck(p, look.get("neck", "none"), hx, hy, t)

    # глаз
    ex, ey = hx + 6.5, hy - 2.5
    p.setPen(QPen(dark, 1.6, Qt.SolidLine, Qt.RoundCap))
    if st in ("sleep", "yawn") or blink > 0:
        p.drawLine(QPointF(ex - 2.5, ey + 0.5), QPointF(ex + 2.5, ey + 0.5))
    elif st in ("pet", "eat", "present", "boop", "wave", "stretch"):
        arc = QPainterPath()
        arc.moveTo(ex - 2.8, ey + 1.2)
        arc.quadTo(ex, ey - 2.6, ex + 2.8, ey + 1.2)
        p.setBrush(Qt.NoBrush)
        p.drawPath(arc)
    elif st == "dizzy":
        p.drawLine(QPointF(ex - 2.4, ey - 2.4), QPointF(ex + 2.4, ey + 2.4))
        p.drawLine(QPointF(ex - 2.4, ey + 2.4), QPointF(ex + 2.4, ey - 2.4))
    else:
        p.setPen(Qt.NoPen)
        p.setBrush(dark)
        r = 3.0 if st in ("drag", "fall") else 2.5
        p.drawEllipse(QPointF(ex, ey), r * 0.9, r)
        p.setBrush(RawQColor(255, 255, 255))
        p.drawEllipse(QPointF(ex + 0.8, ey - 1.0), 0.9, 0.9)

    if rel < -20 and st not in ("sleep", "dizzy", "pet", "eat"):
        p.setPen(QPen(dark, 1.8, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(ex - 3.5, ey - 6.5), QPointF(ex + 2.5, ey - 4.2))
        if rel < -60:
            p.setPen(QPen(RawQColor(239, 68, 68, 170), 1.4))
            p.drawLine(QPointF(hx - 4, hy - 9), QPointF(hx - 1, hy - 6))
    # усы
    p.setPen(QPen(RawQColor(75, 85, 99, 200), 0.9))
    wv = math.sin(t * 7) * 1.2 if st in ("eat", "nibble") else 0.0
    for dy, dy2 in ((0.5, -3), (2.0, 1.5), (3.5, 6)):
        p.drawLine(QPointF(hx + 15, hy + dy), QPointF(hx + 27, hy + dy2 + wv))
    # рот: грызёт / зевает
    if st in ("nibble", "eat"):
        open_ = abs(math.sin(t * 18)) * 2.2
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(127, 29, 29))
        p.drawEllipse(QPointF(hx + 14, hy + 6), 2.6, 0.8 + open_)
    elif st == "yawn":
        open_ = math.sin(min(1.0, state_t / 1.6) * math.pi) * 3.2
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(127, 29, 29))
        p.drawEllipse(QPointF(hx + 13, hy + 6), 3.0, 0.6 + open_)

    _pet_draw_face(p, look.get("face", "none"), hx, hy, ex, ey)
    hat = look.get("hat", "none")
    _pet_draw_hat(p, hat, hx, hy, t)
    p.restore()


def _pet_draw_hat(p, hat, hx, hy, t):
    if hat in (None, "none"):
        return
    p.save()
    if hat == "santa":
        tip = QPointF(hx - 15 + math.sin(t * 2) * 1.2, hy - 29)
        path = QPainterPath()
        path.moveTo(hx - 11, hy - 8)
        path.quadTo(hx - 4, hy - 27, tip.x(), tip.y())
        path.quadTo(hx + 6, hy - 22, hx + 11, hy - 9)
        path.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(220, 38, 38))
        p.drawPath(path)
        p.setBrush(RawQColor(248, 250, 252))
        p.drawRoundedRect(QRectF(hx - 13, hy - 12, 26, 6), 3, 3)
        p.drawEllipse(tip, 3.6, 3.6)
    elif hat == "ushanka":
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(120, 82, 52))
        p.drawEllipse(QPointF(hx, hy - 10), 12, 8.5)
        p.drawEllipse(QPointF(hx - 9, hy + 0), 4.5, 7.5)
        p.setBrush(RawQColor(206, 176, 136))
        p.drawRoundedRect(QRectF(hx - 13.5, hy - 8, 27, 5.5), 2.5, 2.5)
        p.setBrush(RawQColor(220, 38, 38))
        p.drawEllipse(QPointF(hx + 1, hy - 5.3), 1.6, 1.6)
    elif hat == "beanie":
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(59, 130, 246))
        p.drawChord(QRectF(hx - 11.5, hy - 20, 23, 22), 0, 180 * 16)
        p.setBrush(RawQColor(37, 99, 235))
        p.drawRoundedRect(QRectF(hx - 12.5, hy - 11, 25, 5), 2.5, 2.5)
        p.setBrush(RawQColor(248, 250, 252))
        p.drawEllipse(QPointF(hx, hy - 20), 3.6, 3.6)
    elif hat == "cap":
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(239, 68, 68))
        p.drawChord(QRectF(hx - 11, hy - 18, 22, 18), 0, 180 * 16)
        p.setBrush(RawQColor(185, 28, 28))
        p.drawEllipse(QPointF(hx + 12, hy - 9), 8.5, 2.3)
        p.setBrush(RawQColor(255, 255, 255))
        p.drawEllipse(QPointF(hx, hy - 17.5), 1.4, 1.4)
    elif hat == "bow":
        c = QPointF(hx - 5, hy - 15)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(236, 72, 153))
        for sx in (-1, 1):
            tri = QPainterPath()
            tri.moveTo(c); tri.lineTo(c.x() + 7 * sx, c.y() - 5); tri.lineTo(c.x() + 7 * sx, c.y() + 5)
            tri.closeSubpath()
            p.drawPath(tri)
        p.setBrush(RawQColor(190, 24, 93))
        p.drawEllipse(c, 2.2, 2.2)
    elif hat == "helmet":
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(250, 204, 21))
        p.drawChord(QRectF(hx - 12, hy - 21, 24, 24), 0, 180 * 16)
        p.setBrush(RawQColor(234, 179, 8))
        p.drawRoundedRect(QRectF(hx - 14, hy - 11, 30, 3.5), 1.5, 1.5)
        p.setPen(QPen(RawQColor(202, 138, 4), 1.6))
        p.drawLine(QPointF(hx, hy - 21), QPointF(hx, hy - 11))
    elif hat == "headphones":
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(RawQColor(30, 41, 59), 3.0, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(hx - 12, hy - 22, 24, 24), 20 * 16, 140 * 16)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(30, 41, 59))
        p.drawRoundedRect(QRectF(hx - 8, hy - 6, 7, 10), 3, 3)
        p.setBrush(RawQColor(239, 68, 68))
        p.drawEllipse(QPointF(hx - 4.5, hy - 1), 1.6, 1.6)
    elif hat == "party":
        p.setPen(Qt.NoPen)
        tri = QPainterPath()
        tri.moveTo(hx - 8, hy - 9); tri.lineTo(hx + 8, hy - 10); tri.lineTo(hx - 2, hy - 31)
        tri.closeSubpath()
        p.setBrush(RawQColor(168, 85, 247))
        p.drawPath(tri)
        p.setPen(QPen(RawQColor(250, 204, 21), 1.6))
        p.drawLine(QPointF(hx - 6, hy - 14), QPointF(hx + 5, hy - 15))
        p.drawLine(QPointF(hx - 4, hy - 21), QPointF(hx + 2, hy - 22))
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(250, 204, 21))
        p.drawEllipse(QPointF(hx - 2, hy - 32), 3, 3)
    elif hat == "crown":
        poly = QPainterPath()
        pts = [(hx - 10, hy - 9), (hx - 10, hy - 20), (hx - 5, hy - 14), (hx, hy - 23),
               (hx + 5, hy - 14), (hx + 10, hy - 20), (hx + 10, hy - 9)]
        poly.moveTo(*pts[0])
        for x_, y_ in pts[1:]:
            poly.lineTo(x_, y_)
        poly.closeSubpath()
        p.setPen(QPen(RawQColor(202, 138, 4), 1.0))
        p.setBrush(RawQColor(250, 204, 21))
        p.drawPath(poly)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(220, 38, 38))
        p.drawEllipse(QPointF(hx, hy - 12.5), 1.8, 1.8)
        p.setBrush(RawQColor(59, 130, 246))
        p.drawEllipse(QPointF(hx - 6, hy - 12), 1.4, 1.4)
        p.drawEllipse(QPointF(hx + 6, hy - 12), 1.4, 1.4)
    elif hat == "tophat":
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(24, 24, 32))
        p.drawEllipse(QPointF(hx, hy - 10), 14, 3.2)
        p.drawRoundedRect(QRectF(hx - 8, hy - 30, 16, 20), 2, 2)
        p.setBrush(RawQColor(185, 28, 28))
        p.drawRect(QRectF(hx - 8, hy - 15, 16, 3.2))
    elif hat == "cowboy":
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(146, 98, 56))
        brim = QPainterPath()
        brim.moveTo(hx - 18, hy - 13)
        brim.quadTo(hx, hy - 4, hx + 18, hy - 13)
        brim.quadTo(hx, hy - 8, hx - 18, hy - 13)
        p.drawPath(brim)
        p.drawRoundedRect(QRectF(hx - 8, hy - 23, 16, 14), 5, 5)
        p.setBrush(RawQColor(92, 60, 32))
        p.drawRect(QRectF(hx - 8, hy - 13, 16, 2.6))
    elif hat == "wizard":
        p.setPen(Qt.NoPen)
        tri = QPainterPath()
        tri.moveTo(hx - 12, hy - 9); tri.lineTo(hx + 12, hy - 10)
        tri.quadTo(hx + 2, hy - 22, hx - 8 + math.sin(t * 2) * 1.5, hy - 36)
        tri.closeSubpath()
        p.setBrush(RawQColor(67, 56, 202))
        p.drawPath(tri)
        p.setBrush(RawQColor(55, 48, 163))
        p.drawEllipse(QPointF(hx, hy - 9.5), 15, 3)
        p.setBrush(RawQColor(250, 204, 21))
        for sx, sy in ((-2, -18), (3, -25), (-5, -27)):
            p.drawEllipse(QPointF(hx + sx, hy + sy), 1.3, 1.3)
    p.restore()


def _pet_draw_neck(p, neck, hx, hy, t):
    if neck in (None, "none"):
        return
    p.save()
    nx, ny = hx - 5, hy + 8.5
    if neck == "scarf":
        p.setPen(QPen(RawQColor(220, 38, 38), 4.5, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        path.moveTo(nx - 7, ny - 2); path.quadTo(nx, ny + 3, nx + 9, ny - 1)
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(185, 28, 28))
        sw = math.sin(t * 3) * 1.5
        p.drawRoundedRect(QRectF(nx - 6 + sw, ny, 5, 10), 2, 2)
        p.setBrush(RawQColor(248, 250, 252))
        p.drawRect(QRectF(nx - 6 + sw, ny + 6, 5, 1.4))
    elif neck == "bowtie":
        c = QPointF(nx + 3, ny + 1)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(30, 41, 59))
        for sx in (-1, 1):
            tri = QPainterPath()
            tri.moveTo(c); tri.lineTo(c.x() + 5 * sx, c.y() - 3.5); tri.lineTo(c.x() + 5 * sx, c.y() + 3.5)
            tri.closeSubpath()
            p.drawPath(tri)
        p.setBrush(RawQColor(71, 85, 105))
        p.drawEllipse(c, 1.5, 1.5)
    elif neck in ("bell", "badge", "tie", "medal"):
        col = {"bell": (220, 38, 38), "badge": (37, 99, 235), "tie": (30, 41, 59), "medal": (37, 99, 235)}[neck]
        p.setPen(QPen(RawQColor(*col), 2.0, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        path.moveTo(nx - 6, ny - 2); path.quadTo(nx + 1, ny + 2.5, nx + 9, ny - 1)
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        if neck == "bell":
            p.setBrush(RawQColor(250, 204, 21))
            p.drawEllipse(QPointF(nx + 2, ny + 3.5), 2.8, 2.8)
            p.setBrush(RawQColor(120, 80, 0))
            p.drawEllipse(QPointF(nx + 2, ny + 4.8), 0.8, 0.8)
        elif neck == "badge":
            p.setBrush(RawQColor(248, 250, 252))
            p.drawRoundedRect(QRectF(nx - 1, ny + 2, 8, 10), 1.5, 1.5)
            p.setBrush(RawQColor(37, 99, 235))
            p.drawRect(QRectF(nx - 1, ny + 2, 8, 2.6))
            p.setBrush(RawQColor(148, 163, 184))
            p.drawRect(QRectF(nx + 0.5, ny + 6.5, 5, 1))
            p.drawRect(QRectF(nx + 0.5, ny + 8.5, 3.5, 1))
        elif neck == "tie":
            tie = QPainterPath()
            tie.moveTo(nx + 1, ny + 1); tie.lineTo(nx + 4, ny + 1); tie.lineTo(nx + 5, ny + 11)
            tie.lineTo(nx + 2.5, ny + 14); tie.lineTo(nx, ny + 11); tie.closeSubpath()
            p.setBrush(RawQColor(220, 38, 38))
            p.drawPath(tie)
        else:
            p.setBrush(RawQColor(250, 204, 21))
            p.drawEllipse(QPointF(nx + 2, ny + 5), 3.6, 3.6)
            p.setBrush(RawQColor(202, 138, 4))
            p.drawEllipse(QPointF(nx + 2, ny + 5), 1.8, 1.8)
    elif neck == "chain":
        p.setPen(QPen(RawQColor(234, 179, 8), 2.2, Qt.DotLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        path = QPainterPath()
        path.moveTo(nx - 6, ny - 2); path.quadTo(nx + 1, ny + 5, nx + 9, ny - 1)
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(250, 204, 21))
        p.drawEllipse(QPointF(nx + 1.5, ny + 4.5), 3.2, 3.2)
    p.restore()


def _pet_draw_face(p, face, hx, hy, ex, ey):
    if face in (None, "none", "blush"):
        return
    p.save()
    if face == "glasses":
        p.setPen(QPen(RawQColor(30, 41, 59), 1.4))
        p.setBrush(RawQColor(186, 230, 253, 60))
        p.drawEllipse(QPointF(ex, ey), 4.4, 4.2)
        p.drawLine(QPointF(ex - 4.4, ey - 0.5), QPointF(hx - 5, hy - 4))
    elif face == "sunglasses":
        p.setPen(QPen(RawQColor(15, 23, 42), 1.4))
        p.setBrush(RawQColor(15, 23, 42))
        p.drawRoundedRect(QRectF(ex - 4.8, ey - 3.2, 9.6, 6.4), 2.5, 2.5)
        p.drawLine(QPointF(ex - 4.8, ey - 1), QPointF(hx - 5, hy - 4))
        p.setPen(QPen(RawQColor(255, 255, 255, 170), 1.0))
        p.drawLine(QPointF(ex + 0.5, ey - 1.8), QPointF(ex + 2.8, ey - 1.8))
    elif face == "monocle":
        p.setPen(QPen(RawQColor(202, 138, 4), 1.4))
        p.setBrush(RawQColor(254, 249, 195, 50))
        p.drawEllipse(QPointF(ex, ey), 4.6, 4.6)
        p.setPen(QPen(RawQColor(202, 138, 4), 0.8))
        path = QPainterPath()
        path.moveTo(ex - 2, ey + 4.4); path.quadTo(ex - 6, ey + 12, hx - 6, hy + 10)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    p.restore()


# ═════════════════════════════════════════════════════════════════════
#  СОВА (скин) И НОЧНАЯ СМЕНА
# ═════════════════════════════════════════════════════════════════════
PET_SPECIES = {"mouse": "Мышка 🐭", "owl": "Сова 🦉"}
# сова «ухает» поверх обычных фраз (если не злится)
PET_OWL_EXTRA = {
    "boop":  ["уху!", "ух!", "ху-ху?"],
    "pet":   ["ухх 💕", "ху-ху-ху", "мягкие перышки, да?"],
    "idle":  ["ух-ху", "ухуху 🦉", "я слежу за тобой 👀", "*крутит головой*", "ночь — моё время"],
    "wake":  ["уху? я не сплю!", "я просто моргнула"],
    "drop":  ["у меня вообще-то крылья!", "уху-ху!"],
    "fed":   ["ням! ух 💕", "вкусненько, ух", "ухх, то что надо"],
    "meme":  ["принесла в клюве 🦉"],
    "wall":  ["ух! стекло!"],
}

# мышиный писк сова заменяет на уханье
PET_MOUSE_SQUEAKS = {"пи!": "уху!", "пи-и-и!": "уху-у-у!", "пи-пи!": "ху-ху!", "пик!": "ух!",
                     "мрр… ой, пи-пи 💕": "ухх… ой, ху-ху 💕"}
PET_DAYS_SHORT = ["пн", "вт", "ср", "чт", "пт", "сб", "вс"]

# ночная смена: 20:00–08:00 по Москве
PET_NIGHT_START, PET_NIGHT_END = 20, 8
_PET_NIGHT = [False]


def pet_default_name(cfg):
    look = (cfg or {}).get("pet_look") or {}
    return "Совушка" if isinstance(look, dict) and look.get("species") == "owl" else "Мышка"


# ── «переводчик» текстов питомца: сова ест червячков, ночная смена — ночь, а не день ──
_PET_SPECIES_NOW = ["mouse"]
# «сыр», а также протяжные «сыыыр», «СЫЫЫР!», «сыррр»
_PET_FOOD_RE = re.compile(r"(?<![А-Яа-яЁё])([сС]+[ыЫ]+[рР]+)(ом|а|у|е|ОМ|А|У|Е)?(?![А-Яа-яЁё])")
_PET_FOOD_FORMS = {"": "червячок", "а": "червячка", "у": "червячку", "ом": "червячком", "е": "червячке"}
_PET_MOUSE_RE = re.compile(r"(?<![А-Яа-яЁё])(мышк|Мышк|МЫШК)(ами|ах|ам|ой|ою|ек|а|и|е|у|"
                           r"АМИ|АХ|АМ|ОЙ|ЕК|А|И|Е|У)(?![А-Яа-яЁё])")
_PET_OWL_FORMS = {"а": "сова", "и": "совы", "е": "сове", "у": "сову", "ой": "совой", "ою": "совою",
                  "ек": "сов", "ам": "совам", "ами": "совами", "ах": "совах"}


def _pet_food_sub(m):
    """сыр → червячок; протяжное «сыыыр» → «червячооок» (тянем так же сильно)."""
    word = _PET_FOOD_FORMS[(m.group(2) or "").lower()]
    extra = len(m.group(1)) - 3
    if extra > 0:
        i = word.rfind("о") if not m.group(2) else word.rfind("а" if word.endswith("а") else word[-1])
        word = word[:i] + word[i] * (extra + 1) + word[i + 1:]
    return _pet_case(m.group(1) + (m.group(2) or ""), word)


def _pet_case(src, word):
    """Регистр как у исходного слова: сыр/Сыр/СЫР."""
    if src.isupper() and len(src) > 1:
        return word.upper()
    if src[:1].isupper():
        return word[:1].upper() + word[1:]
    return word
PET_NIGHT_SWAP = [            # целые обороты — до общих замен
    ("Сегодня был чудесный день", "Это была чудесная ночь"),
    ("день прошёл неплохо", "ночь прошла неплохо"),
    ("День как день", "Ночь как ночь"),
    ("обычный день", "обычная ночь"),
    ("это был худший день", "это была худшая ночь"),
    ("день был х**вый", "ночь была х**вая"),
    ("а не день", "а не ночь"),
    ("лучший день", "лучшая ночь"),
    ("доброе утро! ☀", "доброй ночи! 🌙"),
    ("хорошего дня! ☀", "спокойной смены! 🌙"),
    ("ты сегодня рано! ☀", "ты сегодня пораньше! 🌙"),
    ("Работы я сегодня не видела", "Работы за эту ночь я не видела"),
    ("Каждый день новое", "Каждую ночь новое"),
    ("Каждый день пишет", "Каждую смену пишет"),
    ("одно про заботу, одно про работу", "одно про заботу, одно про работу"),
]
PET_NIGHT_RE = [(re.compile(a), b) for a, b in (
    (r"на сегодня", "на эту ночь"),
    (r"ЗАДАНИЕ ДНЯ", "ЗАДАНИЕ НА НОЧЬ"), (r"Задание дня", "Задание на ночь"), (r"задание дня", "задание на ночь"),
    (r"Заданий дня", "Заданий на ночь"), (r"заданий дня", "заданий на ночь"), (r"задания дня", "задания на ночь"),
    (r"(?<![А-Яа-яЁё])Сегодня(?![А-Яа-яЁё])", "Этой ночью"), (r"(?<![А-Яа-яЁё])сегодня(?![А-Яа-яЁё])", "этой ночью"),
    (r"(?<![А-Яа-яЁё])Завтра(?![А-Яа-яЁё])", "Следующей ночью"), (r"(?<![А-Яа-яЁё])завтра(?![А-Яа-яЁё])", "следующей ночью"),
    (r"📔 День", "📔 Ночь"),
)]


def pet_txt(s, night=None, species=None):
    """Текст для показа: у совы сыр → червячок 🐛, у ночной смены «сегодня» → «этой ночью» и т.п."""
    if not s or not isinstance(s, str):
        return s
    sp = species or _PET_SPECIES_NOW[0]
    nt = _PET_NIGHT[0] if night is None else night
    if nt:
        for a, b in PET_NIGHT_SWAP:
            if a in s:
                s = s.replace(a, b)
        for rx, b in PET_NIGHT_RE:
            s = rx.sub(b, s)
    if sp == "owl":
        s = _PET_FOOD_RE.sub(_pet_food_sub, s)
        s = s.replace("🧀", "🐛")
        # «мышка» → «сова» (женский род — глаголы менять не надо); у коллег могут быть мышки
        s = s.replace("Мышки коллег", "Питомцы коллег").replace("МЫШКИ КОЛЛЕГ", "ПИТОМЦЫ КОЛЛЕГ")
        s = s.replace("мышки коллег", "питомцы коллег").replace("мышек коллег", "питомцев коллег")
        s = s.replace("мышкой коллег", "питомцем коллег").replace("мышке коллег", "питомцу коллег")
        s = _PET_MOUSE_RE.sub(lambda m: _pet_case(m.group(0), _PET_OWL_FORMS.get(m.group(2).lower(), m.group(0))), s)
        s = s.replace("🐭", "🦉")
    return s


def pet_retext(root):
    """Переписать подписи внутри виджета через pet_txt (помнит исходный текст)."""
    if root is None:
        return
    for w in [root] + root.findChildren(QWidget):
        try:
            if not isinstance(w, (QLabel, QPushButton, QCheckBox)) or w.property("_ptSkip"):
                continue
            cur = w.text()
            if not cur:
                continue
            if w.property("_ptLast") != cur:
                w.setProperty("_ptOrig", cur)          # текст поменяли в коде — он и есть исходный
            new = pet_txt(w.property("_ptOrig"))
            if new != cur:
                w.setText(new)
            w.setProperty("_ptLast", new)
        except RuntimeError:
            continue


def pet_msk_now():
    return datetime.utcnow() + timedelta(hours=3)


def pet_now():
    """Время для характера и дневника: у ночной смены — московское, иначе — местное."""
    return pet_msk_now() if _PET_NIGHT[0] else datetime.now()


PET_NIGHT_PHRASES = {
    "nstart": ["ночная смена, поехали 🦉", "кофе готов? ☕", "ночь только начинается", "доброй ночи! магазины засыпают"],
    "ndeep":  ["тихо как… магазины спят", "ночь — время сов 🦉", "самое время разобрать логи", "ночью всё ломается тише"],
    "nbull":  ["час быка… держись", "глаза слипаются…", "ещё чуть-чуть до утра", "сделай чай, а? ☕"],
    "ndawn":  ["скоро утро ☀", "смена почти всё", "уже светает?", "передай дневным: всё под контролем"],
    "nday":   ["днём надо спать!", "ты чего не спишь?", "совы днём спят 😴", "смена в 20:00, иди отдохни"],
}
PET_NIGHT_BYE = ["смена всё! спать 😴", "доброе утро и спокойной ночи 🦉", "утро! передаём дела дневным 👋",
                 "всё, рюкзачок собран — спать!"]


def _pet_draw_owl_face_acc(p, face, eyes):
    if face in (None, "none", "blush"):
        return
    (lx, ly, lr), (rx, ry, rr) = eyes
    p.save()
    if face == "glasses":
        p.setPen(QPen(RawQColor(30, 41, 59), 1.5))
        p.setBrush(RawQColor(186, 230, 253, 50))
        p.drawEllipse(QPointF(lx, ly), lr + 2.2, lr + 2.2)
        p.drawEllipse(QPointF(rx, ry), rr + 2.2, rr + 2.2)
        p.drawLine(QPointF(lx + lr + 2.2, ly), QPointF(rx - rr - 2.2, ry))
    elif face == "sunglasses":
        p.setPen(QPen(RawQColor(15, 23, 42), 1.5))
        p.setBrush(RawQColor(15, 23, 42))
        p.drawRoundedRect(QRectF(lx - lr - 2, ly - lr, 2 * lr + 4, 2 * lr), 3, 3)
        p.drawRoundedRect(QRectF(rx - rr - 2, ry - rr, 2 * rr + 4, 2 * rr), 3, 3)
        p.drawLine(QPointF(lx + lr + 2, ly - 1), QPointF(rx - rr - 2, ry - 1))
        p.setPen(QPen(RawQColor(255, 255, 255, 170), 1.0))
        p.drawLine(QPointF(rx - 1, ry - rr + 1.5), QPointF(rx + 2.5, ry - rr + 1.5))
    elif face == "monocle":
        p.setPen(QPen(RawQColor(202, 138, 4), 1.5))
        p.setBrush(RawQColor(254, 249, 195, 40))
        p.drawEllipse(QPointF(rx, ry), rr + 2.6, rr + 2.6)
        p.setPen(QPen(RawQColor(202, 138, 4), 0.8))
        path = QPainterPath()
        path.moveTo(rx, ry + rr + 2.6); path.quadTo(rx + 4, ry + 12, rx - 2, ry + 18)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    p.restore()


def pet_draw_owl(p, st, t, look, vy=0.0, state_t=1.0, holding=False, happy=0.0,
                 blink=0.0, rel=40.0, backpack=False):
    """Сова: тот же набор состояний, что у мышки. Точка (0,0) — лапки, смотрит вправо."""
    _n, c_fur, c_fd, c_bel, _u = PET_FURS.get(look.get("fur"), PET_FURS["brown"])
    fur, fur_d, belly = RawQColor(*c_fur), RawQColor(*c_fd), RawQColor(*c_bel)
    orange, orange_d = RawQColor(245, 158, 11), RawQColor(180, 100, 10)
    dark = RawQColor(17, 24, 39)
    size = PET_SIZES.get(look.get("size"), PET_SIZES["m"])[1]
    fat = max(0.0, min(1.0, float(look.get("fat", 0) or 0)))
    moving = st in ("walk", "run", "stroll")
    sp = 13 if st == "run" else (6 if st == "stroll" else 9)
    waddle = math.sin(t * sp) * (7 if st == "run" else 5) if moving else 0.0
    bob = abs(math.sin(t * sp)) * 1.6 if moving else 0.0
    breathe = math.sin(t * 2.2) * 0.7 if not moving else 0.0
    squash = 1.0
    if st == "sleep":
        squash = 0.86
    elif st in ("fall", "jump"):
        squash = 1.06 if vy < 0 else 0.97
    elif st == "boop":
        squash = 0.9 + 0.1 * min(1.0, state_t / 0.3)
    flap = st in ("drag", "fall", "jump")
    spread = st == "stretch"

    p.save()
    p.scale(size, size)
    p.translate(0, -bob)
    # лапки
    if st not in ("drag", "sleep", "hide"):
        k = math.sin(t * sp) * 3 if moving else 0.0
        p.setPen(Qt.NoPen)
        p.setBrush(orange)
        for fx_ in (-5 + k, 6 - k):
            p.drawEllipse(QPointF(fx_, -1.4), 4.4, 2.2)
            p.setBrush(orange_d)
            p.drawEllipse(QPointF(fx_ + 3, -0.8), 1.3, 1.0)
            p.setBrush(orange)
    elif st == "drag":
        p.setPen(Qt.NoPen); p.setBrush(orange)
        for fx_ in (-5, 6):
            p.drawEllipse(QPointF(fx_, 3 + math.sin(t * 12 + fx_) * 1.5), 3.4, 2.4)
    p.save()
    p.rotate(waddle)
    # хвост-веер
    p.setPen(Qt.NoPen)
    p.setBrush(fur_d)
    tail = QPainterPath()
    tail.moveTo(-10 - 7 * fat, -9); tail.lineTo(-21 - 7 * fat, -4 + math.sin(t * 2) * 1.5)
    tail.lineTo(-19 - 7 * fat, 0); tail.lineTo(-8 - 7 * fat, -4)
    tail.closeSubpath()
    p.drawPath(tail)
    # тело
    p.save()
    p.scale(1.0, squash)
    p.setBrush(fur)
    p.drawEllipse(QPointF(0, -21 - breathe), 16.5 + 9 * fat, 20 + breathe + 1.5 * fat)
    p.setBrush(belly)
    p.drawEllipse(QPointF(3, -16 - breathe * 0.5), 10.5 + 7 * fat, 12.5 + 2 * fat)
    # пёрышки на груди
    p.setPen(QPen(RawQColor(c_fd[0], c_fd[1], c_fd[2], 120), 1.1, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    for row, yy in enumerate((-22, -17, -12)):
        for xx in ((-2, 4, 10) if row != 1 else (1, 7)):
            p.drawArc(QRectF(xx - 2.4, yy - 1.6, 4.8, 3.2), 200 * 16, 140 * 16)
    p.restore()
    if backpack:
        p.setPen(QPen(RawQColor(30, 64, 175), 1.2))
        p.setBrush(RawQColor(59, 130, 246))
        p.drawRoundedRect(QRectF(-24, -34 * squash, 14, 17), 4, 4)
        p.setPen(QPen(RawQColor(30, 64, 175), 2))
        p.drawLine(QPointF(-11, -32 * squash), QPointF(-1, -24 * squash))
    # крылья
    wy = -25 * squash
    p.setPen(Qt.NoPen)
    if flap or spread:
        ang = 70 if spread else 35 + math.sin(t * 18) * 35
        for sx in (-1, 1):
            p.save()
            p.translate(sx * (12 + 8 * fat), wy)
            p.rotate(-sx * ang)
            p.setBrush(fur_d)
            p.drawEllipse(QPointF(sx * 2, 9), 6.5, 14)
            p.setBrush(RawQColor(c_bel[0], c_bel[1], c_bel[2], 120))
            for f in range(3):
                p.drawEllipse(QPointF(sx * 2, 14 + f * 3.2), 4.2, 1.6)
            p.restore()
    else:
        p.setBrush(fur_d)
        p.save(); p.translate(-10 - 8 * fat, wy + 5); p.rotate(12)
        p.drawEllipse(QPointF(0, 0), 7, 13.5)
        p.restore()
        if st == "wave":
            p.save(); p.translate(11 + 8 * fat, wy - 2); p.rotate(-115 + math.sin(t * 10) * 22)
            p.drawEllipse(QPointF(0, 8), 5, 12)
            p.restore()
        else:
            p.save(); p.translate(12 + 8 * fat, wy + 6); p.rotate(-8)
            p.drawEllipse(QPointF(0, 0), 4.2, 11)
            p.restore()
    # шея (шарф, бабочка…) — на груди, под головой
    neck = look.get("neck", "none")
    if neck not in (None, "none"):
        p.save()
        p.translate(3, -31 * squash)
        p.scale(1.2, 1.2)
        _pet_draw_neck(p, neck, 5, -8.5, t)
        p.restore()
    # голова
    hx, hy = 2.0, -42 * squash - breathe
    tilt = math.sin(t * 0.7) * 6 if st == "idle" else (math.sin(t * 3) * 10 if st == "dizzy" else 0.0)
    p.save()
    p.translate(hx, hy)
    p.rotate(tilt)
    p.setPen(Qt.NoPen)
    p.setBrush(fur_d)
    for sx in (-1, 1):
        tuft = QPainterPath()
        tuft.moveTo(sx * 6, -11); tuft.lineTo(sx * 13, -21); tuft.lineTo(sx * 12, -8)
        tuft.closeSubpath()
        p.drawPath(tuft)
    p.setBrush(fur)
    p.drawEllipse(QPointF(0, 0), 15.5, 14)
    # лицевой диск
    p.setBrush(belly)
    disc = QPainterPath()
    disc.addEllipse(QPointF(-5.2, 1), 7.3, 7.6)
    disc2 = QPainterPath()
    disc2.addEllipse(QPointF(6.8, 1), 7.9, 8.1)
    p.drawPath(disc.united(disc2))
    eyes = ((-5.0, 0.6, 4.0), (6.8, 0.6, 4.6))    # (x, y, радиус) — правый ближе к нам
    wide = st in ("drag", "fall", "jump")
    for ex, ey, er in eyes:
        er2 = er + (0.8 if wide else 0)
        if st in ("sleep", "yawn") or blink > 0:
            p.setPen(QPen(dark, 1.6, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(ex - er, ey - 2, 2 * er, 4), 180 * 16, 180 * 16)
        elif st in ("pet", "eat", "present", "boop", "wave", "stretch"):
            p.setPen(QPen(dark, 1.7, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(ex - er + 0.5, ey - 1.5, 2 * er - 1, 5), 20 * 16, 140 * 16)
        elif st == "dizzy":
            p.setPen(QPen(dark, 1.5, Qt.SolidLine, Qt.RoundCap))
            p.drawLine(QPointF(ex - 2.6, ey - 2.6), QPointF(ex + 2.6, ey + 2.6))
            p.drawLine(QPointF(ex - 2.6, ey + 2.6), QPointF(ex + 2.6, ey - 2.6))
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(RawQColor(251, 191, 36))
            p.drawEllipse(QPointF(ex, ey), er2, er2)
            p.setBrush(dark)
            p.drawEllipse(QPointF(ex + 0.9, ey + 0.2), er2 * 0.55, er2 * 0.6)
            p.setBrush(RawQColor(255, 255, 255))
            p.drawEllipse(QPointF(ex + 1.8, ey - 1.2), 0.9, 0.9)
    if rel < -20 and st not in ("sleep", "dizzy", "pet", "eat"):
        p.setPen(QPen(dark, 1.9, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(-9.5, -5.5), QPointF(-1.5, -3))
        p.drawLine(QPointF(11.5, -6), QPointF(2.5, -3))
    if happy > 0.2 or st in ("pet", "eat", "present", "wave") or look.get("face") == "blush":
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(244, 114, 182, 150 if look.get("face") == "blush" else 100))
        p.drawEllipse(QPointF(-6, 7.5), 3, 1.8)
        p.drawEllipse(QPointF(9, 7.5), 3.2, 1.9)
    # клюв
    p.setPen(Qt.NoPen)
    p.setBrush(orange)
    opn = 0.0
    if st in ("nibble", "eat"):
        opn = abs(math.sin(t * 16)) * 2.2
    elif st == "yawn":
        opn = math.sin(min(1.0, state_t / 1.6) * math.pi) * 3.2
    top = QPainterPath()
    top.moveTo(-0.5, 3.5); top.lineTo(4.5, 3.5); top.lineTo(2.2, 9 - opn * 0.3)
    top.closeSubpath()
    p.drawPath(top)
    if opn > 0.3:
        p.setBrush(RawQColor(127, 29, 29))
        p.drawEllipse(QPointF(2.1, 8.5 + opn * 0.4), 1.6, opn * 0.5)
        p.setBrush(orange_d)
        low = QPainterPath()
        low.moveTo(0.4, 8 + opn); low.lineTo(3.8, 8 + opn); low.lineTo(2.1, 10.5 + opn)
        low.closeSubpath()
        p.drawPath(low)
    _pet_draw_owl_face_acc(p, look.get("face", "none"), eyes)
    hat = look.get("hat", "none")
    if hat == "headphones":                      # у совы голова анфас — чашки по бокам
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(RawQColor(30, 41, 59), 3.2, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(-16, -17, 32, 30), 15 * 16, 150 * 16)
        p.setPen(Qt.NoPen)
        for sx in (-1, 1):
            p.setBrush(RawQColor(30, 41, 59))
            p.drawRoundedRect(QRectF(sx * 16 - 4, -6, 8, 12), 3.5, 3.5)
            p.setBrush(RawQColor(239, 68, 68))
            p.drawEllipse(QPointF(sx * 16, 0), 1.8, 1.8)
    elif hat == "ushanka":
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(120, 82, 52))
        p.drawChord(QRectF(-16, -24, 32, 24), 0, 180 * 16)
        for sx in (-1, 1):
            p.drawEllipse(QPointF(sx * 15.5, -2), 4.5, 8)
        p.setBrush(RawQColor(206, 176, 136))
        p.drawRoundedRect(QRectF(-17, -14, 34, 6), 3, 3)
        p.setBrush(RawQColor(220, 38, 38))
        p.drawEllipse(QPointF(0, -16.5), 2, 2)
    elif hat not in (None, "none"):
        p.save()
        p.translate(0, -12.5)
        p.scale(1.3, 1.3)
        _pet_draw_hat(p, hat, 0, 10, t)
        p.restore()
    p.restore()   # голова
    p.restore()   # покачивание
    p.restore()


# ═════════════════════════════════════════════════════════════════════
#  ЛИСИЧКА (скин): ест ягоды, тявкает, пушистый хвост
# ═════════════════════════════════════════════════════════════════════
PET_SPECIES["fox"] = "Лисичка 🦊"
PET_FOX_EXTRA = {
    "boop":  ["тяв!", "фыр!", "ай, носик!"],
    "pet":   ["мрр… за ушком 💕", "хвостик не трогай… ладно, трогай", "я пушистая, да?"],
    "idle":  ["тяв-тяв", "*распушила хвост*", "я хитрая, но добрая 🦊", "*прислушивается*", "ягодок бы…"],
    "wake":  ["тяв? я не сплю!", "я просто свернулась клубочком"],
    "drop":  ["я на все четыре лапы!", "фыр-р!"],
    "fed":   ["ням! ягодки 💕", "кисло-сладко, то что надо", "фыр, вкусно!"],
    "meme":  ["принесла в зубах 🦊"],
    "wall":  ["тяв! стекло!"],
}
PET_FOX_SQUEAKS = {"пи!": "тяв!", "пи-и-и!": "тя-я-яв!", "пи-пи!": "тяв-тяв!", "пик!": "фыр!",
                   "мрр… ой, пи-пи 💕": "мрр… ой, тяв-тяв 💕"}
PET_SPECIES_EXTRA = {"owl": PET_OWL_EXTRA, "fox": PET_FOX_EXTRA}
PET_SPECIES_SQUEAKS = {"owl": PET_MOUSE_SQUEAKS, "fox": PET_FOX_SQUEAKS}
PET_SPECIES_FUR = {"owl": "brown", "fox": "ginger"}      # окрас по умолчанию при выборе вида

# сыр → ягодка: «ягодка» женского рода, поэтому сначала целые обороты (мой сыр → моя ягодка,
# винительный: «отнесу сыр» → «отнесу ягодку»), потом падежи по окончанию
PET_FOX_SWAP = [
    ("мой сыр", "моя ягодка"), ("Мой сыр", "Моя ягодка"), ("сыр мой", "ягодка моя"),
    ("Сыр наш", "Ягодка наша"), ("сыр наш", "ягодка наша"), ("был сыр", "была ягодка"),
    ("этот сыр", "эту ягодку"), ("отнесу сыр", "отнесу ягодку"), ("Отнести сыр", "Отнести ягодку"),
    ("отнести сыр", "отнести ягодку"), ("вам сыр", "вам ягодку"), ("чую сыр", "чую ягодку"),
    ("сыр заберу", "ягодку заберу"), ("снова сыр", "снова ягодку"), ("мем, сыр или", "мем, ягодку или"),
    ("погладить, сыр,", "погладить, ягодки,"), ("Сапёр-сыр", "Сапёр-ягодка"),
]
_PET_FOX_FOOD = {"": "ягодка", "а": "ягодки", "у": "ягодке", "ом": "ягодкой", "е": "ягодке"}


def _pet_fox_food_sub(m):
    word = _PET_FOX_FOOD[(m.group(2) or "").lower()]
    extra = len(m.group(1)) - 3                       # «сыыыр» → «ягооодка»
    if extra > 0:
        word = word[:2] + "о" * (extra + 1) + word[3:]
    return _pet_case(m.group(1) + (m.group(2) or ""), word)


_pet_txt_base = pet_txt


def pet_txt(s, night=None, species=None):
    """Как раньше, плюс лисичка: сыр → ягодка 🍓, мышка → лисичка 🦊, писк → тявканье."""
    sp = species or _PET_SPECIES_NOW[0]
    if sp != "fox" or not s or not isinstance(s, str):
        return _pet_txt_base(s, night=night, species=species)
    s = _pet_txt_base(s, night=night, species="mouse")        # ночная смена — как у всех
    for a, b in PET_FOX_SWAP:
        if a in s:
            s = s.replace(a, b)
    s = _PET_FOOD_RE.sub(_pet_fox_food_sub, s)
    s = s.replace("🧀", "🍓")
    s = s.replace("Мышки коллег", "Питомцы коллег").replace("МЫШКИ КОЛЛЕГ", "ПИТОМЦЫ КОЛЛЕГ")
    s = s.replace("мышки коллег", "питомцы коллег").replace("мышек коллег", "питомцев коллег")
    s = s.replace("мышкой коллег", "питомцем коллег").replace("мышке коллег", "питомцу коллег")
    s = _PET_MOUSE_RE.sub(lambda m: _pet_case(m.group(0), "лисичк" + m.group(2).lower()), s)
    s = s.replace("🐭", "🦊")
    return s


_pet_default_name_base = pet_default_name


def pet_default_name(cfg):
    look = (cfg or {}).get("pet_look") or {}
    if isinstance(look, dict) and look.get("species") == "fox":
        return "Лисичка"
    return _pet_default_name_base(cfg)


def pet_draw_fox(p, st, t, look, vy=0.0, state_t=1.0, holding=False, happy=0.0,
                 blink=0.0, rel=40.0, backpack=False):
    """Лисичка в профиль: (0,0) — лапки, смотрит вправо. Состояния — как у мышки."""
    _n, c_fur, c_fd, c_bel, _u = PET_FURS.get(look.get("fur"), PET_FURS["ginger"])
    fur, fur_d = RawQColor(*c_fur), RawQColor(*c_fd)
    white = RawQColor(*[min(255, int(v * 0.35 + 255 * 0.65)) for v in c_bel])
    sock = RawQColor(max(0, c_fd[0] - 90), max(0, c_fd[1] - 90), max(0, c_fd[2] - 90))   # тёмные «чулочки»
    dark = RawQColor(17, 24, 39)
    size = PET_SIZES.get(look.get("size"), PET_SIZES["m"])[1]
    fat = max(0.0, min(1.0, float(look.get("fat", 0) or 0)))
    moving = st in ("walk", "run", "stroll")
    sp = 14 if st == "run" else (6 if st == "stroll" else 9)
    bob = abs(math.sin(t * sp)) * (2.0 if st == "run" else 1.2) if moving else 0.0
    breathe = math.sin(t * 2.2) * 0.6 if not moving else 0.0
    squash = 1.0
    if st == "sleep":
        squash = 0.8
    elif st in ("fall", "jump"):
        squash = 1.08 if vy < 0 else 0.96
    elif st == "boop":
        squash = 0.9 + 0.1 * min(1.0, state_t / 0.3)
    elif st == "stretch":
        squash = 1.0 + 0.1 * math.sin(min(1.0, state_t / 1.2) * math.pi)

    p.save()
    p.scale(size, size)
    p.translate(0, -bob)
    bw, bh = 17 + 8 * fat, 9 + 10 * fat              # тело: у пухленькой — шире и выше
    by = -9 - bh * 0.95                               # центр тела (ноги ниже)

    # хвост — большой и пушистый, с белым кончиком
    wag = math.sin(t * (6 if st in ("pet", "present", "eat", "wave") else 2.2))
    if holding:
        wag *= 0.15
    def draw_tail():
        tail = QPainterPath()
        tail.moveTo(0, -4)
        tail.cubicTo(-10, -13, -23, -13, -30, -4)
        tail.cubicTo(-34, 2, -29, 9, -21, 7.5)
        tail.cubicTo(-13, 6.5, -6, 6, 0, 5)
        tail.closeSubpath()
        p.setPen(QPen(RawQColor(c_fd[0], c_fd[1], c_fd[2], 150), 1.0))
        p.setBrush(fur)
        p.drawPath(tail)
        p.setPen(Qt.NoPen)
        tip = QPainterPath()
        tip.addEllipse(QPointF(-27, 0), 7.5, 6.8)
        p.setBrush(white)
        p.drawPath(tip.intersected(tail))
    if st != "sleep":
        p.save()
        p.translate(-bw + 3, by - 2)
        p.rotate(-18 + wag * 9)
        draw_tail()
        p.restore()

    # лапки (тонкие, тёмные)
    p.setPen(Qt.NoPen)
    leg_top = by + bh * 0.45
    if st == "drag":
        for i, fx_ in enumerate((-10, -5, 7, 12)):
            yy = 2 + math.sin(t * 12 + i) * 2
            p.setBrush(sock)
            p.drawRoundedRect(QRectF(fx_ - 1.6, leg_top, 3.2, yy - leg_top), 1.6, 1.6)
    elif st not in ("sleep", "hide"):
        k = math.sin(t * sp) * (3.5 if moving else 0) * (1 - 0.4 * fat)
        legs = ((-11 - 4 * fat + k, fur_d), (9 + 4 * fat - k, fur_d), (-7 - 4 * fat - k, sock), (13 + 4 * fat + k, sock))
        for fx_, col in legs:
            p.setBrush(col)
            p.drawRoundedRect(QRectF(fx_ - 1.7, leg_top, 3.4, -leg_top - 0.5), 1.7, 1.7)
            p.setBrush(sock)
            p.drawEllipse(QPointF(fx_ + 0.8, -1.2), 2.6, 1.6)

    # тело и белая грудка
    p.save()
    p.scale(1.0, squash)
    p.setBrush(fur)
    p.drawEllipse(QPointF(-2, by - breathe), bw, bh + breathe)
    chest = QPainterPath()
    chest.addEllipse(QPointF(bw * 0.62, by - bh * 0.05 - breathe * 0.5), 6.5 + 4 * fat, bh * 0.8)
    body = QPainterPath()
    body.addEllipse(QPointF(-2, by - breathe), bw, bh + breathe)
    p.setBrush(white)
    p.drawPath(chest.intersected(body))
    p.restore()
    if st == "sleep":                                  # спит клубочком: хвост укрывает лапки
        p.save()
        p.translate(-bw * 0.55, by + bh * 0.95)
        p.scale(-1.05, 0.62)
        p.rotate(-6 + wag * 2)
        draw_tail()
        p.restore()

    if backpack:
        p.setPen(QPen(RawQColor(30, 64, 175), 1.2))
        p.setBrush(RawQColor(59, 130, 246))
        p.drawRoundedRect(QRectF(-14, (by - bh - 10) * squash, 14, 15), 4, 4)
        p.setPen(QPen(RawQColor(30, 64, 175), 2))
        p.drawLine(QPointF(-2, (by - bh - 6) * squash), QPointF(6, (by - 2) * squash))
        p.setPen(Qt.NoPen)

    hx = 15 + 6 * fat
    hy = (by - bh * 0.7) * squash - 8 - breathe
    if st == "sleep":
        hx, hy = 12 + 6 * fat, (by + 2) * squash          # спит клубочком: голова ниже
    # лапка машет
    if st == "wave":
        p.save()
        p.translate(10, by * squash)
        p.rotate(-60 + math.sin(t * 10) * 25)
        p.setBrush(fur_d)
        p.drawRoundedRect(QRectF(-2, -15, 4, 15), 2, 2)
        p.setBrush(sock)
        p.drawEllipse(QPointF(0, -15), 2.8, 2.4)
        p.restore()
    # уши — треугольные, с тёмными кончиками
    ear_tw = math.sin(t * 13) * 1.5 if st in ("pet", "boop") else 0.0
    flat = 5 if (rel < -20 and st not in ("sleep", "pet", "eat")) else 0
    for ox, col, inner in ((-6, fur_d, False), (1, fur, True)):
        ear = QPainterPath()
        ear.moveTo(hx + ox - 5, hy - 5)
        ear.lineTo(hx + ox - 1 - flat, hy - 19 + ear_tw + flat * 0.8)
        ear.lineTo(hx + ox + 5, hy - 6)
        ear.closeSubpath()
        p.setBrush(col)
        p.drawPath(ear)
        tipp = QPainterPath()
        tipp.addEllipse(QPointF(hx + ox - 1 - flat, hy - 18 + ear_tw + flat * 0.8), 2.8, 3.4)
        p.setBrush(sock)
        p.drawPath(tipp.intersected(ear))
        if inner:
            inn = QPainterPath()
            inn.moveTo(hx + ox - 2.2, hy - 6.5)
            inn.lineTo(hx + ox - 1 - flat * 0.8, hy - 13 + ear_tw + flat * 0.6)
            inn.lineTo(hx + ox + 2.2, hy - 7)
            inn.closeSubpath()
            p.setBrush(RawQColor(*c_bel))
            p.drawPath(inn)
    # голова с острой мордочкой
    head = QPainterPath()
    head.addEllipse(QPointF(hx, hy), 10.2, 9.2)
    snout = QPainterPath()
    snout.moveTo(hx + 3, hy - 5.5)
    snout.quadTo(hx + 12, hy - 1, hx + 17, hy + 2)
    snout.quadTo(hx + 12, hy + 7, hx + 1, hy + 7.5)
    snout.closeSubpath()
    hp = head.united(snout)
    p.setBrush(fur)
    p.drawPath(hp)
    cheek = QPainterPath()                               # белые щёки и низ мордочки
    cheek.moveTo(hx - 6, hy + 2)
    cheek.quadTo(hx + 4, hy + 0.5, hx + 17, hy + 2.5)
    cheek.lineTo(hx + 12, hy + 9)
    cheek.lineTo(hx - 6, hy + 9)
    cheek.closeSubpath()
    p.setBrush(white)
    p.drawPath(cheek.intersected(hp))
    p.setBrush(dark)
    p.drawEllipse(QPointF(hx + 16.6, hy + 1.8), 1.9, 1.6)   # носик
    if happy > 0.2 or st in ("pet", "eat", "present", "wave") or look.get("face") == "blush" or fat > 0.5:
        p.setBrush(RawQColor(244, 114, 182, 150 if look.get("face") == "blush" else 105))
        p.drawEllipse(QPointF(hx + 2, hy + 3.6), 3.0 + 1.4 * fat, 2.0 + 1.0 * fat)

    _pet_draw_neck(p, look.get("neck", "none"), hx, hy, t)

    # глаз — миндалевидный
    ex, ey = hx + 5.5, hy - 2.2
    p.setPen(QPen(dark, 1.5, Qt.SolidLine, Qt.RoundCap))
    if st in ("sleep", "yawn") or blink > 0:
        p.drawArc(QRectF(ex - 2.6, ey - 1.5, 5.2, 3), 200 * 16, 140 * 16)
    elif st in ("pet", "eat", "present", "boop", "wave", "stretch"):
        arc = QPainterPath()
        arc.moveTo(ex - 2.6, ey + 1.2)
        arc.quadTo(ex, ey - 2.4, ex + 2.6, ey + 1.2)
        p.setBrush(Qt.NoBrush)
        p.drawPath(arc)
    elif st == "dizzy":
        p.drawLine(QPointF(ex - 2.2, ey - 2.2), QPointF(ex + 2.2, ey + 2.2))
        p.drawLine(QPointF(ex - 2.2, ey + 2.2), QPointF(ex + 2.2, ey - 2.2))
    else:
        p.setPen(Qt.NoPen)
        p.setBrush(dark)
        r = 2.7 if st in ("drag", "fall") else 2.2
        eye = QPainterPath()
        eye.moveTo(ex - r * 1.3, ey + 0.4)
        eye.quadTo(ex, ey - r * 1.2, ex + r * 1.3, ey - 0.4)
        eye.quadTo(ex, ey + r * 1.1, ex - r * 1.3, ey + 0.4)
        p.drawPath(eye)
        p.setBrush(RawQColor(255, 255, 255))
        p.drawEllipse(QPointF(ex + 0.7, ey - 0.6), 0.75, 0.75)
    if rel < -20 and st not in ("sleep", "dizzy", "pet", "eat"):
        p.setPen(QPen(dark, 1.7, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(ex - 3.2, ey - 5.5), QPointF(ex + 2.4, ey - 3.6))
    # усики
    p.setPen(QPen(RawQColor(55, 65, 81, 170), 0.8))
    wv = math.sin(t * 7) * 1.0 if st in ("eat", "nibble") else 0.0
    for dy, dy2 in ((2.4, 0.5), (3.6, 4.5)):
        p.drawLine(QPointF(hx + 14, hy + dy), QPointF(hx + 23, hy + dy2 + wv))
    # рот
    p.setPen(Qt.NoPen)
    if st in ("nibble", "eat"):
        p.setBrush(RawQColor(127, 29, 29))
        p.drawEllipse(QPointF(hx + 12.5, hy + 5.2), 2.4, 0.7 + abs(math.sin(t * 18)) * 2.0)
    elif st == "yawn":
        p.setBrush(RawQColor(127, 29, 29))
        p.drawEllipse(QPointF(hx + 11.5, hy + 5.2), 3.0, 0.6 + math.sin(min(1.0, state_t / 1.6) * math.pi) * 3.0)

    _pet_draw_face(p, look.get("face", "none"), hx, hy, ex, ey)
    _pet_draw_hat(p, look.get("hat", "none"), hx, hy, t)
    p.restore()


_pet_draw_figure_base = pet_draw_figure


def pet_draw_figure(p, st, t, look, vy=0.0, state_t=1.0, holding=False, happy=0.0,
                    blink=0.0, rel=40.0, backpack=False):
    if (look or {}).get("species") == "fox":
        return pet_draw_fox(p, st, t, look, vy=vy, state_t=state_t, holding=holding, happy=happy,
                            blink=blink, rel=rel, backpack=backpack)
    return _pet_draw_figure_base(p, st, t, look, vy=vy, state_t=state_t, holding=holding, happy=happy,
                                 blink=blink, rel=rel, backpack=backpack)


# ═════════════════════════════════════════════════════════════════════
#  ПЧЁЛКА (скин): летает по окну, ест мёд, жужжит мемами
# ═════════════════════════════════════════════════════════════════════
PET_SPECIES["bee"] = "Пчёлка 🐝"
# Свои фразы — в духе мемов про пчёл (без цитат из песен)
PET_BEE_EXTRA = {
    "boop":  ["жжж!", "бзз!", "эй, я при исполнении!", "не жалю, но могу"],
    "pet":   ["щекотно крылышкам 💛", "мур-жжж", "я пушистая, а не толстая"],
    "idle":  ["жжжужжу, значит существую", "кто пчёлок уважает? 🐝", "я не жалю — я мотивирую",
              "мёд сам себя не соберёт", "дедлайн жужжит над ухом", "бзз… перезагрузи роутер",
              "это мой улей — мои правила", "пчела-труженица на связи", "работаем, как пчёлки 🐝",
              "жаль, что пятница не завтра. жжжаль", "тикетов больше, чем пчёл в улье",
              "у меня лапки… и пыльца", "опыляю отбивки", "лечу по делам, не отвлекай",
              "медовый месяц? нет, квартальный отчёт", "ж-ж-ж — это не просто так"],
    "wake":  ["ж-ж… я не сплю, я в режиме экономии!", "уже лечу!"],
    "drop":  ["я вообще-то летаю 🙄", "бзз! отпустили — полетела"],
    "fed":   ["ммм, мёд 🍯", "сладко! жжж 💛", "вот это нектар!"],
    "meme":  ["принесла в лапках 🐝"],
    "wall":  ["бзз! стекло!", "жжж… где выход?"],
}
PET_BEE_SQUEAKS = {"пи!": "жжж!", "пи-и-и!": "жжжжж!", "пи-пи!": "бзз-бзз!", "пик!": "бзз!",
                   "мрр… ой, пи-пи 💕": "мрр… ой, жжж 💕"}
PET_SPECIES_EXTRA["bee"] = PET_BEE_EXTRA
PET_SPECIES_SQUEAKS["bee"] = PET_BEE_SQUEAKS
PET_SPECIES_FUR["bee"] = "ginger"          # рыжий окрас у пчёлки — медово-жёлтый

# сыр → мёд: оба мужского рода, поэтому хватает падежей
_PET_BEE_FOOD = {"": "мёд", "а": "мёда", "у": "мёду", "ом": "мёдом", "е": "мёде"}


def _pet_bee_food_sub(m):
    word = _PET_BEE_FOOD[(m.group(2) or "").lower()]
    extra = len(m.group(1)) - 3                       # «сыыыр» → «мёёёд»
    if extra > 0:
        word = word[:1] + "ё" * (extra + 1) + word[2:]
    return _pet_case(m.group(1) + (m.group(2) or ""), word)


_pet_txt_before_bee = pet_txt


def pet_txt(s, night=None, species=None):
    """Плюс пчёлка: сыр → мёд 🍯, мышка → пчёлка 🐝, писк → жужжание."""
    sp = species or _PET_SPECIES_NOW[0]
    if sp != "bee" or not s or not isinstance(s, str):
        return _pet_txt_before_bee(s, night=night, species=species)
    s = _pet_txt_base(s, night=night, species="mouse")
    s = _PET_FOOD_RE.sub(_pet_bee_food_sub, s)
    s = s.replace("🧀", "🍯")
    s = s.replace("Мышки коллег", "Питомцы коллег").replace("МЫШКИ КОЛЛЕГ", "ПИТОМЦЫ КОЛЛЕГ")
    s = s.replace("мышки коллег", "питомцы коллег").replace("мышек коллег", "питомцев коллег")
    s = s.replace("мышкой коллег", "питомцем коллег").replace("мышке коллег", "питомцу коллег")
    s = _PET_MOUSE_RE.sub(lambda m: _pet_case(m.group(0), "пчёлк" + m.group(2).lower()), s)
    s = s.replace("🐭", "🐝")
    return s


_pet_default_name_before_bee = pet_default_name


def pet_default_name(cfg):
    look = (cfg or {}).get("pet_look") or {}
    if isinstance(look, dict) and look.get("species") == "bee":
        return "Пчёлка"
    return _pet_default_name_before_bee(cfg)


PET_BEE_FLY = ("idle", "walk", "run", "stroll", "wave", "boop", "pet", "talk", "dizzy", "present", "fall", "jump")


def pet_draw_bee(p, st, t, look, vy=0.0, state_t=1.0, holding=False, happy=0.0,
                 blink=0.0, rel=40.0, backpack=False):
    """Пчёлка в профиль: (0,0) — низ, смотрит вправо. Высоту полёта задаёт сам питомец."""
    fur = look.get("fur")
    if fur in (None, "gray", "ginger", "gold", "cream"):
        body, body_d = RawQColor(250, 204, 21), RawQColor(217, 160, 6)     # медово-жёлтая
    else:
        _n, c1, c2, _b, _u = PET_FURS.get(fur, PET_FURS["ginger"])
        body, body_d = RawQColor(*c1), RawQColor(*c2)
    dark = RawQColor(28, 25, 23)
    size = PET_SIZES.get(look.get("size"), PET_SIZES["m"])[1]
    fat = max(0.0, min(1.0, float(look.get("fat", 0) or 0)))
    flying = st in PET_BEE_FLY
    p.save()
    p.scale(size, size)
    bob = math.sin(t * 6) * 1.5 if flying else 0.0
    p.translate(0, -bob)
    rx, ry = 15 + 6 * fat, 11 + 6 * fat
    cy = -ry - 2                                         # центр брюшка
    if st == "sleep":
        cy += 1

    # крылышки (за телом): машут быстро в полёте, сложены — когда сидит
    flap = math.sin(t * 46) if flying else 0.25
    p.setPen(QPen(RawQColor(148, 163, 184, 160), 0.8))
    for k, (ox, sc) in enumerate(((-6, 1.0), (1, 0.85))):
        p.save()
        p.translate(ox, cy - ry * 0.55)
        p.rotate(-35 + flap * 28 - k * 10)
        p.setBrush(RawQColor(224, 242, 254, 150 if flying else 190))
        p.drawEllipse(QPointF(0, -9 * sc), 6 * sc, 11 * sc)
        p.restore()

    # жало
    p.setPen(Qt.NoPen)
    p.setBrush(dark)
    sting = QPainterPath()
    sting.moveTo(-rx + 2, cy - 2.5)
    sting.lineTo(-rx - 6, cy + 0.5)
    sting.lineTo(-rx + 2, cy + 3)
    sting.closeSubpath()
    p.drawPath(sting)
    # лапки
    if st not in ("sleep", "hide"):
        p.setPen(QPen(dark, 1.4, Qt.SolidLine, Qt.RoundCap))
        sw = math.sin(t * 8) * (2 if flying else 0)
        for lx in (-5, 1, 7):
            p.drawLine(QPointF(lx, cy + ry * 0.8), QPointF(lx - 2 + sw, cy + ry * 0.8 + (4 if flying else 3)))
        p.setPen(Qt.NoPen)
    # брюшко в полоску
    bodyp = QPainterPath()
    bodyp.addEllipse(QPointF(-1, cy), rx, ry)
    p.setBrush(body)
    p.drawPath(bodyp)
    p.save()
    p.setClipPath(bodyp)
    p.setBrush(dark)
    for bx in (-rx * 0.55, -rx * 0.05, rx * 0.45):
        p.drawRect(QRectF(-1 + bx - 2.6, cy - ry - 1, 5.2, 2 * ry + 2))
    p.setBrush(RawQColor(255, 255, 255, 60))
    p.drawEllipse(QPointF(-3, cy - ry * 0.5), rx * 0.6, ry * 0.3)
    p.restore()
    p.setBrush(body_d)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(body_d, 0.8))
    p.drawPath(bodyp)
    p.setPen(Qt.NoPen)

    if backpack:
        p.setBrush(RawQColor(59, 130, 246))
        p.drawRoundedRect(QRectF(-10, cy - ry - 7, 12, 10), 3, 3)

    # голова
    hx, hy = rx - 1, cy - ry * 0.35
    if st == "sleep":
        hy += 3
    p.setBrush(dark)
    p.drawEllipse(QPointF(hx, hy), 8.5, 8)
    # усики
    p.setPen(QPen(dark, 1.3, Qt.SolidLine, Qt.RoundCap))
    tw = math.sin(t * 9) * 1.5 if st in ("pet", "boop", "eat") else 0
    for ax, ay in ((2, -13), (6, -12)):
        path = QPainterPath()
        path.moveTo(hx + ax - 3, hy - 6)
        path.quadTo(hx + ax, hy - 11 + tw, hx + ax + 2, ay + hy - 1 + tw)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
    p.setPen(Qt.NoPen)
    p.setBrush(dark)
    for ax, ay in ((2, -13), (6, -12)):
        p.drawEllipse(QPointF(hx + ax + 2, ay + hy - 1 + tw), 1.6, 1.6)
    if happy > 0.2 or st in ("pet", "eat", "present", "wave") or look.get("face") == "blush" or fat > 0.5:
        p.setBrush(RawQColor(244, 114, 182, 150))
        p.drawEllipse(QPointF(hx + 3.5, hy + 3.5), 2.4, 1.6)

    _pet_draw_neck(p, look.get("neck", "none"), hx - 2, hy + 1, t)

    # глаз — большой и блестящий
    ex, ey = hx + 3.5, hy - 1.5
    if st in ("sleep", "yawn") or blink > 0:
        p.setPen(QPen(RawQColor(255, 255, 255), 1.4, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(ex - 2.6, ey - 1.2, 5.2, 3), 200 * 16, 140 * 16)
        p.setPen(Qt.NoPen)
    elif st == "dizzy":
        p.setPen(QPen(RawQColor(255, 255, 255), 1.4))
        p.drawLine(QPointF(ex - 2, ey - 2), QPointF(ex + 2, ey + 2))
        p.drawLine(QPointF(ex - 2, ey + 2), QPointF(ex + 2, ey - 2))
        p.setPen(Qt.NoPen)
    else:
        p.setBrush(RawQColor(255, 255, 255))
        p.drawEllipse(QPointF(ex, ey), 3.4, 3.6)
        p.setBrush(dark)
        p.drawEllipse(QPointF(ex + 0.9, ey + 0.3), 2.0, 2.3)
        p.setBrush(RawQColor(255, 255, 255))
        p.drawEllipse(QPointF(ex + 1.5, ey - 0.6), 0.7, 0.7)
    if rel < -20 and st not in ("sleep", "dizzy", "pet", "eat"):
        p.setPen(QPen(RawQColor(255, 255, 255), 1.4, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(ex - 3, ey - 5), QPointF(ex + 2.5, ey - 3.6))
        p.setPen(Qt.NoPen)
    # улыбка / рот
    if st in ("eat", "nibble"):
        p.setBrush(RawQColor(220, 38, 38))
        p.drawEllipse(QPointF(hx + 6.5, hy + 4), 1.8, 0.6 + abs(math.sin(t * 18)) * 1.4)
    else:
        p.setPen(QPen(RawQColor(255, 255, 255, 200), 1.0, Qt.SolidLine, Qt.RoundCap))
        p.drawArc(QRectF(hx + 3.5, hy + 1.5, 4.5, 3.5), 200 * 16, 120 * 16)
        p.setPen(Qt.NoPen)

    _pet_draw_face(p, look.get("face", "none"), hx - 1, hy, ex, ey)
    _pet_draw_hat(p, look.get("hat", "none"), hx - 2, hy + 1, t)
    p.restore()


_pet_draw_figure_before_bee = pet_draw_figure


def pet_draw_figure(p, st, t, look, vy=0.0, state_t=1.0, holding=False, happy=0.0,
                    blink=0.0, rel=40.0, backpack=False):
    if (look or {}).get("species") == "bee":
        return pet_draw_bee(p, st, t, look, vy=vy, state_t=state_t, holding=holding, happy=happy,
                            blink=blink, rel=rel, backpack=backpack)
    return _pet_draw_figure_before_bee(p, st, t, look, vy=vy, state_t=state_t, holding=holding, happy=happy,
                                       blink=blink, rel=rel, backpack=backpack)

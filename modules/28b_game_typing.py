# -*- coding: utf-8 -*-
# MAoS · модуль «game_typing» — тренажёр скорости печати.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.
import math
from html import escape as html_escape
from PyQt5.QtCore import QPointF

TYPING_RECORDS_FILE = os.path.join(TETRIS_RECORDS_DIR, "typing_records.json")
TYPING_LOCAL_FILE = os.path.join(os.path.expanduser("~"), ".maos_typing.json")
TYPING_TOP_N = 15
TYPING_MAX_CPM = 1300          # быстрее не печатает никто — такой результат считаем подделкой
TYPING_MIN_ACC = 90            # в рекорды попадают только результаты с точностью от 90%
TYPING_DURATIONS = (30, 60, 120)

TYPING_PHRASES_RU = [
    "Перезагрузите роутер и подождите пару минут, затем проверьте связь.",
    "Касса не видит фискальный регистратор, проверьте кабель и питание.",
    "Заявка принята в работу, специалист свяжется с вами в течение часа.",
    "Подскажите номер магазина и что именно не работает.",
    "Принтер этикеток печатает пустые листы, нужно откалибровать ленту.",
    "Сканер штрихкодов не реагирует, переподключите его в другой порт.",
    "Проверьте, горит ли индикатор интернета на модеме.",
    "Видеорегистратор не пишет архив, похоже, заполнился диск.",
    "Обновление прошло успешно, можно продолжать работу.",
    "Перед закрытием смены обязательно снимите отчет.",
    "Пароль сброшен, при входе система попросит придумать новый.",
    "Пожалуйста, пришлите фото ошибки с экрана кассы.",
    "Курьер привезет новый терминал завтра до обеда.",
    "Если проблема повторится, создайте новую заявку и укажите номер старой.",
    "Связь восстановлена, резервный канал больше не нужен.",
    "Проверьте, включен ли компьютер администратора в сеть.",
    "Терминал оплаты завис, выключите его на тридцать секунд.",
    "Мы видим магазин в сети, попробуйте обновить страницу.",
    "Код маркировки не считывается, попробуйте ввести его вручную.",
    "Передал вопрос инженеру, он подключится удаленно.",
    "Сегодня на линии много звонков, спасибо за терпение.",
    "Заявка закрыта, если что-то не так, просто напишите нам.",
    "Уточните, пожалуйста, модель принтера и текст ошибки.",
    "Камера над кассой показывает черный экран с утра.",
    "Выключите и включите питание коммутатора в серверном шкафу.",
    "Обмен с сервером идет медленно, подождите окончания загрузки.",
    "Новые ценники уже в системе, их можно распечатать.",
    "Не забудьте сохранить документ перед выходом из программы.",
    "Удаленное подключение установлено, не трогайте мышку пару минут.",
    "Чек пробит дважды, нужно оформить возврат по второму.",
    "Работаем над проблемой, сообщим, как только все заработает.",
    "Проверьте дату и время на кассе, они должны совпадать с реальными.",
    "Поставщик подтвердил отгрузку, товар будет в пятницу.",
    "Для входа используйте свою учетную запись, а не общую.",
    "Индикатор на роутере мигает красным, значит, нет связи с провайдером.",
    "Покупатель ждет, поэтому давайте решим вопрос побыстрее.",
    "Спасибо за обращение, хорошего дня и удачных продаж.",
    "Шнур питания отошел, после подключения все заработало.",
    "Отправьте, пожалуйста, номер заявки, я посмотрю статус.",
    "Скорость интернета упала, проверим канал и перезвоним.",
]

TYPING_WORDS_RU = (
    "время дело жизнь день рука работа слово место лицо друг глаз вопрос дом сторона страна мир случай "
    "голова ребенок сила конец вид система часть город отношение женщина деньги земля машина вода отец "
    "проблема час право нога решение дверь образ история власть закон война голос тысяча книга "
    "возможность результат ночь стол имя область статья число компания народ жена группа развитие "
    "процесс суд условие средство начало свет пора путь душа уровень форма связь минута улица вечер "
    "качество мысль дорога мать действие месяц государство язык любовь взгляд мама век школа цель "
    "общество деятельность организация президент комната порядок момент театр письмо утро помощь "
    "ситуация роль рубль смысл состояние квартира орган внимание тело труд сын мера смерть рынок "
    "программа задача предприятие окно разговор правительство семья производство информация положение "
    "центр ответ муж автор стена интерес федерация правило управление мужчина идея партия совет "
    "магазин касса принтер чек товар цена скидка покупатель смена склад полка обувь коробка размер "
    "заявка звонок сеть роутер камера экран сканер терминал пароль сервер код связь отчет доставка "
    "быть мочь сказать говорить знать стать видеть хотеть идти дать стоять думать смотреть сидеть "
    "понять иметь делать взять сделать понимать казаться жить пойти выйти увидеть ответить спросить "
    "новый большой первый последний главный общий хороший высокий маленький русский важный простой "
    "быстро тихо легко рано поздно вместе сегодня завтра всегда почти снова уже еще только очень"
).split()

TYPING_WORDS_EN = (
    "the be to of and a in that have it for not on with he as you do at this but his by from they we "
    "say her she or an will my one all would there their what so up out if about who get which go me "
    "when make can like time no just him know take people into year your good some could them see "
    "other than then now look only come its over think also back after use two how our work first "
    "well way even new want because any these give day most us is was are been has had were said did "
    "find long down made may part over sound place little very where much before line right too mean "
    "old same tell boy follow came show around form three small set put end does another large must "
    "big high such turn here why ask went men read need land different home move try kind hand picture "
    "again change off play spell air away animal house point page letter mother answer found study "
    "still learn should world shop store price order ticket printer network screen password server "
    "delivery customer support issue update restart cable power report"
).split()


def _typing_norm(s):
    return s.replace("ё", "е").replace("Ё", "Е").replace("«", '"').replace("»", '"').replace("—", "-")


def typing_make_text(mode, n_chars=600, rnd=None):
    """Текст для заезда: mode — phrases (фразы саппорта), words (русские слова), en (английские)."""
    rnd = rnd or random
    out, total = [], 0
    if mode == "phrases":
        pool = list(TYPING_PHRASES_RU)
        rnd.shuffle(pool)
        while total < n_chars:
            if not pool:
                pool = list(TYPING_PHRASES_RU)
                rnd.shuffle(pool)
            s = pool.pop()
            out.append(s)
            total += len(s) + 1
    else:
        words = TYPING_WORDS_EN if mode == "en" else TYPING_WORDS_RU
        last = None
        while total < n_chars:
            w = rnd.choice(words)
            if w == last:
                continue
            last = w
            out.append(w)
            total += len(w) + 1
    return _typing_norm(" ".join(out))


# ── результаты ──────────────────────────────────────────────────────────
def _typing_sign(rec):
    import hmac, hashlib
    msg = ("%s|%d|%d|%s|%d|%s" % (rec.get("name", ""), int(rec.get("cpm", 0)), int(rec.get("acc", 0)),
                                   rec.get("lang", ""), int(rec.get("secs", 0)), rec.get("date", ""))).encode("utf-8")
    return hmac.new(b"MAoS_typing_2026_k", msg, hashlib.sha256).hexdigest()


def typing_load_records():
    try:
        with open(TYPING_RECORDS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return []
    import hmac as _h
    out = []
    for r in data if isinstance(data, list) else []:
        try:
            if _h.compare_digest(str(r.get("sig", "")), _typing_sign(r)) and 0 < int(r["cpm"]) <= TYPING_MAX_CPM:
                out.append(r)
        except Exception:
            pass
    out.sort(key=lambda r: (-int(r["cpm"]), -int(r.get("acc", 0))))
    return out


def typing_save_record(name, cpm, acc, lang, secs):
    """В общую таблицу — лучший результат каждого человека по каждому языку. Возвращает место или 0."""
    cpm, acc = int(cpm), int(acc)
    if cpm <= 0 or cpm > TYPING_MAX_CPM or acc < TYPING_MIN_ACC:
        return 0
    try:
        if not os.path.isdir(TETRIS_RECORDS_DIR):
            return 0
        rec = {"name": (name or "?").strip()[:20], "cpm": cpm, "acc": acc, "lang": lang, "secs": int(secs),
               "date": datetime.now().strftime("%d.%m.%Y")}
        rec["sig"] = _typing_sign(rec)
        recs = typing_load_records()
        old = next((r for r in recs if r["name"] == rec["name"] and r.get("lang") == lang), None)
        if old and int(old["cpm"]) >= cpm:
            return 0
        recs = [r for r in recs if r is not old] + [rec]
        recs.sort(key=lambda r: (-int(r["cpm"]), -int(r.get("acc", 0))))
        keep, per = [], {}
        for r in recs:
            per[r.get("lang")] = per.get(r.get("lang"), 0) + 1
            if per[r.get("lang")] <= TYPING_TOP_N:
                keep.append(r)
        tmp = TYPING_RECORDS_FILE + ".%s.tmp" % os.getpid()
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(keep, f, ensure_ascii=False, indent=1)
        os.replace(tmp, TYPING_RECORDS_FILE)
        same = [r for r in keep if r.get("lang") == lang]
        return next((i + 1 for i, r in enumerate(same) if r is rec), 0)
    except Exception as e:
        logging.warning("typing_save_record: %s", e)
        return 0


def typing_local():
    try:
        with open(TYPING_LOCAL_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def typing_local_add(res):
    d = typing_local()
    hist = d.get("history", [])
    item = {k: res[k] for k in ("cpm", "acc", "lang", "secs", "mode")}
    item["ts"] = int(time.time())
    hist.append(item)
    d["history"] = hist[-200:]
    best = d.setdefault("best", {})
    if res["acc"] >= TYPING_MIN_ACC and res["cpm"] > best.get(res["lang"], 0):
        best[res["lang"]] = res["cpm"]
    errs = d.setdefault("errors", {})
    for ch, n in res.get("err_chars", {}).items():
        errs[ch] = errs.get(ch, 0) + n
    if len(errs) > 80:
        d["errors"] = dict(sorted(errs.items(), key=lambda kv: -kv[1])[:80])
    try:
        tmp = TYPING_LOCAL_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, TYPING_LOCAL_FILE)
    except Exception as e:
        logging.warning("typing_local_add: %s", e)
    return d


def typing_rank(cpm):
    for lim, name in ((100, "🐢 Черепаха"), (200, "🐌 Новичок"), (300, "🚶 Уверенный"), (400, "🚴 Быстрый"),
                      (500, "🚗 Профи"), (650, "🏎 Гонщик"), (10 ** 6, "🚀 Ракета")):
        if cpm < lim:
            return name
    return ""


# ── поле с текстом ──────────────────────────────────────────────────────
class _TypingText(QWidget):
    LINES = 4

    def __init__(self, parent=None):
        super().__init__(parent)
        f = QFont("Consolas")
        f.setStyleHint(QFont.Monospace)
        f.setPixelSize(22)
        self._font = f
        self._fm = QFontMetrics(f)
        self.text, self.typed = "", []
        self._lines, self._lay_key = [], None
        self._caret_on = True
        self.setMinimumHeight(self._fm.height() * self.LINES + 28)
        self.setAttribute(Qt.WA_OpaquePaintEvent, False)

    def set_state(self, text, typed):
        self.text, self.typed = text, typed
        self.update()

    def blink(self):
        self._caret_on = not self._caret_on
        self.update()

    def _layout(self, width):
        key = (width, self.text)
        if key == self._lay_key:
            return
        self._lay_key = key
        cw = max(1, self._fm.horizontalAdvance("м"))
        per = max(10, (width - 24) // cw)
        lines, i, n = [], 0, len(self.text)
        while i < n:
            end = min(n, i + per)
            if end < n:
                sp = self.text.rfind(" ", i, end + 1)
                if sp > i:
                    end = sp + 1
            lines.append((i, end))
            i = end
        self._lines = lines or [(0, 0)]

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor("#0a0d14"))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 10, 10)
        self._layout(self.width())
        p.setFont(self._font)
        fm, lh = self._fm, self._fm.height() + 6
        pos = len(self.typed)
        cur = next((k for k, (a, b) in enumerate(self._lines) if a <= pos < b), len(self._lines) - 1)
        first = max(0, cur - 1)
        y0 = (self.height() - lh * self.LINES) // 2
        for row, k in enumerate(range(first, min(len(self._lines), first + self.LINES))):
            a, b = self._lines[k]
            x, y = 12, y0 + row * lh
            base = y + fm.ascent() + 3
            for i in range(a, b):
                ch = self.text[i]
                w = fm.horizontalAdvance(ch)
                if i < pos:
                    ok = self.typed[i] == ch
                    if ok:
                        p.setPen(RawQColor("#e2e8f0"))
                    else:
                        p.fillRect(QRectF(x, y + 2, w, lh - 4), RawQColor(239, 68, 68, 70))
                        p.setPen(RawQColor("#f87171"))
                    p.drawText(QPointF(x, base), "·" if (ch == " " and not ok) else ch)
                else:
                    p.setPen(RawQColor("#4b5567"))
                    p.drawText(QPointF(x, base), ch)
                if i == pos and self._caret_on:
                    p.fillRect(QRectF(x - 1, y + 3, 2, lh - 6), RawQColor("#f59e0b"))
                x += w
        p.end()


# ── окно тренажёра ──────────────────────────────────────────────────────
class TypingWindow(QWidget):
    MODES = (("phrases", "💬 Фразы саппорта", "ru"), ("words", "🔤 Слова", "ru"), ("en", "🇬🇧 English", "en"))

    def __init__(self, main=None):
        super().__init__(None)
        self._main = main
        self.setWindowTitle("Скоропечать")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setFixedSize(780, 470)
        self.setStyleSheet("TypingWindow{background:#0f1117;}")
        self.setFocusPolicy(Qt.StrongFocus)
        self._drag_pos = None
        loc = typing_local()
        self._mode = loc.get("mode", "phrases") if loc.get("mode") in [m[0] for m in self.MODES] else "phrases"
        self._secs = loc.get("secs", 60) if loc.get("secs") in TYPING_DURATIONS else 60
        self._name = getpass.getuser()

        root = QVBoxLayout(self); root.setContentsMargins(0, 0, 0, 0); root.setSpacing(0)
        tb = QWidget(); tb.setFixedHeight(34)
        tb.setStyleSheet("background:#161b27;border-bottom:1px solid #2d3748;")
        tbl = QHBoxLayout(tb); tbl.setContentsMargins(12, 0, 6, 0); tbl.setSpacing(6)
        t = QLabel("⌨  Скоропечать"); t.setStyleSheet("color:#e2e8f0;font-size:13px;font-weight:700;")
        tbl.addWidget(t); tbl.addStretch()
        for txt, tip, fn in (("🏆", "Таблица рекордов", self._show_leaderboard),
                             ("📈", "Мой прогресс", self._show_progress)):
            b = QPushButton(txt); b.setFixedSize(28, 26); b.setToolTip(tip); b.setFocusPolicy(Qt.NoFocus)
            b.setStyleSheet("QPushButton{background:transparent;border:none;font-size:14px;}"
                            "QPushButton:hover{background:rgba(245,158,11,0.16);border-radius:5px;}")
            b.clicked.connect(fn); tbl.addWidget(b)
        cls = QPushButton("✕"); cls.setFixedSize(28, 26); cls.setFocusPolicy(Qt.NoFocus)
        cls.setStyleSheet("QPushButton{background:transparent;border:none;color:#64748b;font-size:13px;}"
                          "QPushButton:hover{background:#ef4444;color:#fff;border-radius:5px;}")
        cls.clicked.connect(self.close); tbl.addWidget(cls)
        root.addWidget(tb)

        body = QVBoxLayout(); body.setContentsMargins(18, 14, 18, 14); body.setSpacing(12)
        root.addLayout(body)

        # режим и длительность
        opts = QHBoxLayout(); opts.setSpacing(6)
        self._mode_btns, self._secs_btns = {}, {}
        seg = ("QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:7px;color:#94a3b8;"
               "font-size:12px;padding:5px 10px;}"
               "QPushButton:hover{color:#e2e8f0;}"
               "QPushButton:checked{background:#1d4ed8;border-color:#2563eb;color:#fff;font-weight:700;}")
        for key, title, _l in self.MODES:
            b = QPushButton(title); b.setCheckable(True); b.setFocusPolicy(Qt.NoFocus); b.setStyleSheet(seg)
            b.clicked.connect(lambda _c=False, k=key: self._set_mode(k))
            opts.addWidget(b); self._mode_btns[key] = b
        opts.addStretch()
        for s in TYPING_DURATIONS:
            b = QPushButton("%d с" % s if s < 120 else "2 мин"); b.setCheckable(True)
            b.setFocusPolicy(Qt.NoFocus); b.setStyleSheet(seg)
            b.clicked.connect(lambda _c=False, v=s: self._set_secs(v))
            opts.addWidget(b); self._secs_btns[s] = b
        body.addLayout(opts)

        # живые цифры
        stats = QHBoxLayout(); stats.setSpacing(10)
        self._st = {}
        for key, cap in (("time", "осталось"), ("cpm", "зн/мин"), ("acc", "точность"), ("err", "ошибок")):
            box = QWidget(); box.setStyleSheet("background:#161b27;border:1px solid #232a3a;border-radius:10px;")
            bl = QVBoxLayout(box); bl.setContentsMargins(10, 6, 10, 6); bl.setSpacing(0)
            v = QLabel("—"); v.setAlignment(Qt.AlignCenter)
            v.setStyleSheet("color:#f1f5f9;font-size:22px;font-weight:700;border:none;background:transparent;")
            c = QLabel(cap); c.setAlignment(Qt.AlignCenter)
            c.setStyleSheet("color:#64748b;font-size:11px;border:none;background:transparent;")
            bl.addWidget(v); bl.addWidget(c)
            stats.addWidget(box); self._st[key] = v
        body.addLayout(stats)

        self._stack = QStackedWidget()
        self._view = _TypingText()
        self._stack.addWidget(self._view)
        self._res = QLabel(); self._res.setTextFormat(Qt.RichText); self._res.setAlignment(Qt.AlignCenter)
        self._res.setWordWrap(True)
        self._res.setStyleSheet("background:#0a0d14;border-radius:10px;color:#e2e8f0;font-size:13px;padding:10px;")
        self._stack.addWidget(self._res)
        body.addWidget(self._stack, 1)

        self._hint = QLabel()
        self._hint.setAlignment(Qt.AlignCenter)
        self._hint.setStyleSheet("color:#64748b;font-size:11px;")
        body.addWidget(self._hint)

        self._tick = QTimer(self); self._tick.setInterval(200); self._tick.timeout.connect(self._on_tick)
        self._blink = QTimer(self); self._blink.setInterval(530); self._blink.timeout.connect(self._view.blink)
        self._blink.start()
        self._reset()

    # ── настройка ──
    def _save_prefs(self):
        d = typing_local(); d["mode"], d["secs"] = self._mode, self._secs
        try:
            with open(TYPING_LOCAL_FILE, "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
        except Exception:
            pass

    def _set_mode(self, k):
        self._mode = k; self._save_prefs(); self._reset()

    def _set_secs(self, s):
        self._secs = s; self._save_prefs(); self._reset()

    @property
    def _lang(self):
        return next(l for k, _t, l in self.MODES if k == self._mode)

    def _reset(self):
        for k, b in self._mode_btns.items():
            b.setChecked(k == self._mode)
        for s, b in self._secs_btns.items():
            b.setChecked(s == self._secs)
        self._text = typing_make_text(self._mode)
        self._typed = []
        self._t0 = None
        self._keys = self._errors = 0
        self._err_chars = {}
        self._latin_run = 0
        self._done = False
        self._tick.stop()
        self._view.set_state(self._text, self._typed)
        self._stack.setCurrentIndex(0)
        self._st["time"].setText(self._fmt_time(self._secs))
        for k in ("cpm", "acc", "err"):
            self._st[k].setText("—")
        best = typing_local().get("best", {}).get(self._lang)
        self._set_hint("Начни печатать — таймер запустится сам · Tab — заново · Esc — закрыть"
                       + (" · твой рекорд: %d зн/мин" % best if best else ""))
        self.setFocus()

    def _set_hint(self, txt, warn=False):
        self._hint.setText(txt)
        self._hint.setStyleSheet("color:%s;font-size:11px;%s" % (("#f59e0b", "font-weight:700;") if warn
                                                                  else ("#64748b", "")))

    @staticmethod
    def _fmt_time(s):
        s = max(0, int(math.ceil(s)))
        return "%d:%02d" % (s // 60, s % 60)

    # ── ввод ──
    def keyPressEvent(self, e):
        key = e.key()
        if key == Qt.Key_Tab:
            self._reset(); return
        if key == Qt.Key_Escape:
            self.close(); return
        if self._done:
            if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
                self._reset()
            return
        mods = e.modifiers()
        if key == Qt.Key_Backspace:
            if self._typed:
                if mods & Qt.ControlModifier:
                    while self._typed and self._typed[-1] == " ":
                        self._typed.pop()
                    while self._typed and self._typed[-1] != " ":
                        self._typed.pop()
                else:
                    self._typed.pop()
                self._view.update()
            return
        if mods & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier):
            return                                     # Ctrl+V и прочее — мимо: вставлять нельзя
        ch = e.text()
        if len(ch) != 1 or not ch.isprintable():
            return
        if self._t0 is None:
            self._t0 = time.monotonic()
            self._tick.start()
        exp = self._text[len(self._typed)]
        self._keys += 1
        if ch != exp:
            self._errors += 1
            k = "␣" if exp == " " else exp.lower()
            self._err_chars[k] = self._err_chars.get(k, 0) + 1
        # не та раскладка: ждём кириллицу, а летит латиница
        if self._lang == "ru" and ch.isalpha():
            if "a" <= ch.lower() <= "z":
                self._latin_run += 1
                if self._latin_run == 3:
                    self._set_hint("⚠ Похоже, включена английская раскладка — переключи на русскую", warn=True)
            else:
                if self._latin_run >= 3:
                    self._set_hint("Tab — заново · Esc — закрыть")
                self._latin_run = 0
        self._typed.append(ch)
        if len(self._typed) + 120 > len(self._text):
            self._text += " " + typing_make_text(self._mode, 400)
        self._view.set_state(self._text, self._typed)
        self._caret_reset()

    def _caret_reset(self):
        self._view._caret_on = True
        self._blink.start()

    def _correct(self):
        return sum(1 for a, b in zip(self._typed, self._text) if a == b)

    def _on_tick(self):
        if self._t0 is None:
            return
        el = time.monotonic() - self._t0
        left = self._secs - el
        self._st["time"].setText(self._fmt_time(left))
        if el >= 1.5:
            self._st["cpm"].setText(str(int(self._correct() / el * 60)))
        if self._keys:
            self._st["acc"].setText("%d%%" % int(100 * (self._keys - self._errors) / self._keys))
        self._st["err"].setText(str(self._errors))
        if left <= 0:
            self._finish()

    # ── итог ──
    def _finish(self):
        self._tick.stop()
        self._done = True
        cpm = int(self._correct() / self._secs * 60)
        acc = int(100 * (self._keys - self._errors) / self._keys) if self._keys else 0
        res = {"cpm": cpm, "acc": acc, "lang": self._lang, "secs": self._secs, "mode": self._mode,
               "err_chars": dict(self._err_chars)}
        prev_best = typing_local().get("best", {}).get(self._lang, 0)
        typing_local_add(res)
        place = typing_save_record(self._name, cpm, acc, self._lang, self._secs) if feature_on("typing") else 0
        self._st["time"].setText("0:00")
        self._st["cpm"].setText(str(cpm))
        self._st["acc"].setText("%d%%" % acc)
        worst = sorted(self._err_chars.items(), key=lambda kv: -kv[1])[:5]
        lines = ['<div style="font-size:40px;font-weight:800;color:#f8fafc;">%d <span style="font-size:16px;'
                 'color:#94a3b8;">зн/мин</span></div>' % cpm,
                 '<div style="font-size:15px;color:#cbd5e1;margin-top:2px;">%s · ≈ %d слов/мин · точность %d%%</div>'
                 % (typing_rank(cpm), round(cpm / 6), acc)]
        if acc < TYPING_MIN_ACC:
            lines.append('<div style="color:#f59e0b;margin-top:10px;">Точность ниже %d%% — в рекорды не идёт. '
                         'Лучше чуть медленнее, но без ошибок.</div>' % TYPING_MIN_ACC)
        elif cpm > prev_best:
            lines.append('<div style="color:#22c55e;margin-top:10px;font-weight:700;">🎉 Личный рекорд!'
                         + (' Было %d.' % prev_best if prev_best else '') + '</div>')
        if place:
            lines.append('<div style="color:#f59e0b;margin-top:4px;font-weight:700;">🏆 %d место в общей таблице</div>'
                         % place)
        if worst:
            lines.append('<div style="color:#94a3b8;margin-top:12px;">Чаще всего ошибался: %s</div>' % "  ".join(
                '<b style="color:#f87171;">%s</b>×%d' % (html_escape(c), n) for c, n in worst))
        lines.append('<div style="color:#64748b;margin-top:14px;">Enter или Tab — ещё раз</div>')
        self._res.setText("".join(lines))
        self._stack.setCurrentIndex(1)
        self._set_hint("Tab — заново · 🏆 — таблица рекордов · 📈 — мой прогресс")
        logging.info("typing: %d зн/мин, %d%%, %s %dс", cpm, acc, self._mode, self._secs)
        if self._main is not None and hasattr(self._main, "_achv_track"):
            try:
                self._main._achv_track("typing_done")
            except Exception:
                pass

    # ── таблицы ──
    def _dialog(self, title, w=440, h=430):
        d = QDialog(self, Qt.Dialog | Qt.FramelessWindowHint)
        d.setFixedSize(w, h)
        d.setStyleSheet("QDialog{background:#0f1117;border:1px solid #2d3748;}"
                        "QLabel{color:#e2e8f0;background:transparent;}")
        lay = QVBoxLayout(d); lay.setContentsMargins(16, 12, 16, 14); lay.setSpacing(10)
        top = QHBoxLayout(); tl = QLabel(title); tl.setStyleSheet("font-size:15px;font-weight:700;")
        top.addWidget(tl); top.addStretch()
        x = QPushButton("✕"); x.setFixedSize(26, 24)
        x.setStyleSheet("QPushButton{background:transparent;border:none;color:#64748b;}"
                        "QPushButton:hover{background:#ef4444;color:#fff;border-radius:5px;}")
        x.clicked.connect(d.accept); top.addWidget(x)
        lay.addLayout(top)
        return d, lay

    def _table(self, rows, heads):
        tw = QTableWidget(len(rows), len(heads))
        tw.setHorizontalHeaderLabels(heads)
        tw.verticalHeader().setVisible(False)
        tw.setEditTriggers(QAbstractItemView.NoEditTriggers)
        tw.setSelectionMode(QAbstractItemView.NoSelection)
        tw.setFocusPolicy(Qt.NoFocus)
        tw.setShowGrid(False)
        tw.setStyleSheet("QTableWidget{background:#0a0d14;color:#e2e8f0;border:1px solid #232a3a;border-radius:8px;}"
                         "QHeaderView::section{background:#161b27;color:#94a3b8;border:none;padding:4px;}")
        hh = tw.horizontalHeader()
        for i in range(len(heads)):
            hh.setSectionResizeMode(i, QHeaderView.Stretch if i == 1 else QHeaderView.ResizeToContents)
        for r, row in enumerate(rows):
            for c, val in enumerate(row):
                it = QTableWidgetItem(str(val))
                it.setTextAlignment(Qt.AlignVCenter | (Qt.AlignLeft if c == 1 else Qt.AlignCenter))
                if row[1] == self._name:
                    it.setForeground(RawQColor("#f59e0b"))
                tw.setItem(r, c, it)
        return tw

    def _show_leaderboard(self):
        d, lay = self._dialog("🏆 Таблица рекордов")
        recs = typing_load_records()
        tabs = QTabWidget()
        tabs.setStyleSheet("QTabWidget::pane{border:none;}"
                           "QTabBar::tab{background:#161b27;color:#94a3b8;padding:5px 14px;border-radius:6px;margin-right:4px;}"
                           "QTabBar::tab:selected{background:#1d4ed8;color:#fff;}")
        medal = {1: "🥇", 2: "🥈", 3: "🥉"}
        for lang, cap in (("ru", "Русский"), ("en", "English")):
            same = [r for r in recs if r.get("lang") == lang]
            rows = [(medal.get(i + 1, str(i + 1)), r["name"], r["cpm"], "%s%%" % r.get("acc", ""), r.get("date", ""))
                    for i, r in enumerate(same)]
            if rows:
                tabs.addTab(self._table(rows, ["#", "Кто", "зн/мин", "точн.", "дата"]), cap)
            else:
                e = QLabel("Пока пусто — стань первым!"); e.setAlignment(Qt.AlignCenter)
                e.setStyleSheet("color:#64748b;")
                tabs.addTab(e, cap)
        tabs.setCurrentIndex(0 if self._lang == "ru" else 1)
        lay.addWidget(tabs, 1)
        n = QLabel("В таблицу попадают результаты с точностью от %d%%, у каждого — лучший." % TYPING_MIN_ACC)
        n.setStyleSheet("color:#64748b;font-size:11px;"); n.setWordWrap(True)
        lay.addWidget(n)
        d.exec_()
        self.setFocus()

    def _show_progress(self):
        d, lay = self._dialog("📈 Мой прогресс", 460, 430)
        loc = typing_local()
        hist = loc.get("history", [])
        best = loc.get("best", {})
        info = QLabel("Рекорд: 🇷🇺 %s · 🇬🇧 %s · заездов: %d" % (best.get("ru", "—"), best.get("en", "—"), len(hist)))
        lay.addWidget(info)
        chart = _TypingChart([h for h in hist if h.get("lang") == self._lang][-40:])
        lay.addWidget(chart, 1)
        errs = sorted(loc.get("errors", {}).items(), key=lambda kv: -kv[1])[:10]
        if errs:
            e = QLabel("Трудные буквы: " + "  ".join("%s×%d" % (c, n) for c, n in errs))
            e.setStyleSheet("color:#f87171;"); e.setWordWrap(True)
            lay.addWidget(e)
        tip = QLabel("Совет: не смотри на клавиатуру и держи пальцы на ФЫВА / ОЛДЖ — "
                     "сначала будет медленнее, потом намного быстрее.")
        tip.setStyleSheet("color:#64748b;font-size:11px;"); tip.setWordWrap(True)
        lay.addWidget(tip)
        d.exec_()
        self.setFocus()

    # ── окно ──
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.pos().y() < 34:
            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()
        self.setFocus()

    def mouseMoveEvent(self, e):
        if self._drag_pos is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, _e):
        self._drag_pos = None

    def closeEvent(self, e):
        self._tick.stop()
        if not self._done:
            self._reset()
        super().closeEvent(e)


class _TypingChart(QWidget):
    """Простой график зн/мин по последним заездам."""

    def __init__(self, hist, parent=None):
        super().__init__(parent)
        self.hist = hist
        self.setMinimumHeight(180)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.rect().adjusted(0, 0, -1, -1)
        p.setPen(RawQColor("#232a3a")); p.setBrush(RawQColor("#0a0d14"))
        p.drawRoundedRect(r, 8, 8)
        if len(self.hist) < 2:
            p.setPen(RawQColor("#64748b"))
            p.drawText(r, Qt.AlignCenter, "Сделай пару заездов — здесь появится график")
            return
        vals = [h["cpm"] for h in self.hist]
        hi = max(vals) * 1.15 or 1
        L, T, R, B = r.left() + 36, r.top() + 12, r.right() - 12, r.bottom() - 18
        p.setPen(RawQColor("#475569"))
        f = p.font(); f.setPixelSize(10); p.setFont(f)
        for frac in (0, 0.5, 1):
            y = B - (B - T) * frac
            p.setPen(RawQColor("#1e2533")); p.drawLine(QPointF(L, y), QPointF(R, y))
            p.setPen(RawQColor("#64748b")); p.drawText(QRectF(r.left(), y - 7, 32, 14), Qt.AlignRight, str(int(hi * frac)))
        n = len(vals)
        pts = [QPointF(L + (R - L) * i / (n - 1), B - (B - T) * v / hi) for i, v in enumerate(vals)]
        pen = QPen(RawQColor("#3b82f6")); pen.setWidthF(2.2); p.setPen(pen)
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)
        p.setPen(Qt.NoPen)
        for h, pt in zip(self.hist, pts):
            p.setBrush(RawQColor("#22c55e") if h.get("acc", 0) >= TYPING_MIN_ACC else RawQColor("#f59e0b"))
            p.drawEllipse(pt, 3.2, 3.2)
        fm = p.fontMetrics()
        x = R
        for col, cap in (("#f59e0b", "ниже"), ("#22c55e", "точность ≥%d%%" % TYPING_MIN_ACC)):
            tw = fm.horizontalAdvance(cap)
            x -= tw
            p.setPen(RawQColor("#64748b")); p.drawText(QPointF(x, B + 13), cap)
            p.setPen(Qt.NoPen); p.setBrush(RawQColor(col)); p.drawEllipse(QPointF(x - 7, B + 9), 3, 3)
            x -= 22

# -*- coding: utf-8 -*-
# MAoS · модуль «pet_social» — питомец: внешний вид, гости, соцсеть.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class PetLookPreview(QWidget):
    """Превью мышки в гардеробе (крутится на месте)."""

    def __init__(self, look, parent=None):
        super().__init__(parent)
        self.look = pet_look_clean(look)
        self.setFixedSize(150, 110)
        self.t = 0.0
        self._tm = QTimer(self)
        self._tm.timeout.connect(self._step)
        self._tm.start(50)

    def set_look(self, look):
        self.look = pet_look_clean(look)
        self.update()

    def _step(self):
        if self.isVisible():
            self.t += 0.05
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(RawQColor(45, 55, 72), 1))
        p.setBrush(RawQColor(20, 24, 36))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.width() - 1, self.height() - 1), 10, 10)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(0, 0, 0, 60))
        p.drawEllipse(QPointF(self.width() / 2 + 2, self.height() - 16), 34, 4)
        p.translate(self.width() / 2 + 2, self.height() - 16)
        p.scale(1.35, 1.35)
        st = "wave" if int(self.t / 3) % 3 == 2 else "idle"
        pet_draw_figure(p, st, self.t, self.look, blink=0.15 if (self.t % 3.5) < 0.15 else 0.0)
        p.end()


# ═════════════════════════════════════════════════════════════════════
#  ХАРАКТЕР ПО ВРЕМЕНИ, ПЕРЕРЫВЫ, КОНЕЦ СМЕНЫ
# ═════════════════════════════════════════════════════════════════════
PET_TIME_PHRASES = {
    "morning": ["доброе утро… или нет", "кофе бы…", "*зевает*", "ещё 5 минуточек", "я не проснулась"],
    "monday":  ["понедельник… 😩", "кто придумал понедельники?", "держимся. это всего лишь понедельник"],
    "lunch":   ["я объелась", "послеобеденный сон — святое", "мрр… лень", "переваривааааю"],
    "friday":  ["пятница! 🎉", "скоро выходные!", "пятничное настроение 😎", "в пятницу не чиним — только смотрим"],
    "evening": ["скоро домой?", "смена почти всё", "я уже собираю рюкзачок"],
    "night":   ["ты чего так поздно?", "иди спать", "*зевает* ночь же", "все нормальные люди спят"],
    "newyear": ["скоро Новый год! 🎄", "где мандарины? 🍊", "хочу ёлку в MAoS 🎄", "дед мороз, я хорошо себя вела"],
}
PET_TIME_PHRASES.update(PET_NIGHT_PHRASES)
PET_BREAK_PHRASES = ["ты работаешь уже %s. разомнись! 🙆", "%s без перерыва! встань, потянись 🧘",
                     "глаза отдохнуть просят — ты сидишь %s", "%s работы. чай? 🍵"]
PET_SHIFT_BYE = ["смена всё! пока-пока 👋", "домой, домой! 🎒", "хорошего вечера! 👋", "всё, я собрала рюкзачок 🎒"]
PET_SHIFT_BYE_FRI = ["хороших выходных! 🎉👋", "пятница, вечер — свобода! 🎒"]
PET_LATE = ["засиделся… иди домой", "%s, а ты всё работаешь", "я уже сплю, а ты?", "работа не волк… иди домой"]


def pet_time_mood(now=None):
    """Возвращает (ключ настроения, множитель скорости)."""
    d = now or pet_now()
    h = d.hour + d.minute / 60.0
    wd = d.weekday()
    if _PET_NIGHT[0]:                     # ночная смена 20:00–08:00 МСК
        if 20 <= h < 21.5:
            return "nstart", 1.0
        if h >= 21.5 or h < 3:
            return "ndeep", 1.1
        if h < 5.5:
            return "nbull", 0.8
        if h < 8:
            return "ndawn", 0.9
        return "nday", 0.75
    if h >= 21 or h < 6:
        return "night", 0.8
    if wd == 0 and h < 12:
        return "monday", 0.85
    if h < 10:
        return "morning", 0.75
    if 13 <= h < 15:
        return "lunch", 0.85
    if wd == 4 and h >= 15:
        return "friday", 1.15
    if h >= 17.5:
        return "evening", 1.0
    return None, 1.0


def _pet_dur(secs):
    m = int(secs // 60)
    h, m = m // 60, m % 60
    if h and m:
        return "%d ч %d мин" % (h, m)
    if h:
        return "%d %s" % (h, _ru_plural(h, "час", "часа", "часов"))
    return "%d мин" % m


# ═════════════════════════════════════════════════════════════════════
#  ЗАДАНИЕ ДНЯ
# ═════════════════════════════════════════════════════════════════════
# (счётчик дневника, мин, макс, текст) — одно «заботливое» и одно рабочее
PET_QUESTS_CARE = [
    ("petted", 5, 10, lambda n: "погладь меня %d %s" % (n, _ru_plural(n, "раз", "раза", "раз"))),
    ("fed", 1, 2, lambda n: "угости сыром %s" % ("1 раз" if n == 1 else "%d раза" % n)),
    ("games", 1, 2, lambda n: "сыграй со мной %s" % ("1 раз" if n == 1 else "%d раза" % n)),
]
PET_QUESTS_WORK = [
    ("w_cards_opened", 5, 15, lambda n: "открой %d %s магазинов" % (n, _ru_plural(n, "карточку", "карточки", "карточек"))),
    ("w_pc_connected", 2, 5, lambda n: "подключись к ПК %d %s" % (n, _ru_plural(n, "раз", "раза", "раз"))),
    ("w_pings", 3, 10, lambda n: "запусти %d %s" % (n, _ru_plural(n, "пинг", "пинга", "пингов"))),
    ("w_comments_posted", 1, 3, lambda n: "оставь %d %s магазинам" % (n, _ru_plural(n, "комментарий", "комментария", "комментариев"))),
]
_PET_QUEST_TEXT = {k: f for k, _a, _b, f in PET_QUESTS_CARE + PET_QUESTS_WORK}


def pet_quest_make(day_key):
    rnd = random.Random("q" + day_key)
    out = []
    for pool in (PET_QUESTS_CARE, PET_QUESTS_WORK):
        k, lo, hi, _f = rnd.choice(pool)
        out.append([k, rnd.randint(lo, hi)])
    return out


def pet_quest_lines(d):
    """[(текст, сделано, нужно)] для дня дневника."""
    c = d.get("c", {})
    return [(_PET_QUEST_TEXT[k](n), min(n, c.get(k, 0)), n) for k, n in d.get("quest", []) if k in _PET_QUEST_TEXT]


# ═════════════════════════════════════════════════════════════════════
#  ИТОГИ НЕДЕЛИ
# ═════════════════════════════════════════════════════════════════════
def pet_diary_week_compose(days, end_key, name, swear=False):
    try:
        end = datetime.strptime(end_key, "%Y-%m-%d")
    except Exception:
        end = datetime.now()
    start = end - timedelta(days=end.weekday())          # с понедельника
    keys = [(start + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(7)]
    have = [k for k in keys if k in days]
    title = "Неделя %d %s — %d %s" % (start.day, PET_MONTHS[start.month - 1],
                                      (start + timedelta(days=6)).day, PET_MONTHS[(start + timedelta(days=6)).month - 1])
    tot = {}
    score_by = {}
    for k in have:
        c = days[k].get("c", {})
        for kk, v in c.items():
            tot[kk] = tot.get(kk, 0) + v
        score_by[k] = sum(PET_WORK.get(kk[2:], {}).get("w", 0) * v for kk, v in c.items() if kk.startswith("w_"))
    rel0 = days[have[0]].get("rel0") if have else None
    rel1 = days[have[-1]].get("rel1") if have else None
    rel0 = 40.0 if rel0 is None else float(rel0)
    rel1 = rel0 if rel1 is None else float(rel1)
    tier = _pet_rel_key(rel1)
    mood = {"love": "💕", "friend": "😊", "neutral": "😐", "angry": "😠", "furious": "💢"}[tier]
    paras = []
    if not have:
        paras.append("На этой неделе мы не виделись. Я скучала.")
    else:
        nights = sum(1 for k in have if days[k].get("night"))
        if nights * 2 > len(have):
            paras.append("Итоги недели! Мы провели вместе %d %s." % (len(have), _ru_plural(len(have), "ночную смену", "ночные смены", "ночных смен")))
        else:
            paras.append("Итоги недели! Мы виделись %d %s из 7." % (len(have), _ru_plural(len(have), "день", "дня", "дней")))
        w = []
        for key, f in (("w_cards_opened", lambda n: "%d %s" % (n, _ru_plural(n, "карточка", "карточки", "карточек"))),
                       ("w_comments_posted", lambda n: "%d %s" % (n, _ru_plural(n, "комментарий", "комментария", "комментариев"))),
                       ("w_pc_connected", lambda n: "%d %s к ПК" % (n, _ru_plural(n, "подключение", "подключения", "подключений"))),
                       ("w_pings", lambda n: "%d %s" % (n, _ru_plural(n, "пинг", "пинга", "пингов"))),
                       ("w_sql_queries", lambda n: "%d SQL" % n)):
            if tot.get(key):
                w.append(f(tot[key]))
        if w:
            paras.append("Работа: " + ", ".join(w) + ".")
        if score_by:
            best = max(score_by, key=score_by.get)
            if score_by[best] > 0:
                bd = datetime.strptime(best, "%Y-%m-%d")
                cheer = random.Random(best).choice(["Вот это был темп! 💪", "Я горжусь.", "Легенда."])
                if days[best].get("night"):
                    b2 = bd + timedelta(days=1)
                    paras.append("Самая рабочая ночь — с %s на %s (%d–%d %s). %s" % (
                        PET_DAYS_SHORT[bd.weekday()], PET_DAYS_SHORT[b2.weekday()], bd.day, b2.day,
                        PET_MONTHS[b2.month - 1], cheer))
                else:
                    paras.append("Самый рабочий день — %s (%d %s). %s" % (
                        PET_WEEKDAYS[bd.weekday()].lower(), bd.day, PET_MONTHS[bd.month - 1], cheer))
        g = []
        if tot.get("petted"):
            g.append("гладил %s" % _ru_times(tot["petted"]))
        if tot.get("fed"):
            g.append("кормил %s" % _ru_times(tot["fed"]))
        if tot.get("games"):
            g.append("играли %s" % _ru_times(tot["games"]))
        if tot.get("guests"):
            g.append("в гости приходили %s" % _ru_times(tot["guests"]))
        if g:
            paras.append("Забота: " + ", ".join(g) + ".")
        b = []
        if tot.get("thrown"):
            b.append("швырял %s" % _ru_times(tot["thrown"]))
        if tot.get("shaken"):
            b.append("тряс окно %s" % _ru_times(tot["shaken"]))
        if tot.get("meme_asked"):
            b.append("просил мемы %s" % _ru_times(tot["meme_asked"]))
        if b:
            s = "Грехи: " + ", ".join(b) + "."
            if swear and tot.get("thrown", 0) + tot.get("shaken", 0) >= 5:
                s += " П**ец, короче."
            paras.append(s)
        qd = sum(1 for k in have if days[k].get("quest_done"))
        if qd:
            paras.append("Заданий дня выполнено: %d из %d." % (qd, len(have)))
        delta = rel1 - rel0
        if delta >= 8:
            paras.append("За неделю мы сдружились (%+d). Так держать 💕" % round(delta))
        elif delta <= -8:
            paras.append("За неделю отношения испортились (%+d). На следующей — исправляйся." % round(delta))
        else:
            paras.append("Отношения ровные. Стабильность 👌")
    return {"title": title, "mood": mood, "rel": rel1, "paras": paras, "events": [],
            "sign": "— %s %s" % (name, "🦉" if _PET_SPECIES_NOW[0] == "owl" else "🐭"),
            "night": bool(have) and sum(1 for k in have if days[k].get("night")) * 2 > len(have)}


# ═════════════════════════════════════════════════════════════════════
#  МЫШКИ КОЛЛЕГ
# ═════════════════════════════════════════════════════════════════════
# Через общую сетевую папку: Pets\profiles\<логин>.json — кто сейчас в
# сети и как выглядит его мышка; Pets\inbox\<логин>\*.json — визиты.
PETS_DIR = os.path.join(TETRIS_RECORDS_DIR, "Pets")
PET_SOCIAL_TTL = 150
PET_VISIT_HELLO = [
    "привет от {owner}! 👋", "{owner} работает, а я сбежала к тебе 😼", "у нас всё хорошо, а у вас?",
    "{owner} передаёт привет 💕", "зашла на минутку! 🐭", "у вас тут уютно", "есть что пожевать? 🧀",
    "я из соседнего MAoS! 👋",
]
PET_VISIT_BACK = ["передала привет {owner}! 👋", "была у {pet} — у них уютно", "{pet} передаёт привет 💕",
                  "сходила в гости к {owner} 🐭"]
PET_GUEST_HOST = ["о! {pet} пришла! 💕", "привет, {pet}! 👋", "ко мне гости! 🎉", "{pet}! сто лет не виделись"]


def _pet_safe(s):
    return re.sub(r'[\\/:*?"<>|\s]', "_", str(s or ""))[:60] or "_"


class PetSocial:
    """Обмен с сетевой папкой — всё в фоновом потоке, в Qt — через опрос."""

    def __init__(self, me):
        self.me = me
        self.online = []            # профили коллег в сети
        self.inbox = []             # пришедшие визиты
        self._lock = threading.Lock()
        self._busy = False
        self.ok = None              # удалось ли достучаться до папки

    def beat(self, profile, read_inbox=True):
        if self._busy:
            return
        self._busy = True

        def work():
            try:
                pdir = os.path.join(PETS_DIR, "profiles")
                os.makedirs(pdir, exist_ok=True)
                path = os.path.join(pdir, _pet_safe(self.me) + ".json")
                tmp = path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(profile, f, ensure_ascii=False)
                os.replace(tmp, path)
                now = time.time()
                online = []
                for fn in os.listdir(pdir):
                    if not fn.endswith(".json"):
                        continue
                    try:
                        with open(os.path.join(pdir, fn), "r", encoding="utf-8") as f:
                            d = json.load(f)
                    except Exception:
                        continue
                    if d.get("user") == self.me or now - float(d.get("ts", 0)) > PET_SOCIAL_TTL:
                        continue
                    if not d.get("visits", True):
                        continue
                    online.append(d)
                got = []
                if read_inbox:
                    idir = os.path.join(PETS_DIR, "inbox", _pet_safe(self.me))
                    if os.path.isdir(idir):
                        for fn in sorted(os.listdir(idir)):
                            if not fn.endswith(".json"):
                                continue
                            fp = os.path.join(idir, fn)
                            try:
                                with open(fp, "r", encoding="utf-8") as f:
                                    v = json.load(f)
                                os.remove(fp)
                            except Exception:
                                continue
                            if now - float(v.get("ts", 0)) < 6 * 3600:     # старые визиты — мимо
                                got.append(v)
                with self._lock:
                    self.online = sorted(online, key=lambda d: str(d.get("owner") or d.get("user")).lower())
                    self.inbox.extend(got)
                self.ok = True
            except Exception as ex:
                self.ok = False
                logging.debug("Мышки коллег: %s", ex)
            finally:
                self._busy = False
        threading.Thread(target=work, daemon=True).start()

    def take_inbox(self):
        with self._lock:
            got, self.inbox = self.inbox, []
        return got

    def send(self, to_user, payload):
        def work():
            try:
                idir = os.path.join(PETS_DIR, "inbox", _pet_safe(to_user))
                os.makedirs(idir, exist_ok=True)
                fn = "%d_%s.json" % (int(time.time() * 1000), _pet_safe(self.me))
                tmp = os.path.join(idir, fn + ".tmp")
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(payload, f, ensure_ascii=False)
                os.replace(tmp, os.path.join(idir, fn))
            except Exception as ex:
                logging.debug("Мышки коллег: не отправилось: %s", ex)
        threading.Thread(target=work, daemon=True).start()


def _guest_meme(m):
    """Мем из письма гостьи → вид, понятный стикеру: ("img", путь) или ("text", (эмодзи, текст)).
    Старые версии MAoS присылают просто [эмодзи, текст]."""
    try:
        if isinstance(m, (list, tuple)) and len(m) == 2:
            if m[0] == "img" and isinstance(m[1], str) and os.path.exists(m[1]):
                return ("img", m[1])
            if m[0] == "text" and isinstance(m[1], (list, tuple)) and len(m[1]) == 2:
                return ("text", (str(m[1][0]), str(m[1][1])))
            if m[0] not in ("img", "text"):
                return ("text", (str(m[0]), str(m[1])))
    except Exception:
        pass
    return ("text", tuple(random.choice(PET_TEXT_MEMES)))


class PetGuest(QWidget):
    """Мышка коллеги в гостях: заходит с края, здоровается, оставляет
    подарок и уходит. Рисуется своей внешностью и с табличкой-именем."""
    W, H = 150, 104

    def __init__(self, host, visit):
        super().__init__(host.win)
        self.host = host
        self.win = host.win
        self.v = visit
        self.look = pet_look_clean(visit.get("look"))
        self.pname = (visit.get("pet") or "Мышка")[:20]
        self.owner = (visit.get("owner") or visit.get("from") or "коллега")[:24]
        self.setFixedSize(self.W, self.H)
        self.bubble = PetBubble(self.win)
        self.side = random.choice([-1, 1])
        W = self.win.width()
        self.x = W + 60.0 if self.side > 0 else -60.0
        self.face = -self.side
        self.y = host._floor()
        self.t = 0.0
        self.st = "walk"
        self.state_t = 0.0
        self.phase = "in"
        self.tx = max(host._bounds()[0] + 40, min(host._bounds()[1] - 40, host.x + 80 * self.side))
        self.hearts = 0
        self._last = time.time()
        # мем — на хвосте, как у своего питомца (а не просто фразой)
        self.sticker = None
        self.meme_secs = 4.5
        if visit.get("kind") == "meme":
            self.meme = _guest_meme(visit.get("meme"))
            try:
                st = PetMemeSticker(self.win, self.meme)
                st.dismissed.connect(self._meme_dismissed)
                st.open_requested.connect(lambda m=self.meme: host.open_meme(m))
                self.sticker = st
                sw = st.card.width()
                W = self.win.width()
                # встаём так, чтобы стикер позади поместился в окно
                if self.side > 0:
                    self.tx = min(self.tx, W - 50 - sw)
                else:
                    self.tx = max(self.tx, 50 + sw)
                self.meme_secs = 30.0 if self.meme[0] == "img" else min(70.0, 22.0 + len(self.meme[1][1]) * 0.4)
            except Exception as e:
                logging.debug("гость: мем: %s", e)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("%s — мышка %s" % (self.pname, self.owner))
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        self._place()
        self.show()
        self.raise_()

    def _alt(self):
        """Пчёлка-гостья порхает чуть над полом."""
        if self.look.get("species") == "bee" and self.sticker is None:
            return 26 + math.sin(self.t * 3) * 4
        return 0.0

    def _place(self):
        self.move(int(self.x - self.W / 2), int(self.y - self.H + 22 - self._alt()))

    def anchor(self):
        return QPoint(int(self.x), int(self.y - 62 - self._alt()))

    def tail_tip(self):
        sp, f = self.look.get("species"), self.face
        dx, dy = {"owl": (20, 7), "fox": (44, 22), "bee": (22, 13)}.get(sp, (47, 15))
        return QPointF(self.x - dx * f, self.y - dy - self._alt())

    def _meme_dismissed(self):
        st, self.sticker = self.sticker, None
        if st is not None:
            st.deleteLater()
        if self.phase in ("greet", "gift"):
            self.phase = "stay"; self.st = "idle"; self.state_t = 2.5

    def say(self, text, secs=3.0):
        self.bubble.say(text, self.anchor(), secs)

    def _tick(self):
        now = time.time()
        dt = min(0.05, now - self._last)
        self._last = now
        self.t += dt
        self.state_t += dt
        host = self.host
        if self.phase in ("in", "out"):
            spd = 95.0 if self.phase == "in" else 120.0
            d = self.tx - self.x
            if abs(d) < 3:
                self.x = self.tx
                if self.phase == "in":
                    self.phase = "greet"; self.st = "wave"; self.state_t = 0.0
                    self.face = 1 if host.x > self.x else -1
                    self._greet()
                else:
                    self.close_guest()
                    return
            else:
                self.face = 1 if d > 0 else -1
                self.x += max(-spd * dt, min(spd * dt, d))
        elif self.phase == "greet":
            if self.state_t > 2.4:
                self.phase = "gift"; self.st = "present"; self.state_t = 0.0
                self._gift()
        elif self.phase == "gift":
            if self.state_t > (self.meme_secs if self.v.get("kind") == "meme" else
                               9.0 if self.v.get("kind") == "note" else 4.5):
                self.phase = "stay"; self.st = "idle"; self.state_t = 0.0
        elif self.phase == "stay":
            if self.state_t > 4.0:
                self.say(random.choice(["ну, я пошла 👋", "пока-пока!", "мне пора, %s ждёт" % self.owner]), 2.0)
                self.phase = "out"; self.st = "walk"
                extra = 80.0 + (self.sticker.card.width() if self.sticker is not None else 0.0)
                self.tx = self.win.width() + extra if self.side > 0 else -extra
        if self.st == "wave" and self.state_t > 2.0:
            self.st = "idle"
        self.y = host._floor()
        self._place()
        if self.sticker is not None:                  # мем держится за хвост гостьи
            try:
                self.sticker.side = self.face
                self.sticker.attach_to(self.tail_tip(), host._floor())
                self.sticker.raise_()
            except RuntimeError:
                self.sticker = None
        self.bubble.check()
        if self.bubble.isVisible():
            self.bubble.follow(self.anchor())
        self.update()

    def _greet(self):
        kind = self.v.get("kind")
        text = self.v.get("text") or random.choice(PET_VISIT_HELLO).format(owner=self.owner)
        if kind == "note":
            text = "%s: «%s»" % (self.owner, text)
        if kind != "meme":
            self.say(text, 5.0 if kind == "note" else 3.2)
        host = self.host
        if host._free():
            host.target_x = None
            host._set("idle")
            host.face = 1 if self.x > host.x else -1
            QTimer.singleShot(700, lambda: host.say(random.choice(PET_GUEST_HOST).format(pet=self.pname), 1.4))
        for _ in range(3):
            host.fx.add("heart", (self.x + host.x) / 2 + random.uniform(-10, 10), self.y - 50,
                        vy=-50, life=1.2, size=0.9)

    def _gift(self):
        kind = self.v.get("kind")
        host = self.host
        if kind == "cheese":
            self.say("принесла вам сыр! 🧀", 2.6)
            if host.cheese is None:
                host.cheese = [self.x + 24 * self.face, self.y - 30, 0.0, False]
                host._tease_cheese = False
        elif kind == "meme":
            if self.sticker is not None:
                self.say(random.choice(["%s передаёт мем 🖼", "мем от %s — свежий!", "%s сказал(а), тебе зайдёт 😄"])
                         % self.owner, 3.0)
            else:                                     # стикер не создался — хотя бы текстом
                m = getattr(self, "meme", None) or ("text", random.choice(PET_TEXT_MEMES))
                self.say("%s %s" % tuple(m[1]) if m[0] == "text" else "🖼 мем от %s" % self.owner, 9.0)
        elif kind == "note":
            pass
        else:
            self.say(random.choice(["хорошего дня! ☀", "не скучайте 💕", "работайте, работайте 😼"]), 2.6)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.hearts += 1
            self.st = "pet"; self.state_t = 0.0
            self.host.fx.add("heart", self.x, self.y - 56, vy=-55, life=1.1)
            if self.hearts in (1, 4):
                self.say(random.choice(["мрр 💕", "ой, приятно!", "у тебя тёплые руки", "расскажу {o}, как тут хорошо"])
                         .format(o=self.owner), 1.8)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.save()
        p.translate(self.W / 2.0, self.H - 22.0)
        if self.face < 0:
            p.scale(-1, 1)
        st = self.st if self.st != "walk" else "walk"
        pet_draw_figure(p, st, self.t, self.look, state_t=self.state_t)
        p.restore()
        # табличка с именем
        f = QFont(self.font()); f.setPixelSize(10); f.setBold(True)
        p.setFont(f)
        txt = "%s · %s" % (self.pname, self.owner)
        fm = QFontMetrics(f)
        tw = min(self.W - 4, fm.horizontalAdvance(txt) + 12)
        r = QRectF((self.W - tw) / 2, self.H - 18, tw, 15)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(15, 23, 42, 200))
        p.drawRoundedRect(r, 7, 7)
        p.setPen(RawQColor(226, 232, 240))
        p.drawText(r, Qt.AlignCenter, fm.elidedText(txt, Qt.ElideRight, int(tw - 8)))
        p.end()

    def close_guest(self):
        self.timer.stop()
        if self.sticker is not None:
            try:
                self.sticker.deleteLater()
            except RuntimeError:
                pass
            self.sticker = None
        try:
            self.bubble.hide(); self.bubble.deleteLater()
        except RuntimeError:
            pass
        if self.host.guest is self:
            self.host.guest = None
        self.hide()
        self.deleteLater()


# ═════════════════════════════════════════════════════════════════════
#  СПРАВКА (F1, кнопка «❓» в шапке, Ctrl+K → «справка»)
# ═════════════════════════════════════════════════════════════════════
# Картинки — живые снимки вкладок самого MAoS в текущей теме, с
# пронумерованными выносками. Поэтому они не устаревают после обновлений.
#
# Статья: id, group, title, tab (часть подписи вкладки или None),
#   scope ("page" — снимок вкладки, "window" — всё окно, "header" — шапка),
#   callouts [(как найти виджет, подпись)], body (HTML; {shot} — снимок с
#   легендой, {pic:<id>} — нарисованная картинка).
# Как найти виджет: "текст кнопки/надписи", "ph:плейсхолдер", "obj:атрибут окна".

HELP_GROUPS = ["Начало работы", "Вкладки", "Шапка окна", "Настройки", "Мышка-питомец", "Вопросы и ответы"]


def _kbd(k):
    return ('<span style="background-color:#1e2130;color:#e2e8f0;font-family:Consolas,monospace;">'
            '&nbsp;%s&nbsp;</span>' % k)


def _tip(text, icon="💡", bg="#172033"):
    return ('<table width="100%%" cellpadding="10" cellspacing="0" bgcolor="%s" '
            'style="margin-top:8px;margin-bottom:8px;"><tr><td width="26" valign="top">%s</td>'
            '<td>%s</td></tr></table>' % (bg, icon, text))


def _warn(text):
    return _tip(text, "⚠️", "#2a1d12")


def _go(tab, text=None):
    return '<a href="tab:%s">%s →</a>' % (tab, text or "Открыть вкладку «%s»" % tab)


def _see(aid, text):
    return '<a href="help:%s">%s</a>' % (aid, text)


K = _kbd
HELP_ARTICLES = [
    # ── Начало работы ────────────────────────────────────────────────
    dict(id="start", group="Начало работы", title="Что такое MAoS", icon="👋", scope="window",
         callouts=[("obj:shop_input", "Поле «Магазин» — с него начинается почти всё"),
                   ("obj:sip_toggle_btn", "АОН 📞: при звонке магазина в MicroSIP сам открывает карточку"),
                   ("obj:_line_btn", "Линия — кто из агентов сейчас на телефоне"),
                   ("obj:_help_btn", "Эта справка (или клавиша F1)"),
                   ("obj:settings_btn", "Настройки, там же — 🏆 достижения"),
                   ("obj:_sidebar_widget", "Вкладки. Порядок можно менять перетаскиванием")],
         body="""
<h1>👋 MAoS — Manager Assist of Support</h1>
<p>MAoS собирает в одном окне всё, что нужно поддержке магазинов: карточку магазина,
пинг и сканер сети, подключение к ПК, роутеры, видеорегистраторы, SQL-помощник по
ошибкам приёмки, отбивки (готовые ответы) и заявки SD.</p>
{shot}
<h2>Как обычно работаешь</h2>
<ol>
<li>Вводишь номер магазина в поле <b>«Магазин»</b> и жмёшь %(enter)s.</li>
<li>Открывается карточка: адрес, директор, контакты, кассы, сетевые реквизиты.</li>
<li>Дальше — на нужную вкладку: %(ping)s пинг, %(rms)s ПК, %(scan)s сканер. Номер
магазина уже подставлен.</li>
</ol>
%(tip)s
<p>Шапка специально короткая: подключение к ПК — %(rms2)s, проблемные магазины —
%(k)s → «проблемные», достижения — в настройках.</p>
<p>Дальше: %(a1)s · %(a2)s · %(a3)s</p>
""" % dict(enter=K("Enter"), ping=K("Ctrl+E"), rms=K("Ctrl+R"), scan=K("Ctrl+T"),
           rms2=K("Ctrl+R"), k=K("Ctrl+K"),
           tip=_tip("Нажми %s в любой момент — откроется справка по вкладке, на которой ты сейчас." % K("F1")),
           a1=_see("shop", "поле «Магазин»"), a2=_see("keys", "горячие клавиши"),
           a3=_see("palette", "командная строка Ctrl+K"))),

    dict(id="shop", group="Начало работы", title="Поле «Магазин»", icon="🔎", scope="header",
         callouts=[("obj:shop_input", "Номер магазина. Несколько — через пробел")],
         body="""
<h1>🔎 Поле «Магазин»</h1>
{shot}
<p>Введи номер магазина и нажми %(enter)s. Что произойдёт дальше — решаешь в
<b>Настройки → Поведение</b>:</p>
<ul>
<li><b>Только открыть карточку</b>;</li>
<li><b>Карточка + пинг</b> — сразу видно, жив ли магазин;</li>
<li><b>Карточка + пинг + сканирование сети</b> — полный осмотр одним нажатием.</li>
</ul>
<p>Номер сразу подхватывают все вкладки и горячие клавиши (%(r)s — RMS к ПК этого магазина):
пинг (<code>rt12345</code>), ПК (<code>tp12345-1</code>),
видеорегистратор (<code>vr12345.kari.com</code>), роутер, SQL.</p>
<p><b>Несколько магазинов через пробел</b> — например <code>11987 12001 12345</code>.
Сканер тогда пройдёт по всем по очереди (мультискан).</p>
%(tip)s
""" % dict(enter=K("Enter"), r=K("Ctrl+R"),
           tip=_tip("Первый клик по полю выделяет весь номер — можно сразу печатать новый. "
                    "Второй клик снимает выделение."))),

    dict(id="keys", group="Начало работы", title="Горячие клавиши", icon="⌨️", body="""
<h1>⌨️ Горячие клавиши</h1>
<table cellpadding="7" cellspacing="0" width="100%%">
<tr bgcolor="#1a1f2e"><td width="150">%(f1)s</td><td>Справка по текущей вкладке</td></tr>
<tr><td>%(k)s</td><td>Командная строка: магазин, IP, вкладка или действие — %(pal)s</td></tr>
<tr bgcolor="#1a1f2e"><td>%(e)s</td><td>Пинг текущего магазина</td></tr>
<tr><td>%(r)s</td><td>Подключиться к ПК магазина (RMS)</td></tr>
<tr bgcolor="#1a1f2e"><td>%(t)s</td><td>Сканировать сеть магазина</td></tr>
<tr><td>%(g)s</td><td>Отбивки</td></tr>
<tr bgcolor="#1a1f2e"><td>%(s)s</td><td>SQL-помощник</td></tr>
<tr><td>%(o)s</td><td>Скрыть оверлей «Линии»</td></tr>
<tr bgcolor="#1a1f2e"><td>%(en)s</td><td>В поле «Магазин» — открыть карточку</td></tr>
<tr><td>%(esc)s</td><td>Закрыть панель, окно, мини-игру</td></tr>
</table>
%(tip)s
""" % dict(f1=K("F1"), k=K("Ctrl+K"), e=K("Ctrl+E"), r=K("Ctrl+R"), t=K("Ctrl+T"), g=K("Ctrl+G"),
           s=K("Ctrl+S"), o=K("Ctrl+O"), en=K("Enter"), esc=K("Esc"), pal=_see("palette", "подробнее"),
           tip=_tip("Свои глобальные сочетания — которые печатают текст или жмут клавиши в любой "
                    "программе — делаются на вкладке %s." % _see("hotkeys", "«Хоткеи»")))),

    dict(id="palette", group="Начало работы", title="Командная строка Ctrl+K", icon="⚡", body="""
<h1>⚡ Командная строка %(k)s</h1>
<p>Одно поле для всего. Нажми %(k)s и начни печатать:</p>
<ul>
<li><b>номер магазина</b> — откроется карточка, рядом предложит пинг, RMS, сканер;</li>
<li><b>IP-адрес или имя</b> — пинг или непрерывный пинг;</li>
<li><b>название вкладки</b> — «пинг», «sql», «видео»… — перейти;</li>
<li><b>действие</b> — «письмо», «хронология», «комментарии», «диагностика»,
«проблемные» (магазины, где чаще всего пропадала связь), «тетрис», «справка».</li>
</ul>
<p>Последние команды запоминаются и стоят наверху списка. %(up)s / %(dn)s — выбор,
%(en)s — выполнить.</p>
""" % dict(k=K("Ctrl+K"), up=K("↑"), dn=K("↓"), en=K("Enter"))),

    # ── Вкладки ──────────────────────────────────────────────────────
    dict(id="card", group="Вкладки", title="Карточка магазина", icon="🏪", tab="Карточка",
         callouts=[("🔄  Обновить", "Перезагрузить карточку"),
                   ("💬  Комментарии", "Заметки коллег по магазину — видны всем"),
                   ("🕓  Хронология", "Комментарии, кто открывал и когда пропадала связь — одной лентой"),
                   ("🩺  Диагностика", "Пинг всех адресов, порты роутера и готовый текст для заявки"),
                   ("✉  Письмо", "Письмо по шаблону — данные магазина подставятся сами")],
         body="""
<h1>🏪 Карточка магазина</h1>
<p>Всё о магазине на одном экране. Данные берутся с портала магазинов
(<code>i.api.kari.com</code>), поэтому один раз укажи логин и пароль в
<b>Настройки → Авторизация</b>.</p>
{shot}
<h2>Что в карточке</h2>
<ul>
<li><b>Основная информация</b> — номер, подразделение, регион, адрес и <b>время в магазине</b>
(с учётом часового пояса).</li>
<li><b>Директор подразделения</b> и почта ДП, <b>контакты</b>. Рядом с телефоном — кнопка
«Позвонить через MicroSIP».</li>
<li><b>Кассы / ККМ / терминалы</b>: клик по кассе открывает ТестДрайвер Атол,
%(cc)s — пингует её.</li>
<li><b>🌐 Сетевые реквизиты</b> — IP, маска, шлюз и DNS из <code>shops_settings.xlsx</code>.</li>
<li>Любое значение копируется кликом по кнопке рядом.</li>
</ul>
<h2>Кнопки сверху</h2>
<p><b>Диагностика</b> пингует все адреса магазина (по 4 пакета), проверяет порты роутера
и собирает отчёт, который можно сразу вставить в заявку.
<b>Письмо</b> — шаблоны писем: «Кому», «Копия» и тема заполнятся сами; открыть можно в
почтовике Windows, Outlook или своей программе (кнопка «▾»).</p>
%(tip)s
<p>%(go)s</p>
""" % dict(cc=K("Ctrl+Click"),
           tip=_tip("Комментарии и хронология общие для всех: оставь заметку «роутер меняли 12.12» — "
                    "следующий, кто откроет магазин, её увидит."),
           go=_go("Карточка"))),

    dict(id="ping", group="Вкладки", title="Пинг", icon="📡", tab="Пинг",
         callouts=[("Пинг rt", "4 пакета до роутера магазина"),
                   ("Непрерывный пинг", "Пинг без остановки (как ping -t)"),
                   ("ph:Введи IP или hostname", "Любой IP или имя вручную"),
                   ("🏠 Внутренний", "Внутренний адрес магазина"),
                   ("🌐 Внешний", "Внешний адрес (провайдера)"),
                   ("Нет активных пингов", "Здесь появятся вкладки запущенных пингов")],
         body="""
<h1>📡 Пинг</h1>
{shot}
<p>Номер из поля «Магазин» подставляется сам: кнопки уже называются «Пинг rt12345».
Можно пинговать и любой адрес вручную.</p>
<ul>
<li>Каждый пинг открывается отдельной вкладкой — можно держать несколько сразу.</li>
<li>Цвет вкладки показывает состояние: зелёный — отвечает, красный — пакеты теряются.</li>
<li>Внизу — статистика: отправлено, получено, потери.</li>
</ul>
%(tip)s
<p>%(go)s</p>
""" % dict(tip=_tip("Если пинг не отвечает около 8 секунд, мышка-питомец заметит это даже на другой "
                    "вкладке и позовёт сюда."), go=_go("Пинг"))),

    dict(id="scan", group="Вкладки", title="Сканер сети", icon="🔭", tab="Сканер",
         callouts=[("🔭", "Запустить проход по сети магазина"),
                   ("⏹  Остановить", "Остановить")],
         body="""
<h1>🔭 Сканер сети</h1>
{shot}
<p>Проходит по всей подсети магазина (адреса 1–254) и показывает, кто отвечает:
ПК, кассы, регистраторы, принтеры. Диапазон определяется по номеру магазина сам.</p>
<ul>
<li>У найденных устройств — быстрые действия: открыть в браузере, SSH.</li>
<li><b>Мультискан:</b> введи в поле «Магазин» несколько номеров через пробел — сканер
пройдёт по всем и покажет итог по каждому.</li>
</ul>
<p>Запустить можно и из любого места: %(t)s. %(go)s</p>
""" % dict(t=K("Ctrl+T"), go=_go("Сканер"))),

    dict(id="pc", group="Вкладки", title="ПК магазина", icon="🖥️", tab="ПК",
         callouts=[("🖥️  Подключиться", "Подключение по RMS"),
                   ("📄  Логи Cubic", "Логи кассовой программы Cubic с ПК магазина"),
                   ("🔧  Диагностика", "Проверить, доступен ли WinRM на ПК")],
         body="""
<h1>🖥️ ПК магазина</h1>
{shot}
<p>Показывает имя ПК (<code>tp12345-1</code>), его IP и состояние — доступен или нет.</p>
<ul>
<li><b>Подключиться</b> — RMS к ПК магазина (то же самое — %(r)s из любой вкладки).</li>
<li><b>Пинг / Стоп пинга</b> — постоянный пинг ПК со статистикой потерь.</li>
<li><b>Логи Cubic</b> — открыть и обновлять логи кассовой программы прямо отсюда.</li>
<li><b>Диагностика</b> — проверить WinRM, если удалённые команды не проходят.</li>
</ul>
<p>%(go)s</p>
""" % dict(r=K("Ctrl+R"), go=_go("ПК"))),

    dict(id="otbivki", group="Вкладки", title="Отбивки", icon="📋", tab="Отбивки",
         callouts=[("ph:Поиск по названию", "Поиск по названию и тексту"),
                   ("👤  Личные", "Твои отбивки — видишь только ты"),
                   ("🌐  Общие", "Общие — опубликованные для всех"),
                   ("📤  Экспорт", "Сохранить все отбивки в ZIP"),
                   ("📥  Импорт", "Загрузить отбивки из ZIP"),
                   ("🌐  Поделиться всеми", "Опубликовать все свои отбивки в общие")],
         body="""
<h1>📋 Отбивки</h1>
<p>Готовые тексты ответов: инструкции для магазинов, шаблоны сообщений, памятки. Кликнул —
скопировал — вставил в чат.</p>
{shot}
<ul>
<li><b>Личные</b> и <b>Общие</b>. Свою отбивку можно опубликовать — она появится у всех
(«✓ Опубликовано»).</li>
<li>Категории — чтобы не искать среди сотни отбивок.</li>
<li>В текст можно вставлять <b>картинки</b> (%(cv)s прямо из буфера или перетаскиванием),
красить текст и фон, прикреплять <b>PDF</b>.</li>
<li>Отбивку можно сохранить в PDF, а все сразу — в ZIP и перенести на другой ПК.</li>
<li>«Из TXT» — сделать отбивку из текстового файла.</li>
</ul>
%(tip)s
<p>%(go)s</p>
""" % dict(cv=K("Ctrl+V"),
           tip=_tip("Кнопка «☀ Белый фон» в редакторе показывает, как текст будет выглядеть "
                    "на светлом фоне у получателя."), go=_go("Отбивки"))),

    dict(id="sql", group="Вкладки", title="SQL-помощник", icon="🗄️", tab="SQL",
         callouts=[("📦  Приёмка", "Ошибки приёмки"),
                   ("🔄  Переброска", "Ошибки переброски"),
                   ("🚚  Вывоз", "Ошибки вывоза"),
                   ("▶  Выполнить", "Найти ошибку"),
                   ("⚙️  Редактировать решения", "Свои решения к тексту ошибок")],
         body="""
<h1>🗄️ SQL-помощник по ошибкам</h1>
<p>Находит ошибку операции в базе и сразу подсказывает, что с ней делать.
Нужен адрес SQL-сервера в <b>Настройки → Авторизация</b>.</p>
{shot}
<ol>
<li>Выбери тип: <b>Приёмка</b>, <b>Переброска</b> или <b>Вывоз</b>.</li>
<li>Введи номера. Приёмку можно искать по маршруту и магазину, по номеру заказа
(AcceptanceId) или по штрихкоду короба.</li>
<li>Нажми <b>Выполнить</b>: увидишь текст ошибки и <b>💡 Решение</b>.</li>
</ol>
<p>Решения — это пары «кусок текста ошибки → что делать». Их можно дополнять кнопкой
<b>Редактировать решения</b>: нашёл новый случай — добавь, в следующий раз помощник
подскажет сам.</p>
%(tip)s
<p>%(go)s</p>
""" % dict(tip=_tip("Запросы только читают данные — ничего в базе помощник не меняет."),
           go=_go("SQL"))),

    dict(id="dvr", group="Вкладки", title="Видеорегистраторы", icon="📷", tab="Видеореги",
         callouts=[("🔴  Живое видео", "Камеры в реальном времени"),
                   ("📼  Архив", "Поиск и просмотр записей"),
                   ("▶  Подключить", "Подключиться к регистратору"),
                   ("Субпоток", "Облегчённый поток — для сетки на 16 камер"),
                   ("📋 Журнал подбора", "Что пробовал MAoS при подключении")],
         body="""
<h1>📷 Видеорегистраторы</h1>
{shot}
<p>Адрес <code>vr12345.kari.com</code> подставляется из поля «Магазин». Тип регистратора
(Hikvision, Dahua, XM-клоны) MAoS определяет сам при подключении — выбирать ничего не нужно.</p>
<p><b>Несколько регистраторов в магазине</b> — список «Рег.»:</p>
<table cellspacing="0" cellpadding="4" border="1" style="border-collapse:collapse;">
<tr><th>Рег.</th><th>Адрес</th><th>RTSP</th><th>XM (DVRIP)</th></tr>
<tr><td>1</td><td><code>vr12345.kari.com</code></td><td>554</td><td>8000 / 34567</td></tr>
<tr><td>2</td><td><code>vr12345-2.kari.com</code></td><td>1024</td><td>8001</td></tr>
<tr><td>3</td><td><code>vr12345-3.kari.com</code></td><td>1025</td><td>8002</td></tr>
</table>
<p><b>XM / NETSurveillance / Web Viewer без RTSP.</b> Если порт RTSP закрыт, MAoS подключается по
родному протоколу XM (DVRIP) на порт из таблицы. Видео и архив работают, звука в этом режиме пока нет.</p>
<p><b>Скорость.</b> При первом подключении MAoS одновременно смотрит порты, веб-страницу и пробует вход
по XM; найденный способ запоминается, и в следующий раз подключение почти мгновенное.
Если XM ответил «неверный пароль» или «учётная запись заблокирована» — MAoS сразу останавливается,
чтобы лишними попытками не продлить блокировку.</p>
<h2>Живое видео</h2>
<ul>
<li>Сетка 1 / 4 / 9 / 16 камер, выбор FPS.</li>
<li><b>Субпоток</b> — меньше нагрузка на канал магазина; для 16 камер — обязательно.</li>
<li>Звук с первой камеры, двойной клик — камера на весь экран.</li>
</ul>
<h2>Архив</h2>
<ul>
<li>Выбери канал, дату и время → <b>Найти записи</b>.</li>
<li>Если не находит — <b>Проверить порты</b>: MAoS покажет, какие протоколы открыты.</li>
</ul>
%(tip)s
<p>%(go)s</p>
""" % dict(tip=_tip("Не подключается? Открой «📋 Журнал подбора» — там видно, какие адреса "
                    "проверялись и что ответил регистратор (пароль скрыт)."),
           go=_go("Видеореги"))),

    dict(id="routers", group="Вкладки", title="Роутеры", icon="📶", tab="Роутеры",
         callouts=[("🌐  Открыть в браузере", "Веб-интерфейс роутера"),
                   ("🔑  Войти", "Логин и пароль роутера"),
                   ("⚙️  Конфиги", "Собрать конфиг по шаблону"),
                   ("🔧  Winbox", "MikroTik — открыть в Winbox"),
                   ("⚡  Перезагрузить роутер", "Перезагрузка")],
         body="""
<h1>📶 Роутеры</h1>
{shot}
<p>MAoS определяет тип роутера магазина (Hongdian, MikroTik, ASUS…) и показывает:</p>
<ul>
<li><b>сетевые реквизиты</b> и текущий трафик ▲ Upload / ▼ Download;</li>
<li>кнопки: открыть веб-интерфейс, войти, перезагрузить;</li>
<li><b>Конфиги</b> — заполняешь номер магазина и логин/пароль VPN, MAoS собирает готовый
файл конфигурации по шаблону;</li>
<li><b>Winbox</b> — для MikroTik (путь к Winbox.exe — в <b>Настройки → Пути</b>).</li>
</ul>
%(w)s
<p>%(go)s</p>
""" % dict(w=_warn("Перезагрузка роутера оборвёт связь магазина на пару минут — кассы и ПК "
                   "на это время будут недоступны."), go=_go("Роутеры"))),

    dict(id="hotkeys", group="Вкладки", title="Хоткеи", icon="⌨️", tab="Хоткеи",
         callouts=[("➕  Добавить хоткей", "Новое сочетание")],
         body="""
<h1>⌨️ Хоткеи</h1>
<p>Свои глобальные сочетания клавиш — работают в <b>любой</b> программе, не только в MAoS.</p>
{shot}
<p>Хоткей — это цепочка шагов, которые выполняются по порядку:</p>
<ul>
<li><b>📝 Текст</b> — напечатать текст (кириллица работает);</li>
<li><b>⌨️ Клавиша</b> — нажать клавишу или сочетание;</li>
<li><b>⏱ Задержка</b> — подождать, пока программа успеет открыться.</li>
</ul>
<p>Сочетание может быть двойным, как в VS Code: «%(a)s, затем %(b)s».
Так хватит сочетаний на все шаблоны.</p>
%(tip)s
<p>%(go)s</p>
""" % dict(a=K("Ctrl+K"), b=K("Ctrl+D"),
           tip=_tip("Нужен хотя бы один модификатор — Ctrl, Alt, Shift или Win. Занятые системой "
                    "сочетания MAoS не даст назначить."), go=_go("Хоткеи"))),

    dict(id="games", group="Вкладки", title="Развлечения", icon="🎮", tab="Развлечения",
         callouts=[("Тетрис", "Классика с таблицей рекордов"),
                   ("Дурак онлайн", "Карты с коллегами по сети"),
                   ("АФК Герой", "Сражается сам, даже когда окно закрыто"),
                   ("Support Survivors", "Продержись смену под натиском тикетов"),
                   ("Скоропечать", "Тренажёр скорости печати")],
         body="""
<h1>🎮 Развлечения</h1>
<p>Небольшие игры на перерыв.</p>
{shot}
<ul>
<li><b>Тетрис</b> — с общей таблицей рекордов.</li>
<li><b>Дурак онлайн</b> — подкидной или переводной, на двоих, через сеть MAoS.</li>
<li><b>АФК Герой</b> — герой качается сам, даже пока окно закрыто; есть арена.</li>
<li><b>Support Survivors</b> — в духе Vampire Survivors, только вместо монстров тикеты.</li>
<li><b>Скоропечать</b> — тренажёр скорости печати: фразы саппорта, русские слова или English,
заезд на 30 секунд, минуту или две. Считает знаки в минуту и точность, показывает, на каких буквах
ошибаешься, рисует график прогресса. Результаты с точностью от 90%% попадают в общую таблицу рекордов.
Вставлять текст нельзя, Tab — начать заново.</li>
</ul>
%(tip)s
<p>%(go)s</p>
""" % dict(tip=_tip("А ещё мышка-питомец иногда сама зовёт поиграть — " + _see("pet_games", "в свои игры") + "."),
           go=_go("Развлечения"))),

    dict(id="admin", group="Вкладки", title="Админка", icon="🛡️", tab="Админка", admin=True,
         callouts=[("📊  Статистика", "Кто и как пользуется MAoS"),
                   ("📋  Общие отбивки", "Модерация общих отбивок"),
                   ("🧾  Логи пользователей", "Логи по каждому пользователю"),
                   ("👥  Модераторы", "Кому доступна админка"),
                   ("💥  Вылеты", "Сводка падений по crash.log"),
                   ("🛑  Выключатели", "Выключить функцию у всех")],
         body="""
<h1>🛡️ Админка</h1>
<p>Видна только администратору и модераторам.</p>
{shot}
<ul>
<li><b>Статистика</b> пользователей; <b>логи</b> каждого (<code>shop_monitor.log</code>,
<code>crash.log</code>).</li>
<li><b>Общие отбивки</b> — удалить любую, независимо от автора.</li>
<li><b>Вылеты</b> — где и у скольких падает MAoS, с примером дампа.</li>
<li><b>Выключатели</b> — выключить сломавшуюся функцию у всех; срабатывает примерно за 2 минуты.</li>
</ul>
"""),

    # ── Шапка окна ───────────────────────────────────────────────────
    dict(id="aon", group="Шапка окна", title="АОН и звонки MicroSIP", icon="📞", scope="header",
         callouts=[("obj:sip_toggle_btn", "АОН: 📞 — включён, 📵 на красном — выключен")],
         body="""
<h1>📞 АОН</h1>
{shot}
<p>Кнопка с трубкой в шапке. Когда АОН включён (📞), MAoS следит за окном входящего звонка MicroSIP. Позвонил магазин —
MAoS сам подставит его номер, откроет карточку, обновит пинг и ПК и выведет окно
поверх остальных. Пока снимаешь трубку, магазин уже на экране.</p>
<p>Нажми кнопку, чтобы выключить — она станет красной со значком 📵. Удобно на время обеда.
Наведи курсор — подсказка напомнит, в каком состоянии АОН.</p>
"""),

    dict(id="line", group="Шапка окна", title="Линия", icon="📋", scope="header",
         callouts=[("obj:_line_btn", "Окно «Линия»")],
         body="""
<h1>📋 Линия — активные агенты</h1>
{shot}
<p>Показывает, сколько агентов сейчас на линии и сколько из них в разговоре (данные АТС).
Можно включить маленький <b>оверлей</b> поверх всех окон — выбрать монитор и угол экрана.
Скрыть оверлей — %(o)s.</p>
""" % dict(o=K("Ctrl+O"))),

    dict(id="sd", group="Шапка окна", title="Заявки SD (Naumen)", icon="🎫", body="""
<h1>🎫 Заявки из SD</h1>
<p>MAoS читает Naumen SD <b>под твоей учёткой Windows</b> — так же, как браузер, без отдельного пароля.
Только чтение: заявки в SD MAoS не меняет.</p>
<h2>Как включить</h2>
<ol>
<li>⚙️ Настройки → <b>🎫 SD</b>.</li>
<li>В поле «Кто я в SD» — <b>Фамилия Имя</b>, как в SD, и <b>🔎 Найти себя</b>.</li>
<li>Готово: в шапке появится значок <b>🎫 N</b> — число твоих открытых заявок.</li>
</ol>
<h2>Что умеет</h2>
<ul>
<li><b>🎫 в шапке</b> — мои открытые заявки: номер, магазин, статус, срок. Красный значок — есть просроченные.
Двойной клик — заявка в SD, «🏪 Карточка магазина» — открыть магазин в MAoS.</li>
<li><b>В карточке магазина</b> внизу — блок «ЗАЯВКИ SD»: последние заявки магазина и число открытых.
Клик по строке — заявка в SD.</li>
<li><b>Уведомления</b> — новая заявка на тебе и закрытая заявка (в углу экрана). Закрытые считаются
в статистике и дневнике мышки — она за тебя радуется.</li>
</ul>
<h2>🔺 Эскалация</h2>
<p>Заявки на тебе в статусе <b>«Ожидание реакции подрядчика»</b>: если твой последний комментарий в заявке
старше 3 дней (а если комментариев нет — с перехода в этот статус), заявка помечается
<b>«🔺 Требуется эскалация»</b>, попадает в плитку «Эскалация» и раз в день напоминает о себе.
Если эскалировать не нужно — <b>«🙈 Не эскалировать»</b> на карточке заявки: она уйдёт в исключения
(вернуть — «↩ Следить снова»). Срок в днях и очистка исключений — в ⚙️ Настройки → 🎫 SD.</p>
<p><b>«✉ Эскалировать»</b> — письмо подрядчику «RE: Запрос ООО Кари …» с текстом «Уточните статус запроса».
Для M-Core: кому — levne@m-core.pro, в копии — наши и kuralimovall@m-core.pro. «Кому» можно поменять —
MAoS запомнит его для этой заявки.</p>
<h2>🧩 Через браузер — без второго входа</h2>
<p>SD пускает одну сессию на учётку, поэтому сам MAoS выбивал бы тебя из SD в браузере. Расширение-мост
решает это: MAoS берёт данные <b>через твою открытую вкладку SD</b> и сам не входит.</p>
<ol>
<li>⚙️ Настройки → 🎫 SD → <b>📦 Сохранить расширение…</b> — выбери папку.</li>
<li>В браузере открой <code>chrome://extensions</code> (Edge — <code>edge://extensions</code>,
Яндекс — <code>browser://extensions</code>), включи <b>«Режим разработчика»</b>.</li>
<li><b>«Загрузить распакованное»</b> → выбери сохранённую папку.</li>
<li>Открой SD во вкладке — в настройках статус станет 🟢.</li>
</ol>
<p>Когда вкладка SD закрыта, MAoS входит сам (и уступает браузеру, если ты откроешь SD).</p>
%(tip)s
""" % dict(tip=_tip("Не пускает под Windows? Впиши в настройках SD запасной логин и пароль SD — "
                    "пароль хранится зашифрованным только на этом ПК. «🔧 Проверить подключение» покажет, что работает."))),

    dict(id="achv", group="Настройки", title="Достижения и проблемные магазины", icon="🏆", body="""
<h1>🏆 Достижения</h1>
<p>Живут в <b>⚙️ Настройки → 🏆 Достижения</b>. За работу в MAoS выдаются достижения:
открытые карточки, подключения, пинги, игры, даже дружба с мышкой. Новое достижение
всплывает уведомлением в углу.</p>
<ul>
<li><b>«Мои»</b> — что уже есть и сколько процентов коллег это получили;</li>
<li><b>«Рейтинг»</b> — кто последним что-то получил.</li>
</ul>
<h1>📉 Проблемные магазины</h1>
<p>Магазины, у которых чаще всего пропадала связь, — по наблюдениям из открытых карточек
(хронологии). Открыть: %(k)s → «проблемные». Двойной клик по строке открывает магазин.</p>
""" % dict(k=K("Ctrl+K"))),

    dict(id="updates", group="Шапка окна", title="Обновления", icon="⬇", body="""
<h1>⬇ Обновления</h1>
<p>Когда выходит новая версия, под шапкой появляется зелёная полоса
«Обновление <i>старая версия</i> → <i>новая</i>» и что изменилось.</p>
<ul>
<li>Нажми <b>⬇ Обновить</b> — MAoS скачает новую версию с GitHub и перезапустится сам.</li>
<li>Если написано <b>«полная переустановка»</b> — обновляются и библиотеки, скачивается
архив целиком.</li>
<li>Скачать вручную — <b>Настройки → Загрузки</b>.</li>
</ul>
<p>Номер текущей версии — в правом нижнем углу окна.</p>
"""),

    # ── Настройки ────────────────────────────────────────────────────
    dict(id="settings", group="Настройки", title="Все настройки", icon="⚙️", body="""
<h1>⚙️ Настройки</h1>
<p>Кнопка <b>«⚙️ Настройки»</b> в шапке. Разделы:</p>
<table cellpadding="7" cellspacing="0" width="100%%">
<tr bgcolor="#1a1f2e"><td width="150"><b>🎨 Тема</b></td><td>Готовые темы, фон окна: свои
картинки и GIF или живые фоны — %(th)s</td></tr>
<tr><td><b>🖥 Интерфейс</b></td><td>Автозапуск с Windows, сворачивание в трей, анимации,
заставка, размер интерфейса (компактный, обычный, крупный — для слабовидящих) и размер текста</td></tr>
<tr bgcolor="#1a1f2e"><td><b>🐭 Питомец</b></td><td>Мышка — %(pet)s</td></tr>
<tr><td><b>🏆 Достижения</b></td><td>Мои достижения и рейтинг — %(ach)s</td></tr>
<tr><td><b>🖱 Поведение</b></td><td>Что делать по %(en)s в поле «Магазин»; таймауты пинга
и подключения к архиву</td></tr>
<tr bgcolor="#1a1f2e"><td><b>🔑 Авторизация</b></td><td>Логин и пароль портала магазинов
(нужны для карточки), SQL-сервер, логины роутеров</td></tr>
<tr><td><b>📁 Пути</b></td><td>Winbox, оверлей «Линии», прочие пути</td></tr>
<tr bgcolor="#1a1f2e"><td><b>⬇ Загрузки</b></td><td>Скачать MAoS вручную, страница релизов</td></tr>
</table>
%(w)s
""" % dict(th=_see("themes", "подробнее"), pet=_see("pet", "подробнее"), ach=_see("achv", "подробнее"), en=K("Enter"),
           w=_warn("Без логина и пароля портала в «Авторизации» карточка магазина не загрузится."))),

    dict(id="themes", group="Настройки", title="Темы и фон", icon="🎨", pic="themes", body="""
<h1>🎨 Темы и фон</h1>
<p>Готовые темы — в каждую уже вшит свой акцентный цвет:</p>
{pic:themes}
<ul>
<li><b>Фон окна:</b> своя картинка или GIF, либо один из живых фонов (снег, звёзды,
северное сияние, огоньки). Ползунок <b>«Затемнение»</b> — чтобы текст читался на любом фоне.</li>
<li><b>«Анимировать фон и мышку, когда MAoS в фоне»</b> — выключи, если хочешь, чтобы всё
замирало, пока ты в другом окне.</li>
</ul>
"""),

    # ── Мышка ────────────────────────────────────────────────────────
    dict(id="pet", group="Мышка-питомец", title="Мышка: знакомство", icon="🐭", body="""
<h1>🐭 Мышка-питомец</h1>
{pic:pet_states}
<p>Мышка живёт внизу окна MAoS: гуляет, спит, сидит на кнопках и иногда пакостит.</p>
<ul>
<li><b>Погладить</b> — поводи курсором по мышке туда-сюда.</li>
<li><b>Тык</b> — клик. <b>Двойной клик</b> — попросить мем.</li>
<li><b>Перетащить</b> — зажми и тащи; отпустишь — упадёт. Швырять её не надо — обидится.</li>
<li><b>Правый клик</b> — меню: сыр, мем, игры, дневник, гардероб, «в гости».</li>
</ul>
<p><b>🧀 Не перекармливай!</b> Каждый сыр чуть округляет мышку: штук восемь подряд — и она колобок,
медленно ходит и просит её катить. За несколько часов (быстрее, если бегает) худеет обратно.
Коллеги видят твою мышку такой же пухлой.</p>
<p>Мемы она приносит на хвосте: текстовые — большим стикером, картинки — из общей папки
мемов. Свои картинки туда может положить любой.</p>
<p>Ещё она радуется твоей работе (комментарий магазину, подключение к ПК), пугается окон
с ошибками и помнит, во сколько ты обычно приходишь.</p>
%(tip)s
""" % dict(tip=_tip("Мешает? В <b>Настройки → Питомец</b> её можно спрятать, сделать пакости реже "
                    "или совсем без них."))),

    dict(id="pet_rel", group="Мышка-питомец", title="Отношения и дневник", icon="💕", body="""
<h1>💕 Отношения</h1>
<p>Шкала от −100 до +100. Видно в настройках питомца и в заголовке меню по правому клику.</p>
<table cellpadding="7" cellspacing="0" width="100%%">
<tr bgcolor="#14281c"><td width="50%%"><b>Радуют</b><br>погладить · сыр · игры · твоя работа ·
задание дня · гости</td>
<td bgcolor="#2a1717"><b>Злят</b><br>мемы чаще трёх за 10 минут · схватить по дороге к сыру ·
швырять · трясти окно · тыкать, когда злая</td></tr>
</table>
<p>Чем хуже отношения — тем грубее фразы (мат только со звёздочками и только если включён),
тем чаще пакости и тем реже она даётся погладить. Без обид отношения сами потихоньку
налаживаются.</p>
<h1>📔 Дневник</h1>
<p>Каждый день мышка пишет, когда ты пришёл и ушёл, сколько работал, гладил, кормил и что
творил. В пятницу вечером сама показывает <b>итоги недели</b>. Открыть — правый клик →
«📔 Дневник мышки».</p>
"""),

    dict(id="pet_looks", group="Мышка-питомец", title="Гардероб, подарки, задания", icon="👗", body="""
<h1>👗 Гардероб</h1>
{pic:pet_looks}
<p><b>Настройки → Питомец → Гардероб</b>: кто (мышка, <b>сова 🦉</b>, <b>лисичка 🦊</b> или <b>пчёлка 🐝</b>), окрас,
шапка, вещь на шею, очки и размер. Сова, лисичка и <b>пчёлка 🐝</b> — тот же питомец в другом облике:
характер, отношения, дневник и игры общие. Сова вместо писка ухает и ест червячков 🐛, лисичка тявкает
и ест ягоды 🍓, пчёлка жужжит, ест мёд 🍯 и летает по всему окну (садится, когда ест или спит) —
во всех фразах, меню, играх и дневнике. От угощений все они полнеют. Под Новый год питомец сам надевает
колпак и шарф (если ничего не надето).</p>
<p>Часть вещей закрыта 🔒 — их мышка дарит сама:</p>
<ul>
<li><b>подарки</b> — при отношениях выше +80, не чаще раза в день;</li>
<li><b>юбилеи знакомства</b> — 7, 30, 50, 100 дней, год;</li>
<li><b>задания дня</b> — за каждые три выполненных.</li>
</ul>
<h1>📋 Задание дня</h1>
<p>Каждый день новое: одно про заботу («погладь меня 7 раз»), одно про работу («открой
10 карточек»). Прогресс — в меню по правому клику.</p>
<h1>☕ Распорядок</h1>
<p>Утром мышка сонная, после обеда ленивая, в пятницу весёлая. Через 2 часа работы без
перерыва напомнит размяться, в конце смены наденет рюкзачок и помашет лапкой. Время
настраивается.</p>
<h1>🌙 Ночная смена</h1>
<p><b>Настройки → Питомец → График → Ночной (20:00–08:00 по Москве)</b>. Питомец живёт по
московскому времени, даже если твой ПК в другом часовом поясе: в 20:00 бодр и встречает
смену, глубокой ночью бодрее всех, к 4 утра клюёт носом, в 8:00 провожает домой, а днём
ворчит, что пора спать. День в дневнике — это вся ночь целиком («ночь с пт на сб»),
итоги недели приходят в субботу утром. Все фразы тоже ночные: «доброй ночи» вместо
«доброго утра», «задание на ночь» вместо «задания дня», «этой ночью» вместо «сегодня».
Ночным специалистам особенно идёт сова.</p>
"""),

    dict(id="pet_games", group="Мышка-питомец", title="Игры с мышкой", icon="🎲", body="""
<h1>🎲 Игры с мышкой</h1>
<p>Иногда мышка сама предлагает поиграть — карточка-приглашение появится рядом с ней.
Или правый клик → «🎮 Поиграть».</p>
<table cellpadding="7" cellspacing="0" width="100%%">
<tr bgcolor="#1a1f2e"><td width="160"><b>🙈 Прятки</b></td><td>Прячется за кнопку или надпись
в <b>любой вкладке</b>. Окно при этом работает как обычно. Хвостик выглядывает, клики
подсказывают «тепло/холодно». Нашёл — кликни по укрытию.</td></tr>
<tr><td><b>⭕ Крестики-нолики</b></td><td>Против мышки. Иногда она ошибается.</td></tr>
<tr bgcolor="#1a1f2e"><td><b>🐭 Поймай мышку</b></td><td>Прыгает по окну — лови кликом.</td></tr>
<tr><td><b>🧀 Напёрстки</b></td><td>Под каким стаканчиком сыр?</td></tr>
<tr bgcolor="#1a1f2e"><td><b>🃏 Пары</b></td><td>Найди одинаковые карточки за меньшее число ходов.</td></tr>
<tr><td><b>🚩 Сапёр-сыр</b></td><td>Обойди мышеловки. ЛКМ — открыть, ПКМ — флажок, клик по
цифре — открыть соседей.</td></tr>
</table>
<p>Рекорды — в настройках питомца.</p>
"""),

    dict(id="pet_social", group="Мышка-питомец", title="Мышки коллег", icon="👋", body="""
<h1>👋 Мышки коллег</h1>
<p>Мышки видят друг друга через общую папку <code>Pets</code> на шаре MAoS.</p>
<ul>
<li>Иногда твоя мышка сама уходит в гости к коллеге, у которого тоже открыт MAoS,
а потом рассказывает, как сходила.</li>
<li>Гостья приходит в своём наряде и с табличкой «Пуся · Ваня»: здоровается, приносит
мем, сыр (твоя его съест) или записку. Её тоже можно погладить.</li>
<li>Отправить вручную: правый клик → <b>«👋 В гости»</b> → коллега → сходить, отнести сыр,
мем или <b>передать записку</b>.</li>
</ul>
<p>Как часто ходить, под каким именем тебя видят коллеги, и кто сейчас в сети — в
<b>Настройки → Питомец → Мышки коллег</b>.</p>
"""),

    # ── Вопросы и ответы ─────────────────────────────────────────────
    dict(id="faq", group="Вопросы и ответы", title="Частые вопросы", icon="❓", body="""
<h1>❓ Частые вопросы</h1>
<h3>Карточка не загружается</h3>
<p>Проверь логин и пароль портала в <b>Настройки → Авторизация</b>. Если написано
«Магазина нет в shops_settings.xlsx» — таблицу реквизитов давно не обновляли: в окне
реквизитов есть кнопка «Обновить копию сейчас» (нужен доступ к Z:\\IT).</p>
<h3>Пинг не идёт, а магазин работает</h3>
<p>Попробуй <b>🌐 Внешний</b> адрес вместо внутреннего — возможно, лёг только VPN.
Таймаут пинга можно увеличить в <b>Настройки → Поведение</b>.</p>
<h3>Камеры не показывают</h3>
<p>Включи <b>Субпоток</b> и уменьши сетку. Открой «📋 Журнал подбора» — там видно, на чём
спотыкается подключение. В архиве — «🔬 Проверить порты».</p>
<h3>Хоткей не срабатывает</h3>
<p>Сочетание может быть занято другой программой. Попробуй другое или двойное
(«Ctrl+K, затем Ctrl+D»).</p>
<h3>Как вернуть вкладки по порядку?</h3>
<p>Перетащи кнопки в боковом меню мышкой — порядок запоминается.</p>
<h3>Где мои отбивки и настройки?</h3>
<p>Рядом с MAoS.exe. Отбивки можно выгрузить в ZIP (<b>Отбивки → 📤 Экспорт</b>) и
загрузить на другом ПК.</p>
<h3>MAoS вылетел</h3>
<p>Причина пишется в <code>crash.log</code> рядом с программой. Админ видит сводку вылетов
у всех во вкладке «Админка».</p>
<h3>Мышка мешает работать</h3>
<p><b>Настройки → Питомец</b>: пакости «Никогда», игры «Не предлагать», мемы реже — или
сними галочку «Показывать мышку».</p>
"""),
]
HELP_BY_ID = {a["id"]: a for a in HELP_ARTICLES}
# какая статья открывается по F1 на какой вкладке
HELP_TAB_MAP = {"Карточка": "card", "Пинг": "ping", "Сканер": "scan", "ПК": "pc", "Отбивки": "otbivki",
                "SQL": "sql", "Видеореги": "dvr", "Развлечения": "games", "Роутеры": "routers",
                "Хоткеи": "hotkeys", "Админка": "admin"}


def _help_find(root, finder):
    """Ищет виджет: "текст", "ph:плейсхолдер", "obj:атрибут"."""
    if finder.startswith("obj:"):
        w = getattr(root, finder[4:], None)
        return w if isinstance(w, QWidget) and w.isVisible() else None
    best = None
    for w in root.findChildren(QWidget):
        try:
            if not w.isVisible():
                continue
            if finder.startswith("ph:"):
                if isinstance(w, QLineEdit) and finder[3:] in (w.placeholderText() or ""):
                    return w
                continue
            txt = w.text() if isinstance(w, (QPushButton, QLabel, QCheckBox, QRadioButton)) else ""
            if txt and finder in txt and not Qt.mightBeRichText(txt):
                if best is None or w.width() * w.height() < best.width() * best.height():
                    best = w
        except RuntimeError:
            continue
    return best


def help_shot(win, art, maxw=660):
    """Живой снимок вкладки/окна с выносками. Возвращает (QImage, [подписи]) или (None, [])."""
    st = getattr(win, "stack", None)
    scope = art.get("scope", "page")
    idx = None
    if art.get("tab") and st is not None:
        for label, wdg in getattr(win, "_tab_widgets", {}).items():
            if art["tab"] in label:
                idx = st.indexOf(wdg)
        if idx is None or idx < 0:
            return None, []
    cur = st.currentIndex() if st is not None else -1
    swap = idx is not None and idx != cur
    try:
        if swap:
            st.blockSignals(True)
            st.setCurrentIndex(idx)             # без перерисовки на экране: вернём до следующего кадра
        if scope == "page" and idx is not None:
            page = st.widget(idx)
            origin = page.mapTo(win, QPoint(0, 0))
            rect = QRect(origin, page.size())
            root = page
        elif scope == "header":
            rect = QRect(0, 0, win.width(), 46)
            root = win
        else:
            rect = win.rect()
            root = win
        pm = win.grab(rect)
        marks = []
        for finder, text in art.get("callouts", []):
            w = _help_find(root, finder)
            if w is None:
                continue
            r = QRect(w.mapTo(win, QPoint(0, 0)) - rect.topLeft(), w.size())
            if not r.intersects(QRect(QPoint(0, 0), rect.size())):
                continue
            marks.append((r, text))
    finally:
        if swap:
            st.setCurrentIndex(cur)
            st.blockSignals(False)
    if pm.isNull():
        return None, []
    k = min(1.0, maxw / float(max(1, pm.width())))
    img = pm.toImage().scaled(int(pm.width() * k), int(pm.height() * k), Qt.IgnoreAspectRatio,
                              Qt.SmoothTransformation).convertToFormat(QImage.Format_ARGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    acc = QColor("#3b82f6")
    f = QFont(); f.setPixelSize(12); f.setBold(True)
    p.setFont(f)
    legend = []
    for n, (r, text) in enumerate(marks, 1):
        rr = QRectF(r.x() * k, r.y() * k, r.width() * k, r.height() * k).adjusted(-2, -2, 2, 2)
        p.setPen(QPen(acc, 2))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rr, 5, 5)
        c = QPointF(max(11.0, min(img.width() - 11.0, rr.left())), max(11.0, min(img.height() - 11.0, rr.top())))
        p.setPen(QPen(RawQColor(255, 255, 255), 2))
        p.setBrush(acc)
        p.drawEllipse(c, 10, 10)
        p.setPen(RawQColor(255, 255, 255))
        p.drawText(QRectF(c.x() - 10, c.y() - 10, 20, 20), Qt.AlignCenter, str(n))
        legend.append(text)
    p.setPen(QPen(RawQColor(255, 255, 255, 40), 1))
    p.setBrush(Qt.NoBrush)
    p.drawRect(QRectF(0.5, 0.5, img.width() - 1, img.height() - 1))
    p.end()
    return img, legend


def help_pic(kind, maxw=640):
    """Нарисованные картинки для статей про мышку и темы."""
    if kind == "pet_states":
        sts = [("idle", "гуляет", {}), ("pet", "её гладят", {}), ("sleep", "спит", {}),
               ("present", "принесла мем", {}), ("dizzy", "голова кругом", {}), ("wave", "машет", {})]
    elif kind == "pet_looks":
        sts = [("idle", "", {"fur": "ginger", "hat": "santa", "neck": "scarf"}),
               ("idle", "", {"fur": "black", "hat": "tophat", "neck": "bowtie", "face": "monocle"}),
               ("idle", "", {"fur": "white", "hat": "crown", "neck": "chain", "face": "sunglasses"}),
               ("idle", "", {"fur": "gray", "hat": "helmet", "neck": "badge", "face": "glasses"}),
               ("idle", "", {"species": "owl", "fur": "brown", "hat": "wizard", "neck": "medal"}),
               ("idle", "", {"species": "owl", "fur": "white", "hat": "santa", "neck": "scarf", "face": "glasses"}),
               ("idle", "", {"species": "fox", "fur": "ginger", "hat": "beanie", "neck": "scarf"}),
               ("idle", "", {"species": "bee", "fur": "ginger", "neck": "bowtie"})]
    elif kind == "themes":
        try:
            ids = [(t["id"], t["name"]) for t in _theme.THEMES]
        except Exception:
            ids = []
        cols = 4
        cw, ch = 150, 104
        rows = max(1, (len(ids) + cols - 1) // cols)
        img = QImage(cols * cw, rows * ch, QImage.Format_ARGB32)
        img.fill(Qt.transparent)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont(); f.setPixelSize(11); f.setBold(True)
        p.setFont(f)
        for i, (tid, name) in enumerate(ids):
            x, y = (i % cols) * cw, (i // cols) * ch
            try:
                p.drawPixmap(x + 6, y + 4, _theme.theme_preview(tid, cw - 12, 70))
            except Exception:
                pass
            p.setPen(QColor("#cbd5e1"))
            p.drawText(QRectF(x, y + 76, cw, 22), Qt.AlignCenter, name)
        p.end()
        return img
    else:
        return None
    cw, ch = 104, 104
    img = QImage(len(sts) * cw, ch, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    f = QFont(); f.setPixelSize(11)
    p.setFont(f)
    for i, (st, cap, look) in enumerate(sts):
        lk = dict(PET_LOOK_DEFAULT); lk.update(look)
        p.save()
        p.translate(i * cw + cw / 2 + 4, ch - (26 if cap else 12))
        p.scale(1.25, 1.25)
        pet_draw_figure(p, st, 0.4 + i * 0.37, lk, state_t=0.5, holding=(st == "present"))
        p.restore()
        if cap:
            p.setPen(QColor("#94a3b8"))
            p.drawText(QRectF(i * cw, ch - 20, cw, 18), Qt.AlignCenter, cap)
    p.end()
    return img

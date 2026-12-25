# -*- coding: utf-8 -*-
# MAoS · модуль «pet_mouse» — питомец: сама мышка/сова.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class PetMouse(QWidget):
    """Мышка-питомец. Координаты x,y — точка «лапок» в координатах окна."""

    W, H = 112, 86
    GRAV = 1500.0

    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.setFixedSize(self.W, self.H)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("background:transparent;")
        self.setMouseTracking(True)
        self.setCursor(QCursor(Qt.OpenHandCursor))
        self.setToolTip((win.config.get("pet_name") or "Мышка") + " 🐭\nГладь — води курсором туда-сюда\nПеретащи — бросишь, упадёт\n"
                        "Двойной клик — принести мем\nПравый клик — меню")
        self.fx = PetFx(win)
        self.fx.pet = self
        self.bubble = PetBubble(win)
        self.sticker = None            # стикер с мемом на хвосте
        self.loot = None               # украденная кнопка на хвосте
        self.loot_btn = None
        self.loot_until = 0.0
        self.dark = None
        self._spree = 0
        self.rel = float(win.config.get("pet_rel", 40.0))      # отношения −100…+100
        self._rel_dirty_t = 0.0
        self._rel_calm_t = time.time()
        self._meme_asks = []           # когда просили мемы (для «иди работай»)
        self._throws = []
        self._win_moves = []           # движения окна (для «трясёт окно»)
        self._last_win_move = None
        self._shake_cd = 0.0
        self._tease_cheese = False
        self.roll_ang = 0.0
        # упитанность: худеет сама со временем (в том числе пока MAoS был закрыт)
        hours = max(0.0, (time.time() - float(win.config.get("pet_fat_t", time.time()) or time.time())) / 3600.0)
        self.fat = max(0.0, float(win.config.get("pet_fat", 0.0) or 0.0) - PET_FAT_DECAY_H * hours)
        self._fat_saved = self.fat
        _PET_NIGHT[0] = win.config.get("pet_shift_mode", "day") == "night"
        _PET_SPECIES_NOW[0] = pet_look_clean(win.config.get("pet_look", {})).get("species", "mouse")
        self.diary = PetDiary()
        self.diary.touch(self.rel)
        self.diary_dlg = None
        self._work_t = {}              # когда последний раз реагировала на вид работы
        self._work_rel_t = {}
        self._work_say_t = 0.0
        self._work_log = []            # время рабочих действий (для «в ударе»)
        self._streak_t = 0.0
        self._err_t = 0.0
        # характер, подарки, коллеги
        now0 = time.time()
        self._backpack_until = 0.0
        self._sess_start = now0
        self._last_work = now0
        self._inactive_since = None
        self._break_t = now0
        self._late_t = 0.0
        self._life_t = 0.0
        self._day_key = None
        self._party_day = None
        self._return_cb = None
        self._pending_gift = False
        self._gift_roll_t = now0 + 600
        self._shop_said = set()
        self._ping_said = {}
        self.guest = None
        self._guest_q = []
        self._social = PetSocial(getpass.getuser())
        self._social_t = now0 - 55
        self._next_visit = now0 + self._visit_gap()
        self._visit_to = None
        _PET_HOOK[0] = self
        _pet_install_msgbox_hook()
        self.game = None               # идёт игра с мышкой
        self.invite = None             # приглашение поиграть
        self.next_play = time.time() + self._play_gap()
        self.sticker_until = 0.0
        self._return_empty = False
        self.viewer = None

        cfg = win.config
        self.name = cfg.get("pet_name") or pet_default_name(cfg)
        self.x = float(win.width() * 0.6)
        self.y = self._floor()
        self.vx = self.vy = 0.0
        self.face = -1                 # -1 — смотрит влево, 1 — вправо
        self.state = "idle"
        self.state_t = 0.0
        self.target_x = None
        self.speed = 70.0
        self.phase = 0.0               # фаза шагов
        self.blink = 0.0
        self.on_perch = None           # виджет, на котором сидит (грызёт)
        self.perch_dx = 0
        self.offscreen_until = 0.0
        self.fetch_side = 1
        self.fall_from = self.y
        self.next_think = time.time() + 4
        self.next_mischief = time.time() + self._mischief_gap()
        self.next_meme = time.time() + self._meme_gap()
        self.last_cursor = QCursor.pos()
        self.last_input = time.time()
        self.stroke = 0.0
        self.stroke_t = 0.0
        self.drag_off = None
        self.drag_moved = False
        self.press_pos = None
        self.drag_hist = []
        self.title_restore = None
        self.cheese = None             # [x, y, vy, landed]
        self.happy = 0.0
        self.paused = False

        self.memes = []                # пути к картинкам (из шары/своей папки)
        self._memes_loading = False
        self._seen = list(cfg.get("pet_seen_memes", []))[-300:]
        self._load_memes()

        self._last = time.time()
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)   # ровные кадры (обычный таймер Windows «плавает»)
        self.timer.timeout.connect(self._tick)
        self.timer.start(16)
        self._place()
        self.show(); self.raise_()

    # ── настройки ────────────────────────────────────────────────────
    def cfg(self, key, default=None):
        return self.win.config.get(key, default)

    def _mischief_gap(self):
        lvl = self.cfg("pet_mischief", "sometimes")
        base = {"rare": 600, "sometimes": 240, "often": 90}.get(lvl, 240)
        rel = getattr(self, "rel", 40.0)
        if rel < -60:
            base *= 0.4                  # в бешенстве — пакостит заметно чаще
        elif rel < -20:
            base *= 0.65
        return random.uniform(base * 0.6, base * 1.4)

    # ── отношения ────────────────────────────────────────────────────
    def rel_level(self):
        for lo, key, title in PET_REL_LEVELS:
            if self.rel >= lo:
                return key, title
        return "furious", PET_REL_LEVELS[-1][2]

    def rel_change(self, delta, reason=""):
        old_key = self.rel_level()[0]
        self.rel = max(-100.0, min(100.0, self.rel + delta))
        self.win.config["pet_rel"] = round(self.rel, 1)
        self._rel_dirty_t = time.time()
        if delta < 0:
            self._rel_calm_t = time.time()
            self.fx.add("text", self.x + random.uniform(-10, 10), self.y - 58, vx=0, vy=-30,
                        life=1.2, size=1.0, text="💢")
        elif delta >= 3:
            self.fx.add("heart", self.x, self.y - 54, vy=-50, life=1.0)
        sp = getattr(self.win, "_settings_panel", None)
        if sp is not None and hasattr(sp, "refresh_pet_rel"):
            try:
                sp.refresh_pet_rel(self.rel)
            except RuntimeError:
                pass
        new_key = self.rel_level()[0]
        if new_key != old_key and delta > 0 and new_key in ("neutral", "friend"):
            self.rel_say("makeup", 2.2)
        self._diary_rel(delta, reason, old_key, new_key)

    def _diary_rel(self, delta, reason, old_key, new_key):
        dia = getattr(self, "diary", None)
        if dia is None:
            return
        try:
            if reason == "тряска":
                dia.count("shaken"); dia.note("shake")
            elif reason == "мемы":
                dia.note("memes", merge=1800)
            elif reason == "сыр":
                if delta < 0:
                    dia.count("teased"); dia.note("tease")
                else:
                    dia.count("fed"); dia.note("fed", merge=1800)
            elif reason == "бросок":
                dia.count("thrown"); dia.note("throw")
            elif reason == "гладит" and delta >= 1:
                dia.count("petted"); dia.note("petted", merge=3600)
            order = ["furious", "angry", "neutral", "friend", "love"]
            if new_key != old_key:
                up = order.index(new_key) > order.index(old_key)
                if up and new_key in ("neutral", "friend") and old_key in ("angry", "furious", "neutral"):
                    dia.note("makeup", merge=0)
                elif up and new_key == "love":
                    dia.note("love", merge=0)
                elif not up and new_key == "angry":
                    dia.note("offend", merge=0)
                elif not up and new_key == "furious":
                    dia.note("furious", merge=0)
            dia.touch(self.rel)
        except Exception:
            pass

    # ── реакции на работу и ошибки ───────────────────────────────────
    def _can_react(self):
        return (self.isVisible() and self.game is None and self.invite is None
                and self.state not in ("drag", "fall", "jump", "offscreen", "hide", "roll",
                                       "sleep", "present"))

    def on_work(self, key, amount=1):
        info = PET_WORK.get(key)
        if info is None or not isinstance(amount, (int, float)) or isinstance(amount, bool):
            return
        now = time.time()
        self._last_work = now
        dia = self.diary
        n = dia.count("w_" + key, amount)
        if key == "cards_opened":
            if n == amount:
                dia.note("firstwork", merge=0)
            if self._shop_again():
                return
        elif key == "comments_posted":
            dia.note("comment", merge=1800)
        elif key == "pc_connected":
            dia.note("pc", merge=1800)
        elif key == "otb_shared":
            dia.note("share", merge=1800)
        elif key == "afk_opened":
            dia.note("afk", merge=1800)
        dia.touch(self.rel)
        if info["good"]:
            # работает — мемная обида проходит, отношения чуть растут
            if self._meme_asks:
                self._meme_asks.pop(0)
            if info["rel"] and now - self._work_rel_t.get(key, 0) > 60:
                self._work_rel_t[key] = now
                self.rel_change(info["rel"], "работа")
            if info["w"] >= 1:
                self._work_log = [t for t in self._work_log if now - t < 900] + [now]
                if len(self._work_log) >= 10 and now - self._streak_t > 3600:
                    self._streak_t = now
                    dia.note("streak", merge=0)
                    self.rel_change(+3, "работа")
                    if self.isVisible() and self.game is None and self.state not in ("offscreen", "hide", "drag"):
                        self.say(random.choice(PET_WORK_STREAK), 2.6)
                        if self.state not in ("jump", "fall", "roll"):
                            self._jump_in_place()
                        for _ in range(4):
                            self.fx.add("star", self.x + random.uniform(-16, 16), self.y - 40,
                                        vx=random.uniform(-60, 60), vy=random.uniform(-120, -60), life=0.9)
                        self._work_say_t = now
                    return
        if not self._can_react():
            return
        if now - self._work_say_t < 25 and key != "comments_posted":
            return
        if now - self._work_t.get(key, 0) < info["cd"] or random.random() > info["p"]:
            return
        self._work_t[key] = now
        self._work_say_t = now
        if not info["good"]:
            text = random.choice(info["say"]) if not self.angry() else \
                random.choice(["а работать кто будет?!", "опять отлыниваешь", "я всё запишу в дневник"])
            self.say(text, 2.4)
            self.face = 1 if self.win.width() / 2 > self.x else -1
            return
        if self.angry() or random.random() < 0.45 or key == "comments_posted" and random.random() < 0.6:
            text = self.tier_pick(PET_WORK_TIER, "work_meh")
        else:
            text = random.choice(info["say"])
        self.say(text, 2.4)
        if key == "comments_posted" and self.state in ("idle", "walk", "run", "pet"):
            self.target_x = None
            self._jump_in_place()
            if self.rel > 20:
                self.fx.add("heart", self.x, self.y - 54, vy=-50, life=1.0)

    def on_error(self, kind="error"):
        now = time.time()
        self.diary.count("errors")
        self.diary.note("error", merge=600)
        if now - self._err_t < 12 or not self._can_react():
            return
        self._err_t = now
        if self.state == "nibble" and self.on_perch is not None:
            self.fall()
        elif self.state not in ("jump", "fall"):
            self.target_x = None
            self.vy = -420; self.vx = 0
            self._set("jump")
        self.fx.add("text", self.x + 14 * self.face, self.y - 62, vx=0, vy=-40, life=1.0, size=1.2, text="❗")
        sw = PET_SWEAR["error"] if self.swear_on() else {}
        key = self.rel_level()[0]
        lst = PET_ERROR_PHRASES[key] + sw.get(key, [])
        self.say(random.choice(lst), 2.2)

    def _free(self):
        """Ничем не занята: стоит, спит или просто гуляет (не по делу)."""
        if self.game is not None or self.sticker is not None or self.loot is not None:
            return False
        if self.state in ("idle", "sleep", "pet", "boop"):
            return True
        return self.state == "walk" and getattr(self, "after_walk", None) is None

    # ═══ внешность ═══════════════════════════════════════════════════
    def look_now(self):
        look = pet_look_clean(self.cfg("pet_look", {}))
        unl = set(self.cfg("pet_unlocked", []) or [])
        for slot, _tab in PET_WARDROBE:
            how = pet_item_unlock(slot, look[slot])
            if how is not None and "%s:%s" % (slot, look[slot]) not in unl:
                look[slot] = PET_LOOK_DEFAULT[slot]          # закрытую вещь не надеть
        if look["hat"] == "none":
            if self._party_day == PetDiary.key_now():
                look["hat"] = "party"
            elif self.cfg("pet_seasonal", True) and pet_is_new_year():
                look["hat"] = "santa"
        if look["neck"] == "none" and self.cfg("pet_seasonal", True) and pet_is_new_year():
            look["neck"] = "scarf"
        if getattr(self, "fat", 0) > 0.01:
            look["fat"] = round(self.fat, 2)
        return look

    def unlock(self, how):
        """Открывает случайную закрытую вещь (сначала из своей категории).
        Возвращает (слот, ключ, название) или None, если открыто всё."""
        unl = list(self.cfg("pet_unlocked", []) or [])
        locked = [(slot, k, it[0], it[-1]) for slot, tab in PET_WARDROBE for k, it in tab.items()
                  if it[-1] is not None and "%s:%s" % (slot, k) not in unl]
        if not locked:
            return None
        pool = [x for x in locked if x[3] == how] or locked
        slot, k, name, _h = random.choice(pool)
        unl.append("%s:%s" % (slot, k))
        self.win.config["pet_unlocked"] = unl
        try:
            save_config(self.win.config)
        except Exception:
            pass
        self._settings_refresh()
        return slot, k, name

    def _settings_refresh(self):
        sp = getattr(self.win, "_settings_panel", None)
        if sp is not None and hasattr(sp, "refresh_pet_extra"):
            try:
                sp.refresh_pet_extra(self)
            except RuntimeError:
                pass

    # ═══ день, характер, перерывы ══════════════════════════════════════
    def _fat_tick(self, dt):
        """Худеет со временем, быстрее — когда бегает. Сохраняет, если заметно изменилось."""
        if self.fat <= 0:
            return
        burn = PET_FAT_DECAY_H / 3600.0 * (3.0 if self.state in ("run", "drag", "fall") else 1.0)
        was = self.fat
        self.fat = max(0.0, self.fat - burn * dt)
        if was >= 0.5 > self.fat and self._free():
            self.say(random.choice(PET_FAT_PHRASES["slim"]), 2.6)
        if abs(self.fat - self._fat_saved) > 0.03 or (self.fat == 0 and self._fat_saved > 0):
            self._fat_save()

    def _fat_save(self):
        self._fat_saved = self.fat
        self.win.config["pet_fat"] = round(self.fat, 3)
        self.win.config["pet_fat_t"] = time.time()
        try:
            save_config(self.win.config)
        except Exception:
            pass

    def _life_tick(self, now):
        self._fat_tick(now - getattr(self, "_fat_last", now))
        self._fat_last = now
        self.name = self.cfg("pet_name") or pet_default_name(self.win.config)
        _PET_NIGHT[0] = self.cfg("pet_shift_mode", "day") == "night"
        _PET_SPECIES_NOW[0] = pet_look_clean(self.cfg("pet_look", {})).get("species", "mouse")
        key = PetDiary.key_now()
        if key != self._day_key:
            self._new_day(key)
        d = self.diary.today(self.rel)
        self._quest_check(d)
        self._breaks(now)
        self._shift(now, d)
        self._gifts(now, d)
        if now - self._social_t > 30:
            self._social_beat(now)
        for v in self._social.take_inbox():
            if self.cfg("pet_social", True):
                self._guest_q.append(v)
        self._guest_q = self._guest_q[-4:]
        if self._guest_q and self.guest is None and self.state in ("sleep", "walk") and self._free():
            self.target_x = None
            self._set("idle")                        # гости! — просыпается / останавливается
            self.state_t = 1.3
        self._auto_visit(now)

    def _new_day(self, key):
        first = self._day_key is None
        self._day_key = key
        d = self.diary.today(self.rel)
        if "quest" not in d:
            d["quest"] = pet_quest_make(key)
            self.diary._dirty()
        # день знакомства
        born = self.cfg("pet_born")
        if not born:
            born = min(self.diary.days) if self.diary.days else key
            self.win.config["pet_born"] = born
        try:
            days = (datetime.strptime(key, "%Y-%m-%d") - datetime.strptime(born, "%Y-%m-%d")).days
        except Exception:
            days = 0
        done = list(self.cfg("pet_anniv_done", []) or [])
        marks = {7, 30, 50, 100, 182, 365, 500}
        if days in marks or (days > 0 and days % 365 == 0) or (days > 0 and days % 100 == 0):
            if days not in done:
                done.append(days)
                self.win.config["pet_anniv_done"] = done
                QTimer.singleShot(5000, lambda n=days: self._anniversary(n))
        try:
            save_config(self.win.config)
        except Exception:
            pass
        if not first or d.get("greeted"):
            return
        d["greeted"] = True
        QTimer.singleShot(4000, lambda: self._greet_day(d))

    def _greet_day(self, d, tries=0):
        if not self._can_react() or not self._free():
            if tries < 20:
                QTimer.singleShot(3000, lambda: self._greet_day(d, tries + 1))
            return
        first = d.get("first", "")
        prev = [v.get("first") for k, v in sorted(self.diary.days.items())[-15:-1] if v.get("first")]
        night = _PET_NIGHT[0]

        def _m(hm):
            h, m = hm.split(":")
            v = int(h) * 60 + int(m)
            return v + 1440 if night and v < 12 * 60 else v       # 00:30 ночью = позже, чем 23:30
        mins = []
        for hm in prev:
            try:
                mins.append(_m(hm))
            except Exception:
                pass
        try:
            cur = _m(first)
        except Exception:
            cur = None
        text = None
        if cur is not None and len(mins) >= 4:
            mins.sort()
            usual = mins[len(mins) // 2]
            if cur - usual > 20:
                text = "опять пришёл в %s? обычно в %d:%02d 😏" % (first, (usual // 60) % 24, usual % 60)
                self.diary.note("late", "пришёл в %s. поздновато 😏" % first, merge=0)
            elif usual - cur > 30:
                text = "ого, ты сегодня рано! ☀"
                self.diary.note("early", "пришёл в %s — рано! трудоголик?" % first, merge=0)
        if text is None:
            mk = pet_time_mood()[0]
            text = {"monday": "понедельник… ну, привет 😩", "friday": "пятница! привет! 🎉",
                    "night": "ты чего так поздно? привет",
                    "nstart": "доброй ночи! ночная смена, поехали 🦉", "ndeep": "доброй ночи! ☕",
                    "nday": "ты днём? а спать когда?"}.get(mk) or random.choice(
                ["доброе утро! ☀", "привет! 👋", "о, ты пришёл! 💕", "привет-привет 🐭"])
        if self.angry():
            text = random.choice(["а, это ты.", "пришёл. ну-ну.", "привет. я всё ещё обижена"])
        self._set("wave")
        self.say(text, 3.0)

    def _anniversary(self, days):
        self._party_day = PetDiary.key_now()
        it = self.unlock("anniv")
        txt = "нам сегодня %d %s! 🎉" % (days, _ru_plural(days, "день", "дня", "дней"))
        self.diary.note("anniv", "юбилей: %d %s вместе 🎉" % (days, _ru_plural(days, "день", "дня", "дней")), merge=0)
        self.rel_change(+5, "юбилей")
        if self.isVisible():
            if self._free():
                self.target_x = None
                self._set("wave")
            self.say(txt + (" держи подарок: %s 🎁" % it[2] if it else ""), 4.5)
            for _ in range(24):
                self.fx.add(random.choice(["star", "heart"]), self.x + random.uniform(-60, 60), self.y - 70,
                            vx=random.uniform(-140, 140), vy=random.uniform(-220, -60), life=1.4)

    def _breaks(self, now):
        mode = str(self.cfg("pet_breaks", "120"))
        if mode == "off":
            return
        try:
            interval = int(mode) * 60
        except ValueError:
            interval = 7200
        act = max(self.last_input, self._last_work)
        if now - act > 900:
            self._sess_start = now                   # 15 минут тишины — уже перерыв
            return
        dur = now - self._sess_start
        if dur >= interval and now - self._break_t >= interval and self._can_react() and self._free():
            self._break_t = now
            self.target_x = None
            self._set("stretch")
            self.say(random.choice(PET_BREAK_PHRASES) % _pet_dur(dur), 4.0)
            self.diary.note("break", "напомнила про перерыв — сидел %s" % _pet_dur(dur), merge=0)

    def _shift(self, now, d):
        night = _PET_NIGHT[0]
        se = "08:00" if night else str(self.cfg("pet_shift_end", "18:00"))
        dt_now = pet_now()
        if se == "off":
            hh, mm = 17, 0
        else:
            try:
                hh, mm = [int(x) for x in se.split(":")]
            except Exception:
                hh, mm = 18, 0
        mins = dt_now.hour * 60 + dt_now.minute
        end = hh * 60 + mm
        if mins < end or mins > end + 300:
            return
        wd = dt_now.weekday()
        if se != "off" and not d.get("bye") and self._can_react() and self._free():
            d["bye"] = dt_now.strftime("%H:%M")
            self.diary._dirty()
            self._backpack_until = now + 90
            self.target_x = None
            self._set("wave")
            self.say(random.choice(PET_NIGHT_BYE if night else (PET_SHIFT_BYE_FRI if wd == 4 else PET_SHIFT_BYE)), 3.5)
            self.diary.note("bye", "проводила его домой 🎒" + (" — утро, ночная смена всё" if night else ""), merge=0)
            self._late_t = now
        # пятница — итоги недели
        wk = dt_now.strftime("%G-%V")
        week_day = 5 if night else 4          # ночью итоги — утром в субботу, после смены с пятницы
        if wd == week_day and self.cfg("pet_week_shown") != wk and self._can_react() and self._free():
            self.win.config["pet_week_shown"] = wk
            try:
                save_config(self.win.config)
            except Exception:
                pass
            QTimer.singleShot(4500, lambda: (self.say("итоги недели готовы! 📊", 3.0), self.open_diary(week=True)))
            return
        # засиделся
        if se != "off" and d.get("bye") and mins >= end + 60 and now - self._late_t > 2700 \
                and now - self.last_input < 120 and self._can_react():
            self._late_t = now
            t = random.choice(PET_LATE)
            if "%s" in t:
                t = t % dt_now.strftime("%H:%M")
            if night:
                t = random.choice(["смена кончилась, иди спать 😴", "уже день! совы спят", "%s — пора домой" % dt_now.strftime("%H:%M")])
            self.say(t, 3.0)
            self.diary.note("late_stay", "засиделся до %s" % dt_now.strftime("%H:%M"), merge=99999)

    # ═══ задание дня ═══════════════════════════════════════════════════
    def quest_lines(self):
        return pet_quest_lines(self.diary.today(self.rel))

    def _quest_check(self, d):
        if d.get("quest_done") or not d.get("quest"):
            return
        lines = pet_quest_lines(d)
        if lines and all(have >= need for _t, have, need in lines):
            d["quest_done"] = True
            self.diary._dirty()
            n = int(self.cfg("pet_quests_done", 0) or 0) + 1
            self.win.config["pet_quests_done"] = n
            it = self.unlock("quest") if n % 3 == 0 else None
            self.rel_change(+5, "задание")
            self.diary.note("quest", "задание дня выполнено! ⭐" + (" подарила: %s" % it[2] if it else ""), merge=0)
            if self.isVisible():
                if self._free():
                    self._jump_in_place()
                self.say("задание дня выполнено! ⭐" + (" держи: %s 🎁" % it[2] if it else ""), 3.5)
                for _ in range(10):
                    self.fx.add("star", self.x + random.uniform(-30, 30), self.y - 60,
                                vx=random.uniform(-90, 90), vy=random.uniform(-160, -60), life=1.0)
            self._settings_refresh()

    # ═══ подарки ═══════════════════════════════════════════════════════
    def _gifts(self, now, d):
        if self.rel < 80 or d.get("gift") or now < self._gift_roll_t:
            return
        self._gift_roll_t = now + 3600
        if random.random() > 0.3 or not self._can_react() or self.state != "idle" or not self._free():
            return
        d["gift"] = True
        self.diary._dirty()
        self.say(random.choice(["я сейчас! у меня сюрприз 🎁", "подожди, кое-что принесу!"]), 2.0)
        self.fetch_side = 1 if self.x > self.win.width() / 2 else -1
        edge = self.win.width() + 60 if self.fetch_side > 0 else -60
        self._go(edge, run=True, then=self._gone_gift)

    def _gone_gift(self):
        self._set("offscreen")
        self.offscreen_until = time.time() + random.uniform(3.0, 5.0)
        self._return_cb = self._back_gift

    def _back_gift(self):
        self._come_back()
        self._pending_gift = True

    def _give_gift(self):
        it = self.unlock("gift")
        self._set("present")
        for _ in range(12):
            self.fx.add(random.choice(["star", "heart"]), self.x + random.uniform(-30, 30), self.y - 60,
                        vx=random.uniform(-100, 100), vy=random.uniform(-170, -60), life=1.2)
        if it:
            self.say("это тебе! 🎁 %s — надень в гардеробе 😊" % it[2], 4.5)
            self.diary.note("gift", "подарила ему: %s 🎁" % it[2], merge=0)
        else:
            self.say(random.choice(["просто так 💕", "я тебя люблю 🐭💕"]), 3.0)
            self.diary.note("gift", "просто обняла его 💕", merge=0)

    # ═══ помощь в работе ═══════════════════════════════════════════════
    def _shop_again(self):
        """Магазин, который открывают снова и снова: «опять они?»."""
        shop = getattr(self.win, "_card_current_shop", None)
        if not shop:
            return False
        shop = str(shop)
        d = self.diary.today(self.rel)
        sh = d.setdefault("shops", {})
        sh[shop] = sh.get(shop, 0) + 1
        self.diary._dirty()
        prev_days = 0
        for k in sorted(self.diary.days)[-6:-1]:
            if shop in self.diary.days[k].get("shops", {}):
                prev_days += 1
        if (sh[shop] >= 3 or prev_days >= 2) and (shop, d.get("first")) not in self._shop_said \
                and self._can_react():
            self._shop_said.add((shop, d.get("first")))
            self._work_say_t = time.time()
            self.say(random.choice(["опять %s? что у них на этот раз 😅", "%s снова? я их уже узнаю",
                                    "%s — наши постоянные клиенты 😏"]) % shop, 3.0)
            self.diary.note("shop", "магазин %s опять что-то сломал" % shop, merge=3600)
            return True
        return False

    def on_ping_fail(self, label):
        now = time.time()
        if now - self._ping_said.get(label, 0) < 300 or not self._can_react():
            return
        self._ping_said[label] = now
        idx = None
        for i, b in enumerate(getattr(self.win, "_side_btns", [])):
            if "Пинг" in b.text():
                idx = i
        on_ping = idx is not None and self.win.stack.currentIndex() == idx
        self.say(("пинг до %s не проходит! 📡" % label) if on_ping else
                 ("эй! пинг до %s не отвечает 📡 загляни во вкладку «Пинг»" % label), 3.5)
        self.diary.note("ping", "пинг до %s пропал, я подняла тревогу" % label, merge=1800)
        if not on_ping and self._free():
            lo, _hi = self._bounds()
            self._go(lo + 20, run=True)

    # ═══ мышки коллег ═════════════════════════════════════════════════
    def _visit_gap(self):
        return {"off": 1e9, "rare": 70 * 60, "sometimes": 35 * 60, "often": 15 * 60}.get(
            self.cfg("pet_visits", "sometimes"), 35 * 60) * random.uniform(0.7, 1.3)

    def owner_name(self):
        return (self.cfg("pet_owner", "") or "").strip() or getpass.getuser()

    def _social_beat(self, now):
        if self._social._busy:
            return                                   # прошлый обмен ещё идёт — попробуем на следующем такте
        self._social_t = now
        if not self.cfg("pet_social", True):
            return
        prof = {"user": self._social.me, "owner": self.owner_name(), "name": self.name,
                "look": self.look_now(), "rel": round(self.rel), "ts": time.time(), "visits": True}
        self._social.beat(prof)
        QTimer.singleShot(4000, self._settings_refresh)

    def colleagues(self):
        return list(self._social.online) if self.cfg("pet_social", True) else []

    def _auto_visit(self, now):
        if now < self._next_visit:
            return
        self._next_visit = now + self._visit_gap()
        cols = self.colleagues()
        if not cols or not self._can_react() or self.state != "idle" or not self._free() \
                or self.cheese is not None or self.guest is not None:
            return
        self.visit(random.choice(cols))

    def visit(self, prof, kind=None, text=None):
        """Сходить в гости к коллеге (prof — его профиль)."""
        if self.state in ("offscreen", "drag", "hide", "roll") or self.game is not None:
            return False
        if kind is None:
            kind = random.choices(["hello", "meme", "cheese"], [0.5, 0.3, 0.2])[0]
        payload = {"from": self._social.me, "owner": self.owner_name(), "pet": self.name,
                   "look": self.look_now(), "kind": kind, "text": text or "", "ts": time.time()}
        if kind == "meme":
            meme = self.pick_meme()
            if meme[0] == "img":
                # картинку коллега не увидит на моём диске — кладём копию на общую шару
                def share_and_send(path=meme[1], pl=payload, to=prof.get("user")):
                    pl["meme"] = ["img", path]
                    try:
                        if os.path.getsize(path) <= 4 * 1024 * 1024:
                            d = os.path.join(PETS_DIR, "memes")
                            os.makedirs(d, exist_ok=True)
                            with open(path, "rb") as f:
                                data = f.read()
                            dst = os.path.join(d, hashlib.sha1(data).hexdigest()[:16] + os.path.splitext(path)[1].lower())
                            if not os.path.exists(dst):
                                with open(dst + ".part", "wb") as f:
                                    f.write(data)
                                os.replace(dst + ".part", dst)
                            pl["meme"] = ["img", dst]
                            for e in os.scandir(d):            # старше недели — убираем
                                if time.time() - e.stat().st_mtime > 7 * 86400:
                                    os.remove(e.path)
                        else:
                            raise OSError("большая картинка")
                    except Exception as ex:
                        logging.debug("мем коллеге: %s", ex)
                        pl["meme"] = ["text", list(random.choice(PET_TEXT_MEMES))]
                    self._social.send(to, pl)
                threading.Thread(target=share_and_send, daemon=True).start()
            else:
                payload["meme"] = ["text", list(meme[1])]
                self._social.send(prof.get("user"), payload)
        else:
            self._social.send(prof.get("user"), payload)
        self._visit_to = prof
        owner = prof.get("owner") or prof.get("user")
        self.drop_sticker()
        self.return_loot(quiet=True)
        if self.on_perch is not None:
            self.fall()
        self.say({"cheese": "отнесу сыр %s 🧀🏃", "note": "передам %s! 🏃✉", "meme": "отнесу мем %s 🖼🏃"}.get(
            kind, "пойду в гости к %s 🏃") % owner, 2.0)
        self.fetch_side = 1 if self.x > self.win.width() / 2 else -1
        edge = self.win.width() + 60 if self.fetch_side > 0 else -60
        self._go(edge, run=True, then=self._gone_visit)
        return True

    def _gone_visit(self):
        self._set("offscreen")
        self.offscreen_until = time.time() + random.uniform(12, 22)
        self._return_cb = self._back_visit

    def _back_visit(self):
        self._come_back()
        prof = self._visit_to or {}
        owner = prof.get("owner") or prof.get("user") or "коллеге"
        pet = prof.get("name") or "мышке"
        QTimer.singleShot(1200, lambda: self.say(random.choice(PET_VISIT_BACK).format(owner=owner, pet=pet), 3.0))
        self.diary.count("visits")
        self.diary.note("visit", "ходила в гости к %s (%s) 🐭" % (pet, owner), merge=0)
        self.rel_change(+1, "гости")

    def _spawn_guest(self, v):
        if self.state in ("offscreen", "hide", "drag") or self.game is not None:
            self._guest_q.insert(0, v)
            return
        self.guest = PetGuest(self, v)
        self.diary.count("guests")
        self.diary.note("guest", "в гости приходила %s (%s) 💕" % (self.guest.pname, self.guest.owner), merge=0)
        self.rel_change(+1, "гости")
        self.raise_all()

    def open_diary(self, week=False):
        if self.diary_dlg is not None:
            try:
                self.diary_dlg.reload(to_end=True)
                self.diary_dlg.set_week(week)
                self.diary_dlg.show(); self.diary_dlg.raise_(); self.diary_dlg.activateWindow()
                return
            except RuntimeError:
                self.diary_dlg = None
        self.diary.touch(self.rel)
        self.diary_dlg = PetDiaryDialog(self)
        self.diary_dlg.destroyed.connect(lambda *_: setattr(self, "diary_dlg", None))
        self.diary_dlg.set_week(week)
        self.diary_dlg.show()

    def rel_say(self, cat, secs=2.4):
        """Фраза из категории под текущий уровень отношений (или ближайший)."""
        tab = PET_REL_PHRASES.get(cat, {})
        key = self.rel_level()[0]
        order = ["furious", "angry", "neutral", "friend", "love"]
        i = order.index(key)
        sw = PET_SWEAR.get(cat, {}) if self.swear_on() else {}
        for k in [key] + order[i + 1:] + order[:i][::-1]:
            lst = list(tab.get(k, [])) + list(sw.get(k, []))
            if lst:
                self.say(random.choice(lst), secs)
                return True
        return False

    def _mood_phrase(self, kind):
        """В плохом настроении — злая версия фразы (и мат, если включён)."""
        rel = getattr(self, "rel", 40.0)
        if rel >= -20:
            return None
        tab = PET_MOOD_PHRASES.get(kind)
        if not tab:
            return None
        tier = "furious" if rel < -60 else "angry"
        lst = list(tab.get(tier) or tab.get("angry") or [])
        if self.swear_on():
            lst += PET_SWEAR.get(kind, {}).get(tier, [])
        return random.choice(lst) if lst else None

    def swear_on(self):
        return bool(self.cfg("pet_swear", True))

    def tier_pick(self, tab, cat=None):
        """Фраза под текущий уровень отношений из словаря {уровень: [...]}
        (+ мат с цензурой для категории cat, если включён)."""
        key = self.rel_level()[0]
        lst = list(tab.get(key, []))
        if cat and self.swear_on():
            lst += PET_SWEAR.get(cat, {}).get(key, [])
        return random.choice(lst) if lst else ""

    def _rel_tick(self, now):
        # спокойствие лечит: без обид отношения потихоньку растут (до +60)
        if now - self._rel_calm_t > 120 and self.rel < 60:
            self._rel_calm_t = now - 60          # следующий шаг через минуту
            self.rel_change(+1.0)
        if now - self._life_t > 2.0:
            self._life_t = now
            try:
                self._life_tick(now)
            except Exception as ex:
                logging.debug("Мышка: %s", ex)
        if now - getattr(self, "_diary_t", 0) > 20:
            self._diary_t = now
            self.diary.touch(self.rel)
            self.diary.save_due()
        if self._rel_dirty_t and now - self._rel_dirty_t > 20:
            self._rel_dirty_t = 0.0
            try:
                save_config(self.win.config)
            except Exception:
                pass

    def angry(self):
        return self.rel < -20

    def _play_gap(self):
        m = {"rare": 30, "sometimes": 15, "often": 7}.get(self.cfg("pet_play", "sometimes"))
        if not m:
            return 10 ** 9
        return random.uniform(m * 60 * 0.8, m * 60 * 1.2)

    def _meme_gap(self):
        m = int(self.cfg("pet_meme_minutes", 30) or 0)
        if m <= 0:
            return 10 ** 9
        return random.uniform(m * 60 * 0.8, m * 60 * 1.2)

    def apply_config(self):
        self.name = self.cfg("pet_name") or pet_default_name(self.win.config)
        self.next_play = time.time() + self._play_gap()
        self.next_mischief = time.time() + self._mischief_gap()
        self.next_meme = time.time() + self._meme_gap()
        self._load_memes()

    # ── мемы ─────────────────────────────────────────────────────────
    def _load_memes(self):
        if self._memes_loading:
            return
        self._memes_loading = True
        dirs = [PET_MEMES_DIR, self.cfg("pet_memes_dir", "")]

        def work():
            res = _pet_list_memes(dirs)
            self.memes = res
            self._memes_loading = False
        threading.Thread(target=work, daemon=True).start()

    def pick_meme(self):
        imgs = [("img", p) for p in self.memes]
        texts = [("text", (e, t)) for e, t in PET_TEXT_MEMES]
        pool = imgs + texts
        if imgs and random.random() < 0.6:
            pool = imgs
        fresh = [m for m in pool if self._meme_key(m) not in self._seen]
        if not fresh:
            keys = {self._meme_key(m) for m in pool}
            self._seen = [k for k in self._seen if k not in keys]
            fresh = pool
        m = random.choice(fresh)
        self._seen.append(self._meme_key(m))
        self._seen = self._seen[-400:]
        self.win.config["pet_seen_memes"] = self._seen
        return m

    @staticmethod
    def _meme_key(m):
        return m[1] if m[0] == "img" else "t:" + m[1][1][:30]

    def open_meme(self, meme):
        try:
            save_config(self.win.config)
        except Exception:
            pass
        if self.viewer is not None:
            try:
                self.viewer.show_meme(meme)
                self.viewer.raise_(); self.viewer.activateWindow()
                return
            except RuntimeError:
                self.viewer = None
        self.viewer = PetMemeViewer(self.win, meme, self._viewer_more, self._open_meme_folder)
        self.viewer.destroyed.connect(lambda *_: setattr(self, "viewer", None))
        self.viewer.show()

    def _viewer_more(self):
        # «Ещё мем» — мышка сбегает за новым
        if self.viewer is not None:
            try:
                self.viewer.close()
            except RuntimeError:
                pass
        self.fetch_meme(asked=True)

    def _open_meme_folder(self):
        path = PET_MEMES_DIR
        try:
            os.makedirs(path, exist_ok=True)
        except Exception:
            pass
        if not os.path.isdir(path):
            path = self.cfg("pet_memes_dir", "") or path
        try:
            with _faulthandler_paused():
                os.startfile(path)
        except Exception as ex:
            QMessageBox.information(self.win, "Мемы",
                                    "Не удалось открыть папку:\n%s\n\n%s" % (path, ex))

    def drop_sticker(self):
        st = self.sticker
        self.sticker = None
        if st is not None:
            try:
                st.deleteLater()
            except RuntimeError:
                pass

    def tail_tip(self):
        """Кончик хвоста в координатах окна (за него держится стикер)."""
        sp = self.look_now().get("species")
        if sp == "bee":
            return QPointF(self.x - 22 * self.face, self.y - 13 - getattr(self, "_alt_draw", 0.0))
        if sp == "owl":
            return QPointF(self.x - 20 * self.face, self.y - 7)
        if sp == "fox":
            return QPointF(self.x - 44 * self.face, self.y - 22)
        return QPointF(self.x - 47 * self.face, self.y - 15)

    # ── геометрия ────────────────────────────────────────────────────
    def _floor(self):
        return float(self.win.height() - 6)

    def _bounds(self):
        return 20.0, float(self.win.width() - 20)

    def _place(self):
        self.move(int(self.x - self.W / 2), int(self.y - self.H + 4 - getattr(self, "_alt_draw", 0.0)))

    def anchor(self):
        return QPoint(int(self.x), int(self.y - self.H + 6 - getattr(self, "_alt_draw", 0.0)))

    # ── пчёлка летает ───────────────────────────────────────────────
    BEE_LAND = ("sleep", "eat", "nibble", "hide", "drag", "offscreen", "yawn", "stretch", "roll")

    def _bee_fly(self, dt):
        """У пчёлки поверх обычной логики есть высота полёта: в спокойных состояниях она
        порхает по окну, садится — когда ест, спит, держит мем или лезет на кнопку."""
        if self.look_now().get("species") != "bee":
            self.alt = self._alt_draw = 0.0
            return
        fl = self._floor()
        if self.state == "fall":                  # пчёлка не падает: зависает там, где отпустили
            self.alt = max(0.0, min(fl - 90.0, fl - self.y))
            self.y = fl
            self.vx = self.vy = 0.0
            self._set("idle")
        if self.state == "drag":
            self.alt = self._alt_draw = 0.0
            return
        now = time.time()
        land = (self.state in self.BEE_LAND or self.on_perch is not None or self.sticker is not None
                or self.loot is not None or self.cheese is not None or getattr(self, "guest", None) is not None)
        if land:
            target = 0.0
        else:
            if now >= getattr(self, "_alt_next", 0.0):
                hi = max(40.0, fl - 150.0)
                self._alt_tgt = random.uniform(25.0, hi) if random.random() < 0.8 else random.uniform(10.0, 40.0)
                self._alt_next = now + random.uniform(3.0, 8.0)
            target = getattr(self, "_alt_tgt", 30.0)
        alt = getattr(self, "alt", 0.0)
        # за мёдом пикирует быстро — чтобы есть уже сидя, а не в воздухе
        sp = (90.0 if target > alt else (420.0 if self.cheese is not None else 120.0)) * dt
        self.alt = alt + max(-sp, min(sp, target - alt))
        hover = math.sin(self.phase * 3.0) * 4.0 if self.alt > 4 else 0.0
        self._alt_draw = max(0.0, self.alt + hover)

    def say(self, kind_or_text, secs=2.6):
        lst = PET_PHRASES.get(kind_or_text)
        if lst:
            text = self._mood_phrase(kind_or_text)
            sp = self.look_now().get("species")
            extra = PET_SPECIES_EXTRA.get(sp, {})
            if text is None and kind_or_text in extra and random.random() < 0.4:
                text = random.choice(extra[kind_or_text])
            text = text or random.choice(lst)
            text = PET_SPECIES_SQUEAKS.get(sp, {}).get(text, text)
        else:
            text = kind_or_text
        self.bubble.say(text, self.anchor(), secs)

    def raise_all(self):
        if self.game is not None:
            try:
                self.game.raise_()
            except RuntimeError:
                self.game = None
        self.fx.raise_()
        for attr in ("sticker", "loot"):
            w = getattr(self, attr)
            if w is not None:
                try:
                    w.raise_()
                except RuntimeError:
                    setattr(self, attr, None)
        self.raise_()
        if self.bubble.isVisible():
            self.bubble.raise_()
        if self.invite is not None:
            try:
                self.invite.raise_()
            except RuntimeError:
                self.invite = None

    # ── главный цикл ────────────────────────────────────────────────
        if self.guest is not None:
            try:
                self.guest.raise_()
                if self.guest.bubble.isVisible():
                    self.guest.bubble.raise_()
            except RuntimeError:
                self.guest = None
        hit = getattr(self.game, "hit", None) if self.game is not None else None
        if hit is not None:
            try:
                hit.raise_()
            except RuntimeError:
                pass

    def _allowed(self):
        eng = getattr(self.win, "theme", None)
        if eng is not None and hasattr(eng, "_active"):
            return eng._active()
        return self.win.isVisible() and not self.win.isMinimized()

    def _tick(self):
        now = time.time()
        dt = min(0.05, now - self._last)
        self._last = now
        if not self._allowed():
            if not self.paused:
                self.paused = True
                self._inactive_since = now
                self.timer.setInterval(500)      # почти спит — только проверяем, вернулись ли
            if now - self._social_t > 60:
                self._social_beat(now)           # коллеги видят нас и когда окно свёрнуто
            return
        if self.paused:
            self.paused = False
            if self._inactive_since and now - self._inactive_since > 600:
                self._sess_start = now           # отходил от MAoS 10+ минут — это перерыв
            self._inactive_since = None
            self.timer.setInterval(16)
            self._last = time.time()
            if self.state == "sleep":
                pass
            return
        self.fx.setGeometry(self.win.rect())
        self._watch_cursor(now)
        self._rel_tick(now)
        self.state_t += dt
        self.phase += dt
        if random.random() < dt / 3.5 and self.state not in ("sleep", "drag"):
            self.blink = 0.15
        self.blink = max(0.0, self.blink - dt)
        self.happy = max(0.0, self.happy - dt * 0.05)

        if self.game is not None:
            # идёт игра — мышкой управляет игра
            try:
                self.game.drive_pet(dt)
            except RuntimeError:
                self.game = None
            self._place()
            self.bubble.check()
            if self.bubble.isVisible():
                self.bubble.follow(self.anchor())
            if self.timer.interval() != 16:
                self.timer.setInterval(16)
            self.update()
            return
        if self.invite is not None:
            try:
                self.invite.follow(self.anchor())
                if now - self.invite.born > 25:
                    self._invite_declined(quiet=True)
            except RuntimeError:
                self.invite = None

        st = self.state
        if st == "drag":
            pass
        elif st in ("fall", "jump"):
            self._physics(dt)
        elif st == "walk" or st == "run":
            self._walk(dt)
        elif st == "nibble":
            self._nibble(dt)
        elif st == "offscreen":
            if now >= self.offscreen_until:
                cb = self._return_cb
                if cb is not None:
                    self._return_cb = None
                    cb()
                elif self._return_empty:
                    self._come_back()
                else:
                    self._return_with_meme()
        elif st == "roll":
            self._roll(dt)
        elif st == "hide":
            if self.state_t > 25:
                self._unhide()
        elif st == "sleep":
            if random.random() < dt * 0.9:
                self.fx.add("zzz", self.x + 14 * self.face, self.y - 44, vx=8, vy=-22,
                            life=1.8, size=1.0, text="z")
        elif st in ("pet", "boop", "eat", "dizzy", "present", "idle", "wave", "yawn", "stretch"):
            if self.state_t > {"pet": 1.6, "boop": 0.7, "eat": 2.4, "dizzy": 1.6,
                               "present": 1.4, "wave": 2.4, "yawn": 1.8, "stretch": 1.8}.get(st, 1e9):
                self.state = "idle"; self.state_t = 0.0
            if st == "eat" and random.random() < dt * 8:
                self._crumbs(1)
            if st == "dizzy" and random.random() < dt * 6:
                self.fx.add("star", self.x + random.uniform(-14, 14), self.y - 50,
                            vx=random.uniform(-20, 20), vy=-10, life=0.8, size=0.8)
            if st == "idle":
                self._think(now)

        # сыр падает
        if self.cheese is not None and not self.cheese[3]:
            self.cheese[2] += self.GRAV * dt
            self.cheese[1] += self.cheese[2] * dt
            if self.cheese[1] >= self._floor():
                self.cheese[1] = self._floor(); self.cheese[3] = True
                if self.state in ("idle", "walk", "pet", "boop"):
                    self._go(self.cheese[0], run=True)

        self._bee_fly(dt)                         # пчёлка: высота полёта

        # украденная кнопка на хвосте
        if self.loot is not None:
            try:
                self.loot.side = self.face
                self.loot.attach_to(self.tail_tip(), self._floor())
            except RuntimeError:
                self.loot = None
            if now >= self.loot_until and self.state not in ("drag", "fall", "jump"):
                self.return_loot()
        # стикер с мемом держится за хвост
        if self.sticker is not None:
            try:
                self.sticker.side = self.face
                self.sticker.attach_to(self.tail_tip(), self._floor())
            except RuntimeError:
                self.sticker = None

        if self.on_perch is not None and self.state != "nibble":
            self.on_perch = None
        self._place()
        self.bubble.check()
        if self.bubble.isVisible():
            self.bubble.follow(self.anchor())
        # 60 кадров/с в движении, 30 — в покое
        fast = self.state in ("walk", "run", "fall", "jump", "drag", "nibble", "pet",
                              "boop", "eat", "dizzy", "present")
        want = 16 if fast else 33
        if self.timer.interval() != want:
            self.timer.setInterval(want)
        self.update()
        if self.cheese is not None:
            self.fx.update()

    def _watch_cursor(self, now):
        pos = QCursor.pos()
        if pos != self.last_cursor:
            self.last_input = now
            if self.state == "sleep":
                local = self.mapFromGlobal(pos)
                if abs(local.x() - self.W / 2) < 140 and abs(local.y() - self.H / 2) < 110:
                    self._set("idle"); self.say("wake")
        self.last_cursor = pos
        if self.state == "idle" and now - self.last_input > 180:
            self._set("sleep")

    def _set(self, st):
        self.state = st
        self.state_t = 0.0

    def _think(self, now):
        if self.invite is not None or self.game is not None:
            return
        # лежит сыр — идёт к нему (в том числе после того, как её схватили)
        if self.cheese is not None and self.cheese[3] and self.state == "idle" and self.state_t > 0.3:
            self._go(self.cheese[0], run=True)
            return
        if self.state_t < 1.2:
            return
        if self._pending_gift:
            self._pending_gift = False
            self._give_gift()
            return
        if self._guest_q and self.guest is None and self.sticker is None and self.loot is None:
            self._spawn_guest(self._guest_q.pop(0))
            return
        if self.guest is not None:
            return                                   # при гостье не пакостит и не убегает
        if self.sticker is not None:
            # с мемом на хвосте стоит на месте, чтобы можно было прочитать
            if now >= self.sticker_until:
                self._leave_with_sticker()
            elif now >= self.next_think:
                self.next_think = now + random.uniform(6, 14)
                if random.random() < 0.35:
                    self.say("sticker_idle")
            return
        if self._spree > 0:
            self._spree -= 1
            if self._find_button() is not None:
                self._go_nibble()
                return
        if self.loot is not None:
            return
        if now >= self.next_play:
            self.next_play = now + self._play_gap()
            if now - self.last_input < 60 and self.rel > -30:   # обиженная играть не зовёт
                self.invite_game()
                return
        if now >= self.next_meme:
            self.next_meme = now + self._meme_gap()
            self.fetch_meme()
            return
        if self.cfg("pet_mischief", "sometimes") != "off" and now >= self.next_mischief:
            self.next_mischief = now + self._mischief_gap()
            self.mischief()
            return
        if now < self.next_think:
            return
        self.next_think = now + random.uniform(3, 9)
        r = random.random()
        lo, hi = self._bounds()
        if r < 0.55:
            self._go(random.uniform(lo + 160, hi - 30))
        elif r < 0.68:
            self.face = -self.face
        elif r < 0.78:
            self.say(self._idle_phrase())
        elif r < 0.84:
            self._jump_in_place()
        elif r < 0.9 and pet_time_mood()[0] in ("morning", "night", "lunch", "nbull", "nday"):
            self._set("yawn")
            self.say("*зевает*", 1.4)

    def _idle_phrase(self):
        if self.angry():
            tab = PET_REL_PHRASES["idle"]
            k = "furious" if self.rel < -60 else "angry"
            lst = tab[k] + (PET_SWEAR["idle"][k] if self.swear_on() else [])
            return random.choice(lst)
        return self._idle_phrase_normal()

    def _idle_phrase_normal(self):
        if self.fat > 0.55 and random.random() < 0.3:
            return random.choice(PET_FAT_PHRASES["idle"])
        try:
            tab = self.win._side_btns[self.win.stack.currentIndex()].text().strip()
            tab = tab.split(None, 1)[-1]
        except Exception:
            tab = ""
        mk = pet_time_mood()[0]
        if mk and random.random() < 0.35:
            return random.choice(PET_TIME_PHRASES[mk])
        if pet_is_new_year() and random.random() < 0.15:
            return random.choice(PET_TIME_PHRASES["newyear"])
        lst = PET_TAB_PHRASES.get(tab)
        if lst and random.random() < 0.5:
            return random.choice(lst)
        return random.choice(PET_PHRASES["idle"])

    # ── движение ─────────────────────────────────────────────────────
    def _go(self, tx, run=False, then=None):
        lo, hi = self._bounds()
        if then is None:
            tx = max(lo, min(hi, tx))
        self.target_x = tx
        self.after_walk = then
        self.speed = (190.0 if run else 70.0) * pet_time_mood()[1] * (1.0 - 0.35 * getattr(self, "fat", 0.0))
        self.face = 1 if tx > self.x else -1
        self._set("run" if run else "walk")

    def _walk(self, dt):
        if self.target_x is None:
            self._set("idle"); return
        d = self.target_x - self.x
        step = self.speed * dt
        if abs(d) <= step:
            self.x = self.target_x
            self.target_x = None
            then = getattr(self, "after_walk", None)
            self.after_walk = None
            self._set("idle")
            if then:
                then()
            elif self.cheese is not None and self.cheese[3] and abs(self.cheese[0] - self.x) < 20:
                self._eat_cheese()
        else:
            self.face = 1 if d > 0 else -1
            self.x += step * self.face
            if self.state == "run" and random.random() < dt * 10:
                self.fx.add("dust", self.x - self.face * 18, self.y - 3, vx=-self.face * 20, vy=-8, life=0.5)
        self.y = self._floor()

    def _jump_in_place(self):
        self.vy = -330; self.vx = 0
        self._set("jump")

    def _physics(self, dt):
        self.vy += self.GRAV * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        lo, hi = self._bounds()
        if self.x < lo:
            self.x = lo; self.vx = abs(self.vx) * 0.5
        if self.x > hi:
            self.x = hi; self.vx = -abs(self.vx) * 0.5
        tgt = getattr(self, "jump_target", None)
        if tgt is not None and self.vy > 0 and self.y >= tgt[1]:
            # приземлились на кнопку
            self.y = tgt[1]
            self.jump_target = None
            self.vx = self.vy = 0
            self._start_nibble()
            return
        fl = self._floor()
        if self.y >= fl:
            self.y = fl
            height = fl - min(self.fall_from, fl)
            if self.vy > 420 and self.state == "fall":
                self.vy = -self.vy * 0.28
                self.vx *= 0.6
                for _ in range(4):
                    self.fx.add("dust", self.x + random.uniform(-14, 14), fl - 2,
                                vx=random.uniform(-40, 40), vy=-random.uniform(5, 30), life=0.6)
                self.fall_from = fl - 20
                return
            self.vx = self.vy = 0
            if height > 260:
                self._set("dizzy"); self.say("dizzy")
            else:
                self._set("idle")

    def on_window_moved(self, dx, dy):
        """Окно двигают: мышка по инерции катится в обратную сторону;
        если трясти туда-сюда — злится."""
        if self.game is not None or self.state in ("drag", "offscreen", "hide") or not self.isVisible():
            return
        now = time.time()
        last = self._last_win_move
        self._last_win_move = now
        dt = max(0.008, min(0.1, now - last)) if last else 0.03
        vxw = dx / dt
        if abs(vxw) > 350:
            imp = max(-1100.0, min(1100.0, -vxw * 0.55))
            if self.state in ("fall", "jump"):
                self.vx += imp * 0.5
            else:
                if self.on_perch is not None or self.state == "nibble":
                    self.fall(imp * 0.5, -120)
                    return
                if self.state != "roll":
                    self._set("roll")
                    self.vy = 0.0
                    self.y = self._floor()
                    self.roll_t = 0.0
                    self.vx = 0.0
                self.vx = max(-1400.0, min(1400.0, self.vx + imp * 0.6))
                self.roll_t = min(getattr(self, "roll_t", 0.0), 0.3)
            if abs(dy) / dt > 500 and dy > 0 and self.state == "roll":
                self.vy = -min(400.0, dy / dt * 0.25)        # окно резко вниз — мышку подкидывает
        # тряска: частые смены направления
        self._win_moves = [(t, d) for t, d in self._win_moves if now - t < 1.2]
        if abs(dx) > 3:
            self._win_moves.append((now, dx))
        rev = sum(1 for (t1, a), (t2, b) in zip(self._win_moves, self._win_moves[1:]) if a * b < 0)
        dist = sum(abs(d) for t, d in self._win_moves)
        if rev >= 3 and dist > 260 and now > self._shake_cd:
            self._shake_cd = now + 3.0
            recent = now - getattr(self, "_last_shake", 0) < 30
            self._last_shake = now
            self.rel_change(-6 if recent else -4, "тряска")
            self.rel_say("shake", 2.2)
            self._win_moves = []

    def _roll(self, dt):
        """Катится по полу окна: трение, отскок от стенок, кружится голова."""
        self.roll_t = getattr(self, "roll_t", 0.0) + dt
        self.x += self.vx * dt
        if self.vy != 0.0 or self.y < self._floor():
            self.vy += self.GRAV * dt
            self.y = min(self._floor(), self.y + self.vy * dt)
            if self.y >= self._floor():
                self.vy = 0.0
        self.vx *= max(0.0, 1.0 - 1.1 * dt)
        self.roll_ang += self.vx * dt / 17.0 * 57.3
        lo, hi = self._bounds()
        if self.x < lo or self.x > hi:
            hit = abs(self.vx)
            self.x = lo if self.x < lo else hi
            self.vx = -self.vx * 0.55
            if hit > 500:
                self.fx.add("star", self.x, self.y - 30, vx=0, vy=-60, life=0.6, size=0.8)
                if random.random() < 0.5:
                    self.say("wall", 1.0)
        if random.random() < dt * 8 and abs(self.vx) > 200:
            self.fx.add("dust", self.x, self.y - 3, vx=-self.vx * 0.05, vy=-10, life=0.4)
        if abs(self.vx) < 25 and self.y >= self._floor() - 0.5 and self.roll_t > 0.6:
            self.vx = 0.0
            self.roll_ang = 0.0
            if self.roll_t > 1.2:
                self._set("dizzy")
                if not self.bubble.isVisible():
                    self.say("dizzy")
            else:
                self._set("idle")

    def fall(self, vx=0.0, vy=0.0):
        self.on_perch = None
        self.jump_target = None
        self.vx, self.vy = vx, vy
        self.fall_from = self.y
        self._set("fall")

    # ── пакости ──────────────────────────────────────────────────────
    def mischief(self):
        if self.cfg("pet_mischief", "sometimes") == "off" or self.sticker is not None \
                or self.loot is not None:
            return
        lvl = self.cfg("pet_mischief_level", "medium")
        if self.rel < -60 and lvl == "low":
            lvl = "medium"
        acts = [("squeak", 2), ("wiggle", 2), ("hide", 2), ("zoomies", 2)]
        if lvl in ("medium", "high"):
            acts += [("nibble", 4), ("title", 1)]
        if lvl == "high":
            acts += [("dark", 2), ("steal", 3), ("shake", 1), ("spree", 2)]
        if self.title_restore is not None:
            acts = [a for a in acts if a[0] != "title"]
        total = sum(w for _a, w in acts)
        r = random.uniform(0, total)
        act = acts[-1][0]
        for a, w in acts:
            r -= w
            if r <= 0:
                act = a
                break
        self.diary.count("mischief")
        self.diary.note("p_" + act, PET_DIARY_PRANKS.get(act, "напакостила 😈"), merge=900)
        if act in ("nibble", "spree") and self._find_button() is not None:
            if act == "spree":
                self._spree = random.randint(1, 2)
            self._go_nibble()
        elif act == "title":
            self._prank_title()
        elif act == "hide":
            self._hide()
        elif act == "wiggle":
            self._wiggle_tab()
        elif act == "zoomies":
            self._zoomies()
        elif act == "dark":
            self._lights_off()
        elif act == "steal":
            if not self._steal_button():
                self._zoomies()
        elif act == "shake":
            self._shake_window()
        else:
            self.say(self._idle_phrase())
            self._jump_in_place()

    # ── пакости: носится ─────────────────────────────────────────────
    def _zoomies(self, n=None):
        self._zoom_left = n if n is not None else random.randint(4, 6)
        self.say("zoomies", 1.4)
        self._zoom_next()

    def _zoom_next(self):
        if getattr(self, "_zoom_left", 0) <= 0:
            self._set("idle")
            return
        self._zoom_left -= 1
        lo, hi = self._bounds()
        tx = random.uniform(lo + 20, hi - 20)
        if abs(tx - self.x) < 150:
            tx = lo + 20 if self.x > (lo + hi) / 2 else hi - 20
        self._go(tx, run=True, then=self._zoom_next)
        self.speed = 380.0

    # ── пакости: выключает свет ──────────────────────────────────────
    def _lights_off(self):
        try:
            if self.dark is not None:
                self.dark.finish()
        except RuntimeError:
            pass
        self.dark = PetDarkness(self.win, secs=random.uniform(6.0, 9.0))
        self.dark.destroyed.connect(lambda *_: setattr(self, "dark", None))
        self.raise_all()
        self.say("dark", 2.2)
        self._jump_in_place()

    # ── пакости: трясёт окно ─────────────────────────────────────────
    def _shake_window(self):
        win = self.win
        if win.isMaximized() or win.isFullScreen():
            self._zoomies(3)
            return
        base = win.pos()
        offs = [(7, 0), (-7, 2), (6, -2), (-5, 1), (4, 0), (-3, -1), (2, 0), (0, 0)]
        self.say("bomb", 1.2)
        self._jump_in_place()

        def step(i=0):
            try:
                if i >= len(offs):
                    win.move(base)
                    return
                win.move(base.x() + offs[i][0], base.y() + offs[i][1])
                QTimer.singleShot(35, lambda: step(i + 1))
            except RuntimeError:
                pass
        QTimer.singleShot(250, step)

    # ── пакости: ворует кнопку ───────────────────────────────────────
    def _steal_button(self):
        found = self._find_button(free_above=False, max_w=260)
        if found is None:
            return False
        btn, tl = found
        try:
            if btn.graphicsEffect() is not None:
                return False
            pix = btn.grab()
            eff = QGraphicsOpacityEffect(btn)
            eff.setOpacity(0.0)
            btn.setGraphicsEffect(eff)
            btn.setEnabled(False)
        except RuntimeError:
            return False
        for _ in range(8):
            self.fx.add("dust", tl.x() + random.uniform(0, btn.width()), tl.y() + random.uniform(0, btn.height()),
                        vx=random.uniform(-40, 40), vy=random.uniform(-40, 10), life=0.7)
        self.loot_btn = btn
        loot = PetLoot(self.win, pix)
        loot.clicked.connect(lambda: self.return_loot(True))
        self.loot = loot
        self.loot_until = time.time() + 15
        if self.on_perch is not None:
            self.fall()
        self.raise_all()
        self.say("steal", 2.0)
        self._zoomies(random.randint(4, 6))
        return True

    def return_loot(self, by_user=False, quiet=False):
        btn, loot = self.loot_btn, self.loot
        self.loot_btn = None
        self.loot = None
        if btn is not None:
            try:
                btn.setGraphicsEffect(None)
                btn.setEnabled(True)
                tl = btn.mapTo(self.win, QPoint(0, 0))
                for _ in range(8):
                    self.fx.add("star", tl.x() + random.uniform(0, btn.width()),
                                tl.y() + random.uniform(0, btn.height()),
                                vx=random.uniform(-30, 30), vy=-20, life=0.6, size=0.7)
            except RuntimeError:
                pass
        if loot is not None:
            try:
                loot.deleteLater()
            except RuntimeError:
                pass
        if not quiet:
            self.say("loot_back" if by_user else "loot_bored", 1.8)

    def _find_button(self, free_above=True, max_w=None):
        cands = []
        win = self.win
        for b in win.findChildren(QPushButton):
            try:
                if not b.isVisible() or b.width() < 50 or b.height() < 20:
                    continue
                if max_w is not None and b.width() > max_w:
                    continue
                if isinstance(b, (SideTabButton,)) or b.window() is not win:
                    continue
                tl = b.mapTo(win, QPoint(0, 0))
                if tl.y() < 60 or tl.y() > win.height() - 80:
                    continue
                if tl.x() < 0 or tl.x() + b.width() > win.width():
                    continue
                # над кнопкой должно быть свободно — иначе мышка закроет
                # соседнюю кнопку/поле и будет казаться, что сидит в ней
                busy = False
                for fx_ in ((0.25, 0.5, 0.75) if free_above else ()):
                    for dy in (8, 26, 44):
                        cw = win.childAt(QPoint(int(tl.x() + b.width() * fx_), tl.y() - dy))
                        if isinstance(cw, (QAbstractButton, QLineEdit, QComboBox, QAbstractItemView,
                                           QTextEdit, QPlainTextEdit, QSpinBox)):
                            busy = True
                            break
                    if busy:
                        break
                if busy:
                    continue
                cands.append((b, tl))
            except RuntimeError:
                continue
        return random.choice(cands) if cands else None

    def _go_nibble(self):
        found = self._find_button()
        if found is None:
            return
        btn, tl = found
        tx = tl.x() + random.uniform(16, max(17, btn.width() - 16))
        self._nib_btn = btn
        self._nib_rel = tx - tl.x()
        # подбегаем под кнопку и прыгаем на её верхний край
        self._go(tx - 60 * (1 if tx > self.x else -1), run=True, then=self._jump_to_button)

    def _jump_to_button(self):
        btn = getattr(self, "_nib_btn", None)
        try:
            if btn is None or not btn.isVisible():
                return
            tl = btn.mapTo(self.win, QPoint(0, 0))
        except RuntimeError:
            return
        tx = tl.x() + self._nib_rel
        ty = float(tl.y())
        fl = self._floor()
        # баллистика: подбираем скорость, чтобы вершина была чуть выше кнопки
        peak = min(ty - 40, fl - 60)
        h_up = fl - peak
        vy0 = -math.sqrt(2 * self.GRAV * max(30, h_up))
        t_up = -vy0 / self.GRAV
        t_down = math.sqrt(2 * max(1.0, ty - peak) / self.GRAV)
        T = t_up + t_down
        self.vx = (tx - self.x) / T
        self.vy = vy0
        self.face = 1 if self.vx >= 0 else -1
        self.jump_target = (tx, ty)
        self._set("jump")

    def _start_nibble(self):
        self.on_perch = self._nib_btn
        self._set("nibble")
        self._bites_done = 0
        self.say("nibble")

    def _nibble(self, dt):
        btn = self.on_perch
        try:
            if btn is None or not btn.isVisible():
                self.fall(); return
            tl = btn.mapTo(self.win, QPoint(0, 0))
        except RuntimeError:
            self.fall(); return
        self.x = tl.x() + self._nib_rel
        self.y = float(tl.y())
        if random.random() < dt * 9:
            self._crumbs(1)
        if self.state_t > 1.2 * (self._bites_done + 1) and self._bites_done < 2:
            self._bites_done += 1
            self.fx.add_bite(btn, self._nib_rel + self.face * 16 - 8 * self._bites_done * self.face)
        if self.state_t > 3.8:
            self.fall(vx=-self.face * 60, vy=-180)

    def _crumbs(self, n):
        for _ in range(n):
            self.fx.add("crumb", self.x + self.face * 22, self.y - 12,
                        vx=random.uniform(-60, 60), vy=random.uniform(-160, -40),
                        life=random.uniform(0.6, 1.1), size=random.uniform(0.7, 1.2))

    def _prank_title(self):
        lbl_ = getattr(self.win, "_title_lbl", None)
        if lbl_ is None:
            return
        try:
            self.title_restore = lbl_.text()
            lbl_.setText("MAoS  —  Mouse Assist of Support 🐭")
        except RuntimeError:
            return
        self.say("title")
        self._jump_in_place()

        def restore():
            try:
                if self.title_restore is not None:
                    lbl_.setText(self.title_restore)
            except RuntimeError:
                pass
            self.title_restore = None
        QTimer.singleShot(40000, restore)

    def _hide(self):
        lo, hi = self._bounds()
        side = 1 if self.x > (lo + hi) / 2 else -1
        edge = self.win.width() + 22 if side > 0 else -22
        self._hide_side = side
        self._go(edge, run=True, then=self._hidden)

    def _hidden(self):
        self.face = self._hide_side           # мордой за край окна — торчат попа и хвост
        self.x = self.win.width() + 14 if self._hide_side > 0 else -14
        self._set("hide")
        self.say("hide", 1.5)

    def _unhide(self):
        lo, hi = self._bounds()
        self._go(hi - 60 if self._hide_side > 0 else lo + 60)

    def _wiggle_tab(self):
        btns = [b for b in getattr(self.win, "_side_btns", []) if b.isVisible()]
        if not btns:
            return
        b = random.choice(btns)
        try:
            base = b.pos()
        except RuntimeError:
            return
        offs = [6, -6, 5, -5, 3, -3, 0]

        def step(i=0):
            try:
                if i >= len(offs):
                    b.move(base); return
                b.move(base.x() + offs[i], base.y())
                QTimer.singleShot(45, lambda: step(i + 1))
            except RuntimeError:
                pass
        step()
        self.say("alibi")

    # ── мемы: сбегать и принести ─────────────────────────────────────
    def fetch_meme(self, asked=False):
        if self.state in ("drag", "offscreen", "hide", "roll"):
            return
        if asked:
            now = time.time()
            # курсор ещё над мышкой — какое-то время не считаем это
            # поглаживанием или тычком
            self._quiet_until = now + 2.5
            self._cancel_boop()
            self._meme_asks = [t for t in self._meme_asks if now - t < 600] + [now]
            n = len(self._meme_asks)
            self.diary.count("meme_asked")
            if n > 3:
                # много мемов — злится; чем хуже отношения, тем резче
                self.rel_change(-2.5 * (n - 3), "мемы")
                if self.rel < -20 and random.random() < (0.45 if self.rel > -60 else 0.75):
                    self.rel_say("refuse", 2.4)
                    self.diary.note("refuse", merge=1800)
                    self._set("idle")
                    return
                self.rel_say("work", 2.6)
                self._meme_nag = True
        if self.loot is not None:
            self.return_loot(True)
        if self.on_perch is not None:
            self.fall(); return
        nag = getattr(self, "_meme_nag", False)
        self._meme_nag = False
        if self.sticker is not None:
            self.drop_sticker()
            if not nag:
                self.say("meme_again", 1.6)
        elif not nag:
            self.say("meme_go", 1.6)
        self.next_meme = time.time() + self._meme_gap()
        self.fetch_side = 1 if self.x > self.win.width() / 2 else -1
        edge = self.win.width() + 60 if self.fetch_side > 0 else -60
        self._return_empty = False
        self._go(edge, run=True, then=self._gone_for_meme)

    def _quiet(self):
        """Сразу после просьбы о меме и пока бежит за ним — не гладится и не тыкается."""
        if time.time() < getattr(self, "_quiet_until", 0.0):
            return True
        return (self.state in ("run", "walk") and self.target_x is not None
                and getattr(self, "after_walk", None) == self._gone_for_meme)

    def _cancel_boop(self):
        t = getattr(self, "_boop_timer", None)
        if t is not None:
            t.stop()

    def _gone_for_meme(self):
        self._set("offscreen")
        self.offscreen_until = time.time() + random.uniform(1.6, 3.0)

    def _return_with_meme(self):
        meme = self.pick_meme()
        st = PetMemeSticker(self.win, meme)
        st.dismissed.connect(self._sticker_dismissed)
        st.open_requested.connect(lambda m=meme: self.open_meme(m))
        self.sticker = st
        sw = st.card.width()
        W = self.win.width()
        lo, hi = self._bounds()
        self.face = -self.fetch_side                  # идёт в окно, стикер тянется сзади
        if self.face < 0:                             # пришла справа — стикер справа от неё
            self.x = W + 70
            tx_max = W - 60 - sw - 20
            tx = random.uniform(max(lo + 80, tx_max - 260), max(lo + 80, tx_max))
        else:                                         # слева — стикер слева
            self.x = -70.0
            tx_min = 60 + sw + 20
            tx = random.uniform(min(hi - 80, tx_min), min(hi - 80, tx_min + 260))
        st.side = self.face
        st.attach_to(self.tail_tip(), self._floor())
        self._go(tx, run=False, then=self._present)
        self.raise_all()

    def _present(self):
        self._set("present")
        self._quiet_until = max(getattr(self, "_quiet_until", 0.0), time.time() + 1.2)
        self.say("meme", 3.0)
        st = self.sticker
        secs = 90.0
        if st is not None and st.meme[0] == "text":
            secs = min(150.0, 45.0 + len(st.meme[1][1]) * 0.6)
        self.sticker_until = time.time() + secs
        self.next_think = time.time() + 8
        try:
            self.win._achv_track("pet_memes")
            self.win._achv_track("pet_fetched")
            self.diary.count("memes"); self.diary.note("meme", merge=1800)
        except Exception:
            pass
        try:
            save_config(self.win.config)
        except Exception:
            pass

    def _sticker_dismissed(self):
        self.drop_sticker()
        self.say("meme_dismiss", 1.8)
        self.next_meme = time.time() + self._meme_gap()

    def _leave_with_sticker(self):
        """Мем повисел — уносит его за край и возвращается налегке."""
        W = self.win.width()
        st = self.sticker
        extra = (st.card.width() + 80) if st is not None else 80
        edge = W + extra if self.face > 0 else -extra
        self.fetch_side = self.face
        self.say("meme_leave", 1.8)
        self._go(edge, run=False, then=self._left_with_sticker)

    def _left_with_sticker(self):
        self.drop_sticker()
        self._return_empty = True
        self._set("offscreen")
        self.offscreen_until = time.time() + random.uniform(1.2, 2.4)

    def _come_back(self):
        self._return_empty = False
        W = self.win.width()
        lo, hi = self._bounds()
        self.x = W + 50 if self.fetch_side > 0 else -50.0
        self.face = -self.fetch_side
        self._go(random.uniform(lo + 200, hi - 80))

    # ── игры ─────────────────────────────────────────────────────────
    def invite_game(self, kind=None):
        if self.game is not None or self.invite is not None:
            return
        if self.state in ("drag", "offscreen", "hide", "fall", "jump", "nibble"):
            return
        kind = kind or random.choice([g[0] for g in PET_GAMES])
        self._set("present")
        self.invite = PetInvite(self.win, kind)
        self.invite.accepted.connect(self.start_game)
        self.invite.declined.connect(self._invite_declined)
        self.invite.follow(self.anchor())
        self.bubble.hide()

    def _invite_declined(self, quiet=False):
        inv, self.invite = self.invite, None
        if inv is not None:
            try:
                inv.hide()
                inv.deleteLater()
            except RuntimeError:
                pass
        if not quiet:
            self.say("invite_no", 1.6)
        self._set("idle")

    def start_game(self, kind):
        cls = PET_GAME_CLASSES.get(kind)
        if cls is None:
            return
        if self.invite is not None:
            self._invite_declined(quiet=True)
        if self.game is not None:
            try:
                self.game.close_game()
            except RuntimeError:
                self.game = None
        self.drop_sticker()
        self.return_loot(quiet=True)
        self.on_perch = None
        self.jump_target = None
        self.target_x = None
        self.cheese = None
        self.show()
        self._set("idle")
        self.y = self._floor()
        self.say("invite_yes", 1.4)
        cls(self)

    def end_game(self):
        self.show()
        self.next_play = time.time() + self._play_gap()
        self.next_mischief = time.time() + self._mischief_gap()
        if self.y < self._floor() - 4:
            self.fall()
        else:
            self.y = self._floor()
            self._set("idle")
        self.raise_all()

    # ── сыр ──────────────────────────────────────────────────────────
    def feed(self):
        self._tease_cheese = False
        lo, hi = self._bounds()
        cx = max(lo + 40, min(hi - 40, self.x + random.choice([-1, 1]) * random.uniform(90, 200)))
        self.cheese = [cx, 70.0, 0.0, False]
        if self.on_perch is not None:
            self.fall()

    def _eat_cheese(self):
        self.cheese = None
        self._set("eat")
        if self._tease_cheese:
            self.say("teased_eat")
            self.rel_change(+2, "сыр")
        else:
            self.rel_change(+5, "сыр")
        self.fat = min(1.0, self.fat + PET_FAT_PER_FEED)
        self._fat_save()
        if not self._tease_cheese:
            if self.angry():
                self.say("fed")
            elif self.fat >= 0.95:
                self.say(random.choice(PET_FAT_PHRASES["fed_full"]))
            elif self.fat >= 0.6 and random.random() < 0.7:
                self.say(random.choice(PET_FAT_PHRASES["fed_fat"]))
            else:
                self.say("fed")
        self._tease_cheese = False
        self.happy = min(1.0, self.happy + 0.5)
        for _ in range(3):
            self.fx.add("heart", self.x + random.uniform(-10, 10), self.y - 50,
                        vx=random.uniform(-15, 15), vy=-40, life=1.1)
        try:
            self.win._achv_track("pet_fed")
        except Exception:
            pass

    # ── мышь пользователя ────────────────────────────────────────────
    def mousePressEvent(self, e):
        if self.game is not None:
            if e.button() == Qt.LeftButton:
                self.game.pet_pressed()
            elif e.button() == Qt.RightButton:
                self._menu(e.globalPos())
            return
        if e.button() == Qt.LeftButton:
            self.press_pos = e.globalPos()
            self.drag_off = e.pos()
            self.drag_moved = False
            self.drag_hist = [(time.time(), e.globalPos())]
        elif e.button() == Qt.RightButton:
            self._menu(e.globalPos())

    def mouseMoveEvent(self, e):
        if self.game is not None:
            return
        now = time.time()
        if e.buttons() & Qt.LeftButton and self.press_pos is not None:
            if not self.drag_moved and (e.globalPos() - self.press_pos).manhattanLength() > 5:
                self.drag_moved = True
                if self.state == "hide":
                    self.say("found")
                if self.cheese is not None and not self._tease_cheese:
                    # бежала к сыру — а её схватили
                    self._tease_cheese = True
                    self.rel_change(-6, "сыр")
                    self.rel_say("tease", 2.4)
                elif self.state == "roll":
                    self.rel_change(-1, "трясёт")
                self.on_perch = None
                self.jump_target = None
                self.target_x = None
                self._set("drag")
                self.setCursor(QCursor(Qt.ClosedHandCursor))
                if not self.bubble.isVisible():
                    self.say("drop", 1.4)
            if self.drag_moved:
                wp = self.win.mapFromGlobal(e.globalPos())
                self.x = float(wp.x() - self.drag_off.x() + self.W / 2)
                self.y = float(wp.y() - self.drag_off.y() + self.H - 4)
                self.x = max(10.0, min(self.win.width() - 10.0, self.x))
                self.y = max(60.0, min(self._floor(), self.y))
                self.drag_hist.append((now, e.globalPos()))
                self.drag_hist = [h for h in self.drag_hist if now - h[0] < 0.12]
                self._place()
            return
        # поглаживание: курсор ходит туда-сюда над мышкой
        if self.state in ("drag", "fall", "jump", "offscreen"):
            return
        last = getattr(self, "_hover_last", None)
        self._hover_last = e.pos()
        if last is None or now - self.stroke_t > 0.6:
            self.stroke = 0.0
        self.stroke_t = now
        if last is not None:
            self.stroke += abs(e.pos().x() - last.x()) + abs(e.pos().y() - last.y()) * 0.5
        if self.stroke > 160:
            self.stroke = 0.0
            self._petted()

    def leaveEvent(self, e):
        self._hover_last = None
        super().leaveEvent(e)

    def _petted(self):
        now = time.time()
        if self._quiet():
            self.stroke = 0.0
            return
        if self.rel < -20 and random.random() < (0.6 if self.rel > -60 else 0.85):
            # обижена — не даётся
            if now - getattr(self, "_pet_no_t", 0) > 2.5:
                self._pet_no_t = now
                self.rel_say("pet_no", 1.6)
                self.rel_change(+0.4, "гладит")
            return
        if now - getattr(self, "_pet_rel_t", 0) > 2.0:
            self._pet_rel_t = now
            self.rel_change(+1.5 if self.rel < 60 else +0.5, "гладит")
        if self.rel < -20 and self.state != "pet":
            # обижена, но погладить дала
            self.say("pet", 1.8)
            self._set("pet")
            return
        if self.state == "sleep":
            self.say("wake")
        if self.state == "hide":
            self._unhide(); return
        if self.state not in ("pet",):
            self.say("pet")
            try:
                self.win._achv_track("pet_petted")
            except Exception:
                pass
        if self.state not in ("nibble",):
            self._set("pet")
        self.happy = min(1.0, self.happy + 0.15)
        if self.rel >= -20:
            self.fx.add("heart", self.x + random.uniform(-12, 12), self.y - 52,
                        vx=random.uniform(-20, 20), vy=-55, life=1.2, size=random.uniform(0.8, 1.2))

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self.game is not None:
            return
        self.setCursor(QCursor(Qt.OpenHandCursor))
        if self.drag_moved:
            vx = vy = 0.0
            if len(self.drag_hist) >= 2:
                (t0, p0), (t1, p1) = self.drag_hist[0], self.drag_hist[-1]
                if t1 - t0 > 0.005:
                    vx = (p1.x() - p0.x()) / (t1 - t0)
                    vy = (p1.y() - p0.y()) / (t1 - t0)
            vx = max(-900.0, min(900.0, vx)); vy = max(-900.0, min(600.0, vy))
            speed = math.hypot(vx, vy)
            if speed > 650:
                # швырнули — обида тем сильнее, чем чаще
                now = time.time()
                self._throws = [t for t in self._throws if now - t < 30] + [now]
                self.rel_change(-(2.0 + speed / 450.0) * (1 + 0.5 * (len(self._throws) - 1)), "бросок")
                self.rel_say("throw", 2.2)
            self.fall(vx, vy)
        else:
            # «буп» по носу
            if self.loot is not None:
                self.return_loot(True)
            elif self.state == "hide":
                self.say("found"); self._unhide()
            elif self.state == "sleep":
                self._set("idle"); self.say("wake")
            elif self.state in ("idle", "walk", "pet", "present", "boop") and not self._quiet():
                # ждём: если это первый клик двойного — тычка не будет
                if getattr(self, "_boop_timer", None) is None:
                    self._boop_timer = QTimer(self)
                    self._boop_timer.setSingleShot(True)
                    self._boop_timer.timeout.connect(self._boop)
                self._boop_timer.start(200)
        self.press_pos = None
        self.drag_moved = False

    def _boop(self):
        if self._quiet() or self.game is not None:
            return
        if self.state in ("idle", "walk", "pet", "present", "boop"):
            self._set("boop"); self.say("boop", 1.3)
            if self.rel >= -20:
                self.fx.add("heart", self.x, self.y - 52, vy=-50, life=0.9, size=0.8)
            else:
                self.fx.add("text", self.x + random.uniform(-8, 8), self.y - 58, vy=-35, life=1.0,
                            size=0.9, text="💢")
                if self.rel < -60 and random.random() < 0.5:
                    self.rel_change(-0.5, "тык")       # в бешенстве тычки злят ещё сильнее

    def mouseDoubleClickEvent(self, e):
        self._cancel_boop()
        if self.game is not None:
            if e.button() == Qt.LeftButton:
                self.game.pet_pressed()       # быстрые клики в «Поймай мышку» — тоже поимка
            return
        if e.button() == Qt.LeftButton:
            self.fetch_meme(asked=True)

    def _visit_note(self, prof):
        owner = prof.get("owner") or prof.get("user")
        with _faulthandler_paused():
            text, ok = QInputDialog.getText(self.win, "Записка", "Что передать %s?" % owner)
        text = (text or "").strip()[:140]
        if ok and text:
            self.visit(prof, "note", text)

    def _menu(self, gpos):
        m = QMenu(self.win)
        m.addAction("🧀  Покормить сыром", self.feed)
        key, title = self.rel_level()
        hdr = m.addAction("%s  ·  %+d" % (title, round(self.rel)))
        hdr.setEnabled(False)
        m.addSeparator()
        m.addAction("🖼  Принеси мем", lambda: self.fetch_meme(asked=True))
        if self.state == "sleep":
            m.addAction("☀  Разбудить", lambda: (self._set("idle"), self.say("wake")))
        else:
            m.addAction("💤  Уложить спать", lambda: self._set("sleep"))
        if self.sticker is not None:
            m.addAction("🧹  Убрать мем", self._sticker_dismissed)
        gm = m.addMenu("🎮  Поиграть")
        for gid, ico, name, _inv in PET_GAMES:
            gm.addAction("%s  %s" % (ico, name), lambda g=gid: self.start_game(g))
        if self.game is not None:
            m.addAction("⏹  Закончить игру", self.game.close_game)
        ql = self.quest_lines()
        if ql:
            m.addSeparator()
            qd = all(h >= n for _t, h, n in ql)
            a = m.addAction("⭐  Задание дня выполнено!" if qd else "📋  Задание дня:")
            a.setEnabled(False)
            if not qd:
                for t_, h_, n_ in ql:
                    a = m.addAction("      %s %s  (%d/%d)" % ("✔" if h_ >= n_ else "•", t_, h_, n_))
                    a.setEnabled(False)
        cols = self.colleagues()
        sm = m.addMenu("👋  В гости")
        if not cols:
            a = sm.addAction("никого из коллег с мышкой нет в сети" if self.cfg("pet_social", True)
                             else "мышки коллег выключены в настройках")
            a.setEnabled(False)
        for prof in cols[:15]:
            owner = prof.get("owner") or prof.get("user")
            sub = sm.addMenu("🐭 %s — %s" % (prof.get("name") or "Мышка", owner))
            sub.addAction("👋  Сходить в гости", lambda pr=prof: self.visit(pr, "hello"))
            sub.addAction("🧀  Отнести сыр", lambda pr=prof: self.visit(pr, "cheese"))
            sub.addAction("🖼  Отнести мем", lambda pr=prof: self.visit(pr, "meme"))
            sub.addAction("✉  Передать записку…", lambda pr=prof: self._visit_note(pr))
        m.addSeparator()
        m.addAction("📔  Дневник мышки", self.open_diary)
        m.addAction("📊  Итоги недели", lambda: self.open_diary(week=True))
        m.addAction("👗  Гардероб", lambda: self.win._pet_action("wardrobe"))
        m.addAction("⚙  Настройки питомца", self._open_settings)
        m.addAction("🙈  Спрятать до перезапуска", self.hide_pet)

        def _retext(menu):
            for a in menu.actions():
                if a.menu() is not None:
                    a.menu().setTitle(pet_txt(a.menu().title()))
                    _retext(a.menu())
                elif a.text():
                    a.setText(pet_txt(a.text()))
        _retext(m)
        m.exec_(gpos)

    def _open_settings(self):
        sp = getattr(self.win, "_settings_panel", None)
        if sp is None:
            return
        try:
            sp.show_below(self.win.settings_btn)
            sp.open_pet_tab()
        except Exception:
            pass

    def hide_pet(self):
        if self.game is not None:
            try:
                self.game.close_game()
            except RuntimeError:
                pass
            self.game = None
        if self.invite is not None:
            self._invite_declined(quiet=True)
        self.timer.stop()
        self.return_loot(quiet=True)
        self._spree = 0
        try:
            if self.dark is not None:
                self.dark.deleteLater()
        except RuntimeError:
            pass
        self.dark = None
        for w in [self.fx, self.bubble] + ([self.sticker] if self.sticker else []):
            try:
                w.hide()
            except RuntimeError:
                pass
        self.hide()

    def save_rel(self):
        try:
            self.win.config["pet_rel"] = round(self.rel, 1)
            save_config(self.win.config)
        except Exception:
            pass

    def shutdown(self):
        self.save_rel()
        try:
            self.diary.touch(self.rel)
            self.diary.save(force=True)
        except Exception:
            pass
        if _PET_HOOK[0] is self:
            _PET_HOOK[0] = None
        if self.guest is not None:
            try:
                self.guest.close_guest()
            except RuntimeError:
                pass
        if self.diary_dlg is not None:
            try:
                self.diary_dlg.close()
            except RuntimeError:
                pass
        self.hide_pet()
        if self.title_restore is not None:
            try:
                self.win._title_lbl.setText(self.title_restore)
            except Exception:
                pass
        for w in [self.fx, self.bubble] + ([self.sticker] if self.sticker else []):
            try:
                w.deleteLater()
            except RuntimeError:
                pass
        self.deleteLater()

    def on_resize(self):
        self.fx.setGeometry(self.win.rect())
        if self.game is not None:
            try:
                self.game.setGeometry(self.win.rect())
            except RuntimeError:
                self.game = None
        lo, hi = self._bounds()
        if self.state not in ("offscreen", "hide"):
            self.x = max(lo, min(hi, self.x))
        if self.state in ("idle", "walk", "run", "sleep", "pet", "boop", "eat", "present", "dizzy"):
            self.y = self._floor()
        self._place()

    def on_tab_changed(self):
        # сидела на кнопке другой вкладки (или летела к ней) — падает
        if self.state == "nibble" or getattr(self, "jump_target", None) is not None:
            self.fall()
        self._spree = 0
        QTimer.singleShot(400, self.raise_all)

    # ── отрисовка ────────────────────────────────────────────────────
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        # координаты: (0,0) — точка лапок, мышка смотрит вправо
        p.translate(self.W / 2.0, self.H - 4.0)
        st = self.state
        t = self.phase
        if st == "drag":
            p.rotate(math.sin(t * 9) * 8)
        if st == "roll":
            # свернулась в комочек и кувыркается
            p.translate(0, -17)
            p.rotate(self.roll_ang)
            p.scale(0.74, 0.74)
            p.translate(0, 17)
        if self.face < 0:
            p.scale(-1, 1)
        self._draw_mouse(p, "dizzy" if st == "roll" else st, t)
        p.end()

    def _draw_mouse(self, p, st, t):
        pet_draw_figure(p, st, t, self.look_now(), vy=self.vy, state_t=self.state_t,
                        holding=self.sticker is not None, happy=self.happy, blink=self.blink,
                        rel=self.rel, backpack=time.time() < self._backpack_until)

    def paint_cheese(self, p):
        if self.cheese is None:
            return
        x, y = self.cheese[0], self.cheese[1]
        if self.look_now().get("species") == "bee":
            # горшочек мёда
            p.setPen(Qt.NoPen)
            p.setBrush(RawQColor(180, 83, 9))
            p.drawRoundedRect(QRectF(x - 9, y - 15, 18, 15), 6, 6)
            p.setBrush(RawQColor(146, 64, 14))
            p.drawRoundedRect(QRectF(x - 10, y - 17, 20, 4), 2, 2)
            p.setBrush(RawQColor(250, 204, 21))
            drip = QPainterPath()
            drip.moveTo(x - 8, y - 14); drip.lineTo(x + 8, y - 14)
            drip.quadTo(x + 7, y - 9, x + 4, y - 9); drip.quadTo(x + 2, y - 5, x, y - 9)
            drip.quadTo(x - 4, y - 7, x - 8, y - 12); drip.closeSubpath()
            p.drawPath(drip)
            p.setBrush(RawQColor(255, 255, 255, 90))
            p.drawEllipse(QPointF(x - 4, y - 6), 1.6, 2.6)
            return
        if self.look_now().get("species") == "fox":
            # горсть ягод: клубничка, две малинки, черничка и листик
            p.setPen(Qt.NoPen)
            p.setBrush(RawQColor(34, 139, 34))
            leaf = QPainterPath()
            leaf.moveTo(x - 2, y - 9); leaf.quadTo(x + 5, y - 15, x + 10, y - 11); leaf.quadTo(x + 4, y - 7, x - 2, y - 9)
            p.drawPath(leaf)
            for bx, by_, r, col in ((x - 7, y - 3.4, 3.4, (190, 24, 93)), (x - 1, y - 3.6, 3.6, (220, 38, 38)),
                                    (x + 6, y - 3.2, 3.2, (79, 70, 229)), (x + 2, y - 8, 3.2, (225, 29, 72))):
                p.setBrush(RawQColor(*col))
                p.drawEllipse(QPointF(bx, by_), r, r)
                p.setBrush(RawQColor(255, 255, 255, 150))
                p.drawEllipse(QPointF(bx - r * 0.35, by_ - r * 0.35), r * 0.28, r * 0.28)
            p.setBrush(RawQColor(255, 240, 200, 200))           # семечки на клубничке
            for dx, dy in ((-1.6, -3.6), (0.6, -2.6), (-0.6, -1.6), (1.4, -4.6)):
                p.drawEllipse(QPointF(x - 1 + dx + 0.6, y + dy - 0.4), 0.45, 0.6)
            return
        if self.look_now().get("species") == "owl":
            # червячок: извивается, пока лежит
            t = time.time()
            p.setPen(Qt.NoPen)
            for i in range(6):
                k = i / 5.0
                cx = x - 10 + i * 4
                cy = y - 3 - math.sin(t * 6 + i * 0.9) * 1.6
                p.setBrush(RawQColor(236, 120, 150) if i % 2 == 0 else RawQColor(222, 96, 130))
                p.drawEllipse(QPointF(cx, cy), 3.2 - k * 0.6 if i else 3.0, 3.0 - k * 0.5 if i else 2.8)
            p.setBrush(RawQColor(17, 24, 39))
            p.drawEllipse(QPointF(x + 10.5, y - 4.2 - math.sin(t * 6 + 4.5) * 1.6), 0.8, 0.8)
            return
        path = QPainterPath()
        path.moveTo(x - 11, y)
        path.lineTo(x + 11, y)
        path.lineTo(x + 11, y - 9)
        path.lineTo(x - 11, y - 3)
        path.closeSubpath()
        p.setPen(QPen(RawQColor(202, 138, 4), 1))
        p.setBrush(RawQColor(250, 204, 21))
        p.drawPath(path)
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(202, 138, 4))
        p.drawEllipse(QPointF(x - 3, y - 3), 1.8, 1.4)
        p.drawEllipse(QPointF(x + 5, y - 5), 1.5, 1.2)

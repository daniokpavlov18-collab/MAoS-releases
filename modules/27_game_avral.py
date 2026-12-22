# -*- coding: utf-8 -*-
# MAoS · модуль «game_avral» — игра: аврал (выживание).
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class AvralGame:
    def __init__(self, seed=None, view=(960, 600), meta=None, tier=0):
        self.meta = dict(meta or {})          # купленные в магазине улучшения
        self.tier = max(0, min(len(AVRAL_TIERS) - 1, int(tier)))
        self.tier_cfg = AVRAL_TIERS[self.tier]
        self.endless = bool(self.tier_cfg.get("endless"))
        self.rnd = random.Random(seed)
        self.view_w, self.view_h = view
        self.t = 0.0
        self.px = self.py = 0.0
        self.face = 1.0                      # куда смотрит (для патч-корда)
        self.base_hp = 100.0 + 8 * self.meta.get("hp", 0)
        self.hp = self.base_hp
        self.rerolls = self.meta.get("reroll", 0)
        self.revives = self.meta.get("revive", 0)
        self.boss_killed = False
        self.level, self.xp, self.xp_need = 1, 0, self._need(1)
        self.kills = 0
        self.weapons = {"ping": 1}
        self.passives = {}
        self.items = set()
        self.enemies, self.projs, self.gems, self.pizzas, self.zones = [], [], [], [], []
        self.bots, self.waves = [], []           # турели «Скрипт-бота» и волны «Рассылки»
        self.fx = []                         # визуальные события: удары, молнии, цифры урона
        self.cd = {}
        self.spawn_acc = 0.0
        self.next_elite = 240.0
        self.boss_spawned = False
        self.boss_plan = self.rnd.sample(AVRAL_BOSS_POOL, 3) + ["server"]
        self.boss_idx = 0
        self.bosses_killed = 0
        self.ebullets = []          # снаряды боссов
        self.cage = None            # зона «серверной», из которой не выйти
        self.state = "play"                  # play / levelup / over / win
        self.choices, self.pending = [], 0
        self._orb_angle = 0.0
        self._aura_acc = self._zone_acc = 0.0

    # ── характеристики ─────────────────────────────────────────────
    @staticmethod
    def _need(lvl):
        return int(3 + lvl * 2 + lvl ** 1.3)

    def _imod(self, key):
        """Сумма надбавок предметов к характеристике."""
        return sum(AVRAL_ITEMS[i]["mods"].get(key, 0) for i in self.items)

    def has_syn(self, weapon):
        it = AVRAL_SYNERGY.get(weapon)
        return bool(it) and it in self.items and weapon in self.weapons

    def max_hp(self):
        return self.base_hp + 20 * self.passives.get("chair", 0) + self._imod("hp")

    def speed(self):
        return 130.0 * max(0.5, 1 + 0.08 * self.passives.get("coffee", 0) + 0.03 * self.meta.get("speed", 0)
                           + self._imod("speed"))

    def cd_mult(self):
        return max(0.4, 1 - 0.07 * self.passives.get("reglament", 0) - 0.03 * self.meta.get("cooldown", 0)
                   + self._imod("cd"))

    def dmg_mult(self):
        return max(0.3, 1 + 0.10 * self.passives.get("training", 0) + 0.04 * self.meta.get("damage", 0)
                   + self._imod("dmg"))

    def pickup_r(self):
        return 70.0 * max(0.3, 1 + 0.35 * self.passives.get("wifi", 0) + 0.08 * self.meta.get("magnet", 0)
                          + self._imod("pickup"))

    def armor(self):
        # может быть и отрицательной (предмет с минусом «+% получаемого урона»)
        return max(-0.5, min(0.6, 0.07 * self.passives.get("antivirus", 0) + 0.02 * self.meta.get("armor", 0)
                             + self._imod("armor")))

    def xp_mult(self):
        return max(0.3, 1 + 0.04 * self.meta.get("xp", 0) + self._imod("xp"))

    def _overtime(self):
        """Сверхурочные после 10:00: враги бьют сильнее с каждой минутой."""
        if not self.endless or self.t <= AVRAL_WIN_TIME:
            return 1.0
        return 1.0 + (self.t - AVRAL_WIN_TIME) / 150.0

    def premia(self):
        """Премия за смену (валюта магазина)."""
        base = (self.kills / 8 + self.t / 60 * 8 + self.level * 3 + 35 * self.bosses_killed
                + (75 if self.boss_killed else 0) + (150 if self.state == "win" else 0))
        return int(base * self.tier_cfg["premia"] * (1 + self._imod("premia")))

    def w(self, key):
        s = dict(AVRAL_WEAPONS[key]["lv"][self.weapons[key] - 1])
        if self.has_syn(key):                       # связка «оружие + предмет»
            if key == "ping":
                s["n"] += 1; s["pspd"] = 380 * 1.3
            elif key == "reboot":
                s["r"] *= 1.25
            elif key == "cable":
                s["rng"] *= 1.4; s["both"] = True
            elif key == "backups":
                s["n"] += 1; s["spd"] *= 1.25
            elif key == "rdp":
                s["k"] += 1; s["aoe"] = 42
            elif key == "firewall":
                s["r"] *= 1.3; s["life"] = 4.5
            elif key == "printer":
                s["n"] += 2; s["life"] *= 1.4
            elif key == "mouse":
                s["n"] += 1; s["dmg"] *= 1.3; s["back"] *= 1.25
            elif key == "mailing":
                s["r"] *= 1.3; s["slow"] = min(0.7, s["slow"] + 0.15); s["dur"] *= 1.5
            elif key == "bot":
                s["n"] += 1; s["life"] *= 1.5; s["rate"] *= 0.8
        return s

    # ── сетка для быстрого поиска врагов рядом ─────────────────────
    def _build_grid(self):
        g = {}
        for e in self.enemies:
            g.setdefault((int(e["x"] // 64), int(e["y"] // 64)), []).append(e)
        self._grid = g

    def _near(self, x, y, r):
        g = self._grid
        for cx in range(int((x - r) // 64), int((x + r) // 64) + 1):
            for cy in range(int((y - r) // 64), int((y + r) // 64) + 1):
                for e in g.get((cx, cy), ()):
                    yield e

    # ── урон ───────────────────────────────────────────────────────
    def _hit(self, e, dmg, show=True):
        if e["dead"]:
            return
        if e["type"] == "thin" and self.rnd.random() < 0.4:          # Тонкий клиент уворачивается
            if len(self.fx) < 120:
                self.fx.append({"k": "num", "x": e["x"], "y": e["y"] - e["r"], "v": 0, "t": "мимо", "age": 0.0, "life": 0.6})
            a = self.rnd.uniform(0, 2 * math.pi)
            e["x"] += math.cos(a) * 18
            e["y"] += math.sin(a) * 18
            return
        dmg *= self.dmg_mult()
        e["hp"] -= dmg
        e["flash"] = 0.12
        if show and len(self.fx) < 120:
            self.fx.append({"k": "num", "x": e["x"], "y": e["y"] - e["r"], "v": dmg, "age": 0.0, "life": 0.6})
        if e["hp"] <= 0:
            e["dead"] = True
            self.kills += 1
            if e["type"] == "server":
                self.boss_killed = True
                self.cage = None
                self.fx.append({"k": "banner", "text": "✅ Сервер поднят — серверная открыта", "age": 0.0, "life": 2.5})
            if e.get("boss"):
                self.bosses_killed += 1
            self.gems.append({"x": e["x"], "y": e["y"], "v": e["xp"], "pull": False})
            if self.rnd.random() < (0.5 if (e["type"] == "director" or e.get("boss")) else 0.008):
                self.pizzas.append({"x": e["x"] + 8, "y": e["y"]})

    # ── спавн ──────────────────────────────────────────────────────
    def _ring_pos(self):
        a = self.rnd.uniform(0, 2 * math.pi)
        d = math.hypot(self.view_w, self.view_h) / 2 + 40
        return self.px + math.cos(a) * d, self.py + math.sin(a) * d

    def _spawn(self, kind, x=None, y=None):
        if len(self.enemies) >= AVRAL_MAX_ENEMIES and kind != "director" and kind not in AVRAL_BOSSES:
            return
        base = AVRAL_ENEMIES[kind]
        if x is None:
            x, y = self._ring_pos()
        hp_mul = (1 + self.t / 115.0) * self.tier_cfg["hp"]
        if self.endless and self.t > AVRAL_WIN_TIME:          # и крепче
            hp_mul *= 1 + (self.t - AVRAL_WIN_TIME) / 300.0
        self.enemies.append({"type": kind, "x": x, "y": y, "hp": base["hp"] * hp_mul, "max": base["hp"] * hp_mul,
                             "spd": base["spd"] * self.rnd.uniform(0.9, 1.1), "dmg": base["dmg"] * (1 + self.t / 400.0) * self.tier_cfg["dmg"] * self._overtime(),
                             "r": base["r"], "xp": base["xp"], "flash": 0.0, "orb_cd": 0.0, "dead": False})

    def _spawn_tick(self, dt):
        cap = 9.0 + (max(0.0, self.t - AVRAL_WIN_TIME) / 30.0 if self.endless else 0.0)   # сверхурочные: врагов всё больше
        rate = min(min(cap, 16.0), 0.6 + self.t / 70.0) * self.tier_cfg["spawn"]
        if self.cage:
            rate *= 0.5                     # пока серверная закрыта — проблем вдвое меньше
        self.spawn_acc += rate * dt
        while self.spawn_acc >= 1:
            self.spawn_acc -= 1
            pool = [("ticket", 10.0)]
            if self.t > 45:
                pool.append(("urgent", 4 + self.t / 60))
            if self.t > 110:
                pool.append(("frozen", 2 + self.t / 120))
            if self.t > 170:
                pool.append(("virus", 1.0))
            kind = self.rnd.choices([k for k, _ in pool], [w for _, w in pool])[0]
            if kind == "virus":                      # вирусы приходят роем
                x, y = self._ring_pos()
                for _ in range(6):
                    self._spawn("virus", x + self.rnd.uniform(-30, 30), y + self.rnd.uniform(-30, 30))
            else:
                self._spawn(kind)
        # сначала боссы (по расписанию), потом звонок директора — и только если босса на поле нет
        if self.t >= self._boss_time(self.boss_idx) and (self.endless or self.boss_idx < len(AVRAL_BOSS_TIMES)):
            if self.boss_idx < len(self.boss_plan):
                kind = self.boss_plan[self.boss_idx]
            elif (self.boss_idx - 3) % 5 == 0:
                kind = "server"                 # сверхурочные: сервер снова падает каждые 10 минут
            else:
                kind = self.rnd.choice(AVRAL_BOSS_POOL)
            self.boss_idx += 1
            if kind == "server" and self.cage:
                return                          # прошлый ещё не поднят — не запираем повторно
            self._spawn_boss(kind)
        if self.t >= self.next_elite:
            self.next_elite += 60.0
            if not self.cage and not any(e.get("boss") for e in self.enemies):
                self._spawn("director")
                self.fx.append({"k": "banner", "text": "📞 Звонит директор!", "age": 0.0, "life": 2.5})

    def _boss_time(self, idx):
        if idx < len(AVRAL_BOSS_TIMES):
            return AVRAL_BOSS_TIMES[idx]
        return AVRAL_BOSS_TIMES[-1] + 120.0 * (idx - len(AVRAL_BOSS_TIMES) + 1)

    def _spawn_boss(self, kind):
        self.fx.append({"k": "banner", "text": AVRAL_BOSS_BANNERS[kind], "age": 0.0, "life": 3.0})
        if kind == "twins":
            x, y = self._ring_pos()
            self._spawn("fat", x, y)
            self._spawn("thin", x + 40, y)
        else:
            self._spawn(kind)
        if kind == "server":
            self.boss_spawned = True
            self.cage = {"x": self.px, "y": self.py, "r": 340.0}   # серверная вокруг игрока
        for e in self.enemies[-2:]:
            if e["type"] in AVRAL_BOSSES:
                e["boss"] = True
                e["ab_t"] = 2.5 + self.rnd.uniform(0, 1.0)          # до первой способности
                e["phase"] = "walk"
                if e["type"] != "server":
                    e["stay"] = AVRAL_BOSS_STAY

    # ── оружие ─────────────────────────────────────────────────────
    def _ready(self, key, cd, dt):
        self.cd[key] = self.cd.get(key, 0.0) - dt
        if self.cd[key] <= 0:
            self.cd[key] = cd * self.cd_mult()
            return True
        return False

    def _weapons(self, dt):
        W = self.weapons
        if "ping" in W:
            s = self.w("ping")
            if self._ready("ping", s["cd"], dt) and self.enemies:
                tg = sorted(self.enemies, key=lambda e: (e["x"] - self.px) ** 2 + (e["y"] - self.py) ** 2)[:s["n"]]
                for k in range(s["n"]):
                    e = tg[k % len(tg)]
                    a = math.atan2(e["y"] - self.py, e["x"] - self.px) + (k // len(tg)) * 0.15
                    sp = s.get("pspd", 380)
                    self.projs.append({"x": self.px, "y": self.py, "vx": math.cos(a) * sp, "vy": math.sin(a) * sp,
                                       "dmg": s["dmg"], "pierce": s["pierce"], "life": 1.4, "hit": set()})
        if "reboot" in W:
            s = self.w("reboot")
            self._aura_acc += dt
            if self._aura_acc >= 0.25:
                self._aura_acc -= 0.25
                for e in list(self._near(self.px, self.py, s["r"] + 40)):
                    if (e["x"] - self.px) ** 2 + (e["y"] - self.py) ** 2 <= (s["r"] + e["r"]) ** 2:
                        self._hit(e, s["dps"] * 0.25, show=False)
        if "cable" in W:
            s = self.w("cable")
            if self._ready("cable", s["cd"], dt):
                for d in ([self.face, -self.face] if s["both"] else [self.face]):
                    x0, x1 = sorted((self.px, self.px + d * s["rng"]))
                    self.fx.append({"k": "whip", "x": self.px, "y": self.py, "d": d, "rng": s["rng"], "age": 0.0, "life": 0.18})
                    for e in list(self._near((x0 + x1) / 2, self.py, s["rng"] / 2 + 30)):
                        if x0 - e["r"] <= e["x"] <= x1 + e["r"] and abs(e["y"] - self.py) <= 28 + e["r"]:
                            self._hit(e, s["dmg"])
        if "backups" in W:
            s = self.w("backups")
            self._orb_angle += s["spd"] * dt
            for i in range(s["n"]):
                a = self._orb_angle + i * 2 * math.pi / s["n"]
                ox, oy = self.px + math.cos(a) * 78, self.py + math.sin(a) * 78
                for e in list(self._near(ox, oy, 40)):
                    if e["orb_cd"] <= 0 and (e["x"] - ox) ** 2 + (e["y"] - oy) ** 2 <= (14 + e["r"]) ** 2:
                        self._hit(e, s["dmg"])
                        e["orb_cd"] = 0.5
                        dx, dy = e["x"] - self.px, e["y"] - self.py
                        dl = math.hypot(dx, dy) or 1
                        e["x"] += dx / dl * 10
                        e["y"] += dy / dl * 10
        if "rdp" in W:
            s = self.w("rdp")
            if self._ready("rdp", s["cd"], dt):
                half = math.hypot(self.view_w, self.view_h) / 2
                vis = [e for e in self.enemies if not e["dead"] and abs(e["x"] - self.px) < self.view_w / 2
                       and abs(e["y"] - self.py) < self.view_h / 2]
                for e in self.rnd.sample(vis, min(s["k"], len(vis))):
                    aoe = s.get("aoe", 30)
                    self.fx.append({"k": "bolt", "x": e["x"], "y": e["y"], "age": 0.0, "life": 0.25, "aoe": aoe})
                    for e2 in list(self._near(e["x"], e["y"], aoe + 10)):
                        if (e2["x"] - e["x"]) ** 2 + (e2["y"] - e["y"]) ** 2 <= (aoe + e2["r"]) ** 2:
                            self._hit(e2, s["dmg"])
        if "firewall" in W:
            s = self.w("firewall")
            if self._ready("firewall", s["cd"], dt):
                self.zones.append({"x": self.px, "y": self.py, "r": s["r"], "dps": s["dps"],
                                   "life": s.get("life", 3.0), "age": 0.0})
        def _nearest():
            if not self.enemies:
                return None
            return min(self.enemies, key=lambda e: (e["x"] - self.px) ** 2 + (e["y"] - self.py) ** 2)
        if "printer" in W:
            s = self.w("printer")
            if self._ready("printer", s["cd"], dt):
                e = _nearest()
                base = math.atan2(e["y"] - self.py, e["x"] - self.px) if e else (0 if self.face > 0 else math.pi)
                for k in range(s["n"]):
                    a = base + (k - (s["n"] - 1) / 2) * (s["spread"] / max(1, s["n"] - 1))
                    self.projs.append({"kind": "paper", "x": self.px, "y": self.py, "vx": math.cos(a) * 420,
                                       "vy": math.sin(a) * 420, "dmg": s["dmg"], "pierce": s["pierce"],
                                       "life": s["life"], "hit": set()})
        if "mouse" in W:
            s = self.w("mouse")
            if self._ready("mouse", s["cd"], dt) and self.enemies:
                tg = sorted(self.enemies, key=lambda e: (e["x"] - self.px) ** 2 + (e["y"] - self.py) ** 2)
                for k in range(s["n"]):
                    e = tg[min(k * 3, len(tg) - 1)]
                    a = math.atan2(e["y"] - self.py, e["x"] - self.px)
                    self.projs.append({"kind": "mouse", "x": self.px, "y": self.py, "vx": math.cos(a) * 450,
                                       "vy": math.sin(a) * 450, "dmg": s["dmg"], "pierce": 999, "life": 4.0,
                                       "out": 0.38, "back": s["back"], "hit": set()})
        if "mailing" in W:
            s = self.w("mailing")
            if self._ready("mailing", s["cd"], dt):
                self.waves.append({"x": self.px, "y": self.py, "r": 0.0, "R": s["r"], "dmg": s["dmg"],
                                   "slow": s["slow"], "dur": s["dur"], "hit": set()})
        for wv in self.waves:
            prev = wv["r"]
            wv["r"] = min(wv["R"], wv["r"] + wv["R"] / 0.6 * dt)
            for e in list(self._near(wv["x"], wv["y"], wv["r"] + 40)):
                if id(e) in wv["hit"] or e["dead"]:
                    continue
                dx, dy = e["x"] - wv["x"], e["y"] - wv["y"]
                d = math.hypot(dx, dy) or 1
                if d <= wv["r"] + e["r"]:
                    wv["hit"].add(id(e))
                    self._hit(e, wv["dmg"])
                    k = wv["slow"] * (0.5 if e["type"] == "server" else 1.0)   # босс замедляется вдвое слабее
                    if k >= e.get("slow", 0) or e.get("slow_t", 0) <= 0:
                        e["slow"] = k
                    e["slow_t"] = max(e.get("slow_t", 0), wv["dur"])
        self.waves = [wv for wv in self.waves if wv["r"] < wv["R"]]
        if "bot" in W:
            s = self.w("bot")
            if self._ready("bot", s["cd"], dt):
                for k in range(s["n"]):
                    a = self.rnd.uniform(0, 2 * math.pi)
                    self.bots.append({"x": self.px + math.cos(a) * 40, "y": self.py + math.sin(a) * 40,
                                      "life": s["life"], "max": s["life"], "cd": 0.0, "rate": s["rate"], "dmg": s["dmg"]})
                self.bots = self.bots[-s["n"] * 2:]                # старые уступают место новым
        for b in self.bots:
            b["life"] -= dt
            b["cd"] -= dt
            if b["cd"] <= 0:
                tg = [e for e in self._near(b["x"], b["y"], 260)
                      if (e["x"] - b["x"]) ** 2 + (e["y"] - b["y"]) ** 2 <= 260 ** 2]
                if tg:
                    e = min(tg, key=lambda q: (q["x"] - b["x"]) ** 2 + (q["y"] - b["y"]) ** 2)
                    a = math.atan2(e["y"] - b["y"], e["x"] - b["x"])
                    self.projs.append({"kind": "botshot", "x": b["x"], "y": b["y"], "vx": math.cos(a) * 460,
                                       "vy": math.sin(a) * 460, "dmg": b["dmg"], "pierce": 1, "life": 0.7, "hit": set()})
                    b["cd"] = b["rate"] * self.cd_mult()
        self.bots = [b for b in self.bots if b["life"] > 0]
        self._zone_acc += dt
        if self._zone_acc >= 0.25:
            self._zone_acc -= 0.25
            for z in self.zones:
                for e in list(self._near(z["x"], z["y"], z["r"] + 40)):
                    if (e["x"] - z["x"]) ** 2 + (e["y"] - z["y"]) ** 2 <= (z["r"] + e["r"]) ** 2:
                        self._hit(e, z["dps"] * 0.25, show=False)

    def _die(self):
        """Здоровье кончилось: «Второе дыхание» (если куплено) или конец смены.
        -> True, если смена окончена."""
        if self.revives > 0:
            self.revives -= 1
            self.hp = self.max_hp() * 0.5
            for e in self.enemies:                        # отбрасываем всех рядом
                dx, dy = e["x"] - self.px, e["y"] - self.py
                d = math.hypot(dx, dy) or 1
                if d < 180:
                    e["x"] += dx / d * (200 - d)
                    e["y"] += dy / d * (200 - d)
            self.ebullets = []
            self.fx.append({"k": "banner", "text": "💪 Второе дыхание!", "age": 0.0, "life": 2.5})
            return False
        self.hp = 0
        self.state = "over"
        return True

    # ── способности боссов ─────────────────────────────────────────
    def _shoot(self, e, n, spread, speed, dmg):
        base = math.atan2(self.py - e["y"], self.px - e["x"])
        for k in range(n):
            a = base + ((k - (n - 1) / 2) * (spread / max(1, n - 1)) if n > 1 else 0)
            self.ebullets.append({"x": e["x"], "y": e["y"], "vx": math.cos(a) * speed, "vy": math.sin(a) * speed,
                                  "dmg": dmg * self.tier_cfg["dmg"], "life": 5.0, "kind": e["type"]})

    def _boss_ability(self, e, dt):
        if "stay" in e:
            e["stay"] -= dt
            if e["stay"] <= 0 and not e["dead"]:
                e["dead"] = True                        # ушёл сам: ни опыта, ни награды
                self.fx.append({"k": "banner", "text": AVRAL_BOSS_LEAVE.get(e["type"], "Босс ушёл"),
                                "age": 0.0, "life": 2.5})
                return
        slow = 1 - e.get("slow", 0) if e.get("slow_t", 0) > 0 else 1.0
        e["ab_t"] -= dt
        kind = e["type"]
        if kind == "deadline":                          # рывок: замах → бросок по прямой
            if e["phase"] == "walk" and e["ab_t"] <= 0:
                e["phase"], e["ab_t"] = "wind", 0.8
                a = math.atan2(self.py - e["y"], self.px - e["x"])
                e["dir"] = (math.cos(a), math.sin(a))
            elif e["phase"] == "wind" and e["ab_t"] <= 0:
                e["phase"], e["ab_t"] = "dash", 0.55
            elif e["phase"] == "dash":
                e["x"] += e["dir"][0] * 430 * slow * dt
                e["y"] += e["dir"][1] * 430 * slow * dt
                if e["ab_t"] <= 0:
                    e["phase"], e["ab_t"] = "walk", 3.2
        elif kind == "glavbuh" and e["ab_t"] <= 0:      # веер отчётов
            self._shoot(e, 5, 0.7, 170, 9)
            e["ab_t"] = 2.6
        elif kind == "fat" and e["ab_t"] <= 0:          # прицельный выстрел
            self._shoot(e, 1, 0, 210, 11)
            e["ab_t"] = 1.6
        elif kind == "vpn":                             # метка → телепорт к игроку
            if e["phase"] == "walk" and e["ab_t"] <= 0:
                a = self.rnd.uniform(0, 2 * math.pi)
                d = self.rnd.uniform(110, 160)
                e["tp"] = (self.px + math.cos(a) * d, self.py + math.sin(a) * d)
                e["phase"], e["ab_t"] = "tp", 0.8
            elif e["phase"] == "tp" and e["ab_t"] <= 0:
                e["x"], e["y"] = e["tp"]
                e["phase"], e["ab_t"] = "walk", 3.8

    # ── шаг игры ───────────────────────────────────────────────────
    def update(self, dt, mx=0.0, my=0.0):
        """mx, my — направление движения от игрока (−1..1)."""
        if self.state != "play":
            for f in self.fx:
                if f["k"] == "banner":
                    f["age"] += dt
            return
        dt = min(dt, 0.05)
        self.t += dt
        if self.t >= AVRAL_WIN_TIME and not self.endless:
            self.state = "win"
            return
        l = math.hypot(mx, my)
        if l > 0:
            mx, my = mx / l, my / l
            self.px += mx * self.speed() * dt
            self.py += my * self.speed() * dt
            if abs(mx) > 0.2:
                self.face = 1.0 if mx > 0 else -1.0
        if self.cage:                                    # из серверной не выйти
            cx, cy, cr = self.cage["x"], self.cage["y"], self.cage["r"] - 14
            ddx, ddy = self.px - cx, self.py - cy
            dd = math.hypot(ddx, ddy)
            if dd > cr:
                self.px, self.py = cx + ddx / dd * cr, cy + ddy / dd * cr
        self._spawn_tick(dt)
        far = (math.hypot(self.view_w, self.view_h) / 2 + 40) * 1.6
        for e in self.enemies:
            if e.get("boss"):
                self._boss_ability(e, dt)
        for e in self.enemies:                           # движение врагов к игроку
            if e.get("phase") in ("wind", "dash", "tp"):
                continue                                 # двигается своей способностью
            dx, dy = self.px - e["x"], self.py - e["y"]
            d = math.hypot(dx, dy) or 1
            if d > far and e["type"] != "director" and not e.get("boss"):
                e["x"], e["y"] = self._ring_pos()        # отстал — возвращается к краю экрана
                continue
            spd = e["spd"]
            if e.get("slow_t", 0) > 0:                   # замедлен рассылкой
                e["slow_t"] -= dt
                spd *= 1 - e.get("slow", 0)
            e["x"] += dx / d * spd * dt
            e["y"] += dy / d * spd * dt
            e["flash"] = max(0.0, e["flash"] - dt)
            e["orb_cd"] -= dt
        self._build_grid()
        self._weapons(dt)
        for p in self.projs:                             # снаряды (пинг, листы, мышки, выстрелы ботов)
            if p.get("kind") == "mouse":
                p["out"] -= dt
                if p["out"] <= 0:                        # возвращается к игроку, снова может бить
                    if not p.get("returning"):
                        p["returning"] = True
                        p["hit"] = set()
                    dx, dy = self.px - p["x"], self.py - p["y"]
                    d = math.hypot(dx, dy) or 1
                    if d < 18:
                        p["life"] = 0
                        continue
                    p["vx"], p["vy"] = dx / d * p["back"], dy / d * p["back"]
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["life"] -= dt
            for e in self._near(p["x"], p["y"], 40):
                if not e["dead"] and id(e) not in p["hit"] and (e["x"] - p["x"]) ** 2 + (e["y"] - p["y"]) ** 2 <= (e["r"] + 5) ** 2:
                    p["hit"].add(id(e))
                    self._hit(e, p["dmg"])
                    p["pierce"] -= 1
                    if p["pierce"] <= 0:
                        p["life"] = 0
                        break
        self.projs = [p for p in self.projs if p["life"] > 0]
        for z in self.zones:
            z["age"] += dt
        self.zones = [z for z in self.zones if z["age"] < z["life"]]
        self.enemies = [e for e in self.enemies if not e["dead"]]
        self._build_grid()
        taken = 0.0                                      # урон от касания
        for e in self._near(self.px, self.py, 60):
            if (e["x"] - self.px) ** 2 + (e["y"] - self.py) ** 2 <= (e["r"] + 12) ** 2:
                taken += e["dmg"] * dt
        if taken:
            self.hp -= taken * (1 - self.armor())
            if self.hp <= 0 and self._die():
                return
        for b in self.ebullets:                          # снаряды боссов
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            b["life"] -= dt
            if (b["x"] - self.px) ** 2 + (b["y"] - self.py) ** 2 <= 16 ** 2:
                b["life"] = 0
                self.hp -= b["dmg"] * (1 - self.armor())
                if self.hp <= 0 and self._die():
                    return
        self.ebullets = [b for b in self.ebullets if b["life"] > 0]
        regen = 0.1 * self.meta.get("regen", 0) + self._imod("regen")
        if regen:
            self.hp = min(self.max_hp(), self.hp + regen * dt)
        pr = self.pickup_r()                             # сбор опыта и пиццы
        keep = []
        for g in self.gems:
            dx, dy = self.px - g["x"], self.py - g["y"]
            d2 = dx * dx + dy * dy
            if g["pull"] or d2 <= pr * pr:
                g["pull"] = True                         # раз притянулась — летит до конца
                d = math.sqrt(d2) or 1
                if d <= 16:
                    self.xp += g["v"] * self.xp_mult()
                    continue
                step = min(d, 420 * dt)
                g["x"] += dx / d * step
                g["y"] += dy / d * step
            keep.append(g)
        self.gems = keep
        if len(self.gems) > 300:                          # слишком много — сливаем старые в один
            old = self.gems[:100]
            self.gems = self.gems[100:]
            self.gems.append({"x": old[-1]["x"], "y": old[-1]["y"], "v": sum(g["v"] for g in old), "pull": False})
        for pz in self.pizzas:
            if (pz["x"] - self.px) ** 2 + (pz["y"] - self.py) ** 2 <= 30 ** 2:
                pz["got"] = True
                self.hp = min(self.max_hp(), self.hp + 30)
        self.pizzas = [pz for pz in self.pizzas if not pz.get("got")]
        for f in self.fx:
            f["age"] += dt
        self.fx = [f for f in self.fx if f["age"] < f["life"]]
        self._check_level()

    def _check_level(self):
        while self.xp >= self.xp_need:
            self.xp -= self.xp_need
            self.level += 1
            self.xp_need = self._need(self.level)
            self.pending += 1
        if self.pending and self.state == "play":
            self.state = "levelup"
            self.choices = self._roll()

    # ── выбор улучшений ────────────────────────────────────────────
    def _roll(self):
        opts = []
        slots_full = len(self.weapons) >= AVRAL_MAX_WEAPONS
        for k, d in AVRAL_WEAPONS.items():
            lv = self.weapons.get(k, 0)
            if lv == 0 and slots_full:
                continue                    # все 5 слотов заняты — новое оружие не выпадает
            if lv < AVRAL_MAX_LVL:
                it = AVRAL_SYNERGY.get(k)
                opts.append({"kind": "weapon", "key": k, "name": d["name"], "icon": d["icon"], "lvl": lv + 1,
                             "desc": d["desc"] if lv == 0 else d["up"][lv],
                             "syn": ("🔗 %s %s" % (AVRAL_ITEMS[it]["icon"], AVRAL_ITEMS[it]["name"])) if it else "",
                             "syn_on": bool(it) and it in self.items})
        for k, d in AVRAL_ITEMS.items():
            if k in self.items:
                continue
            wk = d.get("weapon")
            opts.append({"kind": "item", "key": k, "name": d["name"], "icon": d["icon"], "lvl": 0,
                         "desc": "", "plus": d["plus"], "minus": d["minus"],
                         "syn": ("🔗 %s %s: %s" % (AVRAL_WEAPONS[wk]["icon"], AVRAL_WEAPONS[wk]["name"], d["syn"]))
                                if wk else "",
                         "syn_on": bool(wk) and wk in self.weapons})
        for k, d in AVRAL_PASSIVES.items():
            lv = self.passives.get(k, 0)
            if lv < AVRAL_MAX_LVL:
                opts.append({"kind": "passive", "key": k, "name": d["name"], "icon": d["icon"], "lvl": lv + 1,
                             "desc": d["desc"]})
        if not opts:
            return [{"kind": "heal", "key": "pizza", "name": "Пицца", "icon": "🍕", "lvl": 0, "desc": "Вылечиться на 50"}]
        return self.rnd.sample(opts, min(3, len(opts)))

    def reroll(self):
        """Перевыбор карточек («Второе мнение» из магазина)."""
        if self.state == "levelup" and self.rerolls > 0:
            self.rerolls -= 1
            self.choices = self._roll()
            return True
        return False

    def choose(self, i):
        if self.state != "levelup" or not (0 <= i < len(self.choices)):
            return
        c = self.choices[i]
        if c["kind"] == "weapon":
            self.weapons[c["key"]] = c["lvl"]
        elif c["kind"] == "item":
            before = self.max_hp()
            self.items.add(c["key"])
            if self.max_hp() > before:              # ИБП: прибавка здоровья сразу
                self.hp += self.max_hp() - before
            self.hp = min(self.hp, self.max_hp())
        elif c["kind"] == "passive":
            self.passives[c["key"]] = c["lvl"]
            if c["key"] == "chair":
                self.hp = min(self.max_hp(), self.hp + 20)
        else:
            self.hp = min(self.max_hp(), self.hp + 50)
        self.pending -= 1
        if self.pending > 0:
            self.choices = self._roll()
        else:
            self.state, self.choices = "play", []


# ══════════════════════ «Support Survivors» — окно и графика ══════════════════════
AVRAL_SAVE_FILE = os.path.join(os.path.expanduser("~"), ".maos_avral.json")
_AVRAL_SPRITES = {}


def _avral_sprite(kind, flash=False):
    """Враг рисуется один раз в картинку (и вариант-вспышка при попадании),
    дальше на экране только копируется — так сотни врагов не тормозят."""
    key = (kind, flash)
    if key in _AVRAL_SPRITES:
        return _AVRAL_SPRITES[key]
    r = AVRAL_ENEMIES[kind]["r"]
    s = int(r * 2 + 10)
    pm = QPixmap(s, s)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    c = s / 2.0
    out = QPen(RawQColor(15, 18, 28), 2)
    if kind in ("ticket", "urgent"):
        w, h = r * 1.5, r * 1.9
        paper = RawQColor("#f8fafc") if kind == "ticket" else RawQColor("#fb923c")
        path = QPainterPath()
        path.moveTo(c - w / 2, c - h / 2); path.lineTo(c + w / 2 - 5, c - h / 2)
        path.lineTo(c + w / 2, c - h / 2 + 5); path.lineTo(c + w / 2, c + h / 2)
        path.lineTo(c - w / 2, c + h / 2); path.closeSubpath()
        p.setPen(out); p.setBrush(paper); p.drawPath(path)
        p.setPen(QPen(RawQColor("#94a3b8") if kind == "ticket" else RawQColor("#7c2d12"), 1.4))
        for k in range(3):
            y = c - h / 2 + 6 + k * 4
            p.drawLine(QPointF(c - w / 2 + 3, y), QPointF(c + w / 2 - 6, y))
        f = QFont(); f.setBold(True); f.setPixelSize(int(r * 0.95)); p.setFont(f)
        p.setPen(RawQColor("#dc2626") if kind == "ticket" else RawQColor("#ffffff"))
        p.drawText(QRectF(c - w / 2, c - 2, w, h / 2), Qt.AlignCenter, "!" if kind == "ticket" else "!!")
    elif kind == "frozen":
        p.setPen(out); p.setBrush(RawQColor("#334155"))
        p.drawRoundedRect(QRectF(c - r, c - r * 0.8, r * 2, r * 1.4), 3, 3)
        p.setBrush(RawQColor("#2563eb")); p.setPen(Qt.NoPen)
        p.drawRect(QRectF(c - r + 3, c - r * 0.8 + 3, r * 2 - 6, r * 1.4 - 6))
        p.setBrush(RawQColor("#334155")); p.drawRect(QRectF(c - 3, c + r * 0.6, 6, r * 0.25))
        p.drawRect(QRectF(c - r * 0.5, c + r * 0.82, r, 3))
        f = QFont(); f.setBold(True); f.setPixelSize(int(r * 0.8)); p.setFont(f)
        p.setPen(RawQColor("#ffffff")); p.drawText(QRectF(c - r, c - r * 0.8, r * 2, r * 1.4), Qt.AlignCenter, ":(")
    elif kind == "virus":
        p.setPen(QPen(RawQColor("#14532d"), 1.6))
        for k in range(8):
            a = k * math.pi / 4
            p.drawLine(QPointF(c + math.cos(a) * r * 0.6, c + math.sin(a) * r * 0.6),
                       QPointF(c + math.cos(a) * (r + 3), c + math.sin(a) * (r + 3)))
        p.setPen(out); p.setBrush(RawQColor("#22c55e")); p.drawEllipse(QPointF(c, c), r * 0.85, r * 0.85)
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#052e16"))
        p.drawEllipse(QPointF(c - r * 0.3, c - r * 0.15), 1.6, 1.6); p.drawEllipse(QPointF(c + r * 0.3, c - r * 0.15), 1.6, 1.6)
    elif kind == "director":
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(251, 191, 36, 70)); p.drawEllipse(QPointF(c, c), r + 4, r + 4)
        p.setPen(out); p.setBrush(RawQColor("#dc2626")); p.drawEllipse(QPointF(c, c), r * 0.9, r * 0.9)
        f = QFont(); f.setPixelSize(int(r * 1.0)); p.setFont(f)
        p.setPen(RawQColor("#ffffff")); p.drawText(QRectF(0, 0, s, s), Qt.AlignCenter, "📞")
        p.setPen(QPen(RawQColor("#fbbf24"), 2)); p.setBrush(Qt.NoBrush); p.drawEllipse(QPointF(c, c), r * 0.9, r * 0.9)
    elif kind == "server":
        p.setPen(out); p.setBrush(RawQColor("#1f2937"))
        p.drawRoundedRect(QRectF(c - r * 0.75, c - r, r * 1.5, r * 2), 4, 4)
        for k in range(6):
            y = c - r + 6 + k * (r * 2 - 12) / 6
            p.setPen(Qt.NoPen); p.setBrush(RawQColor("#374151"))
            p.drawRect(QRectF(c - r * 0.6, y, r * 1.2, (r * 2 - 12) / 6 - 3))
            p.setBrush(RawQColor("#ef4444") if k % 2 == 0 else RawQColor("#f59e0b"))
            p.drawEllipse(QPointF(c + r * 0.45, y + 4), 2.2, 2.2)
        p.setPen(QPen(RawQColor("#ef4444"), 2)); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(QRectF(c - r * 0.75 - 3, c - r - 3, r * 1.5 + 6, r * 2 + 6), 6, 6)
    elif kind == "deadline":                        # горящие часы
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(249, 115, 22, 120))
        for k in range(7):
            a = -math.pi / 2 + (k - 3) * 0.32
            p.drawEllipse(QPointF(c + math.cos(a) * r * 0.85, c + math.sin(a) * r * 0.85), r * 0.32, r * 0.32)
        p.setPen(out); p.setBrush(RawQColor("#fde68a")); p.drawEllipse(QPointF(c, c), r * 0.82, r * 0.82)
        p.setPen(QPen(RawQColor("#7c2d12"), 2.2))
        p.drawLine(QPointF(c, c), QPointF(c, c - r * 0.55)); p.drawLine(QPointF(c, c), QPointF(c + r * 0.4, c + r * 0.1))
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#dc2626")); p.drawEllipse(QPointF(c, c), 2.5, 2.5)
    elif kind == "glavbuh":                         # строгий главбух в очках
        p.setPen(out); p.setBrush(RawQColor("#7c3aed")); p.drawEllipse(QPointF(c, c + r * 0.15), r * 0.9, r * 0.8)
        p.setBrush(RawQColor("#fde7c9")); p.drawEllipse(QPointF(c, c - r * 0.35), r * 0.45, r * 0.45)
        p.setPen(QPen(RawQColor("#111827"), 1.6)); p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(c - r * 0.18, c - r * 0.37), r * 0.13, r * 0.11)
        p.drawEllipse(QPointF(c + r * 0.18, c - r * 0.37), r * 0.13, r * 0.11)
        f = QFont(); f.setBold(True); f.setPixelSize(int(r * 0.7)); p.setFont(f)
        p.setPen(RawQColor("#fde68a")); p.drawText(QRectF(0, c, s, r * 0.9), Qt.AlignCenter, "₽")
    elif kind == "vpn":                             # призрак с замком
        path = QPainterPath()
        path.moveTo(c - r * 0.8, c + r * 0.8); path.lineTo(c - r * 0.8, c - r * 0.1)
        path.arcTo(QRectF(c - r * 0.8, c - r * 0.9, r * 1.6, r * 1.6), 180, -180)
        path.lineTo(c + r * 0.8, c + r * 0.8)
        for k in range(4):
            x1 = c + r * 0.8 - (k + 0.5) * r * 0.4
            path.lineTo(x1, c + r * 0.55); path.lineTo(x1 - r * 0.2, c + r * 0.8)
        path.closeSubpath()
        p.setPen(out); p.setBrush(RawQColor(167, 139, 250, 220)); p.drawPath(path)
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#1e1b4b"))
        p.drawEllipse(QPointF(c - r * 0.3, c - r * 0.15), 2.6, 3.2); p.drawEllipse(QPointF(c + r * 0.3, c - r * 0.15), 2.6, 3.2)
        p.setBrush(RawQColor("#fbbf24")); p.drawRect(QRectF(c - 4, c + r * 0.12, 8, 6))
        p.setPen(QPen(RawQColor("#fbbf24"), 1.5)); p.setBrush(Qt.NoBrush); p.drawArc(QRectF(c - 3, c + r * 0.12 - 5, 6, 8), 0, 180 * 16)
    elif kind == "fat":                             # толстый клиент — широкий системник
        p.setPen(out); p.setBrush(RawQColor("#d6d3d1")); p.drawRoundedRect(QRectF(c - r, c - r * 0.75, r * 2, r * 1.5), 5, 5)
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#57534e"))
        for k in range(3):
            p.drawRect(QRectF(c - r * 0.8, c - r * 0.55 + k * r * 0.3, r * 0.9, r * 0.14))
        p.setBrush(RawQColor("#22c55e")); p.drawEllipse(QPointF(c + r * 0.6, c + r * 0.45), 3, 3)
        p.setBrush(RawQColor("#111827"))
        p.drawEllipse(QPointF(c + r * 0.25, c - r * 0.35), 2.4, 2.4); p.drawEllipse(QPointF(c + r * 0.7, c - r * 0.35), 2.4, 2.4)
    elif kind == "thin":                            # тонкий клиент — узкий моноблок
        p.setPen(out); p.setBrush(RawQColor("#0e7490")); p.drawRoundedRect(QRectF(c - r * 0.45, c - r, r * 0.9, r * 2), 3, 3)
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#67e8f9")); p.drawRect(QRectF(c - r * 0.3, c - r * 0.8, r * 0.6, r * 0.9))
        p.setBrush(RawQColor("#083344"))
        p.drawEllipse(QPointF(c - r * 0.12, c - r * 0.4), 1.8, 1.8); p.drawEllipse(QPointF(c + r * 0.12, c - r * 0.4), 1.8, 1.8)
    if flash:
        p.setCompositionMode(QPainter.CompositionMode_SourceAtop)
        p.fillRect(pm.rect(), RawQColor(255, 255, 255, 190))
    p.end()
    _AVRAL_SPRITES[key] = pm
    return pm


# Скины героя: (ключ, название, как получить: ("free",) / ("money", цена) / ("achv", id), параметры рисунка)
AVRAL_SKINS = [
    ("classic",    "Классика",           ("free",),               dict()),
    ("sweater",    "Сисадмин в свитере", ("money", 500),          dict(shirt="#166534", hair="#6b4f2a", beard="#6b4f2a", sweater=True)),
    ("manager",    "Офис-менеджер",      ("money", 600),          dict(shirt="#f8fafc", hair="#1f2937", tie="#dc2626")),
    ("pajama",     "Ночная смена",       ("money", 700),          dict(shirt="#bfdbfe", hair="#3f2a1d", stripes=True, mask=True, messy=True)),
    ("hoodie",     "Хакер в худи",       ("money", 900),          dict(shirt="#111827", hood="#1f2937", glasses="#22c55e")),
    ("cio",        "ИТ-директор",        ("money", 1500),         dict(shirt="#0f172a", hair="#9ca3af", tie="#fbbf24", suit=True)),
    ("robot",      "Робот поддержки",    ("money", 2500),         dict(robot=True)),
    ("forest",     "Лесной житель",      ("achv", "afk_stage_20"), dict(shirt="#7c4a1e", hood="#166534", leaf=True, belt=True)),
    ("invoker",    "Инвокер",            ("achv", "invoker"),     dict(shirt="#6b21a8", hood="#581c87", orbs=True)),
    ("veteran",    "Ветеран аврала",     ("achv", "surv_year"),   dict(shirt="#ea580c", vest=True, hardhat=True, hair="#3f2a1d")),
    ("workaholic", "Трудоголик",         ("achv", "surv_overtime"), dict(shirt="#64748b", hair="#3f2a1d", tired=True, mug=True,
                                                                        tie="#475569", messy=True)),
]
AVRAL_SKIN_BY_KEY = {s[0]: s for s in AVRAL_SKINS}


def avral_draw_hero(p, s, t=0.0):
    """Герой Support Survivors в выбранном скине (координаты ~ −14..14 × −26..16)."""
    out = QPen(RawQColor(15, 18, 28), 2)
    if s.get("robot"):
        p.setPen(out); p.setBrush(RawQColor("#94a3b8")); p.drawRoundedRect(QRectF(-9, -2, 18, 17), 4, 4)
        p.setPen(QPen(RawQColor("#64748b"), 1)); p.drawLine(QPointF(-5, 3), QPointF(5, 3)); p.drawLine(QPointF(-5, 7), QPointF(5, 7))
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#22d3ee")); p.drawEllipse(QPointF(0, 11), 1.6, 1.6)
        p.setPen(out); p.setBrush(RawQColor("#cbd5e1")); p.drawRoundedRect(QRectF(-8, -17, 16, 15), 4, 4)
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#0f172a")); p.drawRoundedRect(QRectF(-5, -13, 12, 6), 2, 2)
        p.setBrush(RawQColor("#22d3ee")); p.drawEllipse(QPointF(-1.5, -10), 1.5, 1.5); p.drawEllipse(QPointF(4, -10), 1.5, 1.5)
        p.setPen(QPen(RawQColor("#475569"), 1.5)); p.drawLine(QPointF(0, -17), QPointF(0, -22))
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#ef4444")); p.drawEllipse(QPointF(0, -23), 2, 2)
        p.setPen(QPen(RawQColor("#111827"), 2.2)); p.setBrush(Qt.NoBrush); p.drawArc(QRectF(-10, -20, 20, 18), 20 * 16, 140 * 16)
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#111827")); p.drawRoundedRect(QRectF(-11, -13, 4, 7), 2, 2)
        return
    p.setPen(out); p.setBrush(RawQColor(s.get("shirt", "#1d4ed8"))); p.drawRoundedRect(QRectF(-9, -2, 18, 17), 5, 5)
    if s.get("sweater"):
        p.setPen(QPen(RawQColor("#f8fafc"), 1.3))
        pts = [QPointF(-8 + k * 2, 5 + (2 if k % 2 else 0)) for k in range(9)]
        for a, b in zip(pts, pts[1:]):
            p.drawLine(a, b)
    if s.get("stripes"):
        p.setPen(QPen(RawQColor("#ffffff"), 1.6))
        for x in (-5, -1, 3, 7):
            p.drawLine(QPointF(x, 0), QPointF(x, 13))
    if s.get("belt"):
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#3f2a1d")); p.drawRect(QRectF(-8.5, 8, 17, 2.6))
        p.setBrush(RawQColor("#fbbf24")); p.drawRect(QRectF(-1.5, 7.6, 3, 3.4))
    if s.get("suit"):
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#f8fafc"))
        p.drawPolygon(QPolygonF([QPointF(-3, -2), QPointF(3, -2), QPointF(0, 5)]))
    if s.get("tie"):
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(s["tie"]))
        p.drawPolygon(QPolygonF([QPointF(-1.5, -1), QPointF(1.5, -1), QPointF(2.2, 8), QPointF(0, 10.5), QPointF(-2.2, 8)]))
    if s.get("vest"):
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#fde047")); p.drawRect(QRectF(-8, 4, 16, 2.4)); p.drawRect(QRectF(-8, 9, 16, 2.4))
    if s.get("mug"):
        p.setPen(QPen(RawQColor(15, 18, 28), 1.4)); p.setBrush(RawQColor("#f8fafc")); p.drawRoundedRect(QRectF(8, 4, 7, 8), 1.5, 1.5)
        p.setBrush(Qt.NoBrush); p.drawArc(QRectF(13, 6, 5, 4), -90 * 16, 180 * 16)
        p.setPen(QPen(RawQColor(203, 213, 225, 160), 1.2))
        for k in (0, 3):
            p.drawArc(QRectF(9 + k, -2 - math.sin(t * 3 + k), 3, 5), 90 * 16, 180 * 16)
    if s.get("hood"):
        p.setPen(out); p.setBrush(RawQColor(s["hood"])); p.drawEllipse(QPointF(0, -9.5), 10.5, 10.5)
    p.setPen(out); p.setBrush(RawQColor("#fde7c9")); p.drawEllipse(QPointF(0, -9), 8, 8)
    if s.get("tired"):
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(148, 163, 184, 170)); p.drawEllipse(QPointF(3, -7), 2.4, 1.2)
    if not s.get("hood"):
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(s.get("hair", "#3f2a1d"))); p.drawChord(QRectF(-8, -17, 16, 12), 0, 180 * 16)
        if s.get("messy"):
            for x, hh in ((-5, 3), (-1, 4), (3, 3)):
                p.drawPolygon(QPolygonF([QPointF(x - 2, -15), QPointF(x, -15 - hh), QPointF(x + 2, -15)]))
    p.setPen(Qt.NoPen); p.setBrush(RawQColor("#0f172a")); p.drawEllipse(QPointF(3, -9), 1.4, 1.4)
    if s.get("beard"):
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(s["beard"])); p.drawChord(QRectF(-6, -9, 13, 10), 180 * 16, 180 * 16)
    if s.get("glasses"):
        p.setPen(QPen(RawQColor(s["glasses"]), 1.6)); p.drawLine(QPointF(0, -10), QPointF(7, -10))
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(34, 197, 94, 120)); p.drawRect(QRectF(1, -11.5, 6, 3))
    if s.get("mask"):
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#f9a8d4")); p.drawRoundedRect(QRectF(-7, -15, 14, 3.5), 1.5, 1.5)
    if s.get("hardhat"):
        p.setPen(out); p.setBrush(RawQColor("#facc15")); p.drawChord(QRectF(-9, -19, 18, 14), 0, 180 * 16)
        p.drawRect(QRectF(-10.5, -12.5, 21, 2))
    if s.get("leaf"):                                    # листок на капюшоне
        p.save(); p.translate(4, -19); p.rotate(-35)
        p.setPen(QPen(RawQColor("#14532d"), 1)); p.setBrush(RawQColor("#84cc16")); p.drawEllipse(QPointF(0, 0), 4.5, 2.2)
        p.drawLine(QPointF(-4.5, 0), QPointF(4.5, 0)); p.restore()
    p.setPen(QPen(RawQColor("#111827"), 2.2)); p.setBrush(Qt.NoBrush); p.drawArc(QRectF(-9, -19, 18, 18), 20 * 16, 140 * 16)
    p.setPen(Qt.NoPen); p.setBrush(RawQColor("#111827")); p.drawRoundedRect(QRectF(-10, -12, 4, 7), 2, 2)
    p.setPen(QPen(RawQColor("#111827"), 1.6)); p.drawLine(QPointF(-8, -6), QPointF(-2.5, -2.5))
    p.setPen(Qt.NoPen); p.setBrush(RawQColor("#374151")); p.drawEllipse(QPointF(-2, -2.5), 1.6, 1.6)
    if s.get("orbs"):
        for k, c in enumerate(("#38bdf8", "#c084fc", "#fbbf24")):
            a = t * 2 + k * 2.094
            p.setPen(QPen(RawQColor(15, 18, 28), 1)); p.setBrush(RawQColor(c))
            p.drawEllipse(QPointF(math.cos(a) * 15, -10 + math.sin(a) * 6), 3, 3)


def avral_load_best():
    try:
        with open(AVRAL_SAVE_FILE, "r", encoding="utf-8") as f:
            d = json.load(f)
        d = d if isinstance(d, dict) else {}
    except Exception:
        d = {}
    d.setdefault("money", 0)
    d.setdefault("meta", {})
    d.setdefault("tier_won", -1)          # самая сложная выигранная смена (−1 — ещё ни одной)
    d.setdefault("tier_sel", 0)
    d.setdefault("skins", ["classic"])    # купленные скины (скины за достижения проверяются по достижениям МАоС)
    d.setdefault("skin", "classic")
    if d["skin"] not in AVRAL_SKIN_BY_KEY:
        d["skin"] = "classic"
    return d


def avral_store(d):
    try:
        with open(AVRAL_SAVE_FILE, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except Exception as e:
        logging.warning("Support Survivors: не удалось сохранить прогресс: %s", e)


def avral_save_best(g):
    """Итог смены: рекорды, премия в кошелёк, открытие следующей сложности."""
    d = avral_load_best()
    d["runs"] = int(d.get("runs", 0)) + 1
    if g.state == "win":
        d["wins"] = int(d.get("wins", 0)) + 1
        if g.tier > d["tier_won"]:
            d["tier_won"] = g.tier
            d["unlocked_now"] = g.tier + 1 if g.tier + 1 < len(AVRAL_TIERS) else None
        else:
            d["unlocked_now"] = None
    else:
        d["unlocked_now"] = None
    d["best_time"] = max(float(d.get("best_time", 0)), g.t)
    d["best_kills"] = max(int(d.get("best_kills", 0)), g.kills)
    d["best_level"] = max(int(d.get("best_level", 0)), g.level)
    d["record_now"] = False
    if g.endless:                                    # личный рекорд сверхурочных
        best = d.get("endless_best") or {}
        if g.t > float(best.get("time", 0)):
            d["endless_best"] = {"time": round(g.t, 1), "kills": g.kills, "level": g.level, "ts": time.time()}
            d["record_now"] = True
    earned = g.premia()
    d["money"] = int(d["money"]) + earned
    d["earned_total"] = int(d.get("earned_total", 0)) + earned
    d["last_earned"] = earned
    avral_store(d)
    return d


# ── Рекорды: общая таблица на шаре (как рейтинг АФК Героя) ────────
SURV_BOARD_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\SupportSurvivors"


def surv_board_entry(d):
    import getpass
    return {"user": getpass.getuser(), "endless": d.get("endless_best"), "tier_won": int(d.get("tier_won", -1)),
            "wins": int(d.get("wins", 0)), "runs": int(d.get("runs", 0)),
            "earned_total": int(d.get("earned_total", 0)), "ts": time.time()}


def surv_board_write(entry):
    try:
        os.makedirs(SURV_BOARD_DIR, exist_ok=True)
        path = os.path.join(SURV_BOARD_DIR, re.sub(r'[\\/:*?"<>|]', "_", entry["user"]) + ".json")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
        os.replace(tmp, path)
        return ""
    except Exception as e:
        logging.warning("Support Survivors: не удалось записать рекорд на шару: %s", e)
        return str(e)


def surv_board_load():
    """-> (записи, ошибка). Явно невозможные результаты (ручная правка файла) отбрасываются."""
    out = []
    try:
        if not os.path.isdir(SURV_BOARD_DIR):
            return [], "" if os.path.isdir(os.path.dirname(SURV_BOARD_DIR)) else "нет доступа к общей папке"
        for fn in os.listdir(SURV_BOARD_DIR):
            if not fn.endswith(".json"):
                continue
            try:
                with open(os.path.join(SURV_BOARD_DIR, fn), "r", encoding="utf-8") as f:
                    d = json.load(f)
                e = {"user": str(d["user"]), "tier_won": int(d.get("tier_won", -1)), "wins": int(d.get("wins", 0)),
                     "runs": int(d.get("runs", 0)), "earned_total": int(d.get("earned_total", 0)),
                     "ts": float(d.get("ts", 0)), "endless": None}
                en = d.get("endless")
                if isinstance(en, dict):
                    e["endless"] = {"time": float(en.get("time", 0)), "kills": int(en.get("kills", 0)),
                                    "level": int(en.get("level", 0)), "ts": float(en.get("ts", 0))}
                    if not (0 <= e["endless"]["time"] <= 6 * 3600 and 0 <= e["endless"]["kills"] <= 10 ** 6):
                        continue
                if not (-1 <= e["tier_won"] < len(AVRAL_TIERS) and 0 <= e["wins"] <= e["runs"] <= 10 ** 6):
                    continue
                out.append(e)
            except Exception:
                continue
    except Exception as ex:
        return out, str(ex)
    return out, ""


class SurvBoardWriteWorker(QObject):
    def __init__(self, entry):
        super().__init__()
        self.entry = entry

    def run(self):
        surv_board_write(self.entry)


class SurvBoardLoadWorker(QObject):
    result = pyqtSignal(list, str)

    def run(self):
        entries, err = surv_board_load()
        self.result.emit(entries, err)


def _avral_mmss(sec):
    sec = max(0, int(sec))
    return "%02d:%02d" % (sec // 60, sec % 60)


class AvralView(QWidget):
    # клавиши движения: латиница, стрелки и русская раскладка (по тексту и по коду клавиши Windows)
    _DIRS = {"left": (Qt.Key_A, Qt.Key_Left, "ф", 0x41), "right": (Qt.Key_D, Qt.Key_Right, "в", 0x44),
             "up": (Qt.Key_W, Qt.Key_Up, "ц", 0x57), "down": (Qt.Key_S, Qt.Key_Down, "ы", 0x53)}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.setMinimumSize(800, 520)
        self.keys = set()
        self.paused = False
        self._hover = -1
        self._saved = False
        self._best = avral_load_best()
        self._card_rects = []
        self._btn_rects = {}
        self._f_small = QFont(); self._f_small.setPixelSize(11); self._f_small.setBold(True)
        self._f_num = QFont(); self._f_num.setPixelSize(12); self._f_num.setBold(True)
        self._f_big = QFont(); self._f_big.setPixelSize(26); self._f_big.setBold(True)
        self._f_mid = QFont(); self._f_mid.setPixelSize(15); self._f_mid.setBold(True)
        self._f_icon = QFont(); self._f_icon.setPixelSize(28)
        self._f_title = QFont(); self._f_title.setPixelSize(44); self._f_title.setBold(True)
        self.mode = "menu"                  # menu / shop / board / game
        self._board = {"entries": [], "err": "", "loading": False, "tab": "endless"}
        self._rects = {}
        self.new_game()
        self._last = time.perf_counter()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._step)

    def new_game(self):
        d = self._best
        tier = min(int(d.get("tier_sel", 0)), int(d.get("tier_won", -1)) + 1)
        self.game = AvralGame(view=(max(800, self.width()), max(520, self.height())),
                              meta=d.get("meta", {}), tier=tier)
        self.paused = False
        self._saved = False
        self.keys.clear()

    def start_shift(self):
        self._best = avral_load_best()
        self.new_game()
        self.mode = "game"

    def _achv_sync(self):
        """Передаёт прогресс в достижения МАоС («Ветеран аврала», «Трудоголик»)."""
        m = getattr(self, "main", None)
        if m is None or not hasattr(m, "_achv_set_max"):
            return
        try:
            m._achv_set_max("surv_tier_won", int(self._best.get("tier_won", -1)) + 1)
            m._achv_set_max("surv_overtime", int((self._best.get("endless_best") or {}).get("time", 0)))
        except Exception as ex:
            logging.warning("Support Survivors: не удалось обновить достижения: %s", ex)

    def _skin_unlocked(self, key):
        how = AVRAL_SKIN_BY_KEY[key][2]
        if how[0] == "free":
            return True
        if how[0] == "money":
            return key in self._best.get("skins", [])
        m = getattr(self, "main", None)
        return m is not None and how[1] in getattr(m, "_achv_my_unlocked", ())

    def _skin_click(self, key):
        d = self._best
        how = AVRAL_SKIN_BY_KEY[key][2]
        if self._skin_unlocked(key):
            d["skin"] = key
            avral_store(d)
            return
        if how[0] == "money" and d["money"] >= how[1]:
            if QMessageBox.question(self, "Купить скин", "Купить «%s» за %d премий?" % (AVRAL_SKIN_BY_KEY[key][1], how[1])) \
                    != QMessageBox.Yes:
                return
            d["money"] -= how[1]
            d.setdefault("skins", ["classic"]).append(key)
            d["skin"] = key
            avral_store(d)

    def _push_board(self):
        worker = SurvBoardWriteWorker(surv_board_entry(self._best))
        thread = _SimpleWorkerThread(worker)
        thread.finished.connect(thread.deleteLater)
        self._board_wthread = thread
        thread.start()

    def open_board(self):
        self.mode = "board"
        b = self._board
        b["loading"], b["err"] = True, ""
        worker = SurvBoardLoadWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._board_loaded)
        thread.finished.connect(thread.deleteLater)
        self._board_rthread = thread
        thread.start()
        self.update()

    def _board_loaded(self, entries, err):
        import getpass
        me = getpass.getuser().lower()
        entries = [e for e in entries if e["user"].lower() != me]
        mine = surv_board_entry(self._best)                 # свой результат — всегда свежий
        if mine.get("endless"):
            mine["endless"] = dict(mine["endless"])
        entries.append(mine)
        self._board.update(entries=entries, err=err, loading=False)
        self.update()

    def _tier_unlocked(self, i):
        return i <= int(self._best.get("tier_won", -1)) + 1

    def _buy(self, key):
        d = self._best
        lvl = int(d["meta"].get(key, 0))
        mx = AVRAL_META_BY_KEY[key][4]
        if lvl >= mx:
            return
        cost = avral_meta_cost(key, lvl + 1)
        if d["money"] < cost:
            return
        d["money"] -= cost
        d["meta"][key] = lvl + 1
        avral_store(d)

    def _refund(self):
        d = self._best
        spent = sum(avral_meta_cost(k, l) for k, lv in d["meta"].items() if k in AVRAL_META_BY_KEY
                    for l in range(1, int(lv) + 1))
        if not spent:
            return
        if QMessageBox.question(self, "Вернуть премии",
                                "Вернуть все %d премий и сбросить купленные улучшения?" % spent) != QMessageBox.Yes:
            return
        d["money"] += spent
        d["meta"] = {}
        avral_store(d)

    def start(self):
        self._last = time.perf_counter()
        self._timer.start()

    def stop(self):
        self._timer.stop()

    # ── ввод ───────────────────────────────────────────────────────
    def _dir_of(self, e):
        try:
            vk = e.nativeVirtualKey()
        except Exception:
            vk = 0
        t = (e.text() or "").lower()
        for d, (k1, k2, ru, code) in self._DIRS.items():
            if e.key() in (k1, k2) or t == ru or vk == code:
                return d
        return None

    def keyPressEvent(self, e):
        g = self.game
        k = e.key()
        t = (e.text() or "").lower()
        if self.mode == "menu":
            if k in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
                self.start_shift()
            elif k == Qt.Key_M or t == "ь":
                self.mode = "shop"
            elif k == Qt.Key_L or t == "д":
                self.open_board()
            elif k == Qt.Key_K or t == "л":
                self.mode = "skins"
            elif k in (Qt.Key_Left, Qt.Key_Right):
                i = int(self._best.get("tier_sel", 0)) + (1 if k == Qt.Key_Right else -1)
                if 0 <= i < len(AVRAL_TIERS) and self._tier_unlocked(i):
                    self._best["tier_sel"] = i
                    avral_store(self._best)
            return
        if self.mode == "shop":
            if k in (Qt.Key_Escape, Qt.Key_Backspace):
                self.mode = "menu"
            return
        if self.mode == "skins":
            if k in (Qt.Key_Escape, Qt.Key_Backspace):
                self.mode = "menu"
            self.update()
            return
        if self.mode == "board":
            if k in (Qt.Key_Escape, Qt.Key_Backspace):
                self.mode = "menu"
            elif k in (Qt.Key_Left, Qt.Key_Right, Qt.Key_Tab):
                self._board["tab"] = "career" if self._board["tab"] == "endless" else "endless"
            self.update()
            return
        d = self._dir_of(e)
        if d:
            self.keys.add(d)
            return
        if g.state == "levelup":
            if k in (Qt.Key_1, Qt.Key_2, Qt.Key_3):
                g.choose(k - Qt.Key_1)
            elif k == Qt.Key_R or t == "к":
                g.reroll()
            return
        if k in (Qt.Key_P, Qt.Key_Escape, Qt.Key_Space) and g.state == "play":
            self.paused = not self.paused
            return
        if g.state in ("over", "win"):
            if k == Qt.Key_R or t == "к":
                self.start_shift()
            elif k == Qt.Key_M or t == "ь":
                self.mode = "shop"
            elif k == Qt.Key_Escape:
                self.mode = "menu"
            return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        d = self._dir_of(e)
        if d:
            self.keys.discard(d)

    def focusOutEvent(self, e):
        self.keys.clear()
        if self.mode == "game" and self.game.state == "play":
            self.paused = True            # свернул/переключился — пауза
        super().focusOutEvent(e)

    def mouseMoveEvent(self, e):
        self._hover = next((i for i, r in enumerate(self._card_rects) if r.contains(e.pos())), -1)
        self._mouse = e.pos()
        if self.mode != "game":
            self.update()

    def _hit_btn(self, name, pos):
        r = self._rects.get(name)
        return r is not None and r.contains(pos)

    def mousePressEvent(self, e):
        pos = e.pos()
        g = self.game
        if self.mode == "menu":
            for i in range(len(AVRAL_TIERS)):
                if self._hit_btn("tier%d" % i, pos) and self._tier_unlocked(i):
                    self._best["tier_sel"] = i
                    avral_store(self._best)
            if self._hit_btn("start", pos):
                self.start_shift()
            elif self._hit_btn("shop", pos):
                self.mode = "shop"
            elif self._hit_btn("board", pos):
                self.open_board()
            elif self._hit_btn("skins", pos):
                self.mode = "skins"
            return
        if self.mode == "skins":
            for key, *_r in AVRAL_SKINS:
                if self._hit_btn("skin:" + key, pos):
                    self._skin_click(key)
            if self._hit_btn("back", pos):
                self.mode = "menu"
            self.update()
            return
        if self.mode == "board":
            for tab in ("endless", "career"):
                if self._hit_btn("tab:" + tab, pos):
                    self._board["tab"] = tab
            if self._hit_btn("back", pos):
                self.mode = "menu"
            self.update()
            return
        if self.mode == "shop":
            for key, *_r in AVRAL_META:
                if self._hit_btn("meta:" + key, pos):
                    self._buy(key)
            if self._hit_btn("back", pos):
                self.mode = "menu"
            elif self._hit_btn("refund", pos):
                self._refund()
            return
        if g.state == "levelup":
            for i, r in enumerate(self._card_rects):
                if r.contains(pos):
                    g.choose(i)
                    return
            if self._hit_btn("reroll", pos):
                g.reroll()
            return
        if g.state in ("over", "win"):
            if self._hit_btn("again", pos):
                self.start_shift()
            elif self._hit_btn("shop", pos):
                self.mode = "shop"
            elif self._hit_btn("menu", pos):
                self.mode = "menu"
        elif self.paused:
            if self._hit_btn("resume", pos):
                self.paused = False
            elif self._hit_btn("giveup", pos):
                g.state = "over"            # сдать смену: премия за отработанное время
                self.paused = False

    # ── цикл ───────────────────────────────────────────────────────
    def _step(self):
        now = time.perf_counter()
        dt = now - self._last
        self._last = now
        g = self.game
        g.view_w, g.view_h = self.width(), self.height()
        if self.mode != "game":
            return                          # меню и магазин перерисовываются по событиям
        if not self.paused:
            mx = (1 if "right" in self.keys else 0) - (1 if "left" in self.keys else 0)
            my = (1 if "down" in self.keys else 0) - (1 if "up" in self.keys else 0)
            g.update(dt, mx, my)
        if g.state in ("over", "win") and not self._saved:
            self._saved = True
            self._best = avral_save_best(g)
            self._push_board()
            self._achv_sync()
        self.update()

    # ── рисование ──────────────────────────────────────────────────
    def _floor(self, p, w, h, cx, cy):
        p.fillRect(0, 0, w, h, RawQColor("#1a2030"))
        t = 64
        ox, oy = -(cx % t), -(cy % t)
        p.setPen(Qt.NoPen)
        i0, j0 = int(cx // t), int(cy // t)
        y, j = oy, 0
        while y < h:
            x, i = ox, 0
            while x < w:
                if (i0 + i + j0 + j) % 2 == 0:
                    p.setBrush(RawQColor("#1e2537"))
                    p.drawRect(QRectF(x, y, t, t))
                x += t; i += 1
            y += t; j += 1
        p.setPen(QPen(RawQColor(255, 255, 255, 10), 1))
        x = ox
        while x < w:
            p.drawLine(QPointF(x, 0), QPointF(x, h)); x += t
        y = oy
        while y < h:
            p.drawLine(QPointF(0, y), QPointF(w, y)); y += t

    def _player(self, p, x, y, g):
        walk = bool(self.keys) and g.state == "play" and not self.paused
        bob = math.sin(g.t * 14) * 2 if walk else math.sin(g.t * 3) * 0.8
        p.save()
        p.translate(x, y + bob)
        if g.face < 0:
            p.scale(-1, 1)
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(0, 0, 0, 80)); p.drawEllipse(QPointF(0, 16 - bob), 12, 4)
        skin = AVRAL_SKIN_BY_KEY.get(self._best.get("skin", "classic"), AVRAL_SKINS[0])
        avral_draw_hero(p, skin[3], g.t)
        p.restore()

    def _outlined(self, p, x, y, text, font, color, center=True, width=3.0):
        """Текст с чёрной обводкой. Обводка контура дорогая (раньше съедала большую
        часть кадра), поэтому каждая надпись рисуется один раз в картинку и дальше
        только копируется из кэша."""
        cache = self.__dict__.setdefault("_txt_cache", {})
        key = (text, font.pixelSize(), font.bold(), color, width)
        hit = cache.get(key)
        if hit is None:
            path = QPainterPath()
            path.addText(0, 0, font, text)
            br = path.boundingRect()
            m = int(width) + 2
            pm = QPixmap(max(1, int(br.width()) + 2 * m + 2), max(1, int(br.height()) + 2 * m + 2))
            pm.fill(Qt.transparent)
            q = QPainter(pm)
            q.setRenderHint(QPainter.Antialiasing, True)
            q.translate(-br.left() + m, -br.top() + m)
            q.strokePath(path, QPen(RawQColor(0, 0, 0, 220), width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            q.fillPath(path, RawQColor(color))
            q.end()
            if len(cache) > 600:                     # не копим бесконечно (таймер, счётчики меняются)
                cache.clear()
            hit = cache[key] = (pm, br.left(), br.top(), br.center().x(), m)
        pm, bl, bt, bcx, m = hit
        p.drawPixmap(QPointF(x - (bcx if center else 0) + bl - m, y + bt - m), pm)

    def paintEvent(self, e):
        g = self.game
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        if self.mode in ("menu", "shop", "board", "skins"):
            self._rects = {}
            self._floor(p, w, h, 0, 0)
            p.fillRect(0, 0, w, h, RawQColor(5, 8, 15, 170))
            {"menu": self._menu, "shop": self._shop, "board": self._board_screen,
             "skins": self._skins_screen}[self.mode](p, w, h)
            p.end()
            return
        cx, cy = g.px - w / 2, g.py - h / 2
        self._floor(p, w, h, cx, cy)
        sx = lambda x: x - cx
        sy = lambda y: y - cy
        # зоны брандмауэра
        for z in g.zones:
            a = 1 - z["age"] / z["life"]
            grd = QRadialGradient(QPointF(sx(z["x"]), sy(z["y"])), z["r"])
            grd.setColorAt(0, RawQColor(249, 115, 22, int(120 * a))); grd.setColorAt(1, RawQColor(239, 68, 68, int(30 * a)))
            p.setPen(Qt.NoPen); p.setBrush(grd); p.drawEllipse(QPointF(sx(z["x"]), sy(z["y"])), z["r"], z["r"])
        # боты-турели
        for b in g.bots:
            x, y = sx(b["x"]), sy(b["y"])
            p.setPen(QPen(RawQColor(15, 18, 28), 1.6)); p.setBrush(RawQColor("#64748b")); p.drawRoundedRect(QRectF(x - 9, y - 8, 18, 16), 4, 4)
            p.setBrush(RawQColor("#86efac")); p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(x - 4, y - 1), 2, 2); p.drawEllipse(QPointF(x + 4, y - 1), 2, 2)
            p.setPen(QPen(RawQColor("#94a3b8"), 1.4)); p.drawLine(QPointF(x, y - 8), QPointF(x, y - 13))
            p.setPen(Qt.NoPen); p.setBrush(RawQColor("#f87171")); p.drawEllipse(QPointF(x, y - 14), 1.8, 1.8)
            p.setBrush(RawQColor(0, 0, 0, 150)); p.drawRect(QRectF(x - 9, y + 10, 18, 3))   # сколько осталось жить
            p.setBrush(RawQColor("#86efac")); p.drawRect(QRectF(x - 9, y + 10, 18 * max(0, b["life"]) / b["max"], 3))
        # аура перезагрузки
        if "reboot" in g.weapons:
            r = g.w("reboot")["r"]
            pulse = 0.5 + 0.5 * math.sin(g.t * 4)
            p.setPen(QPen(RawQColor(56, 189, 248, 90 + int(60 * pulse)), 2))
            p.setBrush(RawQColor(56, 189, 248, 22 + int(18 * pulse)))
            p.drawEllipse(QPointF(w / 2, h / 2), r, r)
        # опыт и пицца
        p.setPen(QPen(RawQColor(6, 78, 59), 1))
        for gm in g.gems:
            x, y = sx(gm["x"]), sy(gm["y"])
            if -10 < x < w + 10 and -10 < y < h + 10:
                s = 4 if gm["v"] < 5 else (6 if gm["v"] < 20 else 8)
                p.setBrush(RawQColor("#4ade80") if gm["v"] < 5 else (RawQColor("#38bdf8") if gm["v"] < 20 else RawQColor("#fbbf24")))
                p.drawPolygon(QPolygonF([QPointF(x, y - s), QPointF(x + s * 0.75, y), QPointF(x, y + s), QPointF(x - s * 0.75, y)]))
        for pz in g.pizzas:
            x, y = sx(pz["x"]), sy(pz["y"])
            p.setPen(QPen(RawQColor("#7c2d12"), 1.5)); p.setBrush(RawQColor("#fbbf24"))
            p.drawPolygon(QPolygonF([QPointF(x - 8, y - 6), QPointF(x + 8, y - 6), QPointF(x, y + 9)]))
            p.setPen(Qt.NoPen); p.setBrush(RawQColor("#dc2626")); p.drawEllipse(QPointF(x - 2, y - 2), 2, 2); p.drawEllipse(QPointF(x + 3, y - 3), 1.6, 1.6)
        # серверная: зона, из которой не выйти
        if g.cage:
            cx0, cy0, cr = sx(g.cage["x"]), sy(g.cage["y"]), g.cage["r"]
            outside = QPainterPath(); outside.addRect(QRectF(0, 0, w, h))
            inside = QPainterPath(); inside.addEllipse(QPointF(cx0, cy0), cr, cr)
            p.setPen(Qt.NoPen); p.setBrush(RawQColor(127, 29, 29, 70)); p.drawPath(outside.subtracted(inside))
            pen = QPen(RawQColor("#fbbf24"), 4, Qt.CustomDashLine); pen.setDashPattern([3, 2])
            pen.setDashOffset(-g.t * 6)
            p.setPen(pen); p.setBrush(Qt.NoBrush); p.drawEllipse(QPointF(cx0, cy0), cr, cr)
        # подсказки способностей боссов
        for en in g.enemies:
            if en.get("phase") == "wind":                     # дедлайн целится
                x, y = sx(en["x"]), sy(en["y"])
                dxl, dyl = en["dir"]
                pen = QPen(RawQColor(239, 68, 68, 150 + int(80 * math.sin(g.t * 30))), en["r"] * 1.2)
                pen.setCapStyle(Qt.RoundCap); p.setPen(pen)
                p.drawLine(QPointF(x, y), QPointF(x + dxl * 240, y + dyl * 240))
            elif en.get("phase") == "tp":                     # VPN сейчас прыгнет сюда
                tx, ty = sx(en["tp"][0]), sy(en["tp"][1])
                pulse = 0.5 + 0.5 * math.sin(g.t * 20)
                p.setPen(QPen(RawQColor(167, 139, 250, 220), 2)); p.setBrush(RawQColor(167, 139, 250, int(40 + 60 * pulse)))
                p.drawEllipse(QPointF(tx, ty), en["r"] + 6, en["r"] + 6)
        # враги
        for en in g.enemies:
            x, y = sx(en["x"]), sy(en["y"])
            if -50 < x < w + 50 and -50 < y < h + 50:
                if en.get("slow_t", 0) > 0:             # замедлен — голубое кольцо
                    p.setPen(QPen(RawQColor(147, 197, 253, 170), 2)); p.setBrush(RawQColor(147, 197, 253, 40))
                    p.drawEllipse(QPointF(x, y), en["r"] + 4, en["r"] + 4)
                pm = _avral_sprite(en["type"], en["flash"] > 0)
                p.drawPixmap(int(x - pm.width() / 2), int(y - pm.height() / 2), pm)
                if en["type"] == "director" or en.get("boss"):
                    bw = en["r"] * 2.2
                    p.setPen(Qt.NoPen); p.setBrush(RawQColor(0, 0, 0, 160)); p.drawRect(QRectF(x - bw / 2, y - en["r"] - 12, bw, 5))
                    p.setBrush(RawQColor("#ef4444")); p.drawRect(QRectF(x - bw / 2, y - en["r"] - 12, bw * max(0, en["hp"]) / en["max"], 5))
        # снаряды
        for pr in g.projs:
            x, y = sx(pr["x"]), sy(pr["y"])
            kind = pr.get("kind", "ping")
            if kind == "paper":                         # лист А4
                p.save(); p.translate(x, y); p.rotate((g.t * 900 + id(pr) % 360) % 360)
                p.setPen(QPen(RawQColor(15, 18, 28), 1)); p.setBrush(RawQColor("#f8fafc")); p.drawRect(QRectF(-5, -6.5, 10, 13))
                p.setPen(QPen(RawQColor("#94a3b8"), 1)); p.drawLine(QPointF(-3, -3), QPointF(3, -3)); p.drawLine(QPointF(-3, 0), QPointF(3, 0))
                p.restore()
            elif kind == "mouse":                       # мышка на проводе
                p.setPen(QPen(RawQColor(148, 163, 184, 170), 1.5)); p.drawLine(QPointF(w / 2, h / 2), QPointF(x, y))
                p.save(); p.translate(x, y); p.rotate(math.degrees(math.atan2(pr["vy"], pr["vx"])) + 90)
                p.setPen(QPen(RawQColor(15, 18, 28), 1.5)); p.setBrush(RawQColor("#cbd5e1")); p.drawRoundedRect(QRectF(-6, -9, 12, 18), 6, 6)
                p.setPen(QPen(RawQColor("#475569"), 1.2)); p.drawLine(QPointF(0, -9), QPointF(0, -2))
                p.restore()
            elif kind == "botshot":
                p.setPen(Qt.NoPen); p.setBrush(RawQColor("#86efac")); p.drawEllipse(QPointF(x, y), 3, 3)
            else:                                       # пинг
                p.setPen(QPen(RawQColor(34, 211, 238, 110), 3)); p.drawLine(QPointF(x, y), QPointF(x - pr["vx"] * 0.03, y - pr["vy"] * 0.03))
                p.setPen(Qt.NoPen); p.setBrush(RawQColor("#a5f3fc")); p.drawEllipse(QPointF(x, y), 4, 4)
        # снаряды боссов
        for b in g.ebullets:
            x, y = sx(b["x"]), sy(b["y"])
            if b["kind"] == "glavbuh":                        # отчёт
                p.save(); p.translate(x, y); p.rotate(math.degrees(math.atan2(b["vy"], b["vx"])))
                p.setPen(QPen(RawQColor(15, 18, 28), 1.2)); p.setBrush(RawQColor("#fecaca")); p.drawRect(QRectF(-6, -4.5, 12, 9))
                p.setPen(QPen(RawQColor("#dc2626"), 1.2)); p.drawLine(QPointF(-3, -1), QPointF(3, -1)); p.drawLine(QPointF(-3, 2), QPointF(1, 2))
                p.restore()
            else:
                p.setPen(QPen(RawQColor(15, 18, 28), 1.2)); p.setBrush(RawQColor("#f97316")); p.drawEllipse(QPointF(x, y), 6, 6)
        # волны рассылки
        for wv in g.waves:
            x, y = sx(wv["x"]), sy(wv["y"])
            k = wv["r"] / wv["R"]
            p.setPen(QPen(RawQColor(191, 219, 254, int(220 * (1 - k * 0.7))), 3)); p.setBrush(RawQColor(147, 197, 253, int(30 * (1 - k))))
            p.drawEllipse(QPointF(x, y), wv["r"], wv["r"])
            p.setFont(self._f_small); p.setPen(RawQColor(255, 255, 255, int(230 * (1 - k * 0.6))))
            for j in range(8):
                a = j * math.pi / 4 + k
                p.drawText(QRectF(x + math.cos(a) * wv["r"] - 8, y + math.sin(a) * wv["r"] - 8, 16, 16), Qt.AlignCenter, "✉")
        # бэкапы
        if "backups" in g.weapons:
            s = g.w("backups")
            for i in range(s["n"]):
                a = g._orb_angle + i * 2 * math.pi / s["n"]
                x, y = w / 2 + math.cos(a) * 78, h / 2 + math.sin(a) * 78
                p.save(); p.translate(x, y); p.rotate(math.degrees(a) * 2)
                p.setPen(QPen(RawQColor(15, 18, 28), 1.5)); p.setBrush(RawQColor("#2563eb")); p.drawRect(QRectF(-8, -8, 16, 16))
                p.setPen(Qt.NoPen); p.setBrush(RawQColor("#e2e8f0")); p.drawRect(QRectF(-5, -8, 10, 6))
                p.setBrush(RawQColor("#94a3b8")); p.drawRect(QRectF(-4, 2, 8, 6))
                p.restore()
        # игрок
        self._player(p, w / 2, h / 2, g)
        # эффекты
        for f in g.fx:
            k = 1 - f["age"] / f["life"]
            if f["k"] == "whip":
                x0 = sx(f["x"]); y0 = sy(f["y"])
                x1 = x0 + f["d"] * f["rng"]
                grd = QLinearGradient(QPointF(x0, y0), QPointF(x1, y0))
                grd.setColorAt(0, RawQColor(250, 204, 21, int(220 * k))); grd.setColorAt(1, RawQColor(250, 204, 21, 0))
                p.setPen(Qt.NoPen); p.setBrush(grd)
                p.drawRoundedRect(QRectF(min(x0, x1), y0 - 14 * k - 4, abs(x1 - x0), 28 * k + 8), 10, 10)
            elif f["k"] == "bolt":
                x, y = sx(f["x"]), sy(f["y"])
                rnd = random.Random(int(f["x"] * 7 + f["y"]))
                pts, yy = [QPointF(x + rnd.uniform(-20, 20), y - 220)], y - 220
                while yy < y - 20:
                    yy += 35
                    pts.append(QPointF(x + rnd.uniform(-14, 14), min(yy, y)))
                pts.append(QPointF(x, y))
                p.setPen(QPen(RawQColor(253, 224, 71, int(255 * k)), 3)); p.setBrush(Qt.NoBrush)
                p.drawPolyline(QPolygonF(pts))
                aoe = f.get("aoe", 35)
                p.setPen(Qt.NoPen); p.setBrush(RawQColor(253, 224, 71, int(90 * k))); p.drawEllipse(QPointF(x, y), aoe, aoe)
        nums = [f for f in g.fx if f["k"] == "num"][-50:]
        for f in nums:
            k = f["age"] / f["life"]
            p.setOpacity(1 - k * k)
            if f.get("t"):
                self._outlined(p, sx(f["x"]), sy(f["y"]) - 22 * k, f["t"], self._f_num, "#67e8f9", width=2.6)
            else:
                self._outlined(p, sx(f["x"]), sy(f["y"]) - 22 * k, str(int(round(f["v"]))), self._f_num, "#ffffff", width=2.6)
        p.setOpacity(1.0)
        # HUD: здоровье под героем
        hpw = 34
        p.setPen(Qt.NoPen); p.setBrush(RawQColor(0, 0, 0, 170)); p.drawRect(QRectF(w / 2 - hpw / 2, h / 2 + 22, hpw, 5))
        p.setBrush(RawQColor("#22c55e") if g.hp > g.max_hp() * 0.4 else RawQColor("#ef4444"))
        p.drawRect(QRectF(w / 2 - hpw / 2, h / 2 + 22, hpw * g.hp / g.max_hp(), 5))
        # HUD: опыт, время, счёт
        p.setBrush(RawQColor(0, 0, 0, 170)); p.drawRect(QRectF(0, 0, w, 10))
        p.setBrush(RawQColor("#4ade80")); p.drawRect(QRectF(0, 0, w * min(1.0, g.xp / g.xp_need), 10))
        self._outlined(p, 12, 32, "Ур. %d" % g.level, self._f_mid, "#ffffff", center=False)
        self._outlined(p, w / 2, 40, _avral_mmss(g.t), self._f_big, "#ffffff")
        if g.endless:
            best = (self._best.get("endless_best") or {}).get("time", 0)
            sub = "♾️ сверхурочные · твой рекорд %s" % _avral_mmss(best) if best else "♾️ сверхурочные · первый заход"
            self._outlined(p, w / 2, 58, sub, self._f_small, "#f0abfc" if g.t > best > 0 else "#94a3b8", width=2.4)
        else:
            self._outlined(p, w / 2, 58, "до конца смены %s" % _avral_mmss(AVRAL_WIN_TIME - g.t), self._f_small, "#94a3b8", width=2.4)
        self._outlined(p, w - 12 - QFontMetrics(self._f_mid).horizontalAdvance("✔ %d закрыто" % g.kills), 32,
                       "✔ %d закрыто" % g.kills, self._f_mid, "#fde68a", center=False)
        def slot(x, icon, lv=None, glow=False, empty=False):
            r = QRectF(x, h - 42, 34, 32)
            if empty:
                p.setPen(QPen(RawQColor(255, 255, 255, 40), 1, Qt.DashLine)); p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r, 6, 6)
                return
            p.setPen(QPen(RawQColor("#4ade80"), 2) if glow else Qt.NoPen)
            p.setBrush(RawQColor(0, 0, 0, 150)); p.drawRoundedRect(r, 6, 6)
            p.setPen(RawQColor("#ffffff")); p.setFont(self._f_mid); p.drawText(QRectF(x, h - 44, 34, 28), Qt.AlignCenter, icon)
            if lv is not None:
                p.setFont(self._f_small); p.setPen(RawQColor("#fbbf24")); p.drawText(QRectF(x, h - 24, 32, 14), Qt.AlignRight, str(lv))
        x = 12
        wk = list(g.weapons.items())
        for i in range(AVRAL_MAX_WEAPONS):                 # 5 слотов оружия (пустые — пунктиром)
            if i < len(wk):
                key, lv = wk[i]
                slot(x, AVRAL_WEAPONS[key]["icon"], lv, glow=g.has_syn(key))
            else:
                slot(x, "", empty=True)
            x += 38
        x += 10
        for it in sorted(g.items):                         # предметы (зелёная рамка — связка с оружием активна)
            slot(x, AVRAL_ITEMS[it]["icon"], glow=AVRAL_ITEMS[it]["weapon"] in g.weapons)
            x += 38
        if g.items:
            x += 10
        for key, lv in g.passives.items():
            slot(x, AVRAL_PASSIVES[key]["icon"], lv)
            x += 38
        bosses = [en for en in g.enemies if en.get("boss")]
        for i, en in enumerate(bosses[:2]):
            bw, by = 380, 72 + i * 26
            p.setPen(Qt.NoPen); p.setBrush(RawQColor(0, 0, 0, 170)); p.drawRoundedRect(QRectF(w / 2 - bw / 2, by, bw, 18), 5, 5)
            p.setBrush(RawQColor("#dc2626")); p.drawRoundedRect(QRectF(w / 2 - bw / 2, by, bw * max(0.0, en["hp"]) / en["max"], 18), 5, 5)
            p.setFont(self._f_small); p.setPen(RawQColor("#ffffff"))
            label = AVRAL_ENEMIES[en["type"]]["name"]
            if "stay" in en:
                label += "  ·  уйдёт через %d с" % max(0, math.ceil(en["stay"]))
            p.drawText(QRectF(w / 2 - bw / 2, by, bw, 18), Qt.AlignCenter, label)
        banners = [f for f in g.fx if f["k"] == "banner"][-3:]      # одновременные — столбиком
        for i, f in enumerate(banners):
            p.setOpacity(min(1.0, 3 * (1 - f["age"] / f["life"])))
            self._outlined(p, w / 2, h * 0.28 + i * 36, f["text"], self._f_big, "#fca5a5", width=4)
            p.setOpacity(1.0)
        # оверлеи
        self._card_rects, self._btn_rects, self._rects = [], {}, {}
        if g.state == "levelup":
            self._levelup(p, w, h, g)
        elif g.state in ("over", "win"):
            self._summary(p, w, h, g)
        elif self.paused:
            p.fillRect(0, 0, w, h, RawQColor(0, 0, 0, 150))
            self._outlined(p, w / 2, h / 2 - 20, "Пауза", self._f_big, "#ffffff")
            self._outlined(p, w / 2, h / 2 + 8, "P, Esc или пробел — продолжить", self._f_small, "#94a3b8", width=2.4)
            r = QRectF(w / 2 - 190, h / 2 + 24, 180, 36)
            self._btn(p, r, "▶  Продолжить", True)
            self._rects["resume"] = r
            r2 = QRectF(w / 2 + 10, h / 2 + 24, 180, 36)
            self._btn(p, r2, "⏹  Сдать смену", False)
            self._rects["giveup"] = r2
        p.end()

    def _btn(self, p, r, text, primary):
        p.setPen(QPen(RawQColor("#3b82f6") if primary else RawQColor("#334155"), 1.5))
        p.setBrush(RawQColor("#1e3a5f") if primary else RawQColor("#1e2130"))
        p.drawRoundedRect(r, 8, 8)
        p.setPen(RawQColor("#ffffff")); p.setFont(self._f_mid); p.drawText(r, Qt.AlignCenter, text)

    def _levelup(self, p, w, h, g):
        p.fillRect(0, 0, w, h, RawQColor(0, 0, 0, 160))
        self._outlined(p, w / 2, h / 2 - 140, "Новый уровень! Выбери улучшение", self._f_big, "#4ade80", width=4)
        n = len(g.choices)
        cw, ch, gap = 226, 214, 18
        x0 = w / 2 - (n * cw + (n - 1) * gap) / 2
        wrap = Qt.AlignHCenter | Qt.TextWordWrap
        for i, c in enumerate(g.choices):
            r = QRectF(x0 + i * (cw + gap), h / 2 - 110, cw, ch)
            self._card_rects.append(r)
            hov = i == self._hover
            item = c["kind"] == "item"
            p.setPen(QPen(RawQColor("#4ade80") if hov else (RawQColor("#7c3aed") if item else RawQColor("#334155")), 2))
            p.setBrush(RawQColor("#1e293b") if hov else RawQColor("#111827"))
            p.drawRoundedRect(r, 12, 12)
            p.setFont(self._f_icon); p.setPen(RawQColor("#ffffff"))
            p.drawText(QRectF(r.x(), r.y() + 8, cw, 40), Qt.AlignCenter, c["icon"])
            nf = self._f_mid if QFontMetrics(self._f_mid).horizontalAdvance(c["name"]) <= cw - 12 else self._f_small
            p.setFont(nf); p.drawText(QRectF(r.x(), r.y() + 52, cw, 22), Qt.AlignCenter, c["name"])
            p.setFont(self._f_small)
            if item:
                tag, tag_c = "Предмет", "#c4b5fd"
            elif c["kind"] == "weapon":
                tag, tag_c = ("Новое оружие!" if c["lvl"] == 1 else "Ур. %d" % c["lvl"]), "#fbbf24"
            else:
                tag, tag_c = ("Новое!" if c["lvl"] == 1 else ("Ур. %d" % c["lvl"] if c["lvl"] else "")), "#fbbf24"
            p.setPen(RawQColor(tag_c)); p.drawText(QRectF(r.x(), r.y() + 76, cw, 16), Qt.AlignCenter, tag)
            tx, tw = r.x() + 12, cw - 24
            if item:
                # ▲ — польза, ▼ — минус; сам текст не меняем (у некоторых плюсов знак «−» и наоборот)
                p.setPen(RawQColor("#4ade80")); p.drawText(QRectF(tx, r.y() + 98, tw, 18), wrap, "▲ " + c["plus"])
                p.setPen(RawQColor("#f87171")); p.drawText(QRectF(tx, r.y() + 118, tw, 18), wrap, "▼ " + c["minus"])
                if c["syn"]:
                    p.setPen(RawQColor("#93c5fd") if c["syn_on"] else RawQColor("#64748b"))
                    p.drawText(QRectF(tx, r.y() + 142, tw, 44), wrap, c["syn"] + ("" if c["syn_on"] else "  (оружия пока нет)"))
                else:
                    p.setPen(RawQColor("#64748b")); p.drawText(QRectF(tx, r.y() + 142, tw, 44), wrap, "без синергии")
            else:
                p.setPen(RawQColor("#cbd5e1")); p.drawText(QRectF(tx, r.y() + 98, tw, 46), wrap, c["desc"])
                if c.get("syn"):
                    p.setPen(RawQColor("#93c5fd") if c.get("syn_on") else RawQColor("#64748b"))
                    p.drawText(QRectF(tx, r.y() + 150, tw, 34), wrap,
                               ("усилено: " if c.get("syn_on") else "усиливает: ") + c["syn"].replace("🔗 ", "🔗 "))
            p.setPen(RawQColor("#64748b"))
            p.drawText(QRectF(r.x(), r.bottom() - 22, cw, 16), Qt.AlignCenter, "клавиша %d" % (i + 1))
        if len(g.weapons) >= AVRAL_MAX_WEAPONS:
            self._outlined(p, w / 2, h / 2 + ch - 110 + 22, "Все %d слотов оружия заняты — новое оружие больше не выпадает"
                           % AVRAL_MAX_WEAPONS, self._f_small, "#94a3b8", width=2.4)
        if g.rerolls > 0:
            r = QRectF(w / 2 - 150, h / 2 + ch - 110 + 34, 300, 34)
            self._btn(p, r, "🎲  Перевыбрать (R) · осталось %d" % g.rerolls, False)
            self._rects["reroll"] = r

    def _summary(self, p, w, h, g):
        p.fillRect(0, 0, w, h, RawQColor(0, 0, 0, 175))
        win = g.state == "win"
        d = self._best
        title = ("Сверхурочные окончены" if g.endless else ("Смена закрыта! 🎉" if win else "Смена провалена"))
        self._outlined(p, w / 2, h / 2 - 110, title, self._f_big,
                       "#f0abfc" if g.endless else ("#4ade80" if win else "#f87171"), width=4)
        self._outlined(p, w / 2, h / 2 - 80, "%s %s" % (g.tier_cfg["icon"], g.tier_cfg["name"]), self._f_small,
                       "#94a3b8", width=2.4)
        lines = [("Продержался %s  ·  уровень %d  ·  закрыто проблем: %d" % (_avral_mmss(g.t), g.level, g.kills),
                  self._f_mid, "#ffffff"),
                 ("Премия: +%d 💰   ·   в кошельке %d" % (d.get("last_earned", 0), d.get("money", 0)),
                  self._f_mid, "#fde68a")]
        if d.get("unlocked_now") is not None:
            t = AVRAL_TIERS[d["unlocked_now"]]
            lines.append(("Открыта новая сложность: %s %s!" % (t["icon"], t["name"]), self._f_mid, "#f472b6"))
        if g.endless:
            lines.append((("🏆 Новый личный рекорд сверхурочных: %s!" % _avral_mmss(g.t)) if d.get("record_now") else
                          "Рекорд сверхурочных: %s" % _avral_mmss((d.get("endless_best") or {}).get("time", 0)),
                          self._f_mid, "#f0abfc" if d.get("record_now") else "#94a3b8"))
        lines.append(("Рекорды: %s  ·  ур. %d  ·  %d закрыто  ·  смен закрыто %d из %d" % (
            _avral_mmss(d.get("best_time", 0)), d.get("best_level", 0), d.get("best_kills", 0),
            d.get("wins", 0), d.get("runs", 0)), self._f_small, "#94a3b8"))
        for i, (t, f, c) in enumerate(lines):
            self._outlined(p, w / 2, h / 2 - 44 + i * 28, t, f, c, width=2.6)
        y = h / 2 - 44 + len(lines) * 28 + 6
        for name, text, x, primary in (("again", "↻  Ещё смена (R)", w / 2 - 290, True),
                                       ("shop", "🛒  Магазин (M)", w / 2 - 90, False),
                                       ("menu", "☰  Меню (Esc)", w / 2 + 110, False)):
            r = QRectF(x, y, 180, 40)
            self._btn(p, r, text, primary)
            self._rects[name] = r

    def _hovered(self, r):
        m = getattr(self, "_mouse", None)
        return m is not None and r.contains(m)

    def _menu(self, p, w, h):
        d = self._best
        self._outlined(p, w / 2, h * 0.2, "🎧 SUPPORT SURVIVORS", self._f_title, "#fbbf24", width=5)
        self._outlined(p, w / 2, h * 0.2 + 30, "Продержись смену в поддержке, когда тикеты лезут со всех сторон",
                       self._f_small, "#94a3b8", width=2.4)
        self._outlined(p, w / 2, h * 0.2 + 66, "💰 %d премий" % d["money"], self._f_mid, "#fde68a")
        sel = min(int(d.get("tier_sel", 0)), int(d.get("tier_won", -1)) + 1)
        n = len(AVRAL_TIERS)
        gap = 14
        tw = min(200, (w - 40 - (n - 1) * gap) / n)
        x0 = w / 2 - (n * tw + (n - 1) * gap) / 2
        ty = h * 0.2 + 96
        for i, t in enumerate(AVRAL_TIERS):
            r = QRectF(x0 + i * (tw + gap), ty, tw, 92)
            self._rects["tier%d" % i] = r
            unlocked = self._tier_unlocked(i)
            on = i == sel
            p.setPen(QPen(RawQColor("#fbbf24") if on else (RawQColor("#475569") if self._hovered(r) and unlocked
                                                         else RawQColor("#1f2937")), 2))
            p.setBrush(RawQColor("#1f2937") if on else RawQColor("#0f172a"))
            p.drawRoundedRect(r, 10, 10)
            p.setOpacity(1.0 if unlocked else 0.45)
            p.setFont(self._f_mid); p.setPen(RawQColor("#ffffff"))
            p.drawText(QRectF(r.x(), r.y() + 10, tw, 22), Qt.AlignCenter,
                       ("%s  %s" % (t["icon"], t["name"])) if unlocked else "🔒  %s" % t["name"])
            p.setFont(self._f_small); p.setPen(RawQColor("#94a3b8"))
            p.drawText(QRectF(r.x() + 8, r.y() + 34, tw - 16, 56), Qt.AlignHCenter | Qt.TextWordWrap,
                       t["desc"] if unlocked else "Закрой смену «%s», чтобы открыть" % AVRAL_TIERS[i - 1]["name"])
            p.setOpacity(1.0)
        by = ty + 116
        btns = (("start", "▶  Начать смену (Enter)", True), ("shop", "🛒  Магазин (M)", False),
                ("skins", "👕  Скины (K)", False), ("board", "🏆  Рекорды (L)", False))
        bw = min(230, (w - 40 - 3 * 10) / 4)
        for i, (name, text, primary) in enumerate(btns):
            x = w / 2 - (4 * bw + 30) / 2 + i * (bw + 10)
            r = QRectF(x, by, bw, 44)
            self._btn(p, r, text, primary)
            self._rects[name] = r
        if d.get("runs"):
            self._outlined(p, w / 2, by + 78, "Рекорды: %s  ·  ур. %d  ·  %d закрыто  ·  смен закрыто %d из %d" % (
                _avral_mmss(d.get("best_time", 0)), d.get("best_level", 0), d.get("best_kills", 0),
                d.get("wins", 0), d.get("runs", 0)), self._f_small, "#64748b", width=2.4)
        self._outlined(p, w / 2, h - 24, "Движение — WASD или стрелки · пауза — P / Esc · ←/→ — сложность",
                       self._f_small, "#475569", width=2.2)

    def _skins_screen(self, p, w, h):
        d = self._best
        self._outlined(p, w / 2, 48, "👕 Скины", self._f_big, "#ffffff", width=4)
        self._outlined(p, w / 2, 74, "💰 %d премий  ·  нажми на скин, чтобы надеть или купить" % d["money"],
                       self._f_small, "#fde68a", width=2.4)
        cols, gap = 4, 10
        cw = min(210, (w - 40 - (cols - 1) * gap) / cols)
        ch = min(170, (h - 150 - 2 * gap) / 3)
        x0 = w / 2 - (cols * cw + (cols - 1) * gap) / 2
        y0 = 90
        sel = d.get("skin", "classic")
        achv_titles = {a["id"]: a["title"] for a in ACHIEVEMENTS}
        for i, (key, name, how, params) in enumerate(AVRAL_SKINS):
            r = QRectF(x0 + (i % cols) * (cw + gap), y0 + (i // cols) * (ch + gap), cw, ch)
            self._rects["skin:" + key] = r
            owned = self._skin_unlocked(key)
            can_buy = how[0] == "money" and not owned and d["money"] >= how[1]
            border = RawQColor("#fbbf24") if key == sel else (RawQColor("#4ade80") if (can_buy or owned) and self._hovered(r)
                                                            else RawQColor("#1f2937"))
            p.setPen(QPen(border, 2)); p.setBrush(RawQColor("#111827")); p.drawRoundedRect(r, 10, 10)
            p.save()
            p.translate(r.center().x(), r.y() + ch * 0.48)
            sc = ch / 72.0
            p.scale(sc, sc)
            p.setOpacity(1.0 if owned or how[0] == "money" else 0.45)
            avral_draw_hero(p, params, 0.6)
            p.restore()
            p.setOpacity(1.0)
            p.setFont(self._f_mid if QFontMetrics(self._f_mid).horizontalAdvance(name) <= cw - 12 else self._f_small)
            p.setPen(RawQColor("#ffffff")); p.drawText(QRectF(r.x(), r.bottom() - 46, cw, 20), Qt.AlignCenter, name)
            p.setFont(self._f_small)
            if key == sel:
                status, col = "✓ Надет", "#fbbf24"
            elif owned:
                status, col = "Надеть", "#93c5fd"
            elif how[0] == "money":
                status, col = "💰 %d" % how[1], "#4ade80" if can_buy else "#64748b"
            else:
                status, col = "🔒 «%s»" % achv_titles.get(how[1], how[1]), "#fbbf24"
            p.setPen(RawQColor(col))
            p.drawText(QRectF(r.x() + 6, r.bottom() - 26, cw - 12, 22), Qt.AlignCenter | Qt.TextWordWrap, status)
        r = QRectF(w / 2 - 110, h - 50, 220, 38)
        self._btn(p, r, "←  Назад (Esc)", True)
        self._rects["back"] = r

    def _board_screen(self, p, w, h):
        import getpass
        me = getpass.getuser().lower()
        b = self._board
        self._outlined(p, w / 2, 52, "🏆 Рекорды", self._f_big, "#ffffff", width=4)
        for i, (tab, text) in enumerate((("endless", "♾️  Сверхурочные"), ("career", "🏅  Карьера"))):
            r = QRectF(w / 2 - 230 + i * 240, 70, 220, 32)
            on = b["tab"] == tab
            p.setPen(QPen(RawQColor("#fbbf24") if on else RawQColor("#334155"), 2))
            p.setBrush(RawQColor("#1f2937") if on else RawQColor("#0f172a")); p.drawRoundedRect(r, 8, 8)
            p.setFont(self._f_mid); p.setPen(RawQColor("#ffffff")); p.drawText(r, Qt.AlignCenter, text)
            self._rects["tab:" + tab] = r
        if b["tab"] == "endless":
            rows = sorted([e for e in b["entries"] if e.get("endless") and e["endless"]["time"] > 0],
                          key=lambda e: (-e["endless"]["time"], -e["endless"]["kills"]))
            cols = [("#", 44), ("Игрок", 0), ("Продержался", 120), ("Закрыто", 100), ("Уровень", 90), ("Когда", 110)]
            def cells(e):
                en = e["endless"]
                return [_avral_mmss(en["time"]), str(en["kills"]), str(en["level"]),
                        time.strftime("%d.%m.%Y", time.localtime(en.get("ts") or e["ts"]))]
            empty = "Пока никто не дошёл до сверхурочных — закрой «Годовой отчёт», чтобы открыть их"
        else:
            rows = sorted([e for e in b["entries"] if e["runs"] > 0],
                          key=lambda e: (-e["tier_won"], -e["wins"], -e["earned_total"]))
            cols = [("#", 44), ("Игрок", 0), ("Лучшая закрытая смена", 210), ("Закрыто", 90), ("Всего смен", 100), ("Премий", 90)]
            def cells(e):
                tw = e["tier_won"]
                best = ("%s %s" % (AVRAL_TIERS[tw]["icon"], AVRAL_TIERS[tw]["name"])) if tw >= 0 else "—"
                return [best, str(e["wins"]), str(e["runs"]), str(e["earned_total"])]
            empty = "Пока никто не сыграл ни одной смены"
        tw_ = min(w - 60, 820)
        x0, y = w / 2 - tw_ / 2, 118
        fixed = sum(cw for _, cw in cols)
        widths = [cw if cw else tw_ - fixed for _, cw in cols]
        p.setPen(Qt.NoPen); p.setBrush(RawQColor("#1e2130")); p.drawRoundedRect(QRectF(x0, y, tw_, 28), 6, 6)
        p.setFont(self._f_small); p.setPen(RawQColor("#94a3b8"))
        x = x0
        for (name, _), cw in zip(cols, widths):
            p.drawText(QRectF(x + 8, y, cw - 16, 28), Qt.AlignVCenter | (Qt.AlignLeft if name == "Игрок" else Qt.AlignCenter), name)
            x += cw
        y += 32
        if b["loading"]:
            self._outlined(p, w / 2, y + 40, "⏳ Загружаю таблицу…", self._f_mid, "#94a3b8")
        elif not rows:
            p.setFont(self._f_mid); p.setPen(RawQColor("#64748b"))
            p.drawText(QRectF(x0, y + 10, tw_, 60), Qt.AlignCenter | Qt.TextWordWrap, empty)
        rh = 30
        max_rows = max(3, int((h - y - 80) // rh))
        shown = rows[:max_rows]
        my_i = next((i for i, e in enumerate(rows) if e["user"].lower() == me), None)
        if my_i is not None and my_i >= max_rows:            # своя строка, если не попал в видимые
            shown = rows[:max_rows - 1] + [rows[my_i]]
        medals = {0: "🥇", 1: "🥈", 2: "🥉"}
        for e in shown:
            i = rows.index(e)
            mine = e["user"].lower() == me
            p.setPen(Qt.NoPen); p.setBrush(RawQColor(251, 191, 36, 40) if mine else RawQColor(255, 255, 255, 8 if i % 2 else 0))
            p.drawRect(QRectF(x0, y, tw_, rh - 2))
            vals = [medals.get(i, str(i + 1)), e["user"] + ("  (ты)" if mine else "")] + cells(e)
            x = x0
            for k, (v, cw) in enumerate(zip(vals, widths)):
                p.setFont(self._f_mid if k in (0, 1) else self._f_small)
                p.setPen(RawQColor("#fbbf24") if mine else RawQColor("#e2e8f0"))
                p.drawText(QRectF(x + 8, y, cw - 16, rh - 2), Qt.AlignVCenter | (Qt.AlignLeft if k == 1 else Qt.AlignCenter), v)
                x += cw
            y += rh
        if b["err"]:
            self._outlined(p, w / 2, h - 66, "⚠️ Таблица недоступна: %s. Показан только твой результат." % b["err"],
                           self._f_small, "#fbbf24", width=2.4)
        r = QRectF(w / 2 - 110, h - 54, 220, 38)
        self._btn(p, r, "←  Назад (Esc)", True)
        self._rects["back"] = r

    def _shop(self, p, w, h):
        d = self._best
        self._outlined(p, w / 2, 52, "🛒 Магазин улучшений", self._f_big, "#ffffff", width=4)
        self._outlined(p, w / 2, 80, "Действуют во всех следующих сменах  ·  💰 %d премий" % d["money"],
                       self._f_mid, "#fde68a")
        cols, cw, ch, gap = 5, 176, 158, 12
        x0 = w / 2 - (cols * cw + (cols - 1) * gap) / 2
        y0 = 104
        for i, (key, icon, name, desc, mx, _base) in enumerate(AVRAL_META):
            r = QRectF(x0 + (i % cols) * (cw + gap), y0 + (i // cols) * (ch + gap), cw, ch)
            self._rects["meta:" + key] = r
            lvl = int(d["meta"].get(key, 0))
            maxed = lvl >= mx
            cost = None if maxed else avral_meta_cost(key, lvl + 1)
            can = (not maxed) and d["money"] >= cost
            p.setPen(QPen(RawQColor("#4ade80") if can and self._hovered(r) else
                          (RawQColor("#fbbf24") if maxed else RawQColor("#1f2937")), 2))
            p.setBrush(RawQColor("#111827"))
            p.drawRoundedRect(r, 10, 10)
            p.setFont(self._f_icon); p.setPen(RawQColor("#ffffff"))
            p.drawText(QRectF(r.x(), r.y() + 6, cw, 36), Qt.AlignCenter, icon)
            nf = self._f_mid if QFontMetrics(self._f_mid).horizontalAdvance(name) <= cw - 12 else self._f_small
            p.setFont(nf); p.drawText(QRectF(r.x() + 4, r.y() + 44, cw - 8, 20), Qt.AlignCenter, name)
            pip, pg = 10, 5                                   # уровни — кружочками
            px0 = r.center().x() - (mx * pip + (mx - 1) * pg) / 2
            for k in range(mx):
                p.setPen(Qt.NoPen)
                p.setBrush(RawQColor("#fbbf24") if k < lvl else RawQColor("#334155"))
                p.drawEllipse(QRectF(px0 + k * (pip + pg), r.y() + 70, pip, pip))
            p.setFont(self._f_small); p.setPen(RawQColor("#cbd5e1"))
            p.drawText(QRectF(r.x() + 8, r.y() + 86, cw - 16, 36), Qt.AlignHCenter | Qt.TextWordWrap, desc)
            br = QRectF(r.x() + 14, r.bottom() - 32, cw - 28, 24)
            p.setPen(Qt.NoPen)
            p.setBrush(RawQColor("#065f46") if can else RawQColor("#1f2937"))
            p.drawRoundedRect(br, 6, 6)
            p.setPen(RawQColor("#fbbf24") if maxed else (RawQColor("#ffffff") if can else RawQColor("#64748b")))
            p.setFont(self._f_small)
            p.drawText(br, Qt.AlignCenter, "Максимум" if maxed else "💰 %d" % cost)
        by = y0 + 2 * (ch + gap) + 8
        r = QRectF(w / 2 - 250, by, 240, 40)
        self._btn(p, r, "←  Назад (Esc)", True)
        self._rects["back"] = r
        r = QRectF(w / 2 + 10, by, 240, 40)
        self._btn(p, r, "↺  Вернуть все премии", False)
        self._rects["refund"] = r


class AvralWindow(QWidget):
    def __init__(self, parent=None, main=None):
        super().__init__(parent, Qt.Window)
        self.setWindowTitle("Support Survivors — смена в поддержке")
        self.resize(1040, 680)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.view = AvralView(self)
        self.view.main = main              # главное окно МАоС — для достижений и скинов за них
        lay.addWidget(self.view)
        try:
            icon = _find_icon()
            if icon:
                self.setWindowIcon(QIcon(icon))
        except Exception:
            pass

    def showEvent(self, e):
        super().showEvent(e)
        self.view.start()
        self.view.setFocus()
        self.view._achv_sync()             # прогресс, сделанный раньше, тоже засчитывается

    def closeEvent(self, e):
        self.view.stop()
        if self.view.mode == "game" and self.view.game.state == "play":
            self.view.paused = True
        super().closeEvent(e)

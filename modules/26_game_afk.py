# -*- coding: utf-8 -*-
# MAoS · модуль «game_afk» — игра: AFK RPG и арена.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class AfkRpgGame:
    """Логика АФК-RPG без Qt: считается «в ожидаемых значениях», поэтому одинаково
    годится и для живой игры, и для расчёта прогресса за время отсутствия."""
    STAGE_KILLS = 5            # врагов на этапе
    # --- баланс ---
    BASE_SPD = 0.5             # ударов в секунду у героя без прокачки
    SPD_PER = 0.025            # прирост скорости за уровень Ловкости
    ATK_PER = 2.0              # прирост атаки за уровень Силы
    ENEMY_HP_G = 1.19          # рост здоровья врагов за этап
    ENEMY_ATK_G = 1.14         # рост урона врагов за этап
    GOLD_G = 1.15              # рост золота за этап
    KILL_HEAL = 0.15           # лечение за убийство (доля от макс. здоровья)
    SOUL_PASSIVE = 0.25        # бонус к атаке и золоту за каждую душу, когда-либо полученную
    MAX_G = 2500               # дальше этого этапа статы врагов не растут (защита float от переполнения)
    # улучшения за души: ключ, название, иконка, базовая цена (в душах), рост цены
    SOUL_UPGRADES = [
        ("atk",   "Мощь",        "💥", 2, 1.45),
        ("gold",  "Жадность",    "💰", 2, 1.45),
        ("hp",    "Закалка",     "🛡️", 2, 1.45),
        ("xp",    "Мудрость",    "📖", 3, 1.50),
        ("spd",   "Проворство",  "🌀", 5, 1.60),
        ("start", "Подарок",     "🎁", 3, 1.55),
        ("off",   "Долгий сон",  "🌙", 4, 1.70),
    ]
    RAGE_DUR, RAGE_CD = 8.0, 90.0
    RAGE_DMG, RAGE_TAKEN = 2.0, 1.5     # урон героя ×2, получаемый урон ×1.5
    STRIKE_CD, STRIKE_SECS = 10.0, 3.0  # «Удар» = 3 с урона, раз в 10 с
    OFFLINE_CAP = 8 * 3600     # максимум «отсутствия», за которое начисляем прогресс
    PRESTIGE_MIN_STAGE = 15    # с какого этапа доступно перерождение
    # ключ, название, иконка, базовая цена, рост цены, макс. уровень
    UPGRADES = [
        ("atk",  "Сила",       "🗡️", 15, 1.17, None),
        ("hp",   "Живучесть",  "❤️", 20, 1.17, None),
        ("spd",  "Ловкость",   "⚡", 60, 1.25, None),
        ("def",  "Броня",      "🛡️", 35, 1.19, None),
        ("crit", "Меткость",   "🎯", 90, 1.28, None),
    ]

    def __init__(self):
        self.gold = 0.0
        self.xp = 0.0
        self.level = 1
        self.stage = 1
        self.max_stage = 1          # лучший этап в текущем забеге
        self.best_stage = 1         # лучший этап за всё время
        self.cleared_max = 0        # самый дальний этап, на котором герой реально победил всех врагов
        self.kills = 0
        self.total_kills = 0
        self.deaths = 0
        self.souls = 0              # неистраченные души (валюта магазина)
        self.souls_total = 0        # всего получено за всё время (даёт пассивный бонус)
        self.soul_up = {k: 0 for k, *_ in self.SOUL_UPGRADES}
        self.prestiges = 0
        self.kill_in_stage = 0
        self.auto_push = True
        self.up = {k: 0 for k, *_ in self.UPGRADES}
        self.log = []               # последние события (для окна)
        self.rage_left = 0.0        # сколько ещё секунд длится «Ярость»
        self.rage_cd = 0.0          # перезарядка «Ярости»
        self.strike_cd = 0.0        # перезарядка «Удара»
        self._recalc()
        self.hero_hp = self.max_hp
        self._spawn()

    # ── производные характеристики ───────────────────────────────────
    @staticmethod
    def _soft(x, knee):
        """Мягкий потолок: до knee растёт 1:1, дальше всё медленнее (логарифмически),
        но никогда не останавливается — вложения не «сгорают»."""
        if x <= knee:
            return float(x)
        return knee * (1.0 + math.log(1.0 + (x - knee) / knee))

    def _recalc(self):
        u, su, L = self.up, self.soul_up, self.level
        sm = 1.0 + self.SOUL_PASSIVE * self.souls_total
        self.gold_mult = sm * 1.10 ** su["gold"]
        self.xp_mult = 1.10 ** su["xp"]
        self.atk = (5 + self.ATK_PER * u["atk"] + 0.5 * (L - 1)) * sm * 1.10 ** su["atk"]
        self.max_hp = (60 + 12 * u["hp"] + 4 * (L - 1)) * 1.10 ** su["hp"]
        self.def_val = 4 * u["def"] + L
        self.mit = 100.0 / (100.0 + self.def_val)      # множитель получаемого урона
        self.spd = (self.BASE_SPD + self.SPD_PER * self._soft(u["spd"], 60)) * 1.04 ** su["spd"]
        # шанс крита приближается к 75%, но Меткость при этом растит и множитель крита
        self.crit = 0.05 + 0.70 * (1.0 - math.exp(-u["crit"] / 50.0))
        self.crit_mult = 2.0 + 0.02 * u["crit"]
        self.dps_base = self.atk * self.spd * (1.0 + self.crit * (self.crit_mult - 1.0))
        self.regen = self.max_hp * 0.01                # лечение в секунду

    def offline_cap(self):
        """Сколько секунд отсутствия засчитывается (растёт от «Долгого сна»)."""
        return self.OFFLINE_CAP + 3600 * self.soul_up["off"]

    @property
    def dps(self):
        return self.dps_base * (self.RAGE_DMG if self.rage_left > 0 else 1.0)

    @property
    def taken_mult(self):
        """Во время «Ярости» герой получает больше урона."""
        return self.RAGE_TAKEN if self.rage_left > 0 else 1.0

    def xp_to_next(self):
        return 25 * 1.3 ** min(self.level - 1, 2500)

    # ── враги ────────────────────────────────────────────────────────
    @classmethod
    def enemy_stats(cls, stage, idx):
        """(hp, урон в секунду, золото, опыт, босс?) для врага idx этапа stage."""
        boss = (stage % 5 == 0 and idx == cls.STAGE_KILLS - 1)
        g = min(stage - 1, cls.MAX_G)
        hp = 28 * cls.ENEMY_HP_G ** g * (1 + 0.10 * idx)
        atk = 2.0 * cls.ENEMY_ATK_G ** g * (1 + 0.05 * idx)
        gold = 3 * cls.GOLD_G ** g
        xp = 3 * 1.13 ** g
        if boss:
            hp *= 6; atk *= 1.6; gold *= 5; xp *= 4
        return hp, atk / 1.2, gold, xp, boss

    ENEMY_NAMES = ["Слизень", "Гоблин", "Скелет", "Волк", "Орк", "Тролль",
                   "Вампир", "Голем", "Демон", "Дракон"]
    ENEMY_ICONS = ["🟢", "👺", "💀", "🐺", "👹", "🧌", "🧛", "🗿", "😈", "🐲"]

    @classmethod
    def enemy_kind(cls, stage):
        """Номер типа врага (0..9) — по нему выбирается имя и нарисованный спрайт."""
        return ((stage - 1) // 3) % len(cls.ENEMY_NAMES)

    @classmethod
    def enemy_look(cls, stage, idx):
        hp, dps, gold, xp, boss = cls.enemy_stats(stage, idx)
        k = cls.enemy_kind(stage)
        name = cls.ENEMY_NAMES[k]
        icon = cls.ENEMY_ICONS[k]
        if boss:
            return "Босс: " + name, icon
        return name, icon

    def _spawn(self):
        hp, edps, gold, xp, boss = self.enemy_stats(self.stage, self.kill_in_stage)
        self.enemy_max = hp
        self.enemy_hp = hp
        self.enemy_dps = edps
        self.enemy_gold = gold
        self.enemy_xp = xp
        self.enemy_boss = boss

    # ── можно ли идти на этап дальше ──────────────────────────────────
    def can_win(self, stage):
        """Оценка «осилит ли герой весь этап stage»: проходим врагов по очереди
        (с лечением за убийство) — здоровье не должно падать ниже 25%."""
        dps = self.dps_base
        if dps <= 0:
            return False
        hp = self.max_hp
        for i in range(self.STAGE_KILLS):
            ehp, edps, _g, _x, _b = self.enemy_stats(stage, i)
            hp -= max(0.0, edps * self.mit - self.regen) * (ehp / dps)
            if hp < 0.25 * self.max_hp:
                return False
            hp = min(self.max_hp, hp + self.KILL_HEAL * self.max_hp)
        return True

    # ── бой ───────────────────────────────────────────────────────────
    def _note(self, text):
        self.log.append(text)
        if len(self.log) > 40:
            del self.log[:len(self.log) - 40]

    def advance(self, seconds, step=None):
        """Проматывает бой на seconds секунд. Возвращает сводку изменений."""
        before = (self.gold, self.stage, self.total_kills, self.level)
        if seconds <= 0:
            return {"gold": 0.0, "stage": 0, "kills": 0, "levels": 0}
        t_left = float(seconds)
        guard = 0
        while t_left > 1e-9 and guard < 2_000_000:
            guard += 1
            # идём до конца «Ярости» (после неё меняется dps), затем остальное
            seg = min(t_left, self.rage_left) if self.rage_left > 0 else t_left
            self._fight(seg)
            if self.rage_left > 0:
                self.rage_left = max(0.0, self.rage_left - seg)
            self.rage_cd = max(0.0, self.rage_cd - seg)
            self.strike_cd = max(0.0, self.strike_cd - seg)
            t_left -= seg
        return {
            "gold": self.gold - before[0],
            "stage": self.stage - before[1],
            "kills": self.total_kills - before[2],
            "levels": self.level - before[3],
        }

    def _fight(self, t_left):
        """Бой без смены dps: событийный расчёт (убийство / смерть)."""
        guard = 0
        while t_left > 1e-9 and guard < 2_000_000:
            guard += 1
            dps = self.dps
            net = self.enemy_dps * self.mit * self.taken_mult - self.regen   # чистый урон по герою/сек
            t_kill = self.enemy_hp / dps if dps > 0 else float("inf")
            t_die = self.hero_hp / net if net > 1e-12 else float("inf")
            t = min(t_left, t_kill, t_die)
            self.enemy_hp -= dps * t
            self.hero_hp -= net * t
            if self.hero_hp > self.max_hp:
                self.hero_hp = self.max_hp
            t_left -= t
            if self.enemy_hp <= 1e-9:
                self._on_kill()
            elif self.hero_hp <= 1e-9:
                self._on_death()

    def _on_kill(self):
        self.gold += self.enemy_gold * self.gold_mult
        self.xp += self.enemy_xp * self.xp_mult
        self.total_kills += 1
        self.kills += 1
        self.hero_hp = min(self.max_hp, self.hero_hp + self.KILL_HEAL * self.max_hp)
        leveled = False
        while self.xp >= self.xp_to_next():
            self.xp -= self.xp_to_next()
            self.level += 1
            leveled = True
        if leveled:
            self._recalc()
            self.hero_hp = self.max_hp
            self._note("⭐ Уровень %d!" % self.level)
        if self.enemy_boss:
            self._note("👑 Босс побеждён! +%s золота" % afk_fmt(self.enemy_gold * self.gold_mult))
        self.kill_in_stage += 1
        if self.kill_in_stage >= self.STAGE_KILLS:
            self.kill_in_stage = 0
            if self.stage > self.cleared_max:
                self.cleared_max = self.stage     # этап пройден по-настоящему
            self.hero_hp = self.max_hp            # передышка между этапами
            if self.auto_push and self.can_win(self.stage + 1):
                self.stage += 1
                if self.stage > self.max_stage:
                    self.max_stage = self.stage
                if self.stage > self.best_stage:
                    self.best_stage = self.stage
                self._note("➡️ Этап %d" % self.stage)
        self._spawn()

    def _on_death(self):
        self.deaths += 1
        old = self.stage
        # Отступаем на ближайший этап, который герой реально осилит, — иначе
        # он падал бы раз за разом по одному этапу вниз.
        self.stage = max(1, self.stage - 1)
        while self.stage > 1 and not self.can_win(self.stage):
            self.stage -= 1
        self.kill_in_stage = 0
        self.hero_hp = self.max_hp
        self._note("☠️ Герой пал на этапе %d — отступление на %d" % (old, self.stage))
        self._spawn()

    # ── действия игрока ───────────────────────────────────────────────
    def manual_strike(self):
        """Клик по врагу: удар на STRIKE_SECS секунд обычного урона, раз в STRIKE_CD.
        Возвращает нанесённый урон (0 — если ещё не перезарядился)."""
        if self.strike_cd > 0:
            return 0.0
        self.strike_cd = self.STRIKE_CD
        dmg = self.dps_base * self.STRIKE_SECS
        self.enemy_hp -= dmg
        if self.enemy_hp <= 1e-9:
            self._on_kill()
        return dmg

    def use_rage(self):
        if self.rage_cd > 0 or self.rage_left > 0:
            return False
        self.rage_left = self.RAGE_DUR
        self.rage_cd = self.RAGE_CD
        self._note("🔥 Ярость: урон ×%g, но и ты получаешь ×%g урона (%d с)"
                   % (self.RAGE_DMG, self.RAGE_TAKEN, self.RAGE_DUR))
        return True

    def can_push(self):
        """Вручную идти дальше можно, только если текущий этап уже пройден — и не
        дальше, чем на один этап за самый дальний пройденный. Иначе кликами по
        «Следующему этапу» можно было бы накрутить рекорд (а с ним души и облики)."""
        return self.stage <= self.cleared_max

    def push_stage(self):
        """Идти на следующий этап, не дожидаясь, пока герой «осилит» — рискованно.
        Возвращает False, если нельзя (текущий этап ещё не пройден)."""
        if not self.can_push():
            return False
        self.stage += 1
        if self.stage > self.max_stage:
            self.max_stage = self.stage
        if self.stage > self.best_stage:
            self.best_stage = self.stage
        self.kill_in_stage = 0
        self.hero_hp = self.max_hp
        self._note("⏩ Вперёд, на этап %d!" % self.stage)
        self._spawn()
        return True

    # ── покупки ───────────────────────────────────────────────────────
    def _spec(self, key):
        for k, name, icon, base, growth, mx in self.UPGRADES:
            if k == key:
                return base, growth, mx
        raise KeyError(key)

    def cost_of(self, key, n=1):
        """Цена n следующих уровней улучшения key (сумма геометрической прогрессии)."""
        base, growth, _mx = self._spec(key)
        lvl = self.up[key]
        try:
            first = base * growth ** lvl
            return first * (growth ** n - 1) / (growth - 1)
        except OverflowError:
            return float("inf")

    def max_affordable(self, key):
        base, growth, mx = self._spec(key)
        lvl = self.up[key]
        cap = (mx - lvl) if mx is not None else 10 ** 6
        if cap <= 0:
            return 0
        try:
            first = base * growth ** lvl
        except OverflowError:
            return 0
        if self.gold < first:
            return 0
        n = int(math.log(1 + self.gold * (growth - 1) / first, growth))
        n = max(0, min(n, cap))
        while n > 0 and self.cost_of(key, n) > self.gold + 1e-9:
            n -= 1
        return n

    def buy(self, key, n=1):
        """Покупает n уровней (или меньше, если не хватает/упёрлись в максимум)."""
        _b, _g, mx = self._spec(key)
        if mx is not None:
            n = min(n, mx - self.up[key])
        if n <= 0:
            return 0
        n = min(n, self.max_affordable(key)) if self.cost_of(key, n) > self.gold else n
        if n <= 0:
            return 0
        self.gold -= self.cost_of(key, n)
        self.up[key] += n
        self._recalc()
        return n

    # ── магазин душ ───────────────────────────────────────────────────
    def soul_cost(self, key):
        for k, name, icon, base, growth in self.SOUL_UPGRADES:
            if k == key:
                try:
                    return int(math.ceil(base * growth ** self.soul_up[key]))
                except OverflowError:
                    return 10 ** 18
        raise KeyError(key)

    def buy_soul(self, key):
        cost = self.soul_cost(key)
        if self.souls < cost:
            return False
        self.souls -= cost
        self.soul_up[key] += 1
        self._recalc()
        self.hero_hp = min(self.hero_hp, self.max_hp)
        return True

    def soul_effect(self, key):
        """Текст текущего эффекта улучшения за души."""
        n = self.soul_up[key]
        return {
            "atk":   "Урон ×%.2f" % (1.10 ** n),
            "gold":  "Золото ×%.2f" % (1.10 ** n),
            "hp":    "Здоровье ×%.2f" % (1.10 ** n),
            "xp":    "Опыт ×%.2f" % (1.10 ** n),
            "spd":   "Скорость атаки ×%.2f" % (1.04 ** n),
            "start": "Стартовое золото: %s" % afk_fmt(self.start_gold()),
            "off":   "Офлайн до %d ч" % round(self.offline_cap() / 3600),
        }[key]

    def start_gold(self):
        n = self.soul_up["start"]
        return 0.0 if n <= 0 else 25.0 * 1.6 ** min(n - 1, 1500)

    # ── перерождение ──────────────────────────────────────────────────
    def prestige_gain(self):
        """Души за перерождение: растут с глубиной забега (с 15-го этапа — по 1,
        дальше множитель плавно растёт на 1 за каждые 40 этапов), чтобы глубокий
        забег окупался."""
        base = max(0, (self.max_stage - (self.PRESTIGE_MIN_STAGE - 5)) // 5)
        depth = 1.0 + max(0, self.max_stage - self.PRESTIGE_MIN_STAGE) / 40.0
        return int(base * depth)

    def can_prestige(self):
        return self.max_stage >= self.PRESTIGE_MIN_STAGE and self.prestige_gain() >= 1

    def prestige(self):
        gain = self.prestige_gain()
        if gain < 1:
            return 0
        self.souls += gain
        self.souls_total += gain
        self.prestiges += 1
        self.gold = self.start_gold(); self.xp = 0.0; self.level = 1
        self.stage = 1; self.max_stage = 1; self.cleared_max = 0; self.kill_in_stage = 0; self.kills = 0
        self.up = {k: 0 for k, *_ in self.UPGRADES}
        self.rage_left = 0.0; self.rage_cd = 0.0; self.strike_cd = 0.0
        self._recalc()
        self.hero_hp = self.max_hp
        self._note("✨ Перерождение! +%d душ" % gain)
        self._spawn()
        return gain

    # ── сохранение ────────────────────────────────────────────────────
    FIELDS = ("gold", "xp", "level", "stage", "max_stage", "best_stage", "kills",
              "total_kills", "deaths", "souls", "souls_total", "soul_up", "prestiges",
              "kill_in_stage", "auto_push", "up", "rage_cd", "cleared_max")

    def to_dict(self):
        d = {k: getattr(self, k) for k in self.FIELDS}
        d["up"] = dict(self.up)
        d["soul_up"] = dict(self.soul_up)
        d["hero_hp"] = self.hero_hp
        d["enemy_hp"] = self.enemy_hp
        return d

    def load_dict(self, d):
        for k in self.FIELDS:
            if k in d:
                setattr(self, k, d[k])
        for k, *_ in self.UPGRADES:
            self.up.setdefault(k, 0)
        for k, *_ in self.SOUL_UPGRADES:
            self.soul_up.setdefault(k, 0)
        # сохранения до появления «cleared_max»: считаем пройденным всё до текущего рекорда
        if "cleared_max" not in d:
            self.cleared_max = max(0, int(self.max_stage) - 1)
        # сохранения, сделанные до магазина душ: все полученные души = «всего»
        if "souls_total" not in d:
            self.souls_total = int(self.souls)
        self.level = max(1, int(self.level)); self.stage = max(1, int(self.stage))
        self.kill_in_stage = int(self.kill_in_stage) % self.STAGE_KILLS
        self.rage_left = 0.0
        self._recalc()
        self._spawn()
        self.hero_hp = min(float(d.get("hero_hp", self.max_hp)), self.max_hp)
        if self.hero_hp <= 0:
            self.hero_hp = self.max_hp
        eh = float(d.get("enemy_hp", self.enemy_max))
        self.enemy_hp = min(max(eh, 1e-6), self.enemy_max)
        # Сохранение могло быть сделано при другом балансе: если герой уже не
        # тянет свой этап — тихо отступаем на посильный, а не ведём его на смерть.
        if self.stage > 1 and not self.can_win(self.stage):
            while self.stage > 1 and not self.can_win(self.stage):
                self.stage -= 1
            self.kill_in_stage = 0
            self._spawn()
            self.hero_hp = self.max_hp


# ═════════════════════════════════════════════════════════════════════
#  АФК Герой — idle-RPG для перерыва. Герой сам сражается, прогресс идёт и
#  пока окно закрыто (при открытии считается, что случилось за отсутствие).
# ═════════════════════════════════════════════════════════════════════
AFK_SAVE_FILE = os.path.join(os.path.expanduser("~"), ".maos_afkrpg.json")

_AFK_QSS = """
QWidget{background:#0f1117;color:#e2e8f0;font-size:12px;}
QLabel{background:transparent;}
QFrame#afkCard{background:#161b27;border:1px solid #2d3748;border-radius:10px;}
QWidget#afkTb{background:#161b27;border-bottom:1px solid #2d3748;}
QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:6px;
            color:#cbd5e1;font-weight:600;padding:4px 10px;}
QPushButton:hover{background:#2d3748;color:#fff;}
QPushButton:disabled{color:#475569;background:#161b27;border-color:#1e2130;}
QPushButton:checked{background:#1e3a5f;border:1px solid #3b82f6;color:#fff;}
QPushButton#afkBuy{background:#065f46;border:1px solid #22c55e;color:#bbf7d0;}
QPushButton#afkBuy:hover{background:#047857;}
QPushButton#afkBuy:disabled{background:#161b27;border:1px solid #1e2130;color:#475569;}
QPushButton#afkRage{background:#7c2d12;border:1px solid #f97316;color:#fed7aa;}
QPushButton#afkRage:hover{background:#9a3412;}
QPushButton#afkRage:disabled{background:#161b27;border:1px solid #1e2130;color:#475569;}
QPushButton#afkPrestige{background:#4c1d95;border:1px solid #a78bfa;color:#ddd6fe;}
QPushButton#afkPrestige:hover{background:#5b21b6;}
QPushButton#afkPrestige:disabled{background:#161b27;border:1px solid #1e2130;color:#475569;}
QPushButton#afkTbBtn{background:transparent;border:none;color:#94a3b8;font-weight:600;padding:0 10px;}
QPushButton#afkTbBtn:hover{background:#1e2130;color:#fff;border-radius:5px;}
QPushButton#afkClose{background:transparent;border:none;color:#64748b;font-size:13px;padding:0;}
QPushButton#afkClose:hover{background:#ef4444;color:#fff;border-radius:5px;}
QProgressBar{background:#1e2130;border:1px solid #2d3748;border-radius:5px;
             color:#e2e8f0;font-size:10px;text-align:center;min-height:16px;max-height:16px;}
QProgressBar::chunk{background:#3b82f6;border-radius:4px;}
QProgressBar#afkHero::chunk{background:#22c55e;border-radius:4px;}
QProgressBar#afkEnemy::chunk{background:#ef4444;border-radius:4px;}
QProgressBar#afkXp::chunk{background:#a855f7;border-radius:4px;}
QProgressBar#afkKill::chunk{background:#f59e0b;border-radius:4px;}
QComboBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;padding:2px 8px;color:#e2e8f0;}
QComboBox QAbstractItemView{background:#1e2130;color:#e2e8f0;selection-background-color:#3b82f6;}
QCheckBox{color:#cbd5e1;background:transparent;}
"""


def _afk_dur(sec):
    sec = int(sec)
    if sec >= 3600:
        return "%d ч %d мин" % (sec // 3600, (sec % 3600) // 60)
    if sec >= 60:
        return "%d мин" % (sec // 60)
    return "%d с" % sec


# ── Нарисованные персонажи и фоны зон (чистый QPainter, без картинок) ──
from PyQt5.QtCore import QPointF
from PyQt5.QtGui import QBrush, QPolygonF, QLinearGradient, QRadialGradient
from PyQt5.QtWidgets import QGridLayout


def _afk_mix(c, f, to=(255, 255, 255)):
    c = RawQColor(c)
    if f <= 0.001:
        return c
    f = min(1.0, f)
    return RawQColor(int(c.red() + (to[0] - c.red()) * f), int(c.green() + (to[1] - c.green()) * f),
                  int(c.blue() + (to[2] - c.blue()) * f), c.alpha())


def _afk_shade(c, k):
    """k<1 — темнее, k>1 — светлее."""
    c = RawQColor(c)
    if k <= 1:
        return RawQColor(int(c.red() * k), int(c.green() * k), int(c.blue() * k), c.alpha())
    return _afk_mix(c, k - 1.0)


class _AfkD:
    """Маленький «рисовальщик»: фигуры с контуром; flash подмешивает белый (вспышка при ударе)."""
    def __init__(self, p, flash=0.0, outline="#0f172a"):
        self.p, self.f, self.o = p, flash, outline

    def col(self, c):
        return _afk_mix(c, self.f)

    def _style(self, fill, lw, outline):
        self.p.setBrush(QBrush(self.col(fill)) if fill is not None else Qt.NoBrush)
        self.p.setPen(QPen(self.col(self.o), lw, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                      if outline else Qt.NoPen)

    def ell(self, cx, cy, rx, ry, fill, outline=True, lw=2.0):
        self._style(fill, lw, outline)
        self.p.drawEllipse(QPointF(cx, cy), rx, ry)

    def rect(self, x, y, w, h, fill, r=3, outline=True, lw=2.0):
        self._style(fill, lw, outline)
        self.p.drawRoundedRect(QRectF(x, y, w, h), r, r)

    def poly(self, pts, fill, outline=True, lw=2.0):
        self._style(fill, lw, outline)
        self.p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts]))

    def line(self, x1, y1, x2, y2, color, lw=3.0):
        self.p.setPen(QPen(self.col(color), lw, Qt.SolidLine, Qt.RoundCap))
        self.p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    def arc_line(self, cx, cy, rx, ry, a0, a1, color, lw=2.0):
        """Дуга (углы в градусах, против часовой)."""
        self.p.setPen(QPen(self.col(color), lw, Qt.SolidLine, Qt.RoundCap))
        self.p.setBrush(Qt.NoBrush)
        self.p.drawArc(QRectF(cx - rx, cy - ry, rx * 2, ry * 2), int(a0 * 16), int((a1 - a0) * 16))


# ══════════════════════════ ВРАГИ ══════════════════════════════════════
# Рисуем лицом ВПРАВО, ступни в (0,0), рост ~100 единиц; зритель отзеркаливает.
# Параметр t — время в секундах (мелкая анимация).

def _afk_slime(d, t):
    sq = 1.0 + 0.05 * math.sin(t * 5)
    d.ell(0, -10, 38, 11, "#16a34a", True)
    d.ell(0, -26 * sq, 34, 26 * sq, "#4ade80", True)
    d.ell(-12, -38 * sq, 9, 5, "#d9f99d", False)
    for ex in (-10, 10):
        d.ell(ex, -26, 6, 7, "#ffffff", True, 1.6)
        d.ell(ex + 1.5, -25, 2.6, 3.2, "#0f172a", False)
    d.arc_line(0, -20, 8, 5, 200, 340, "#14532d", 2.2)
    d.ell(24, -44, 4, 4, "#86efac", True, 1.4)


def _afk_goblin(d, t):
    d.rect(-11, -16, 8, 16, "#3f6212", 3); d.rect(3, -16, 8, 16, "#3f6212", 3)
    d.rect(-15, -46, 30, 32, "#92400e", 6)
    d.rect(-15, -30, 30, 5, "#451a03", 2)
    d.line(16, -34, 32, -62, "#78350f", 5)
    d.ell(33, -66, 8, 11, "#57534e", True)
    d.poly([(-16, -60), (-40, -70), (-16, -50)], "#84cc16")
    d.poly([(16, -60), (40, -70), (16, -50)], "#84cc16")
    d.ell(0, -58, 18, 17, "#a3e635", True)
    for ex in (-7, 7):
        d.ell(ex, -60, 4.2, 5, "#fde047", True, 1.6)
        d.ell(ex + 1, -59, 1.8, 2.4, "#0f172a", False)
    d.ell(0, -54, 3, 2.4, "#65a30d", False)
    d.arc_line(0, -49, 7, 4, 200, 340, "#14532d", 2)
    d.poly([(-4, -49), (-2, -45), (0, -49)], "#ffffff", False)
    d.poly([(2, -49), (4, -45), (6, -49)], "#ffffff", False)


def _afk_skeleton(d, t):
    d.line(-7, -22, -9, -2, "#e2e8f0", 4); d.line(7, -22, 9, -2, "#e2e8f0", 4)
    d.rect(-13, -50, 26, 30, "#f1f5f9", 5, True, 1.8)
    for i in range(4):
        d.line(-10, -46 + i * 6.5, 10, -46 + i * 6.5, "#94a3b8", 2)
    d.line(0, -50, 0, -22, "#94a3b8", 2)
    d.line(13, -44, 30, -36, "#e2e8f0", 4)
    d.line(30, -36, 38, -68, "#94a3b8", 3.5)
    d.poly([(34, -64), (42, -64), (40, -92), (36, -92)], "#cbd5e1")
    d.line(30, -62, 46, -62, "#78350f", 4)
    d.ell(0, -64, 17, 16, "#f8fafc", True)
    d.rect(-10, -54, 20, 9, "#f1f5f9", 3)
    for ex in (-6.5, 6.5):
        d.ell(ex, -66, 4.8, 5.8, "#0f172a", False)
        d.ell(ex, -66, 1.6, 1.6, "#f43f5e", False)
    d.poly([(-1.5, -58), (1.5, -58), (0, -54)], "#0f172a", False)
    for tx in (-6, -2, 2, 6):
        d.line(tx, -53, tx, -46, "#94a3b8", 1.5)


def _afk_wolf(d, t):
    tail = math.sin(t * 6) * 4
    d.poly([(-30, -36), (-52, -52 + tail), (-46, -34), (-30, -26)], "#64748b")
    d.rect(-26, -20, 8, 20, "#64748b", 3); d.rect(-12, -20, 8, 20, "#475569", 3)
    d.rect(12, -20, 8, 20, "#64748b", 3); d.rect(24, -20, 8, 20, "#475569", 3)
    d.ell(0, -32, 33, 19, "#94a3b8", True)
    d.ell(2, -22, 22, 9, "#cbd5e1", False)
    d.poly([(22, -54), (26, -74), (34, -54)], "#64748b")
    d.ell(36, -46, 15, 13, "#94a3b8", True)
    d.poly([(40, -50), (62, -42), (40, -34)], "#cbd5e1")
    d.ell(61, -43, 3.2, 3, "#0f172a", False)
    d.ell(38, -50, 3, 3.6, "#fde047", True, 1.4)
    d.ell(38.8, -50, 1.2, 1.8, "#0f172a", False)
    d.poly([(46, -36), (48, -31), (50, -36)], "#ffffff", False)
    d.poly([(53, -37), (55, -32), (57, -37)], "#ffffff", False)


def _afk_orc(d, t):
    d.rect(-15, -18, 12, 18, "#3f6212", 3); d.rect(3, -18, 12, 18, "#3f6212", 3)
    d.rect(-22, -56, 44, 40, "#65a30d", 8)
    d.rect(-22, -50, 44, 22, "#78350f", 5)
    d.rect(-4, -50, 8, 22, "#a16207", 2)
    d.line(22, -44, 34, -30, "#4d7c0f", 9)
    d.line(32, -26, 42, -78, "#78350f", 5)
    d.poly([(40, -80), (62, -74), (52, -56), (40, -62)], "#94a3b8")
    d.ell(0, -68, 17, 16, "#84cc16", True)
    d.line(-12, -73, -2, -70, "#14532d", 3); d.line(12, -73, 2, -70, "#14532d", 3)
    for ex in (-6, 6):
        d.ell(ex, -68, 3, 3.4, "#fef08a", True, 1.4)
        d.ell(ex, -68, 1.2, 1.4, "#7f1d1d", False)
    d.rect(-9, -60, 18, 7, "#365314", 3)
    d.poly([(-8, -60), (-5, -70), (-3, -60)], "#fef9c3")
    d.poly([(3, -60), (5, -70), (8, -60)], "#fef9c3")


def _afk_troll(d, t):
    d.rect(-20, -22, 16, 22, "#78716c", 4); d.rect(4, -22, 16, 22, "#78716c", 4)
    d.ell(0, -40, 28, 26, "#a8a29e", True)
    d.rect(-24, -34, 48, 12, "#78350f", 4)
    d.ell(0, -44, 12, 8, "#d6d3d1", False)
    d.line(26, -50, 34, -28, "#78716c", 11)
    d.line(32, -24, 42, -86, "#78350f", 7)
    d.ell(43, -90, 12, 15, "#57534e", True)
    d.ell(-20, -56, 10, 12, "#78716c", True)
    d.ell(0, -74, 14, 13, "#a8a29e", True)
    d.ell(-14, -76, 5, 8, "#78716c", True); d.ell(14, -76, 5, 8, "#78716c", True)
    for ex in (-5, 5):
        d.ell(ex, -76, 2.8, 3.2, "#fde047", True, 1.2)
    d.poly([(-2, -72), (2, -72), (0, -66)], "#78716c", False)
    d.arc_line(0, -68, 7, 4, 200, 340, "#292524", 2)


def _afk_vampire(d, t):
    wave = math.sin(t * 3) * 3
    d.poly([(-20, -62), (-38 + wave, -4), (38 - wave, -4), (20, -62)], "#991b1b")
    d.rect(-10, -22, 8, 22, "#0f172a", 3); d.rect(2, -22, 8, 22, "#0f172a", 3)
    d.rect(-13, -56, 26, 38, "#1e1b4b", 5)
    d.poly([(-7, -56), (7, -56), (0, -34)], "#f8fafc", False)
    d.poly([(-16, -66), (-8, -56), (-18, -50)], "#7f1d1d")
    d.poly([(16, -66), (8, -56), (18, -50)], "#7f1d1d")
    d.line(13, -48, 28, -40, "#e2e8f0", 4)
    d.ell(32, -38, 5, 5, "#f8fafc", True, 1.6)
    d.ell(0, -68, 14, 16, "#f1f5f9", True)
    d.poly([(-14, -72), (-6, -86), (6, -86), (14, -72), (6, -76), (-6, -76)], "#111827")
    for ex in (-5, 5):
        d.ell(ex, -68, 2.8, 3.4, "#ef4444", True, 1.2)
    d.poly([(-4, -60), (-2, -54), (0, -60)], "#ffffff", False)
    d.poly([(1, -60), (3, -54), (5, -60)], "#ffffff", False)
    d.arc_line(0, -62, 6, 3, 200, 340, "#7f1d1d", 1.8)


def _afk_golem(d, t):
    d.rect(-20, -22, 17, 22, "#475569", 4); d.rect(3, -22, 17, 22, "#475569", 4)
    d.rect(-40, -66, 16, 38, "#64748b", 5); d.rect(24, -66, 16, 38, "#64748b", 5)
    d.rect(-24, -68, 48, 48, "#64748b", 7)
    d.line(-14, -66, -6, -50, "#334155", 2.5); d.line(-6, -50, -12, -38, "#334155", 2.5)
    d.line(10, -62, 16, -46, "#334155", 2.5)
    d.ell(-12, -30, 6, 3.5, "#4d7c0f", False); d.ell(14, -64, 5, 3, "#4d7c0f", False)
    d.rect(-13, -90, 26, 22, "#94a3b8", 5)
    glow = 0.6 + 0.4 * math.sin(t * 4)
    for ex in (-8, 3):
        d.rect(ex, -82, 6, 6, _afk_mix("#22d3ee", 0.0), 1, False)
        d.rect(ex - 1.5, -83.5, 9, 9, "#0891b2", 2, False)
        d.rect(ex, -82, 6, 6, _afk_mix("#67e8f9", glow * 0.5), 1, False)


def _afk_demon(d, t):
    flap = math.sin(t * 5) * 6
    d.poly([(-14, -56), (-52, -86 - flap), (-46, -50), (-30, -56), (-24, -34)], "#7f1d1d")
    d.poly([(14, -56), (52, -86 - flap), (46, -50), (30, -56), (24, -34)], "#7f1d1d")
    d.poly([(-6, -22), (-28, -8), (-34, -26 + flap)], "#991b1b", True, 1.6)
    d.rect(-11, -22, 9, 22, "#b91c1c", 3); d.rect(2, -22, 9, 22, "#b91c1c", 3)
    d.ell(0, -42, 19, 24, "#dc2626", True)
    d.ell(0, -36, 10, 14, "#ef4444", False)
    d.line(17, -44, 32, -36, "#b91c1c", 6)
    d.line(30, -30, 36, -88, "#44403c", 3.5)
    d.poly([(30, -92), (36, -100), (42, -92), (39, -86), (36, -88), (33, -86)], "#fbbf24")
    d.poly([(-12, -76), (-20, -98), (-4, -82)], "#fde68a")
    d.poly([(12, -76), (20, -98), (4, -82)], "#fde68a")
    d.ell(0, -68, 14, 14, "#ef4444", True)
    for ex in (-6, 6):
        d.poly([(ex - 4, -72), (ex + 4, -72), (ex + (3 if ex < 0 else -3), -65)], "#fde047", True, 1.4)
    d.poly([(-6, -61), (6, -61), (0, -55)], "#0f172a", False)
    d.poly([(-3, -61), (-1.5, -57), (0, -61)], "#ffffff", False)
    d.poly([(0, -61), (1.5, -57), (3, -61)], "#ffffff", False)


def _afk_dragon(d, t):
    flap = math.sin(t * 4) * 6
    tail = math.sin(t * 3) * 3
    d.poly([(-26, -36), (-60, -30 + tail), (-52, -46 + tail), (-62, -52 + tail), (-30, -50)], "#15803d")
    d.poly([(-6, -54), (-34, -96 - flap), (-18, -70), (-8, -86 - flap), (6, -58)], "#166534")
    d.poly([(-6, -54), (-34, -96 - flap), (-26, -66)], "#4ade80", False)
    d.rect(-12, -22, 10, 22, "#15803d", 3); d.rect(8, -22, 10, 22, "#15803d", 3)
    d.ell(-2, -36, 28, 22, "#16a34a", True)
    d.ell(2, -28, 20, 13, "#bbf7d0", False)
    d.poly([(18, -44), (30, -70), (38, -66), (28, -42)], "#16a34a")
    d.ell(36, -70, 14, 10, "#16a34a", True)
    d.poly([(42, -74), (60, -68), (44, -62)], "#22c55e")
    d.ell(38, -73, 2.8, 3.2, "#fde047", True, 1.2)
    d.poly([(32, -80), (28, -92), (38, -80)], "#fef3c7")
    d.poly([(40, -80), (40, -92), (46, -78)], "#fef3c7")
    fl = (math.sin(t * 9) + 1) * 0.5
    d.ell(70 + fl * 4, -66, 9 + fl * 3, 5, "#f97316", False)
    d.ell(72 + fl * 3, -66, 5, 2.8, "#fde047", False)


AFK_ENEMY_DRAWERS = [_afk_slime, _afk_goblin, _afk_skeleton, _afk_wolf, _afk_orc, _afk_troll, _afk_vampire, _afk_golem, _afk_demon, _afk_dragon]
AFK_ENEMY_SCALE = [1.0, 1.0, 1.0, 0.95, 1.05, 1.1, 1.0, 1.1, 1.05, 1.15]


def afk_draw_enemy(p, kind, t=0.0, flash=0.0, boss=False):
    d = _AfkD(p, flash)
    AFK_ENEMY_DRAWERS[kind % len(AFK_ENEMY_DRAWERS)](d, t)
    if boss:
        # корона над врагом
        p.save()
        cx, cy = 0, -108
        d.poly([(cx - 14, cy), (cx - 16, cy - 16), (cx - 7, cy - 8), (cx, cy - 18),
                (cx + 7, cy - 8), (cx + 16, cy - 16), (cx + 14, cy)], "#facc15")
        d.ell(cx, cy - 4, 2.4, 2.4, "#ef4444", False)
        p.restore()


# ══════════════════════════ ГЕРОЙ ══════════════════════════════════════
AFK_SKINS = {
    "knight":  dict(name="Рыцарь",    head="helmet", weapon="sword",  cape=True,  c1="#64748b", c2="#dc2626", unlock=None),
    "mage":    dict(name="Маг",       head="hat",    weapon="staff",  cape=False, c1="#7c3aed", c2="#fbbf24", unlock=("stage", 10)),
    "rogue":   dict(name="Плут",      head="hood",   weapon="dagger", cape=True,  c1="#374151", c2="#16a34a", unlock=("kills", 1000)),
    "paladin": dict(name="Паладин",   head="plume",  weapon="hammer", cape=True,  c1="#e5e7eb", c2="#f59e0b", unlock=("prestige", 1)),
    "necro":   dict(name="Некромант", head="hood",   weapon="staff",  cape=True,  c1="#1f2937", c2="#22c55e", unlock=("stage", 40)),
    "king":    dict(name="Король",    head="crown",  weapon="sword",  cape=True,  c1="#b91c1c", c2="#facc15", unlock=("stage", 60)),
    "owl":     dict(name="Сова",      head="hood",   weapon="staff",  cape=False, c1="#1e3a8a", c2="#fde047", unlock=("achv", "night_owl")),
    "invoker": dict(name="Инвокер",   head="hat",    weapon="staff",  cape=True,  c1="#0e7490", c2="#c084fc", unlock=("achv", "invoker")),
    "marble":  dict(name="Мрамор",    head="helmet", weapon="sword",  cape=False, c1="#e2e8f0", c2="#94a3b8", unlock=("achv", "afk_stylist")),
    "cube":    dict(name="Кубик",     head="plume",  weapon="hammer", cape=True,  c1="#2563eb", c2="#f97316", unlock=("achv", "rubik")),
}
AFK_SKIN_ORDER = ["knight", "mage", "rogue", "paladin", "necro", "king", "owl", "invoker", "marble", "cube"]
AFK_TONES = ["#fde7c9", "#f1c27d", "#c68642", "#8d5524", "#5c3a21"]
AFK_PALETTE = ["#ef4444", "#f97316", "#f59e0b", "#eab308", "#22c55e", "#14b8a6", "#06b6d4",
               "#3b82f6", "#8b5cf6", "#ec4899", "#e2e8f0", "#64748b", "#1f2937"]


def afk_hero_colors(look):
    sk = AFK_SKINS.get(look.get("skin", "knight"), AFK_SKINS["knight"])
    return (look.get("c1") or sk["c1"], look.get("c2") or sk["c2"], look.get("tone") or AFK_TONES[1], sk)


def _afk_weapon(d, kind, c1, c2, glow):
    """Оружие нарисовано в руке: рукоять в (0,0), «вверх» — в сторону отрицательных y."""
    if kind == "sword":
        d.rect(-2.5, -4, 5, 14, "#78350f", 2)
        d.rect(-9, -6, 18, 4, "#facc15", 2)
        d.poly([(-3.5, -6), (3.5, -6), (2.5, -42), (0, -48), (-2.5, -42)], "#e2e8f0")
        d.line(0, -8, 0, -40, "#ffffff", 1.4)
    elif kind == "staff":
        d.line(0, 14, 0, -40, "#78350f", 4.5)
        d.ell(0, -48, 8, 8, _afk_shade(c2, 1.0), True)
        d.ell(-2, -50, 2.8, 2.8, "#ffffff", False)
        if glow > 0:
            d.p.setBrush(QBrush(RawQColor(255, 255, 255, int(70 * glow)))); d.p.setPen(Qt.NoPen)
            d.p.drawEllipse(QPointF(0, -48), 8 + 5 * glow, 8 + 5 * glow)
    elif kind == "dagger":
        d.rect(-2, -3, 4, 10, "#78350f", 2)
        d.rect(-6, -5, 12, 3.5, "#9ca3af", 1.5)
        d.poly([(-3, -5), (3, -5), (0, -26)], "#e5e7eb")
    elif kind == "hammer":
        d.line(0, 14, 0, -30, "#78350f", 4.5)
        d.rect(-13, -44, 26, 17, _afk_shade(c1, 0.9), 3)
        d.rect(-13, -44, 26, 5, _afk_mix(c2, 0.0), 2, False)


def afk_draw_hero(p, look, t=0.0, swing=0.0, flash=0.0, glow=0.0):
    """swing 0..1 — фаза замаха; glow — свечение оружия/ярости."""
    c1, c2, tone, sk = afk_hero_colors(look)
    d = _AfkD(p, flash)
    walk = math.sin(t * 6) * 1.2
    if sk["cape"]:
        wave = math.sin(t * 3) * 3
        d.poly([(-12, -60), (-34 - wave, -26), (-30, -8), (-10, -20)], c2)
    d.rect(-9, -20, 8, 20, _afk_shade(c1, 0.55), 3)
    d.rect(1, -20 + walk * 0.2, 8, 20, _afk_shade(c1, 0.55), 3)
    d.rect(-15, -60, 30, 42, c1, 7)
    d.rect(-15, -34, 30, 5, c2, 2)
    d.ell(0, -45, 5, 5, _afk_shade(c2, 1.3), True, 1.4)
    # голова
    d.ell(0, -74, 15, 15, tone, True)
    head = sk["head"]
    if head == "helmet":
        d.p.setBrush(QBrush(d.col("#94a3b8"))); d.p.setPen(QPen(d.col(d.o), 2))
        path = QPainterPath(); path.moveTo(-16, -72); path.arcTo(QRectF(-16, -92, 32, 32), 180, -180)
        path.lineTo(16, -66); path.lineTo(-16, -66); path.closeSubpath(); d.p.drawPath(path)
        d.rect(-1.5, -90, 3, 14, c2, 1, False)
        d.rect(-16, -74, 32, 4, "#cbd5e1", 1.5)
        d.rect(2, -73, 12, 3, "#0f172a", 1, False)
    elif head == "plume":
        d.p.setBrush(QBrush(d.col(_afk_shade(c1, 1.0)))); d.p.setPen(QPen(d.col(d.o), 2))
        path = QPainterPath(); path.moveTo(-16, -72); path.arcTo(QRectF(-16, -92, 32, 32), 180, -180)
        path.lineTo(16, -66); path.lineTo(-16, -66); path.closeSubpath(); d.p.drawPath(path)
        d.poly([(-3, -92), (3, -92), (12, -104), (-6, -106)], c2)
        d.rect(2, -73, 12, 3, "#0f172a", 1, False)
    elif head == "hat":
        d.ell(0, -84, 22, 5, _afk_shade(c1, 0.9), True)
        d.poly([(-13, -86), (13, -86), (4, -122), (-2, -124)], c1)
        d.rect(-13, -90, 26, 5, c2, 1.5)
    elif head == "hood":
        d.poly([(-18, -66), (-17, -88), (0, -96), (17, -88), (18, -66), (8, -62), (8, -78), (-8, -78), (-8, -62)], c1)
    elif head == "crown":
        d.poly([(-14, -86), (-16, -104), (-7, -95), (0, -106), (7, -95), (16, -104), (14, -86)], "#facc15")
        d.ell(0, -92, 2.4, 2.4, "#ef4444", False)
    if head not in ("helmet", "plume", "hood"):
        d.p.setBrush(QBrush(d.col("#3f2a14"))); d.p.setPen(Qt.NoPen)
        d.p.drawChord(QRectF(-15, -89, 30, 22), 0, 180 * 16)
    # лицо (смотрит вправо)
    for ex in (3, 10):
        d.ell(ex, -73, 2.0, 2.6, "#0f172a", False)
    d.arc_line(8, -67, 4, 3, 220, 320, "#7f1d1d", 1.6)
    # рука и оружие: вращаются вокруг плеча
    ang = -40 + 110 * swing
    d.p.save()
    d.p.translate(12, -52)
    d.p.rotate(ang)
    d.line(0, 0, 18, 0, _afk_shade(tone, 0.95), 6)
    d.p.translate(18, 0)
    d.p.rotate(70)
    _afk_weapon(d, sk["weapon"], c1, c2, glow)
    d.p.restore()
    d.ell(12, -52, 6, 6, c1, True, 1.6)


# ══════════════════════════ ФОНЫ ЗОН ═══════════════════════════════════
AFK_ZONES = ["Зелёные луга", "Тёмный лес", "Подземные пещеры", "Жаркая пустыня",
             "Ледяные пики", "Вулкан", "Проклятый замок", "Звёздная бездна"]


def afk_zone_of(stage):
    return ((stage - 1) // 10) % len(AFK_ZONES)


def _afk_vgrad(p, w, h, stops, y0=0.0, y1=None):
    g = QLinearGradient(0, y0, 0, h if y1 is None else y1)
    for pos, c in stops:
        g.setColorAt(pos, RawQColor(c))
    p.fillRect(QRectF(0, 0, w, h), QBrush(g))


def afk_glow(p, x, y, r, color, alpha=120):
    g = QRadialGradient(x, y, r)
    c = RawQColor(color); c.setAlpha(alpha); g.setColorAt(0, c)
    c2 = RawQColor(color); c2.setAlpha(0); g.setColorAt(1, c2)
    p.setBrush(QBrush(g)); p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(x, y), r, r)


def _afk_hills(p, w, base, amp, color, seed, step=40):
    rnd = random.Random(seed)
    path = QPainterPath(); path.moveTo(0, base + 200)
    x = 0.0
    phase = rnd.random() * 6
    while x <= w + step:
        path.lineTo(x, base - amp * (0.5 + 0.5 * math.sin(x / (w / 3.0) + phase)) - rnd.random() * amp * 0.25)
        x += step
    path.lineTo(w + step, base + 200); path.closeSubpath()
    p.setBrush(QBrush(RawQColor(color))); p.setPen(Qt.NoPen); p.drawPath(path)


def afk_draw_zone(p, w, h, zone):
    rnd = random.Random(zone * 977 + 13)
    gy = h * 0.80
    p.setRenderHint(QPainter.Antialiasing, True)
    if zone == 0:     # луга
        _afk_vgrad(p, w, h, [(0, "#38bdf8"), (0.7, "#bae6fd"), (1, "#f0f9ff")])
        afk_glow(p, w * 0.82, h * 0.2, 70, "#fde047", 150)
        p.setBrush(QBrush(RawQColor("#fef08a"))); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(w * 0.82, h * 0.2), 22, 22)
        for _ in range(4):
            cx, cy = rnd.random() * w, h * (0.12 + rnd.random() * 0.25)
            for dx, dy, r in ((0, 0, 16), (16, 4, 13), (-16, 5, 12), (6, -6, 12)):
                p.setBrush(QBrush(RawQColor(255, 255, 255, 210))); p.drawEllipse(QPointF(cx + dx, cy + dy), r, r * 0.65)
        _afk_hills(p, w, gy - 14, 38, "#86efac", 1); _afk_hills(p, w, gy - 4, 26, "#4ade80", 2)
        p.fillRect(QRectF(0, gy, w, h - gy), RawQColor("#65a30d"))
        p.fillRect(QRectF(0, gy, w, 4), RawQColor("#4d7c0f"))
        for _ in range(26):
            x, y = rnd.random() * w, gy + 8 + rnd.random() * (h - gy - 10)
            p.setBrush(QBrush(RawQColor(rnd.choice(["#fef08a", "#fbcfe8", "#ffffff", "#fca5a5"])))); p.drawEllipse(QPointF(x, y), 2, 2)
    elif zone == 1:   # лес
        _afk_vgrad(p, w, h, [(0, "#022c22"), (0.6, "#14532d"), (1, "#166534")])
        afk_glow(p, w * 0.5, h * 0.3, w * 0.4, "#86efac", 40)
        for layer, (col, sz) in enumerate((("#052e16", 1.0), ("#064e3b", 1.25))):
            for i in range(9):
                x = (i + rnd.random() * 0.6) * w / 8.0
                th = (70 + rnd.random() * 60) * sz
                p.setBrush(QBrush(RawQColor(col))); p.setPen(Qt.NoPen)
                for k in range(3):
                    p.drawPolygon(QPolygonF([QPointF(x - 24 + k * 3, gy - k * th * 0.22), QPointF(x, gy - th * 0.45 - k * th * 0.22 - 18),
                                             QPointF(x + 24 - k * 3, gy - k * th * 0.22)]))
                p.fillRect(QRectF(x - 3, gy - 6, 6, 14), RawQColor("#422006"))
        p.fillRect(QRectF(0, gy, w, h - gy), RawQColor("#14532d"))
        p.fillRect(QRectF(0, gy, w, 4), RawQColor("#052e16"))
        for _ in range(18):
            p.setBrush(QBrush(RawQColor(250, 240, 140, 200))); p.drawEllipse(QPointF(rnd.random() * w, gy - rnd.random() * h * 0.6), 1.8, 1.8)
    elif zone == 2:   # пещеры
        _afk_vgrad(p, w, h, [(0, "#0c0a09"), (0.7, "#292524"), (1, "#44403c")])
        p.setPen(Qt.NoPen)
        for i in range(10):
            x = (i + rnd.random() * 0.5) * w / 9.0
            ln = 28 + rnd.random() * 60
            p.setBrush(QBrush(RawQColor("#44403c")))
            p.drawPolygon(QPolygonF([QPointF(x - 12, 0), QPointF(x + 12, 0), QPointF(x + rnd.random() * 6 - 3, ln)]))
        p.fillRect(QRectF(0, gy, w, h - gy), RawQColor("#292524"))
        p.fillRect(QRectF(0, gy, w, 4), RawQColor("#1c1917"))
        for i in range(7):
            x = rnd.random() * w; col = rnd.choice(["#38bdf8", "#c084fc", "#34d399"])
            afk_glow(p, x, gy - 10, 34, col, 90)
            for k in range(3):
                p.setBrush(QBrush(RawQColor(col)))
                p.drawPolygon(QPolygonF([QPointF(x - 8 + k * 7, gy), QPointF(x - 5 + k * 7, gy - 16 - k * 6 + (k % 2) * 8), QPointF(x - 1 + k * 7, gy)]))
    elif zone == 3:   # пустыня
        _afk_vgrad(p, w, h, [(0, "#fb923c"), (0.55, "#fdba74"), (1, "#fef3c7")])
        afk_glow(p, w * 0.78, h * 0.28, 90, "#fef08a", 160)
        p.setBrush(QBrush(RawQColor("#fffbeb"))); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(w * 0.78, h * 0.28), 28, 28)
        _afk_hills(p, w, gy - 10, 30, "#fcd34d", 5, 60); _afk_hills(p, w, gy, 22, "#f59e0b", 6, 50)
        p.fillRect(QRectF(0, gy, w, h - gy), RawQColor("#d97706"))
        p.fillRect(QRectF(0, gy, w, 4), RawQColor("#b45309"))
        for cx in (w * 0.1, w * 0.9):
            p.setBrush(QBrush(RawQColor("#15803d")))
            p.drawRoundedRect(QRectF(cx - 5, gy - 46, 10, 48), 5, 5)
            p.drawRoundedRect(QRectF(cx - 18, gy - 34, 8, 20), 4, 4); p.drawRoundedRect(QRectF(cx - 18, gy - 22, 14, 7), 3, 3)
            p.drawRoundedRect(QRectF(cx + 10, gy - 38, 8, 22), 4, 4); p.drawRoundedRect(QRectF(cx + 4, gy - 24, 14, 7), 3, 3)
    elif zone == 4:   # лёд
        _afk_vgrad(p, w, h, [(0, "#7dd3fc"), (0.6, "#e0f2fe"), (1, "#f8fafc")])
        p.setPen(Qt.NoPen)
        for i, (col, hh) in enumerate((("#bae6fd", 0.55), ("#e0f2fe", 0.4))):
            for j in range(5):
                x = (j + 0.2 + i * 0.35) * w / 4.0
                top = gy - h * hh * (0.7 + rnd.random() * 0.5)
                p.setBrush(QBrush(RawQColor(col)))
                p.drawPolygon(QPolygonF([QPointF(x - 60, gy), QPointF(x, top), QPointF(x + 60, gy)]))
                p.setBrush(QBrush(RawQColor("#ffffff")))
                p.drawPolygon(QPolygonF([QPointF(x - 16, top + 22), QPointF(x, top), QPointF(x + 16, top + 22), QPointF(x + 5, top + 17), QPointF(x - 5, top + 19)]))
        p.fillRect(QRectF(0, gy, w, h - gy), RawQColor("#e0f2fe"))
        p.fillRect(QRectF(0, gy, w, 4), RawQColor("#93c5fd"))
        for _ in range(40):
            p.setBrush(QBrush(RawQColor(255, 255, 255, 220))); p.drawEllipse(QPointF(rnd.random() * w, rnd.random() * h), 1.8, 1.8)
    elif zone == 5:   # вулкан
        _afk_vgrad(p, w, h, [(0, "#1c0a0a"), (0.55, "#7f1d1d"), (0.85, "#ea580c"), (1, "#fb923c")])
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(RawQColor("#27272a")))
        p.drawPolygon(QPolygonF([QPointF(w * 0.15, gy), QPointF(w * 0.42, h * 0.22), QPointF(w * 0.48, h * 0.22), QPointF(w * 0.75, gy)]))
        afk_glow(p, w * 0.45, h * 0.2, 60, "#fb923c", 190)
        p.setBrush(QBrush(RawQColor("#fdba74"))); p.drawEllipse(QPointF(w * 0.45, h * 0.22), 14, 5)
        p.fillRect(QRectF(0, gy, w, h - gy), RawQColor("#1c1917"))
        p.fillRect(QRectF(0, gy, w, 4), RawQColor("#ea580c"))
        p.setPen(QPen(RawQColor("#f97316"), 2))
        for _ in range(7):
            x = rnd.random() * w; y = gy + 6 + rnd.random() * (h - gy - 12)
            p.drawLine(QPointF(x, y), QPointF(x + 18 + rnd.random() * 18, y + rnd.random() * 6 - 3))
        p.setPen(Qt.NoPen)
        for _ in range(26):
            p.setBrush(QBrush(RawQColor(251, 146, 60, 200))); p.drawEllipse(QPointF(rnd.random() * w, rnd.random() * gy), 1.6, 1.6)
    elif zone == 6:   # замок
        _afk_vgrad(p, w, h, [(0, "#0f0a2e"), (0.7, "#3b0764"), (1, "#581c87")])
        afk_glow(p, w * 0.2, h * 0.24, 70, "#e9d5ff", 120)
        p.setBrush(QBrush(RawQColor("#f5f3ff"))); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(w * 0.2, h * 0.24), 24, 24)
        p.setBrush(QBrush(RawQColor("#c4b5fd"))); p.drawEllipse(QPointF(w * 0.2 - 8, h * 0.24 - 5), 5, 5)
        cx = w * 0.62
        p.setBrush(QBrush(RawQColor("#1e1b4b")))
        p.drawRect(QRectF(cx - 60, gy - 70, 120, 72))
        for tx, hh in ((-60, 110), (-12, 96), (36, 118)):
            p.drawRect(QRectF(cx + tx, gy - hh, 26, hh + 2))
            p.drawPolygon(QPolygonF([QPointF(cx + tx - 4, gy - hh), QPointF(cx + tx + 13, gy - hh - 26), QPointF(cx + tx + 30, gy - hh)]))
        p.setBrush(QBrush(RawQColor(250, 204, 21, 230)))
        for wx, wy in ((-52, 80), (-4, 70), (44, 92), (4, 40), (-30, 46)):
            p.drawRect(QRectF(cx + wx, gy - wy, 5, 8))
        p.fillRect(QRectF(0, gy, w, h - gy), RawQColor("#1e1b4b"))
        p.fillRect(QRectF(0, gy, w, 4), RawQColor("#3b0764"))
        p.setBrush(QBrush(RawQColor("#0f0a2e")))
        for _ in range(5):
            bx, by = rnd.random() * w, h * (0.1 + rnd.random() * 0.3)
            p.drawPolygon(QPolygonF([QPointF(bx - 8, by), QPointF(bx - 3, by - 5), QPointF(bx, by), QPointF(bx + 3, by - 5), QPointF(bx + 8, by), QPointF(bx, by + 4)]))
    else:             # бездна
        _afk_vgrad(p, w, h, [(0, "#020617"), (0.65, "#1e1b4b"), (1, "#4c1d95")])
        for _ in range(70):
            a = 120 + rnd.randint(0, 135)
            p.setBrush(QBrush(RawQColor(255, 255, 255, a))); p.setPen(Qt.NoPen)
            p.drawEllipse(QPointF(rnd.random() * w, rnd.random() * gy), rnd.random() * 1.4 + 0.6, rnd.random() * 1.4 + 0.6)
        afk_glow(p, w * 0.76, h * 0.3, 80, "#a78bfa", 130)
        p.setBrush(QBrush(RawQColor("#6d28d9"))); p.setPen(Qt.NoPen); p.drawEllipse(QPointF(w * 0.76, h * 0.3), 30, 30)
        p.setBrush(QBrush(RawQColor("#8b5cf6"))); p.drawEllipse(QPointF(w * 0.76 - 9, h * 0.3 - 8), 12, 8)
        p.setPen(QPen(RawQColor(196, 181, 253, 180), 3)); p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(w * 0.76, h * 0.3), 52, 12)
        p.fillRect(QRectF(0, gy, w, h - gy), RawQColor("#0f172a"))
        afk_glow(p, w * 0.5, gy, w * 0.5, "#22d3ee", 50)
        p.fillRect(QRectF(0, gy, w, 3), RawQColor("#22d3ee"))
    # лёгкая виньетка снизу — чтобы персонажи «стояли» на земле
    g = QLinearGradient(0, gy, 0, h)
    g.setColorAt(0, RawQColor(0, 0, 0, 0)); g.setColorAt(1, RawQColor(0, 0, 0, 70))
    p.fillRect(QRectF(0, gy, w, h - gy), QBrush(g))


class AfkBattleView(QWidget):
    """Сцена боя: фон зоны, нарисованные герой и враг, цифры урона, вспышки,
    тряска, гибель врагов. Анимации чисто косметические — на игру не влияют:
    удары рисуются по скорости/шансам героя, а смерть врага — по счётчику убийств."""
    H = 190

    def __init__(self, win):
        super().__init__()
        self._win = win
        self.setFixedHeight(self.H)
        self.setMinimumWidth(300)
        self._t = 0.0
        self._last = time.time()
        self._bg = {}
        self._nums = []
        self._dying = []
        self._shake = 0.0
        self._hflash = 0.0
        self._eflash = 0.0
        self._lunge = 0.0
        self._elunge = 0.0
        self._spawn = 1.0
        self._hero_acc = 0.5
        self._enemy_acc = 0.0
        self._banner = None
        self._snap = None
        self.resync()
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._step)

    # ── управление ───────────────────────────────────────────────────
    def start(self):
        if not self._timer.isActive():
            self._last = time.time()
            self._timer.start()

    def stop(self):
        self._timer.stop()

    def resync(self):
        """Запомнить текущее состояние игры (после загрузки / расчёта отсутствия),
        чтобы не изображать «пропущенные» убийства и уровни."""
        g = self._win.game
        self._last_kills = g.total_kills
        self._last_gold = g.gold
        self._last_level = g.level
        self._last_deaths = g.deaths
        self._last_zone = afk_zone_of(g.stage)
        self._last_rage = g.rage_left > 0
        self._snap = (g.enemy_kind(g.stage), g.enemy_boss)

    def strike_fx(self, dmg):
        w, h = self.width(), self.height()
        self._lunge = 1.0
        self._eflash = 1.0
        self._shake = max(self._shake, 5.0)
        self._pop(w * 0.73, h * 0.86 - 100, afk_fmt(dmg) + "!!", "#fb923c", 26)

    def _pop(self, x, y, text, color, size):
        import random as _r
        self._nums.append({"x": x, "y": y, "t": text, "c": color, "s": size,
                           "age": 0.0, "life": 0.95, "dx": _r.uniform(-14, 14)})
        if len(self._nums) > 40:
            del self._nums[:len(self._nums) - 40]

    # ── кадр анимации ────────────────────────────────────────────────
    def _step(self):
        import random as _r
        now = time.time()
        dt = min(now - self._last, 0.1)
        self._last = now
        self._t += dt
        g = self._win.game
        w, h = self.width(), self.height()
        hx, ex, gy = w * 0.27, w * 0.73, h * 0.86

        self._shake = max(0.0, self._shake - dt * 28)
        self._hflash = max(0.0, self._hflash - dt * 5)
        self._eflash = max(0.0, self._eflash - dt * 5)
        self._lunge = max(0.0, self._lunge - dt * 4.0)
        self._elunge = max(0.0, self._elunge - dt * 4.0)
        self._spawn = min(1.0, self._spawn + dt * 3.0)

        # — события игры —
        dk = g.total_kills - self._last_kills
        if 0 < dk <= 2 and self._snap is not None:
            self._dying.append({"kind": self._snap[0], "boss": self._snap[1], "age": 0.0})
            gain = g.gold - self._last_gold
            if gain > 0:
                self._pop(ex, gy - 86, "+" + afk_fmt(gain), "#fbbf24", 17)
            self._pop(hx + 12, gy - 96, "+" + afk_fmt(g.KILL_HEAL * g.max_hp), "#4ade80", 13)
            self._spawn = 0.0
        self._last_kills = g.total_kills
        self._last_gold = g.gold
        if 0 < g.level - self._last_level <= 3:
            self._pop(hx, gy - 106, "УРОВЕНЬ %d!" % g.level, "#fde047", 20)
            self._hflash = 0.8
        self._last_level = g.level
        if g.deaths > self._last_deaths:
            self._pop(hx, gy - 104, "ПАЛ!", "#ef4444", 24)
            self._hflash = 1.0
            self._shake = 6.0
        self._last_deaths = g.deaths
        rage = g.rage_left > 0
        if rage and not self._last_rage:
            self._pop(hx, gy - 106, "ЯРОСТЬ!", "#f97316", 22)
        self._last_rage = rage
        zone = afk_zone_of(g.stage)
        if zone != self._last_zone:
            self._banner = [AFK_ZONES[zone], 0.0]
        self._last_zone = zone

        # — косметические удары —
        self._hero_acc += dt * g.spd
        if self._hero_acc >= 1.0:
            self._hero_acc = 0.0 if self._hero_acc >= 2.0 else self._hero_acc - 1.0
            crit = _r.random() < g.crit
            dmg = g.atk * _r.uniform(0.85, 1.15) * (g.crit_mult if crit else 1.0)
            if g.rage_left > 0:
                dmg *= g.RAGE_DMG
            self._lunge = 1.0
            self._eflash = 1.0
            self._shake = max(self._shake, 4.0 if crit else 1.6)
            self._pop(ex, gy - 96, afk_fmt(dmg) + ("!" if crit else ""),
                      "#fde047" if crit else "#ffffff", 20 if crit else 15)
        self._enemy_acc += dt / 1.2
        if self._enemy_acc >= 1.0:
            self._enemy_acc -= 1.0
            dmg = g.enemy_dps * 1.2 * g.mit * g.taken_mult
            self._elunge = 1.0
            self._hflash = max(self._hflash, 0.7)
            self._shake = max(self._shake, 1.4)
            self._pop(hx - 8, gy - 92, "-" + afk_fmt(dmg), "#f87171", 15)

        for n in self._nums:
            n["age"] += dt
        self._nums = [n for n in self._nums if n["age"] < n["life"]]
        for d in self._dying:
            d["age"] += dt
        self._dying = [d for d in self._dying if d["age"] < 0.6]
        if self._banner:
            self._banner[1] += dt
            if self._banner[1] > 3.0:
                self._banner = None
        self._snap = (g.enemy_kind(g.stage), g.enemy_boss)
        self.update()

    # ── отрисовка ────────────────────────────────────────────────────
    def _background(self, zone, w, h):
        key = (zone, w, h)
        pm = self._bg.get(key)
        if pm is None:
            if len(self._bg) > 8:
                self._bg.clear()
            pm = QPixmap(w, h)
            pm.fill(Qt.transparent)
            bp = QPainter(pm)
            afk_draw_zone(bp, w, h, zone)
            bp.end()
            self._bg[key] = pm
        return pm

    def paintEvent(self, e):
        import random as _r
        g = self._win.game
        look = self._win.look
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, w, h, 10, 10)
        p.setClipPath(clip)
        p.drawPixmap(0, 0, self._background(afk_zone_of(g.stage), w, h))

        if self._shake > 0.05:
            p.translate(_r.uniform(-1, 1) * self._shake, _r.uniform(-1, 1) * self._shake * 0.6)
        hx, ex, gy = w * 0.27, w * 0.73, h * 0.86
        k = h / 190.0
        t = self._t

        # тени и ауры
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(0, 0, 0, 85))
        p.drawEllipse(QPointF(hx, gy + 2), 30 * k, 6 * k)
        p.drawEllipse(QPointF(ex, gy + 2), 36 * k, 7 * k)
        if g.rage_left > 0:
            afk_glow(p, hx, gy - 50 * k, 78 * k, "#ef4444", int(110 + 45 * math.sin(t * 9)))
        if g.enemy_boss:
            afk_glow(p, ex, gy - 58 * k, 92 * k, "#b91c1c", int(105 + 35 * math.sin(t * 4)))

        # герой
        phase = 1.0 - self._lunge
        swing = 0.15 + (0.85 * math.sin(min(1.0, phase) * math.pi) if self._lunge > 0 else 0.0)
        lunge_x = 16 * k * math.sin(phase * math.pi) if self._lunge > 0 else 0.0
        s_h = min(1.05 * k, (gy - 8) / 126.0)
        p.save()
        p.translate(hx + lunge_x, gy + math.sin(t * 3) * 1.5)
        p.scale(s_h, s_h)
        afk_draw_hero(p, look, t, swing=swing, flash=self._hflash, glow=0.8 if g.rage_left > 0 else 0.0)
        p.restore()

        # умирающие враги
        kind = g.enemy_kind(g.stage)
        for d in self._dying:
            a = d["age"] / 0.6
            s_e = min(AFK_ENEMY_SCALE[d["kind"] % 10] * (1.15 if d["boss"] else 1.0) * k,
                      ((gy - 30) if d["boss"] else (gy - 8)) / 122.0)
            p.save()
            p.setOpacity(max(0.0, 1.0 - a))
            p.translate(ex + 18 * a, gy + 14 * a)
            p.rotate(28 * a)
            p.scale(-s_e * (1 - 0.25 * a), s_e * (1 - 0.25 * a))
            afk_draw_enemy(p, d["kind"], t, flash=1.0, boss=d["boss"])
            p.restore()

        # живой враг
        boss = g.enemy_boss
        s_e = min(AFK_ENEMY_SCALE[kind] * (1.15 if boss else 1.0) * k,
                  ((gy - 30) if boss else (gy - 8)) / 122.0)
        ephase = 1.0 - self._elunge
        elunge = -14 * k * math.sin(ephase * math.pi) if self._elunge > 0 else 0.0
        knock = 5 * k * self._eflash
        slide = (1.0 - self._spawn) * 40 * k
        p.save()
        p.setOpacity(min(1.0, 0.25 + 0.75 * self._spawn))
        p.translate(ex + elunge + knock + slide, gy + math.sin(t * 3 + 1) * 1.5)
        p.scale(-s_e, s_e)
        afk_draw_enemy(p, kind, t, flash=self._eflash, boss=boss)
        p.restore()
        p.setOpacity(1.0)

        # цифры урона
        for n in self._nums:
            kk = n["age"] / n["life"]
            alpha = 1.0 if kk < 0.6 else max(0.0, 1.0 - (kk - 0.6) / 0.4)
            pop = 1.0 + 0.5 * max(0.0, 1.0 - n["age"] * 6)
            y = n["y"] - 38 * (1 - (1 - kk) ** 2)
            f = QFont()
            f.setBold(True)
            f.setPixelSize(max(8, int(n["s"] * pop)))
            path = QPainterPath()
            path.addText(0, 0, f, n["t"])
            br = path.boundingRect()
            path.translate(n["x"] + n["dx"] * kk - br.center().x(), y)
            p.setOpacity(alpha)
            p.strokePath(path, QPen(RawQColor(0, 0, 0, 230), 3.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.fillPath(path, RawQColor(n["c"]))
        p.setOpacity(1.0)

        # плашка зоны
        if self._banner:
            name, age = self._banner
            alpha = min(1.0, age / 0.3) * (1.0 if age < 2.4 else max(0.0, (3.0 - age) / 0.6))
            p.setOpacity(alpha)
            f = QFont()
            f.setBold(True)
            f.setPixelSize(15)
            p.setFont(f)
            txt = "Зона: " + name
            tw = p.fontMetrics().horizontalAdvance(txt) + 28
            p.setPen(Qt.NoPen)
            p.setBrush(RawQColor(0, 0, 0, 150))
            p.drawRoundedRect(QRectF((w - tw) / 2.0, 10, tw, 26), 13, 13)
            p.setPen(RawQColor("#f8fafc"))
            p.drawText(QRectF((w - tw) / 2.0, 10, tw, 26), Qt.AlignCenter, txt)
            p.setOpacity(1.0)
        p.end()

    def showEvent(self, e):
        super().showEvent(e)
        self.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self.stop()


class AfkHeroPreview(QWidget):
    """Превью героя в гардеробе: тот же рисунок, что и в бою, чуть «дышит»."""
    def __init__(self, win):
        super().__init__()
        self._win = win
        self.setFixedSize(180, 220)
        self._t = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._step)
        self._timer.start()

    def _step(self):
        self._t += 0.05
        self.update()

    def paintEvent(self, e):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, w, h, 10, 10)
        p.setClipPath(clip)
        afk_draw_zone(p, w, h, afk_zone_of(self._win.game.stage))
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(0, 0, 0, 85))
        p.drawEllipse(QPointF(w / 2, h * 0.86 + 2), 34, 7)
        p.translate(w / 2, h * 0.86)
        p.scale(1.25, 1.25)
        afk_draw_hero(p, self._win.look, self._t, swing=0.15 + 0.12 * math.sin(self._t * 2), glow=0.4)
        p.end()


class AfkWardrobe(QDialog):
    """Гардероб: выбор облика (скина) и цветов героя. Часть обликов закрыта и
    открывается за этапы, победы, перерождение и достижения МАоС."""
    def __init__(self, win):
        super().__init__(win)
        self._win = win
        self.setWindowTitle("Облик героя")
        self.setModal(True)
        self.setFixedSize(600, 560)
        self.setStyleSheet(_AFK_QSS)
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 12)
        root.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(12)
        left = QVBoxLayout()
        self._preview = AfkHeroPreview(win)
        self._name_lbl = QLabel("")
        self._name_lbl.setAlignment(Qt.AlignCenter)
        self._name_lbl.setStyleSheet("font-size:15px;font-weight:800;")
        left.addWidget(self._preview)
        left.addWidget(self._name_lbl)
        left.addStretch(1)
        top.addLayout(left)

        grid = QGridLayout()
        grid.setSpacing(6)
        self._skin_btns = {}
        for i, sid in enumerate(AFK_SKIN_ORDER):
            b = QPushButton("")
            b.setFixedHeight(56)
            b.clicked.connect(lambda _=False, s=sid: self._pick_skin(s))
            grid.addWidget(b, i // 2, i % 2)
            self._skin_btns[sid] = b
        top.addLayout(grid, 1)
        root.addLayout(top)

        self._sw = {}

        def swatch_row(title, key, colors):
            root.addWidget(QLabel(title))
            row = QHBoxLayout()
            row.setSpacing(5)
            for c in colors:
                b = QPushButton("")
                b.setFixedSize(26, 26)
                b.clicked.connect(lambda _=False, k=key, col=c: self._set_color(k, col))
                row.addWidget(b)
                self._sw[(key, c)] = b
            row.addStretch(1)
            root.addLayout(row)

        swatch_row("Основной цвет (броня / одежда)", "c1", AFK_PALETTE)
        swatch_row("Дополнительный цвет (плащ / отделка)", "c2", AFK_PALETTE)
        swatch_row("Цвет кожи", "tone", AFK_TONES)

        bottom = QHBoxLayout()
        reset = QPushButton("↺  Сбросить цвета")
        reset.setFixedHeight(32)
        reset.clicked.connect(self._reset_colors)
        close = QPushButton("Готово")
        close.setFixedHeight(32)
        close.clicked.connect(self.accept)
        bottom.addWidget(reset)
        bottom.addStretch(1)
        bottom.addWidget(close)
        root.addLayout(bottom)
        self._refresh()

    def _apply(self):
        self._win._save()
        self._win._view.update()
        self._refresh()

    def _pick_skin(self, sid):
        if not self._win.skin_unlocked(sid):
            return
        look = self._win.look
        look["skin"] = sid
        look["c1"] = None          # у каждого облика свои «родные» цвета
        look["c2"] = None
        self._apply()

    def _set_color(self, key, col):
        self._win.look[key] = col
        self._apply()

    def _reset_colors(self):
        self._win.look["c1"] = None
        self._win.look["c2"] = None
        self._apply()

    def _refresh(self):
        win = self._win
        look = win.look
        c1, c2, tone, sk = afk_hero_colors(look)
        self._name_lbl.setText(sk["name"])
        for sid in AFK_SKIN_ORDER:
            b = self._skin_btns[sid]
            spec = AFK_SKINS[sid]
            ok = win.skin_unlocked(sid)
            sel = (look.get("skin", "knight") == sid)
            if ok:
                b.setText(spec["name"])
                b.setToolTip("")
                b.setEnabled(True)
            else:
                b.setText("🔒 %s\n%s" % (spec["name"], win.skin_req_text(sid, short=True)))
                b.setToolTip(win.skin_req_text(sid))
                b.setEnabled(False)
                b.setStyleSheet("QPushButton{font-size:10px;}")
            if sel:
                b.setStyleSheet("QPushButton{background:#1e3a5f;border:2px solid #3b82f6;"
                                "border-radius:8px;color:#fff;font-weight:700;}")
            elif ok:
                b.setStyleSheet("")
        for (key, col), b in self._sw.items():
            cur = {"c1": c1, "c2": c2, "tone": tone}[key]
            sel = (cur.lower() == col.lower())
            b.setStyleSheet("QPushButton{background:%s;border:%s;border-radius:6px;padding:0;}"
                            "QPushButton:hover{border:2px solid #ffffff;}"
                            % (col, "3px solid #ffffff" if sel else "2px solid #0f172a"))
        self._preview.update()


# ══════════════════════ Таблица лидеров «АФК Героя» ══════════════════════
# Каждый МАоС раз в минуту (если что-то изменилось) кладёт на шару файл со своим
# результатом; окно «Рейтинг» читает все файлы и строит таблицу. Всё асинхронно:
# в игру ходить онлайн одновременно не нужно.
AFK_BOARD_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\AfkRpg"


def _afk_board_path(user):
    return os.path.join(AFK_BOARD_DIR, re.sub(r'[\\/:*?"<>|]', "_", str(user)) + ".json")


def afk_board_write(entry):
    """Записывает результат игрока. Возвращает текст ошибки или ''."""
    try:
        os.makedirs(AFK_BOARD_DIR, exist_ok=True)
        p = _afk_board_path(entry["user"])
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
        os.replace(tmp, p)       # атомарно — читающий не увидит полфайла
        return ""
    except Exception as e:
        logging.warning("АФК Герой: не удалось записать результат в рейтинг: %s", e)
        return str(e)


def afk_board_load():
    """-> (список записей, текст ошибки). Явно «кривые» записи отбрасываются."""
    out = []
    try:
        if not os.path.isdir(AFK_BOARD_DIR):
            # папки рейтинга ещё нет (никто не играл) — это нормально; а вот если нет
            # и общей папки целиком — шара недоступна, об этом надо сказать
            if os.path.isdir(os.path.dirname(AFK_BOARD_DIR)):
                return [], ""
            return [], "нет доступа к общей папке"
        for fn in os.listdir(AFK_BOARD_DIR):
            if not fn.endswith(".json"):
                continue
            try:
                with open(os.path.join(AFK_BOARD_DIR, fn), "r", encoding="utf-8") as f:
                    d = json.load(f)
                e = {"user": str(d["user"]),
                     "best_stage": int(d.get("best_stage", 0)),
                     "souls_total": int(d.get("souls_total", 0)),
                     "prestiges": int(d.get("prestiges", 0)),
                     "total_kills": int(d.get("total_kills", 0)),
                     "level": int(d.get("level", 1)),
                     "look": d.get("look") if isinstance(d.get("look"), dict) else {},
                     "ts": float(d.get("ts", 0))}
            except Exception:
                continue
            # здравый смысл: такого в игре не бывает (ручная правка файла)
            if not (0 <= e["best_stage"] <= 5000 and 0 <= e["souls_total"] <= 10 ** 12
                    and 0 <= e["total_kills"] <= 10 ** 12 and e["ts"] <= time.time() + 86400):
                continue
            out.append(e)
    except Exception as ex:
        return out, str(ex)
    return out, ""


def afk_board_delete(user):
    try:
        p = _afk_board_path(user)
        if os.path.exists(p):
            os.remove(p)
        return ""
    except Exception as e:
        return str(e)


class AfkBoardWriteWorker(QObject):
    def __init__(self, entry):
        super().__init__()
        self.entry = entry

    def run(self):
        afk_board_write(self.entry)


class AfkBoardLoadWorker(QObject):
    result = pyqtSignal(list, str)

    def run(self):
        entries, err = afk_board_load()
        self.result.emit(entries, err)


class AfkBoardDeleteWorker(QObject):
    done = pyqtSignal(str)

    def __init__(self, user):
        super().__init__()
        self.user = user

    def run(self):
        self.done.emit(afk_board_delete(self.user))


def afk_hero_icon(look, w=46, h=58):
    """Маленький портрет героя для таблицы (тот же рисунок, что и в бою)."""
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.translate(w / 2.0, h - 3)
    p.scale(0.46, 0.46)
    afk_draw_hero(p, look or {}, 0.0, swing=0.15)
    p.end()
    return pm


def _afk_ago(ts):
    d = max(0, time.time() - ts)
    if d < 180:
        return "сейчас в игре"
    if d < 3600:
        return "%d мин назад" % (d // 60)
    if d < 86400:
        return "%d ч назад" % (d // 3600)
    return "%d дн назад" % (d // 86400)


class AfkLeaderboard(QDialog):
    """Рейтинг героев: по этапу, душам или числу побед."""
    SORTS = [("stage", "🏔  Этап"), ("souls", "✨  Души"), ("kills", "⚔  Победы")]

    def __init__(self, win):
        super().__init__(win)
        self._win = win
        self._entries = []
        self._mode = "stage"
        self._icons = {}
        self.setWindowTitle("Рейтинг героев")
        self.setModal(True)
        self.setFixedSize(680, 560)
        self.setStyleSheet(_AFK_QSS)
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 12)
        root.setSpacing(8)

        head = QHBoxLayout()
        t = QLabel("🏆  Рейтинг героев")
        t.setStyleSheet("font-size:18px;font-weight:800;color:#fbbf24;")
        self._count_lbl = QLabel("")
        self._count_lbl.setStyleSheet("color:#64748b;font-size:11px;")
        refresh = QPushButton("🔄  Обновить")
        refresh.setFixedHeight(28)
        refresh.clicked.connect(self._load)
        head.addWidget(t)
        head.addWidget(self._count_lbl)
        head.addStretch(1)
        head.addWidget(refresh)
        root.addLayout(head)

        tabs = QHBoxLayout()
        tabs.setSpacing(6)
        self._tab_btns = {}
        for key, text in self.SORTS:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setFixedHeight(30)
            b.clicked.connect(lambda _=False, k=key: self._set_mode(k))
            tabs.addWidget(b)
            self._tab_btns[key] = b
        tabs.addStretch(1)
        root.addLayout(tabs)

        self._table = QTableWidget()
        t = self._table
        t.setColumnCount(7)
        t.setHorizontalHeaderLabels(["#", "", "Игрок", "Этап", "Души", "Победы", "Активность"])
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        t.setShowGrid(False)
        t.setIconSize(QSize(46, 58))
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed); t.setColumnWidth(0, 44)
        hh.setSectionResizeMode(1, QHeaderView.Fixed); t.setColumnWidth(1, 56)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        for c in (3, 4, 5):
            hh.setSectionResizeMode(c, QHeaderView.Fixed); t.setColumnWidth(c, 74)
        hh.setSectionResizeMode(6, QHeaderView.Fixed); t.setColumnWidth(6, 118)
        t.setStyleSheet(
            "QTableWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:13px;}"
            "QTableWidget::item{padding:2px 6px;border-bottom:1px solid #161b27;}"
            "QTableWidget::item:selected{background:#1e3a5f;color:#fff;}"
            "QHeaderView::section{background:#1e2130;color:#94a3b8;font-size:11px;"
            "font-weight:600;padding:6px;border:none;border-bottom:1px solid #2d3748;}")
        t.viewport().setStyleSheet("background:#0f1117;")
        t.setContextMenuPolicy(Qt.CustomContextMenu)
        t.customContextMenuRequested.connect(self._ctx)
        root.addWidget(t, 1)

        self._info = QLabel("")
        self._info.setWordWrap(True)
        self._info.setStyleSheet("color:#64748b;font-size:11px;")
        root.addWidget(self._info)
        close = QPushButton("Закрыть")
        close.setFixedHeight(32)
        close.clicked.connect(self.accept)
        root.addWidget(close)

        self._set_mode("stage", reload=False)
        self._load()

    # ── загрузка ──────────────────────────────────────────────────────
    def _load(self):
        self._info.setText("⏳ Загружаю результаты…")
        worker = AfkBoardLoadWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._on_loaded)
        thread.finished.connect(thread.deleteLater)
        self._thread = thread
        thread.start()

    def _on_loaded(self, entries, err):
        me = self._win._board_entry()
        entries = [e for e in entries if e["user"].lower() != me["user"].lower()]
        entries.append(me)          # свой результат — всегда свежий, даже если запись на шару ещё не дошла
        self._entries = entries
        if err:
            self._info.setText("⚠️ Рейтинг недоступен: %s. Показаны только твои данные." % err)
        else:
            self._info.setText("Результаты обновляются раз в минуту. Рейтинг — для удовольствия, без наград.")
        self._render()

    def _set_mode(self, mode, reload=True):
        self._mode = mode
        for k, b in self._tab_btns.items():
            b.setChecked(k == mode)
        if self._entries:
            self._render()

    def _sorted(self):
        keys = {
            "stage": lambda d: (d["best_stage"], d["souls_total"], d["total_kills"]),
            "souls": lambda d: (d["souls_total"], d["best_stage"], d["total_kills"]),
            "kills": lambda d: (d["total_kills"], d["best_stage"], d["souls_total"]),
        }
        return sorted(self._entries, key=keys[self._mode], reverse=True)

    def _icon(self, look):
        key = (look.get("skin"), look.get("c1"), look.get("c2"), look.get("tone"))
        pm = self._icons.get(key)
        if pm is None:
            pm = afk_hero_icon(look)
            self._icons[key] = pm
        return pm

    def _render(self):
        rows = self._sorted()
        me = self._win._board_entry()["user"].lower()
        t = self._table
        t.setRowCount(len(rows))
        self._count_lbl.setText("  игроков: %d" % len(rows))
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        for i, e in enumerate(rows):
            rank = i + 1
            vals = [medals.get(rank, str(rank)), "", e["user"] + ("  (ты)" if e["user"].lower() == me else ""),
                    str(e["best_stage"]), afk_fmt(e["souls_total"]), afk_fmt(e["total_kills"]),
                    _afk_ago(e["ts"])]
            for c, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setData(Qt.UserRole, e["user"])
                if c == 1:
                    item.setIcon(QIcon(self._icon(e["look"])))
                if c in (0, 3, 4, 5):
                    item.setTextAlignment(Qt.AlignCenter)
                if c == 2:
                    f = item.font(); f.setBold(True); item.setFont(f)
                if c == 6:
                    item.setForeground(RawQColor("#64748b"))
                if e["user"].lower() == me and c != 6:
                    item.setForeground(RawQColor("#fbbf24"))      # своя строка выделена золотым
                t.setItem(i, c, item)
            t.setRowHeight(i, 62)

    # ── администратор может убрать запись ─────────────────────────────
    def _ctx(self, pos):
        try:
            if not is_admin_user():
                return
        except Exception:
            return
        item = self._table.itemAt(pos)
        if item is None:
            return
        user = item.data(Qt.UserRole)
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        act = menu.addAction("🗑  Убрать «%s» из рейтинга" % user)
        if menu.exec_(self._table.viewport().mapToGlobal(pos)) is act:
            worker = AfkBoardDeleteWorker(user)
            thread = _SimpleWorkerThread(worker)
            worker.done.connect(lambda err: self._load())
            thread.finished.connect(thread.deleteLater)
            self._del_thread = thread
            thread.start()


# ══════════════════════ АРЕНА: бои героев по сборкам ══════════════════════
# У всех одинаковый бюджет очков. Прокачка героя на арену НЕ влияет — побеждает
# тот, кто лучше распределил очки и угадал стойку соперника. Баланс подобран
# симуляцией десятков тысяч боёв (нет одной «правильной» сборки, крайности — ловушки).
AFK_ARENA_BUDGET = 100        # очков на сборку — одинаково у всех
AFK_ARENA_CAP = 50            # больше столько в одну характеристику не вложить
AFK_ARENA_MAX_TIME = 90.0     # дольше бой не идёт — решает остаток здоровья
AFK_ARENA_STATS = [("atk", "Сила", "🗡️"), ("hp", "Здоровье", "❤️"), ("spd", "Скорость", "⚡"),
                   ("def", "Броня", "🛡️"), ("crit", "Меткость", "🎯")]
AFK_ARENA_KEYS = [k for k, _n, _i in AFK_ARENA_STATS]
# Стойки — «камень-ножницы-бумага»: Натиск пробивает Оборону, Оборона раскусывает
# Хитрость, Хитрость обходит Натиск. Чья стойка побеждает, тот бьёт сильнее.
AFK_ARENA_STANCES = ["rush", "guard", "trick"]
AFK_STANCE_NAMES = {"rush": "🔥 Натиск", "guard": "🛡 Оборона", "trick": "🌀 Хитрость"}
AFK_STANCE_BEATS = {"rush": "guard", "guard": "trick", "trick": "rush"}
AFK_ARENA_DAILY = 10          # боёв, которые можно начать за день
AFK_ARENA_PAIR_DAILY = 2      # боёв с одним и тем же соперником за день
AFK_ARENA_K = 24              # шаг рейтинга Эло
AFK_ARENA_P = dict(atk0=13.551, atk_k=0.659, hp0=186.15, hp_k=6.541, spd0=0.637, spd_k=0.031,
                   arm_k=0.629, crit0=0.05, crit_k=0.010, crit_mult=3.0, min_dmg=0.212,
                   stance_bonus=0.08, g_atk=0.945, g_hp=1.108, g_spd=1.021, g_def=1.169, g_crit=1.305)
AFK_ARENA_PRESETS = [
    ("Баланс",           dict(atk=20, hp=20, spd=20, **{"def": 20}, crit=20)),
    ("Стеклянная пушка", dict(atk=50, hp=10, spd=20, **{"def": 0},  crit=20)),
    ("Танк",             dict(atk=15, hp=40, spd=5,  **{"def": 40}, crit=0)),
    ("Скорострел",       dict(atk=20, hp=15, spd=50, **{"def": 0},  crit=15)),
    ("Критовик",         dict(atk=30, hp=15, spd=15, **{"def": 0},  crit=40)),
]
# спарринг-партнёры (не влияют на рейтинг): их стойка в каждом бою случайная
AFK_ARENA_BOTS = [("🤖 Манекен-Танк", AFK_ARENA_PRESETS[2][1]), ("🤖 Манекен-Пушка", AFK_ARENA_PRESETS[1][1]),
                  ("🤖 Манекен-Скорострел", AFK_ARENA_PRESETS[3][1]), ("🤖 Манекен-Критовик", AFK_ARENA_PRESETS[4][1]),
                  ("🤖 Манекен-Баланс", AFK_ARENA_PRESETS[0][1])]


def afk_arena_valid(b):
    """Допустима ли сборка: очки целые, каждая характеристика в пределах, сумма не выше бюджета."""
    try:
        vals = [int(b[k]) for k in AFK_ARENA_KEYS]
        if str(b.get("stance")) not in AFK_ARENA_STANCES:
            return False
    except Exception:
        return False
    return all(0 <= v <= AFK_ARENA_CAP for v in vals) and sum(vals) <= AFK_ARENA_BUDGET


def afk_arena_clean(b):
    """Приводит сборку к допустимой (лишнее срезается) — для значений из файлов."""
    out, left = {}, AFK_ARENA_BUDGET
    for k in AFK_ARENA_KEYS:
        try:
            v = int(b.get(k, 0))
        except Exception:
            v = 0
        v = max(0, min(AFK_ARENA_CAP, v, left))
        out[k] = v
        left -= v
    out["stance"] = b.get("stance") if b.get("stance") in AFK_ARENA_STANCES else "rush"
    return out


def _afk_eff(p, g):
    """Отдача очков: чем больше вложено в одну характеристику, тем выгоднее каждое следующее
    очко (20 очков = ровно 20). Так специализация сильнее «размазывания»."""
    return 0.0 if p <= 0 else 20.0 * (p / 20.0) ** g


def afk_arena_stats(b):
    P = AFK_ARENA_P
    return {
        "hp":    P["hp0"] + P["hp_k"] * _afk_eff(b["hp"], P["g_hp"]),
        "atk":   P["atk0"] + P["atk_k"] * _afk_eff(b["atk"], P["g_atk"]),
        "spd":   P["spd0"] + P["spd_k"] * _afk_eff(b["spd"], P["g_spd"]),
        "armor": P["arm_k"] * _afk_eff(b["def"], P["g_def"]),       # плоское снижение урона за удар
        "crit":  min(0.8, P["crit0"] + P["crit_k"] * _afk_eff(b["crit"], P["g_crit"])),
    }


def afk_arena_fight(ba, bd, seed):
    """Бой нападающего (ba) с защитником (bd). Возвращает dict(events, winner, hp, hp_max, duration);
    winner: 0 — нападающий, 1 — защитник. Полностью определяется сборками и seed —
    поэтому любой может пересчитать исход сам и не верить чужому слову."""
    import random as _rnd
    P = AFK_ARENA_P
    rnd = _rnd.Random(seed)
    s = [afk_arena_stats(ba), afk_arena_stats(bd)]
    sa, sd = ba.get("stance", "rush"), bd.get("stance", "rush")
    stance_mult = [1.0 + P["stance_bonus"] * (AFK_STANCE_BEATS.get(sa) == sd),
                   1.0 + P["stance_bonus"] * (AFK_STANCE_BEATS.get(sd) == sa)]
    hp = [s[0]["hp"], s[1]["hp"]]
    nxt = [rnd.random() / s[0]["spd"], rnd.random() / s[1]["spd"]]
    events = []
    while True:
        i = 0 if nxt[0] <= nxt[1] else 1
        t = nxt[i]
        if t > AFK_ARENA_MAX_TIME:
            t = AFK_ARENA_MAX_TIME
            break
        j = 1 - i
        crit = rnd.random() < s[i]["crit"]
        dmg = s[i]["atk"] * (P["crit_mult"] if crit else 1.0) * stance_mult[i]
        dmg = max(s[i]["atk"] * P["min_dmg"], dmg - s[j]["armor"])
        hp[j] -= dmg
        events.append((round(t, 3), i, round(dmg, 2), crit, round(max(0.0, hp[j]), 2)))
        if hp[j] <= 0:
            return {"events": events, "winner": i, "hp": [max(0.0, h) for h in hp],
                    "hp_max": [s[0]["hp"], s[1]["hp"]], "duration": t}
        nxt[i] += 1.0 / s[i]["spd"]
    fr = [hp[0] / s[0]["hp"], hp[1] / s[1]["hp"]]       # время вышло: выше доля здоровья
    return {"events": events, "winner": 0 if fr[0] > fr[1] else 1, "hp": [max(0.0, h) for h in hp],
            "hp_max": [s[0]["hp"], s[1]["hp"]], "duration": t}


def afk_arena_summary(b):
    """Короткая запись сборки для журнала: «Сил 20 · Здор 20 · …  🔥 Натиск»."""
    return "Сил %d · Здор %d · Ск %d · Бр %d · Мет %d  %s" % (
        b["atk"], b["hp"], b["spd"], b["def"], b["crit"], AFK_STANCE_NAMES.get(b.get("stance"), ""))


# ── общие файлы на шаре ───────────────────────────────────────────────
AFK_ARENA_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\AfkArena"


def _afk_arena_safe(name):
    return re.sub(r'[\\/:*?"<>|]', "_", str(name))


def afk_arena_publish(entry):
    """Выставляет защитную сборку игрока. Возвращает текст ошибки или ''."""
    try:
        d = os.path.join(AFK_ARENA_DIR, "builds")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, _afk_arena_safe(entry["user"]) + ".json")
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
        os.replace(tmp, p)
        return ""
    except Exception as e:
        logging.warning("АФК Арена: не удалось выставить сборку: %s", e)
        return str(e)


def afk_arena_delete_build(user):
    try:
        p = os.path.join(AFK_ARENA_DIR, "builds", _afk_arena_safe(user) + ".json")
        if os.path.exists(p):
            os.remove(p)
        return ""
    except Exception as e:
        return str(e)


def afk_arena_write_log(entry):
    try:
        d = os.path.join(AFK_ARENA_DIR, "log")
        os.makedirs(d, exist_ok=True)
        name = "%d_%s_%s.json" % (int(entry["ts"] * 1000), _afk_arena_safe(entry["a"]), _afk_arena_safe(entry["d"]))
        p = os.path.join(d, name)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(entry, f, ensure_ascii=False)
        return ""
    except Exception as e:
        logging.warning("АФК Арена: не удалось записать бой: %s", e)
        return str(e)


def _afk_arena_read_dir(sub):
    out, err = [], ""
    d = os.path.join(AFK_ARENA_DIR, sub)
    try:
        if not os.path.isdir(d):
            if not os.path.isdir(os.path.dirname(AFK_ARENA_DIR)):
                return [], "нет доступа к общей папке"
            return [], ""
        for fn in sorted(os.listdir(d)):
            if not fn.endswith(".json"):
                continue
            try:
                with open(os.path.join(d, fn), "r", encoding="utf-8") as f:
                    out.append(json.load(f))
            except Exception:
                continue
    except Exception as e:
        err = str(e)
    return out, err


def afk_arena_load_all():
    """Читает сборки и журнал. -> dict(builds=[...], logs=[...], error=str).
    Всё «кривое» (чужие правки файлов, недопустимые сборки) тихо отбрасывается."""
    raw_b, err1 = _afk_arena_read_dir("builds")
    raw_l, err2 = _afk_arena_read_dir("log")
    builds = []
    for d in raw_b:
        try:
            b = {"user": str(d["user"]), "build": d["build"], "look": d.get("look") if isinstance(d.get("look"), dict) else {},
                 "ts": float(d.get("ts", 0))}
            if afk_arena_valid(b["build"]):
                builds.append(b)
        except Exception:
            continue
    logs = []
    now = time.time()
    for d in raw_l:
        try:
            e = {"ts": float(d["ts"]), "a": str(d["a"]), "d": str(d["d"]), "ab": d["ab"], "db": d["db"],
                 "al": d.get("al") if isinstance(d.get("al"), dict) else {},
                 "dl": d.get("dl") if isinstance(d.get("dl"), dict) else {}, "seed": int(d["seed"])}
        except Exception:
            continue
        if e["a"].lower() == e["d"].lower() or e["ts"] > now + 86400:
            continue
        if not (afk_arena_valid(e["ab"]) and afk_arena_valid(e["db"])):
            continue
        logs.append(e)
    logs.sort(key=lambda e: e["ts"])
    return {"builds": builds, "logs": logs, "error": err1 or err2}


def _afk_day(ts):
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def afk_arena_standings(logs):
    """Пересчитывает рейтинг Эло по журналу. Исход каждого боя вычисляется заново (по сборкам и seed),
    лимиты (в день / с одним соперником) применяются здесь же — лишние бои просто не учитываются.
    -> (рейтинги {user: {rating, wins, losses}}, список засчитанных боёв с результатом)."""
    rating, counted = {}, []
    per_day, per_pair = {}, {}
    for e in logs:
        day = _afk_day(e["ts"])
        a, d = e["a"], e["d"]
        k1 = (a.lower(), day)
        k2 = (a.lower(), d.lower(), day)
        if per_day.get(k1, 0) >= AFK_ARENA_DAILY or per_pair.get(k2, 0) >= AFK_ARENA_PAIR_DAILY:
            continue
        per_day[k1] = per_day.get(k1, 0) + 1
        per_pair[k2] = per_pair.get(k2, 0) + 1
        res = afk_arena_fight(e["ab"], e["db"], e["seed"])
        for u in (a, d):
            rating.setdefault(u, {"rating": 1000.0, "wins": 0, "losses": 0})
        ra, rd = rating[a]["rating"], rating[d]["rating"]
        exp_a = 1.0 / (1.0 + 10 ** ((rd - ra) / 400.0))
        score_a = 1.0 if res["winner"] == 0 else 0.0
        delta = AFK_ARENA_K * (score_a - exp_a)
        rating[a]["rating"] += delta
        rating[d]["rating"] -= delta
        win, lose = (a, d) if res["winner"] == 0 else (d, a)
        rating[win]["wins"] += 1
        rating[lose]["losses"] += 1
        counted.append(dict(e, winner=res["winner"], delta=delta, duration=res["duration"]))
    return rating, counted


def afk_arena_today(logs, user):
    """Сколько боёв пользователь уже начал сегодня и с кем (для лимитов в интерфейсе)."""
    day = _afk_day(time.time())
    total, pairs = 0, {}
    for e in logs:
        if e["a"].lower() == user.lower() and _afk_day(e["ts"]) == day:
            total += 1
            pairs[e["d"].lower()] = pairs.get(e["d"].lower(), 0) + 1
    return total, pairs


class AfkArenaLoadWorker(QObject):
    result = pyqtSignal(dict)

    def run(self):
        self.result.emit(afk_arena_load_all())


class AfkArenaPublishWorker(QObject):
    done = pyqtSignal(str)

    def __init__(self, entry):
        super().__init__()
        self.entry = entry

    def run(self):
        self.done.emit(afk_arena_publish(self.entry))


class AfkArenaDeleteWorker(QObject):
    done = pyqtSignal(str)

    def __init__(self, user):
        super().__init__()
        self.user = user

    def run(self):
        self.done.emit(afk_arena_delete_build(self.user))


class AfkArenaChallengeWorker(QObject):
    """Вызов игрока: читает ЕГО ТЕКУЩУЮ сборку, записывает бой в журнал. Результат боя не пишется —
    он вычисляется заново всеми, кто читает журнал."""
    result = pyqtSignal(dict, str)

    def __init__(self, me, opp, my_build, my_look):
        super().__init__()
        self.me, self.opp, self.my_build, self.my_look = me, opp, my_build, my_look

    def run(self):
        import random as _r
        raw, err = _afk_arena_read_dir("builds")
        if err:
            self.result.emit({}, err)
            return
        target = None
        for d in raw:
            try:
                if str(d["user"]).lower() == self.opp.lower() and afk_arena_valid(d["build"]):
                    target = d
                    break
            except Exception:
                continue
        if target is None:
            self.result.emit({}, "у соперника сейчас нет выставленной сборки")
            return
        entry = {"ts": time.time(), "a": self.me, "d": str(target["user"]),
                 "ab": self.my_build, "db": afk_arena_clean(target["build"]),
                 "al": self.my_look, "dl": target.get("look") if isinstance(target.get("look"), dict) else {},
                 "seed": _r.randint(1, 2 ** 31 - 1)}
        werr = afk_arena_write_log(entry)
        self.result.emit({} if werr else entry, werr)


class AfkArenaView(QWidget):
    """Воспроизведение боя: два нарисованных героя, выпады, цифры урона, вспышки, тряска."""
    finished = pyqtSignal()
    H = 250

    def __init__(self, fight, names, looks):
        super().__init__()
        self._f = fight
        self._names = names
        self._looks = looks
        self.setFixedHeight(self.H)
        self.setMinimumWidth(600)
        self._t = 0.0          # время боя
        self._clock = 0.0      # время анимации
        self._last = time.time()
        self._idx = 0
        self._hp = list(fight["hp_max"])
        self._nums = []
        self._shake = 0.0
        self._flash = [0.0, 0.0]
        self._lunge = [0.0, 0.0]
        self._end = None
        self._bg = {}
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.timeout.connect(self._step)

    def showEvent(self, e):
        super().showEvent(e)
        self._last = time.time()
        self._timer.start()

    def hideEvent(self, e):
        super().hideEvent(e)
        self._timer.stop()

    def is_done(self):
        return self._end is not None

    def skip(self):
        evs = self._f["events"]
        if evs:
            self._idx = len(evs)
            self._hp[0] = self._f["hp"][0]
            self._hp[1] = self._f["hp"][1]
            self._t = evs[-1][0] + 1.0
        self._nums = []
        self._lunge = [0.0, 0.0]
        self._flash = [0.0, 0.0]
        self._finish()

    def _finish(self):
        if self._end is None:
            self._end = 0.0
            self.finished.emit()

    def _pop(self, side, text, color, size):
        import random as _r
        w, h = self.width(), self.height()
        x = (w * 0.27, w * 0.73)[side]
        self._nums.append({"x": x, "y": h * 0.80 - 100, "t": text, "c": color, "s": size,
                           "age": 0.0, "life": 0.9, "dx": _r.uniform(-12, 12)})

    def _step(self):
        now = time.time()
        dt = min(now - self._last, 0.1)
        self._last = now
        self._clock += dt
        self._shake = max(0.0, self._shake - dt * 26)
        for i in (0, 1):
            self._flash[i] = max(0.0, self._flash[i] - dt * 5)
            self._lunge[i] = max(0.0, self._lunge[i] - dt * 4.5)
        if self._end is None:
            self._t += dt
            evs = self._f["events"]
            while self._idx < len(evs) and evs[self._idx][0] <= self._t:
                t, i, dmg, crit, hp_after = evs[self._idx]
                j = 1 - i
                self._hp[j] = hp_after
                self._lunge[i] = 1.0
                self._flash[j] = 1.0
                self._shake = max(self._shake, 4.5 if crit else 1.8)
                self._pop(j, afk_fmt(dmg) + ("!" if crit else ""), "#fde047" if crit else "#ffffff", 21 if crit else 15)
                self._idx += 1
            if self._idx >= len(evs) and self._t >= (evs[-1][0] + 0.5 if evs else 0.5):
                self._finish()
        else:
            self._end += dt
        for n in self._nums:
            n["age"] += dt
        self._nums = [n for n in self._nums if n["age"] < n["life"]]
        self.update()

    def _background(self, w, h):
        key = (w, h)
        pm = self._bg.get(key)
        if pm is None:
            self._bg.clear()
            pm = QPixmap(w, h)
            pm.fill(Qt.transparent)
            bp = QPainter(pm)
            afk_draw_zone(bp, w, h, 3)          # пустыня: песок и солнце — как на арене
            bp.end()
            self._bg[key] = pm
        return pm

    def _bar(self, p, x, y, w, ratio, name, hp_text, right):
        p.setPen(Qt.NoPen)
        p.setBrush(RawQColor(0, 0, 0, 150))
        p.drawRoundedRect(QRectF(x, y, w, 20), 6, 6)
        ratio = max(0.0, min(1.0, ratio))
        col = RawQColor("#22c55e") if ratio > 0.5 else (RawQColor("#f59e0b") if ratio > 0.25 else RawQColor("#ef4444"))
        p.setBrush(col)
        fw = (w - 4) * ratio
        p.drawRoundedRect(QRectF(x + (w - 2 - fw if right else 2), y + 2, fw, 16), 5, 5)
        f = QFont()
        f.setBold(True)
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(RawQColor("#ffffff"))
        p.drawText(QRectF(x + 8, y, w - 16, 20), (Qt.AlignRight if right else Qt.AlignLeft) | Qt.AlignVCenter, name)
        p.drawText(QRectF(x + 8, y, w - 16, 20), (Qt.AlignLeft if right else Qt.AlignRight) | Qt.AlignVCenter, hp_text)

    def paintEvent(self, e):
        import random as _r
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, w, h, 10, 10)
        p.setClipPath(clip)
        p.drawPixmap(0, 0, self._background(w, h))
        if self._shake > 0.05:
            p.translate(_r.uniform(-1, 1) * self._shake, _r.uniform(-1, 1) * self._shake * 0.6)
        gy = h * 0.84
        xs = (w * 0.27, w * 0.73)
        s = min(1.15 * h / 190.0, (gy - 58) / 126.0)
        win = self._f["winner"]
        done = self._end is not None
        for side in (0, 1):
            x = xs[side]
            p.setPen(Qt.NoPen)
            p.setBrush(RawQColor(0, 0, 0, 90))
            p.drawEllipse(QPointF(x, gy + 2), 32 * s, 6 * s)
            ph = 1.0 - self._lunge[side]
            lunge = 18 * s * math.sin(ph * math.pi) if self._lunge[side] > 0 else 0.0
            swing = 0.15 + (0.85 * math.sin(min(1.0, ph) * math.pi) if self._lunge[side] > 0 else 0.0)
            p.save()
            loser = done and side != win
            if loser:
                k = min(1.0, self._end / 0.7)
                p.setOpacity(1.0 - 0.6 * k)
                p.translate(x + (side == 0 and -1 or 1) * 14 * k, gy)
                p.rotate((-1 if side == 0 else 1) * 78 * k)
            else:
                if done:
                    swing = 0.9 + 0.1 * math.sin(self._clock * 6)     # победитель вскидывает оружие
                p.translate(x + (lunge if side == 0 else -lunge), gy + math.sin(self._clock * 3 + side) * 1.5)
            p.scale(s if side == 0 else -s, s)
            afk_draw_hero(p, self._looks[side], self._clock, swing=swing, flash=self._flash[side])
            p.restore()
        p.setOpacity(1.0)
        for n in self._nums:
            kk = n["age"] / n["life"]
            alpha = 1.0 if kk < 0.6 else max(0.0, 1.0 - (kk - 0.6) / 0.4)
            pop = 1.0 + 0.5 * max(0.0, 1.0 - n["age"] * 6)
            y = n["y"] - 34 * (1 - (1 - kk) ** 2)
            f = QFont()
            f.setBold(True)
            f.setPixelSize(max(8, int(n["s"] * pop)))
            path = QPainterPath()
            path.addText(0, 0, f, n["t"])
            br = path.boundingRect()
            path.translate(n["x"] + n["dx"] * kk - br.center().x(), y)
            p.setOpacity(alpha)
            p.strokePath(path, QPen(RawQColor(0, 0, 0, 230), 3.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.fillPath(path, RawQColor(n["c"]))
        p.setOpacity(1.0)
        p.resetTransform()
        mx = self._f["hp_max"]
        bw = w / 2 - 26
        self._bar(p, 12, 10, bw, self._hp[0] / mx[0], self._names[0], "%d" % round(self._hp[0]), False)
        self._bar(p, w - 12 - bw, 10, bw, self._hp[1] / mx[1], self._names[1], "%d" % round(self._hp[1]), True)
        if done:
            a = min(1.0, self._end / 0.4)
            p.setOpacity(a)
            f = QFont()
            f.setBold(True)
            f.setPixelSize(28)
            path = QPainterPath()
            path.addText(0, 0, f, "ПОБЕДА: %s" % self._names[win])
            br = path.boundingRect()
            path.translate(w / 2 - br.center().x(), h * 0.40)
            p.strokePath(path, QPen(RawQColor(0, 0, 0, 230), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.fillPath(path, RawQColor("#fbbf24"))
        p.end()


class AfkArenaFight(QDialog):
    """Окно боя: анимация + разбор (чьи стойки, у кого какие сборки)."""
    def __init__(self, win, entry, delta=None, title="Бой на арене"):
        super().__init__(win)
        self._entry = entry
        self.setWindowTitle(title)
        self.setModal(True)
        self.setFixedSize(720, 540)
        self.setStyleSheet(_AFK_QSS)
        self._fight = afk_arena_fight(entry["ab"], entry["db"], entry["seed"])
        self._delta = delta
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 12)
        root.setSpacing(8)
        head = QLabel("⚔  %s  против  %s" % (entry["a"], entry["d"]))
        head.setStyleSheet("font-size:16px;font-weight:800;")
        head.setAlignment(Qt.AlignCenter)
        root.addWidget(head)
        self._view = AfkArenaView(self._fight, [entry["a"], entry["d"]], [entry.get("al") or {}, entry.get("dl") or {}])
        root.addWidget(self._view)
        self._res = QLabel("")
        self._res.setAlignment(Qt.AlignCenter)
        self._res.setWordWrap(True)
        self._res.setStyleSheet("font-size:14px;font-weight:700;")
        root.addWidget(self._res)
        self._det = QLabel("")
        self._det.setWordWrap(True)
        self._det.setStyleSheet("color:#94a3b8;font-size:12px;")
        root.addWidget(self._det, 1)
        row = QHBoxLayout()
        self._skip = QPushButton("⏩  Пропустить")
        self._skip.setFixedHeight(32)
        self._skip.clicked.connect(self._view.skip)
        close = QPushButton("Закрыть")
        close.setFixedHeight(32)
        close.clicked.connect(self.accept)
        row.addWidget(self._skip)
        row.addStretch(1)
        row.addWidget(close)
        root.addLayout(row)
        self._view.finished.connect(self._on_finished)

    def _on_finished(self):
        e, f = self._entry, self._fight
        self._skip.setEnabled(False)
        win_name = e["a"] if f["winner"] == 0 else e["d"]
        txt = "🏆 Победил %s  ·  бой длился %.0f с" % (win_name, f["duration"])
        if self._delta is not None:
            txt += "  ·  твой рейтинг %+d" % round(self._delta)
        self._res.setText(txt)
        sa, sd = e["ab"].get("stance"), e["db"].get("stance")
        if AFK_STANCE_BEATS.get(sa) == sd:
            st = "%s побеждает %s: %s бил на %d%% сильнее." % (AFK_STANCE_NAMES[sa], AFK_STANCE_NAMES[sd], e["a"], round(AFK_ARENA_P["stance_bonus"] * 100))
        elif AFK_STANCE_BEATS.get(sd) == sa:
            st = "%s побеждает %s: %s бил на %d%% сильнее." % (AFK_STANCE_NAMES[sd], AFK_STANCE_NAMES[sa], e["d"], round(AFK_ARENA_P["stance_bonus"] * 100))
        else:
            st = "Одинаковые стойки — бонуса ни у кого нет."
        self._det.setText("%s\n\n%s:  %s\n%s:  %s" % (st, e["a"], afk_arena_summary(e["ab"]),
                                                         e["d"], afk_arena_summary(e["db"])))


class AfkArena(QDialog):
    """Арена: собери сборку, выставь её и вызывай других (или тренируйся на манекенах)."""
    TABS = [("build", "🧩  Сборка"), ("opp", "⚔  Соперники"), ("log", "📜  Журнал")]

    def __init__(self, win):
        super().__init__(win)
        import getpass
        self._win = win
        self._me = getpass.getuser()
        self._data = {"builds": [], "logs": [], "error": ""}
        self._rating = {}
        self._counted = []
        self._icons = {}
        self._dirty = False
        self.setWindowTitle("Арена")
        self.setModal(True)
        self.setFixedSize(900, 660)
        self.setStyleSheet(_AFK_QSS + """
QSpinBox{background:#1e2130;border:1px solid #2d3748;border-radius:6px;padding:2px 6px;color:#e2e8f0;font-weight:700;}
QPushButton#afkStance:checked{background:#4c1d95;border:1px solid #a78bfa;color:#fff;}
""")
        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 12)
        root.setSpacing(8)
        head = QHBoxLayout()
        t = QLabel("⚔  Арена")
        t.setStyleSheet("font-size:18px;font-weight:800;color:#f87171;")
        head.addWidget(t)
        head.addSpacing(14)
        self._tab_btns = {}
        for key, text in self.TABS:
            b = QPushButton(text)
            b.setCheckable(True)
            b.setFixedHeight(30)
            b.clicked.connect(lambda _=False, k=key: self._set_tab(k))
            head.addWidget(b)
            self._tab_btns[key] = b
        head.addStretch(1)
        refresh = QPushButton("🔄  Обновить")
        refresh.setFixedHeight(28)
        refresh.clicked.connect(self._reload)
        head.addWidget(refresh)
        root.addLayout(head)
        self._stack = QStackedWidget()
        self._pages = {"build": self._page_build(), "opp": self._page_opp(), "log": self._page_log()}
        for k in ("build", "opp", "log"):
            self._stack.addWidget(self._pages[k])
        root.addWidget(self._stack, 1)
        self._info = QLabel("")
        self._info.setWordWrap(True)
        self._info.setStyleSheet("color:#64748b;font-size:11px;")
        root.addWidget(self._info)
        close = QPushButton("Закрыть")
        close.setFixedHeight(32)
        close.clicked.connect(self.accept)
        root.addWidget(close)
        self._set_build(self._win.arena["build"])
        self._set_tab("build")
        self._reload()

    # ── вкладка «Сборка» ──────────────────────────────────────────────
    def _page_build(self):
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(6)
        self._pts_lbl = QLabel("")
        self._pts_lbl.setStyleSheet("font-size:16px;font-weight:800;")
        left.addWidget(self._pts_lbl)
        self._spins, self._sliders, self._derived = {}, {}, {}
        for key, name, icon in AFK_ARENA_STATS:
            row = QFrame()
            row.setObjectName("afkCard")
            rv = QVBoxLayout(row)
            rv.setContentsMargins(10, 6, 10, 6)
            rv.setSpacing(2)
            rl = QHBoxLayout()
            rl.setSpacing(10)
            lab = QLabel("%s  %s" % (icon, name))
            lab.setFixedWidth(120)
            lab.setStyleSheet("font-weight:700;")
            sl = QSlider(Qt.Horizontal)
            sl.setRange(0, AFK_ARENA_CAP)
            sl.setStyleSheet(
                "QSlider::groove:horizontal{height:4px;background:#2d3748;border-radius:2px;}"
                "QSlider::handle:horizontal{width:14px;height:14px;margin:-5px 0;"
                "background:#f87171;border-radius:7px;}"
                "QSlider::sub-page:horizontal{background:#f87171;border-radius:2px;}")
            sp = QSpinBox()
            sp.setRange(0, AFK_ARENA_CAP)
            sp.setFixedWidth(64)
            sp.valueChanged.connect(lambda v, k=key: self._on_spin(k))
            sl.valueChanged.connect(lambda v, s=sp: s.setValue(v))
            rl.addWidget(lab)
            rl.addWidget(sl, 1)
            rl.addWidget(sp)
            der = QLabel("")
            der.setStyleSheet("color:#94a3b8;font-size:11px;")
            rv.addLayout(rl)
            rv.addWidget(der)
            left.addWidget(row)
            self._spins[key] = sp
            self._sliders[key] = sl
            self._derived[key] = der
        left.addWidget(QLabel("Стойка (скрыта от соперников до боя):"))
        srow = QHBoxLayout()
        srow.setSpacing(6)
        self._stance_btns = {}
        for s in AFK_ARENA_STANCES:
            b = QPushButton(AFK_STANCE_NAMES[s])
            b.setObjectName("afkStance")
            b.setCheckable(True)
            b.setFixedHeight(32)
            b.clicked.connect(lambda _=False, st=s: self._pick_stance(st))
            srow.addWidget(b)
            self._stance_btns[s] = b
        left.addLayout(srow)
        hint = QLabel("🔥 Натиск пробивает 🛡 Оборону · 🛡 Оборона раскусывает 🌀 Хитрость · 🌀 Хитрость обходит 🔥 Натиск. "
                      "Победившая стойка бьёт на %d%% сильнее." % round(AFK_ARENA_P["stance_bonus"] * 100))
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#64748b;font-size:11px;")
        left.addWidget(hint)
        left.addWidget(QLabel("Заготовки:"))
        prow = QHBoxLayout()
        prow.setSpacing(5)
        for name, b in AFK_ARENA_PRESETS:
            pb = QPushButton(name)
            pb.setFixedHeight(28)
            pb.clicked.connect(lambda _=False, bb=b: self._preset(bb))
            prow.addWidget(pb)
        left.addLayout(prow)
        pub_row = QHBoxLayout()
        self._pub_btn = QPushButton("💾  Сохранить и выставить на арену")
        self._pub_btn.setObjectName("afkBuy")
        self._pub_btn.setFixedHeight(34)
        self._pub_btn.clicked.connect(self._publish)
        self._pub_lbl = QLabel("")
        self._pub_lbl.setStyleSheet("color:#94a3b8;font-size:11px;")
        pub_row.addWidget(self._pub_btn)
        pub_row.addWidget(self._pub_lbl, 1)
        left.addLayout(pub_row)
        left.addStretch(1)
        lay.addLayout(left, 1)
        right = QVBoxLayout()
        right.addWidget(AfkHeroPreview(self._win))
        note = QLabel("Прокачка в основной игре на арену НЕ влияет — только сборка и облик. "
                      "Здесь все равны: побеждает тот, кто лучше распределил очки и угадал соперника.")
        note.setWordWrap(True)
        note.setFixedWidth(180)
        note.setStyleSheet("color:#64748b;font-size:11px;")
        right.addWidget(note)
        right.addStretch(1)
        lay.addLayout(right)
        return page

    def _cur_build(self):
        b = {k: self._spins[k].value() for k in AFK_ARENA_KEYS}
        b["stance"] = self._stance
        return b

    def _set_build(self, b):
        b = afk_arena_clean(b)
        self._stance = b["stance"]
        for k in AFK_ARENA_KEYS:
            self._spins[k].blockSignals(True)
            self._spins[k].setValue(b[k])
            self._spins[k].blockSignals(False)
        self._refresh_build()

    def _on_spin(self, key):
        over = sum(self._spins[k].value() for k in AFK_ARENA_KEYS) - AFK_ARENA_BUDGET
        if over > 0:
            sp = self._spins[key]
            sp.blockSignals(True)
            sp.setValue(sp.value() - over)
            sp.blockSignals(False)
        self._dirty = True
        self._refresh_build()

    def _preset(self, b):
        self._set_build(dict(b, stance=self._stance))
        self._dirty = True

    def _pick_stance(self, s):
        self._stance = s
        self._dirty = True
        self._refresh_build()

    def _refresh_build(self):
        b = self._cur_build()
        left = AFK_ARENA_BUDGET - sum(b[k] for k in AFK_ARENA_KEYS)
        self._pts_lbl.setText("Осталось очков: %d из %d" % (left, AFK_ARENA_BUDGET))
        self._pts_lbl.setStyleSheet("font-size:16px;font-weight:800;color:%s;" % ("#4ade80" if left == 0 else "#fbbf24"))
        st = afk_arena_stats(b)
        self._derived["atk"].setText("урон за удар %.0f" % st["atk"])
        self._derived["hp"].setText("здоровье %.0f" % st["hp"])
        self._derived["spd"].setText("%.2f ударов в секунду" % st["spd"])
        self._derived["def"].setText("−%.0f урона с каждого удара" % st["armor"])
        self._derived["crit"].setText("шанс крита %.0f%% (урон ×%g)" % (st["crit"] * 100, AFK_ARENA_P["crit_mult"]))
        for k in AFK_ARENA_KEYS:                       # ползунок всегда равен числу
            self._sliders[k].blockSignals(True)
            self._sliders[k].setValue(self._spins[k].value())
            self._sliders[k].blockSignals(False)
        for s, btn in self._stance_btns.items():
            btn.setChecked(s == self._stance)
        self._pub_btn.setEnabled(afk_arena_valid(b))
        if self._dirty:
            self._pub_lbl.setText("есть несохранённые изменения")

    def _look(self):
        return {k: self._win.look.get(k) for k in ("skin", "c1", "c2", "tone")}

    def _publish(self):
        b = self._cur_build()
        if not afk_arena_valid(b):
            return
        self._win.arena["build"] = dict(b)
        self._win._save()
        self._pub_lbl.setText("⏳ Выставляю…")
        worker = AfkArenaPublishWorker({"user": self._me, "build": b, "look": self._look(), "ts": time.time()})
        thread = _SimpleWorkerThread(worker)
        worker.done.connect(self._on_published)
        thread.finished.connect(thread.deleteLater)
        self._pub_thread = thread
        thread.start()

    def _on_published(self, err):
        if err:
            self._pub_lbl.setText("⚠️ Не удалось выставить: %s" % err)
        else:
            self._dirty = False
            self._pub_lbl.setText("✅ Сборка выставлена — тебя могут вызывать")
            self._reload()

    # ── вкладка «Соперники» ───────────────────────────────────────────
    def _table(self, headers):
        t = QTableWidget()
        t.setColumnCount(len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.verticalHeader().setVisible(False)
        t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows)
        t.setShowGrid(False)
        t.setIconSize(QSize(46, 58))
        t.setStyleSheet(
            "QTableWidget{background:#0f1117;border:1px solid #2d3748;border-radius:6px;"
            "color:#e2e8f0;font-size:12px;}"
            "QTableWidget::item{padding:2px 6px;border-bottom:1px solid #161b27;}"
            "QTableWidget::item:selected{background:#1e3a5f;color:#fff;}"
            "QHeaderView::section{background:#1e2130;color:#94a3b8;font-size:11px;"
            "font-weight:600;padding:6px;border:none;border-bottom:1px solid #2d3748;}")
        t.viewport().setStyleSheet("background:#0f1117;")
        return t

    def _page_opp(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(6)
        self._me_lbl = QLabel("")
        self._me_lbl.setStyleSheet("font-weight:700;color:#fbbf24;")
        lay.addWidget(self._me_lbl)
        self._opp_table = self._table(["", "Игрок", "Рейтинг", "Победы–поражения", "Сегодня", ""])
        t = self._opp_table
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed); t.setColumnWidth(0, 56)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Fixed); t.setColumnWidth(2, 90)
        hh.setSectionResizeMode(3, QHeaderView.Fixed); t.setColumnWidth(3, 140)
        hh.setSectionResizeMode(4, QHeaderView.Fixed); t.setColumnWidth(4, 90)
        hh.setSectionResizeMode(5, QHeaderView.Fixed); t.setColumnWidth(5, 140)
        t.setContextMenuPolicy(Qt.CustomContextMenu)
        t.customContextMenuRequested.connect(self._ctx)
        lay.addWidget(t, 1)
        lay.addWidget(QLabel("🥊  Тренировка на манекенах (без рейтинга и лимитов; стойка у манекена каждый раз случайная):"))
        brow = QHBoxLayout()
        brow.setSpacing(6)
        for i, (name, b) in enumerate(AFK_ARENA_BOTS):
            bb = QPushButton(name.replace("🤖 Манекен-", "🤖 "))
            bb.setFixedHeight(30)
            bb.clicked.connect(lambda _=False, idx=i: self._spar(idx))
            brow.addWidget(bb)
        lay.addLayout(brow)
        return page

    def _published(self):
        return any(b["user"].lower() == self._me.lower() for b in self._data["builds"])

    def _icon(self, look):
        key = (look.get("skin"), look.get("c1"), look.get("c2"), look.get("tone"))
        pm = self._icons.get(key)
        if pm is None:
            pm = afk_hero_icon(look)
            self._icons[key] = pm
        return pm

    def _render_opp(self):
        me = self._me.lower()
        total, pairs = afk_arena_today(self._data["logs"], self._me)
        mine = self._rating.get(self._me) or next((v for k, v in self._rating.items() if k.lower() == me), None)
        if mine:
            self._me_lbl.setText("Ты: рейтинг %d  ·  %d побед, %d поражений  ·  боёв сегодня %d из %d"
                                 % (round(mine["rating"]), mine["wins"], mine["losses"], total, AFK_ARENA_DAILY))
        else:
            self._me_lbl.setText("Ты: рейтинг 1000  ·  боёв ещё не было  ·  боёв сегодня %d из %d" % (total, AFK_ARENA_DAILY))
        pub = self._published()
        players = [b for b in self._data["builds"] if b["user"].lower() != me]

        def rat(b):
            r = next((v for k, v in self._rating.items() if k.lower() == b["user"].lower()), None)
            return r["rating"] if r else 1000.0
        players.sort(key=lambda b: -rat(b))
        t = self._opp_table
        t.setRowCount(len(players))
        for i, b in enumerate(players):
            r = next((v for k, v in self._rating.items() if k.lower() == b["user"].lower()), None)
            vals = ["", b["user"], str(round(r["rating"])) if r else "1000",
                    "%d–%d" % (r["wins"], r["losses"]) if r else "0–0", "%d из %d" % (pairs.get(b["user"].lower(), 0), AFK_ARENA_PAIR_DAILY)]
            for c, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setData(Qt.UserRole, b["user"])
                if c == 0:
                    item.setIcon(QIcon(self._icon(b["look"])))
                if c in (2, 3, 4):
                    item.setTextAlignment(Qt.AlignCenter)
                if c == 1:
                    f = item.font(); f.setBold(True); item.setFont(f)
                t.setItem(i, c, item)
            btn = QPushButton("⚔  Вызвать")
            btn.setFixedHeight(30)
            reason = ""
            if not pub:
                reason = "Сначала выставь свою сборку на вкладке «Сборка»"
            elif total >= AFK_ARENA_DAILY:
                reason = "Лимит боёв на сегодня исчерпан"
            elif pairs.get(b["user"].lower(), 0) >= AFK_ARENA_PAIR_DAILY:
                reason = "С этим игроком сегодня уже %d боя" % AFK_ARENA_PAIR_DAILY
            btn.setEnabled(not reason)
            btn.setToolTip(reason)
            btn.clicked.connect(lambda _=False, u=b["user"]: self._challenge(u))
            t.setCellWidget(i, 5, btn)
            t.setRowHeight(i, 62)

    def _challenge(self, opp):
        b = afk_arena_clean(self._win.arena["build"])      # в бой идёт СОХРАНЁННАЯ сборка
        self._info.setText("⏳ Вызываю %s…" % opp)
        worker = AfkArenaChallengeWorker(self._me, opp, b, self._look())
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._on_challenge)
        thread.finished.connect(thread.deleteLater)
        self._ch_thread = thread
        thread.start()

    def _on_challenge(self, entry, err):
        if err or not entry:
            self._info.setText("⚠️ Не удалось начать бой: %s" % (err or "неизвестная ошибка"))
            return
        self._info.setText("")
        # новый рейтинг, если бой засчитается: пересчитываем журнал вместе с новой записью
        logs = self._data["logs"] + [entry]
        logs.sort(key=lambda e: e["ts"])
        _r, counted = afk_arena_standings(logs)
        delta = next((c["delta"] for c in counted if c["ts"] == entry["ts"] and c["a"] == entry["a"] and c["d"] == entry["d"]), None)
        AfkArenaFight(self._win, entry, delta=delta).exec_()
        self._reload()

    def _spar(self, idx):
        import random as _r
        name, bb = AFK_ARENA_BOTS[idx]
        entry = {"ts": time.time(), "a": self._me, "d": name,
                 "ab": afk_arena_clean(self._win.arena["build"]), "db": dict(bb, stance=_r.choice(AFK_ARENA_STANCES)),
                 "al": self._look(), "dl": {"skin": _r.choice(AFK_SKIN_ORDER)}, "seed": _r.randint(1, 2 ** 31 - 1)}
        AfkArenaFight(self._win, entry, title="Тренировка").exec_()

    def _ctx(self, pos):
        try:
            if not is_admin_user():
                return
        except Exception:
            return
        item = self._opp_table.itemAt(pos)
        if item is None:
            return
        user = item.data(Qt.UserRole)
        from PyQt5.QtWidgets import QMenu
        menu = QMenu(self)
        act = menu.addAction("🗑  Убрать сборку «%s» с арены" % user)
        if menu.exec_(self._opp_table.viewport().mapToGlobal(pos)) is act:
            worker = AfkArenaDeleteWorker(user)
            thread = _SimpleWorkerThread(worker)
            worker.done.connect(lambda err: self._reload())
            thread.finished.connect(thread.deleteLater)
            self._del_thread = thread
            thread.start()

    # ── вкладка «Журнал» ──────────────────────────────────────────────
    def _page_log(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(6)
        hint = QLabel("Здесь раскрываются сборки соперников — так изучают, что сейчас в моде. "
                      "«Повтор» заново проигрывает бой (исход всегда тот же).")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#64748b;font-size:11px;")
        lay.addWidget(hint)
        self._log_table = self._table(["Когда", "Бой", "Итог", "Рейтинг", "Сборка соперника", ""])
        t = self._log_table
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed); t.setColumnWidth(0, 100)
        hh.setSectionResizeMode(1, QHeaderView.Fixed); t.setColumnWidth(1, 150)
        hh.setSectionResizeMode(2, QHeaderView.Fixed); t.setColumnWidth(2, 104)
        hh.setSectionResizeMode(3, QHeaderView.Fixed); t.setColumnWidth(3, 70)
        hh.setSectionResizeMode(4, QHeaderView.Stretch)
        hh.setSectionResizeMode(5, QHeaderView.Fixed); t.setColumnWidth(5, 116)
        lay.addWidget(t, 1)
        return page

    def _render_log(self):
        me = self._me.lower()
        mine = [c for c in self._counted if c["a"].lower() == me or c["d"].lower() == me]
        mine.sort(key=lambda c: -c["ts"])
        mine = mine[:60]
        t = self._log_table
        t.setRowCount(len(mine))
        for i, c in enumerate(mine):
            attacker = c["a"].lower() == me
            won = (c["winner"] == 0) == attacker
            opp_b = c["db"] if attacker else c["ab"]
            delta = c["delta"] if attacker else -c["delta"]
            when = time.strftime("%d.%m %H:%M", time.localtime(c["ts"]))
            who = "Ты → %s" % c["d"] if attacker else "%s → ты" % c["a"]
            vals = [when, who, "Победа" if won else "Поражение", "%+d" % round(delta), afk_arena_summary(opp_b)]
            for col, text in enumerate(vals):
                item = QTableWidgetItem(text)
                if col in (2, 3):
                    item.setTextAlignment(Qt.AlignCenter)
                if col == 2:
                    item.setForeground(RawQColor("#4ade80" if won else "#f87171"))
                    f = item.font(); f.setBold(True); item.setFont(f)
                t.setItem(i, col, item)
            btn = QPushButton("▶  Повтор")
            btn.setFixedHeight(28)
            btn.clicked.connect(lambda _=False, e=c: AfkArenaFight(self._win, e, title="Повтор боя").exec_())
            t.setCellWidget(i, 5, btn)
            t.setRowHeight(i, 36)

    # ── общее ─────────────────────────────────────────────────────────
    def _set_tab(self, key):
        for k, b in self._tab_btns.items():
            b.setChecked(k == key)
        self._stack.setCurrentWidget(self._pages[key])

    def _reload(self):
        self._info.setText("⏳ Загружаю данные арены…")
        worker = AfkArenaLoadWorker()
        thread = _SimpleWorkerThread(worker)
        worker.result.connect(self._on_loaded)
        thread.finished.connect(thread.deleteLater)
        self._load_thread = thread
        thread.start()

    def _on_loaded(self, data):
        self._data = data
        self._rating, self._counted = afk_arena_standings(data["logs"])
        mine = next((v for k, v in self._rating.items() if k.lower() == self._me.lower()), None)
        main = getattr(self._win, "_main", None)
        if mine and main is not None and hasattr(main, "_achv_set_max"):
            main._achv_set_max("afk_arena_wins", mine["wins"])
        self._info.setText(("⚠️ Арена недоступна: %s. Тренировка на манекенах работает." % data["error"]) if data["error"]
                           else "Рейтинг пересчитывается из журнала боёв при каждом открытии. Награды — только титулы и облики, силы они не дают.")
        if self._published() and not self._dirty and not self._pub_lbl.text():
            self._pub_lbl.setText("✅ Твоя сборка выставлена")
        self._render_opp()
        self._render_log()


class AfkSoulShop(QDialog):
    """Магазин душ: постоянные улучшения, которые переживают перерождение.
    Цена каждого следующего уровня растёт, но потолка у уровней нет."""
    def __init__(self, win):
        super().__init__(win)
        self._win = win
        self.setWindowTitle("Магазин душ")
        self.setModal(True)
        self.setFixedSize(430, 560)
        self.setStyleSheet(_AFK_QSS)
        g = win.game
        lay = QVBoxLayout(self); lay.setContentsMargins(14, 14, 14, 14); lay.setSpacing(8)
        self._souls_lbl = QLabel("")
        self._souls_lbl.setStyleSheet("font-size:18px;font-weight:800;color:#c4b5fd;")
        hint = QLabel("Души не сгорают при перерождении. Каждый следующий уровень дороже, "
                      "но потолка нет — всегда есть, во что вложиться.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#64748b;font-size:11px;")
        lay.addWidget(self._souls_lbl); lay.addWidget(hint)
        self._rows = {}
        for key, name, icon, base, growth in g.SOUL_UPGRADES:
            row = QFrame(); row.setObjectName("afkCard")
            rl = QHBoxLayout(row); rl.setContentsMargins(10, 6, 8, 6); rl.setSpacing(6)
            txt = QVBoxLayout(); txt.setSpacing(0)
            title = QLabel(""); title.setStyleSheet("font-weight:700;")
            eff = QLabel(""); eff.setStyleSheet("color:#94a3b8;font-size:10px;")
            txt.addWidget(title); txt.addWidget(eff)
            btn = QPushButton(""); btn.setObjectName("afkPrestige"); btn.setFixedSize(124, 30)
            btn.clicked.connect(lambda _=False, k=key: self._buy(k))
            rl.addLayout(txt, 1); rl.addWidget(btn)
            lay.addWidget(row)
            self._rows[key] = (title, eff, btn)
        lay.addStretch(1)
        close = QPushButton("Закрыть")
        close.setFixedHeight(32)
        close.clicked.connect(self.accept)
        lay.addWidget(close)
        self._refresh()

    def _buy(self, key):
        if self._win.game.buy_soul(key):
            self._win._save()
            self._refresh()

    def _refresh(self):
        g = self._win.game
        self._souls_lbl.setText("✨ Души: %d" % g.souls)
        for key, name, icon, base, growth in g.SOUL_UPGRADES:
            title, eff, btn = self._rows[key]
            cost = g.soul_cost(key)
            title.setText("%s %s   ур. %d" % (icon, name, g.soul_up[key]))
            eff.setText(g.soul_effect(key))
            btn.setText("Купить · %d" % cost)
            btn.setEnabled(g.souls >= cost)


class AfkRpgWindow(QWidget):
    def __init__(self, main=None):
        super().__init__(None)
        self._main = main
        self.setWindowTitle("АФК Герой")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setFixedSize(740, 580)
        self.game = AfkRpgGame()
        # внешний вид героя (облик, цвета) и список уже «увиденных» открытых обликов
        self.look = {"skin": "knight", "c1": None, "c2": None, "tone": AFK_TONES[1], "seen": ["knight"]}
        # сборка для арены (одинаковый бюджет очков у всех — прокачка игры на неё не влияет)
        self.arena = {"build": dict(AFK_ARENA_PRESETS[0][1], stance="rush")}
        self._drag_pos = None
        self._saved_ts = time.time()
        self._last = time.time()
        self._last_save = time.time()
        self._board_last = 0.0      # когда последний раз отправляли результат в рейтинг
        self._board_sig = None
        self._load()
        self._build()
        self._timer = QTimer(self)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self._tick)

    # ── интерфейс ────────────────────────────────────────────────────
    def _card(self):
        f = QFrame()
        f.setObjectName("afkCard")
        return f

    def _build(self):
        self.setStyleSheet(_AFK_QSS)
        g = self.game
        main = QVBoxLayout(self); main.setContentsMargins(0, 0, 0, 0); main.setSpacing(0)

        tb = QWidget(); tb.setObjectName("afkTb"); tb.setFixedHeight(32)
        tbl = QHBoxLayout(tb); tbl.setContentsMargins(12, 0, 6, 0)
        t = QLabel("⚔  АФК Герой")
        t.setStyleSheet("color:#e2e8f0;font-size:13px;font-weight:700;")
        tbl.addWidget(t); tbl.addStretch()
        ab = QPushButton("⚔  Арена"); ab.setObjectName("afkTbBtn"); ab.setFixedHeight(26)
        ab.setToolTip("Бои героев по сборкам (у всех одинаковый бюджет очков)")
        ab.clicked.connect(self._open_arena)
        tbl.addWidget(ab)
        rb = QPushButton("🏆  Рейтинг"); rb.setObjectName("afkTbBtn"); rb.setFixedHeight(26)
        rb.setToolTip("Таблица лидеров")
        rb.clicked.connect(self._open_board)
        tbl.addWidget(rb)
        wb = QPushButton("🎨  Облик"); wb.setObjectName("afkTbBtn"); wb.setFixedHeight(26)
        wb.setToolTip("Облик и цвета героя")
        wb.clicked.connect(self._open_wardrobe)
        tbl.addWidget(wb)
        cls = QPushButton("x"); cls.setObjectName("afkClose"); cls.setFixedSize(26, 26)
        cls.clicked.connect(self.close)
        tbl.addWidget(cls)
        main.addWidget(tb)

        body = QHBoxLayout(); body.setContentsMargins(10, 10, 10, 10); body.setSpacing(10)
        left = QVBoxLayout(); left.setSpacing(8)
        right = QVBoxLayout(); right.setSpacing(8)
        body.addLayout(left, 5); body.addLayout(right, 4)
        main.addLayout(body, 1)

        # ---- левая колонка: бой ----
        self._banner = QLabel("")
        self._banner.setWordWrap(True)
        self._banner.setStyleSheet(
            "background:#1e3a5f;border:1px solid #3b82f6;border-radius:8px;"
            "padding:6px 8px;color:#bfdbfe;")
        self._banner.hide()
        left.addWidget(self._banner)

        stage_card = self._card()
        sl = QVBoxLayout(stage_card); sl.setContentsMargins(12, 10, 12, 10); sl.setSpacing(6)
        self._stage_lbl = QLabel("Этап 1")
        self._stage_lbl.setStyleSheet("font-size:16px;font-weight:700;")
        self._kill_bar = QProgressBar(); self._kill_bar.setObjectName("afkKill")
        self._kill_bar.setRange(0, g.STAGE_KILLS)
        sl.addWidget(self._stage_lbl); sl.addWidget(self._kill_bar)
        left.addWidget(stage_card)

        fight = self._card()
        fv = QVBoxLayout(fight); fv.setContentsMargins(8, 8, 8, 8); fv.setSpacing(6)
        self._view = AfkBattleView(self)
        fv.addWidget(self._view)
        bars = QHBoxLayout(); bars.setSpacing(10)
        hero_col = QVBoxLayout(); hero_col.setSpacing(2)
        self._hero_name = QLabel("Герой"); self._hero_name.setStyleSheet("font-weight:700;")
        self._hero_bar = QProgressBar(); self._hero_bar.setObjectName("afkHero")
        hero_col.addWidget(self._hero_name); hero_col.addWidget(self._hero_bar)
        en_col = QVBoxLayout(); en_col.setSpacing(2)
        self._enemy_name = QLabel("Враг"); self._enemy_name.setAlignment(Qt.AlignRight)
        self._enemy_name.setStyleSheet("font-weight:700;")
        self._enemy_bar = QProgressBar(); self._enemy_bar.setObjectName("afkEnemy")
        en_col.addWidget(self._enemy_name); en_col.addWidget(self._enemy_bar)
        bars.addLayout(hero_col, 1); bars.addLayout(en_col, 1)
        fv.addLayout(bars)
        left.addWidget(fight)

        act = QHBoxLayout(); act.setSpacing(8)
        self._strike_btn = QPushButton("⚔  Удар")
        self._strike_btn.setFixedHeight(34)
        self._strike_btn.setToolTip("Мгновенный удар на %d с обычного урона. Перезарядка %d с"
                                    % (g.STRIKE_SECS, g.STRIKE_CD))
        self._strike_btn.clicked.connect(self._on_strike)
        self._rage_btn = QPushButton("🔥  Ярость")
        self._rage_btn.setObjectName("afkRage"); self._rage_btn.setFixedHeight(34)
        self._rage_btn.setToolTip("Урон ×%g на %d с, но герой получает ×%g урона. Перезарядка %d с"
                                  % (g.RAGE_DMG, g.RAGE_DUR, g.RAGE_TAKEN, g.RAGE_CD))
        self._rage_btn.clicked.connect(self._on_rage)
        act.addWidget(self._strike_btn, 1); act.addWidget(self._rage_btn, 1)
        left.addLayout(act)

        ctl = QHBoxLayout(); ctl.setSpacing(8)
        self._auto_cb = QCheckBox("Авто-прогресс")
        self._auto_cb.setChecked(bool(g.auto_push))
        self._auto_cb.setToolTip("Идти на следующий этап, когда герой его осилит. "
                                 "Выключи, чтобы фармить текущий этап.")
        self._auto_cb.toggled.connect(self._on_auto)
        self._push_btn = QPushButton("⏩  Следующий этап")
        self._push_btn.setFixedHeight(30)
        self._push_btn.setToolTip("Идти дальше, не дожидаясь, пока герой станет сильнее — рискованно")
        self._push_btn.clicked.connect(self._on_push)
        ctl.addWidget(self._auto_cb); ctl.addStretch(); ctl.addWidget(self._push_btn)
        left.addLayout(ctl)

        self._log_lbl = QLabel("")
        self._log_lbl.setWordWrap(True)
        self._log_lbl.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self._log_lbl.setStyleSheet("color:#64748b;font-size:11px;")
        left.addWidget(self._log_lbl, 1)

        # ---- правая колонка: герой и улучшения ----
        hero_card = self._card()
        hl = QVBoxLayout(hero_card); hl.setContentsMargins(12, 10, 12, 10); hl.setSpacing(5)
        self._gold_lbl = QLabel("💰 0")
        self._gold_lbl.setStyleSheet("font-size:20px;font-weight:800;color:#fbbf24;")
        self._lvl_lbl = QLabel("Уровень 1")
        self._lvl_lbl.setStyleSheet("font-weight:700;")
        self._xp_bar = QProgressBar(); self._xp_bar.setObjectName("afkXp")
        self._stats_lbl = QLabel("")
        self._stats_lbl.setStyleSheet("color:#94a3b8;font-size:11px;")
        for w in (self._gold_lbl, self._lvl_lbl, self._xp_bar, self._stats_lbl):
            hl.addWidget(w)
        right.addWidget(hero_card)

        mode_row = QHBoxLayout(); mode_row.setSpacing(6)
        mode_row.addWidget(QLabel("Покупка:"))
        self._mode_cb = QComboBox()
        self._mode_cb.addItems(["×1", "×10", "×100", "МАКС"])
        self._mode_cb.setFixedWidth(90)
        self._mode_cb.currentIndexChanged.connect(lambda _i: self._refresh())
        mode_row.addWidget(self._mode_cb); mode_row.addStretch()
        right.addLayout(mode_row)

        self._up_rows = {}
        for key, name, icon, base, growth, mx in g.UPGRADES:
            row = self._card()
            rl = QHBoxLayout(row); rl.setContentsMargins(10, 6, 8, 6); rl.setSpacing(6)
            txt = QVBoxLayout(); txt.setSpacing(0)
            title = QLabel(""); title.setStyleSheet("font-weight:700;")
            eff = QLabel(""); eff.setStyleSheet("color:#64748b;font-size:10px;")
            txt.addWidget(title); txt.addWidget(eff)
            btn = QPushButton("")
            btn.setObjectName("afkBuy"); btn.setFixedSize(112, 30)
            btn.clicked.connect(lambda _=False, k=key: self._buy(k))
            rl.addLayout(txt, 1); rl.addWidget(btn)
            right.addWidget(row)
            self._up_rows[key] = (title, eff, btn)

        pr_card = self._card()
        pl = QVBoxLayout(pr_card); pl.setContentsMargins(12, 8, 12, 8); pl.setSpacing(5)
        self._soul_lbl = QLabel("")
        self._soul_lbl.setStyleSheet("color:#c4b5fd;font-size:11px;")
        self._prestige_btn = QPushButton("✨  Перерождение")
        self._prestige_btn.setObjectName("afkPrestige"); self._prestige_btn.setFixedHeight(30)
        self._prestige_btn.clicked.connect(self._on_prestige)
        self._shop_btn = QPushButton("🛒  Магазин душ")
        self._shop_btn.setFixedHeight(28)
        self._shop_btn.clicked.connect(self._open_shop)
        pl.addWidget(self._soul_lbl)
        btn_row = QHBoxLayout(); btn_row.setSpacing(6)
        btn_row.addWidget(self._prestige_btn, 3); btn_row.addWidget(self._shop_btn, 2)
        pl.addLayout(btn_row)
        right.addWidget(pr_card)

        self._foot_lbl = QLabel("")
        self._foot_lbl.setStyleSheet("color:#475569;font-size:10px;")
        right.addWidget(self._foot_lbl)
        right.addStretch(1)

    # ── сохранение / загрузка ─────────────────────────────────────────
    def _load(self):
        try:
            with open(AFK_SAVE_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
            self.game.load_dict(d.get("game", {}))
            if isinstance(d.get("look"), dict):
                self.look.update(d["look"])
            if self.look.get("skin") not in AFK_SKINS:
                self.look["skin"] = "knight"
            if isinstance(d.get("arena"), dict) and afk_arena_valid(d["arena"].get("build", {})):
                self.arena["build"] = afk_arena_clean(d["arena"]["build"])
            self._saved_ts = min(float(d.get("ts", time.time())), time.time())
        except FileNotFoundError:
            pass
        except Exception as e:
            logging.warning("АФК Герой: не удалось прочитать сохранение: %s", e)

    def _save(self):
        self._last_save = time.time()
        self._saved_ts = self._last_save
        try:
            tmp = AFK_SAVE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"v": 3, "ts": self._saved_ts, "game": self.game.to_dict(), "look": self.look,
                           "arena": self.arena}, f)
            os.replace(tmp, AFK_SAVE_FILE)
        except Exception as e:
            logging.warning("АФК Герой: не удалось сохранить: %s", e)

    # ── ход игры ──────────────────────────────────────────────────────
    def _show_banner(self, text, append=False):
        if append and self._banner.isVisible():
            text = self._banner.text() + "\n" + text   # не затираем предыдущее сообщение
        self._banner.setText(text)
        self._banner.show()
        QTimer.singleShot(25000, self._banner.hide)

    def _catch_up(self, seconds):
        """Прогресс за время, пока окно было закрыто / компьютер спал."""
        g = self.game
        secs = min(seconds, g.offline_cap())
        b_gold, b_stage, b_kills, b_lvl = g.gold, g.stage, g.total_kills, g.level
        g.advance(secs, 1.0)
        parts = ["+%s золота" % afk_fmt(g.gold - b_gold),
                 "+%d убийств" % (g.total_kills - b_kills)]
        if g.level > b_lvl:
            parts.append("уровень %d → %d" % (b_lvl, g.level))
        if g.stage != b_stage:
            parts.append("этап %d → %d" % (b_stage, g.stage))
        extra = " (засчитано не больше %s)" % _afk_dur(g.offline_cap()) if seconds > g.offline_cap() else ""
        self._show_banner("🌙 Пока тебя не было (%s)%s: %s" % (_afk_dur(seconds), extra, ", ".join(parts)))
        self._view.resync()

    def _resume(self):
        if self._timer.isActive():
            return
        now = time.time()
        gap = now - self._saved_ts
        self._last = now
        if gap > 30:
            self._catch_up(gap)
        self._view.resync()
        self._timer.start()
        self._check_unlocks()
        self._refresh()

    def _tick(self):
        now = time.time()
        dt = now - self._last
        self._last = now
        if dt <= 0:
            return
        if dt > 3.0:                       # ПК засыпал / окно «замерло»
            self._catch_up(dt)
        else:
            self.game.advance(dt)
        if now - self._last_save > 15:
            self._save()
        self._tick_n = getattr(self, "_tick_n", 0) + 1
        if self._tick_n % 8 == 0:
            self._check_unlocks()
            self._board_push()
        self._refresh()

    # ── действия игрока ───────────────────────────────────────────────
    def _on_strike(self):
        dmg = self.game.manual_strike()
        if dmg:
            self._view.strike_fx(dmg)
        self._refresh()

    def _on_rage(self):
        if self.game.use_rage():
            self._refresh()

    def _on_auto(self, checked):
        self.game.auto_push = bool(checked)
        self._save()

    def _on_push(self):
        g = self.game
        if not g.can_push():
            return                                   # этап ещё не пройден — нельзя перескакивать
        if not g.can_win(g.stage + 1):
            if QMessageBox.question(
                    self, "Рискованно",
                    "Герой пока слабоват для этапа %d и может пасть. Идти всё равно?" % (g.stage + 1),
                    QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
                return
        g.push_stage()
        self._save()
        self._refresh()

    def _buy(self, key):
        g = self.game
        mode = self._mode_cb.currentIndex()
        n = g.max_affordable(key) if mode == 3 else (1, 10, 100)[mode]
        if g.buy(key, n):
            self._save()
            self._refresh()

    def _on_prestige(self):
        g = self.game
        gain = g.prestige_gain()
        if not g.can_prestige():
            return
        if QMessageBox.question(
                self, "Перерождение",
                "Сбросить забег (золото, уровень, улучшения, этап) и получить +%d душ?\n"
                "Души можно потратить в магазине, а каждая полученная душа навсегда "
                "даёт ещё и +25%% к атаке и золоту." % gain,
                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        g.prestige()
        self._save()
        self._refresh()

    def _open_shop(self):
        AfkSoulShop(self).exec_()
        self._refresh()

    # ── облики ────────────────────────────────────────────────────────
    # Достижения, которые заменили удалённые: старое тоже открывает облик
    _ACHV_LEGACY = {"afk_stylist": ("italian_marble",)}

    def _has_achv(self, aid):
        try:
            unl = getattr(self._main, "_achv_my_unlocked", ())
            return aid in unl or any(old in unl for old in self._ACHV_LEGACY.get(aid, ()))
        except Exception:
            return False

    def _achv_sync(self):
        """Передаёт рекорды игры в достижения МАоС (вызывается каждые ~2 с)."""
        m = self._main
        if m is None or not hasattr(m, "_achv_set_max"):
            return
        g = self.game
        try:
            m._achv_set_max("afk_best_stage", g.best_stage)
            m._achv_set_max("afk_prestiges", g.prestiges)
            m._achv_set_max("afk_kills", g.total_kills)
        except Exception as e:
            logging.warning("АФК Герой: не удалось обновить достижения: %s", e)

    def skin_unlocked(self, sid):
        rule = AFK_SKINS[sid]["unlock"]
        if rule is None:
            return True
        kind, val = rule
        g = self.game
        if kind == "stage":
            return g.best_stage >= val
        if kind == "kills":
            return g.total_kills >= val
        if kind == "prestige":
            return g.prestiges >= val
        if kind == "achv":
            return self._has_achv(val)
        return False

    def skin_req_text(self, sid, short=False):
        rule = AFK_SKINS[sid]["unlock"]
        if rule is None:
            return ""
        kind, val = rule
        if kind == "stage":
            return "Дойди до этапа %d" % val
        if kind == "kills":
            return "Победи %d врагов" % val
        if kind == "prestige":
            return "Сделай перерождение"
        try:
            title = next(a["title"] for a in ACHIEVEMENTS if a["id"] == val)
        except Exception:
            title = val
        return ("МАоС: «%s»" if short else "Достижение МАоС «%s»") % title

    def _check_unlocks(self):
        self._achv_sync()               # сначала достижения — от них зависят облики
        seen = self.look.setdefault("seen", ["knight"])
        new = [sid for sid in AFK_SKIN_ORDER if sid not in seen and self.skin_unlocked(sid)]
        if new:
            seen.extend(new)
            self._show_banner("🎨 Новый облик: %s! Кнопка «Облик» вверху окна."
                              % ", ".join(AFK_SKINS[s]["name"] for s in new), append=True)
            self._save()

    # ── рейтинг ───────────────────────────────────────────────────────
    def _board_entry(self):
        import getpass
        g = self.game
        return {"user": getpass.getuser(), "best_stage": int(g.best_stage),
                "souls_total": int(g.souls_total), "prestiges": int(g.prestiges),
                "total_kills": int(g.total_kills), "level": int(g.level),
                "look": {k: self.look.get(k) for k in ("skin", "c1", "c2", "tone")},
                "ts": time.time()}

    def _board_push(self, force=False):
        """Отправляет результат на шару — не чаще раза в минуту и только если что-то изменилось."""
        now = time.time()
        if not force and now - self._board_last < 60:
            return
        e = self._board_entry()
        sig = (e["best_stage"], e["souls_total"], e["prestiges"], e["total_kills"],
               e["level"], json.dumps(e["look"], sort_keys=True))
        self._board_last = now
        if sig == self._board_sig and not force:
            return
        self._board_sig = sig
        worker = AfkBoardWriteWorker(e)
        thread = _SimpleWorkerThread(worker)
        thread.finished.connect(thread.deleteLater)
        self._board_thread = thread
        thread.start()

    def _open_arena(self):
        AfkArena(self).exec_()

    def _open_board(self):
        self._board_push(force=True)
        self._lb = AfkLeaderboard(self)
        self._lb.exec_()

    def _open_wardrobe(self):
        keys = ("skin", "c1", "c2", "tone")
        before = tuple(self.look.get(k) for k in keys)
        AfkWardrobe(self).exec_()
        self._view.update()
        if tuple(self.look.get(k) for k in keys) != before and self._main is not None:
            try:
                self._main._achv_track("afk_look_changed")
            except Exception:
                pass
            self._check_unlocks()       # сразу показать, если открылся «Мрамор»

    # ── отрисовка состояния ───────────────────────────────────────────
    @staticmethod
    def _set_bar(bar, cur, mx):
        bar.setRange(0, 1000)
        bar.setValue(int(max(0.0, min(1.0, cur / mx)) * 1000) if mx > 0 else 0)
        bar.setFormat("%s / %s" % (afk_fmt(max(cur, 0)), afk_fmt(mx)))

    def _effect_text(self, key):
        g = self.game
        return {
            "atk":  "Атака: %s" % afk_fmt(g.atk),
            "hp":   "Здоровье: %s" % afk_fmt(g.max_hp),
            "spd":  "Скорость: %.2f уд./с" % g.spd,
            "def":  "Броня: −%d%% урона" % round((1 - g.mit) * 100),
            "crit": "Крит: %d%% · урон ×%.1f" % (round(g.crit * 100), g.crit_mult),
        }[key]

    def _refresh(self):
        g = self.game
        name, icon = g.enemy_look(g.stage, g.kill_in_stage)
        self._stage_lbl.setText("Этап %d · %s%s" % (g.stage, AFK_ZONES[afk_zone_of(g.stage)],
                                                    "   👑 БОСС" if g.enemy_boss else ""))
        self._kill_bar.setValue(g.kill_in_stage)
        self._kill_bar.setFormat("Враг %d / %d" % (g.kill_in_stage + 1, g.STAGE_KILLS))
        self._hero_name.setText("Герой · ур. %d" % g.level)
        self._set_bar(self._hero_bar, g.hero_hp, g.max_hp)
        self._enemy_name.setText(name)
        self._set_bar(self._enemy_bar, g.enemy_hp, g.enemy_max)

        if g.rage_left > 0:
            self._rage_btn.setText("🔥  Ярость: %d с" % int(g.rage_left + 0.99))
            self._rage_btn.setEnabled(False)
        elif g.rage_cd > 0:
            self._rage_btn.setText("🔥  Перезарядка %d с" % int(g.rage_cd + 0.99))
            self._rage_btn.setEnabled(False)
        else:
            self._rage_btn.setText("🔥  Ярость")
            self._rage_btn.setEnabled(True)

        can_push = g.can_push()
        self._push_btn.setEnabled(can_push)
        self._push_btn.setToolTip(
            "Идти дальше, не дожидаясь, пока герой станет сильнее — рискованно" if can_push
            else "Сначала победи всех врагов на этапе %d" % g.stage)

        if g.strike_cd > 0:
            self._strike_btn.setText("⚔  Удар: %d с" % int(g.strike_cd + 0.99))
            self._strike_btn.setEnabled(False)
        else:
            self._strike_btn.setText("⚔  Удар")
            self._strike_btn.setEnabled(True)

        self._log_lbl.setText("\n".join(g.log[-7:]))

        self._gold_lbl.setText("💰 %s" % afk_fmt(g.gold))
        self._lvl_lbl.setText("Уровень %d" % g.level)
        self._set_bar(self._xp_bar, g.xp, g.xp_to_next())
        self._stats_lbl.setText(
            "DPS %s  ·  атака %s  ·  %.2f уд./с\n"
            "Здоровье %s  ·  −%d%% урона  ·  крит %d%%"
            % (afk_fmt(g.dps), afk_fmt(g.atk), g.spd,
               afk_fmt(g.max_hp), round((1 - g.mit) * 100), round(g.crit * 100)))

        mode = self._mode_cb.currentIndex()
        for key, uname, uicon, base, growth, mx in g.UPGRADES:
            title, eff, btn = self._up_rows[key]
            lvl = g.up[key]
            capped = mx is not None and lvl >= mx
            title.setText("%s %s   ур. %d%s" % (uicon, uname, lvl, "  (МАКС)" if capped else ""))
            eff.setText(self._effect_text(key))
            if capped:
                btn.setText("МАКС"); btn.setEnabled(False)
                continue
            if mode == 3:
                n = g.max_affordable(key)
                show_n = max(1, n)
            else:
                show_n = (1, 10, 100)[mode]
                if mx is not None:
                    show_n = min(show_n, mx - lvl)
                n = show_n if g.cost_of(key, show_n) <= g.gold + 1e-9 else 0
            btn.setText("+%d · %s" % (show_n, afk_fmt(g.cost_of(key, show_n))))
            btn.setEnabled(n > 0)

        self._soul_lbl.setText("✨ Души: %d  (получено всего %d → +%d%% к атаке и золоту)"
                               % (g.souls, g.souls_total, round(g.SOUL_PASSIVE * 100 * g.souls_total)))
        if g.can_prestige():
            self._prestige_btn.setText("✨  Перерождение  (+%d душ)" % g.prestige_gain())
            self._prestige_btn.setEnabled(True)
        else:
            self._prestige_btn.setText("✨  Перерождение (с %d эт.)" % g.PRESTIGE_MIN_STAGE)
            self._prestige_btn.setEnabled(False)
        self._foot_lbl.setText("Рекорд: этап %d · убийств %d · смертей %d · перерождений %d"
                               % (g.best_stage, g.total_kills, g.deaths, g.prestiges))

    # ── окно ──────────────────────────────────────────────────────────
    def showEvent(self, e):
        super().showEvent(e)
        self._resume()

    def closeEvent(self, e):
        self._save()
        self._board_push(force=True)
        self._timer.stop()
        self._view.stop()
        super().closeEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_pos = e.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if e.buttons() == Qt.LeftButton and self._drag_pos:
            self.move(e.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, e):
        self._drag_pos = None


# ══════════════ «Support Survivors» — логика (Vampire Survivors про поддержку; в коде — avral) ══════════════

AVRAL_WIN_TIME = 600.0          # смена — 10 минут
AVRAL_MAX_ENEMIES = 380

# враги: hp/скорость/урон в секунду при касании/радиус/опыт
AVRAL_ENEMIES = {
    "ticket":   dict(name="Тикет",            hp=10,   spd=55, dmg=10, r=11, xp=1),
    "urgent":   dict(name="Срочный тикет",    hp=8,    spd=92, dmg=10, r=10, xp=1),
    "frozen":   dict(name="Зависший ПК",      hp=40,   spd=34, dmg=18, r=16, xp=3),
    "virus":    dict(name="Вирус",            hp=5,    spd=78, dmg=6,  r=7,  xp=1),
    "director": dict(name="Звонок директора", hp=320,  spd=62, dmg=30, r=20, xp=20),
    "server":   dict(name="Упавший сервер",   hp=3000, spd=42, dmg=32, r=34, xp=100),
    # боссы каждые 2 минуты (у каждого своя способность)
    "deadline": dict(name="Горящий дедлайн",  hp=420,  spd=62, dmg=30, r=24, xp=30),
    "glavbuh":  dict(name="Главбух",          hp=380,  spd=48, dmg=30, r=28, xp=30),
    "vpn":      dict(name="Глючный VPN",      hp=400,  spd=70, dmg=28, r=22, xp=30),
    "fat":      dict(name="Толстый клиент",   hp=600,  spd=30, dmg=35, r=30, xp=25),
    "thin":     dict(name="Тонкий клиент",    hp=170,  spd=120, dmg=20, r=14, xp=25),
}
AVRAL_BOSS_TIMES = (120.0, 240.0, 360.0, 480.0)     # 2:00, 4:00, 6:00, 8:00
AVRAL_BOSS_POOL = ["deadline", "glavbuh", "vpn", "twins"]   # первые три — случайно из четырёх
AVRAL_BOSS_BANNERS = {
    "deadline": "🔥 Горящий дедлайн! Уворачивайся от рывков",
    "glavbuh":  "📊 Главбух требует отчёты!",
    "vpn":      "👻 Глючный VPN — то тут, то там",
    "twins":    "🖥️ Толстый и Тонкий клиенты!",
    "server":   "🔒 Сервер упал — серверная заблокирована, пока не поднимешь!",
}
AVRAL_BOSSES = {"deadline", "glavbuh", "vpn", "fat", "thin", "server"}
AVRAL_BOSS_STAY = 60.0          # секунд: не успел победить — босс уходит без награды (кроме сервера)
AVRAL_BOSS_LEAVE = {
    "deadline": "🔥 Дедлайн перенесли — босс ушёл",
    "glavbuh":  "📊 Главбух ушёл на обед",
    "vpn":      "👻 VPN отвалился",
    "fat":      "🖥️ Толстый клиент отключился",
    "thin":     "🖥️ Тонкий клиент отключился",
}

# оружие: статы по уровням 1..5 и что даёт каждый следующий уровень
AVRAL_WEAPONS = {
    "ping": dict(name="Пинг", icon="📡", desc="Отправляет пакет в ближайшую проблему",
                 lv=[dict(cd=0.8, n=1, dmg=12, pierce=1), dict(cd=0.75, n=1, dmg=16, pierce=1),
                     dict(cd=0.7, n=2, dmg=17, pierce=1), dict(cd=0.6, n=2, dmg=20, pierce=2),
                     dict(cd=0.5, n=3, dmg=24, pierce=2)],
                 up=["", "+урон", "+1 пакет", "пробивает 2 цели, +урон", "+1 пакет, чаще"]),
    "reboot": dict(name="Перезагрузка", icon="🔄", desc="Аура вокруг тебя жжёт всё рядом",
                   lv=[dict(r=60, dps=10), dict(r=70, dps=13), dict(r=80, dps=16), dict(r=95, dps=20), dict(r=110, dps=26)],
                   up=["", "+радиус, +урон", "+радиус, +урон", "+радиус, +урон", "+радиус, +урон"]),
    "cable": dict(name="Патч-корд", icon="🔌", desc="Хлещет кабелем перед собой",
                  lv=[dict(cd=1.4, dmg=22, rng=120, both=False), dict(cd=1.3, dmg=28, rng=125, both=False),
                      dict(cd=1.2, dmg=34, rng=135, both=True), dict(cd=1.0, dmg=40, rng=155, both=True),
                      dict(cd=0.85, dmg=50, rng=175, both=True)],
                  up=["", "+урон", "бьёт в обе стороны", "+длина, чаще", "+длина, +урон, чаще"]),
    "backups": dict(name="Бэкапы", icon="💾", desc="Дискеты кружат вокруг и сбивают врагов",
                    lv=[dict(n=1, dmg=9, spd=2.6), dict(n=2, dmg=10, spd=2.8), dict(n=2, dmg=14, spd=3.2),
                        dict(n=3, dmg=15, spd=3.4), dict(n=4, dmg=18, spd=3.6)],
                    up=["", "+1 дискета", "+урон, быстрее", "+1 дискета", "+1 дискета, +урон"]),
    "rdp": dict(name="Удалёнка", icon="⚡", desc="Бьёт молнией по случайным проблемам на экране",
                lv=[dict(cd=2.2, k=1, dmg=28), dict(cd=2.0, k=2, dmg=30), dict(cd=1.8, k=2, dmg=36),
                    dict(cd=1.6, k=3, dmg=42), dict(cd=1.3, k=4, dmg=48)],
                up=["", "+1 молния", "+урон, чаще", "+1 молния", "+1 молния, +урон, чаще"]),
    "firewall": dict(name="Брандмауэр", icon="🔥", desc="Оставляет горящую зону под ногами",
                     lv=[dict(cd=3.0, r=50, dps=14), dict(cd=3.0, r=58, dps=17), dict(cd=2.6, r=65, dps=21),
                         dict(cd=2.6, r=72, dps=26), dict(cd=2.2, r=80, dps=32)],
                     up=["", "+радиус, +урон", "+радиус, чаще", "+радиус, +урон", "+радиус, +урон, чаще"]),
    "printer": dict(name="Принтер", icon="🖨️", desc="Выплёвывает веер листов в сторону ближайшей проблемы",
                    lv=[dict(cd=1.6, n=3, dmg=9, spread=0.55, life=0.45, pierce=1),
                        dict(cd=1.5, n=4, dmg=10, spread=0.6, life=0.45, pierce=1),
                        dict(cd=1.4, n=5, dmg=12, spread=0.7, life=0.5, pierce=1),
                        dict(cd=1.3, n=5, dmg=15, spread=0.7, life=0.5, pierce=2),
                        dict(cd=1.1, n=7, dmg=17, spread=0.85, life=0.55, pierce=2)],
                    up=["", "+1 лист", "+1 лист, +урон", "листы пробивают 2 цели, +урон", "+2 листа, чаще"]),
    "mouse": dict(name="Мышка на проводе", icon="🖱️", desc="Летит в ближайшую проблему и возвращается, сбивая всё на пути",
                  lv=[dict(cd=1.8, n=1, dmg=12, back=520), dict(cd=1.7, n=1, dmg=16, back=520),
                      dict(cd=1.6, n=2, dmg=20, back=540), dict(cd=1.4, n=2, dmg=26, back=560),
                      dict(cd=1.2, n=3, dmg=32, back=600)],
                  up=["", "+урон", "+1 мышка", "+урон, чаще", "+1 мышка, +урон"]),
    "mailing": dict(name="Массовая рассылка", icon="📢", desc="Волна писем расходится от тебя и замедляет проблемы",
                    lv=[dict(cd=3.0, r=140, dmg=14, slow=0.35, dur=1.5), dict(cd=2.8, r=160, dmg=18, slow=0.38, dur=1.7),
                        dict(cd=2.6, r=180, dmg=22, slow=0.42, dur=2.0), dict(cd=2.4, r=200, dmg=27, slow=0.46, dur=2.2),
                        dict(cd=2.0, r=230, dmg=34, slow=0.50, dur=2.5)],
                    up=["", "+радиус, +урон", "+радиус, сильнее замедляет", "+радиус, +урон, чаще",
                        "+радиус, +урон, замедляет дольше"]),
    "bot": dict(name="Скрипт-бот", icon="🤖", desc="Ставит ботов-турелей, которые сами стреляют по проблемам рядом",
                lv=[dict(cd=6.0, n=1, dmg=10, rate=0.6, life=5.0), dict(cd=5.5, n=1, dmg=13, rate=0.55, life=6.0),
                    dict(cd=5.0, n=2, dmg=14, rate=0.5, life=6.0), dict(cd=4.5, n=2, dmg=18, rate=0.45, life=7.0),
                    dict(cd=4.0, n=3, dmg=22, rate=0.4, life=8.0)],
                up=["", "+урон, живут дольше", "+1 бот", "+урон, стреляют чаще", "+1 бот, +урон"]),
}
AVRAL_PASSIVES = {
    "coffee":    dict(name="Кофе",             icon="☕", desc="+8% к скорости"),
    "reglament": dict(name="Регламент",        icon="📋", desc="−7% к перезарядке оружия"),
    "chair":     dict(name="Удобное кресло",   icon="🪑", desc="+20 к здоровью и лечение"),
    "wifi":      dict(name="Wi-Fi усилитель",  icon="📶", desc="+35% к радиусу сбора"),
    "antivirus": dict(name="Антивирус",        icon="🛡️", desc="−7% получаемого урона"),
    "training":  dict(name="Обучение",         icon="🎓", desc="+10% к урону"),
}
AVRAL_MAX_LVL = 5
AVRAL_MAX_WEAPONS = 5           # больше видов оружия одновременно не носится

# Предметы: берутся один раз, без лимита. У каждого плюс, минус и синергия
# с одним оружием (если оно есть — заметно усиливается).
# mods: множители/надбавки к характеристикам героя; syn: что даёт связке.
AVRAL_ITEMS = {
    "switch":   dict(name="Гигабитный свитч",   icon="🔀", weapon="ping",
                     plus="−6% к перезарядке", minus="−10% к радиусу сбора",
                     syn="+1 пакет, летят на 30% быстрее",
                     mods=dict(cd=-0.06, pickup=-0.10)),
    "ups":      dict(name="ИБП",                icon="🔋", weapon="reboot",
                     plus="+25 к здоровью", minus="−8% к скорости",
                     syn="+25% к радиусу ауры",
                     mods=dict(hp=25, speed=-0.08)),
    "tester":   dict(name="Кабельный тестер",   icon="🧰", weapon="cable",
                     plus="+10% к урону", minus="+10% получаемого урона",
                     syn="+40% к длине, бьёт в обе стороны",
                     mods=dict(dmg=0.10, armor=-0.10)),
    "cloud":    dict(name="Облачное хранилище", icon="☁️", weapon="backups",
                     plus="+20% к радиусу сбора", minus="−5% к урону",
                     syn="+1 дискета, вращаются на 25% быстрее",
                     mods=dict(pickup=0.20, dmg=-0.05)),
    "vpn":      dict(name="VPN-токен",          icon="🔐", weapon="rdp",
                     plus="+5% к скорости", minus="−10% к опыту",
                     syn="+1 молния, удар шире",
                     mods=dict(speed=0.05, xp=-0.10)),
    "hwfw":     dict(name="Аппаратный файрвол", icon="🧱", weapon="firewall",
                     plus="−8% получаемого урона", minus="−6% к скорости",
                     syn="зоны на 30% больше и горят в 1,5 раза дольше",
                     mods=dict(armor=0.08, speed=-0.06)),
    "cartridge": dict(name="Картридж XL",       icon="🖋️", weapon="printer",
                      plus="+10% к урону", minus="−10% к радиусу сбора",
                      syn="+2 листа, летят на 40% дальше",
                      mods=dict(dmg=0.10, pickup=-0.10)),
    "mousepad":  dict(name="Игровой коврик",    icon="🎮", weapon="mouse",
                      plus="+8% к скорости", minus="−15 к здоровью",
                      syn="+1 мышка, +30% урона, возвращается быстрее",
                      mods=dict(speed=0.08, hp=-15)),
    "allmail":   dict(name="Адрес all@",        icon="📧", weapon="mailing",
                      plus="+12% к опыту", minus="+8% получаемого урона",
                      syn="волна на 30% шире, замедляет сильнее и дольше",
                      mods=dict(xp=0.12, armor=-0.08)),
    "scheduler": dict(name="Планировщик заданий", icon="🗓️", weapon="bot",
                      plus="−8% к перезарядке", minus="−8% к урону",
                      syn="+1 бот, живут на 50% дольше и стреляют чаще",
                      mods=dict(cd=-0.08, dmg=-0.08)),
    # ── без синергии: просто польза ценой минуса ──
    "energy":    dict(name="Энергетик",          icon="⚡", weapon=None,
                      plus="+12% к скорости", minus="−15 к здоровью", mods=dict(speed=0.12, hp=-15)),
    "pizza_fri": dict(name="Пятничная пицца",    icon="🍕", weapon=None,
                      plus="+30 к здоровью", minus="−8% к скорости", mods=dict(hp=30, speed=-0.08)),
    "anc":       dict(name="Шумоподавляющие наушники", icon="🎧", weapon=None,
                      plus="−10% получаемого урона", minus="−20% к радиусу сбора", mods=dict(armor=0.10, pickup=-0.20)),
    "coffee3":   dict(name="Третья кружка кофе", icon="☕", weapon=None,
                      plus="−10% к перезарядке", minus="+10% получаемого урона", mods=dict(cd=-0.10, armor=-0.10)),
    "kb":        dict(name="База знаний",        icon="📒", weapon=None,
                      plus="+15% к опыту", minus="−6% к урону", mods=dict(xp=0.15, dmg=-0.06)),
    "award":     dict(name="Грамота «Лучший сотрудник»", icon="🏆", weapon=None,
                      plus="+12% к урону", minus="−10% к опыту", mods=dict(dmg=0.12, xp=-0.10)),
    "ficus":     dict(name="Фикус на столе",     icon="🪴", weapon=None,
                      plus="+0,5 здоровья в секунду", minus="−5% к скорости", mods=dict(regen=0.5, speed=-0.05)),
    "extender":  dict(name="Удлинитель-пилот",   icon="🔌", weapon=None,
                      plus="+40% к радиусу сбора", minus="−5% к урону", mods=dict(pickup=0.40, dmg=-0.05)),
    "boxvest":   dict(name="Бронежилет из коробок", icon="📦", weapon=None,
                      plus="−15% получаемого урона", minus="−12% к скорости", mods=dict(armor=0.15, speed=-0.12)),
    "bonus":     dict(name="Премия под вопросом", icon="🎰", weapon=None,
                      plus="+25% к премии за смену", minus="−20 к здоровью", mods=dict(premia=0.25, hp=-20)),
}
AVRAL_SYNERGY = {d["weapon"]: k for k, d in AVRAL_ITEMS.items() if d.get("weapon")}   # оружие → предмет

# Магазин между сменами (метапрогрессия): (ключ, иконка, название, эффект, уровней, базовая цена)
AVRAL_META = [
    ("hp",       "🫀", "Тимбилдинг",            "+8 к здоровью",                           5, 40),
    ("regen",    "🍵", "Перерыв на чай",        "+0,1 здоровья в секунду",                 4, 60),
    ("armor",    "🦺", "Охрана труда",          "−2% получаемого урона",                   4, 60),
    ("speed",    "👟", "Удобная обувь",         "+3% к скорости",                          5, 40),
    ("damage",   "📚", "Курсы повышения",       "+4% к урону",                             5, 60),
    ("cooldown", "🤖", "Автоматизация",         "−3% к перезарядке оружия",                5, 70),
    ("xp",       "📈", "Опыт работы",           "+4% к опыту",                             5, 50),
    ("magnet",   "🧲", "Магнит благодарностей", "+8% к радиусу сбора",                     3, 40),
    ("reroll",   "🎲", "Второе мнение",         "+1 перевыбор карточек за смену",          3, 80),
    ("revive",   "💪", "Второе дыхание",        "Раз за смену встаёшь с 50% здоровья",     1, 300),
]
AVRAL_META_BY_KEY = {m[0]: m for m in AVRAL_META}

# Сложность смены: открывается победой на предыдущей. Магазин помогает пройти
# обычную смену, а дальше нужна и прокачка, и умение.
AVRAL_TIERS = [
    dict(name="Обычная смена",  icon="☀️", spawn=1.0, hp=1.0, dmg=1.0, premia=1.0, desc="Как обычно"),
    dict(name="Конец квартала", icon="📊", spawn=1.3, hp=1.5, dmg=1.15, premia=1.5, desc="Проблем больше, они крепче · премия ×1,5"),
    dict(name="Годовой отчёт",  icon="🔥", spawn=1.6, hp=2.2, dmg=1.3, premia=2.2, desc="Настоящий аврал · премия ×2,2"),
    dict(name="Сверхурочные",   icon="♾️", spawn=1.6, hp=2.2, dmg=1.3, premia=2.5, endless=True,
         desc="Смена без конца — сколько продержишься? · премия ×2,5"),
]


def avral_meta_cost(key, next_lvl):
    """Цена следующего уровня: растёт быстрее, чем линейно (кратно 5)."""
    base = AVRAL_META_BY_KEY[key][5]
    return int(round(base * next_lvl ** 1.6 / 5.0)) * 5

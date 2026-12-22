# -*- coding: utf-8 -*-
# MAoS · модуль «game_durak» — игра: дурак.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class DurakEngine:
    """Подкидной/переводной дурак на 2–4 игрока. Всё состояние — в self.s (JSON-совместимо).
    Ходы: attack (подкинуть/зайти), defend (покрыть карту), transfer (перевести),
    take (взять), pass (бито/пас). apply() проверяет каждый ход по правилам."""

    def __init__(self, players=None, mode="podkidnoy", seed=None, state=None):
        if state is not None:
            self.s = state
            return
        rnd = random.Random(seed)
        deck = [r + s for s in DK_SUITS for r in DK_RANKS]
        rnd.shuffle(deck)
        hands = {p: [] for p in players}
        for _ in range(6):
            for p in players:
                hands[p].append(deck.pop(0))
        trump_card = deck[-1]                                 # нижняя карта колоды — козырь, её берут последней
        trump = dk_suit(trump_card)
        # первым ходит тот, у кого младший козырь
        first, best = 0, None
        for i, p in enumerate(players):
            tr = [DK_RANK_V[dk_rank(c)] for c in hands[p] if dk_suit(c) == trump]
            if tr and (best is None or min(tr) < best):
                first, best = i, min(tr)
        self.s = {"players": list(players), "mode": mode, "deck": deck, "trump": trump, "trump_card": trump_card,
                  "hands": hands, "table": [], "attacker": first, "defender": None, "took": False,
                  "passed": [], "out": [], "durak": None, "draw": False, "phase": "play", "limit": 6,
                  "discard": 0, "seq": 0, "log": [], "round_first": True}
        self.s["defender"] = self._next_active(first)
        self.s["limit"] = self._round_limit()
        self._log("Козырь — %s. Первым ходит %s (младший козырь)" % (trump_card, players[first])
                  if best is not None else "Козырь — %s. Первым ходит %s" % (trump_card, players[first]))

    # ── вспомогательное ─────────────────────────────────────────
    def _log(self, text):
        self.s["log"] = (self.s["log"] + [text])[-12:]

    def active(self):
        return [p for p in self.s["players"] if p not in self.s["out"]]

    def _next_active(self, idx):
        n = len(self.s["players"])
        for k in range(1, n + 1):
            j = (idx + k) % n
            if self.s["players"][j] not in self.s["out"]:
                return j
        return idx

    def _round_limit(self):
        d = self.s["players"][self.s["defender"]]
        return min(6, len(self.s["hands"][d]))

    def attacker_name(self):
        return self.s["players"][self.s["attacker"]]

    def defender_name(self):
        return self.s["players"][self.s["defender"]]

    def table_ranks(self):
        return {dk_rank(c) for pair in self.s["table"] for c in pair if c}

    def unbeaten(self):
        return [i for i, (a, d) in enumerate(self.s["table"]) if d is None]

    # ── что может игрок ─────────────────────────────────────────
    def legal(self, name):
        s = self.s
        res = {"attack": [], "defend": {}, "transfer": [], "take": False, "pass": False}
        if s["phase"] != "play" or name in s["out"] or name not in s["players"]:
            return res
        hand = s["hands"][name]
        defender = self.defender_name()
        if name == defender:
            if s["took"] or not s["table"]:
                return res
            for i in self.unbeaten():
                a = s["table"][i][0]
                res["defend"][i] = [c for c in hand if dk_can_beat(a, c, s["trump"])]
            res["take"] = bool(self.unbeaten())
            if s["mode"] == "perevodnoy" and s["table"] and all(d is None for _a, d in s["table"]):
                rank = dk_rank(s["table"][0][0])
                nxt = s["players"][self._next_active(s["defender"])]
                if all(dk_rank(a) == rank for a, _d in s["table"]) and nxt != name \
                        and len(s["hands"][nxt]) >= len(s["table"]) + 1:
                    res["transfer"] = [c for c in hand if dk_rank(c) == rank]
            return res
        # атакующие и подкидывающие
        if not s["table"]:
            if name == self.attacker_name():
                res["attack"] = list(hand)                      # заход любой картой
            return res
        can_add = (len(s["table"]) < s["limit"] and
                   len(self.unbeaten()) + 1 <= len(s["hands"][defender]))
        if can_add:
            ranks = self.table_ranks()
            res["attack"] = [c for c in hand if dk_rank(c) in ranks]
        all_beaten = not self.unbeaten()
        res["pass"] = (all_beaten or s["took"]) and name not in s["passed"]
        return res

    def _must_wait_for(self):
        """Кто из нападающих ещё может что-то подкинуть и не сказал «пас»."""
        s = self.s
        d = self.defender_name()
        return [p for p in self.active() if p != d and p not in s["passed"] and self.legal(p)["attack"]]

    # ── ход ─────────────────────────────────────────────────────
    def apply(self, name, act):
        """-> (ok, ошибка). act: {"type": ..., "card": ..., "target": i}."""
        s = self.s
        if s["phase"] != "play":
            return False, "игра окончена"
        lg = self.legal(name)
        t, card = act.get("type"), act.get("card")
        if t == "attack":
            if card not in lg["attack"]:
                return False, "так подкинуть нельзя"
            s["hands"][name].remove(card)
            s["table"].append([card, None])
            s["passed"] = []                                   # новая карта — остальные снова могут подкинуть
            self._log("%s: %s %s" % (name, "заходит" if len(s["table"]) == 1 else "подкидывает", card))
        elif t == "defend":
            i = act.get("target")
            if i not in lg["defend"] or card not in lg["defend"][i]:
                return False, "этой картой не покрыть"
            s["hands"][name].remove(card)
            s["table"][i][1] = card
            self._log("%s покрывает %s картой %s" % (name, s["table"][i][0], card))
        elif t == "transfer":
            if card not in lg["transfer"]:
                return False, "перевести нельзя"
            s["hands"][name].remove(card)
            s["table"].append([card, None])
            s["attacker"] = s["defender"]
            s["defender"] = self._next_active(s["defender"])
            s["limit"] = self._round_limit()
            s["passed"] = []
            self._log("%s переводит на %s" % (name, self.defender_name()))
        elif t == "take":
            if not lg["take"]:
                return False, "сейчас брать нечего"
            s["took"] = True
            s["passed"] = []
            self._log("%s берёт" % name)
        elif t == "pass":
            if not lg["pass"]:
                return False, "сейчас пасовать нельзя"
            s["passed"].append(name)
        else:
            return False, "неизвестный ход"
        s["seq"] += 1
        self._maybe_end_round()
        return True, ""

    def _maybe_end_round(self):
        s = self.s
        if not s["table"]:
            return
        defender = self.defender_name()
        beaten_all = not self.unbeaten()
        # защищающийся отбился и больше ничего не подкинуть / взял и все подкинули что хотели
        if (beaten_all or s["took"]) and not self._must_wait_for():
            self._end_round(took=s["took"])
        elif beaten_all and not s["hands"][defender]:
            self._end_round(took=False)

    def _end_round(self, took):
        s = self.s
        defender_idx = s["defender"]
        defender = self.defender_name()
        cards = [c for pair in s["table"] for c in pair if c]
        if took:
            s["hands"][defender].extend(cards)
            self._log("%s забирает %d карт" % (defender, len(cards)))
        else:
            s["discard"] += len(cards)
            self._log("Бито")
        s["table"] = []
        # добор: атакующий первым, остальные по кругу, защищающийся последним
        order = []
        idx = s["attacker"]
        for _ in range(len(s["players"])):
            p = s["players"][idx]
            if p not in s["out"] and p != defender and p not in order:
                order.append(p)
            idx = (idx + 1) % len(s["players"])
        order.append(defender)
        for p in order:
            while len(s["hands"][p]) < 6 and s["deck"]:
                s["hands"][p].append(s["deck"].pop(0))
        # кто вышел
        for p in s["players"]:
            if p not in s["out"] and not s["hands"][p] and not s["deck"]:
                s["out"].append(p)
                self._log("%s выходит из игры" % p)
        act = self.active()
        if len(act) <= 1:
            s["phase"] = "done"
            s["durak"] = act[0] if act else None
            s["draw"] = not act
            self._log("Ничья!" if not act else "Дурак — %s" % act[0])
            return
        # следующий ход
        if took:
            nxt = self._next_active(defender_idx)
        else:
            nxt = defender_idx if s["players"][defender_idx] not in s["out"] else self._next_active(defender_idx)
        s["attacker"] = nxt
        s["defender"] = self._next_active(nxt)
        s["took"] = False
        s["passed"] = []
        s["limit"] = self._round_limit()
        s["round_first"] = False

    # ── бот ─────────────────────────────────────────────────────
    def bot_move(self, name):
        """Простой бот: ходит младшими некозырными, бьёт минимально возможной, берёт, если нечем."""
        s = self.s
        lg = self.legal(name)
        key = dk_sort_key(s["trump"])
        deck_big = len(s["deck"]) > 6
        if lg["transfer"]:
            c = min(lg["transfer"], key=key)
            if dk_suit(c) != s["trump"] or not deck_big:
                return {"type": "transfer", "card": c}
        if lg["defend"]:
            for i, opts in sorted(lg["defend"].items()):
                if opts:
                    c = min(opts, key=key)
                    if deck_big and dk_suit(c) == s["trump"] and DK_RANK_V[dk_rank(c)] > 5 and len(s["table"]) <= 2:
                        return {"type": "take"}                # дорогим козырем рано не бьёмся
                    return {"type": "defend", "card": c, "target": i}
                return {"type": "take"}
        if lg["attack"]:
            opts = sorted(lg["attack"], key=key)
            c = opts[0]
            if not s["table"] or dk_suit(c) != s["trump"] or not deck_big:
                return {"type": "attack", "card": c}
        if lg["pass"]:
            return {"type": "pass"}
        return None

# ══════════════════════ Дурак: сеть через общую папку ══════════════════════
# Устройство (у каждого стола своя папка DURAK2_DIR\<id>\):
#   table.json        — описание стола; пишет ТОЛЬКО хозяин
#   state.json        — состояние партии; пишет ТОЛЬКО хозяин (атомарно)
#   join_<user>.json  — «я за столом»; пишет сам игрок
#   act_<user>.jsonl  — ходы игрока (дописываются); пишет сам игрок
# Хозяин читает ходы всех, проверяет по правилам (DurakEngine) и публикует
# состояние. У каждого файла ровно один писатель — затирать друг друга некому.
import os, json, time, re, random, uuid

DURAK2_DIR = r"\\RU-EKT-B1-PWS96\MAoS_Records\Durak2"
DURAK_STALE_SEC = 20.0          # хозяин не обновлял стол дольше — считаем, что он ушёл
DURAK_BOT_PREFIX = "🤖 "
# Эмодзи-насмешки: (ключ, эмодзи, подпись)
DURAK_TAUNTS = [("lol", "😂", "Ха-ха!"), ("clown", "🤡", "Клоун!"), ("smirk", "😏", "Ну-ну…"),
                ("bored", "🥱", "Скучно…"), ("chicken", "🐔", "Слабо?")]
DURAK_TAUNT_BY_KEY = {k: (e, t) for k, e, t in DURAK_TAUNTS}
DURAK_TAUNT_COOLDOWN = 1.5      # чаще от одного игрока хозяин не принимает


def _dk_safe(name):
    return re.sub(r'[\\/:*?"<>|\s]', "_", str(name))


def _dk_write_atomic(path, data):
    """Атомарная запись. На Windows подмена падает, если файл в этот момент читает
    другой игрок, — пробуем несколько раз с короткими паузами."""
    tmp = path + ".%s.tmp" % uuid.uuid4().hex[:6]
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    for attempt in range(10):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.03 * (attempt + 1))
    try:
        os.remove(tmp)
    except Exception:
        pass
    raise PermissionError("файл стола занят: %s" % path)


def _dk_read(path):
    """Чтение с повтором: в момент подмены файла хозяином он может быть занят."""
    for attempt in range(3):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return None
        except Exception:
            time.sleep(0.04)
    return None


def durak_list_tables(base=None):
    """-> (список открытых столов, ошибка)."""
    base = base or DURAK2_DIR
    out = []
    try:
        if not os.path.isdir(base):
            if not os.path.isdir(os.path.dirname(base)):
                return [], "нет доступа к общей папке"
            return [], ""
        now = time.time()
        for tid in os.listdir(base):
            t = _dk_read(os.path.join(base, tid, "table.json"))
            # совсем старые (брошенные час назад и раньше) не показываем; свежесть — в окне
            if not t or now - float(t.get("ts", 0)) > 3600 or t.get("status") in ("closed", "done"):
                continue
            out.append(t)
    except Exception as e:
        return out, str(e)
    out.sort(key=lambda t: -float(t.get("created", 0)))
    return out, ""


class DurakClient:
    """Игрок за столом (в том числе хозяин — он тоже ходит через свой файл ходов)."""

    def __init__(self, user, table_id, base=None):
        self.user, self.tid = user, table_id
        self.dir = os.path.join(base or DURAK2_DIR, table_id)
        self.n = 0

    def join(self):
        _dk_write_atomic(os.path.join(self.dir, "join_%s.json" % _dk_safe(self.user)), {"user": self.user, "ts": time.time()})

    def leave(self):
        for fn in ("join_%s.json" % _dk_safe(self.user),):
            try:
                os.remove(os.path.join(self.dir, fn))
            except Exception:
                pass

    def send(self, act):
        self.n += 1
        act = dict(act, n=self.n, id=uuid.uuid4().hex[:8])
        with open(os.path.join(self.dir, "act_%s.jsonl" % _dk_safe(self.user)), "a", encoding="utf-8") as f:
            f.write(json.dumps(act, ensure_ascii=False) + "\n")

    def read(self):
        """-> (стол, состояние) — что есть на шаре сейчас."""
        return _dk_read(os.path.join(self.dir, "table.json")), _dk_read(os.path.join(self.dir, "state.json"))


class DurakHost:
    """Хозяин стола: собирает игроков, ведёт партию, применяет ходы и публикует состояние.
    tick() вызывается периодически (в фоновом потоке); работает только с файлами."""

    def __init__(self, user, mode="podkidnoy", seats=2, base=None):
        self.base = base or DURAK2_DIR
        self.user, self.mode, self.seats = user, mode, max(2, min(4, int(seats)))
        self.tid = "%s_%s" % (time.strftime("%Y%m%d%H%M%S"), uuid.uuid4().hex[:4])
        self.dir = os.path.join(self.base, self.tid)
        os.makedirs(self.dir, exist_ok=True)
        self.players = [user]
        self.bots = []
        self.status = "waiting"
        self.engine = None
        self.cursor = {}            # сколько строк ходов уже прочитано у каждого
        self.chat = []
        self.created = time.time()
        self._last_pub = 0.0
        self._dirty = True
        self._bot_next = 0.0
        self.publish(force=True)

    # ── стол ────────────────────────────────────────────────────
    def table_info(self):
        return {"id": self.tid, "host": self.user, "mode": self.mode, "seats": self.seats,
                "players": list(self.players), "status": self.status, "ts": time.time(), "created": self.created}

    def add_bot(self):
        if self.status != "waiting" or len(self.players) >= self.seats:
            return False
        name = "%sБот %d" % (DURAK_BOT_PREFIX, len(self.bots) + 1)
        self.bots.append(name)
        self.players.append(name)
        self._dirty = True
        return True

    def start(self):
        if self.status != "waiting" or len(self.players) < 2:
            return False
        from_engine = DurakEngine(self.players, self.mode, seed=random.randrange(1 << 30))
        self.engine = from_engine
        self.status = "playing"
        self._dirty = True
        self._bot_next = time.monotonic() + 1.0
        return True

    def close(self):
        self.status = "closed"
        self.publish(force=True)

    # ── цикл ────────────────────────────────────────────────────
    def _read_joins(self):
        joined = set()
        for fn in os.listdir(self.dir):
            if fn.startswith("join_") and fn.endswith(".json"):
                j = _dk_read(os.path.join(self.dir, fn))
                if j and j.get("user"):
                    joined.add(j["user"])
        if self.status == "waiting":
            humans = [p for p in self.players if p not in self.bots and p != self.user]
            for p in humans:
                if p not in joined:
                    self.players.remove(p); self._dirty = True        # ушёл до начала
            for p in sorted(joined):
                if p not in self.players and len(self.players) < self.seats:
                    self.players.append(p); self._dirty = True

    def _read_actions(self):
        for fn in os.listdir(self.dir):
            if not (fn.startswith("act_") and fn.endswith(".jsonl")):
                continue
            path = os.path.join(self.dir, fn)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    lines = f.read().splitlines()
            except Exception:
                continue
            start = self.cursor.get(fn, 0)
            for line in lines[start:]:
                try:
                    act = json.loads(line)
                except Exception:
                    continue                 # строка ещё дописывается — прочитаем в следующий раз
                self.cursor[fn] = self.cursor.get(fn, 0) + 1
                self._apply_external(act)

    def _apply_external(self, act):
        user = act.get("user")
        if act.get("type") == "emote":
            key = act.get("key")
            last = getattr(self, "_emote_last", {})
            self._emote_last = last
            if key in DURAK_TAUNT_BY_KEY and user in self.players and time.monotonic() - last.get(user, -1e9) >= DURAK_TAUNT_COOLDOWN:
                last[user] = time.monotonic()
                emoji, phrase = DURAK_TAUNT_BY_KEY[key]
                self.chat = (self.chat + [{"user": user, "text": "%s %s" % (emoji, phrase), "emote": key,
                                           "ts": time.time()}])[-40:]
                self._dirty = True
            return
        if act.get("type") == "chat":
            text = str(act.get("text", ""))[:200].strip()
            if text and user in self.players:
                self.chat = (self.chat + [{"user": user, "text": text, "ts": time.time()}])[-40:]
                self._dirty = True
            return
        if self.status == "playing" and self.engine and user in self.players:
            ok, err = self.engine.apply(user, act)
            if ok:
                self._dirty = True
            if self.engine.s["phase"] == "done":
                self.status = "done"
                self._dirty = True

    def _bots_move(self):
        if self.status != "playing" or not self.bots or time.monotonic() < self._bot_next:
            return
        for b in self.bots:
            if b in self.engine.s["out"]:
                continue
            mv = self.engine.bot_move(b)
            if mv:
                self.engine.apply(b, mv)
                self._dirty = True
                self._bot_next = time.monotonic() + 0.7          # бот «думает», чтобы ход было видно
                if self.engine.s["phase"] == "done":
                    self.status = "done"
                return

    def tick(self):
        """Один цикл хозяина. -> снимок для отображения у хозяина."""
        try:
            self._read_joins()
            self._read_actions()
            self._bots_move()
        except Exception:
            pass
        self.publish()
        return self.table_info(), self.state_snapshot()

    def state_snapshot(self):
        # ВАЖНО: независимая копия. Движок меняет своё состояние на месте; если отдать
        # ссылку, окно сравнивает объект сам с собой (анимации не видят изменений), а
        # фоновый поток меняет его прямо во время отрисовки.
        return {"status": self.status, "ts": time.time(), "chat": list(self.chat), "players": list(self.players),
                "engine": json.loads(json.dumps(self.engine.s, ensure_ascii=False)) if self.engine else None}

    def publish(self, force=False):
        now = time.monotonic()           # интервал отметок — не по системным часам
        if not (force or self._dirty or now - self._last_pub > 2.0):
            return
        _dk_write_atomic(os.path.join(self.dir, "table.json"), self.table_info())
        _dk_write_atomic(os.path.join(self.dir, "state.json"), self.state_snapshot())
        self._last_pub, self._dirty = now, False

# ══════════════════════ Дурак: окно и стол ══════════════════════
class _DkTask(QObject):
    """Выполняет функцию в фоновом потоке (файлы на шаре не должны тормозить окно)."""
    result = pyqtSignal(object, str)

    def __init__(self, fn):
        super().__init__()
        self.fn = fn

    def run(self):
        try:
            self.result.emit(self.fn(), "")
        except Exception as e:
            self.result.emit(None, str(e))


_DK_RED = {"♥", "♦"}


def _dk_draw_card(p, r, card=None, face=True, hl=False, dim=False, sel=False):
    p.save()
    if sel:
        p.setPen(QPen(RawQColor("#22d3ee"), 3))
    elif hl:
        p.setPen(QPen(RawQColor("#fbbf24"), 2.5))
    else:
        p.setPen(QPen(RawQColor(15, 23, 42, 200), 1.2))
    if not face:
        p.setBrush(RawQColor("#1e3a8a")); p.drawRoundedRect(r, 6, 6)
        p.setPen(QPen(RawQColor(147, 197, 253, 90), 1))
        inner = r.adjusted(5, 5, -5, -5)
        p.setBrush(Qt.NoBrush); p.drawRoundedRect(inner, 4, 4)
        p.setClipRect(inner)                                   # штриховка только внутри рубашки
        k = 0
        while k < inner.width() + inner.height():
            p.drawLine(QPointF(inner.left() + k, inner.top()), QPointF(inner.left(), inner.top() + k))
            k += 7
        p.restore()
        return
    p.setBrush(RawQColor("#f8fafc") if not dim else RawQColor("#cbd5e1")); p.drawRoundedRect(r, 6, 6)
    col = RawQColor("#dc2626") if dk_suit(card) in _DK_RED else RawQColor("#0f172a")
    if dim:
        col = RawQColor(col.red(), col.green(), col.blue(), 140)
    p.setPen(col)
    f = QFont(); f.setBold(True); f.setPixelSize(max(10, int(r.height() * 0.19))); p.setFont(f)
    p.drawText(QRectF(r.left() + 4, r.top() + 2, r.width() * 0.6, r.height() * 0.25), Qt.AlignLeft | Qt.AlignTop, dk_rank(card))
    f2 = QFont(); f2.setPixelSize(max(10, int(r.height() * 0.17))); p.setFont(f2)
    p.drawText(QRectF(r.left() + 4, r.top() + r.height() * 0.2, r.width() * 0.5, r.height() * 0.22), Qt.AlignLeft | Qt.AlignTop, dk_suit(card))
    f3 = QFont(); f3.setPixelSize(int(r.height() * 0.42)); p.setFont(f3)
    p.drawText(r.adjusted(0, r.height() * 0.18, 0, 0), Qt.AlignCenter, dk_suit(card))
    p.restore()


class DurakTableView(QWidget):
    """Стол: соперники сверху, колода с козырем слева, карты на столе в центре, рука снизу.
    Перемещения карт анимируются: при каждом новом состоянии оно сравнивается с прошлым."""
    action = pyqtSignal(dict)
    ANIM_DUR = 0.38          # секунд на полёт карты
    ANIM_STEP = 0.07         # задержка между картами в группе

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(760, 440)
        self.setMouseTracking(True)
        self.state, self.me, self.sel, self.hover = None, None, None, None
        self.busy = False
        self._hand_rects, self._table_rects = [], []
        self.end_text = ""
        self._anims = []         # летящие карты
        self._hidden = set()     # карты, которые долетают — на месте их пока не рисуем
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(16)
        self._anim_timer.timeout.connect(self._anim_step)
        self._bubbles = []       # облачка чата и насмешки над игроками
        self._bubble_timer = QTimer(self)
        self._bubble_timer.setInterval(30)
        self._bubble_timer.timeout.connect(self._bubble_step)

    # ── геометрия (общая для рисования и анимаций) ─────────────────
    def _card_size(self):
        h = max(84, min(126, self.height() * 0.22))
        return h * 0.7, h

    def _geom(self, s):
        w, h = self.width(), self.height()
        cw, ch = self._card_size()
        g = {"cw": cw, "ch": ch}
        opps = [x for x in s["players"] if x != self.me]
        sw = w / max(1, len(opps))
        mini_w, mini_h = cw * 0.55, ch * 0.55
        g["opp"] = {name: QRectF(sw * (k + 0.5) - mini_w / 2, 14, mini_w, mini_h) for k, name in enumerate(opps)}
        g["opp_sw"] = sw
        dy = h * 0.42
        g["dy"] = dy
        g["deck"] = QRectF(14, dy - ch / 2, cw, ch)
        g["trump"] = QRectF(26 + ch * 0.28, dy - ch / 2 + 18, cw, ch)
        g["discard"] = QRectF(w + cw * 0.5, dy - ch / 2 - 30, cw, ch)        # сброс — за правый край стола
        # стол — между козырем (слева) и краем; сверху соперники, снизу подсказка и рука
        n = len(s["table"])
        left = 26 + ch * 1.13 + 18                     # правый край козыря, лежащего боком
        right = w - 14
        top = 14 + mini_h + 46
        bottom = h - ch - 52
        g["table"] = []
        g["tscale"] = 1.0
        if n:
            def fits(rows, sc):
                per = (n + rows - 1) // rows
                tcw, tch = cw * sc, ch * sc
                need_w = per * tcw * 1.45 + tcw * 0.25        # пара: карта + сдвинутая отбивающая
                need_h = rows * tch * 1.22 + (rows - 1) * 8
                return need_w <= right - left and need_h <= bottom - top
            rows, sc = 1, 1.0
            while not fits(rows, sc):
                if rows == 1 and n > 2:
                    rows = 2
                elif sc > 0.55:
                    sc -= 0.05
                else:
                    break
            per = (n + rows - 1) // rows
            tcw, tch = cw * sc, ch * sc
            step = tcw * 1.45
            block_h = rows * tch * 1.22 + (rows - 1) * 8
            y0 = top + max(0, (bottom - top - block_h) / 2)
            for i in range(n):
                row, col = divmod(i, per)
                in_row = min(per, n - row * per)
                row_w = in_row * step - (step - tcw) + tcw * 0.25
                x0 = left + max(0, (right - left - row_w) / 2)
                g["table"].append(QRectF(x0 + col * step, y0 + row * (tch * 1.22 + 8), tcw, tch))
            g["tscale"] = sc
        hand = sorted(s["hands"].get(self.me, []), key=dk_sort_key(s["trump"]))
        g["hand"] = {}
        if hand:
            step = min(cw * 0.75, (w - 40 - cw) / max(1, len(hand) - 1)) if len(hand) > 1 else 0
            x0 = w / 2 - (step * (len(hand) - 1) + cw) / 2
            for j, c in enumerate(hand):
                g["hand"][c] = QRectF(x0 + j * step, h - ch - 16, cw, ch)
        g["me"] = QRectF(w / 2 - cw / 2, h - ch - 16, cw, ch)
        g["hand_order"] = hand
        return g

    @staticmethod
    def _def_pose(r, cw=None, ch=None):
        """Где лежит отбивающая карта относительно атакующей (по размеру самой карты на столе)."""
        return r.translated(r.width() * 0.22, r.height() * 0.18), 12.0

    # ── состояние и анимации ───────────────────────────────────────
    def set_state(self, state, me):
        old, self.me = self.state, me
        if state is not None and state is old:
            return                                          # тот же объект — сравнивать не с чем
        self.state = state
        if self.sel and (not state or self.sel not in state["hands"].get(me, [])):
            self.sel = None
        if state and self.isVisible() and self.width() > 0:
            same_game = old is not None and old.get("trump_card") == state.get("trump_card") \
                and old.get("players") == state.get("players")
            if same_game and old.get("seq") != state.get("seq"):
                self._plan(old, state)
            elif not same_game and state.get("seq", 0) == 0:
                self._plan_deal(state)
        self.update()

    def _holder(self, s, card):
        for p, hand in s["hands"].items():
            if card in hand:
                return p
        return None

    def _src_rect(self, g, s, card):
        """Откуда летит карта, появившаяся на столе: из моей руки, от соперника или из колоды."""
        who = self._holder(s, card)
        if who == self.me and card in g["hand"]:
            return g["hand"][card], True
        if who in g["opp"]:
            r = g["opp"][who]
            return QRectF(r.center().x() - g["cw"] / 2, r.center().y() - g["ch"] / 2, g["cw"], g["ch"]), True
        return g["deck"], True

    def _add(self, card, face, src, dst, rot0=0.0, rot1=0.0, delay=0.0, fade=False, hide=True, scale1=1.0):
        self._anims.append({"card": card, "face": face, "src": QRectF(src), "dst": QRectF(dst), "rot0": rot0,
                            "rot1": rot1, "t0": time.time() + delay, "fade": fade, "scale1": scale1})
        if hide and card:
            self._hidden.add(card)

    def _plan(self, old, new):
        go, gn = self._geom(old), self._geom(new)
        cw, ch = gn["cw"], gn["ch"]
        old_on_table = {c for pr in old["table"] for c in pr if c}
        k = 0
        # 1) новые карты на столе: заход, подкидывание, перевод, отбой
        for i, (a, d) in enumerate(new["table"]):
            if i >= len(gn["table"]):
                break
            r = gn["table"][i]
            if a and a not in old_on_table:
                src, face = self._src_rect(go, old, a)
                self._add(a, face, src, r, delay=k * self.ANIM_STEP); k += 1
            if d and d not in old_on_table:
                src, face = self._src_rect(go, old, d)
                dst, rot = self._def_pose(r, cw, ch)
                self._add(d, face, src, dst, 0.0, rot, delay=k * self.ANIM_STEP); k += 1
        # 2) стол очищен: «бито» в сброс или карты к тому, кто взял
        took_cards = set()
        if old["table"] and not new["table"]:
            defender = old["players"][old["defender"]]
            on_table = [c for pr in old["table"] for c in pr if c]
            took = all(c in new["hands"].get(defender, []) for c in on_table)
            for i, (a, d) in enumerate(old["table"]):
                if i >= len(go["table"]):
                    break
                r = go["table"][i]
                for card, rot0, src in ((a, 0.0, r), (d, 12.0, self._def_pose(r, cw, ch)[0] if d else None)):
                    if not card:
                        continue
                    if took:
                        took_cards.add(card)
                        if defender == self.me:
                            dst = gn["hand"].get(card, gn["me"])
                            self._add(card, True, src, dst, rot0, 0.0, delay=k * 0.04)
                        else:
                            o = gn["opp"].get(defender, gn["deck"])
                            self._add(card, True, src, QRectF(o.center().x() - cw / 2, o.center().y() - ch / 2, cw, ch),
                                      rot0, 0.0, delay=k * 0.04, fade=True, hide=False, scale1=0.55)
                    else:
                        self._add(card, True, src, gn["discard"], rot0, rot0 + 35, delay=k * 0.04, fade=True, hide=False)
                    k += 1
        # 3) добор из колоды
        drawn = []
        for p in new["players"]:
            got = [c for c in new["hands"].get(p, []) if c not in old["hands"].get(p, []) and c not in took_cards]
            for c in got:
                drawn.append((p, c))
        base = k * 0.04 + (0.35 if (old["table"] and not new["table"]) else 0.0)
        for j, (p, c) in enumerate(drawn):
            src = go["deck"] if old["deck"] else go["trump"]
            if p == self.me:
                self._add(c, True, src, gn["hand"].get(c, gn["me"]), delay=base + j * self.ANIM_STEP)
            elif p in gn["opp"]:
                o = gn["opp"][p]
                self._add(None, False, src, o, delay=base + j * self.ANIM_STEP, hide=False)
        if self._anims and not self._anim_timer.isActive():
            self._anim_timer.start()

    def _plan_deal(self, s):
        """Раздача в начале партии: по карте каждому по кругу."""
        g = self._geom(s)
        k = 0
        for r in range(6):
            for p in s["players"]:
                hand = s["hands"].get(p, [])
                if r >= len(hand):
                    continue
                if p == self.me:
                    c = g["hand_order"][r] if r < len(g["hand_order"]) else hand[r]
                    self._add(c, True, g["deck"], g["hand"].get(c, g["me"]), delay=k * 0.05)
                elif p in g["opp"]:
                    self._add(None, False, g["deck"], g["opp"][p], delay=k * 0.05, hide=False)
                k += 1
        if self._anims and not self._anim_timer.isActive():
            self._anim_timer.start()

    def _anim_step(self):
        now = time.time()
        alive = []
        for a in self._anims:
            if now - a["t0"] < self.ANIM_DUR:
                alive.append(a)
            elif a["card"]:
                self._hidden.discard(a["card"])
        self._anims = alive
        if not alive:
            self._hidden.clear()
            self._anim_timer.stop()
        self.update()

    def animating(self):
        return bool(self._anims)

    # ── облачка чата и насмешки ────────────────────────────────────
    def show_bubble(self, user, text, emote=None):
        self._bubbles = [b for b in self._bubbles if b["user"] != user]     # у игрока одно облачко за раз
        life = 2.6 if emote else min(6.0, 3.0 + len(text) / 40.0)
        self._bubbles.append({"user": user, "text": text, "emote": emote, "t0": time.time(), "life": life})
        if not self._bubble_timer.isActive():
            self._bubble_timer.start()
        self.update()

    def _bubble_step(self):
        now = time.time()
        self._bubbles = [b for b in self._bubbles if now - b["t0"] < b["life"]]
        if not self._bubbles:
            self._bubble_timer.stop()
        self.update()

    def _bubble_anchor(self, g, user):
        """-> (точка, облачко ниже точки?) — у соперников под их картами, у себя над рукой."""
        if user in g["opp"]:
            r = g["opp"][user]
            return QPointF(r.center().x(), r.bottom() + 44), True
        if user == self.me:
            return QPointF(self.width() / 2, g["me"].top() - 34), False
        return QPointF(self.width() / 2, 40), True

    def _paint_bubbles(self, p, g):
        now = time.time()
        for b in self._bubbles:
            t = now - b["t0"]
            pop = min(1.0, t / 0.18)
            scale = 0.6 + 0.4 * (1 - (1 - pop) ** 2) + (0.08 * math.sin(min(1.0, t / 0.35) * math.pi) if b["emote"] else 0)
            alpha = 1.0 if t < b["life"] - 0.5 else max(0.0, (b["life"] - t) / 0.5)
            anchor, below = self._bubble_anchor(g, b["user"])
            p.save()
            p.setOpacity(alpha)
            p.translate(anchor.x(), anchor.y() - (t * 6 if b["emote"] else 0))
            p.scale(scale, scale)
            if b["emote"]:
                emoji, phrase = DURAK_TAUNT_BY_KEY.get(b["emote"], ("💬", ""))
                fe = QFont(); fe.setPixelSize(46); p.setFont(fe)
                y = 12 if below else -70
                p.setPen(RawQColor(0, 0, 0, 90)); p.drawText(QRectF(-58, y + 3, 120, 60), Qt.AlignCenter, emoji)
                p.setPen(RawQColor("#ffffff")); p.drawText(QRectF(-60, y, 120, 60), Qt.AlignCenter, emoji)
                fp = QFont(); fp.setBold(True); fp.setPixelSize(14); p.setFont(fp)
                path = QPainterPath(); path.addText(0, 0, fp, phrase)
                br = path.boundingRect()
                path.translate(-br.center().x(), y + 74)
                p.strokePath(path, QPen(RawQColor(0, 0, 0, 220), 3.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.fillPath(path, RawQColor("#fde68a"))
            else:
                f = QFont(); f.setPixelSize(13); p.setFont(f)
                fm = QFontMetrics(f)
                text = b["text"] if len(b["text"]) <= 140 else b["text"][:137] + "…"
                tr = fm.boundingRect(QRect(0, 0, 220, 400), Qt.TextWordWrap, text)
                bw, bh = max(60, tr.width() + 20), tr.height() + 30
                y = 12 if below else -bh - 12
                rect = QRectF(-bw / 2, y, bw, bh)
                p.setPen(QPen(RawQColor(15, 23, 42, 160), 1.2)); p.setBrush(RawQColor("#f8fafc"))
                tail = QPolygonF([QPointF(-8, 0 if below else -12), QPointF(8, 0 if below else -12),
                                  QPointF(0, 12 if below else 0)]) if not below else \
                    QPolygonF([QPointF(-8, 12), QPointF(8, 12), QPointF(0, 0)])
                p.drawRoundedRect(rect, 10, 10)
                p.setPen(Qt.NoPen); p.drawPolygon(tail)
                p.setPen(RawQColor("#2563eb"))
                fb = QFont(); fb.setBold(True); fb.setPixelSize(11); p.setFont(fb)
                p.drawText(QRectF(rect.left() + 10, rect.top() + 4, bw - 20, 16), Qt.AlignLeft, b["user"])
                p.setPen(RawQColor("#0f172a")); p.setFont(f)
                p.drawText(QRectF(rect.left() + 10, rect.top() + 20, bw - 20, bh - 24), Qt.TextWordWrap, text)
            p.restore()
        p.setOpacity(1.0)

    def legal(self):
        if not self.state or self.state.get("phase") != "play" or self.busy:
            return {"attack": [], "defend": {}, "transfer": [], "take": False, "pass": False}
        return DurakEngine(state=self.state).legal(self.me)

    # ── рисование ──────────────────────────────────────────────────
    def paintEvent(self, e):
        w, h = self.width(), self.height()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        grd = QRadialGradient(QPointF(w / 2, h / 2), max(w, h) * 0.7)
        grd.setColorAt(0, RawQColor("#166534")); grd.setColorAt(1, RawQColor("#052e16"))
        p.fillRect(0, 0, w, h, grd)
        s = self.state
        if not s:
            p.setPen(RawQColor("#bbf7d0")); p.drawText(self.rect(), Qt.AlignCenter, "Ожидание стола…")
            p.end(); return
        g = self._geom(s)
        cw, ch = g["cw"], g["ch"]
        eng = DurakEngine(state=s)
        att, dfn = eng.attacker_name(), eng.defender_name()
        f = QFont(); f.setBold(True); f.setPixelSize(13)
        # соперники
        sw = g["opp_sw"]
        for name, orr in g["opp"].items():
            cx = orr.center().x()
            n = len(s["hands"][name])
            fan = min(n, 8)
            x0 = cx - (orr.width() + (fan - 1) * 10) / 2
            for j in range(fan):
                _dk_draw_card(p, QRectF(x0 + j * 10, orr.top(), orr.width(), orr.height()), face=False)
            p.setFont(f)
            badge = " ⚔" if name == att and s["phase"] == "play" else (" 🛡" if name == dfn and s["phase"] == "play" else "")
            if name in s["out"]:
                badge = " ✓ вышел"
            elif name in s.get("passed", []):
                badge += " · пас"
            p.setPen(RawQColor("#fde68a") if name in (att, dfn) else RawQColor("#e2e8f0"))
            p.drawText(QRectF(cx - sw / 2, orr.bottom() + 6, sw, 20), Qt.AlignCenter, "%s%s" % (name, badge))
            p.setPen(RawQColor("#bbf7d0")); p.setFont(QFont())
            p.drawText(QRectF(cx - sw / 2, orr.bottom() + 24, sw, 16), Qt.AlignCenter, "карт: %d" % n)
        # колода и козырь
        tr = g["trump"]
        if s["deck"]:
            p.save(); p.translate(tr.center()); p.rotate(90); p.translate(-tr.center())
            _dk_draw_card(p, tr, s["trump_card"])
            p.restore()
        if len(s["deck"]) > 1:
            _dk_draw_card(p, g["deck"], face=False)
        p.setPen(RawQColor("#fde68a")); p.setFont(f)
        dy = g["dy"]
        p.drawText(QRectF(4, dy + ch / 2 + 22, cw + 30, 18), Qt.AlignCenter,
                   ("колода: %d" % len(s["deck"])) if s["deck"] else "колода пуста")
        p.drawText(QRectF(4, dy + ch / 2 + 40, cw + 30, 18), Qt.AlignCenter, "козырь %s" % s["trump"])
        # стол
        lg = self.legal()
        self._table_rects = []
        for i, (a, d) in enumerate(s["table"]):
            if i >= len(g["table"]):
                break
            r = g["table"][i]
            self._table_rects.append((i, r))
            if a not in self._hidden:
                target = self.sel is not None and self.sel in lg["defend"].get(i, [])
                _dk_draw_card(p, r, a, hl=target)
            if d and d not in self._hidden:
                dr, rot = self._def_pose(r)
                p.save(); p.translate(dr.center()); p.rotate(rot)
                _dk_draw_card(p, QRectF(-dr.width() / 2, -dr.height() / 2, dr.width(), dr.height()), d)
                p.restore()
        # подсказка
        p.setPen(RawQColor("#fef9c3")); p.setFont(f)
        p.drawText(QRectF(0, h - ch - 46, w, 20), Qt.AlignCenter, self._hint(s, eng, lg))
        # рука
        self._hand_rects = []
        playable = set(lg["attack"]) | set(lg["transfer"]) | {c for v in lg["defend"].values() for c in v}
        my_turn = bool(playable)
        for c in g["hand_order"]:
            base = g["hand"][c]
            lift = 14 if (c == self.hover and c in playable) or c == self.sel else 0
            r = base.translated(0, -lift)
            self._hand_rects.append((c, r))
            if c in self._hidden:
                continue
            _dk_draw_card(p, r, c, hl=c in playable, dim=my_turn and c not in playable, sel=c == self.sel)
        # летящие карты — поверх всего
        now = time.time()
        for a in self._anims:
            t = (now - a["t0"]) / self.ANIM_DUR
            if t < 0:
                continue                                        # ещё не стартовала (задержка в группе)
            t = min(1.0, t)
            k = 1 - (1 - t) ** 3                                 # плавное замедление в конце
            sc = 1.0 + (a["scale1"] - 1.0) * k
            cx = a["src"].center().x() + (a["dst"].center().x() - a["src"].center().x()) * k
            cy = a["src"].center().y() + (a["dst"].center().y() - a["src"].center().y()) * k
            ww = (a["src"].width() + (a["dst"].width() - a["src"].width()) * k) * sc
            hh = (a["src"].height() + (a["dst"].height() - a["src"].height()) * k) * sc
            p.save()
            p.setOpacity(1.0 - 0.85 * k if a["fade"] else 1.0)
            p.translate(cx, cy - math.sin(math.pi * t) * 18)        # лёгкая дуга полёта
            p.rotate(a["rot0"] + (a["rot1"] - a["rot0"]) * k)
            _dk_draw_card(p, QRectF(-ww / 2, -hh / 2, ww, hh), a["card"], face=a["face"] and bool(a["card"]))
            p.restore()
        p.setOpacity(1.0)
        self._paint_bubbles(p, g)
        # конец игры
        if self.end_text:
            p.fillRect(0, 0, w, h, RawQColor(0, 0, 0, 150))
            fb = QFont(); fb.setBold(True); fb.setPixelSize(26); p.setFont(fb); p.setPen(RawQColor("#fde68a"))
            p.drawText(QRectF(0, h * 0.3, w, 40), Qt.AlignCenter, self.end_text.split("\n")[0])
            p.setFont(f); p.setPen(RawQColor("#e2e8f0"))
            p.drawText(QRectF(0, h * 0.3 + 46, w, 120), Qt.AlignHCenter | Qt.AlignTop, "\n".join(self.end_text.split("\n")[1:]))
        p.end()

    def _hint(self, s, eng, lg):
        if s["phase"] != "play":
            return ""
        if self.busy:
            return "⏳ Ход отправлен…"
        if self.me in s["out"]:
            return "Ты вышел из игры — смотришь, кто останется дураком"
        att, dfn = eng.attacker_name(), eng.defender_name()
        if self.me == dfn:
            if s["took"]:
                return "Ты берёшь — ждём, пока подкинут"
            if lg["defend"]:
                t = "Отбивайся: щёлкни карту, которой бьёшь"
                if lg["transfer"]:
                    t += " · или переводи картой того же достоинства"
                return t
            return "Ждём, пока зайдут"
        if not s["table"] and self.me == att:
            return "Твой ход — заходи любой картой"
        if lg["attack"]:
            return "Можно подкинуть (подсвечены) или сказать «%s»" % ("Пас" if s["took"] else "Бито")
        if lg["pass"]:
            return "Подкинуть нечего — жми «%s»" % ("Пас" if s["took"] else "Бито")
        return "Ход: %s заходит, %s отбивается" % (att, dfn)

    def mouseMoveEvent(self, e):
        c = next((c for c, r in reversed(self._hand_rects) if r.contains(e.pos())), None)
        if c != self.hover:
            self.hover = c
            self.update()

    def mousePressEvent(self, e):
        if not self.state or self.busy:
            return
        lg = self.legal()
        hit = next((c for c, r in reversed(self._hand_rects) if r.contains(e.pos()) and c not in self._hidden), None)
        if hit:
            targets = [i for i, v in lg["defend"].items() if hit in v]
            if hit in lg["attack"]:
                self.action.emit({"type": "attack", "card": hit})
            elif len(targets) == 1 and hit not in lg["transfer"]:
                self.action.emit({"type": "defend", "card": hit, "target": targets[0]})
            elif hit in lg["transfer"] and not targets:
                self.action.emit({"type": "transfer", "card": hit})
            elif targets or hit in lg["transfer"]:
                self.sel = None if self.sel == hit else hit      # выбрать — потом щёлкнуть, что бить, или «Перевести»
            self.update()
            return
        for i, r in self._table_rects:
            if r.contains(e.pos()) and self.sel and self.sel in lg["defend"].get(i, []):
                self.action.emit({"type": "defend", "card": self.sel, "target": i})
                self.sel = None
                self.update()
                return


class DurakWindow(QWidget):
    """Дурак онлайн: столы на общей шаре, хозяин стола ведёт партию; можно с ботами."""

    MODES = [("podkidnoy", "Подкидной"), ("perevodnoy", "Переводной")]

    def __init__(self):
        super().__init__(None, Qt.Window)
        import getpass
        self.user = getpass.getuser()
        self.setWindowTitle("Дурак онлайн")
        self.resize(1000, 700)
        self.setStyleSheet("QWidget{background:#0f1117;color:#e2e8f0;}"
                           "QPushButton{background:#1e2130;border:1px solid #2d3748;border-radius:6px;color:#e2e8f0;"
                           "font-size:13px;font-weight:600;padding:6px 14px;}"
                           "QPushButton:hover{background:#2d3748;}QPushButton:disabled{color:#475569;}"
                           "QListWidget,QLineEdit,QComboBox,QSpinBox,QTextEdit{background:#161b27;border:1px solid #2d3748;"
                           "border-radius:6px;color:#e2e8f0;font-size:13px;padding:4px;}")
        self.host = self.client = None
        self.base = DURAK2_DIR
        self.table = self.st = None
        self._busy = False
        self._last_list = 0.0
        self._seq_seen = -1
        self._sent_at = 0.0
        self._chat_seen = 0
        lay = QVBoxLayout(self); lay.setContentsMargins(12, 12, 12, 12)
        self.stack = QStackedWidget(); lay.addWidget(self.stack)
        self.stack.addWidget(self._page_lobby())
        self.stack.addWidget(self._page_wait())
        self.stack.addWidget(self._page_game())
        self._hb_ts, self._hb_seen = None, time.monotonic()
        self._tbl_hb = {}            # лобби: id стола → (отметка хозяина, когда она последний раз менялась)
        self.timer = QTimer(self); self.timer.setInterval(350); self.timer.timeout.connect(self._tick)
        self.timer.start()

    # ── страницы ────────────────────────────────────────────────
    def _page_lobby(self):
        w = QWidget(); l = QVBoxLayout(w); l.setSpacing(10)
        t = QLabel("🃏  Дурак онлайн"); t.setStyleSheet("font-size:22px;font-weight:800;color:#fbbf24;")
        l.addWidget(t)
        l.addWidget(QLabel("Открытые столы (обновляются сами):"))
        self.lst = QListWidget(); self.lst.itemDoubleClicked.connect(lambda _i: self._join())
        l.addWidget(self.lst, 1)
        row = QHBoxLayout()
        self.mode_cb = QComboBox(); [self.mode_cb.addItem(t, k) for k, t in self.MODES]
        self.seats_sp = QSpinBox(); self.seats_sp.setRange(2, 4); self.seats_sp.setValue(2); self.seats_sp.setPrefix("мест: ")
        b_create = QPushButton("➕  Создать стол"); b_create.clicked.connect(self._create)
        b_join = QPushButton("🚪  Сесть за стол"); b_join.clicked.connect(self._join)
        self.bots_sp = QSpinBox(); self.bots_sp.setRange(1, 3); self.bots_sp.setValue(1); self.bots_sp.setPrefix("ботов: ")
        b_bot = QPushButton("🤖  Играть с ботами"); b_bot.clicked.connect(self._play_bots)
        for x in (self.mode_cb, self.seats_sp, b_create, b_join): row.addWidget(x)
        row.addStretch(); row.addWidget(self.bots_sp); row.addWidget(b_bot)
        l.addLayout(row)
        self.lobby_info = QLabel(""); self.lobby_info.setStyleSheet("color:#94a3b8;")
        l.addWidget(self.lobby_info)
        return w

    def _page_wait(self):
        w = QWidget(); l = QVBoxLayout(w); l.setSpacing(10)
        self.wait_title = QLabel(""); self.wait_title.setStyleSheet("font-size:18px;font-weight:800;color:#fbbf24;")
        l.addWidget(self.wait_title)
        self.wait_list = QListWidget(); l.addWidget(self.wait_list, 1)
        row = QHBoxLayout()
        self.b_addbot = QPushButton("🤖  Добавить бота"); self.b_addbot.clicked.connect(self._add_bot)
        self.b_start = QPushButton("▶  Начать игру"); self.b_start.clicked.connect(self._start)
        b_leave = QPushButton("🚪  Выйти"); b_leave.clicked.connect(self._leave)
        for x in (self.b_addbot, self.b_start): row.addWidget(x)
        row.addStretch(); row.addWidget(b_leave)
        l.addLayout(row)
        self.wait_info = QLabel(""); self.wait_info.setStyleSheet("color:#94a3b8;"); l.addWidget(self.wait_info)
        return w

    def _page_game(self):
        w = QWidget(); l = QHBoxLayout(w); l.setSpacing(10)
        left = QVBoxLayout()
        self.view = DurakTableView(); self.view.action.connect(self._send)
        left.addWidget(self.view, 1)
        row = QHBoxLayout()
        self.b_pass = QPushButton("Бито"); self.b_pass.clicked.connect(lambda: self._send({"type": "pass"}))
        self.b_take = QPushButton("Взять"); self.b_take.clicked.connect(lambda: self._send({"type": "take"}))
        self.b_transfer = QPushButton("↪  Перевести"); self.b_transfer.clicked.connect(self._transfer_selected)
        self.b_exit = QPushButton("🚪  Выйти из-за стола"); self.b_exit.clicked.connect(self._leave)
        for x in (self.b_pass, self.b_take, self.b_transfer): row.addWidget(x)
        row.addSpacing(14)
        self.taunt_btns = []
        for key, emoji, phrase in DURAK_TAUNTS:
            tb = QPushButton(emoji)
            tb.setFixedSize(40, 34)
            tb.setToolTip(phrase)
            tb.setStyleSheet("QPushButton{font-size:18px;padding:0;}")
            tb.clicked.connect(lambda _=False, k=key: self._send_emote(k))
            row.addWidget(tb)
            self.taunt_btns.append(tb)
        row.addStretch(); row.addWidget(self.b_exit)
        left.addLayout(row)
        l.addLayout(left, 1)
        right = QVBoxLayout()
        right.addWidget(QLabel("Ход игры"))
        self.log_box = QTextEdit(); self.log_box.setReadOnly(True); self.log_box.setFixedWidth(250)
        right.addWidget(self.log_box, 1)
        right.addWidget(QLabel("Чат"))
        self.chat_box = QTextEdit(); self.chat_box.setReadOnly(True); self.chat_box.setFixedWidth(250)
        right.addWidget(self.chat_box, 1)
        self.chat_in = QLineEdit(); self.chat_in.setPlaceholderText("Сообщение… (Enter)")
        self.chat_in.returnPressed.connect(self._send_chat)
        right.addWidget(self.chat_in)
        l.addLayout(right)
        return w

    # ── действия ────────────────────────────────────────────────
    def _run(self, fn, cb):
        task = _DkTask(fn)
        th = _SimpleWorkerThread(task)
        task.result.connect(cb)
        th.finished.connect(th.deleteLater)
        self._io_thread = th
        th.start()

    def _create(self, bots=0, base=None, auto_start=False):
        self.base = base or DURAK2_DIR
        mode = self.mode_cb.currentData()
        seats = (bots + 1) if auto_start else self.seats_sp.value()
        try:
            self.host = DurakHost(self.user, mode, seats, base=self.base)
        except Exception as e:
            self.lobby_info.setText("⚠️ Не удалось создать стол: %s" % e)
            return
        for _ in range(bots):
            self.host.add_bot()
        if auto_start:
            self.host.start()
        self.client = DurakClient(self.user, self.host.tid, base=self.base)
        self._hb_ts, self._hb_seen, self._lost_shown = None, time.monotonic(), False
        self.stack.setCurrentIndex(2 if auto_start else 1)

    def _play_bots(self):
        import tempfile
        self._create(bots=self.bots_sp.value(), base=os.path.join(tempfile.gettempdir(), "maos_durak"), auto_start=True)

    def _join(self):
        it = self.lst.currentItem()
        if not it:
            self.lobby_info.setText("Выбери стол в списке")
            return
        t = it.data(Qt.UserRole)
        self.base = DURAK2_DIR
        self.client = DurakClient(self.user, t["id"], base=self.base)
        self._hb_ts, self._hb_seen, self._lost_shown = None, time.monotonic(), False
        self.lobby_info.setText("⏳ Сажусь за стол…")
        self._run(self.client.join, lambda r, err: (self.lobby_info.setText("⚠️ %s" % err) if err else self.stack.setCurrentIndex(1)))

    def _add_bot(self):
        if self.host:
            self.host.add_bot()

    def _start(self):
        if self.host and not self.host.start():
            self.wait_info.setText("Нужно хотя бы 2 игрока (можно добавить бота)")

    def _leave(self):
        if self.host:
            h = self.host
            self._run(h.close, lambda r, e: None)
        elif self.client:
            c = self.client
            self._run(c.leave, lambda r, e: None)
        self.host = self.client = self.table = self.st = None
        self.view.end_text = ""
        self.view.set_state(None, None)
        self.log_box.clear(); self.chat_box.clear(); self._chat_seen = 0; self._chat_ready = False
        self.view._bubbles = []
        self.stack.setCurrentIndex(0)
        self._last_list = 0

    def _send(self, act):
        if not self.client or self.view.busy:
            return
        act = dict(act, user=self.user)
        self.view.busy = True
        self._sent_at = time.monotonic()
        c = self.client
        self._run(lambda: c.send(act), lambda r, err: self._on_sent(err))
        self.view.update()

    def _on_sent(self, err):
        if err:
            self.view.busy = False
            self.view.update()

    def _transfer_selected(self):
        if self.view.sel:
            self._send({"type": "transfer", "card": self.view.sel})
            self.view.sel = None

    def _send_emote(self, key):
        if not self.client:
            return
        c, act = self.client, {"type": "emote", "user": self.user, "key": key}
        self._run(lambda: c.send(act), lambda r, e: None)
        for b in self.taunt_btns:                      # небольшая пауза — без спама
            b.setEnabled(False)
        QTimer.singleShot(2000, lambda: [b.setEnabled(True) for b in self.taunt_btns])

    def _send_chat(self):
        text = self.chat_in.text().strip()
        if text and self.client:
            c, act = self.client, {"type": "chat", "user": self.user, "text": text}
            self._run(lambda: c.send(act), lambda r, e: None)
            self.chat_in.clear()

    # ── цикл ────────────────────────────────────────────────────
    def _tick(self):
        if self._busy:
            return
        page = self.stack.currentIndex()
        if page == 0:
            if time.monotonic() - self._last_list < 2.0:
                return
            self._last_list = time.monotonic()
            self._busy = True
            self._run(lambda: durak_list_tables(DURAK2_DIR), self._on_list)
            return
        if self.host:
            h = self.host
            self._busy = True
            self._run(h.tick, self._on_data)
        elif self.client:
            c = self.client
            self._busy = True
            self._run(c.read, self._on_data)

    def _on_list(self, res, err):
        self._busy = False
        if res is None:
            return
        tables, e2 = res
        now = time.monotonic()
        fresh = []
        for t in tables:
            prev = self._tbl_hb.get(t["id"])
            if prev is None or prev[0] != t.get("ts"):
                self._tbl_hb[t["id"]] = (t.get("ts"), now)
            if now - self._tbl_hb[t["id"]][1] <= DURAK_STALE_SEC + 5:
                fresh.append(t)
        tables = fresh
        cur = self.lst.currentItem().data(Qt.UserRole)["id"] if self.lst.currentItem() else None
        self.lst.clear()
        for t in tables:
            mode = dict(self.MODES).get(t.get("mode"), t.get("mode"))
            st = "ждёт игроков" if t.get("status") == "waiting" else "идёт игра"
            it = QListWidgetItem("♠  %s  ·  %s  ·  %d/%d  ·  %s  ·  %s" % (t.get("host"), mode, len(t.get("players", [])),
                                                                          t.get("seats", 2), st, ", ".join(t.get("players", []))))
            it.setData(Qt.UserRole, t)
            if t.get("status") != "waiting" or len(t.get("players", [])) >= t.get("seats", 2):
                it.setFlags(it.flags() & ~Qt.ItemIsEnabled)
            self.lst.addItem(it)
            if t["id"] == cur:
                self.lst.setCurrentItem(it)
        self.lobby_info.setText(("⚠️ Общая папка недоступна: %s. Можно играть с ботами." % e2) if e2 else
                                ("Столов: %d. Создай свой или сядь за открытый (двойной щелчок)." % len(tables)))

    def _on_data(self, res, err):
        self._busy = False
        if res is None or self.stack.currentIndex() == 0:
            return
        table, st = res
        now = time.monotonic()           # не системные часы: их может переставить синхронизация времени
        hb = (st or table or {}).get("ts")
        if hb is not None and hb != self._hb_ts:          # хозяин жив: его отметка обновилась
            self._hb_ts, self._hb_seen = hb, now
        if table is not None:
            self.table = table
        if st is not None:
            self.st = st
        table, st = self.table, self.st
        if table is None:                                 # ещё ни разу не прочитали — ждём
            return
        # По своим часам: сколько не видели обновлений от хозяина (часы на ПК могут расходиться,
        # а разовое неудачное чтение файла — не уход хозяина)
        lost = not self.host and now - self._hb_seen > DURAK_STALE_SEC
        closed = table.get("status") == "closed" or lost
        page = self.stack.currentIndex()
        if page == 1:
            if closed:
                self.wait_info.setText("❌ Хозяин стола закрыл стол или отключился")
                return
            mode = dict(self.MODES).get(table.get("mode"), table.get("mode"))
            self.wait_title.setText("Стол %s  ·  %s  ·  мест %d" % (table.get("host"), mode, table.get("seats", 2)))
            players = table.get("players", [])
            if [self.wait_list.item(i).text() for i in range(self.wait_list.count())] != players:
                self.wait_list.clear(); self.wait_list.addItems(players)
            is_host = self.host is not None
            self.b_addbot.setVisible(is_host); self.b_start.setVisible(is_host)
            self.b_addbot.setEnabled(is_host and len(players) < table.get("seats", 2))
            self.b_start.setEnabled(is_host and len(players) >= 2)
            if not is_host and self.user not in players:
                self.wait_info.setText("⏳ Ждём, пока хозяин посадит за стол…")
            else:
                self.wait_info.setText("Ждём игроков… Хозяин начинает игру." if not is_host else
                                       "Можно начинать, когда за столом от 2 игроков.")
            if table.get("status") == "playing" and st and st.get("engine"):
                if self.user in st["engine"]["players"]:
                    self.stack.setCurrentIndex(2)
                else:
                    self.wait_info.setText("Игра началась без тебя — мест не хватило")
            return
        # игра
        eng = (st or {}).get("engine")
        if closed and not self.view.end_text:
            self.view.end_text = "Хозяин стола вышел\nИгра прервана"
            self._lost_shown = True
        elif not closed and getattr(self, "_lost_shown", False):
            self.view.end_text = ""                     # связь вернулась — продолжаем
            self._lost_shown = False
        if eng:
            if eng["seq"] != self._seq_seen or time.monotonic() - self._sent_at > 3:
                self.view.busy = False
            self._seq_seen = eng["seq"]
            self.view.set_state(eng, self.user)
            self.log_box.setPlainText("\n".join(reversed(eng.get("log", []))))
            if eng["phase"] == "done" and not self.view.end_text:
                lines = ["Ничья!" if eng.get("draw") else "Дурак — %s" % eng.get("durak")]
                lines += ["%d. %s" % (i + 1, p) for i, p in enumerate(eng.get("out", []))]
                self.view.end_text = "\n".join(lines)
                self._finish_achv(eng)
            lg = self.view.legal()
            took = eng.get("took")
            self.b_pass.setText("Пас" if took else "Бито")
            self.b_pass.setEnabled(lg["pass"]); self.b_take.setEnabled(lg["take"])
            self.b_transfer.setVisible(eng.get("mode") == "perevodnoy")
            self.b_transfer.setEnabled(bool(self.view.sel and self.view.sel in lg["transfer"]))
            mine = bool(lg["attack"] or lg["defend"] or lg["transfer"] or lg["take"] or lg["pass"])
            if mine and not self.isActiveWindow():
                QApplication.alert(self, 2000)                 # мигнуть на панели задач — твой ход
        chat = (st or {}).get("chat", [])
        if not getattr(self, "_chat_ready", False):
            self._chat_seen, self._chat_ready = len(chat), True     # старые сообщения не всплывают
            if chat:
                self.chat_box.setPlainText("\n".join("%s: %s" % (c["user"], c["text"]) for c in chat[-30:]))
        if len(chat) != self._chat_seen:
            fresh = chat[self._chat_seen:] if len(chat) > self._chat_seen else chat[-1:]
            for msg in fresh[-3:]:
                self.view.show_bubble(msg.get("user", "?"), msg.get("text", ""), msg.get("emote"))
                if msg.get("user") != self.user and not self.isActiveWindow():
                    QApplication.alert(self, 1500)
            self._chat_seen = len(chat)
            self.chat_box.setPlainText("\n".join("%s: %s" % (c["user"], c["text"]) for c in chat[-30:]))
            self.chat_box.verticalScrollBar().setValue(self.chat_box.verticalScrollBar().maximum())
        self.view.update()

    def _finish_achv(self, eng):
        pass

    def closeEvent(self, e):
        self.timer.stop()
        if self.host:
            try:
                self.host.close()
            except Exception:
                pass
        elif self.client:
            try:
                self.client.leave()
            except Exception:
                pass
        super().closeEvent(e)


import math


def afk_fmt(n):
    """Компактная запись чисел: 1.5K, 2.3M ... до Dc, дальше 1.23e45."""
    n = float(n)
    if n != n:
        return "?"
    if n in (float("inf"), float("-inf")):
        return "∞" if n > 0 else "-∞"
    sign = "-" if n < 0 else ""
    n = abs(n)
    if n >= 1e36:
        return sign + ("%.2e" % n).replace("e+", "e")
    for suf, div in (("Dc", 1e33), ("No", 1e30), ("Oc", 1e27), ("Sp", 1e24), ("Sx", 1e21),
                     ("Qi", 1e18), ("Qa", 1e15), ("T", 1e12), ("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if n >= div:
            return sign + ("%.2f" % (n / div)).rstrip("0").rstrip(".") + suf
    if n < 10 and n != int(n):
        return sign + "%.1f" % n
    return sign + "%d" % int(n)

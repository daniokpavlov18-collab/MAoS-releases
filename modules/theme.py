# -*- coding: utf-8 -*-
"""
theme.py — темы MAoS (готовые палитры + фоны).

Как это устроено
-----------------
Весь интерфейс MAoS нарисован в цветах «Классики» (#1e2130, #2d3748,
#e2e8f0, акцент #3b82f6 …) — они вписаны прямо в стили виджетов.
Тема — это правило, как каждый такой цвет превратить в цвет темы
(сменить оттенок серого, акцент, для светлой — инвертировать яркость).

Перевод цветов делается в ОДНОМ месте — в момент, когда виджету задаётся
стиль (перехват QWidget.setStyleSheet). Поэтому тему получают и окна,
созданные позже, и виджеты, которым код заново ставит стиль. Исходный
(классический) стиль хранится у виджета, при смене темы всё открытое
переводится заново из исходника — без накопления ошибок.

Ещё переводятся: HTML-цвета в QLabel.setText и QColor("#...") в коде
отрисовки (main подменяет QColor на ThemedColor).

Фон окна: градиент темы, своя картинка/GIF или «живой» фон
(снег, звёзды, сияние, боке), окрашенный в цвета темы.
"""

import colorsys
import math
import os
import random
import re

from PyQt5.QtCore import Qt, QTimer, QPoint, QPointF, QRectF, QElapsedTimer
from PyQt5.QtGui import (
    QColor, QPixmap, QPainter, QLinearGradient, QRadialGradient, QBrush,
    QMovie, QImage, QPainterPath, QPen, QFont,
)
from PyQt5.QtWidgets import QWidget, QLabel, QApplication

# ══════════════════════════════════════════════════════════════════════
#  Темы
# ══════════════════════════════════════════════════════════════════════
#  nh/ns   — оттенок и множитель насыщенности «серых» (фоны, рамки, текст)
#  dk      — множитель яркости тёмных поверхностей (Угольная темнее)
#  acc     — акцентный цвет темы (вместо классического #3b82f6)
#  light   — светлая тема: яркость всех цветов инвертируется

THEMES = [
    {"id": "classic",  "name": "Классика",  "nh": None, "ns": 1.0,  "dk": 1.0,  "acc": "#3b82f6"},
    {"id": "graphite", "name": "Графит",    "nh": 225,  "ns": 0.25, "dk": 1.0,  "acc": "#6366f1"},
    {"id": "coal",     "name": "Угольная",  "nh": 30,   "ns": 0.0,  "dk": 0.65, "acc": "#f97316"},
    {"id": "midnight", "name": "Полночь",   "nh": 250,  "ns": 1.35, "dk": 1.0,  "acc": "#8b5cf6"},
    {"id": "ocean",    "name": "Океан",     "nh": 196,  "ns": 1.25, "dk": 1.0,  "acc": "#0ea5c6"},
    {"id": "forest",   "name": "Лес",       "nh": 150,  "ns": 0.85, "dk": 1.0,  "acc": "#10b981"},
    {"id": "bordo",    "name": "Бордо",     "nh": 348,  "ns": 1.1,  "dk": 1.0,  "acc": "#d6a243"},
    {"id": "pink",     "name": "Розовая",   "nh": 322,  "ns": 1.3,  "dk": 1.0,  "acc": "#ec4899"},
    {"id": "light",    "name": "Светлая",   "nh": 218,  "ns": 0.7,  "dk": 1.0,  "acc": "#2563eb", "light": True},
]
THEME_BY_ID = {t["id"]: t for t in THEMES}
DEFAULT_THEME = "classic"

# Фоны окна
BACKGROUNDS = [
    ("none",   "Без анимации"),
    ("snow",   "❄  Снегопад"),
    ("stars",  "✨  Звёзды"),
    ("aurora", "🌌  Сияние"),
    ("bokeh",  "🫧  Боке"),
    ("image",  "🖼  Своя картинка"),
]
LIVE_BGS = ("snow", "stars", "aurora", "bokeh")

DEFAULT_CFG = {
    "theme":           DEFAULT_THEME,
    "bg_mode":         "none",
    "bg_image":        "",
    "overlay_opacity": 60,
}

# Классический акцент — в коде MAoS он везде как «#3b82f6»; тема сама
# переводит его в свой. Оставлено для старого кода, читающего config["accent"].
ACCENT = "#3b82f6"
ACCENT_PRESETS = {"Акцент темы": ACCENT}   # совместимость со старым импортом


def migrate_config(cfg: dict) -> dict:
    """Переводит настройки старой системы тем (accent/bg1/bg2) в новую."""
    out = dict(cfg)
    if out.get("theme") not in THEME_BY_ID:
        acc = str(out.get("accent", "")).lower()
        bg1 = str(out.get("bg1", "")).lower()
        guess = DEFAULT_THEME
        if acc in ("#ec4899",) or bg1 in ("#180810",):
            guess = "pink"
        elif acc in ("#8b5cf6",) or bg1 in ("#05050f", "#100818"):
            guess = "midnight"
        elif acc in ("#22c55e",) or bg1 in ("#051208",):
            guess = "forest"
        elif acc in ("#06b6d4",) or bg1 in ("#041214", "#020818"):
            guess = "ocean"
        elif bg1 in ("#0a0a0a",):
            guess = "coal"
        elif bg1 in ("#111115",):
            guess = "graphite"
        elif bg1 in ("#180505",):
            guess = "bordo"
        elif bg1 in ("#f8fafc", "#ffffff", "#eff6ff", "#f1f5f9", "#faf5ff", "#f0fdf4"):
            guess = "light"
        out["theme"] = guess
    if out.get("bg_mode") not in [b[0] for b in BACKGROUNDS]:
        out["bg_mode"] = "image" if out.get("bg_image") else "none"
    out.setdefault("bg_image", "")
    out.setdefault("overlay_opacity", 60)
    # Старые ключи больше не используются — акцент всегда «классический»,
    # тема переводит его сама.
    out["accent"] = ACCENT
    for k in ("bg1", "bg2", "bg_fit"):
        out.pop(k, None)
    return out


# ══════════════════════════════════════════════════════════════════════
#  Перевод цветов
# ══════════════════════════════════════════════════════════════════════

def _clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def _rel_lum(rgb):
    def lin(v):
        v /= 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = rgb
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def _contrast(a, b):
    la, lb = _rel_lum(a), _rel_lum(b)
    if la < lb:
        la, lb = lb, la
    return (la + 0.05) / (lb + 0.05)


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(round(_clamp(c, 0, 255))) for c in rgb)


def _parse_hex(s):
    s = s.lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))


class Palette:
    """Перевод «классических» цветов в цвета одной темы."""

    def __init__(self, theme_id):
        t = THEME_BY_ID.get(theme_id) or THEME_BY_ID[DEFAULT_THEME]
        self.t = t
        self.id = t["id"]
        self.name = t["name"]
        self.light = bool(t.get("light"))
        self.identity = t["nh"] is None
        self._cache = {}
        self._css_cache = {}
        # Ключевые цвета темы (для фона окна, превью, живых фонов)
        self.bg1 = self.rgb((0x0f, 0x11, 0x17))
        self.bg2 = self.rgb((0x16, 0x1b, 0x27))
        self.card = self.rgb((0x1e, 0x21, 0x30))
        self.border = self.rgb((0x2d, 0x37, 0x48))
        self.text = self.rgb((0xe2, 0xe8, 0xf0))
        self.muted = self.rgb((0x94, 0xa3, 0xb8))
        self.accent = self.rgb((0x3b, 0x82, 0xf6))
        self.accent2 = self.rgb((0x60, 0xa5, 0xfa))
        # Тёмный цвет текста для светлой темы / светлых подложек
        self.ink = self.rgb((0xf1, 0xf5, 0xf9)) if self.light else (15, 17, 23)
        self.min_contrast = 2.6 if self.light else 2.0

    # ── классификация «классического» цвета ─────────────────────────
    @staticmethod
    def _kind(h, l, s):
        """'white' / 'black' / 'neutral' / 'accent' / 'other'."""
        if l >= 0.985:
            return "white"
        if l <= 0.015:
            return "black"
        hd = h * 360.0
        if s < 0.12:
            return "neutral"
        if 200 <= hd <= 240 and (s < 0.40 or l < 0.16):
            return "neutral"
        if 205 <= hd <= 232 and s >= 0.40:
            return "accent"
        return "other"

    def rgb(self, rgb, overlay=False):
        """Перевод одного цвета. overlay=True — для полупрозрачных
        подсветок rgba(255,255,255,a): в светлой теме они темнеют."""
        key = (rgb, overlay)
        hit = self._cache.get(key)
        if hit is not None:
            return hit
        res = self._map(rgb, overlay)
        self._cache[key] = res
        return res

    def _map(self, rgb, overlay):
        if self.identity:
            return tuple(rgb)
        t = self.t
        r, g, b = (c / 255.0 for c in rgb)
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        kind = self._kind(h, l, s)
        if kind == "white":
            if self.light and overlay:
                return (15, 23, 42)
            return tuple(rgb)
        if kind == "black":
            return tuple(rgb)

        if kind == "neutral":
            nh = t["nh"] / 360.0
            ns = s * t["ns"]
            if l > 0.55:                       # светлый текст — почти без цвета
                ns = min(ns, 0.22)
            ns = min(ns, 0.65)
            if self.light:
                # фон (.075) → .84, текст (.91) → .20: светло-серая, не белая
                l2 = _clamp(0.897 - 0.766 * l, 0.08, 0.90)
                ns = min(ns, 0.30)
            else:
                l2 = l * t["dk"] if l < 0.30 else l
            r2, g2, b2 = colorsys.hls_to_rgb(nh, l2, ns)
            return (r2 * 255, g2 * 255, b2 * 255)

        if kind == "accent":
            # Оттенки акцента (#2563eb, #60a5fa, #1e3a5f …) строятся от
            # акцента темы с тем же сдвигом яркости, что и у классики.
            ar, ag, ab = (c / 255.0 for c in _parse_hex(t["acc"]))
            ah, al, as_ = colorsys.rgb_to_hls(ar, ag, ab)
            bh, bl, bs = 217 / 360.0, 0.598, 0.91           # классический #3b82f6
            h2 = (ah + (h - bh)) % 1.0
            s2 = _clamp(s * as_ / bs)
            if self.light:
                l2 = _clamp(1.0 - l + (al - (1.0 - bl)), 0.16, 0.88)
            else:
                l2 = _clamp(l + (al - bl), 0.08, 0.92)
            r2, g2, b2 = colorsys.hls_to_rgb(h2, l2, s2)
            return (r2 * 255, g2 * 255, b2 * 255)

        # статусные и прочие цвета: в тёмных темах не трогаем
        if self.light:
            # Тёмные подложки статусов → светлые, светлый текст статусов →
            # тёмный. Яркие средние цвета (кнопки, значки) оставляем.
            if l < 0.28 or l > 0.68:
                l2 = _clamp(1.0 - l, 0.20, 0.88)
                r2, g2, b2 = colorsys.hls_to_rgb(h, l2, s)
                return (r2 * 255, g2 * 255, b2 * 255)
        return tuple(rgb)

    def hex(self, s):
        """'#rrggbb' / '#rgb' → цвет темы '#rrggbb'."""
        try:
            return _hex(self.rgb(_parse_hex(s)))
        except Exception:
            return s

    # ── перевод QSS ──────────────────────────────────────────────────
    _HEX_RE = re.compile(r"#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-fA-F])")
    _RGBA_RE = re.compile(
        r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([0-9.]+%?)\s*)?\)")

    def _sub_hex(self, m):
        v = m.group(1)
        if len(v) == 8:
            # Qt читает #AARRGGBB — переводим только RGB-часть
            return "#" + v[:2] + self.hex("#" + v[2:])[1:]
        return self.hex("#" + v)

    def _sub_rgba(self, m):
        r, g, b = int(m.group(1)), int(m.group(2)), int(m.group(3))
        a = m.group(4)
        overlay = a is not None and (r, g, b) == (255, 255, 255)
        r2, g2, b2 = (int(round(c)) for c in self.rgb((r, g, b), overlay=overlay))
        if a is None:
            return "rgb(%d,%d,%d)" % (r2, g2, b2)
        return "rgba(%d,%d,%d,%s)" % (r2, g2, b2, a)

    def map_text(self, text):
        """Перевод цветов в произвольном тексте (QSS или HTML)."""
        if not text or self.identity:
            return text
        text = self._HEX_RE.sub(self._sub_hex, text)
        if "rgb" in text:
            text = self._RGBA_RE.sub(self._sub_rgba, text)
        return text

    def css(self, text, scale=1.0):
        """Полный перевод стиля виджета: цвета + контраст + масштаб шрифта."""
        if not text:
            return text
        key = (text, scale)
        hit = self._css_cache.get(key)
        if hit is not None:
            return hit
        out = self.map_text(text)
        if not self.identity:            # Классика — ровно как задумано
            try:
                out = self._fix_contrast(out)
            except Exception:
                pass
        out = scale_font_sizes(out, scale)
        if len(self._css_cache) > 6000:
            self._css_cache.clear()
        self._css_cache[key] = out
        return out

    # ── контраст ─────────────────────────────────────────────────────
    _BLOCK_RE = re.compile(r"([^{}]*)\{([^{}]*)\}")
    _COLOR_RE = re.compile(r"(?<![-\w])color\s*:\s*(#[0-9a-fA-F]{3,6}\b|rgba?\([^)]*\)|white|black)",
                           re.IGNORECASE)
    _BG_RE = re.compile(r"background(?:-color)?\s*:\s*([^;}]+)", re.IGNORECASE)
    _ANY_COLOR_RE = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b|rgba?\([^)]*\)")

    def _color_val(self, s):
        """Строка цвета → ((r,g,b), alpha) или None."""
        s = s.strip()
        if s.lower() == "white":
            return (255, 255, 255), 1.0
        if s.lower() == "black":
            return (0, 0, 0), 1.0
        if s.startswith("#"):
            v = s[1:]
            if len(v) not in (3, 6):
                return None
            return _parse_hex(v), 1.0
        m = self._RGBA_RE.match(s)
        if m:
            a = m.group(4)
            if a is None:
                alpha = 1.0
            elif a.endswith("%"):
                alpha = float(a[:-1]) / 100.0
            else:
                alpha = float(a)
                if alpha > 1:
                    alpha /= 255.0
            return (int(m.group(1)), int(m.group(2)), int(m.group(3))), alpha
        return None

    def _bg_of(self, body):
        """Цвет фона блока (с учётом полупрозрачности) или None."""
        m = self._BG_RE.search(body)
        if not m:
            return None
        val = m.group(1).strip()
        if val.lower().startswith("transparent") or val.lower() == "none":
            return None
        if "gradient" in val:
            cols = self._ANY_COLOR_RE.findall(val)
            if not cols:
                return None
            parsed = [self._color_val(c) for c in cols]
            parsed = [p for p in parsed if p]
            if not parsed:
                return None
            rgb = tuple(sum(p[0][i] for p in parsed) / len(parsed) for i in range(3))
            alpha = sum(p[1] for p in parsed) / len(parsed)
        else:
            c = self._ANY_COLOR_RE.search(val)
            if not c:
                return None
            p = self._color_val(c.group(0))
            if not p:
                return None
            rgb, alpha = p
        if alpha < 0.999:
            base = self.bg1
            rgb = tuple(rgb[i] * alpha + base[i] * (1 - alpha) for i in range(3))
        return rgb

    def _fix_color(self, col_str, bg):
        p = self._color_val(col_str)
        if not p:
            return col_str
        fg, alpha = p
        if alpha < 0.5:
            return col_str
        if _contrast(fg, bg) >= self.min_contrast:
            return col_str
        # Подбираем: сдвигаем яркость текста от фона, сохраняя оттенок
        r, g, b = (c / 255.0 for c in fg)
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        bg_light = _rel_lum(bg) > 0.18
        if s < 0.15:
            # белый/серый текст — просто берём тёмный текст темы (или белый)
            ink = self.ink if self.light else (15, 17, 23)
            return _hex(ink if bg_light else (255, 255, 255))
        best = None
        for step in range(1, 21):
            l2 = l - step * 0.05 if bg_light else l + step * 0.05
            l2 = _clamp(l2)
            cand = tuple(v * 255 for v in colorsys.hls_to_rgb(h, l2, s))
            if _contrast(cand, bg) >= 4.5:
                best = cand
                break
        if best is None:
            best = (15, 17, 23) if bg_light else (255, 255, 255)
        return _hex(best)

    def _fix_contrast(self, css):
        if "color" not in css:
            return css
        theme_bg = self.bg1
        # В тёмных темах правим только текст на явно заданной подложке
        # (например, белый текст на золотой кнопке «Бордо»); приглушённые
        # подписи на общем фоне остаются как задуманы.
        if "{" not in css:
            bg = self._bg_of(css) or (theme_bg if self.light else None)
            if bg is None:
                return css
            return self._COLOR_RE.sub(
                lambda m: m.group(0).replace(m.group(1), self._fix_color(m.group(1), bg)), css)

        base_bgs = {}
        out = []
        pos = 0
        for m in self._BLOCK_RE.finditer(css):
            sel, body = m.group(1), m.group(2)
            sel_key = sel.strip()
            root = re.split(r"[:]{1,2}(?=[a-z])", sel_key, maxsplit=1)[0].strip() if sel_key else ""
            bg = self._bg_of(body)
            if bg is not None and root == sel_key:
                base_bgs[root] = bg
            eff = bg or base_bgs.get(root) or (theme_bg if self.light else None)
            if eff is None:
                out.append(css[pos:m.end(2)])
                pos = m.end(2)
                continue
            new_body = self._COLOR_RE.sub(
                lambda mm: mm.group(0).replace(mm.group(1), self._fix_color(mm.group(1), eff)), body)
            out.append(css[pos:m.start(2)])
            out.append(new_body)
            pos = m.end(2)
        out.append(css[pos:])
        return "".join(out)


_FONT_SIZE_RE = re.compile(r"font-size\s*:\s*(\d+(?:\.\d+)?)px", re.IGNORECASE)


def scale_font_sizes(css_text: str, scale: float) -> str:
    """Масштабирует font-size:Npx (настройка «Масштаб интерфейса»)."""
    if not css_text or abs(scale - 1.0) < 0.001:
        return css_text

    def _repl(m):
        return "font-size:%dpx" % max(6, round(float(m.group(1)) * scale))
    return _FONT_SIZE_RE.sub(_repl, css_text)


# ══════════════════════════════════════════════════════════════════════
#  Текущая тема и перехват стилей
# ══════════════════════════════════════════════════════════════════════

_CUR = Palette(DEFAULT_THEME)
_SCALE = 1.0
_HOOKED = False
_ORIG_SET_SS = QWidget.setStyleSheet
_ORIG_GET_SS = QWidget.styleSheet
_ORIG_SET_TEXT = QLabel.setText
_ORIG_GET_TEXT = QLabel.text
_ORIG_LABEL_INIT = QLabel.__init__
_PROP_SS = "_maos_ss"
_PROP_TXT = "_maos_txt"
_PROP_TXT_OUT = "_maos_txt_out"


def current() -> Palette:
    return _CUR


def palette_for(theme_id) -> Palette:
    return Palette(theme_id)


def color(hex_str) -> QColor:
    """QColor «классического» цвета в текущей теме."""
    return QColor(_CUR.hex(hex_str))


def _set_ss(self, ss):
    try:
        ss = ss or ""
        if not ss:
            self.setProperty(_PROP_SS, None)
            _ORIG_SET_SS(self, "")
            return
        self.setProperty(_PROP_SS, ss)
        _ORIG_SET_SS(self, _CUR.css(ss, _SCALE))
    except RuntimeError:
        pass


def _get_ss(self):
    orig = self.property(_PROP_SS)
    if orig is not None:
        return orig
    return _ORIG_GET_SS(self)


def _set_text(self, text):
    try:
        if text and "#" in text and "<" in text and not _CUR.identity:
            out = _CUR.map_text(text)
            if out != text:
                self.setProperty(_PROP_TXT, text)
                self.setProperty(_PROP_TXT_OUT, out)
                _ORIG_SET_TEXT(self, out)
                return
        if self.property(_PROP_TXT) is not None:
            self.setProperty(_PROP_TXT, None)
            self.setProperty(_PROP_TXT_OUT, None)
        _ORIG_SET_TEXT(self, text)
    except RuntimeError:
        pass


def _get_text(self):
    t = _ORIG_GET_TEXT(self)
    orig = self.property(_PROP_TXT)
    if orig is not None and t == self.property(_PROP_TXT_OUT):
        return orig
    return t


def _label_init(self, *args, **kwargs):
    _ORIG_LABEL_INIT(self, *args, **kwargs)
    # QLabel("<span style='color:#…'>…") — текст из конструктора тоже
    # переводим (конструктор не вызывает setText из Python).
    if args and isinstance(args[0], str) and "#" in args[0] and "<" in args[0]:
        _set_text(self, args[0])


def install_hooks():
    """Включает перевод стилей/цветов. Вызывать один раз, до создания окон."""
    global _HOOKED
    if _HOOKED:
        return
    QWidget.setStyleSheet = _set_ss
    QWidget.styleSheet = _get_ss
    QLabel.setText = _set_text
    QLabel.text = _get_text
    QLabel.__init__ = _label_init
    _HOOKED = True


def set_theme(theme_id, scale=None):
    """Меняет текущую тему и переводит все уже созданные виджеты."""
    global _CUR, _SCALE
    if scale is not None:
        _SCALE = max(0.5, min(2.0, float(scale)))
    if theme_id != _CUR.id:
        _CUR = Palette(theme_id)
    app = QApplication.instance()
    if app is None:
        return
    widgets = app.allWidgets()
    tops = [w for w in app.topLevelWidgets() if w.isVisible()]
    for w in tops:
        w.setUpdatesEnabled(False)
    try:
        for w in widgets:
            try:
                orig = w.property(_PROP_SS)
                if orig:
                    new = _CUR.css(orig, _SCALE)
                    if new != _ORIG_GET_SS(w):
                        _ORIG_SET_SS(w, new)
                if isinstance(w, QLabel):
                    t_orig = w.property(_PROP_TXT)
                    if t_orig is not None:
                        _set_text(w, t_orig)
            except RuntimeError:
                continue
    finally:
        for w in tops:
            try:
                w.setUpdatesEnabled(True)
                w.update()
            except RuntimeError:
                pass


class ThemedColor(QColor):
    """QColor, который переводит «классические» строки цвета в тему.
    main подменяет им QColor — цвета в paintEvent и у ячеек таблиц
    берутся из текущей темы."""

    def __init__(self, *args):
        if args and isinstance(args[0], str) and not _CUR.identity:
            s = args[0]
            if s.startswith("#") and len(s) in (4, 7):
                if _CUR.light and s.lower() in ("#fff", "#ffffff"):
                    s = _hex(_CUR.ink)
                else:
                    s = _CUR.hex(s)
                args = (s,) + tuple(args[1:])
        super().__init__(*args)


# ══════════════════════════════════════════════════════════════════════
#  Глобальный стиль главного окна (в классических цветах — переводится)
# ══════════════════════════════════════════════════════════════════════

BASE_STYLESHEET = """
QMainWindow, QWidget { background:transparent; color:#f1f5f9; font-family:'Segoe UI'; }

QWidget#titlebar  { background:rgba(22,27,39,0.82); border-bottom:1px solid #2d3748; }
QWidget#sidebar   { background:rgba(15,17,23,0.35); }

QPushButton#tbBtn            { background:#161b27; border:none; color:#cbd5e1; font-size:14px; border-radius:6px; }
QPushButton#tbBtn:hover      { background:#2d3748; color:#ffffff; }
QPushButton#tbBtnClose       { background:#161b27; border:none; color:#cbd5e1; font-size:13px; border-radius:6px; }
QPushButton#tbBtnClose:hover { background:#ef4444; color:#ffffff; }
QPushButton#sipBtn           { background:#14532d; border:1px solid #22c55e; color:#86efac; font-size:11px; font-weight:700; border-radius:6px; padding:2px 10px; }
QPushButton#sipBtn:hover     { background:#166534; }

QFrame#card { background:rgba(30,33,48,0.55); border-radius:0px; padding:4px; }

QLineEdit        { background:rgba(10,13,20,0.70); border:1px solid #2d3748; border-radius:8px; padding:6px 12px; color:#ffffff; font-size:14px; }
QLineEdit:focus  { border:1px solid #3b82f6; }

QPushButton          { background:#161b27; border:none; border-radius:8px; color:#cbd5e1; font-size:13px; font-weight:600; padding:6px 14px; }
QPushButton:hover    { background:#2d3748; color:#ffffff; }
QPushButton:pressed  { background:#3b82f6; color:#ffffff; }
QPushButton:disabled { background:rgba(30,33,48,0.45); color:#475569; }

QLabel { color:#f1f5f9; background:transparent; }

QTextEdit          { background:rgba(10,13,20,0.80); border:1px solid #2d3748; border-radius:0px; color:#cbd5e1; font-family:'Consolas','Courier New'; font-size:12px; padding:8px; }

QTreeWidget                { background:rgba(10,13,20,0.80); border:1px solid #2d3748; color:#f1f5f9; font-size:13px; alternate-background-color:rgba(30,33,48,0.55); }
QTreeWidget::item          { padding:5px 4px; color:#f1f5f9; background:transparent; }
QTreeWidget::item:selected { background:#3b82f6; color:#ffffff; }
QHeaderView::section       { background:#161b27; color:#cbd5e1; padding:6px; border:none; border-bottom:1px solid #2d3748; font-size:12px; font-weight:600; }

QScrollBar:vertical          { background:rgba(30,33,48,0.50); width:6px; border-radius:3px; }
QScrollBar::handle:vertical  { background:#475569; border-radius:3px; min-height:24px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height:0px; }
QScrollBar:horizontal         { background:rgba(30,33,48,0.50); height:6px; border-radius:3px; }
QScrollBar::handle:horizontal { background:#475569; border-radius:3px; min-width:24px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width:0px; }
QScrollArea { border:none; background:transparent; }

QTabWidget::pane      { border:1px solid #2d3748; background:rgba(30,33,48,0.45); padding:8px; }
QTabBar::tab          { background:#161b27; color:#cbd5e1; padding:6px 20px; margin-right:4px; font-size:12px; min-width:120px; }
QTabBar::tab:selected { background:#3b82f6; color:#ffffff; font-weight:700; }
QTabBar::tab:hover    { background:#2d3748; color:#ffffff; }

QStackedWidget { background:transparent; }
QScrollArea > QWidget > QWidget { background:transparent; }

QComboBox                   { background:#1e2130; border:1px solid #2d3748; border-radius:6px; padding:2px 10px; color:#cbd5e1; font-size:12px; }
QComboBox:hover             { border-color:#3b82f6; }
QComboBox QAbstractItemView { background:#1e2130; color:#cbd5e1; selection-background-color:#3b82f6; selection-color:#ffffff; border:1px solid #2d3748; }

QListWidget                { background:rgba(10,13,20,0.80); border:1px solid #2d3748; color:#cbd5e1; font-size:13px; }
QListWidget::item          { padding:4px 8px; }
QListWidget::item:selected { background:#3b82f6; color:#ffffff; }
QListWidget::item:hover    { background:rgba(255,255,255,0.06); }

QDialog { background:#0f1117; color:#cbd5e1; }
QMenu   { background:#1e2130; color:#e2e8f0; border:1px solid #2d3748; }
QMenu::item:selected { background:#3b82f6; color:#ffffff; }
QSplitter::handle { background:#2d3748; }
QToolTip { background:#1e2130; color:#e2e8f0; border:1px solid #2d3748; padding:4px 8px; font-size:12px; }

QCheckBox                 { color:#cbd5e1; spacing:6px; }
QCheckBox::indicator      { width:16px; height:16px; border:1px solid #475569; border-radius:3px; background:#0a0d14; }
QCheckBox::indicator:checked { background:#3b82f6; border-color:#3b82f6; }

QSpinBox       { background:#0a0d14; border:1px solid #2d3748; border-radius:6px; padding:4px 8px; color:#cbd5e1; }
QSpinBox:focus { border-color:#3b82f6; }

QSlider::groove:horizontal   { height:4px; background:#2d3748; border-radius:2px; }
QSlider::handle:horizontal   { width:14px; height:14px; margin:-5px 0; background:#3b82f6; border-radius:7px; }
QSlider::sub-page:horizontal { background:#3b82f6; border-radius:2px; }

QProgressBar        { background:#0a0d14; border:1px solid #2d3748; border-radius:4px; color:#cbd5e1; text-align:center; }
QProgressBar::chunk { background:#3b82f6; border-radius:3px; }

QTableWidget                { background:rgba(10,13,20,0.80); border:none; color:#f1f5f9; font-size:12px; alternate-background-color:rgba(30,33,48,0.55); }
QTableWidget::item          { padding:6px 10px; border-bottom:1px solid #2d3748; color:#f1f5f9; }
QTableWidget::item:selected { background:#3b82f6; color:#ffffff; }
"""


# ══════════════════════════════════════════════════════════════════════
#  Живые фоны
# ══════════════════════════════════════════════════════════════════════

def _qc(rgb, a=255):
    return QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), int(a))


def _mix(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


class LiveBackground:
    """Процедурная анимация фона. Рисуется в половинном разрешении и
    растягивается — мягко и дёшево. t — секунды."""

    def __init__(self, kind, seed=7):
        self.kind = kind
        self.rnd = random.Random(seed)
        self._parts = None
        self._size = None

    def _init_parts(self, w, h):
        rnd = self.rnd
        self._size = (w, h)
        if self.kind == "snow":
            self._parts = []
            for _ in range(int(w * h / 3200) + 40):
                depth = rnd.random()                     # 0 — далеко, 1 — близко
                self._parts.append({
                    "x": rnd.random() * w, "y": rnd.random() * h,
                    "r": 0.6 + depth * 2.6,
                    "v": 8 + depth * 34,
                    "sw": rnd.random() * 6.28, "swa": 4 + depth * 14,
                    "sws": 0.3 + rnd.random() * 0.7,
                    "a": 70 + depth * 150,
                })
        elif self.kind == "stars":
            self._parts = []
            for _ in range(int(w * h / 1500) + 60):
                self._parts.append({
                    "x": rnd.random() * w, "y": rnd.random() * h,
                    "r": 0.55 + rnd.random() ** 3 * 1.7,
                    "ph": rnd.random() * 6.28, "sp": 0.6 + rnd.random() * 2.2,
                    "a": 130 + rnd.random() * 125,
                    "tint": rnd.random(),
                })
            self._shoot = {"t0": 3.0 + rnd.random() * 4, "x": 0, "y": 0, "ang": 0.5}
        elif self.kind == "bokeh":
            self._parts = []
            for _ in range(22):
                self._parts.append({
                    "x": rnd.random() * w, "y": rnd.random() * h,
                    "r": 18 + rnd.random() * 70,
                    "vx": (rnd.random() - 0.5) * 10, "vy": -4 - rnd.random() * 10,
                    "ph": rnd.random() * 6.28, "sp": 0.2 + rnd.random() * 0.5,
                    "a": 30 + rnd.random() * 50, "tint": rnd.random(),
                })
        else:
            self._parts = []

    def render(self, p: QPainter, w, h, t, pal: Palette, dt):
        if self._size != (w, h) or self._parts is None:
            self._init_parts(w, h)
        getattr(self, "_draw_" + self.kind)(p, w, h, t, pal, dt)

    # ❄
    def _draw_snow(self, p, w, h, t, pal, dt):
        flake = (255, 255, 255) if not pal.light else _mix(pal.accent, (60, 70, 90), 0.5)
        p.setPen(Qt.NoPen)
        for f in self._parts:
            f["y"] += f["v"] * dt
            if f["y"] - f["r"] > h:
                f["y"] = -f["r"] - self.rnd.random() * 20
                f["x"] = self.rnd.random() * w
            x = f["x"] + math.sin(t * f["sws"] + f["sw"]) * f["swa"]
            a = f["a"] * (0.55 if pal.light else 1.0)
            p.setBrush(_qc(flake, a))
            p.drawEllipse(QPointF(x % w, f["y"]), f["r"], f["r"])

    # ✨
    def _draw_stars(self, p, w, h, t, pal, dt):
        p.setPen(Qt.NoPen)
        base = (255, 255, 255) if not pal.light else (40, 50, 70)
        for s in self._parts:
            tw = 0.55 + 0.45 * math.sin(t * s["sp"] + s["ph"])
            col = _mix(base, pal.accent2, 0.35 * s["tint"])
            x = (s["x"] + t * 2.0 * s["r"]) % w
            a = s["a"] * tw * (0.6 if pal.light else 1.0)
            if s["r"] > 1.3:                       # крупные — с мягким ореолом
                p.setBrush(_qc(col, a * 0.18))
                p.drawEllipse(QPointF(x, s["y"]), s["r"] * 2.6, s["r"] * 2.6)
            p.setBrush(_qc(col, a))
            p.drawEllipse(QPointF(x, s["y"]), s["r"], s["r"])
        # падающая звезда раз в несколько секунд
        sh = self._shoot
        age = t - sh["t0"]
        if age > 0:
            if sh.get("x") == 0:
                sh["x"] = self.rnd.random() * w * 0.7 + w * 0.15
                sh["y"] = self.rnd.random() * h * 0.35
                sh["ang"] = 0.35 + self.rnd.random() * 0.35
            dur = 0.9
            if age < dur:
                k = age / dur
                L = 90
                x0 = sh["x"] + math.cos(sh["ang"]) * 260 * k
                y0 = sh["y"] + math.sin(sh["ang"]) * 260 * k
                g = QLinearGradient(x0, y0, x0 - math.cos(sh["ang"]) * L, y0 - math.sin(sh["ang"]) * L)
                a = 230 * (1 - k)
                g.setColorAt(0, _qc(base, a))
                g.setColorAt(1, _qc(base, 0))
                pen = QPen(QBrush(g), 1.6)
                pen.setCapStyle(Qt.RoundCap)
                p.setPen(pen)
                p.drawLine(QPointF(x0, y0), QPointF(x0 - math.cos(sh["ang"]) * L,
                                                    y0 - math.sin(sh["ang"]) * L))
                p.setPen(Qt.NoPen)
            else:
                sh["t0"] = t + 4 + self.rnd.random() * 7
                sh["x"] = 0

    # 🌌
    def _draw_aurora(self, p, w, h, t, pal, dt):
        p.setPen(Qt.NoPen)
        cols = [pal.accent, pal.accent2, _mix(pal.accent, (120, 255, 200) if not pal.light else (20, 120, 90), 0.45)]
        for i, col in enumerate(cols):
            ph = i * 1.9
            path = QPainterPath()
            base_y = h * (0.28 + i * 0.12)
            amp = h * (0.07 + 0.03 * i)
            steps = 48
            top = []
            for k in range(steps + 1):
                x = w * k / steps
                y = (base_y
                     + math.sin(x / w * 6.28 * (1.1 + i * 0.3) + t * (0.25 + i * 0.07) + ph) * amp
                     + math.sin(x / w * 6.28 * 2.7 - t * 0.17 + ph * 2) * amp * 0.35)
                top.append((x, y))
            thick = h * (0.13 + 0.04 * i)
            path.moveTo(top[0][0], top[0][1])
            for x, y in top[1:]:
                path.lineTo(x, y)
            for x, y in reversed(top):
                path.lineTo(x, y + thick)
            path.closeSubpath()
            g = QLinearGradient(0, base_y - amp, 0, base_y + amp + thick)
            pulse = 0.75 + 0.25 * math.sin(t * 0.4 + ph)
            a = (105 if not pal.light else 70) * pulse
            g.setColorAt(0.0, _qc(col, 0))
            g.setColorAt(0.35, _qc(col, a))
            g.setColorAt(0.6, _qc(col, a * 0.6))
            g.setColorAt(1.0, _qc(col, 0))
            p.setBrush(QBrush(g))
            p.drawPath(path)

    # 🫧
    def _draw_bokeh(self, p, w, h, t, pal, dt):
        p.setPen(Qt.NoPen)
        for b in self._parts:
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            r = b["r"]
            if b["y"] < -r:
                b["y"] = h + r
                b["x"] = self.rnd.random() * w
            if b["x"] < -r:
                b["x"] = w + r
            elif b["x"] > w + r:
                b["x"] = -r
            col = _mix(pal.accent, pal.accent2 if b["tint"] < 0.6 else pal.text, b["tint"] * 0.6)
            a = b["a"] * (0.7 + 0.3 * math.sin(t * b["sp"] + b["ph"]))
            g = QRadialGradient(QPointF(b["x"], b["y"]), r)
            g.setColorAt(0.0, _qc(col, a))
            g.setColorAt(0.7, _qc(col, a * 0.55))
            g.setColorAt(1.0, _qc(col, 0))
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(b["x"], b["y"]), r, r)


def paint_theme_gradient(p: QPainter, rect, pal: Palette):
    g = QLinearGradient(0, rect.top(), 0, rect.bottom())
    g.setColorAt(0, _qc(pal.bg1))
    g.setColorAt(1, _qc(pal.bg2))
    p.fillRect(rect, QBrush(g))


def theme_preview(theme_id, w=150, h=84) -> QPixmap:
    """Мини-превью темы для карточки в настройках."""
    pal = Palette(theme_id)
    pix = QPixmap(w, h)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), 8, 8)
    p.setClipPath(clip)
    paint_theme_gradient(p, pix.rect(), pal)
    # «заголовок окна»
    p.fillRect(QRectF(0, 0, w, 14), _qc(pal.bg2, 235))
    p.setPen(Qt.NoPen)
    for i, c in enumerate(((239, 68, 68), (245, 158, 11), (34, 197, 94))):
        p.setBrush(_qc(c, 200))
        p.drawEllipse(QPointF(w - 30 + i * 9, 7), 2.6, 2.6)
    # сайдбар
    p.fillRect(QRectF(0, 14, 34, h - 14), _qc(pal.bg1, 160))
    p.setBrush(_qc(pal.accent))
    p.drawRoundedRect(QRectF(3, 22, 2.5, 9), 1, 1)
    for i in range(4):
        p.setBrush(_qc(pal.muted if i else pal.text, 170 if i else 230))
        p.drawRoundedRect(QRectF(9, 24 + i * 12, 18 - (i % 2) * 5, 3.5), 1.5, 1.5)
    # карточка
    p.setBrush(_qc(pal.card))
    p.setPen(QPen(_qc(pal.border), 1))
    p.drawRoundedRect(QRectF(42, 22, w - 50, h - 30), 5, 5)
    p.setPen(Qt.NoPen)
    p.setBrush(_qc(pal.text, 230))
    p.drawRoundedRect(QRectF(50, 30, 52, 4.5), 2, 2)
    p.setBrush(_qc(pal.muted, 200))
    p.drawRoundedRect(QRectF(50, 40, 74, 3.5), 1.5, 1.5)
    p.drawRoundedRect(QRectF(50, 48, 60, 3.5), 1.5, 1.5)
    p.setBrush(_qc(pal.accent))
    p.drawRoundedRect(QRectF(50, h - 22, 40, 11), 3, 3)
    p.setBrush(_qc(pal.border))
    p.drawRoundedRect(QRectF(95, h - 22, 32, 11), 3, 3)
    p.end()
    return pix


def background_preview(kind, theme_id, w=96, h=54) -> QPixmap:
    """Неподвижный кадр живого фона для кнопки выбора."""
    pal = Palette(theme_id)
    pix = QPixmap(w, h)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    clip = QPainterPath()
    clip.addRoundedRect(QRectF(0, 0, w, h), 6, 6)
    p.setClipPath(clip)
    paint_theme_gradient(p, pix.rect(), pal)
    if kind in LIVE_BGS:
        bg = LiveBackground(kind, seed=3)
        # «прокручиваем» пару секунд, чтобы кадр был живым
        for i in range(3):
            img = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
            img.fill(Qt.transparent)
            pp = QPainter(img)
            bg.render(pp, w, h, 2.0 + i * 0.4, pal, 0.4)
            pp.end()
        p.drawImage(0, 0, img)
    p.end()
    return pix


# ══════════════════════════════════════════════════════════════════════
#  ThemeEngine — фон главного окна и применение темы
# ══════════════════════════════════════════════════════════════════════

class ThemeEngine:
    """
        self.theme = ThemeEngine(self)
        self.theme.apply(cfg)
    """
    FPS_ACTIVE = 20

    def __init__(self, window):
        self._win = window
        self._cfg = dict(DEFAULT_CFG)
        self._pix = None          # своя картинка (масштабированная под окно)
        self._pix_src = None
        self._pix_for = None
        self._movie = None
        self._live = None
        self._live_img = None
        self._clock = QElapsedTimer()
        self._clock.start()
        self._last_t = 0.0
        self._timer = QTimer(window)
        self._timer.timeout.connect(self._tick)
        self._live_t = -1.0
        # Сторож: раз в полсекунды сверяет «окно в фокусе ↔ анимация идёт».
        # События активации на Windows иногда теряются (всплывающие окна,
        # тосты, безрамочное окно) — без сторожа фон мог так и остаться
        # на паузе после возврата в MAoS.
        self._watch = QTimer(window)
        self._watch.setInterval(500)
        self._watch.timeout.connect(self._sync_running)
        app = QApplication.instance()
        if app is not None:
            try:
                app.applicationStateChanged.connect(lambda _s: self._sync_running())
            except Exception:
                pass

        engine = self
        cls = window.__class__
        _orig_paint = cls.paintEvent
        _orig_resize = cls.resizeEvent
        _orig_change = cls.changeEvent

        def _paint(self2, event):
            if getattr(self2, "theme", None) is engine:
                engine._paint(self2, event)
            else:
                _orig_paint(self2, event)

        def _resize(self2, event):
            _orig_resize(self2, event)
            if getattr(self2, "theme", None) is engine:
                engine._pix_for = None
                self2.update()

        def _change(self2, event):
            _orig_change(self2, event)
            if getattr(self2, "theme", None) is engine:
                engine._sync_running()

        cls.paintEvent = _paint
        cls.resizeEvent = _resize
        cls.changeEvent = _change

    # ── применение ───────────────────────────────────────────────────
    def apply(self, cfg: dict):
        """Применяет тему/фон. Перекрашивает интерфейс только если сменилась
        тема или масштаб, фон пересоздаёт только если сменился фон —
        движение ползунка затемнения просто перерисовывает окно."""
        cfg = migrate_config({**DEFAULT_CFG, **cfg})
        prev = self._cfg
        first = not getattr(self, "_applied", False)
        self._applied = True
        self._cfg = cfg
        try:
            scale = max(0.5, min(2.0, int(cfg.get("ui_scale", 100)) / 100.0))
        except Exception:
            scale = 1.0
        if cfg.get("theme") != current().id or abs(scale - _SCALE) > 0.001:
            set_theme(cfg.get("theme", DEFAULT_THEME), scale)
        if first:
            self._win.setStyleSheet(BASE_STYLESHEET)
        if first or any(cfg.get(k) != prev.get(k) for k in ("bg_mode", "bg_image")):
            self._setup_background()
        self._win.update()

    def stop(self):
        self._timer.stop()
        self._watch.stop()
        if self._movie:
            self._movie.stop()
            self._movie = None

    def _setup_background(self):
        self.stop()
        self._pix = None
        self._pix_src = None
        self._pix_for = None
        self._live = None
        mode = self._cfg.get("bg_mode", "none")
        if mode == "image":
            path = self._cfg.get("bg_image", "")
            if path and os.path.exists(path):
                if path.lower().endswith(".gif"):
                    movie = QMovie(path)
                    movie.setCacheMode(QMovie.CacheAll)
                    movie.frameChanged.connect(lambda _: self._win.update())
                    self._movie = movie
                else:
                    src = QPixmap(path)
                    if not src.isNull():
                        self._pix_src = src
        elif mode in LIVE_BGS:
            self._live = LiveBackground(mode)
            self._live_t = -1.0
        if self._live is not None or self._movie is not None:
            self._watch.start()
        self._sync_running()

    def _active(self):
        """MAoS — активное приложение (в фокусе любое её окно: главное,
        настройки, диалог) и главное окно не свёрнуто."""
        w = self._win
        if not w.isVisible() or w.isMinimized():
            return False
        if self._cfg.get("anim_in_background"):
            return True                    # настройка «анимировать в фоне»
        app = QApplication.instance()
        try:
            return app is not None and app.applicationState() == Qt.ApplicationActive
        except Exception:
            return w.isActiveWindow()

    def _sync_running(self):
        """Анимация идёт, только пока окно активно — в фоне не тратит CPU."""
        active = self._active()
        if self._movie:
            if active:
                if self._movie.state() != QMovie.Running:
                    self._movie.start() if self._movie.state() == QMovie.NotRunning \
                        else self._movie.setPaused(False)
            elif self._movie.state() == QMovie.Running:
                self._movie.setPaused(True)
        if self._live:
            if active and not self._timer.isActive():
                self._last_t = self._clock.elapsed() / 1000.0
                self._timer.start(int(1000 / self.FPS_ACTIVE))
            elif not active and self._timer.isActive():
                self._timer.stop()

    def _tick(self):
        if not self._active():
            self._timer.stop()
            return
        self._win.update()

    # ── отрисовка ────────────────────────────────────────────────────
    def _overlay(self):
        a = int(self._cfg.get("overlay_opacity", 60))
        return _clamp(a / 100.0, 0.0, 0.95)

    def _paint(self, win, event):
        p = QPainter(win)
        self._paint_bg(p, win.rect())
        p.end()

    def paint_background_for(self, widget, p: QPainter):
        """Рисует фон окна под областью дочернего виджета — так, как он
        лежит в окне. Нужно анимации смены вкладок: фон стоит на месте
        (и продолжает двигаться сам), а уезжают только страницы."""
        try:
            off = widget.mapTo(self._win, QPoint(0, 0))
        except Exception:
            off = QPoint(0, 0)
        p.save()
        p.translate(-off.x(), -off.y())
        self._paint_bg(p, self._win.rect())
        p.restore()

    def _paint_bg(self, p, rect):
        pal = current()
        paint_theme_gradient(p, rect, pal)

        if self._movie is not None:
            frame = self._movie.currentPixmap()
            if frame.isNull() and self._movie.state() == QMovie.NotRunning:
                self._movie.jumpToFrame(0)
                frame = self._movie.currentPixmap()
            if not frame.isNull():
                self._draw_cover(p, frame, rect, smooth=False)
                p.fillRect(rect, _qc(pal.bg1, 255 * self._overlay()))
        elif self._pix_src is not None:
            if self._pix_for != rect.size():
                self._pix = self._pix_src.scaled(rect.size(), Qt.KeepAspectRatioByExpanding,
                                                 Qt.SmoothTransformation)
                self._pix_for = rect.size()
            self._draw_cover(p, self._pix, rect, smooth=False, prescaled=True)
            p.fillRect(rect, _qc(pal.bg1, 255 * self._overlay()))
        elif self._live is not None:
            t = self._clock.elapsed() / 1000.0
            sw, sh = max(1, rect.width() // 2), max(1, rect.height() // 2)
            img = self._live_img
            fresh = img is None or img.width() != sw or img.height() != sh
            if fresh:
                img = QImage(sw, sh, QImage.Format_ARGB32_Premultiplied)
                self._live_img = img
            # Новый кадр — не чаще FPS_ACTIVE: окно перерисовывают и другие
            # (анимация вкладок, мышка) — им отдаём уже готовый кадр.
            if fresh or t - self._live_t > 0.9 / self.FPS_ACTIVE:
                dt = _clamp(t - self._last_t, 0.0, 0.1)
                self._last_t = t
                self._live_t = t
                img.fill(Qt.transparent)
                pp = QPainter(img)
                pp.setRenderHint(QPainter.Antialiasing)
                self._live.render(pp, sw, sh, t, pal, dt)
                pp.end()
            p.save()
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.setOpacity(1.0 - self._overlay() * 0.55)
            p.drawImage(rect, img)
            p.restore()

    @staticmethod
    def _draw_cover(p, pix, rect, smooth=True, prescaled=False):
        if not prescaled:
            pix = pix.scaled(rect.size(), Qt.KeepAspectRatioByExpanding,
                             Qt.SmoothTransformation if smooth else Qt.FastTransformation)
        x = (rect.width() - pix.width()) // 2
        y = (rect.height() - pix.height()) // 2
        p.drawPixmap(x, y, pix)


# Перехват стилей включается сразу при импорте модуля: всё, что MAoS
# создаст дальше, сразу получает цвета текущей темы.
install_hooks()

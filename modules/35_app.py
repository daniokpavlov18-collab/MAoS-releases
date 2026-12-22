# -*- coding: utf-8 -*-
# MAoS · модуль «app» — заставка и запуск приложения.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class StartupSplash(QWidget):
    """Заставка при запуске в духе Opera GX — ОДНОРАЗОВАЯ анимация (~1 с), без повторов и
    без полоски загрузки: иконка «выпрыгивает», два неоновых кольца один раз прорисовываются
    в разные стороны и замыкаются, проявляется название — и всё замирает в законченном виде.
    Анимация проигрывается ДО сборки главного окна (сборка блокирует поток рисования,
    поэтому во время неё на экране уже готовая неподвижная картинка, а не застывшее движение)."""

    W, H = 420, 260
    DURATION = 1.0              # сек — сама анимация

    def __init__(self, accent="#3b82f6"):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.SplashScreen)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(self.W, self.H)
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.W // 2, scr.center().y() - self.H // 2)
        self.accent = QColor(accent) if QColor(accent).isValid() else QColor("#3b82f6")
        self.logo = self._best_logo()
        self.t0 = None
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)

    @staticmethod
    def _best_logo():
        """Самый большой размер из icon.ico: QPixmap("icon.ico") берёт первый попавшийся
        (часто 16×16 или 32×32), и растянутая иконка выглядит «шакально»."""
        if not os.path.exists(ICON_FILE):
            return QPixmap()
        ico = QIcon(ICON_FILE)
        sizes = ico.availableSizes()
        best = max(sizes, key=lambda s: s.width() * s.height()) if sizes else QSize(256, 256)
        pm = ico.pixmap(best)
        if pm.isNull() or pm.width() < 64:                 # запасной путь — прочитать файл напрямую
            alt = QPixmap(ICON_FILE)
            if alt.width() > pm.width():
                pm = alt
        logging.info("Заставка: иконка %dx%d (размеры в icon.ico: %s)", pm.width(), pm.height(),
                     ", ".join("%dx%d" % (s.width(), s.height()) for s in sizes) or "?")
        return pm

    def _t(self):
        return 0.0 if self.t0 is None else min(self.DURATION, time.monotonic() - self.t0)

    def _tick(self):
        self.update()
        if self._t() >= self.DURATION:
            self._timer.stop()                         # анимация закончилась — больше не перерисовываем

    def play(self):
        """Показать и проиграть анимацию один раз (окно остаётся с последним кадром)."""
        self.show()
        self.t0 = time.monotonic()
        self._timer.start()
        loop = QEventLoop()
        QTimer.singleShot(int(self.DURATION * 1000) + 60, loop.quit)
        loop.exec_()
        self.repaint()

    def finish(self):
        """Быстро погаснуть, когда главное окно уже на экране."""
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(200)
        self._fade.setStartValue(1.0)
        self._fade.setEndValue(0.0)
        self._fade.finished.connect(self.close)
        self._fade.start()

    @staticmethod
    def _ease(x):
        x = max(0.0, min(1.0, x))
        return 1 - (1 - x) ** 3

    def paintEvent(self, e):
        t = self._t()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)   # иконка уменьшается со сглаживанием
        a = self.accent
        rgba = lambda al: QColor(a.red(), a.green(), a.blue(), int(max(0, min(255, al))))
        rect = QRectF(6, 6, self.W - 12, self.H - 12)
        bg = QLinearGradient(rect.topLeft(), rect.bottomRight())
        bg.setColorAt(0, QColor("#0b0b12")); bg.setColorAt(1, QColor("#151020"))
        p.setPen(QPen(rgba(110), 1.4)); p.setBrush(bg)
        p.drawRoundedRect(rect, 18, 18)
        cx, cy = self.W / 2.0, 104.0
        # свечение: вспыхивает и успокаивается
        gk = self._ease(t / 0.45)
        flash = 1.0 + 0.6 * max(0.0, 1 - abs(t - 0.45) / 0.25)
        glow = QRadialGradient(QPointF(cx, cy), 95)
        glow.setColorAt(0, rgba(80 * gk * flash)); glow.setColorAt(1, rgba(0))
        p.setPen(Qt.NoPen); p.setBrush(glow); p.drawEllipse(QPointF(cx, cy), 95, 95)
        # кольца: один раз прорисовываются в разные стороны и замыкаются
        p.setBrush(Qt.NoBrush)
        for r, start_deg, direction, delay, width in ((56, 90, -1, 0.08, 3.6), (66, 270, 1, 0.2, 2.2)):
            k = self._ease((t - delay) / 0.6)
            if k <= 0:
                continue
            box = QRectF(cx - r, cy - r, 2 * r, 2 * r)
            for w, alpha in ((width * 4, 30), (width * 2, 70), (width, 255)):
                pen = QPen(rgba(alpha), w); pen.setCapStyle(Qt.RoundCap)
                p.setPen(pen)
                p.drawArc(box, int(start_deg * 16), int(direction * 360 * k * 16))
        # иконка: «выпрыгивает» с лёгким перелётом
        k = max(0.0, min(1.0, t / 0.4))
        s = (1 + 2.7 * (k - 1) ** 3 + 1.7 * (k - 1) ** 2) if k < 1 else 1.0
        if not self.logo.isNull() and s > 0:
            size = 66 * s
            p.setOpacity(min(1.0, t / 0.2))
            p.drawPixmap(QRectF(cx - size / 2, cy - size / 2, size, size), self.logo, QRectF(self.logo.rect()))
            p.setOpacity(1.0)
        # название
        fade = self._ease((t - 0.35) / 0.45)
        p.setOpacity(fade)
        f = QFont(); f.setBold(True); f.setPixelSize(28); f.setLetterSpacing(QFont.AbsoluteSpacing, 3 + 8 * (1 - fade))
        p.setFont(f); p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(0, 174, self.W, 34), Qt.AlignCenter, "MAoS")
        f2 = QFont(); f2.setPixelSize(12); p.setFont(f2); p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(0, 206, self.W, 18), Qt.AlignCenter, "Manager Assist of Support")
        f3 = QFont(); f3.setPixelSize(10); p.setFont(f3)
        p.setPen(QColor("#475569"))
        p.drawText(QRectF(20, self.H - 30, 120, 14), Qt.AlignLeft | Qt.AlignVCenter, "v%s" % APP_VERSION)
        p.setPen(rgba(200))
        p.drawText(QRectF(self.W - 160, self.H - 30, 140, 14), Qt.AlignRight | Qt.AlignVCenter, "by @%s" % DEV_TG)
        p.setOpacity(1.0)
        p.end()


if __name__ == "__main__":
    import atexit

    def _log_exception(source, exc_type, exc_value, exc_tb):
        if exc_type is SystemExit:
            return
        msg = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
        logging.critical("%s: %s", source, msg)
        return msg

    def excepthook(exc_type, exc_value, exc_tb):
        msg = _log_exception("UNHANDLED", exc_type, exc_value, exc_tb)
        if msg:
            QMessageBox.critical(None, "Error", msg if msg.strip() else repr(exc_value))
    sys.excepthook = excepthook

    # Необработанные исключения в обычных Python-потоках (threading.Thread) —
    # по умолчанию Python просто печатает их в stderr и они нигде не
    # сохраняются, если консоль потом закрылась/пропала.
    def _threading_excepthook(args):
        _log_exception("THREAD EXCEPTION (%s)" % args.thread.name
                        if args.thread else "THREAD EXCEPTION",
                        args.exc_type, args.exc_value, args.exc_traceback)
    threading.excepthook = _threading_excepthook

    # Сообщения самого Qt (не Python-исключения!) — предупреждения о неверном
    # использовании виджетов, потоков и т.п., которые часто идут ПЕРЕД
    # настоящим крашем, но раньше просто улетали в консоль и терялись.
    from PyQt5.QtCore import qInstallMessageHandler, QtMsgType
    def _qt_message_handler(msg_type, context, message):
        level = {
            QtMsgType.QtDebugMsg:    logging.DEBUG,
            QtMsgType.QtInfoMsg:     logging.INFO,
            QtMsgType.QtWarningMsg:  logging.WARNING,
            QtMsgType.QtCriticalMsg: logging.ERROR,
            QtMsgType.QtFatalMsg:    logging.CRITICAL,
        }.get(msg_type, logging.WARNING)
        logging.log(level, "QT: %s", message)
    qInstallMessageHandler(_qt_message_handler)

    def _log_clean_exit():
        logging.info("MAoS штатное завершение, PID=%s", os.getpid())
    atexit.register(_log_clean_exit)

    # Размер всего интерфейса (компактный / крупный) — Qt масштабирует всё целиком,
    # задаётся только до создания QApplication, поэтому меняется с перезапуском
    try:
        _zcfg = load_config()
        _zoom = float(_zcfg.get("ui_zoom", 1.0) or 1.0)
        if _zoom < 1.0:                       # меньше 100% Qt 5 рисует с поломками — переводим в «компактный»
            _zcfg.update(ui_zoom=1.0, ui_compact=True, ui_scale=min(int(_zcfg.get("ui_scale", 100)), UI_COMPACT_TEXT))
            save_config(_zcfg)
            _zoom = 1.0
        if abs(_zoom - 1.0) > 0.001 and 1.0 < _zoom <= 3.0:
            os.environ["QT_SCALE_FACTOR"] = ("%.2f" % _zoom).rstrip("0").rstrip(".")
            logging.info("Размер интерфейса: %s", os.environ["QT_SCALE_FACTOR"])
    except Exception:
        pass

    app = QApplication(sys.argv)
    app.setApplicationName("MAoS")

    # Масштаб интерфейса из настроек (влияет на виджеты без собственного
    # font-size в stylesheet — полного масштабирования пикселей не даёт,
    # но помогает читаемости на HiDPI-мониторах).
    try:
        _scale_pct = int(load_config().get("ui_scale", 100))
        if _scale_pct != 100:
            _f = app.font()
            _f.setPointSizeF(_f.pointSizeF() * (_scale_pct / 100.0))
            app.setFont(_f)
    except Exception:
        pass

    # Windows: устанавливаем AppUserModelID чтобы иконка появилась на панели задач
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MAoS.App.1.0")
        except Exception:
            pass

    if os.path.exists(ICON_FILE):
        app_icon = QIcon(ICON_FILE)
        app.setWindowIcon(app_icon)
    else:
        app_icon = app.style().standardIcon(
            __import__('PyQt5.QtWidgets', fromlist=['QStyle']).QStyle.SP_ComputerIcon)
        app.setWindowIcon(app_icon)

    # Заставка (можно отключить в настройках: Интерфейс → «Показывать заставку при запуске»)
    splash = None
    try:
        _cfg = _theme.migrate_config(load_config())
        _theme.set_theme(_cfg.get("theme"))
        if _cfg.get("show_splash", True):
            splash = StartupSplash(_cfg.get("accent", "#3b82f6"))
            splash.play()                     # ~1 с, один раз; дальше — неподвижный готовый кадр
    except Exception as _e:
        logging.warning("Заставка: %s", _e)
        splash = None

    win = MainWindow()
    win.setWindowIcon(app.windowIcon())  # явно на окне
    win.show()
    if splash is not None:
        splash.finish()
    sys.exit(app.exec_())


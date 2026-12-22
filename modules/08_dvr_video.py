# -*- coding: utf-8 -*-
# MAoS · модуль «dvr_video» — видеорегистраторы: видео RTSP, звук, ячейки камер.
# Все модули выполняются по порядку из index.json в одном общем пространстве имён
# (как один файл), поэтому имена из других модулей доступны без import.



class _DvrPortProbeWorker(_SafeThread):
    """Просто пробует TCP-подключение к типовым портам архивных API —
    чтобы понять, какой протокол в принципе может быть доступен,
    вместо угадывания вслепую."""
    result = pyqtSignal(list)   # [(port, description, is_open), ...]

    def __init__(self, host, timeout=1.5):
        super().__init__()
        self.host = host
        self.timeout = timeout

    def run(self):
        out = []
        for port, desc in _DVR_PROBE_PORTS:
            is_open = False
            try:
                s = socket.create_connection((self.host, port), timeout=self.timeout)
                s.close()
                is_open = True
            except Exception:
                is_open = False
            out.append((port, desc, is_open))
        self.result.emit(out)


def _find_ffmpeg():
    """Возвращает путь к ffmpeg: imageio_ffmpeg (bundled) → PATH → 'ffmpeg'."""
    # 1. imageio_ffmpeg bundled — не требует установки пользователем
    try:
        import imageio_ffmpeg as _iff
        path = _iff.get_ffmpeg_exe()
        if path and os.path.exists(path):
            return path
    except Exception:
        pass
    # 2. Рядом с exe или в _internal
    import glob as _glob, shutil as _sh
    if getattr(sys, 'frozen', False):
        exe_dir  = os.path.dirname(sys.executable)
        internal = os.path.join(exe_dir, '_internal')
        for d in (internal, exe_dir):
            for name in ('ffmpeg.exe', 'ffmpeg'):
                p = os.path.join(d, name)
                if os.path.exists(p):
                    return p
    # 3. Системный PATH
    found = _sh.which('ffmpeg')
    return found if found else 'ffmpeg'



class RtspFrameWorker(_SafeThread):
    """Читает кадры из RTSP через FFmpeg subprocess — быстрый старт, нет зависимостей.
    Также умеет проигрывать локальные файлы (для архива регистратора) —
    в этом случае корректный конец файла не считается ошибкой."""
    frame_ready = pyqtSignal(object)
    error       = pyqtSignal(str)
    finished_ok = pyqtSignal()   # для локальных файлов: воспроизведение дошло до конца

    # Размер кадра для rawvideo: 640×360 достаточно для превью, экономит CPU
    W, H = 640, 360

    def __init__(self, url, fps_limit=10):
        super().__init__()
        self.url       = url
        self.fps_limit = min(fps_limit, 10)
        self._active   = True
        self._proc     = None
        self._is_local = not url.startswith("rtsp://")

    def stop(self):
        self._active = False
        proc = self._proc
        if proc:
            try:
                proc.kill()
            except Exception:
                pass

    def run(self):
        ffmpeg = _find_ffmpeg()
        frame_size = self.W * self.H * 3  # RGB24

        cmd = [
            ffmpeg,
            '-loglevel', 'error',
        ]
        if self.url.startswith("rtsp://"):
            cmd += ['-rtsp_transport', 'tcp']
        cmd += [
            '-analyzeduration', '500000',  # 0.5 сек анализ вместо 5 сек
            '-probesize', '500000',        # меньше пробинга — быстрее старт
            '-i', self.url,
            '-vf', 'scale=%d:%d,fps=%d' % (self.W, self.H, self.fps_limit),
            '-f', 'rawvideo',
            '-pix_fmt', 'rgb24',
            '-an',
            'pipe:1',
        ]

        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=frame_size * 2,
                creationflags=NO_WINDOW if os.name == 'nt' else 0,
            )
        except FileNotFoundError:
            # FFmpeg не найден — fallback на OpenCV
            self._run_opencv()
            return
        except Exception as e:
            self.error.emit("FFmpeg: %s" % e)
            return

        proc = self._proc
        fail_cnt = 0

        # Watchdog: если за CONNECT_TIMEOUT секунд не пришло ни одного кадра —
        # значит ffmpeg завис на подключении (неверный/недоступный URL) и сам
        # никогда об этом не сообщит. Убиваем процесс принудительно, чтобы
        # блокирующий read() ниже разморозился и мы получили внятную ошибку,
        # а не вечное "Подключаюсь…".
        CONNECT_TIMEOUT = RUNTIME_SETTINGS["dvr_connect_timeout"]
        self._got_first_frame = False
        self._killed_by_timeout = False

        def _watchdog(p=proc):
            time.sleep(CONNECT_TIMEOUT)
            if self._active and not self._got_first_frame:
                self._killed_by_timeout = True
                try:
                    p.kill()
                except Exception:
                    pass

        threading.Thread(target=_watchdog, daemon=True).start()

        try:
            while self._active:
                data = proc.stdout.read(frame_size)
                if not self._active:
                    break
                if len(data) < frame_size:
                    # Для локального файла пустой/неполный кадр при завершении
                    # процесса ffmpeg — это конец файла, а не обрыв связи.
                    if self._is_local and len(data) == 0 and proc.poll() is not None:
                        self.finished_ok.emit()
                        break
                    fail_cnt += 1
                    if fail_cnt >= 3:
                        if self._killed_by_timeout:
                            self.error.emit(
                                "Таймаут подключения (%d сек) — регистратор не отвечает на этот запрос"
                                % CONNECT_TIMEOUT)
                            break
                        # Прочитаем stderr для диагностики
                        try:
                            err = proc.stderr.read(512).decode('utf-8', errors='replace').strip()
                        except Exception:
                            err = ""
                        if self._is_local and proc.poll() is not None and not err:
                            self.finished_ok.emit()
                        else:
                            self.error.emit("Нет соединения" if not err else err[:80])
                        break
                    continue
                fail_cnt = 0
                self._got_first_frame = True
                qi = QImage(data, self.W, self.H, self.W * 3, QImage.Format_RGB888)
                self.frame_ready.emit(qi.copy())
        finally:
            try:
                proc.kill()
                proc.wait(timeout=2)
            except Exception:
                pass
            self._proc = None

    def _run_opencv(self):
        """Fallback на OpenCV если FFmpeg недоступен."""
        try:
            import cv2
        except ImportError:
            self.error.emit("Не найден FFmpeg и opencv-python")
            return

        os.environ["OPENCV_LOG_LEVEL"] = "ERROR"
        os.environ["OPENCV_VIDEOIO_DEBUG"] = "0"
        # Уменьшаем таймаут до 3 сек чтобы быстрее получать ошибку
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
            "rtsp_transport;tcp|stimeout;3000000|timeout;3000000"
        )

        import urllib.parse as _up
        _cred_m = re.search(r'(rtsp://)([^:]+):([^@]+)@', self.url)
        if _cred_m:
            _u = _up.quote(_cred_m.group(2), safe="")
            _p = _up.quote(_cred_m.group(3), safe="")
            url = self.url[:_cred_m.start()] + \
                  "%s%s:%s@" % (_cred_m.group(1), _u, _p) + \
                  self.url[_cred_m.end():]
        else:
            url = self.url

        if not self._active:
            return

        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        if not self._active:
            cap.release()
            return

        if not cap.isOpened():
            self.error.emit("Нет соединения")
            cap.release()
            return

        interval = 1.0 / self.fps_limit
        last_t = 0.0
        fail_cnt = 0

        try:
            while self._active:
                ret, frame = cap.read()
                if not self._active:
                    break
                if not ret:
                    fail_cnt += 1
                    if fail_cnt >= 3:
                        self.error.emit("Нет соединения")
                        break
                    time.sleep(0.1)
                    continue
                fail_cnt = 0
                now = time.time()
                if now - last_t < interval:
                    continue
                last_t = now
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                h, w, ch = frame.shape
                qi = QImage(frame.data, w, h, ch * w, QImage.Format_RGB888)
                self.frame_ready.emit(qi.copy())
                del frame
        finally:
            cap.release()

class DvrAudioWorker(_SafeThread):
    """Тянет звук с RTSP-потока регистратора через ffmpeg и отдаёт сырой PCM
    (s16le) порциями в GUI-поток, где его проигрывает QAudioOutput.

    Раньше звук гнался в `ffmpeg -f dshow audio=default`, но у ffmpeg dshow —
    только ВХОД (микрофон), вывода на колонки нет: процесс падал сразу, а
    ошибки уходили в DEVNULL — кнопка показывала «🔊» и была тишина."""
    chunk = pyqtSignal(object)   # bytes с PCM
    error = pyqtSignal(str)

    def __init__(self, url, rate, channels):
        super().__init__()
        self.url, self.rate, self.channels = url, rate, channels
        self._active = True
        self._proc = None

    def stop(self):
        self._active = False
        p = self._proc
        if p:
            try:
                p.kill()
            except Exception:
                pass

    @staticmethod
    def _friendly(err_lines):
        text = " ".join(err_lines).lower()
        if "does not contain any stream" in text or "matches no streams" in text:
            return ("на канале 1 нет звукового потока — включи звук "
                    "(Video & Audio) в настройках кодирования регистратора")
        if "401" in text or "unauthorized" in text:
            return "неверный логин или пароль регистратора"
        if "connection refused" in text or "timed out" in text or "no route" in text:
            return "нет соединения с регистратором"
        last = err_lines[-1] if err_lines else "ffmpeg завершился без звука"
        return last[:140]

    def run(self):
        import collections
        cmd = [
            _find_ffmpeg(), "-loglevel", "error",
            "-fflags", "nobuffer", "-flags", "low_delay",
            "-rtsp_transport", "tcp",
            "-analyzeduration", "1000000", "-probesize", "500000",
            "-i", self.url,
            "-vn", "-sn", "-dn",
            "-f", "s16le", "-acodec", "pcm_s16le",
            "-ar", str(self.rate), "-ac", str(self.channels),
            "pipe:1",
        ]
        try:
            self._proc = subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                creationflags=NO_WINDOW if os.name == "nt" else 0,
            )
        except FileNotFoundError:
            self.error.emit("не найден ffmpeg")
            return
        except Exception as e:
            self.error.emit(str(e))
            return

        proc = self._proc
        errs = collections.deque(maxlen=20)

        def _read_err():
            try:
                for raw in proc.stderr:
                    errs.append(raw.decode("utf-8", "replace").strip())
            except Exception:
                pass
        threading.Thread(target=_read_err, daemon=True).start()

        state = {"got": False, "timeout": False}

        def _watchdog():
            # ffmpeg может «зависнуть» на подключении и сам ничего не сообщит
            if not state["got"] and self._active:
                state["timeout"] = True
                try:
                    proc.kill()
                except Exception:
                    pass
        wd = threading.Timer(RUNTIME_SETTINGS["dvr_connect_timeout"] + 4, _watchdog)
        wd.daemon = True
        wd.start()

        try:
            while self._active:
                data = proc.stdout.read1(8192)
                if not data:
                    break
                state["got"] = True
                self.chunk.emit(bytes(data))
        except Exception:
            pass
        finally:
            wd.cancel()

        try:
            proc.kill()
            proc.wait(timeout=2)
        except Exception:
            pass

        if not self._active:
            return   # остановили мы сами (кнопка / выход) — не ошибка
        time.sleep(0.2)   # дать читателю stderr дочитать последние строки
        if state["timeout"]:
            self.error.emit("регистратор не отвечает")
        elif state["got"]:
            self.error.emit("поток звука оборвался")
        else:
            self.error.emit(self._friendly(list(errs)))


class CameraCell(QWidget):
    """Одна ячейка сетки камер: заголовок + видео + статус."""
    clicked = pyqtSignal(int)   # номер канала

    def __init__(self, channel, parent=None):
        super().__init__(parent)
        self.channel = channel
        self._worker = None
        self._thread = None
        self.setMinimumSize(160, 120)
        self.setStyleSheet("QWidget{background:#0a0d14;border:1px solid #1e2130;border-radius:4px;}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Заголовок
        hdr = QWidget()
        hdr.setFixedHeight(20)
        hdr.setStyleSheet("background:#161b27;border-radius:4px 4px 0 0;")
        hl = QHBoxLayout(hdr); hl.setContentsMargins(6, 0, 6, 0); hl.setSpacing(4)
        self._ch_lbl = QLabel("КАМ %d" % channel)
        self._ch_lbl.setStyleSheet("color:#475569;font-size:9px;font-weight:700;background:transparent;")
        self._dot = QLabel("●")
        self._dot.setStyleSheet("color:#475569;font-size:10px;background:transparent;")
        self._dot.setFixedWidth(12)
        hl.addWidget(self._dot)
        hl.addWidget(self._ch_lbl, 1)
        lay.addWidget(hdr)

        # Область видео
        self._video = QLabel()
        self._video.setAlignment(Qt.AlignCenter)
        self._video.setStyleSheet("background:#0a0d14;border:none;")
        self._video.setScaledContents(False)
        self._video.setText("—")
        self._video.setStyleSheet("color:#334155;font-size:11px;background:#0a0d14;border:none;")
        lay.addWidget(self._video, 1)

        # Статус
        self._status = QLabel("")
        self._status.setAlignment(Qt.AlignCenter)
        self._status.setStyleSheet(
            "color:#475569;font-size:8px;background:#0d111a;border:none;padding:1px;"
        )
        self._status.setFixedHeight(14)
        lay.addWidget(self._status)

    def mouseDoubleClickEvent(self, e):
        self.clicked.emit(self.channel)

    def set_status(self, text, color="#475569"):
        self._status.setText(text)
        self._status.setStyleSheet(
            "color:%s;font-size:8px;background:#0d111a;border:none;padding:1px;" % color
        )

    def set_dot(self, color):
        self._dot.setStyleSheet(
            "color:%s;font-size:10px;background:transparent;" % color
        )

    def show_frame(self, qi):
        sz = self._video.size()
        px = __import__('PyQt5.QtGui', fromlist=['QPixmap']).QPixmap.fromImage(qi)
        self._video.setPixmap(
            px.scaled(sz, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def show_error(self, msg):
        self.set_dot("#ef4444")
        self._video.setPixmap(QPixmap())
        self._video.setText(msg[:60])
        self._video.setStyleSheet(
            "color:#ef4444;font-size:9px;background:#0a0d14;border:none;"
            "padding:4px;qproperty-alignment:AlignCenter;"
        )
        self.set_status("Ошибка", "#ef4444")

    def start_stream(self, url, fps=8):
        self.stop_stream()
        self.set_dot("#f59e0b")
        self.set_status("Подключение…", "#f59e0b")
        self._video.setText("⏳")
        self._video.setStyleSheet(
            "color:#64748b;font-size:20px;background:#0a0d14;border:none;"
            "qproperty-alignment:AlignCenter;"
        )
        self._worker = make_frame_worker(url, fps)
        self._worker.frame_ready.connect(self._on_frame, Qt.QueuedConnection)
        self._worker.error.connect(self.show_error, Qt.QueuedConnection)
        self._worker.start()

    def stop_stream(self):
        if self._worker:
            w = self._worker
            self._worker = None
            w.stop()  # убивает FFmpeg proc мгновенно; для OpenCV — ставит _active=False
            # terminate() через 500мс если поток ещё жив (OpenCV fallback)
            import threading as _thr
            def _force_stop(_w=w):
                if _w.isRunning():
                    _w.terminate()
                    _w.wait(1000)
            _thr.Thread(target=_force_stop, daemon=True).start()
            if not hasattr(self, '_graveyard'):
                self._graveyard = []
            self._graveyard.append(w)
            def _on_finished(_w=w):
                try:
                    if hasattr(self, "_graveyard") and _w in self._graveyard:
                        self._graveyard.remove(_w)
                except Exception:
                    pass
            w.finished.connect(_on_finished)
        self.set_dot("#475569")
        self.set_status("")
        self._video.setPixmap(QPixmap())
        self._video.setText("—")
        self._video.setStyleSheet(
            "color:#334155;font-size:11px;background:#0a0d14;border:none;"
            "qproperty-alignment:AlignCenter;"
        )

    def _on_frame(self, qi):
        self.set_dot("#22c55e")
        self.set_status("• live", "#22c55e")
        self.show_frame(qi)

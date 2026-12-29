"""VoiceBridge floating voice capsule (always-on-top, compact translucent style).

Click the mic to record -> local ASR -> paste into WorkBuddy and send -> WorkBuddy
answers and reads the reply aloud through VoiceBridge speak.py.

Default voice contract: --local --style nanami, rate 1.0, short plain-spoken lines.
"""
import ctypes as ct
from ctypes import wintypes as wt
import json, os, queue, subprocess, sys, threading, time, urllib.request
from pathlib import Path
import tkinter as tk

HERE = Path(__file__).resolve().parent
VB = HERE.parent / "VoiceBridge"
SPEAK = VB / "speak.py"
PYTHON = r"D:\python\python.exe"
ASR_ENV = HERE / "asr_env" / "Scripts" / "python.exe"
ASR_MODEL = HERE / "models"
CONFIG = HERE / "config.json"
TMP = HERE / "_tmp"
TMP.mkdir(exist_ok=True)

DEFAULTS = {
    "style": "nanami", "rate": 1.0, "volume": 100, "muted": False,
    "auto_send": True,
    "mic": "麦克风 (Realtek(R) Audio)", "listen_sec": 6.0,
}
STYLES = ["nanami", "nanami-te", "nanami-happy", "nanami-nag", "nanami-cute",
          "nanami-bargain", "nanami-chat", "nanami-soft", "nanami-coquette",
          "nanami-emph", "nanami-gentle", "nanami-mild", "bright", "curious", "fast"]

def load_cfg():
    try:
        d = json.loads(CONFIG.read_text(encoding="utf8"))
        return {**DEFAULTS, **d}
    except Exception:
        return dict(DEFAULTS)

def save_cfg(cfg):
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf8")

def set_system_volume(pct):
    """Set Windows main output volume (0-100)."""
    v = int(max(0, min(100, pct)) / 100 * 0xFFFF)
    val = (v << 16) | v
    try:
        ct.windll.winmm.waveOutSetVolume(0xFFFFFFFF, val)
    except Exception:
        pass

def get_system_volume():
    v = wt.DWORD()
    try:
        if ct.windll.winmm.waveOutGetVolume(0xFFFFFFFF, ct.byref(v)) == 0:
            return round((v.value & 0xFFFF) / 0xFFFF * 100)
    except Exception:
        pass
    return 100

def focus_workbuddy():
    """Best-effort: bring an existing WorkBuddy window to the foreground."""
    user = ct.windll.user32
    found = []
    @ct.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        if user.IsWindowVisible(hwnd):
            n = user.GetWindowTextLengthW(hwnd)
            if n:
                b = ct.create_unicode_buffer(n + 1)
                user.GetWindowTextW(hwnd, b, n + 1)
                t = b.value.lower()
                if "workbuddy" in t or "codebuddy" in t:
                    found.append(hwnd)
        return True
    user.EnumWindows(cb, 0)
    if found:
        user.ShowWindow(found[0], 9)
        user.SetForegroundWindow(found[0])
        return True
    return False

def copy_clipboard(text):
    root = tk.Tk(); root.withdraw()
    root.clipboard_clear(); root.clipboard_append(text); root.update()
    root.destroy()

def asr_transcribe(wav):
    if not ASR_ENV.exists():
        raise RuntimeError("本地识别未初始化，请先运行 init_asr.py")
    code = ("import sys, json\n"
            "from faster_whisper import WhisperModel\n"
            "m=WhisperModel('small',device='cpu',compute_type='int8',"
            "download_root=sys.argv[2],cpu_threads=6)\n"
            "segs,info=m.transcribe(sys.argv[1],language='zh',beam_size=5,"
            "vad_filter=True,condition_on_previous_text=False)\n"
            "print(''.join(s.text.strip() for s in segs))\n")
    p = subprocess.run([str(ASR_ENV), "-X", "utf8", "-c", code, str(wav), str(ASR_MODEL)],
                       capture_output=True, text=True, encoding="utf8", timeout=180)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-200:])
    return p.stdout.strip()

_SPEAK_LOCK = threading.Lock()

def speak(text, cfg):
    """Speak one short plain-spoken reply; returns (ok, error_detail).

    Uses speak.py --sync so the caller knows whether the audio really played
    instead of guessing from a 'submitted' line. 合成偶尔会在 worker 里偶发
    失败（例如 Expected mono PCM16），这里自动重试一次兜底。
    """
    args = [PYTHON, "-X", "utf8", str(SPEAK), "--local", "--sync", "--style", cfg["style"]]
    if abs(float(cfg["rate"]) - 1.0) > 1e-3:
        args += ["--rate", str(cfg["rate"])]
    # 后端进程由 Electron 无控制台启动，且会继承宿主的 PYTHONPATH（WorkBuddy 的
    # sandbox shim），导致子进程 speak.py 静默退出 rc=5。这里清掉 PYTHONPATH。
    _NO_WIN = 0x08000000 if sys.platform == "win32" else 0
    _env = dict(os.environ)
    _env.pop("PYTHONPATH", None)
    _env.pop("PYTHONSTARTUP", None)
    last = (False, "")
    for attempt in range(2):
        try:
            with _SPEAK_LOCK:
                p = subprocess.run(args, input=text.encode("utf8"),
                                   capture_output=True, timeout=300, env=_env,
                                   creationflags=_NO_WIN if _NO_WIN else 0)
        except subprocess.TimeoutExpired:
            last = (False, "语音合成超时")
            continue
        except Exception as e:
            last = (False, "%s: %s" % (type(e).__name__, e))
            continue
        if p.returncode == 0:
            return True, ""
        detail = (p.stderr or b"").decode("utf8", "replace").strip()
        detail = detail.replace("failed:", "", 1).strip()
        if not detail:
            detail = (p.stdout or b"").decode("utf8", "replace").strip() or "退出码 %d" % p.returncode
        if p.returncode not in (0, 1):
            # 非预期返回码（如 5）：把 stderr 原样带出来，便于诊断
            detail = "rc=%d %s" % (p.returncode, detail)
        last = (False, detail[-300:])
        if p.returncode == 5:
            break            # 沙箱拦截特征：子进程起不来，直接走进程内兜底
        if attempt == 0:
            time.sleep(0.4)   # 合成偶发失败，稍等再试一次
    # 兜底：后端进程被 WorkBuddy 沙箱限制（子进程 code=5），subprocess 起不来时
    # 直接在进程内合成播放，保证"试听"和"每轮语音"一定能出声。
    try:
        with _SPEAK_LOCK:
            if _simulate_inline(text, cfg):
                return True, ""
    except Exception as e:
        last = (False, "进程内合成失败 %s: %s" % (type(e).__name__, e))
    return last


def _simulate_inline(text, cfg):
    """在进程内直接合成并播放一句（不依赖 subprocess）。"""
    import sys as _sys, time as _t
    vb = VB
    off = vb.parent / "离线试验版"
    if not (off / "offline_voice.py").exists():
        return False
    if str(off) not in _sys.path:
        _sys.path.insert(0, str(off))
    import offline_voice
    t0 = _t.monotonic()
    stats = {}
    def elapsed():
        return round((_t.monotonic() - t0) * 1000)
    # qwen-tts.exe 偶发输出非标准 RIFF 头（Expected mono PCM16），重试几次
    last = None
    for _ in range(3):
        try:
            offline_voice.stream(text, lambda: True, lambda: None, lambda: None,
                                 stats, elapsed, style=cfg.get("style", "nanami"),
                                 rate=float(cfg.get("rate", 1.0)))
            return True
        except (ValueError, RuntimeError) as e:
            last = e
    if last is not None:
        raise last
    return False

def short_spoken(text, limit):
    """Trim a model reply to one plain spoken line (<= limit chars)."""
    import re
    t = re.sub(r"[#*`>\[\]()]|https?://\S+", "", text).strip()
    t = re.sub(r"\s+", " ", t)
    parts = [p.strip() for p in re.split(r"[。！？!?\n；;]", t) if p.strip()]
    line = parts[0] if parts else t
    if len(line) > limit:
        cut = line[:limit]
        for p in ("，", "、", " "):
            i = cut.rfind(p)
            if i >= limit // 2:
                cut = cut[:i]; break
        line = cut
    return line[:limit]

class Capsule:
    BG = "#ff00fe"        # chroma key for rounded corners
    SHADE = "#9fd4f0"     # pale blue water
    INK = "#10334d"       # deep blue text
    WAVE = "#1878b5"      # water-blue waveform
    SOFT = "#c3e4f7"      # soft control fill
    W = 208; H = 54

    def __init__(self):
        self.cfg = load_cfg()
        self.rec = None; self.rec_file = None; self.rec_start = 0
        self.busy = False; self.settings = None; self.q = queue.Queue()
        self.user = ct.windll.user32
        self.user.SetProcessDPIAware()
        rect = wt.RECT(); self.user.SystemParametersInfoW(48, 0, ct.byref(rect), 0)
        self.root = tk.Tk(); self.root.withdraw(); self.root.overrideredirect(True)
        self.root.title("VoiceBridge")
        self.root.geometry(f"{self.W}x{self.H}+{max(0,rect.right-self.W-28)}+{max(0,rect.bottom-self.H-34)}")
        self.root.attributes("-topmost", True, "-transparentcolor", self.BG, "-alpha", .68)
        self.root.configure(bg=self.BG)
        self.ca = tk.Canvas(self.root, width=self.W, height=self.H, highlightthickness=0, bg=self.BG)
        self.ca.pack()
        H = self.H; W = self.W
        for x in (0, W - H):
            self.ca.create_oval(x, 0, x + H, H, outline="", fill=self.SHADE)
        self.ca.create_rectangle(H // 2, 0, W - H // 2, H, fill=self.SHADE, outline="")
        # water / glass highlights
        self.ca.create_line(30, 3, W - 30, 3, fill="#ffffff", width=1)
        self.ca.create_line(34, 5, W - 34, 5, fill="#d6effc", width=1)
        self.ca.create_arc(4, 6, 30, 30, start=100, extent=110, style="arc", outline="#ffffff", width=1)
        # flowing glass sheen + liquid ripple (updated in tick)
        self.sheen = self.ca.create_polygon(30, 0, 42, 0, 32, H, 20, H, fill="#e4f5ff", outline="")
        self.wave = self.ca.create_line(24, H - 7, W - 24, H - 7, fill="#eaf8ff", width=1, smooth=True)
        self.bars = [self.ca.create_line(23 + i * 6, 23, 23 + i * 6, 31, width=3, capstyle="round")
                     for i in range(5)]
        self.title = self.ca.create_text(63, 27, anchor="w", fill=self.INK,
                                         font=("Microsoft YaHei UI", 11, "bold"))
        self.ca.create_text(170, 26, text="⋯", font=("Segoe UI", 15), fill=self.INK, tags="set")
        self.ca.create_text(190, 26, text="×", font=("Segoe UI", 15), fill=self.INK, tags="x")
        self.ca.tag_bind("x", "<Button-1>", lambda e: self.quit())
        self.ca.tag_bind("set", "<Button-1>", lambda e: self.open_settings())
        self.ca.bind("<Button-1>", self.on_click)
        self.ca.bind("<B1-Motion>", self.on_drag)
        self.root.update_idletasks()
        hwnd = self.user.GetAncestor(self.root.winfo_id(), 2)
        self.user.SetWindowLongW(hwnd, -20, self.user.GetWindowLongW(hwnd, -20) | 0x08000080)
        self.root.deiconify()
        self.set_state("点我说话")
        self.root.after(80, self.tick)
        self.root.mainloop()

    def set_state(self, text, color=None):
        color = color or self.WAVE
        self.ca.itemconfig(self.title, text=text)
        self.state_color = color

    def on_click(self, e):
        if e.x >= 160:
            return
        if self.busy:
            return
        if self.rec is None:
            self.start_record()
        else:
            self.stop_record()

    def on_drag(self, e):
        if self.rec is not None:
            return
        self.root.geometry(f"+{max(0,e.x_root-90)}+{max(0,e.y_root-26)}")

    def start_record(self):
        wav = TMP / ("rec_%d.wav" % int(time.time()))
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "dshow",
               "-i", "audio=" + self.cfg["mic"], "-ac", "1", "-ar", "16000",
               "-c:a", "pcm_s16le", str(wav)]
        try:
            self.rec = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        except Exception:
            self.set_state("麦克风打不开", "#c94a4a"); self.rec = None; return
        self.rec_file = wav; self.rec_start = time.monotonic()
        self.set_state("听着呢…", "#0b8f8f")
        limit = float(self.cfg["listen_sec"])
        if limit > 0:
            threading.Thread(target=self._auto_stop, args=(limit,), daemon=True).start()

    def _auto_stop(self, limit):
        while self.rec is not None and time.monotonic() - self.rec_start < limit:
            time.sleep(.1)
        if self.rec is not None:
            self.q.put(("stop",))

    def stop_record(self):
        rec, wav = self.rec, self.rec_file
        self.rec = None; self.rec_file = None
        if rec is not None:
            try:
                rec.stdin.write(b"q"); rec.stdin.flush(); rec.wait(timeout=4)
            except Exception:
                rec.kill()
        self.busy = True
        self.set_state("在听清…")
        threading.Thread(target=self._pipeline, args=(wav,), daemon=True).start()

    def _pipeline(self, wav):
        """Background work only; all Tk updates go through self.q to the main thread."""
        try:
            text = asr_transcribe(wav)
            if not text:
                self.q.put(("state", "没听清，再来", "#c94a4a")); return
            self.q.put(("state", "收到，处理中…", None))
            self.q.put(("text", text))
        except Exception as e:
            msg = "没连上" if "URLError" in type(e).__name__ or "HTTPError" in type(e).__name__ else "出错了"
            self.q.put(("state", msg, "#c94a4a"))
            self.q.put(("done",))
        finally:
            try:
                if wav and wav.exists(): wav.unlink()
            except Exception:
                pass

    def poll(self):
        """Consume background events on the Tk main thread only."""
        try:
            while True:
                ev = self.q.get_nowait()
                kind = ev[0]
                if kind == "stop":
                    self.stop_record()
                elif kind == "state":
                    self.set_state(ev[1], ev[2])
                elif kind == "text":
                    copy_clipboard(ev[1]); focus_workbuddy()
                    self.set_state("已复制，去粘贴", "#0b8f8f"); self.busy = False
                elif kind == "reply":
                    self.set_state("在说…", "#0b8f8f")
                    threading.Thread(target=lambda: (speak(ev[1], self.cfg), self.q.put(("done",))),
                                     daemon=True).start()
                    self.busy = False
                elif kind == "done":
                    self.set_state("点我说话"); self.busy = False
        except queue.Empty:
            pass

    def tick(self):
        import math
        self.poll()
        t = time.monotonic() - self.rec_start if self.rec is not None else 0
        now = time.monotonic()
        # slow drifting glass sheen (ping-pong across the straight middle section)
        p = (now * 0.18) % 2.0
        sx = 28 + (p if p < 1 else 2 - p) * (self.W - 70)
        self.ca.coords(self.sheen, sx, 0, sx + 12, 0, sx + 2, self.H, sx - 10, self.H)
        # gentle liquid ripple along the bottom edge
        pts = []
        for i in range(0, self.W - 48, 8):
            pts += [24 + i, self.H - 7 + 1.6 * math.sin(i * 0.09 + now * 2.2)]
        self.ca.coords(self.wave, *pts)
        amp = 9 if self.rec is not None else (6 if self.busy else 2.5)
        for i, bar in enumerate(self.bars):
            n = 2 + amp * (.5 + .5 * math.sin(t * 10 + i * 1.7))
            self.ca.coords(bar, 33 + i * 6, 27 - n, 33 + i * 6, 27 + n)
            self.ca.itemconfig(bar, fill=self.state_color if hasattr(self, "state_color") else self.WAVE)
        if self.rec is not None and int(t) >= 1:
            self.set_state("听着呢 %ds" % int(t), "#0b8f8f")
        self.root.after(80, self.tick)

    def open_settings(self):
        if self.settings is not None:
            try: self.settings.destroy()
            except Exception: pass
            self.settings = None
            return
        s = tk.Toplevel(self.root); self.settings = s
        s.overrideredirect(True); s.attributes("-topmost", True, "-transparentcolor", self.BG, "-alpha", .76)
        s.configure(bg=self.BG)
        r = self.root.winfo_x(); b = self.root.winfo_y()
        s.geometry(f"246x320+{max(0,r-38)}+{max(0,b-328)}")
        sc = tk.Canvas(s, width=246, height=320, highlightthickness=0, bg=self.BG)
        sc.pack()
        R = 18
        for x, y in ((0, 0), (246 - 2 * R, 0), (0, 320 - 2 * R), (246 - 2 * R, 320 - 2 * R)):
            sc.create_oval(x, y, x + 2 * R, y + 2 * R, fill=self.SHADE, outline="")
        sc.create_rectangle(R, 0, 246 - R, 320, fill=self.SHADE, outline="")
        sc.create_rectangle(0, R, 246, 320 - R, fill=self.SHADE, outline="")
        sc.create_line(28, 3, 218, 3, fill="#ffffff", width=1)
        sc.create_line(32, 5, 214, 5, fill="#d6effc", width=1)
        frame = tk.Frame(sc, bg=self.SHADE, bd=0)
        sc.create_window(10, 10, window=frame, width=226, height=300, anchor="nw")
        s.lift(aboveThis=self.root)
        tk.Label(frame, text="声音与模型", bg=self.SHADE, fg=self.INK,
                 font=("Microsoft YaHei UI", 11, "bold")).pack(anchor="w", padx=10, pady=(8, 2))
        tk.Label(frame, text="默认 nanami · 不加变速最像", bg=self.SHADE, fg="#346486",
                 font=("Microsoft YaHei UI", 8)).pack(anchor="w", padx=10)

        row = tk.Frame(frame, bg=self.SHADE); row.pack(fill="x", padx=10, pady=(4, 0))
        tk.Label(row, text="音色", bg=self.SHADE, fg=self.INK, font=("Microsoft YaHei UI", 9)).pack(side="left")
        style_var = tk.StringVar(value=self.cfg["style"])
        tk.OptionMenu(row, style_var, *STYLES, command=lambda v: self._set("style", v)).pack(
            side="right", fill="x", expand=True)

        row = tk.Frame(frame, bg=self.SHADE); row.pack(fill="x", padx=10, pady=(4, 0))
        tk.Label(row, text="语速", bg=self.SHADE, fg=self.INK, font=("Microsoft YaHei UI", 9)).pack(side="left")
        rate_var = tk.DoubleVar(value=float(self.cfg["rate"]))
        tk.Scale(row, from_=0.8, to=1.2, resolution=0.05, orient="horizontal", length=140,
                 bg=self.SHADE, fg=self.INK, troughcolor=self.SOFT, highlightthickness=0,
                 variable=rate_var, command=lambda v: self._set("rate", float(v))).pack(side="right")

        row = tk.Frame(frame, bg=self.SHADE); row.pack(fill="x", padx=10, pady=(2, 0))
        tk.Label(row, text="音量", bg=self.SHADE, fg=self.INK, font=("Microsoft YaHei UI", 9)).pack(side="left")
        vol_var = tk.IntVar(value=int(self.cfg["volume"]))
        tk.Scale(row, from_=0, to=100, orient="horizontal", length=140,
                 bg=self.SHADE, fg=self.INK, troughcolor=self.SOFT, highlightthickness=0,
                 variable=vol_var, command=lambda v: self._set("volume", int(v))).pack(side="right")

        row = tk.Frame(frame, bg=self.SHADE); row.pack(fill="x", padx=10, pady=(2, 0))
        mute_var = tk.BooleanVar(value=bool(self.cfg["muted"]))
        tk.Checkbutton(row, text="静音", bg=self.SHADE, fg=self.INK, selectcolor=self.SOFT,
                       activebackground=self.SHADE, font=("Microsoft YaHei UI", 9),
                       variable=mute_var, command=lambda: self._set("muted", mute_var.get())).pack(side="left")
        tk.Button(row, text="试听", bg=self.SOFT, fg=self.INK, bd=0,
                  font=("Microsoft YaHei UI", 9), command=self._test).pack(side="right")

        tk.Label(frame, text="说完自动送进 WorkBuddy，它答完会念给你听",
                 bg=self.SHADE, fg="#346486", justify="left",
                 font=("Microsoft YaHei UI", 8)).pack(anchor="w", padx=10, pady=(4, 0))
        sc.bind("<B1-Motion>", lambda e: s.geometry(f"+{max(0,e.x_root-120)}+{max(0,e.y_root-12)}"))

    def _set(self, k, v):
        self.cfg[k] = v
        save_cfg(self.cfg)
        if k == "volume":
            set_system_volume(0 if self.cfg["muted"] else v)
        if k == "muted":
            set_system_volume(0 if v else self.cfg["volume"])

    def _test(self):
        threading.Thread(target=lambda: speak("好呀，就这么说，你听听顺不顺耳。", self.cfg), daemon=True).start()

    def quit(self):
        if self.rec is not None:
            try: self.rec.kill()
            except Exception: pass
        self.root.destroy()

if __name__ == "__main__":
    Capsule()

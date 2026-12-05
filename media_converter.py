"""CircuitBridge Media Converter v7.8.2 - Tkinter front end (conversion logic lives in cb_core.py)."""
import os, sys, re, json, time, shutil, queue, threading, subprocess, tempfile, webbrowser
from concurrent.futures import ThreadPoolExecutor
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import cb_core as core

try:                                    # optional drag & drop support
    from tkinterdnd2 import TkinterDnD, DND_FILES
    HAVE_DND = True
except Exception:
    HAVE_DND = False

APP_NAME = "CircuitBridge Media Converter"
WF_W, WF_H = 700, 110        # waveform canvas size
PALETTES = {
    False: dict(bg="#f1f4fa", card="#ffffff", field="#ffffff", btn="#e9eef7", line="#dfe5f0", fg="#101b2e", muted="#62728a",
                accent="#2563eb", accent_hover="#1d4fd0", accent_fg="#ffffff", sel="#dbe7fd", zebra="#f7f9fd",
                ok="#12803c", ok_bg="#e4f5ea", bad="#c62828",
                hero="#0a2147", hero2="#2358d6", hero_fg="#ffffff", hero_sub="#c3d3ef", hero_btn="#4a7be8", hero_btn_hover="#6a93ee"),
    True:  dict(bg="#0e1522", card="#172131", field="#1f2b3d", btn="#243246", line="#2a384d", fg="#eef2f8", muted="#9aabc0",
                accent="#5b9bff", accent_hover="#7bb0ff", accent_fg="#06101f", sel="#27456f", zebra="#1b2638",
                ok="#4cd07d", ok_bg="#163528", bad="#ff7b72",
                hero="#060b15", hero2="#173766", hero_fg="#ffffff", hero_sub="#9db2d2", hero_btn="#2a4a82", hero_btn_hover="#3a5fa3"),
}


def _hex(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _mix(c1, c2, t):
    a, b = _hex(c1), _hex(c2)
    return "#%02x%02x%02x" % tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))




def settings_path():
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = os.path.join(base, "CircuitBridgeMediaConverter")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "settings.json")


try:
    import tkinter.font as tkfont
except Exception:                       # (headless tests use a stand-in for tkinter)
    tkfont = None


class RoundButton:
    """A rounded, themed button drawn on a small canvas (hover, press, disabled and keyboard focus states).
    Works like the ttk buttons it replaces: pack/grid, configure(text=...), state(["disabled"])."""
    KINDS = ("accent", "neutral", "hero", "success")

    def __init__(self, app, parent, text, command, kind="neutral", surface="card", big=False):
        self.cv = tk.Canvas(parent, highlightthickness=0, bd=0, takefocus=1, cursor="hand2")
        self.app, self.command, self.kind, self.surface, self.big = app, command, kind, surface, big
        self.text = text; self.disabled = False; self._hover = self._down = self._focus = False
        self.w = self.h = 0
        for ev, fn in (("<Enter>", self._enter), ("<Leave>", self._leave), ("<ButtonPress-1>", self._press),
                       ("<ButtonRelease-1>", self._release), ("<FocusIn>", self._focus_in), ("<FocusOut>", self._focus_out),
                       ("<Return>", self._key), ("<space>", self._key)):
            self.cv.bind(ev, fn)
        app._round_buttons.append(self)
        self.restyle()

    # --- look
    def _font(self):
        return ("Segoe UI", 12 if self.big else 10, "bold" if (self.big or self.kind != "neutral") else "normal")

    def _colors(self, p):
        k = self.kind
        if self.disabled:
            return dict(fill=p["line"], line=p["line"], fg=p["muted"])
        if k == "accent":
            return dict(fill=p["accent_hover"] if (self._hover or self._down) else p["accent"], line=p["accent"], fg=p["accent_fg"])
        if k == "hero":
            return dict(fill=p["hero_btn_hover"] if (self._hover or self._down) else p["hero_btn"], line=p["hero_btn"], fg=p["hero_fg"])
        if k == "success":
            return dict(fill=p["card"] if (self._hover or self._down) else p["ok_bg"], line=p["ok"], fg=p["ok"])
        return dict(fill=p["sel"] if (self._hover or self._down) else p["btn"], line=p["line"], fg=p["fg"])

    def _measure(self):
        f = self._font()
        try:
            fo = tkfont.Font(font=f); return int(fo.measure(self.text)), int(fo.metrics("linespace"))
        except Exception:
            return len(self.text) * (9 if self.big else 7), (20 if self.big else 16)

    def restyle(self):
        p = PALETTES[self.app.dark.get()]; sc = self.app.scale
        tw, th = self._measure()
        padx, pady = (34, 12) if self.big else (16, 7)
        self.w, self.h = tw + int(2 * padx * sc), th + int(2 * pady * sc)
        self.cv.configure(width=self.w, height=self.h, bg=p[self.surface])
        self._draw(p)

    def _draw(self, p=None):
        p = p or PALETTES[self.app.dark.get()]
        c = self._colors(p); cv = self.cv; w, h = self.w, self.h
        r = min(int((12 if self.big else 9) * self.app.scale), h // 2)
        cv.delete("all")
        o = 2 if (self._focus and not self.disabled) else 1
        x1, y1, x2, y2 = o, o, w - o, h - o
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
               x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        cv.create_polygon(pts, smooth=True, splinesteps=16, fill=c["fill"],
                          outline=p["accent"] if (self._focus and not self.disabled) else c["line"], width=o)
        cv.create_text(w // 2, h // 2 + (1 if self._down else 0), text=self.text, fill=c["fg"], font=self._font())

    # --- behaviour
    def _enter(self, e=None): self._hover = True; self._draw()
    def _leave(self, e=None): self._hover = self._down = False; self._draw()
    def _focus_in(self, e=None): self._focus = True; self._draw()
    def _focus_out(self, e=None): self._focus = False; self._draw()

    def _press(self, e=None):
        if self.disabled: return
        self._down = True; self._draw()
        try: self.cv.focus_set()
        except Exception: pass

    def _release(self, e=None):
        was = self._down; self._down = False; self._draw()
        try: inside = 0 <= e.x <= self.w and 0 <= e.y <= self.h
        except Exception: inside = True
        if was and inside and not self.disabled and self.command: self.command()

    def _key(self, e=None):
        if not self.disabled and self.command: self.command()

    # --- ttk-like API
    def configure(self, **kw):
        if "text" in kw: self.text = kw["text"]; self.restyle()
        if "state" in kw: self.disabled = (kw["state"] == "disabled"); self._draw()
        if "command" in kw: self.command = kw["command"]

    config = configure

    def state(self, spec=None):
        for st in (spec or []):
            if st == "disabled": self.disabled = True
            elif st == "!disabled": self.disabled = False
        self._draw(); return ()

    def invoke(self): self._key()
    def pack(self, **kw): return self.cv.pack(**kw)
    def grid(self, **kw): return self.cv.grid(**kw)
    def place(self, **kw): return self.cv.place(**kw)
    def __getattr__(self, name):                       # bind, after, winfo_* ... go to the canvas
        if name == "cv": raise AttributeError(name)
        return getattr(self.cv, name)


class Tooltip:
    """Small hover hint for a widget."""
    def __init__(self, widget, text, delay=500):
        self.widget, self.text, self.delay, self.tw, self.job = widget, text, delay, None, None
        widget.bind("<Enter>", self._enter, add="+"); widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _enter(self, _e=None):
        self._hide()
        try: self.job = self.widget.after(self.delay, self._show)
        except Exception: self.job = None

    def _show(self):
        try:
            x = self.widget.winfo_rootx() + 12; y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            self.tw = tk.Toplevel(getattr(self.widget, "cv", self.widget)); self.tw.wm_overrideredirect(True); self.tw.wm_geometry(f"+{x}+{y}")
            tk.Label(self.tw, text=self.text, bg="#1f2937", fg="#ffffff", padx=9, pady=5, font=("Segoe UI", 9),
                     justify="left", wraplength=320).pack()
        except Exception:
            self.tw = None

    def _hide(self, _e=None):
        try:
            if self.job: self.widget.after_cancel(self.job)
        except Exception: pass
        self.job = None
        if self.tw is not None:
            try: self.tw.destroy()
            except Exception: pass
            self.tw = None


class App:
    def __init__(self, root):
        self.root = root
        root.title(f"{APP_NAME} v{core.VERSION}")
        ico = core.find_resource("app.ico")
        if ico and os.name == "nt":
            try: root.iconbitmap(ico)
            except Exception: pass
        try: self.scale = min(max(float(root.winfo_fpixels("1i")) / 96.0, 1.0), 2.5)
        except Exception: self.scale = 1.0
        self._saved_size = None
        self._load_settings_early()
        self._min_w, self._min_h = int(820 * self.scale), int(640 * self.scale)
        w, h = int(940 * self.scale), int(780 * self.scale)
        if self._saved_size:
            sw, sh = (int(x) for x in self._saved_size.split("x"))
            if sw >= self._min_w and sh >= self._min_h: w, h = sw, sh
        self._cur_w, self._cur_h = w, h
        root.geometry(f"{w}x{h}")
        root.minsize(min(self._min_w, 640), 480)         # refined by _fit_window once the content is measured
        self.settings_win = self.settings_nb = self.wave_canvas = self.log_text = self.br_combo = self.cover_label = None
        self._round_buttons = []; self._badges = []; self._log_buf = []; self._syncing = False; self._t0 = 0.0; self._label = ""; self.banner_folder = ""
        self.items = {}            # tree iid -> path
        self.probes = {}           # path -> core.Probe
        self.counter = 0
        self.q = queue.Queue()
        self.running = False
        self.cancel_ev = threading.Event()
        self.dl_cancel = threading.Event(); self.dl_active = False; self.dl_installing = False
        self.dl_folder = os.path.join(os.path.expanduser("~"), "Music", "CircuitBridge Downloads")
        self.preview_proc = None; self.preview_paused = False; self._shown = None
        self.wave_png = None
        self.wave_photo = None
        self.wave_dur = None
        self.wave_msg = "Generate a waveform, then drag on it to set Start / End (double-click clears)."
        self.wave_drag = None
        self.wave_anchor = 0
        self.cover = ""

        V = tk.StringVar
        self.dark = tk.BooleanVar(value=False)
        self.preset = V(value="Custom")
        self.choice = V(value=core.SIMPLE_CHOICES[0][0]); self.choice_help = V(value=core.SIMPLE_CHOICES[0][2])
        self.out_note = V(value="")
        self.output = V(value=os.path.join(os.path.expanduser("~"), "Music", "CircuitBridge Output"))
        self.same_folder = tk.BooleanVar(value=False)
        self.open_when_done = tk.BooleanVar(value=False)
        self.format = V(value="mp3"); self.bitrate = V(value="192k")
        self.sample_rate = V(value="Original"); self.channels = V(value="Original")
        self.suffix = V(value="_converted")
        self.jobs = V(value="1")
        self.crossfade = V(value="0")
        self.file_trim = {}       # tree iid -> (start, end) overriding the global Start/End
        self.start = V(); self.end = V(); self.speed = V(value="1.0")
        self.volume = V(value="0"); self.normalize = tk.BooleanVar(value=False)
        self.fade_in = V(value="0"); self.fade_out = V(value="0")
        self.keep_meta = tk.BooleanVar(value=True); self.auto_title = tk.BooleanVar(value=False)
        self.meta = {k: V() for k in ("title", "artist", "album", "date", "genre", "track", "comment")}
        self.status = V(value="Ready \u2013 add your files to begin."); self.estimate = V(value="")

        self.tool_dir = ""          # folder chosen via 'Locate FFmpeg' (remembered)
        self.installing = False
        self._load_settings()
        self._build()
        self._theme()
        self._fit_window()
        self._check_tools()
        for v in (self.format, self.bitrate, self.sample_rate, self.channels, self.start, self.end,
                  self.speed, self.normalize):
            v.trace_add("write", lambda *a: self._update_estimate())
        for v in (self.format, self.bitrate, self.sample_rate, self.channels, self.normalize):
            v.trace_add("write", lambda *a: self._sync_choice())
        self._sync_choice(); self._sync_out_state(); self._sync_empty()
        self.format.trace_add("write", lambda *a: self._sync_bitrate_state())
        for v in (self.start, self.end):
            v.trace_add("write", lambda *a: self._wf_draw())
        self._sync_bitrate_state()
        root.protocol("WM_DELETE_WINDOW", self._on_close)
        root.after(100, self._poll)

    def _fit_window(self):
        """Fit the window to its content, keep it fully on the screen (above the taskbar) and centre it."""
        r = self.root; sc = self.scale
        try:
            r.update_idletasks()
            need_w = int(self._body.winfo_reqwidth()) + int(24 * sc)
            need_h = int(self.hero.winfo_reqheight()) + int(self._body.winfo_reqheight()) + int(self.bar.winfo_reqheight())
            sw, sh = int(r.winfo_screenwidth()), int(r.winfo_screenheight())
        except Exception:
            return
        if need_h < 250 or sh < 400:               # no real measurements available
            return
        avail_w, avail_h = sw - int(40 * sc), sh - int(100 * sc)         # window frame, title bar and taskbar
        min_w, min_h = min(max(need_w, 640), avail_w), min(int(520 * sc), avail_h)
        w = self._cur_w if self._saved_size else max(self._cur_w, need_w)
        h = self._cur_h if self._saved_size else need_h
        w, h = min(max(int(w), min_w), avail_w), min(max(int(h), min_h), avail_h)
        x, y = max(0, (sw - w - int(16 * sc)) // 2), max(0, (sh - int(80 * sc) - h) // 2)
        r.minsize(min_w, min_h); r.geometry(f"{w}x{h}+{x}+{y}")

    # ------------------------------------------------------------ settings
    def _load_settings_early(self):
        """Window size is needed before the rest of the settings (the window is created first)."""
        try:
            with open(settings_path(), "r", encoding="utf-8") as f:
                geo = json.load(f).get("size")
            if isinstance(geo, str) and re.fullmatch(r"\d{3,5}x\d{3,5}", geo): self._saved_size = geo
        except Exception:
            pass

    def _load_settings(self):
        try:
            with open(settings_path(), "r", encoding="utf-8") as f:
                s = json.load(f)
        except Exception:
            return
        for key, var in (("output", self.output), ("format", self.format), ("bitrate", self.bitrate),
                         ("sample_rate", self.sample_rate), ("channels", self.channels), ("suffix", self.suffix),
                         ("dark", self.dark), ("same_folder", self.same_folder), ("normalize", self.normalize),
                         ("open_when_done", self.open_when_done), ("keep_meta", self.keep_meta),
                         ("auto_title", self.auto_title), ("jobs", self.jobs)):
            if key in s:
                try: var.set(s[key])
                except Exception: pass
        td = s.get("tool_dir")
        if isinstance(td, str) and td:
            found = core.add_tool_dir(td)
            if found: self.tool_dir = found

    def _save_settings(self):
        keys = dict(output=self.output, format=self.format, bitrate=self.bitrate, sample_rate=self.sample_rate,
                    channels=self.channels, suffix=self.suffix, dark=self.dark, same_folder=self.same_folder,
                    normalize=self.normalize, open_when_done=self.open_when_done, keep_meta=self.keep_meta,
                    auto_title=self.auto_title, jobs=self.jobs)
        try:
            with open(settings_path(), "w", encoding="utf-8") as f:
                data = {k: v.get() for k, v in keys.items()}
                data["tool_dir"] = self.tool_dir
                g = self.root.geometry()
                m = re.match(r"(\d+)x(\d+)", g) if isinstance(g, str) else None
                if m: data["size"] = f"{m.group(1)}x{m.group(2)}"
                json.dump(data, f, indent=2)
        except Exception:
            pass

    # ------------------------------------------------------------ UI
    def _scroll_body(self, root):
        """The middle of the window scrolls when the screen is too small, so nothing can be cut off."""
        outer = ttk.Frame(root); outer.pack(fill="both", expand=True)
        cv = tk.Canvas(outer, highlightthickness=0, bd=0)
        vs = ttk.Scrollbar(outer, orient="vertical", command=cv.yview)
        cv.configure(yscrollcommand=vs.set); cv.pack(side="left", fill="both", expand=True)
        body = ttk.Frame(cv, padding=(28, 18, 28, 6))
        self._body_outer, self._scroll_cv, self._scroll_bar, self._body = outer, cv, vs, body
        self._scroll_win = cv.create_window(0, 0, window=body, anchor="nw")
        self._scroll_active = False
        cv.bind("<Configure>", lambda e: self._fit_scroll())
        body.bind("<Configure>", lambda e: self._fit_scroll())
        root.bind_all("<MouseWheel>", self._on_wheel)
        return body

    def _fit_scroll(self):
        cv, body = self._scroll_cv, self._body
        try:
            cw, ch, need = int(cv.winfo_width()), int(cv.winfo_height()), int(body.winfo_reqheight())
        except Exception:
            return
        if cw < 20 or ch < 20: return
        full = max(ch, need)                                   # taller than the window: scroll; shorter: let the file list grow
        cv.itemconfigure(self._scroll_win, width=cw, height=full)
        cv.configure(scrollregion=(0, 0, cw, full))
        active = need > ch
        if active != self._scroll_active:
            self._scroll_active = active
            if active: self._scroll_bar.pack(side="right", fill="y", before=cv)     # before the canvas, or it would get no room
            else:
                self._scroll_bar.pack_forget(); cv.yview_moveto(0)

    def _on_wheel(self, e):
        try:
            if not self._scroll_active or e.widget.winfo_toplevel() is not self.root: return
            if e.widget.winfo_class() in ("Treeview", "TCombobox", "Listbox", "Text", "TScrollbar"): return
            self._scroll_cv.yview_scroll(int(-e.delta / 120), "units")
        except Exception:
            pass

    def _draw_hero(self):
        cv = self.hero
        try: w, h = int(cv.winfo_width()), int(cv.winfo_height())
        except Exception: return
        if w < 100 or h < 30: return                      # not on screen yet
        p = PALETTES[self.dark.get()]; s = self.scale
        cv.delete("all")
        span = int(w * 0.7); step = 4
        for x in range(0, span, step):                    # soft left-to-right gradient
            cv.create_rectangle(x, 0, x + step, h, fill=_mix(p["hero"], p["hero2"], x / float(span)), outline="")
        cv.create_rectangle(span, 0, w, h, fill=p["hero2"], outline="")
        m = int(28 * s); d = int(50 * s); y0 = (h - d) // 2          # logo tile
        self._rounded(cv, m, y0, m + d, y0 + d, int(13 * s), fill=_mix(p["hero"], "#ffffff", 0.16), outline=_mix(p["hero"], "#ffffff", 0.30))
        cv.create_text(m + d // 2, y0 + d // 2, text="CB", fill=p["hero_fg"], font=("Segoe UI Semibold", int(14 * 1.0), "bold"))
        tx = m + d + int(16 * s)
        cv.create_text(tx, h // 2 - int(11 * s), anchor="w", text=APP_NAME, fill=p["hero_fg"], font=("Segoe UI Semibold", 19))
        cv.create_text(tx, h // 2 + int(15 * s), anchor="w", text="Turn any video or audio file into the format you need",
                       fill=p["hero_sub"], font=("Segoe UI", 10))
        cv.create_window(w - m, h // 2, window=self.settings_btn.cv, anchor="e")
        cv.create_window(w - m - self.settings_btn.w - int(10 * s), h // 2, window=self.donate_btn.cv, anchor="e")

    @staticmethod
    def _rounded(cv, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2, x2 - r, y2,
               x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return cv.create_polygon(pts, smooth=True, splinesteps=16, **kw)

    def _draw_badges(self):
        p = PALETTES[self.dark.get()]; d = int(28 * self.scale)
        for cv, n in self._badges:
            try:
                cv.configure(bg=p["card"], width=d, height=d); cv.delete("all")
                cv.create_oval(1, 1, d - 1, d - 1, fill=p["accent"], outline="")
                cv.create_text(d // 2, d // 2, text=n, fill=p["accent_fg"], font=("Segoe UI", 10, "bold"))
            except Exception:
                pass

    def _restripe(self):
        for i, iid in enumerate(self.tree.get_children()):
            cur = self.tree.item(iid, "tags")
            cur = cur.split() if isinstance(cur, str) else list(cur or [])
            cur = [t for t in cur if t != "odd"] + (["odd"] if i % 2 else [])
            self.tree.item(iid, tags=tuple(cur))

    def _card(self, parent, number, title, expand=False, col=None):
        card = ttk.Frame(parent, style="Card.TFrame", padding=(18, 14))
        if col is None: card.pack(fill="both" if expand else "x", expand=expand, pady=(0, 14))
        else: card.grid(row=0, column=col, sticky="nsew", padx=(0, 7) if col == 0 else (7, 0))
        head = ttk.Frame(card, style="Card.TFrame"); head.pack(fill="x", pady=(0, 10))
        badge = tk.Canvas(head, highlightthickness=0, bd=0); badge.pack(side="left")
        self._badges.append((badge, str(number)))
        ttk.Label(head, text=title, style="CardTitle.TLabel").pack(side="left", padx=12)
        return card, head

    def _build(self):
        root = self.root
        self.hero = tk.Canvas(root, height=int(80 * self.scale), highlightthickness=0, bd=0); self.hero.pack(fill="x")
        sb_ = RoundButton(self, self.hero, "\u2699  Settings", self.open_settings, kind="hero", surface="hero2")
        self.settings_btn = sb_
        self.donate_btn = RoundButton(self, self.hero, "\u2665  Donate", self.donate, kind="hero", surface="hero2")
        Tooltip(self.donate_btn, "Like this program? Support its development with a PayPal donation. Thank you!")
        Tooltip(sb_, "More options: quality details, trimming, song info, dark theme and FFmpeg.")
        self.hero.bind("<Configure>", lambda e: self._draw_hero())

        body = self._scroll_body(root)

        # ---- 1. files
        c1, h1 = self._card(body, 1, "Add your files", expand=True)
        ttk.Button(h1, text="Clear all", style="Link.TButton", command=self.clear).pack(side="right")
        ttk.Button(h1, text="Remove", style="Link.TButton", command=self.remove).pack(side="right")
        mo_ = ttk.Button(h1, text="More \u25be", style="Link.TButton", command=self._more_menu); mo_.pack(side="right")
        Tooltip(mo_, "Join files into one, change the order, listen to a file, or save your list.")
        btns = ttk.Frame(c1, style="Card.TFrame"); btns.pack(fill="x", pady=(0, 10))
        RoundButton(self, btns, "\uff0b  Add Files", self.add_files, kind="accent", surface="card").pack(side="left")
        af_ = RoundButton(self, btns, "Add Folder", self.add_folder, kind="neutral", surface="card"); af_.pack(side="left", padx=8)
        Tooltip(af_, "Adds every video and song inside a folder.")
        al_ = RoundButton(self, btns, "Add link", self.add_link, kind="neutral", surface="card"); al_.pack(side="left")
        Tooltip(al_, "Download a video or song from a web link (YouTube and many other sites) and add it to the list.")

        tf = ttk.Frame(c1, style="Card.TFrame"); tf.pack(fill="both", expand=True)
        cols = ("name", "kind", "dur", "size", "trim", "status")
        self.tree = ttk.Treeview(tf, columns=cols, displaycolumns=("name", "dur", "size", "status"),
                                 show="headings", selectmode="extended", height=5)
        for c, t, w, a in (("name", "File", 360, "w"), ("kind", "Type", 55, "center"), ("dur", "Length", 70, "e"),
                           ("size", "Size", 80, "e"), ("trim", "Trimmed", 110, "center"), ("status", "Result", 240, "w")):
            self.tree.heading(c, text=t); self.tree.column(c, width=w, anchor=a, stretch=(c in ("name", "status")))
        sb = ttk.Scrollbar(tf, orient="vertical", command=self.tree.yview)
        def _sb_set(lo, hi, sb=sb):
            sb.set(lo, hi)
            try:
                if float(lo) <= 0.0 and float(hi) >= 1.0: sb.pack_forget()
                elif not sb.winfo_ismapped(): sb.pack(side="right", fill="y")
            except Exception: pass
        self.tree.configure(yscrollcommand=_sb_set)
        self.tree.pack(side="left", fill="both", expand=True)
        hint = ("Drag and drop your videos or songs here\nor click \u201cAdd Files\u201d" if HAVE_DND
                else "Click \u201cAdd Files\u201d to choose your videos or songs")
        self.empty_hint = ttk.Frame(tf, style="Hint.TFrame")
        ttk.Label(self.empty_hint, text="\u266b", style="HintIcon.TLabel", anchor="center").pack()
        ttk.Label(self.empty_hint, text=hint, style="Hint.TLabel", justify="center", anchor="center").pack(pady=(2, 0))
        self.empty_hint.place(relx=0.5, rely=0.5, anchor="center")
        for w_ in [self.empty_hint] + list(self.empty_hint.winfo_children()):
            w_.bind("<Button-1>", lambda e: self.add_files())
        self.tree.bind("<<TreeviewSelect>>", lambda e: self._update_estimate())
        self.tree.bind("<Delete>", lambda e: self.remove())
        self.tree.bind("<Control-a>", lambda e: (self.tree.selection_set(self.tree.get_children()), "break")[1])
        self.tree.bind("<Double-1>", lambda e: self.preview())
        self.root.bind("<Control-o>", lambda e: self.add_files())
        if HAVE_DND:
            self.tree.drop_target_register(DND_FILES)
            self.tree.dnd_bind("<<Drop>>", self._on_drop)
            for w_ in [self.empty_hint] + list(self.empty_hint.winfo_children()):   # the hint sits on top of the list
                w_.drop_target_register(DND_FILES); w_.dnd_bind("<<Drop>>", self._on_drop)

        # ---- 2. what do you need
        row23 = ttk.Frame(body); row23.pack(fill="x", pady=(0, 6))       # steps 2 and 3 side by side: saves a whole row of height
        row23.columnconfigure(0, weight=1, uniform="step"); row23.columnconfigure(1, weight=1, uniform="step")
        c2, _ = self._card(row23, 2, "What do you need?", col=0)
        self.choice_combo = ttk.Combobox(c2, textvariable=self.choice, state="readonly", width=10, font=("Segoe UI", 11),
                                         values=[c[0] for c in core.SIMPLE_CHOICES] + [core.CUSTOM_CHOICE])
        self.choice_combo.pack(fill="x")
        Tooltip(self.choice_combo, "Pick the kind of file you want to end up with.")
        ttk.Label(c2, textvariable=self.choice_help, style="CardMuted.TLabel", wraplength=int(380 * self.scale), justify="left").pack(anchor="w", pady=(6, 0))
        ttk.Label(c2, textvariable=self.estimate, style="CardMuted.TLabel").pack(anchor="w")

        # ---- 3. where to save
        c3, _ = self._card(row23, 3, "Where should the new files go?", col=1)
        r3 = ttk.Frame(c3, style="Card.TFrame"); r3.pack(fill="x")
        self.out_entry = ttk.Entry(r3, textvariable=self.output); self.out_entry.pack(side="left", fill="x", expand=True)
        RoundButton(self, r3, "Change\u2026", self.choose_output, surface="card").pack(side="left", padx=(8, 0))
        ttk.Label(c3, textvariable=self.out_note, style="CardMuted.TLabel", wraplength=int(380 * self.scale), justify="left").pack(anchor="w")
        r4 = ttk.Frame(c3, style="Card.TFrame"); r4.pack(fill="x", pady=(8, 0))
        ttk.Checkbutton(r4, text="Open the folder when finished", variable=self.open_when_done,
                        style="Card.TCheckbutton").pack(side="left")
        RoundButton(self, r4, "Open folder", self.open_output, surface="card").pack(side="right")

        # ---- action bar: pinned to the bottom of the window, so it is always visible
        self.bar = bar = ttk.Frame(root, padding=(28, 0, 28, 12)); bar.pack(side="bottom", fill="x", before=self._body_outer)
        ttk.Frame(bar, height=6).pack(fill="x")           # breathing room instead of a divider line
        act = ttk.Frame(bar); act.pack(fill="x", pady=(4, 0))
        self.convert_btn = RoundButton(self, act, "Convert all files", self.convert, kind="accent", surface="bg", big=True)
        self.play_btn = RoundButton(self, act, "\u25b6  Play preview", self.preview, surface="bg")
        self.pause_btn = RoundButton(self, act, "\u275a\u275a  Pause", self.toggle_pause, surface="bg")
        self.stop_btn = RoundButton(self, act, "\u25a0  Stop", self.stop_preview, surface="bg")
        self.cancel_btn = RoundButton(self, act, "Cancel", self.cancel, surface="bg")
        self._action_btns = [self.convert_btn, self.play_btn, self.pause_btn, self.stop_btn, self.cancel_btn]
        Tooltip(self.convert_btn, "Starts converting. Select some files in the list first to convert only those.")
        Tooltip(self.play_btn, "Listen to the selected file (or the first one) before you convert it.")
        Tooltip(self.pause_btn, "Pause or resume the preview.")
        Tooltip(self.stop_btn, "Stop the preview.")
        Tooltip(self.cancel_btn, "Stop converting.")
        self.progress = ttk.Progressbar(bar, mode="determinate", maximum=100); self.progress.pack(fill="x", pady=(12, 4))
        self.banner = ttk.Frame(bar, style="Success.TFrame", padding=(16, 10))
        self.banner_text = tk.StringVar(value="")
        ttk.Label(self.banner, textvariable=self.banner_text, style="Success.TLabel").pack(side="left")
        RoundButton(self, self.banner, "Convert more", self._new_batch, kind="success", surface="ok_bg").pack(side="right")
        RoundButton(self, self.banner, "Show files", self._show_files, kind="success", surface="ok_bg").pack(side="right", padx=(0, 6))
        ttk.Label(bar, textvariable=self.status, style="Status.TLabel").pack(anchor="w")
        self._refresh_actions()

        self.preset.trace_add("write", lambda *a: self._apply_preset())
        self.choice.trace_add("write", lambda *a: self._on_choice())
        self.same_folder.trace_add("write", lambda *a: self._sync_out_state())

    def _preview_alive(self):
        p = self.preview_proc
        return bool(p is not None and p.poll() is None)

    def _refresh_actions(self):
        """Show only the buttons that make sense right now: Convert / Play, Pause + Stop while listening, Cancel while working."""
        files = bool(self._ids()); playing = self._preview_alive()
        if not playing: self.preview_paused = False
        if self.running:
            show = [self.cancel_btn]
        else:
            show = [self.convert_btn]
            if playing:
                self.pause_btn.configure(text="\u25b6  Resume" if self.preview_paused else "\u275a\u275a  Pause")
                show += [self.pause_btn, self.stop_btn]
            elif files:
                show.append(self.play_btn)
        if show != self._shown:
            for b in self._action_btns: b.pack_forget()
            for i, b in enumerate(show): b.pack(side="left", padx=(0 if i == 0 else 10, 0))
            self._shown = show
        want = self.running or not files
        if self.convert_btn.disabled != want: self.convert_btn.state(["disabled"] if want else ["!disabled"])

    @staticmethod
    def _suspend(proc, suspend):
        """Freeze / unfreeze the player process (that is how Pause works with ffplay)."""
        try:
            if os.name == "nt":
                import ctypes
                from ctypes import wintypes
                k32, nt = ctypes.windll.kernel32, ctypes.windll.ntdll
                k32.OpenProcess.restype = ctypes.c_void_p; k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
                k32.CloseHandle.argtypes = [ctypes.c_void_p]
                fn = nt.NtSuspendProcess if suspend else nt.NtResumeProcess
                fn.argtypes = [ctypes.c_void_p]
                h = k32.OpenProcess(0x0800, False, proc.pid)          # PROCESS_SUSPEND_RESUME
                if not h: return False
                try: return fn(h) == 0
                finally: k32.CloseHandle(h)
            import signal
            os.kill(proc.pid, signal.SIGSTOP if suspend else signal.SIGCONT); return True
        except Exception:
            return False

    def toggle_pause(self):
        if not self._preview_alive(): return self._refresh_actions()
        want = not self.preview_paused
        if self._suspend(self.preview_proc, want): self.preview_paused = want
        else: self.status.set("Could not pause the preview on this computer.")
        self._refresh_actions()

    def _show_banner(self, text, folder):
        self.banner_text.set(text); self.banner_folder = folder or ""
        self.banner.pack(fill="x", pady=(8, 2), after=self.progress)

    def _hide_banner(self):
        try: self.banner.pack_forget()
        except Exception: pass

    def _show_files(self):
        self.open_output(self.banner_folder or None)

    def _new_batch(self):
        if self.running: return
        self._hide_banner(); self.clear(); self.progress["value"] = 0
        self.status.set("Ready \u2013 add your files to begin.")

    def _progress(self, pct):
        self.progress["value"] = pct
        if self.running and not self.cancel_ev.is_set():
            eta = core.format_eta(time.time() - self._t0, pct / 100.0)
            base = self._label.rstrip("\u2026. ")
            self.status.set(f"{base} \u2013 {int(pct)}%" + (f" \u2013 {eta}" if eta else ""))

    def _more_menu(self):
        m = tk.Menu(self.root, tearoff=0)
        m.add_command(label="Join the selected files into one\u2026", command=self.merge)
        m.add_separator()
        m.add_command(label="Move up", command=lambda: self.move(-1))
        m.add_command(label="Move down", command=lambda: self.move(1))
        m.add_separator()
        m.add_command(label="Listen to the selected file", command=self.preview)
        m.add_command(label="Stop listening", command=self.stop_preview)
        m.add_separator()
        m.add_command(label="Save this list of files\u2026", command=self.save_queue)
        m.add_command(label="Open a saved list\u2026", command=self.load_queue)
        try: m.tk_popup(self.root.winfo_pointerx(), self.root.winfo_pointery())
        finally:
            try: m.grab_release()
            except Exception: pass

    def _row(self, parent, r, label, widget_factory, col=0):
        ttk.Label(parent, text=label).grid(row=r, column=col, sticky="w", padx=(0, 8), pady=5)
        w = widget_factory(parent); w.grid(row=r, column=col + 1, sticky="w", pady=5, padx=(0, 22)); return w

    # ------------------------------------------------------------ settings window (all advanced options)
    def open_settings(self, tab=0):
        if self.settings_win is not None:
            try:
                self.settings_win.lift(); self.settings_win.focus_force()
                self.settings_nb.select(tab); return
            except Exception:
                self.settings_win = None
        s = self.scale
        win = tk.Toplevel(self.root); self.settings_win = win
        win.title("Settings"); win.transient(self.root)
        try: sw, sh = int(self.root.winfo_screenwidth()), int(self.root.winfo_screenheight())
        except Exception: sw = sh = 99999
        sw, sh = (sw if sw > 300 else 99999), (sh if sh > 300 else 99999)
        ww, wh = min(int(820 * s), sw - int(40 * s)), min(int(640 * s), sh - int(100 * s))
        win.geometry(f"{ww}x{wh}+{max(0, (sw - ww) // 2) if sw < 99999 else 40}+{max(0, (sh - int(80 * s) - wh) // 2) if sh < 99999 else 40}")
        win.minsize(min(int(760 * s), ww), min(int(560 * s), wh))
        win.protocol("WM_DELETE_WINDOW", self._close_settings)
        outer = ttk.Frame(win, padding=(22, 18)); outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="Settings", style="H1.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Extra options for people who like full control. You never need to change these to convert your files.",
                  style="Muted.TLabel").pack(anchor="w", pady=(2, 12))
        bottom = ttk.Frame(outer); bottom.pack(side="bottom", fill="x", pady=(12, 0))
        RoundButton(self, bottom, "Done", self._close_settings, kind="accent", surface="bg").pack(side="right")
        nb = ttk.Notebook(outer); nb.pack(fill="both", expand=True); self.settings_nb = nb
        self._tab_quality(nb); self._tab_files(nb); self._tab_effects(nb); self._tab_meta(nb); self._tab_general(nb); self._tab_log(nb)
        self._theme(); self._flush_log(); self._wf_draw(); self._sync_bitrate_state()
        try: nb.select(tab)
        except Exception: pass

    def _close_settings(self):
        win = self.settings_win
        self.settings_win = self.settings_nb = self.wave_canvas = self.log_text = self.br_combo = self.cover_label = None
        self._save_settings()
        if win is not None:
            try: win.destroy()
            except Exception: pass

    def _tab_quality(self, nb):
        f = ttk.Frame(nb, padding=18); nb.add(f, text="  Quality  ")
        ttk.Label(f, text="Choose exactly how your files are made. The \u201cWhat do you need?\u201d list on the main screen sets these for you.",
                  style="Muted.TLabel", wraplength=720, justify="left").grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 12))
        self._row(f, 1, "Preset", lambda p: ttk.Combobox(p, textvariable=self.preset, values=list(core.PRESETS), state="readonly", width=40))
        self._row(f, 2, "File type", lambda p: ttk.Combobox(p, textvariable=self.format, values=core.FORMATS, state="readonly", width=10))
        self.br_combo = self._row(f, 2, "Quality / bitrate", lambda p: ttk.Combobox(p, textvariable=self.bitrate, values=core.BITRATES, width=10), col=2)
        self._row(f, 3, "Sample rate", lambda p: ttk.Combobox(p, textvariable=self.sample_rate, values=core.SAMPLE_RATES, state="readonly", width=10))
        self._row(f, 3, "Channels", lambda p: ttk.Combobox(p, textvariable=self.channels, values=core.CHANNELS, state="readonly", width=10), col=2)
        ttk.Label(f, text="Tip: leave Sample rate and Channels on \u201cOriginal\u201d unless you have a reason to change them.",
                  style="Muted.TLabel").grid(row=4, column=0, columnspan=4, sticky="w", pady=(10, 0))

    def _tab_files(self, nb):
        f = ttk.Frame(nb, padding=18); nb.add(f, text="  Saving  ")
        self._row(f, 0, "Add to file name", lambda p: ttk.Entry(p, textvariable=self.suffix, width=18))
        ttk.Label(f, text="Example: song.mp4 becomes song_converted.mp3", style="Muted.TLabel").grid(row=1, column=0, columnspan=4, sticky="w")
        ttk.Checkbutton(f, text="Save each new file next to its original instead of the folder chosen on the main screen",
                        variable=self.same_folder).grid(row=2, column=0, columnspan=4, sticky="w", pady=(14, 4))
        self._row(f, 3, "Convert at the same time", lambda p: ttk.Combobox(p, textvariable=self.jobs, values=["1", "2", "3", "4"], state="readonly", width=4))
        ttk.Label(f, text="Higher is faster on modern computers, but uses more of your processor.",
                  style="Muted.TLabel").grid(row=4, column=0, columnspan=4, sticky="w")

    def _tab_effects(self, nb):
        f = ttk.Frame(nb, padding=18); nb.add(f, text="  Trim && Effects  ".replace("&&", "&"))
        self._row(f, 0, "Start at (HH:MM:SS)", lambda p: ttk.Entry(p, textvariable=self.start, width=12))
        self._row(f, 0, "Stop at (blank = end)", lambda p: ttk.Entry(p, textvariable=self.end, width=12), col=2)
        self._row(f, 1, "Speed (0.25\u20134, pitch kept)", lambda p: ttk.Combobox(p, textvariable=self.speed, values=["0.5", "0.75", "1.0", "1.25", "1.5", "2.0"], width=8))
        self._row(f, 1, "Volume (dB)", lambda p: ttk.Entry(p, textvariable=self.volume, width=8), col=2)
        self._row(f, 2, "Fade in (seconds)", lambda p: ttk.Entry(p, textvariable=self.fade_in, width=8))
        self._row(f, 2, "Fade out (seconds)", lambda p: ttk.Entry(p, textvariable=self.fade_out, width=8), col=2)
        ttk.Checkbutton(f, text="Even out the loudness (EBU R128, \u221216 LUFS)", variable=self.normalize).grid(row=3, column=0, columnspan=4, sticky="w", pady=4)
        self._row(f, 4, "Crossfade when joining (s)", lambda p: ttk.Entry(p, textvariable=self.crossfade, width=8))
        pr = ttk.Frame(f); pr.grid(row=4, column=2, columnspan=3, sticky="w")
        ttk.Button(pr, text="Use Start/Stop for selected files", command=self.apply_file_trim).pack(side="left")
        ttk.Button(pr, text="Reset", command=self.clear_file_trim).pack(side="left", padx=6)
        ttk.Label(f, text="Start/Stop are times in the original file. Trimming a single file overrides them for that file (also when joining files).",
                  style="Muted.TLabel", wraplength=720, justify="left").grid(row=5, column=0, columnspan=6, sticky="w", pady=(4, 8))
        wf = ttk.Frame(f); wf.grid(row=6, column=0, columnspan=6, sticky="we")
        ttk.Button(wf, text="Show waveform of selected file", command=self.waveform).pack(side="left")
        ttk.Button(wf, text="Save waveform picture\u2026", command=self.save_waveform).pack(side="left", padx=6)
        self.wave_canvas = tk.Canvas(f, width=WF_W, height=WF_H + 18, highlightthickness=0)
        self.wave_canvas.grid(row=7, column=0, columnspan=6, sticky="w", pady=6)
        self.wave_canvas.bind("<Button-1>", self._wf_press)
        self.wave_canvas.bind("<B1-Motion>", self._wf_motion)
        self.wave_canvas.bind("<ButtonRelease-1>", lambda e: setattr(self, "wave_drag", None))
        self.wave_canvas.bind("<Double-1>", self._wf_clear)

    def _tab_meta(self, nb):
        f = ttk.Frame(nb, padding=18); nb.add(f, text="  Song info  ")
        order = [("title", "Title"), ("artist", "Artist"), ("album", "Album"), ("date", "Year"),
                 ("genre", "Genre"), ("track", "Track"), ("comment", "Comment")]
        for i, (k, label) in enumerate(order):
            r, c = divmod(i, 2)
            ttk.Label(f, text=label).grid(row=r, column=c * 2, sticky="w", pady=4, padx=(0, 8))
            ttk.Entry(f, textvariable=self.meta[k], width=30).grid(row=r, column=c * 2 + 1, sticky="we", padx=(0, 18))
        cr = ttk.Frame(f); cr.grid(row=4, column=2, columnspan=2, sticky="w", pady=4)
        ttk.Button(cr, text="Choose cover picture", command=self.choose_cover).pack(side="left")
        ttk.Button(cr, text="Remove", command=self.clear_cover).pack(side="left", padx=4)
        self.cover_label = ttk.Label(cr, text=os.path.basename(self.cover) if self.cover else "No cover selected"); self.cover_label.pack(side="left", padx=6)
        ttk.Checkbutton(f, text="Keep the song info already inside each file", variable=self.keep_meta).grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Checkbutton(f, text="Use the file name as the title when blank", variable=self.auto_title).grid(row=5, column=2, columnspan=2, sticky="w", pady=(10, 0))
        ttk.Label(f, text="Blank boxes leave existing info alone. Cover pictures work with MP3, M4A and FLAC.",
                  style="Muted.TLabel").grid(row=6, column=0, columnspan=4, sticky="w", pady=(6, 0))
        f.columnconfigure(1, weight=1); f.columnconfigure(3, weight=1)

    def _tab_general(self, nb):
        f = ttk.Frame(nb, padding=18); nb.add(f, text="  General  ")
        ttk.Label(f, text="Appearance", style="H2.TLabel").grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(f, text="Dark theme", variable=self.dark, command=self._theme).grid(row=1, column=0, sticky="w", pady=(4, 14))
        ttk.Label(f, text="FFmpeg \u2013 the free engine that does the converting", style="H2.TLabel").grid(row=2, column=0, sticky="w")
        missing = core.missing_tools()
        ttk.Label(f, text=("Missing: " + ", ".join(missing)) if missing else "Found and ready.",
                  style="Muted.TLabel").grid(row=3, column=0, sticky="w", pady=(2, 6))
        pr = ttk.Frame(f); pr.grid(row=4, column=0, sticky="w")
        ttk.Button(pr, text="Check / install FFmpeg", command=self._ffmpeg_check).pack(side="left")
        ttk.Button(pr, text="Choose FFmpeg folder\u2026", command=self._locate_ffmpeg).pack(side="left", padx=8)
        ttk.Label(f, text=f"{APP_NAME} v{core.VERSION}  \u2022  CircuitBridge Technologies",
                  style="Muted.TLabel").grid(row=6, column=0, sticky="w", pady=(24, 0))

    def _tab_log(self, nb):
        f = ttk.Frame(nb, padding=10); nb.add(f, text="  Activity log  ")
        ttk.Label(f, text="Technical details. If something fails, the reason appears here.", style="Muted.TLabel").pack(anchor="w", pady=(0, 6))
        box = ttk.Frame(f); box.pack(fill="both", expand=True)
        self.log_text = tk.Text(box, height=10, wrap="word", state="disabled", relief="flat", padx=8, pady=6)
        sb = ttk.Scrollbar(box, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=sb.set)
        self.log_text.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")

    # ------------------------------------------------------------ theme
    def _theme(self):
        p = PALETTES[self.dark.get()]
        st = ttk.Style()
        try: st.theme_use("clam")
        except tk.TclError: pass
        F = "Segoe UI"
        self.root.configure(bg=p["bg"])
        if self.settings_win is not None:
            try: self.settings_win.configure(bg=p["bg"])
            except Exception: pass
        st.configure(".", background=p["bg"], foreground=p["fg"], fieldbackground=p["field"], bordercolor=p["line"],
                     lightcolor=p["bg"], darkcolor=p["bg"], troughcolor=p["line"], font=(F, 10), focuscolor=p["bg"])
        st.configure("TFrame", background=p["bg"])
        st.configure("Card.TFrame", background=p["card"], relief="flat", borderwidth=0, bordercolor=p["card"], lightcolor=p["card"], darkcolor=p["card"])
        st.configure("Hero.TFrame", background=p["hero"])
        st.configure("TLabel", background=p["bg"], foreground=p["fg"])
        st.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"])
        st.configure("H1.TLabel", background=p["bg"], foreground=p["fg"], font=(F, 18, "bold"))
        st.configure("H2.TLabel", background=p["bg"], foreground=p["fg"], font=(F, 11, "bold"))
        st.configure("Status.TLabel", background=p["bg"], foreground=p["muted"], font=(F, 10))
        st.configure("Card.TLabel", background=p["card"], foreground=p["fg"])
        st.configure("CardTitle.TLabel", background=p["card"], foreground=p["fg"], font=("Segoe UI Semibold", 13))
        st.configure("CardMuted.TLabel", background=p["card"], foreground=p["muted"])
        st.configure("Hint.TFrame", background=p["card"], borderwidth=0)
        st.configure("Hint.TLabel", background=p["card"], foreground=p["muted"], font=(F, 11))
        st.configure("HintIcon.TLabel", background=p["card"], foreground=p["accent"], font=(F, 34))
        st.configure("TSeparator", background=p["line"])
        st.configure("Badge.TLabel", background=p["accent"], foreground=p["accent_fg"], font=(F, 10, "bold"), padding=(2, 3))
        st.configure("HeroTitle.TLabel", background=p["hero"], foreground=p["hero_fg"], font=(F, 21, "bold"))
        st.configure("HeroSub.TLabel", background=p["hero"], foreground=p["hero_sub"], font=(F, 10))
        st.configure("TCheckbutton", background=p["bg"], foreground=p["fg"])
        st.configure("Card.TCheckbutton", background=p["card"], foreground=p["fg"])
        for name in ("TCheckbutton", "Card.TCheckbutton"):
            st.map(name, background=[("active", p["card"] if name.startswith("Card") else p["bg"])],
                   indicatorcolor=[("selected", p["accent"]), ("!selected", p["field"])])
        st.configure("TButton", background=p["btn"], foreground=p["fg"], padding=(14, 7), relief="flat", borderwidth=1, bordercolor=p["line"])
        st.map("TButton", background=[("disabled", p["line"]), ("active", p["sel"])], foreground=[("disabled", p["muted"])])
        for name, pad, font in (("Accent.TButton", (16, 8), (F, 10, "bold")), ("Big.TButton", (34, 13), (F, 12, "bold"))):
            st.configure(name, background=p["accent"], foreground=p["accent_fg"], padding=pad, font=font, bordercolor=p["accent"])
            st.map(name, background=[("disabled", p["line"]), ("active", p["accent_hover"])], foreground=[("disabled", p["muted"])],
                   bordercolor=[("disabled", p["line"])])
        st.configure("Hero.TButton", background=p["hero_btn"], foreground=p["hero_fg"], padding=(16, 8), borderwidth=0, font=(F, 10, "bold"))
        st.map("Hero.TButton", background=[("active", p["hero_btn_hover"])])
        st.configure("Success.TFrame", background=p["ok_bg"], borderwidth=0)
        st.configure("Success.TLabel", background=p["ok_bg"], foreground=p["ok"], font=(F, 11, "bold"))
        st.configure("Success.TButton", background=p["ok_bg"], foreground=p["ok"], padding=(12, 5), borderwidth=1, bordercolor=p["ok"], font=(F, 10, "bold"))
        st.map("Success.TButton", background=[("active", p["card"])])
        st.configure("Link.TButton", background=p["card"], foreground=p["accent"], padding=(8, 3), borderwidth=0)
        st.map("Link.TButton", background=[("active", p["card"])], foreground=[("active", p["accent_hover"])])
        st.configure("TEntry", fieldbackground=p["field"], foreground=p["fg"], insertcolor=p["fg"], padding=6, bordercolor=p["line"], lightcolor=p["field"], darkcolor=p["field"])
        st.configure("TCombobox", fieldbackground=p["field"], foreground=p["fg"], background=p["btn"], arrowcolor=p["fg"], padding=5, bordercolor=p["line"], lightcolor=p["field"], darkcolor=p["field"])
        st.map("TCombobox", fieldbackground=[("readonly", p["field"])], foreground=[("readonly", p["fg"])],
               selectbackground=[("readonly", p["field"])], selectforeground=[("readonly", p["fg"])])
        self.root.option_add("*TCombobox*Listbox.background", p["field"])
        self.root.option_add("*TCombobox*Listbox.foreground", p["fg"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", p["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", p["accent_fg"])
        st.configure("TNotebook", background=p["bg"], borderwidth=0)
        st.configure("TNotebook.Tab", background=p["btn"], foreground=p["muted"], padding=(16, 8))
        st.map("TNotebook.Tab", background=[("selected", p["bg"])], foreground=[("selected", p["fg"])])
        st.configure("Treeview", background=p["card"], fieldbackground=p["card"], foreground=p["fg"],
                     rowheight=int(34 * self.scale), borderwidth=0, bordercolor=p["card"], lightcolor=p["card"], darkcolor=p["card"], relief="flat")
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        st.configure("Treeview.Heading", background=p["btn"], foreground=p["muted"], font=(F, 9, "bold"), relief="flat", borderwidth=0, bordercolor=p["card"], lightcolor=p["btn"], darkcolor=p["btn"], padding=(8, 7))
        st.map("Treeview.Heading", background=[("active", p["btn"])])
        st.map("Treeview", background=[("selected", p["sel"])], foreground=[("selected", p["fg"])])
        st.configure("Horizontal.TProgressbar", background=p["accent"], troughcolor=p["line"], bordercolor=p["line"],
                     lightcolor=p["accent"], darkcolor=p["accent"], thickness=10)
        st.configure("Vertical.TScrollbar", background=p["line"], troughcolor=p["card"], bordercolor=p["card"],
                     arrowcolor=p["muted"], gripcount=0)
        self.tree.tag_configure("odd", background=p["zebra"])
        self.tree.tag_configure("done", foreground=p["ok"]); self.tree.tag_configure("fail", foreground=p["bad"])
        self.hero.configure(bg=p["hero2"]); self._scroll_cv.configure(bg=p["bg"])
        self._draw_badges(); self._draw_hero()
        if self.log_text is not None:
            self.log_text.configure(bg=p["card"], fg=p["fg"], insertbackground=p["fg"])
        if self.wave_canvas is not None:
            self.wave_canvas.configure(bg=p["card"])
        self._wf_draw()
        alive = []
        for b in self._round_buttons:
            try: b.restyle(); alive.append(b)
            except Exception: pass                  # belongs to a closed Settings window
        self._round_buttons[:] = alive

    # ------------------------------------------------------------ helpers
    def log(self, msg):
        line = time.strftime("[%H:%M:%S] ") + msg + "\n"
        self._log_buf.append(line); del self._log_buf[:-500]
        if self.log_text is not None: self._append_log(line)

    def _append_log(self, line):
        try:
            self.log_text.configure(state="normal"); self.log_text.insert("end", line)
            self.log_text.see("end"); self.log_text.configure(state="disabled")
        except Exception:
            pass

    def _flush_log(self):
        if self.log_text is not None:
            for line in self._log_buf: self._append_log(line)

    def _sync_choice(self):
        """Keep the simple 'What do you need?' list in step with the detailed settings."""
        label = core.match_simple_choice(self.format.get(), self.bitrate.get(), self.sample_rate.get(),
                                         self.channels.get(), self.normalize.get())
        self._syncing = True
        try:
            self.choice.set(label or core.CUSTOM_CHOICE); self.choice_help.set(core.choice_help(label))
        finally:
            self._syncing = False

    def _on_choice(self):
        if self._syncing: return
        preset = core.choice_preset(self.choice.get())
        if preset: self.preset.set(preset)
        else: self._sync_choice()          # "Custom" is only a status label: show what the settings really are

    def _sync_out_state(self):
        same = bool(self.same_folder.get())
        try: self.out_entry.configure(state="disabled" if same else "normal")
        except Exception: pass
        self.out_note.set("Each new file is saved next to its original (change this in Settings \u2192 Saving)." if same else "")

    def _sync_empty(self):
        try:
            has = bool(self.tree.get_children())
            if has: self.empty_hint.place_forget()
            else: self.empty_hint.place(relx=0.5, rely=0.5, anchor="center")
            if has != getattr(self, "_list_has_rows", None):         # headings only once there are files (cleaner home screen)
                self._list_has_rows = has; self.tree.configure(show="headings" if has else "")
        except Exception:
            pass

    def _ffmpeg_check(self):
        missing = core.missing_tools()
        if missing: self._ffmpeg_help(missing)
        else: messagebox.showinfo("FFmpeg", "FFmpeg is installed and ready.")

    def _check_tools(self):
        missing = core.missing_tools()
        if missing:
            self.status.set("FFmpeg not found (missing: " + ", ".join(missing) + ").")
            self.log(self.status.get())
            self.root.after(600, lambda m=missing: self._ffmpeg_help(m))

    def _need_tool(self, *names):
        """True when every named FFmpeg program can be found; otherwise offer help and return False."""
        missing = [n for n in names if not core.find_tool(n)]
        if not missing:
            return True
        self._ffmpeg_help(missing)
        return False

    def _ffmpeg_help(self, missing):
        if self.installing:
            return messagebox.showinfo("FFmpeg", "FFmpeg is being installed — please wait for it to finish.")
        head = "CircuitBridge needs a free helper called FFmpeg (" + ", ".join(missing) + ") to work with audio and video, but could not find it on this PC.\n\n"
        if core.winget_available():
            ans = messagebox.askyesnocancel("FFmpeg not found", head +
                "YES  \u2013 install it for me now (automatic, about 100 MB, needs internet)\n"
                "NO   \u2013 I already have it: let me choose its folder\n"
                "CANCEL \u2013 not now")
            if ans is True: self._install_ffmpeg()
            elif ans is False: self._locate_ffmpeg()
        else:
            ans = messagebox.askyesnocancel("FFmpeg not found", head +
                "YES  – I already have it: let me pick its folder\n"
                "NO   – open the FFmpeg download page\n"
                "CANCEL – do nothing")
            if ans is True: self._locate_ffmpeg()
            elif ans is False: webbrowser.open("https://www.ffmpeg.org/download.html")

    def _install_ffmpeg(self):
        if self.installing: return
        self.installing = True
        self.status.set("Installing FFmpeg with winget… this can take a minute or two.")
        self.log("Running: winget install -e --id Gyan.FFmpeg")
        def work():
            ok, msg = core.install_ffmpeg_winget(lambda line: self.q.put(("log", line)))
            self.q.put(("ffmpeg_installed", ok, msg))
        threading.Thread(target=work, daemon=True).start()

    def _locate_ffmpeg(self):
        folder = filedialog.askdirectory(title="Select the folder that contains ffmpeg.exe (or its 'bin' folder)")
        if not folder: return
        found = core.add_tool_dir(folder)
        if not found:
            return messagebox.showerror("ffmpeg.exe not found", "There is no ffmpeg.exe in that folder or in its 'bin' subfolder.\n"
                                        "Pick the folder that contains ffmpeg.exe, ffprobe.exe and ffplay.exe.")
        self.tool_dir = found; self._save_settings()
        still = core.missing_tools()
        msg = "FFmpeg folder saved: " + found + (("\nStill missing: " + ", ".join(still)) if still else "")
        self.status.set("FFmpeg ready." if not still else msg); self.log(msg)
        (messagebox.showwarning if still else messagebox.showinfo)("FFmpeg folder", msg)
        self._reprobe_all()

    def _reprobe_all(self):
        """Lengths show '—' when ffprobe was missing; read them again once FFmpeg is available."""
        pending = list(self.items.items())
        if pending:
            threading.Thread(target=self._probe_worker, args=(pending,), daemon=True).start()

    def _sync_bitrate_state(self):
        if self.br_combo is not None:
            self.br_combo.configure(state="normal" if self.format.get() in core.LOSSY else "disabled")

    def _apply_preset(self):
        for k, v in core.PRESETS.get(self.preset.get(), {}).items():
            getattr(self, k).set(v)

    def options(self):
        return core.Options(
            format=self.format.get(), bitrate=self.bitrate.get(), sample_rate=self.sample_rate.get(),
            channels=self.channels.get(), start=self.start.get(), end=self.end.get(), speed=self.speed.get(),
            volume_db=self.volume.get(), normalize=self.normalize.get(), fade_in=self.fade_in.get(),
            fade_out=self.fade_out.get(), cover=self.cover, keep_metadata=self.keep_meta.get(),
            auto_title=self.auto_title.get(), meta={k: v.get() for k, v in self.meta.items()})

    def _ids(self):            # all ids in list order
        return list(self.tree.get_children())

    def _selected_ids(self):   # selected ids in list order (or all when nothing is selected)
        sel = set(self.tree.selection())
        ids = [i for i in self._ids() if i in sel]
        return ids

    def _targets(self):
        ids = self._selected_ids() or self._ids()
        return ids

    def _set_status(self, iid, text, tag=None):
        if iid in self.items:
            self.tree.set(iid, "status", text)
            tags = [tag] if tag else []
            try:
                if list(self.tree.get_children()).index(iid) % 2: tags.append("odd")
            except ValueError: pass
            self.tree.item(iid, tags=tuple(tags))

    # ------------------------------------------------------------ file list
    def add_files(self):
        exts = " ".join("*" + e for e in sorted(core.MEDIA_EXT))
        self._add(filedialog.askopenfilenames(filetypes=[("Media files", exts), ("All files", "*.*")]))

    def add_folder(self):
        d = filedialog.askdirectory()
        if d: self._add(self._walk(d))

    @staticmethod
    def _walk(folder):
        found = []
        for dp, _, names in os.walk(folder):
            for n in sorted(names):
                if os.path.splitext(n)[1].lower() in core.MEDIA_EXT:
                    found.append(os.path.join(dp, n))
        return found

    def add_paths(self, args):
        """Files or folders given to the program (drag onto the icon, Send to, command line)."""
        paths = []
        for a in args:
            if os.path.isdir(a): paths += self._walk(a)
            elif os.path.isfile(a): paths.append(a)
        if paths: self._add(paths)

    def _on_drop(self, event):
        paths = []
        for p in self.root.tk.splitlist(event.data):
            paths += self._walk(p) if os.path.isdir(p) else [p]
        self._add(paths)

    def _add(self, paths):
        existing = set(self.items.values()); new = []
        for p in paths:
            p = os.path.normpath(p)
            if p in existing or not os.path.isfile(p): continue
            existing.add(p); self.counter += 1
            iid = f"f{self.counter}"
            self.items[iid] = p
            kind = "Video" if os.path.splitext(p)[1].lower() in core.VIDEO_EXT else "Audio"
            self.tree.insert("", "end", iid=iid, values=(os.path.basename(p), kind, "…", core.human_size(os.path.getsize(p)), "", "Reading…"),
                             tags=("odd",) if len(self.tree.get_children()) % 2 else ())
            new.append((iid, p))
        if new:
            self._sync_empty(); self._update_estimate()
            threading.Thread(target=self._probe_worker, args=(new,), daemon=True).start()

    def donate(self):
        url = core.donate_url()
        if not url:
            return messagebox.showinfo("Donate", "The PayPal donation link has not been set up yet.\n\n"
                                       "Developer: open cb_core.py and type your PayPal.me link or PayPal email into DONATE_PAYPAL.")
        webbrowser.open(url)

    # ---- links (yt-dlp) ----
    def add_link(self):
        if self.dl_active:
            return messagebox.showinfo("Add link", "A download is already running. Wait for it to finish or cancel it.")
        if not core.find_tool("yt-dlp"):
            return self._ytdlp_help()
        win = tk.Toplevel(self.root); win.title("Add link"); win.transient(self.root); win.resizable(False, False)
        ttk.Label(win, text="Paste one or more links (one per line):").pack(anchor="w", padx=14, pady=(14, 4))
        box = tk.Text(win, width=64, height=5, wrap="none"); box.pack(padx=14)
        audio = tk.BooleanVar(value=True)     # every output format here is audio, so a video download is wasted time and data
        ttk.Checkbutton(win, text="Audio only (much smaller and faster \u2013 recommended)", variable=audio).pack(anchor="w", padx=14, pady=(8, 0))
        ttk.Label(win, text="Only download content you own or have permission to use.").pack(anchor="w", padx=14, pady=(4, 0))
        row = ttk.Frame(win); row.pack(fill="x", padx=14, pady=14)
        def go():
            urls = core.split_urls(box.get("1.0", "end"))
            if not urls:
                return messagebox.showinfo("Add link", "Paste a link that starts with http:// or https://", parent=win)
            win.destroy(); self._submit_links(urls, audio.get())
        ttk.Button(row, text="Cancel", command=win.destroy).pack(side="right")
        ttk.Button(row, text="Download", command=go).pack(side="right", padx=8)
        try: box.insert("1.0", self.root.clipboard_get() if core.is_url(self.root.clipboard_get()) else "")
        except tk.TclError: pass
        box.focus_set(); win.grab_set()

    def _submit_links(self, urls, audio_only):
        """YouTube links need Deno next to yt-dlp (since late 2025). Offer it instead of failing later."""
        if core.needs_deno(urls) and not core.find_tool("deno"):
            ans = messagebox.askyesnocancel("One more free helper for YouTube",
                "YouTube links also need a small free helper called Deno. Without it YouTube often refuses the download.\n\n"
                "YES  \u2013 install it now" + (" (automatic, needs internet), then press Add link again" if core.winget_available() else " (opens its download page)") + "\n"
                "NO   \u2013 try without it (may fail)\n"
                "CANCEL \u2013 go back")
            if ans is None:
                return
            if ans:
                return self._install_deno()
        self._start_download(urls, audio_only)

    def _install_deno(self):
        if self.dl_installing:
            return messagebox.showinfo("Deno", "A helper is being installed \u2014 please wait.")
        if not core.winget_available():
            return webbrowser.open("https://docs.deno.com/runtime/getting_started/installation/")
        self.dl_installing = True; self.status.set("Installing Deno with winget\u2026")
        def work():
            ok, msg = core.install_deno_winget(lambda line: self.q.put(("log", line)))
            self.q.put(("deno_installed", ok, msg))
        threading.Thread(target=work, daemon=True).start()

    def _start_download(self, urls, audio_only):
        self.dl_active = True; self.dl_cancel.clear()
        self.status.set(f"Downloading 1 of {len(urls)}\u2026")
        def work():
            ok = bad = 0
            for i, u in enumerate(urls, 1):
                if self.dl_cancel.is_set(): break
                self.q.put(("dl_status", f"Downloading {i} of {len(urls)}\u2026 0%"))
                try:
                    path = core.download_url(u, self.dl_folder,
                                             lambda f, i=i: self.q.put(("dl_status", f"Downloading {i} of {len(urls)}\u2026 {int(f * 100)}%")),
                                             self.dl_cancel, audio_only)
                    ok += 1; self.q.put(("dl_file", path, u))
                except core.Cancelled:
                    break
                except Exception as e:
                    bad += 1; self.q.put(("dl_error", u, str(e)))
            self.q.put(("dl_done", ok, bad, self.dl_cancel.is_set()))
        threading.Thread(target=work, daemon=True).start()

    def _ytdlp_help(self):
        if self.dl_installing:
            return messagebox.showinfo("yt-dlp", "yt-dlp is being installed \u2014 please wait.")
        head = ("Downloading from a link needs a free helper called yt-dlp, which was not found on this PC. "
                "(YouTube links also need a second small helper, Deno; it is installed too.)\n\n")
        if core.winget_available():
            if messagebox.askyesno("yt-dlp not found", head + "Install it now? (automatic, needs internet)"):
                self.dl_installing = True; self.status.set("Installing yt-dlp with winget\u2026")
                def work():
                    log = lambda line: self.q.put(("log", line))      # noqa: E731
                    ok, msg = core.install_ytdlp_winget(log)
                    if ok and not core.find_tool("deno"):
                        ok2, msg2 = core.install_deno_winget(log)
                        msg += "  " + (msg2 if ok2 else msg2 + " (YouTube links may fail without it.)")
                    self.q.put(("ytdlp_installed", ok, msg))
                threading.Thread(target=work, daemon=True).start()
        elif messagebox.askyesno("yt-dlp not found", head + "Open the yt-dlp download page? Put yt-dlp.exe next to this program afterwards."):
            webbrowser.open("https://github.com/yt-dlp/yt-dlp/releases/latest")

    def _probe_worker(self, new):
        for iid, p in new:
            self.q.put(("probe", iid, p, core.probe(p)))

    def remove(self):
        if self.running: return
        for iid in self._selected_ids():
            self.items.pop(iid, None); self.file_trim.pop(iid, None); self.tree.delete(iid)
        self._update_estimate()

    def clear(self):
        if self.running: return
        self.items.clear(); self.file_trim.clear(); self.tree.delete(*self.tree.get_children()); self._update_estimate()

    def move(self, d):
        sel = self._selected_ids()
        if not sel or self.running: return
        seq = sel if d < 0 else list(reversed(sel))
        for iid in seq:
            ch = self._ids(); i = ch.index(iid); j = i + d
            if 0 <= j < len(ch) and ch[j] not in sel:
                self.tree.move(iid, "", j)

    # ---- per-file trims ----
    def _set_trim_cell(self, iid):
        t = self.file_trim.get(iid)
        if not t: self.tree.set(iid, "trim", ""); return
        s, e = core.parse_time(t[0]) or 0, core.parse_time(t[1])
        self.tree.set(iid, "trim", f"{core.fmt_time(s)} – {core.fmt_time(e) if e is not None else 'end'}")

    def apply_file_trim(self):
        ids = self._selected_ids()
        if not ids: return messagebox.showinfo("File trim", "Select one or more files first, then set Start/End (type them or drag on the waveform).")
        s, e = self.start.get().strip(), self.end.get().strip()
        if not s and not e: return messagebox.showinfo("File trim", "Set a Start and/or End first.")
        err = core.validate(core.Options(start=s, end=e))
        if err: return messagebox.showerror("Check your settings", err)
        for iid in ids:
            self.file_trim[iid] = (s, e); self._set_trim_cell(iid)
        self._update_estimate()

    def clear_file_trim(self):
        for iid in (self._selected_ids() or self._ids()):
            self.file_trim.pop(iid, None); self._set_trim_cell(iid)
        self._update_estimate()

    # ---- saved queues ----
    QUEUE_KEYS = ("format", "bitrate", "sample_rate", "channels", "suffix", "speed", "volume", "normalize",
                  "fade_in", "fade_out", "crossfade", "keep_meta", "auto_title")

    def save_queue(self):
        if not self._ids(): return messagebox.showinfo("Save queue", "Add some files first.")
        dst = filedialog.asksaveasfilename(defaultextension=".cbqueue", initialfile="queue.cbqueue",
                                           filetypes=[("CircuitBridge queue", "*.cbqueue")])
        if not dst: return
        entries = []
        for iid in self._ids():
            t = self.file_trim.get(iid) or ("", "")
            entries.append({"path": self.items[iid], "start": t[0], "end": t[1]})
        try:
            core.save_queue(dst, entries, {k: getattr(self, k).get() for k in self.QUEUE_KEYS})
            self.status.set(f"Saved queue of {len(entries)} file(s).")
        except Exception as e:
            messagebox.showerror("Save queue", str(e))

    def load_queue(self):
        if self.running: return
        p = filedialog.askopenfilename(filetypes=[("CircuitBridge queue", "*.cbqueue"), ("All files", "*.*")])
        if not p: return
        try: entries, settings = core.load_queue(p)
        except Exception as e: return messagebox.showerror("Load queue", str(e))
        for k, v in settings.items():
            if k in self.QUEUE_KEYS:
                try: getattr(self, k).set(v)
                except Exception: pass
        self._add([e["path"] for e in entries])
        by_path = {v: k for k, v in self.items.items()}
        missing = 0
        for e in entries:
            iid = by_path.get(os.path.normpath(e["path"]))
            if iid is None: missing += 1; self.log("Queue file not found: " + e["path"]); continue
            if e["start"] or e["end"]:
                self.file_trim[iid] = (e["start"], e["end"]); self._set_trim_cell(iid)
        self.status.set(f"Loaded queue: {len(entries) - missing} file(s)" + (f", {missing} missing (see Log)." if missing else "."))

    def choose_output(self):
        p = filedialog.askdirectory()
        if p: self.output.set(p)

    def choose_cover(self):
        p = filedialog.askopenfilename(filetypes=[("Image files", "*.jpg *.jpeg *.png"), ("All files", "*.*")])
        if p:
            self.cover = p
            if self.cover_label is not None: self.cover_label.config(text=os.path.basename(p))

    def clear_cover(self):
        self.cover = ""
        if self.cover_label is not None: self.cover_label.config(text="No cover selected")

    # ------------------------------------------------------------ estimate
    def _update_action_label(self):
        n = len(self._selected_ids())
        self.convert_btn.configure(text=(f"Convert {n} selected file" + ("s" if n != 1 else "")) if n else "Convert all files")

    def _refresh_columns(self):
        cols = ("name", "dur", "size", "trim", "status") if self.file_trim else ("name", "dur", "size", "status")
        try: self.tree.configure(displaycolumns=cols)
        except Exception: pass

    def _update_estimate(self):
        self._update_action_label(); self._refresh_columns(); self._sync_empty(); self._refresh_actions(); self._restripe()
        try:
            o = self.options(); total = 0.0; known = 0
            for iid in self._targets():
                pr = self.probes.get(self.items[iid])
                if pr and pr.duration and pr.has_audio:
                    oi = core.options_for(o, self.file_trim.get(iid))
                    total += core.estimate_bytes(core.effective_duration(pr.duration, oi), oi); known += 1
            self.estimate.set(f"Estimated total size: about {core.human_size(total)}" if known else "")
        except Exception:
            self.estimate.set("Check the trim / speed values in Settings")

    # ------------------------------------------------------------ preview / waveform
    def preview(self):
        ids = self._selected_ids() or self._ids()[:1]
        if not ids: return messagebox.showinfo("Preview", "Add a media file first.")
        if not self._need_tool("ffplay"): return
        tool = core.find_tool("ffplay")
        o = self.options(); o.fade_in = o.fade_out = "0"
        err = core.validate(o)
        if err: return messagebox.showerror("Check your settings", err)
        o = core.options_for(o, self.file_trim.get(ids[0]))
        self.stop_preview()
        src = self.items[ids[0]]; pr = self.probes.get(src)
        cmd = [tool, "-autoexit", "-loglevel", "quiet", "-window_title", "Preview — " + os.path.basename(src)]
        st, en = core.parse_time(o.start) or 0, core.parse_time(o.end)
        if st: cmd += ["-ss", str(st)]
        if en is not None: cmd += ["-t", str(en - st)]
        flt = core.build_filters(o, None)
        if flt: cmd += ["-af", ",".join(flt)]
        cmd.append(src)
        try: self.preview_proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=core.NO_WINDOW)
        except Exception as e: messagebox.showerror("Preview error", str(e))
        self._refresh_actions()

    def stop_preview(self):
        if self._preview_alive():
            if self.preview_paused: self._suspend(self.preview_proc, False)      # a frozen process cannot exit
            try: self.preview_proc.terminate()
            except Exception: pass
        self.preview_proc = None; self.preview_paused = False
        self._refresh_actions()

    def waveform(self):
        ids = self._selected_ids() or self._ids()[:1]
        if not ids: return messagebox.showinfo("Waveform", "Add a media file first.")
        if not self._need_tool("ffmpeg"): return
        src = self.items[ids[0]]
        out = os.path.join(tempfile.gettempdir(), "circuitbridge_waveform.png")
        self.wave_png = None; self.wave_msg = "Rendering waveform…"; self._wf_draw()
        def work():
            try:
                core.make_waveform(src, out, color=PALETTES[self.dark.get()]["accent"].lstrip("#"), size=f"{WF_W}x{WF_H}")
                self.q.put(("wave", out, None, src))
            except Exception as e: self.q.put(("wave", None, str(e), src))
        threading.Thread(target=work, daemon=True).start()

    def save_waveform(self):
        if not self.wave_png or not os.path.isfile(self.wave_png):
            return messagebox.showinfo("Waveform", "Generate a waveform first.")
        dst = filedialog.asksaveasfilename(defaultextension=".png", initialfile="waveform.png", filetypes=[("PNG image", "*.png")])
        if dst: shutil.copyfile(self.wave_png, dst)

    # ------------------------------------------------------------ run
    def _begin(self, label):
        self.running = True; self.cancel_ev.clear(); self.progress["value"] = 0
        self._t0 = time.time(); self._label = label; self._hide_banner()
        self.status.set(label); self._refresh_actions()

    def _end(self):
        self.running = False
        self._refresh_actions()

    def _ready_targets(self):
        ids = self._targets(); ok = []
        for iid in ids:
            pr = self.probes.get(self.items[iid])
            if pr is not None and not pr.has_audio:
                self._set_status(iid, "Skipped — no audio stream", "fail"); continue
            ok.append(iid)
        return ok

    def convert(self):
        if self.running: return
        if not self._ids(): return messagebox.showinfo("Convert", "Please add some files first \u2013 click \u201cAdd Files\u201d.")
        if not self._need_tool("ffmpeg"): return
        o = self.options(); err = core.validate(o)
        if err: return messagebox.showerror("Check your settings", err)
        ids = self._ready_targets()
        if not ids: return
        jobs = [(iid, self.items[iid], self.probes.get(self.items[iid]), self.file_trim.get(iid)) for iid in ids]
        for iid in ids: self._set_status(iid, "Queued")
        self._begin(f"Converting {len(jobs)} file(s)…")
        threading.Thread(target=self._worker, args=(jobs, o, self.output.get(), self.same_folder.get(), self.suffix.get(), int(self.jobs.get() or 1)), daemon=True).start()

    def _worker(self, jobs, o, outdir, same, suffix, nthreads=1):
        n = len(jobs); fr = [0.0] * n; res = {"ok": 0, "bad": 0}; lock = threading.Lock(); reserved = set(); plan = []
        for iid, src, pr, trim in jobs:                # names are claimed up front so parallel jobs can't collide
            folder = os.path.dirname(src) if same else outdir
            try:
                os.makedirs(folder, exist_ok=True)
                dst = core.unique_path(folder, os.path.splitext(os.path.basename(src))[0] + suffix, o.format, reserved)
                plan.append((iid, src, pr, dst, None, trim))
            except Exception as e:
                plan.append((iid, src, pr, None, e, trim))
        last_folder = os.path.dirname(plan[0][3]) if plan and plan[0][3] else outdir

        def finish(i):
            fr[i] = 1.0; self.q.put(("overall", sum(fr) / n * 100))

        def run(i):
            iid, src, pr, dst, err, trim = plan[i]
            try:
                if err is not None: raise err
                if self.cancel_ev.is_set(): self.q.put(("fstatus", iid, "Cancelled", "fail")); return
                self.q.put(("fprog", iid, 0.0, sum(fr) / n * 100))
                def prog(f):
                    fr[i] = f; self.q.put(("fprog", iid, f, sum(fr) / n * 100))
                core.convert_one(src, dst, core.options_for(o, trim), pr.duration if pr else None, prog, self.cancel_ev, pr)
                with lock: res["ok"] += 1
                self.q.put(("fstatus", iid, "Done → " + os.path.basename(dst), "done"))
                self.q.put(("log", f"Converted {src} → {dst}"))
            except core.Cancelled:
                self.q.put(("fstatus", iid, "Cancelled", "fail"))
            except Exception as e:
                with lock: res["bad"] += 1
                self.q.put(("fstatus", iid, "Failed \u2013 " + core.friendly_error(e), "fail")); self.q.put(("log", f"FAILED {src}: {e}"))
            finally:
                finish(i)

        with ThreadPoolExecutor(max_workers=max(1, min(int(nthreads), 4))) as ex:
            list(ex.map(run, range(n)))
        self.q.put(("done", res["ok"], res["bad"], self.cancel_ev.is_set(), last_folder))

    def merge(self):
        if self.running: return
        ids = [i for i in self._ready_targets()]
        if len(ids) < 2: return messagebox.showinfo("Merge", "Select at least two files. They are merged in list order.")
        if not self._need_tool("ffmpeg"): return
        o = self.options(); err = core.validate(o)
        if err: return messagebox.showerror("Check your settings", err)
        try: xf = float(self.crossfade.get() or 0)
        except ValueError: return messagebox.showerror("Check your settings", "Crossfade must be a number of seconds.")
        if not 0 <= xf <= 30: return messagebox.showerror("Check your settings", "Crossfade must be between 0 and 30 seconds.")
        files = [self.items[i] for i in ids]; trims = [self.file_trim.get(i) for i in ids]
        durs = [(self.probes.get(p).duration if self.probes.get(p) else None) or 0 for p in files]
        outdir = os.path.dirname(files[0]) if self.same_folder.get() else self.output.get()
        os.makedirs(outdir, exist_ok=True)
        dst = filedialog.asksaveasfilename(initialdir=outdir, initialfile="merged." + o.format,
                                           defaultextension="." + o.format, filetypes=[(o.format.upper(), "*." + o.format)])
        if not dst: return
        self._begin(f"Merging {len(files)} files…")
        def work():
            try:
                core.merge_files(files, durs, dst, o, os.path.dirname(dst) or outdir,
                                 lambda f: self.q.put(("overall", f * 100)), self.cancel_ev, xf, trims)
                self.q.put(("merge_done", dst))
            except core.Cancelled: self.q.put(("merge_cancel",))
            except Exception as e: self.q.put(("merge_error", str(e)))
        threading.Thread(target=work, daemon=True).start()

    def cancel(self):
        if self.running:
            self.cancel_ev.set(); self.status.set("Cancelling…")

    def open_output(self, folder=None):
        folder = folder or self.output.get()
        try:
            os.makedirs(folder, exist_ok=True)
            if os.name == "nt": os.startfile(folder)
            elif sys.platform == "darwin": subprocess.Popen(["open", folder])
            else: subprocess.Popen(["xdg-open", folder])
        except Exception as e:
            messagebox.showerror("Open folder", str(e))

    # ------------------------------------------------------------ queue pump
    def _poll(self):
        try:
            while True:
                m = self.q.get_nowait(); k = m[0]
                if k == "probe":
                    _, iid, p, pr = m
                    if iid in self.items:
                        self.probes[p] = pr
                        self.tree.set(iid, "dur", core.fmt_time(pr.duration))
                        self._set_status(iid, "Ready" if pr.has_audio else "No audio stream", None if pr.has_audio else "fail")
                        self._update_estimate()
                elif k == "fprog":
                    _, iid, f, overall = m
                    self._progress(overall); self._set_status(iid, f"Converting… {int(f * 100)}%")
                elif k == "fstatus": self._set_status(m[1], m[2], m[3])
                elif k == "overall": self._progress(m[1])
                elif k == "log": self.log(m[1])
                elif k == "ffmpeg_installed":
                    _, ok, msg = m; self.installing = False; self.status.set(msg); self.log(msg)
                    (messagebox.showinfo if ok else messagebox.showwarning)("FFmpeg", msg)
                    if ok: self._reprobe_all()
                elif k == "dl_status": self.status.set(m[1])
                elif k == "dl_file": self.log("Downloaded: " + m[1]); self._add([m[1]])
                elif k == "dl_error":
                    self.log(f"Download failed ({m[1]}): {m[2]}"); messagebox.showerror("Download failed", core.friendly_error(m[2]) + "\n\nDetails:\n" + m[2][-500:])
                elif k == "dl_done":
                    _, ok, bad, cancelled = m; self.dl_active = False
                    self.status.set(("Download cancelled. " if cancelled else "") + f"{ok} downloaded" + (f", {bad} failed." if bad else "."))
                elif k == "deno_installed":
                    _, ok, msg = m; self.dl_installing = False; self.status.set(msg); self.log(msg)
                    (messagebox.showinfo if ok else messagebox.showwarning)("Deno", msg + ("\n\nNow press Add link again." if ok else ""))
                elif k == "ytdlp_installed":
                    _, ok, msg = m; self.dl_installing = False; self.status.set(msg); self.log(msg)
                    (messagebox.showinfo if ok else messagebox.showwarning)("yt-dlp", msg)
                elif k == "wave":
                    _, path, err, src = m
                    if err:
                        self.wave_png = None; self.wave_msg = "Waveform failed — see Log"; self._wf_draw(); self.log("Waveform error: " + err)
                    else:
                        pr = self.probes.get(src); self.wave_dur = pr.duration if pr else None
                        self._show_wave(path)
                elif k == "done":
                    _, ok, bad, cancelled, folder = m; self._end()
                    self.status.set(("Cancelled. " if cancelled else "Finished. ") + f"{ok} converted" + (f", {bad} failed (details: Settings \u2192 Activity log)" if bad else "") + ".")
                    if not cancelled and ok and not bad:
                        self._show_banner(f"All done! {ok} file" + ("s" if ok != 1 else "") + " converted.", folder)
                    if not cancelled and ok and self.open_when_done.get(): self.open_output(folder)
                    if bad: self.root.bell()
                elif k == "merge_done":
                    self._end(); self.progress["value"] = 100; self.status.set("Merged to " + m[1]); self.log("Merged → " + m[1])
                    self._show_banner("All done! Your files were joined into one.", os.path.dirname(m[1]))
                    messagebox.showinfo("Merge complete", m[1])
                elif k == "merge_cancel": self._end(); self.status.set("Merge cancelled.")
                elif k == "merge_error":
                    self._end(); self.status.set("Merge failed — see Log."); self.log("Merge failed: " + m[1]); messagebox.showerror("Merge failed", core.friendly_error(m[1]) + "\n\nDetails:\n" + m[1][-500:])
        except queue.Empty:
            pass
        if self.preview_proc is not None and not self._preview_alive():       # preview finished by itself
            self.preview_proc = None
        self._refresh_actions()
        self.root.after(100, self._poll)

    def _show_wave(self, path):
        self.wave_png = path
        try:
            self.wave_photo = tk.PhotoImage(file=path)
        except tk.TclError:
            self.wave_png = None; self.wave_msg = f"Waveform saved at {path} but could not be displayed."
        self._wf_draw()

    # ---- interactive waveform: drag to set Start / End ----
    def _wf_sel(self):
        d = self.wave_dur or 0
        try: s = core.parse_time(self.start.get()) or 0
        except ValueError: s = 0
        try: e = core.parse_time(self.end.get()) or d
        except ValueError: e = d
        return min(s, d), min(max(e, s), d) if d else e

    def _wf_draw(self):
        cv = self.wave_canvas; p = PALETTES[self.dark.get()]
        if cv is None: return
        cv.delete("all")
        if not (self.wave_png and self.wave_photo and self.wave_dur):
            cv.create_text(10, WF_H // 2, anchor="w", fill=p["muted"], text=self.wave_msg); return
        cv.create_image(0, 0, anchor="nw", image=self.wave_photo)
        s, e = self._wf_sel(); x1 = core.time_to_x(s, WF_W, self.wave_dur); x2 = core.time_to_x(e, WF_W, self.wave_dur)
        if x1 > 0: cv.create_rectangle(0, 0, x1, WF_H, fill=p["card"], stipple="gray50", outline="")
        if x2 < WF_W: cv.create_rectangle(x2, 0, WF_W, WF_H, fill=p["card"], stipple="gray50", outline="")
        for x in (x1, x2): cv.create_line(x, 0, x, WF_H, fill=p["accent"], width=2)
        cv.create_text(2, WF_H + 9, anchor="w", fill=p["fg"], text=f"Start {core.fmt_time_ms(s)}")
        cv.create_text(WF_W // 2, WF_H + 9, fill=p["muted"], text=f"Selected {core.fmt_time_ms(e - s)}  •  file length {core.fmt_time(self.wave_dur)}")
        cv.create_text(WF_W - 2, WF_H + 9, anchor="e", fill=p["fg"], text=f"End {core.fmt_time_ms(e)}")

    def _wf_set(self, s, e):
        d = self.wave_dur
        self.start.set("" if s < 0.05 else core.fmt_time_ms(s))
        self.end.set("" if e > d - 0.05 else core.fmt_time_ms(e))

    def _wf_press(self, ev):
        if not (self.wave_png and self.wave_dur): return
        s, e = self._wf_sel()
        x1 = core.time_to_x(s, WF_W, self.wave_dur); x2 = core.time_to_x(e, WF_W, self.wave_dur)
        if abs(ev.x - x1) <= 7: self.wave_drag = "start"
        elif abs(ev.x - x2) <= 7: self.wave_drag = "end"
        else: self.wave_drag = "new"; self.wave_anchor = ev.x

    def _wf_motion(self, ev):
        if not (self.wave_drag and self.wave_dur): return
        s, e = self._wf_sel()
        self._wf_set(*core.drag_selection(self.wave_drag, ev.x, self.wave_anchor, s, e, WF_W, self.wave_dur))

    def _wf_clear(self, ev=None):
        self.start.set(""); self.end.set("")

    def _on_close(self):
        if self.running and not messagebox.askyesno("Quit", "A job is running. Cancel it and quit?"):
            return
        self.cancel_ev.set(); self.dl_cancel.set(); self.stop_preview(); self._save_settings(); self.root.destroy()


def main():
    if os.name == "nt":                      # crisp text on high-DPI screens
        try:
            import ctypes
            try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception: ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    root = TkinterDnD.Tk() if HAVE_DND else tk.Tk()
    app = App(root)
    app.add_paths(sys.argv[1:])
    root.mainloop()


if __name__ == "__main__":
    main()

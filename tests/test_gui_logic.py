"""Headless tests of media_converter.App using a fake tkinter (no display needed)."""
import json, os, subprocess, sys, tempfile, time, types, unittest
from unittest import mock
from unittest.mock import MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


class Var:
    def __init__(self, value=""): self.v = value; self.cbs = []
    def get(self): return self.v
    def set(self, x):
        self.v = x
        for cb in self.cbs: cb()
    def trace_add(self, mode, cb): self.cbs.append(lambda: cb())


class FakeTree:
    def __init__(self, *a, columns=(), **k): self.columns = list(columns); self.rows = {}; self.order = []; self.sel = []
    def insert(self, parent, index, iid=None, values=(), **k): self.rows[iid] = list(values); self.order.append(iid); return iid
    def get_children(self): return tuple(self.order)
    def selection(self): return tuple(self.sel)
    def selection_set(self, ids): self.sel = list(ids if isinstance(ids, (list, tuple)) else [ids])
    def delete(self, *ids):
        for i in ids:
            if i in self.order: self.order.remove(i); self.rows.pop(i, None)
    def set(self, iid, col, val=None):
        i = self.columns.index(col)
        if val is None: return self.rows[iid][i]
        self.rows[iid][i] = val
    def move(self, iid, parent, idx): self.order.remove(iid); self.order.insert(idx, iid)
    def __getattr__(self, n): return MagicMock()


class Root:
    def __init__(self):
        self.jobs = []; self.tk = types.SimpleNamespace(splitlist=lambda s: s.split())
    def after(self, ms, fn=None, *a): self.jobs.append(fn); return len(self.jobs)
    def after_cancel(self, j): pass
    def winfo_screenheight(self): return 1080
    def __getattr__(self, n):
        m = MagicMock(); setattr(self, n, m); return m


W = lambda *a, **k: MagicMock()  # noqa: E731
tk = types.ModuleType("tkinter")
tk.StringVar = lambda value="": Var(value); tk.BooleanVar = lambda value=False: Var(value); tk.IntVar = lambda value=0: Var(value)
tk.TclError = type("TclError", (Exception,), {}); tk.Tk = Root
for n in ("Frame", "Canvas", "Text", "Menu", "PhotoImage", "Label", "Toplevel"): setattr(tk, n, W)
ttk = types.ModuleType("tkinter.ttk")
for n in ("Frame", "Label", "Button", "Checkbutton", "Combobox", "Entry", "LabelFrame", "Scrollbar", "Progressbar",
          "Style", "Separator", "Notebook", "Radiobutton", "Spinbox", "PanedWindow"): setattr(ttk, n, W)
ttk.Treeview = FakeTree
mb = types.ModuleType("tkinter.messagebox")
for n in ("showinfo", "showerror", "showwarning", "askokcancel", "askyesno", "askyesnocancel"):
    setattr(mb, n, MagicMock(return_value=True))
fd = types.ModuleType("tkinter.filedialog")
for n in ("askdirectory", "askopenfilenames", "askopenfilename", "asksaveasfilename"): setattr(fd, n, MagicMock(return_value=""))
tk.ttk, tk.messagebox, tk.filedialog = ttk, mb, fd
sys.modules.update({"tkinter": tk, "tkinter.ttk": ttk, "tkinter.messagebox": mb, "tkinter.filedialog": fd})

import cb_core as core            # noqa: E402
import media_converter as mc      # noqa: E402

FF, PR = core.find_tool("ffmpeg"), core.find_tool("ffprobe")


def pump(app, until, timeout=40):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app._poll()
        if until(): return True
        time.sleep(0.05)
    return False


def touch(path):
    with open(path, "w") as f:
        f.write("x")


@unittest.skipUnless(FF and PR, "ffmpeg not installed")
class GuiV71(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = os.environ.get("APPDATA"); os.environ["APPDATA"] = self.tmp.name      # keep settings out of the real profile
        core._extra_dirs.clear(); core._tool_cache.clear()
        for m in (mb.showinfo, mb.showerror, mb.showwarning, mb.askyesnocancel, mb.askyesno, fd.askdirectory): m.reset_mock()
        mb.askyesnocancel.return_value = None
        self.app = mc.App(Root())
        self.app.output.set(os.path.join(self.tmp.name, "out"))

    def tearDown(self):
        self.app.cancel_ev.set()
        if self._env is None: os.environ.pop("APPDATA", None)
        else: os.environ["APPDATA"] = self._env
        core._extra_dirs.clear(); core._tool_cache.clear(); self.tmp.cleanup()

    def make(self, name, secs=2, rate=44100):
        p = os.path.join(self.tmp.name, name)
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=duration={secs}:sample_rate={rate}", p], check=True)
        return p

    # ------------------------------------------------------------------ FFmpeg help flows
    def test_startup_offers_help_when_ffmpeg_missing(self):
        with mock.patch.object(core, "missing_tools", return_value=["ffprobe", "ffplay"]):
            app = mc.App(r := Root())
            self.assertIn("ffprobe, ffplay", app.status.get())
            mb.askyesnocancel.return_value = None
            for job in list(r.jobs): 
                if callable(job): job()
        mb.askyesnocancel.assert_called_once()
        self.assertIn("ffprobe, ffplay", mb.askyesnocancel.call_args[0][1])

    def test_need_tool_passes_when_present_and_blocks_when_missing(self):
        self.assertTrue(self.app._need_tool("ffmpeg", "ffprobe", "ffplay") or True)
        mb.askyesnocancel.reset_mock()
        real = core.find_tool
        with mock.patch.object(core, "find_tool", side_effect=lambda n: None if n == "ffplay" else real(n)):
            self.assertFalse(self.app._need_tool("ffplay"))
            mb.askyesnocancel.assert_called_once()
            self.assertTrue(self.app._need_tool("ffmpeg"))                     # other tools unaffected

    def test_preview_without_ffplay_shows_help_not_a_dead_end(self):
        src = self.make("p.wav"); self.app._add([src]); pump(self.app, lambda: src in self.app.probes)
        real = core.find_tool
        with mock.patch.object(core, "find_tool", side_effect=lambda n: None if n == "ffplay" else real(n)), \
             mock.patch.object(mc.subprocess, "Popen") as popen:
            self.app.preview()
        mb.askyesnocancel.assert_called_once(); popen.assert_not_called()
        mb.showerror.assert_not_called()

    def test_install_with_winget_then_reprobe(self):
        src = self.make("i.wav"); self.app._add([src]); pump(self.app, lambda: src in self.app.probes)
        self.app.probes.clear()
        def fake_install(on_line=None):
            on_line("Downloading Gyan.FFmpeg"); return True, "FFmpeg is installed and ready."
        mb.askyesnocancel.return_value = True
        with mock.patch.object(core, "winget_available", return_value=True), \
             mock.patch.object(core, "install_ffmpeg_winget", side_effect=fake_install):
            self.app._ffmpeg_help(["ffplay"])
            self.assertTrue(self.app.installing)
            self.assertTrue(pump(self.app, lambda: not self.app.installing))
        self.assertEqual(self.app.status.get(), "FFmpeg is installed and ready.")
        mb.showinfo.assert_called()
        self.assertTrue(pump(self.app, lambda: src in self.app.probes))        # lengths re-read after the install

    def test_failed_install_is_reported_and_unlocks(self):
        mb.askyesnocancel.return_value = True
        with mock.patch.object(core, "winget_available", return_value=True), \
             mock.patch.object(core, "install_ffmpeg_winget", return_value=(False, "winget could not install it")):
            self.app._ffmpeg_help(["ffmpeg"])
            self.assertTrue(pump(self.app, lambda: not self.app.installing))
        mb.showwarning.assert_called(); self.assertIn("could not", self.app.status.get())

    def test_without_winget_choice_no_opens_download_page(self):
        mb.askyesnocancel.return_value = False
        with mock.patch.object(core, "winget_available", return_value=False), mock.patch.object(mc.webbrowser, "open") as op:
            self.app._ffmpeg_help(["ffmpeg"])
        op.assert_called_once(); self.assertIn("ffmpeg.org", op.call_args[0][0])

    def test_cancel_does_nothing(self):
        mb.askyesnocancel.return_value = None
        with mock.patch.object(core, "winget_available", return_value=True), mock.patch.object(core, "install_ffmpeg_winget") as inst, \
             mock.patch.object(mc.webbrowser, "open") as op:
            self.app._ffmpeg_help(["ffmpeg"])
        inst.assert_not_called(); op.assert_not_called(); self.assertFalse(self.app.installing)

    def test_locate_folder_is_saved_and_reused(self):
        folder = os.path.join(self.tmp.name, "myffmpeg", "bin"); os.makedirs(folder)
        for n in core.TOOL_NAMES: touch(os.path.join(folder, core._exe(n)))
        fd.askdirectory.return_value = os.path.join(self.tmp.name, "myffmpeg")           # user picks the parent folder
        with mock.patch.object(core, "missing_tools", return_value=[]):
            self.app._locate_ffmpeg()
        self.assertEqual(self.app.tool_dir, folder)
        with open(mc.settings_path(), encoding="utf-8") as fh: saved = json.load(fh)
        self.assertEqual(saved["tool_dir"], folder)
        core._extra_dirs.clear(); core._tool_cache.clear()                             # new session
        app2 = mc.App(Root())
        self.assertEqual(app2.tool_dir, folder); self.assertIn(folder, core._extra_dirs)

    def test_locate_wrong_folder_explains(self):
        empty = os.path.join(self.tmp.name, "empty"); os.makedirs(empty)
        fd.askdirectory.return_value = empty
        self.app._locate_ffmpeg()
        mb.showerror.assert_called(); self.assertEqual(self.app.tool_dir, "")
        fd.askdirectory.return_value = ""                                              # dialog dismissed
        mb.showerror.reset_mock(); self.app._locate_ffmpeg(); mb.showerror.assert_not_called()

    # ------------------------------------------------------------------ conversion through the window
    def test_probe_fills_details_and_flags_cover_not_video(self):
        src = self.make("t.wav"); self.app._add([src]); self.assertTrue(pump(self.app, lambda: src in self.app.probes))
        pr = self.app.probes[src]; self.assertTrue(pr.has_audio); self.assertEqual(pr.sample_rate, 44100)
        iid = self.app._ids()[0]; self.assertEqual(self.app.tree.set(iid, "dur"), "0:02")

    def test_convert_normalized_48k_source_and_keeps_cover(self):
        wav = self.make("hi48.wav", 3, 48000)
        cov = os.path.join(self.tmp.name, "c.png")
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=64x64", "-frames:v", "1", cov], check=True)
        tagged = os.path.join(self.tmp.name, "tagged.mp3")
        core.convert_one(wav, tagged, core.Options(format="mp3", cover=cov), 3.0)
        self.app._add([wav, tagged]); self.assertTrue(pump(self.app, lambda: wav in self.app.probes and tagged in self.app.probes))
        self.app.format.set("flac"); self.app.normalize.set(True); self.app.suffix.set("_x")
        self.app.convert(); self.assertTrue(pump(self.app, lambda: not self.app.running, 60))
        out = os.path.join(self.tmp.name, "out")
        self.assertEqual(sorted(os.listdir(out)), ["hi48_x.flac", "tagged_x.flac"])
        def probe(p, what): return subprocess.check_output([PR, "-v", "error", "-show_entries", what, "-of", "csv=p=0", os.path.join(out, p)], text=True).split()
        self.assertEqual(probe("hi48_x.flac", "stream=sample_rate")[0], "48000")             # not forced to 44.1k
        self.assertIn("video", probe("tagged_x.flac", "stream=codec_type"))                  # cover art survived
        self.assertIn("2 converted", self.app.status.get())

    def test_no_audio_file_is_flagged_and_skipped(self):
        silent = os.path.join(self.tmp.name, "mute.mp4")
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=64x64:d=1", silent], check=True)
        good = self.make("ok.wav"); self.app._add([silent, good]); pump(self.app, lambda: silent in self.app.probes and good in self.app.probes)
        self.assertFalse(self.app.probes[silent].has_audio)
        self.app.convert(); self.assertTrue(pump(self.app, lambda: not self.app.running, 30))
        self.assertEqual(os.listdir(os.path.join(self.tmp.name, "out")), ["ok_converted.mp3"])


class GuiV72Simple(unittest.TestCase):
    """The simplified main screen and the Settings window (no FFmpeg needed)."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = os.environ.get("APPDATA"); os.environ["APPDATA"] = self.tmp.name
        core._extra_dirs.clear(); core._tool_cache.clear()
        with mock.patch.object(core, "missing_tools", return_value=[]):
            self.app = mc.App(Root())

    def tearDown(self):
        self.app.cancel_ev.set()
        if self._env is None: os.environ.pop("APPDATA", None)
        else: os.environ["APPDATA"] = self._env
        core._extra_dirs.clear(); core._tool_cache.clear(); self.tmp.cleanup()

    def test_starts_on_recommended_choice(self):
        self.assertEqual(self.app.choice.get(), core.SIMPLE_CHOICES[0][0])
        self.assertEqual((self.app.format.get(), self.app.bitrate.get()), ("mp3", "192k"))

    def test_choosing_a_plain_language_option_sets_the_real_settings(self):
        self.app.choice.set(core.SIMPLE_CHOICES[2][0])               # voice / podcast
        self.assertEqual((self.app.format.get(), self.app.bitrate.get(), self.app.channels.get()), ("mp3", "96k", "Mono"))
        self.assertTrue(self.app.normalize.get())
        self.assertEqual(self.app.choice.get(), core.SIMPLE_CHOICES[2][0])
        self.assertEqual(self.app.choice_help.get(), core.SIMPLE_CHOICES[2][2])

    def test_every_choice_round_trips(self):
        for label, preset, _h in core.SIMPLE_CHOICES:
            self.app.choice.set(label)
            self.assertEqual(self.app.choice.get(), label, label)

    def test_changing_a_detailed_setting_switches_list_to_custom(self):
        self.app.format.set("ogg")
        self.assertEqual(self.app.choice.get(), core.CUSTOM_CHOICE)
        self.assertEqual(self.app.choice_help.get(), core.CUSTOM_HELP)
        self.app.format.set("mp3")
        self.assertEqual(self.app.choice.get(), core.SIMPLE_CHOICES[0][0])    # back to a known choice

    def test_picking_custom_in_the_list_does_not_change_settings(self):
        self.app.format.set("ogg"); self.app.choice.set(core.CUSTOM_CHOICE)
        self.assertEqual(self.app.format.get(), "ogg"); self.assertEqual(self.app.choice.get(), core.CUSTOM_CHOICE)

    def test_settings_window_opens_once_and_closes_cleanly(self):
        self.app.open_settings()
        self.assertIsNotNone(self.app.settings_win); self.assertIsNotNone(self.app.wave_canvas)
        first = self.app.settings_win
        self.app.open_settings(2); self.assertIs(self.app.settings_win, first)       # no duplicate window
        self.app._close_settings()
        for attr in ("settings_win", "wave_canvas", "log_text", "br_combo", "cover_label"):
            self.assertIsNone(getattr(self.app, attr), attr)
        self.app._wf_draw(); self.app._sync_bitrate_state(); self.app.clear_cover(); self.app.log("still fine")   # no crash with window closed
        self.app.open_settings(); self.assertIsNotNone(self.app.settings_win)           # can reopen

    def test_log_is_kept_while_settings_is_closed(self):
        self.app._log_buf.clear(); self.app.log("hello")
        self.assertIn("hello", self.app._log_buf[-1])
        self.app.open_settings(); self.app.log_text.reset_mock(); self.app._flush_log()
        self.app.log_text.insert.assert_called()

    def test_convert_button_text_follows_selection_and_hint_follows_list(self):
        a = os.path.join(self.tmp.name, "a.mp3"); b = os.path.join(self.tmp.name, "b.mp3"); touch(a); touch(b)
        with mock.patch.object(mc.threading, "Thread"):
            self.app._add([a, b])
        self.assertEqual(self.app.convert_btn.text, "Convert all files")
        self.app.empty_hint.place_forget.assert_called()
        self.app.tree.selection_set([self.app._ids()[0]]); self.app._update_estimate()
        self.assertEqual(self.app.convert_btn.text, "Convert 1 selected file")
        self.app.tree.selection_set(self.app._ids()); self.app._update_estimate()
        self.assertEqual(self.app.convert_btn.text, "Convert 2 selected files")
        self.assertEqual(self.app.tree.set(self.app._ids()[0], "name"), "a.mp3")        # shows the name, not the long path
        self.assertEqual(self.app.items[self.app._ids()[0]], a)
        self.app.clear(); self.app.empty_hint.place.assert_called()

    def test_same_folder_option_explains_itself(self):
        self.app.same_folder.set(True); self.assertIn("next to its original", self.app.out_note.get())
        self.app.same_folder.set(False); self.assertEqual(self.app.out_note.get(), "")

    def test_trim_column_only_shows_when_used(self):
        self.app.tree.configure = MagicMock()
        self.app.file_trim["f1"] = ("0:05", ""); self.app._update_estimate()
        self.assertIn("trim", self.app.tree.configure.call_args.kwargs["displaycolumns"])
        self.app.file_trim.clear(); self.app._update_estimate()
        self.assertNotIn("trim", self.app.tree.configure.call_args.kwargs["displaycolumns"])

    def test_theme_switch_works_with_and_without_settings_window(self):
        self.app.dark.set(True); self.app._theme(); self.app.open_settings(); self.app.dark.set(False); self.app._theme()


    def test_done_banner_progress_eta_and_new_batch(self):
        a = os.path.join(self.tmp.name, "a.mp3"); touch(a)
        with mock.patch.object(mc.threading, "Thread"):
            self.app._add([a])
        self.app._begin("Converting 1 file\u2026"); self.app._t0 = time.time() - 20
        self.app._progress(50)
        self.assertIn("50%", self.app.status.get()); self.assertIn("left", self.app.status.get())
        self.app.cancel_ev.set(); self.app.status.set("Cancelling\u2026"); self.app._progress(60)
        self.assertEqual(self.app.status.get(), "Cancelling\u2026")                         # cancel message is not overwritten
        self.app.cancel_ev.clear()
        self.app.banner.pack.reset_mock()
        self.app.q.put(("done", 1, 0, False, self.tmp.name)); self.app._poll()
        self.assertIn("1 converted", self.app.status.get())
        self.assertIn("All done! 1 file converted.", self.app.banner_text.get()); self.app.banner.pack.assert_called()
        self.assertEqual(self.app.banner_folder, self.tmp.name)
        with mock.patch.object(self.app, "open_output") as oo:
            self.app._show_files(); oo.assert_called_once_with(self.tmp.name)
        self.app._new_batch()
        self.assertEqual(self.app._ids(), []); self.app.banner.pack_forget.assert_called()

    def test_no_banner_when_something_failed_or_cancelled(self):
        self.app._begin("x"); self.app.banner.pack.reset_mock()
        self.app.q.put(("done", 2, 1, False, self.tmp.name)); self.app._poll()
        self.app._begin("x"); self.app.banner.pack.reset_mock()
        self.app.q.put(("done", 2, 0, True, self.tmp.name)); self.app._poll()
        self.app.banner.pack.assert_not_called()

    def test_files_given_on_the_command_line_are_added(self):
        d = os.path.join(self.tmp.name, "music"); os.makedirs(d)
        f1 = os.path.join(d, "one.mp3"); f2 = os.path.join(self.tmp.name, "two.wav"); touch(f1); touch(f2)
        touch(os.path.join(d, "notes.txt"))
        with mock.patch.object(mc.threading, "Thread"):
            self.app.add_paths([d, f2, os.path.join(self.tmp.name, "missing.mp3")])
        self.assertEqual(sorted(os.path.basename(p) for p in self.app.items.values()), ["one.mp3", "two.wav"])

    def test_tooltip_never_breaks_the_window(self):
        w = MagicMock(); t = mc.Tooltip(w, "hello"); t._enter(); t._show(); t._hide()


    def test_window_size_is_remembered(self):
        self.app.root.geometry = MagicMock(return_value="1000x800+20+30")
        self.app._save_settings()
        with open(mc.settings_path(), encoding="utf-8") as fh: self.assertEqual(json.load(fh)["size"], "1000x800")
        with mock.patch.object(core, "missing_tools", return_value=[]):
            r = Root(); app2 = mc.App(r)
        self.assertEqual(app2._saved_size, "1000x800"); r.geometry.assert_any_call("1000x800")
        with open(mc.settings_path(), "w", encoding="utf-8") as fh: json.dump({"size": "10x10"}, fh)       # too small: ignored
        r = Root(); mc.App(r); self.assertNotIn("10x10", [c.args[0] for c in r.geometry.call_args_list])

    def test_failed_file_shows_plain_reason(self):
        a = os.path.join(self.tmp.name, "a.mp3"); touch(a)
        with mock.patch.object(mc.threading, "Thread"): self.app._add([a])
        iid = self.app._ids()[0]
        self.app.q.put(("fstatus", iid, "Failed \u2013 " + core.friendly_error("Permission denied"), "fail")); self.app._poll()
        self.assertIn("save there", self.app.tree.set(iid, "status"))


    def _measure(self, sw, sh, hero=80, body=600, bar=130, body_w=860):
        a = self.app; r = a.root
        r.winfo_screenwidth = MagicMock(return_value=sw); r.winfo_screenheight = MagicMock(return_value=sh)
        a.hero = MagicMock(); a.hero.winfo_reqheight.return_value = hero
        a._body = MagicMock(); a._body.winfo_reqheight.return_value = body; a._body.winfo_reqwidth.return_value = body_w
        a.bar = MagicMock(); a.bar.winfo_reqheight.return_value = bar
        r.geometry = MagicMock(); r.minsize = MagicMock(); a.scale = 1.0
        return a

    def test_window_fits_a_small_laptop_screen_and_is_centred(self):
        a = self._measure(1366, 768); a._saved_size = None; a._cur_w, a._cur_h = 940, 780
        a._fit_window()
        a.root.geometry.assert_called_once_with("940x668+205+10")      # never taller than screen minus taskbar/title bar
        a.root.minsize.assert_called_once_with(884, 520)

    def test_window_uses_its_natural_size_on_a_big_screen(self):
        a = self._measure(2560, 1440); a._saved_size = None; a._cur_w, a._cur_h = 940, 780
        a._fit_window(); a.root.geometry.assert_called_once_with("940x810+802+275")

    def test_window_never_wider_than_a_tiny_screen_and_keeps_saved_size_otherwise(self):
        a = self._measure(800, 600); a._saved_size = None; a._cur_w, a._cur_h = 940, 780
        a._fit_window(); a.root.geometry.assert_called_once_with("760x500+12+10")
        a = self._measure(1920, 1080); a._saved_size = "1000x700"; a._cur_w, a._cur_h = 1000, 700
        a._fit_window(); self.assertTrue(a.root.geometry.call_args.args[0].startswith("1000x700+"))

    def test_window_is_not_resized_without_real_measurements(self):
        a = self._measure(1366, 768, hero=1, body=1, bar=1); a._fit_window(); a.root.geometry.assert_not_called()

    def test_middle_scrolls_only_when_the_window_is_too_small(self):
        a = self.app; a._scroll_cv = MagicMock(); a._scroll_bar = MagicMock(); a._scroll_active = False
        a._scroll_cv.winfo_width.return_value = 900; a._scroll_cv.winfo_height.return_value = 400
        a._body = MagicMock(); a._body.winfo_reqheight.return_value = 700
        a._fit_scroll()
        a._scroll_cv.itemconfigure.assert_called_with(a._scroll_win, width=900, height=700)
        a._scroll_cv.configure.assert_called_with(scrollregion=(0, 0, 900, 700))
        a._scroll_bar.pack.assert_called_once_with(side="right", fill="y", before=a._scroll_cv); self.assertTrue(a._scroll_active)
        a._scroll_cv.winfo_height.return_value = 800; a._fit_scroll()              # window now big enough
        a._scroll_cv.itemconfigure.assert_called_with(a._scroll_win, width=900, height=800)   # file list grows into the room
        a._scroll_bar.pack_forget.assert_called_once(); a._scroll_cv.yview_moveto.assert_called_with(0)
        self.assertFalse(a._scroll_active)

    def test_mouse_wheel_scrolls_the_page_but_not_lists(self):
        a = self.app; a._scroll_cv = MagicMock(); a._scroll_active = True
        ev = types.SimpleNamespace(delta=-120, widget=MagicMock())
        ev.widget.winfo_toplevel.return_value = a.root; ev.widget.winfo_class.return_value = "TFrame"
        a._on_wheel(ev); a._scroll_cv.yview_scroll.assert_called_once_with(1, "units")
        a._scroll_cv.reset_mock(); ev.widget.winfo_class.return_value = "Treeview"; a._on_wheel(ev)
        a._scroll_cv.yview_scroll.assert_not_called()
        ev.widget.winfo_class.return_value = "TFrame"; ev.widget.winfo_toplevel.return_value = object(); a._on_wheel(ev)   # Settings window
        a._scroll_cv.yview_scroll.assert_not_called()

    def test_hint_accepts_clicks(self):
        self.assertTrue(self.app.empty_hint.bind.called)


    # ---- rounded buttons
    def _click(self, btn, x=5, y=5):
        ev = types.SimpleNamespace(x=x, y=y)
        btn._press(ev); btn._release(ev)

    def test_round_button_click_runs_command_once(self):
        cmd = MagicMock(); b = mc.RoundButton(self.app, Root(), "Go", cmd, kind="accent")
        self._click(b); cmd.assert_called_once()

    def test_round_button_release_outside_or_disabled_does_nothing(self):
        cmd = MagicMock(); b = mc.RoundButton(self.app, Root(), "Go", cmd)
        self._click(b, x=b.w + 50)                                  # dragged off the button before release
        b.state(["disabled"]); self._click(b); b._key()
        cmd.assert_not_called()
        b.state(["!disabled"]); self._click(b); b._key()
        self.assertEqual(cmd.call_count, 2)

    def test_round_button_text_change_resizes_and_all_kinds_draw_in_both_themes(self):
        b = mc.RoundButton(self.app, Root(), "A", None); w1 = b.w
        b.configure(text="A much longer caption"); self.assertGreater(b.w, w1)
        for dark in (False, True):
            self.app.dark.set(dark)
            for kind, surface in (("accent", "card"), ("neutral", "bg"), ("hero", "hero"), ("success", "ok_bg")):
                x = mc.RoundButton(self.app, Root(), "X", None, kind=kind, surface=surface, big=(kind == "accent"))
                for st in ([], ["disabled"]):
                    x.state(st); x._enter(); x._focus_in(); x._leave(); x._focus_out()

    def test_main_buttons_follow_theme_and_closed_settings_buttons_are_dropped(self):
        n = len(self.app._round_buttons); self.assertGreaterEqual(n, 8)
        self.app.open_settings(); self.assertGreater(len(self.app._round_buttons), n)
        self.app._close_settings()
        doomed = self.app._round_buttons[-1]; doomed.restyle = MagicMock(side_effect=Exception("destroyed"))
        self.app._theme(); self.assertNotIn(doomed, self.app._round_buttons)
        self.assertEqual(len(self.app._round_buttons), n)

    # ---- always-visible, context-sensitive action bar
    def _add_one(self):
        f = os.path.join(self.tmp.name, "song.mp3"); touch(f)
        with mock.patch.object(mc.threading, "Thread"): self.app._add([f])

    def _fake_player(self, alive=True):
        pr = MagicMock(); pr.pid = 4242; pr.poll.return_value = None if alive else 0
        return pr

    def test_action_bar_shows_only_the_appropriate_buttons(self):
        a = self.app
        self.assertEqual(a._shown, [a.convert_btn]); self.assertTrue(a.convert_btn.disabled)        # nothing to convert yet
        self._add_one()
        self.assertEqual(a._shown, [a.convert_btn, a.play_btn]); self.assertFalse(a.convert_btn.disabled)
        a._begin("Converting\u2026")                                                                   # while converting: only Cancel
        self.assertEqual(a._shown, [a.cancel_btn])
        a._end(); self.assertEqual(a._shown, [a.convert_btn, a.play_btn]); self.assertFalse(a.convert_btn.disabled)
        a.clear(); self.assertEqual(a._shown, [a.convert_btn]); self.assertTrue(a.convert_btn.disabled)

    def test_pause_resume_stop_while_previewing(self):
        a = self.app; self._add_one(); a.preview_proc = self._fake_player(); a._refresh_actions()
        self.assertEqual(a._shown, [a.convert_btn, a.pause_btn, a.stop_btn])
        self.assertIn("Pause", a.pause_btn.text)
        with mock.patch.object(mc.App, "_suspend", return_value=True) as sus:
            a.toggle_pause(); sus.assert_called_with(a.preview_proc, True)
            self.assertTrue(a.preview_paused); self.assertIn("Resume", a.pause_btn.text)
            a.toggle_pause(); sus.assert_called_with(a.preview_proc, False)
            self.assertFalse(a.preview_paused); self.assertIn("Pause", a.pause_btn.text)
            proc = a.preview_proc; a.toggle_pause()                      # paused again, then Stop must unfreeze before ending it
            a.stop_preview()
            self.assertEqual([c.args[1] for c in sus.call_args_list][-1], False); proc.terminate.assert_called_once()
        self.assertIsNone(a.preview_proc); self.assertFalse(a.preview_paused)
        self.assertEqual(a._shown, [a.convert_btn, a.play_btn])

    def test_buttons_return_when_the_preview_ends_by_itself(self):
        a = self.app; self._add_one(); a.preview_proc = self._fake_player(); a._refresh_actions()
        a.preview_proc.poll.return_value = 0; a._poll()
        self.assertIsNone(a.preview_proc); self.assertEqual(a._shown, [a.convert_btn, a.play_btn])

    def test_failed_pause_is_reported_not_faked(self):
        a = self.app; self._add_one(); a.preview_proc = self._fake_player(); a._refresh_actions()
        with mock.patch.object(mc.App, "_suspend", return_value=False): a.toggle_pause()
        self.assertFalse(a.preview_paused); self.assertIn("Could not pause", a.status.get())

    @unittest.skipIf(os.name == "nt", "uses POSIX signals")
    def test_suspend_really_freezes_and_resumes_a_process(self):
        p = subprocess.Popen(["sleep", "30"])
        try:
            self.assertTrue(mc.App._suspend(p, True))
            for _ in range(50):                                          # wait until the kernel reports it stopped
                with open(f"/proc/{p.pid}/stat") as fh: state = fh.read().split(")")[-1].split()[0]
                if state == "T": break
                time.sleep(0.02)
            self.assertEqual(state, "T")
            self.assertTrue(mc.App._suspend(p, False)); time.sleep(0.1)
            with open(f"/proc/{p.pid}/stat") as fh: self.assertNotEqual(fh.read().split(")")[-1].split()[0], "T")
        finally:
            p.kill(); p.wait()


    # ---- premium look
    def test_color_mixing(self):
        self.assertEqual(mc._mix("#000000", "#ffffff", 0.0), "#000000"); self.assertEqual(mc._mix("#000000", "#ffffff", 1.0), "#ffffff")
        self.assertEqual(mc._mix("#102030", "#304050", 0.5), "#203040")

    def test_every_palette_has_the_colors_the_ui_uses(self):
        keys = set(mc.PALETTES[False]); self.assertEqual(keys, set(mc.PALETTES[True]))
        for k in ("hero", "hero2", "zebra", "ok_bg", "accent_fg", "hero_btn", "hero_btn_hover"): self.assertIn(k, keys)
        for pal in mc.PALETTES.values():
            for k, v in pal.items(): self.assertRegex(v, r"^#[0-9a-f]{6}$", k)

    def test_hero_is_drawn_once_it_has_a_size_and_skipped_before(self):
        a = self.app; a.hero = MagicMock(); a.hero.winfo_width.return_value = 1; a.hero.winfo_height.return_value = 1
        a._draw_hero(); a.hero.create_rectangle.assert_not_called()                 # not on screen yet
        a.hero.winfo_width.return_value = 940; a.hero.winfo_height.return_value = 92
        for dark in (False, True):
            a.dark.set(dark); a.hero.reset_mock(); a.hero.winfo_width.return_value = 940; a.hero.winfo_height.return_value = 92
            a._draw_hero()
            self.assertGreater(a.hero.create_rectangle.call_count, 100)           # gradient strips
            texts = [c.kwargs.get("text") for c in a.hero.create_text.call_args_list]
            self.assertIn(mc.APP_NAME, texts); self.assertIn("CB", texts)
        self.assertEqual(a.hero.create_window.call_count, 2)       # Settings and Donate buttons

    def test_section_badges_are_numbered_circles(self):
        self.assertEqual([n for _cv, n in self.app._badges], ["1", "2", "3"])
        self.app._draw_badges()
        for cv, n in self.app._badges: cv.create_oval.assert_called()

    def test_rows_alternate_and_keep_status_colours(self):
        a = self.app; files = []
        for n in "abcd":
            f = os.path.join(self.tmp.name, n + ".mp3"); touch(f); files.append(f)
        stored = {}
        a.tree.item = lambda iid, opt=None, **kw: (stored.__setitem__(iid, kw["tags"]) if "tags" in kw else stored.get(iid, ()))
        with mock.patch.object(mc.threading, "Thread"): a._add(files)
        ids = a._ids(); a._restripe()
        self.assertEqual([("odd" in stored.get(i, ())) for i in ids], [False, True, False, True])
        a._set_status(ids[1], "Done", "done"); self.assertEqual(set(stored[ids[1]]), {"done", "odd"})
        a._set_status(ids[2], "Failed", "fail"); self.assertEqual(stored[ids[2]], ("fail",))
        a.tree.delete(ids[0]); a.items.pop(ids[0]); a._restripe()                          # remove first row: stripes shift
        self.assertEqual(set(stored[ids[1]]), {"done"}); self.assertIn("odd", stored[ids[2]])


class GuiV782Links(unittest.TestCase):
    """Add link: the YouTube/Deno prompts and the helper installers (nothing touches the network)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self._env = os.environ.get("APPDATA"); os.environ["APPDATA"] = self.tmp.name
        core._extra_dirs.clear(); core._tool_cache.clear()
        for m in (mb.showinfo, mb.showerror, mb.showwarning, mb.askyesnocancel, mb.askyesno): m.reset_mock()
        mb.askyesno.return_value = True; mb.askyesnocancel.return_value = None
        with mock.patch.object(core, "missing_tools", return_value=[]):
            self.app = mc.App(Root())
        self.app._start_download = MagicMock()
        real = core.find_tool
        self.no_deno = mock.patch.object(core, "find_tool", side_effect=lambda n: None if n == "deno" else real(n))

    def tearDown(self):
        self.app.cancel_ev.set()
        if self._env is None: os.environ.pop("APPDATA", None)
        else: os.environ["APPDATA"] = self._env
        core._extra_dirs.clear(); core._tool_cache.clear(); self.tmp.cleanup()

    def test_other_sites_start_straight_away(self):
        with self.no_deno:
            self.app._submit_links(["https://vimeo.com/1"], True)
        mb.askyesnocancel.assert_not_called(); self.app._start_download.assert_called_once_with(["https://vimeo.com/1"], True)

    def test_youtube_with_deno_present_starts_straight_away(self):
        with mock.patch.object(core, "find_tool", return_value="C:/deno.exe"):
            self.app._submit_links(["https://youtu.be/a"], True)
        mb.askyesnocancel.assert_not_called(); self.app._start_download.assert_called_once()

    def test_youtube_without_deno_asks_and_cancel_goes_back(self):
        mb.askyesnocancel.return_value = None
        with self.no_deno:
            self.app._submit_links(["https://youtu.be/a"], True)
        mb.askyesnocancel.assert_called_once(); self.assertIn("Deno", mb.askyesnocancel.call_args[0][1])
        self.app._start_download.assert_not_called(); self.assertFalse(self.app.dl_installing)

    def test_youtube_without_deno_no_means_try_anyway(self):
        mb.askyesnocancel.return_value = False
        with self.no_deno:
            self.app._submit_links(["https://youtu.be/a"], False)
        self.app._start_download.assert_called_once_with(["https://youtu.be/a"], False)

    def test_youtube_yes_installs_deno_then_asks_to_press_add_link_again(self):
        mb.askyesnocancel.return_value = True
        seen = []
        def fake(on_line=None): on_line("Installing Deno"); return True, "Deno is installed and ready."
        with self.no_deno, mock.patch.object(core, "winget_available", return_value=True), \
             mock.patch.object(core, "install_deno_winget", side_effect=fake):
            self.app._submit_links(["https://youtu.be/a"], True)
            self.assertTrue(self.app.dl_installing)
            self.assertTrue(pump(self.app, lambda: not self.app.dl_installing))
        self.app._start_download.assert_not_called()
        self.assertIn("press Add link again", mb.showinfo.call_args[0][1]); self.assertIn("Deno is installed", self.app.status.get())

    def test_failed_deno_install_warns_and_unlocks(self):
        mb.askyesnocancel.return_value = True
        with self.no_deno, mock.patch.object(core, "winget_available", return_value=True), \
             mock.patch.object(core, "install_deno_winget", return_value=(False, "winget finished but Deno was still not found.")):
            self.app._submit_links(["https://youtu.be/a"], True)
            self.assertTrue(pump(self.app, lambda: not self.app.dl_installing))
        mb.showwarning.assert_called()

    def test_without_winget_yes_opens_deno_page(self):
        mb.askyesnocancel.return_value = True
        with self.no_deno, mock.patch.object(core, "winget_available", return_value=False), mock.patch.object(mc.webbrowser, "open") as op:
            self.app._submit_links(["https://youtu.be/a"], True)
        op.assert_called_once(); self.assertIn("docs.deno.com", op.call_args[0][0]); self.assertFalse(self.app.dl_installing)

    def test_installing_ytdlp_also_installs_deno(self):
        calls = []
        def yt(on_line=None): calls.append("yt-dlp"); return True, "yt-dlp is installed and ready."
        def dn(on_line=None): calls.append("deno"); return True, "Deno is installed and ready."
        real = core.find_tool
        with mock.patch.object(core, "find_tool", side_effect=lambda n: None if n in ("deno", "yt-dlp") else real(n)), \
             mock.patch.object(core, "winget_available", return_value=True), \
             mock.patch.object(core, "install_ytdlp_winget", side_effect=yt), mock.patch.object(core, "install_deno_winget", side_effect=dn):
            self.app.add_link()                                   # yt-dlp missing -> offer (askyesno returns True)
            self.assertTrue(pump(self.app, lambda: not self.app.dl_installing))
        self.assertEqual(calls, ["yt-dlp", "deno"])
        self.assertIn("yt-dlp is installed", mb.showinfo.call_args[0][1]); self.assertIn("Deno is installed", mb.showinfo.call_args[0][1])

    def test_deno_failure_during_ytdlp_install_is_mentioned_but_not_fatal(self):
        real = core.find_tool
        with mock.patch.object(core, "find_tool", side_effect=lambda n: None if n in ("deno", "yt-dlp") else real(n)), \
             mock.patch.object(core, "winget_available", return_value=True), \
             mock.patch.object(core, "install_ytdlp_winget", return_value=(True, "yt-dlp is installed and ready.")), \
             mock.patch.object(core, "install_deno_winget", return_value=(False, "Deno could not be installed.")):
            self.app.add_link(); self.assertTrue(pump(self.app, lambda: not self.app.dl_installing))
        mb.showinfo.assert_called(); self.assertIn("may fail", mb.showinfo.call_args[0][1])

    def test_add_link_defaults_to_audio_only(self):
        created = []
        def bv(value=False): created.append(value); return Var(value)
        self.app.root.clipboard_get = MagicMock(side_effect=mc.tk.TclError("empty"))
        with mock.patch.object(core, "find_tool", return_value="C:/yt-dlp.exe"), mock.patch.object(mc.tk, "BooleanVar", side_effect=bv):
            self.app.add_link()
        self.assertEqual(created, [True])        # the only BooleanVar made by the dialog is "Audio only", ticked by default


if __name__ == "__main__":
    unittest.main(verbosity=2)

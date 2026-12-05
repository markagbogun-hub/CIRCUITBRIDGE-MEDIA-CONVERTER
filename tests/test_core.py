import os, re, subprocess, sys, tempfile, threading, time, unittest
from unittest import mock
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cb_core as c

def _touch(path, text="x"):
    with open(path, "w") as f:
        f.write(text)


FF = c.find_tool("ffmpeg"); PR = c.find_tool("ffprobe")
need_ff = unittest.skipUnless(FF and PR, "ffmpeg/ffprobe not installed")


class ToolDiscovery(unittest.TestCase):
    """find_tool must work when PATH is stale, with a user-chosen folder, or an app-local folder."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (list(c._extra_dirs), dict(c._tool_cache), c._registry_path_dirs, c._known_dirs, os.environ.get("PATH"))
        c._extra_dirs.clear(); c._tool_cache.clear()
        c._registry_path_dirs = lambda: []; c._known_dirs = lambda: []
        os.environ["PATH"] = ""                      # simulate the stale PATH of a program started before the install

    def tearDown(self):
        c._extra_dirs[:] = self.saved[0]; c._tool_cache.clear(); c._tool_cache.update(self.saved[1])
        c._registry_path_dirs, c._known_dirs = self.saved[2], self.saved[3]
        os.environ["PATH"] = self.saved[4]; self.tmp.cleanup()

    def fake_install(self, *names, sub="bin"):
        d = os.path.join(self.tmp.name, sub); os.makedirs(d, exist_ok=True)
        for n in names:
            p = os.path.join(d, c._exe(n)); _touch(p); os.chmod(p, 0o755)
        return d

    def test_nothing_found_reports_missing_and_does_not_cache_misses(self):
        orig_app = c._app_dirs; c._app_dirs = lambda: []
        try:
            self.assertIsNone(c.find_tool("ffplay"))
            self.assertEqual(c.missing_tools(), ["ffmpeg", "ffprobe", "ffplay"])
            d = self.fake_install("ffplay")                         # installed while the app is open
            c._known_dirs = lambda: [d]
            self.assertEqual(c.find_tool("ffplay"), os.path.join(d, c._exe("ffplay")))
            self.assertEqual(c.missing_tools(), ["ffmpeg", "ffprobe"])
        finally:
            c._app_dirs = orig_app

    def test_registry_path_finds_fresh_install(self):
        orig_app = c._app_dirs; c._app_dirs = lambda: []
        try:
            d = self.fake_install("ffmpeg", "ffprobe", "ffplay")
            c._registry_path_dirs = lambda: [d]
            self.assertEqual(c.missing_tools(), [])
        finally:
            c._app_dirs = orig_app

    def test_user_chosen_folder_wins_and_accepts_bin_subfolder(self):
        orig_app = c._app_dirs; c._app_dirs = lambda: []
        try:
            root = os.path.join(self.tmp.name, "ff"); os.makedirs(os.path.join(root, "bin"))
            for n in c.TOOL_NAMES:
                _touch(os.path.join(root, "bin", c._exe(n)))
            self.assertTrue(c.add_tool_dir(root))                    # user picked the parent folder
            self.assertEqual(os.path.dirname(c.find_tool("ffprobe")), os.path.join(root, "bin"))
            self.assertFalse(c.add_tool_dir(self.tmp.name))          # a folder without ffmpeg is refused
        finally:
            c._app_dirs = orig_app

    def test_stale_cache_entry_is_revalidated(self):
        d = self.fake_install("ffmpeg"); c._known_dirs = lambda: [d]
        orig_app = c._app_dirs; c._app_dirs = lambda: []
        try:
            first = c.find_tool("ffmpeg"); self.assertTrue(first)
            os.remove(first)                                         # uninstalled / moved
            self.assertIsNone(c.find_tool("ffmpeg"))
        finally:
            c._app_dirs = orig_app

    def test_winget_helper_without_winget_is_graceful(self):
        ok, msg = c.install_ffmpeg_winget()
        self.assertFalse(ok); self.assertTrue(msg)


@need_ff
class Conversion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.a = os.path.join(cls.tmp, "a.wav"); cls.b = os.path.join(cls.tmp, "b.wav")
        cls.gen(cls.a, 6); cls.gen(cls.b, 8, 48000, 660)

    @staticmethod
    def gen(p, secs, rate=44100, freq=440):
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={secs}:sample_rate={rate}", p], check=True)

    def dur(self, p):
        return float(subprocess.check_output([PR, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], text=True))

    def info(self, p, what):
        return subprocess.check_output([PR, "-v", "error", "-show_entries", what, "-of", "csv=p=0", p], text=True).split()

    def test_all_formats(self):
        for f in c.FORMATS:
            dst = os.path.join(self.tmp, "o." + f); c.convert_one(self.a, dst, c.Options(format=f), 6.0)
            self.assertAlmostEqual(self.dur(dst), 6, delta=0.4, msg=f)

    def test_trim_and_speed(self):
        dst = os.path.join(self.tmp, "ts.wav"); c.convert_one(self.a, dst, c.Options(format="wav", start="2", end="4", speed="2.0"), 6.0)
        self.assertAlmostEqual(self.dur(dst), 1.0, delta=0.1)

    def test_normalize_keeps_source_sample_rate(self):
        pr = c.probe(self.b); self.assertEqual(pr.sample_rate, 48000)
        for f in ("flac", "wav", "mp3", "m4a"):
            dst = os.path.join(self.tmp, "n." + f); c.convert_one(self.b, dst, c.Options(format=f, normalize=True), 8.0, pr=pr)
            self.assertEqual(int(self.info(dst, "stream=sample_rate")[0]), 48000, f)

    def test_cover_chosen_and_source_cover_kept(self):
        cov = os.path.join(self.tmp, "c.png"); subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=2000x2000", "-frames:v", "1", cov], check=True)
        for f in ("mp3", "m4a", "flac"):
            dst = os.path.join(self.tmp, "cv." + f); c.convert_one(self.a, dst, c.Options(format=f, cover=cov), 6.0)
            self.assertIn("video", self.info(dst, "stream=codec_type"), f)
        tagged = os.path.join(self.tmp, "tag.mp3"); c.convert_one(self.a, tagged, c.Options(format="mp3", cover=cov), 6.0)
        pr = c.probe(tagged)
        self.assertTrue(pr.has_audio and not pr.has_video)           # cover art is not "video"
        self.assertIsNotNone(pr.cover_index)
        for f in ("mp3", "m4a", "flac"):
            for kw in ({}, {"start": "1", "end": "3", "speed": "1.5"}):    # also when trimming
                dst = os.path.join(self.tmp, f"keep{len(kw)}." + f); c.convert_one(tagged, dst, c.Options(format=f, **kw), 6.0, pr=pr)
                self.assertIn("video", self.info(dst, "stream=codec_type"), (f, kw))
        dst = os.path.join(self.tmp, "keep.wav"); c.convert_one(tagged, dst, c.Options(format="wav"), 6.0, pr=pr)
        self.assertEqual(self.info(dst, "stream=codec_type"), ["audio"])
        mp4 = os.path.join(self.tmp, "v.mp4")                          # real video must never leak into audio output
        subprocess.run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=2", "-f", "lavfi", "-i", "color=c=blue:s=64x64:d=2", "-shortest", mp4], check=True)
        vp = c.probe(mp4); self.assertTrue(vp.has_video); self.assertIsNone(vp.cover_index)
        dst = os.path.join(self.tmp, "fromvideo.mp3"); c.convert_one(mp4, dst, c.Options(format="mp3"), 2.0, pr=vp)
        self.assertEqual(self.info(dst, "stream=codec_type"), ["audio"])

    def test_merge_plain_crossfade_and_cleanup(self):
        dst = os.path.join(self.tmp, "m.mp3"); c.merge_files([self.a, self.b], [6.0, 8.0], dst, c.Options(format="mp3"), self.tmp)
        self.assertAlmostEqual(self.dur(dst), 14, delta=0.5)
        dst = os.path.join(self.tmp, "mx.wav"); c.merge_files([self.a, self.b], [6.0, 8.0], dst, c.Options(format="wav"), self.tmp, crossfade=2.0, trims=[("1", "5"), None])
        self.assertAlmostEqual(self.dur(dst), 10, delta=0.4)
        with self.assertRaises(ValueError):
            c.merge_files([self.a, self.b], [6.0, 8.0], os.path.join(self.tmp, "bad.wav"), c.Options(format="wav"), self.tmp, crossfade=5.0)
        self.assertEqual([d for d in os.listdir(self.tmp) if d.startswith("_cb_merge_")], [])

    def test_cancel_removes_partial_output(self):
        big = os.path.join(self.tmp, "big.wav"); self.gen(big, 900)
        ev = threading.Event(); threading.Timer(0.6, ev.set).start(); t0 = time.time(); dst = os.path.join(self.tmp, "big.flac")
        with self.assertRaises(c.Cancelled):
            c.convert_one(big, dst, c.Options(format="flac", normalize=True), 900.0, None, ev)
        self.assertLess(time.time() - t0, 10); self.assertFalse(os.path.exists(dst))

    def test_queue_roundtrip_and_rejects_foreign_files(self):
        q = os.path.join(self.tmp, "q.cbqueue"); c.save_queue(q, [{"path": self.a, "start": "1", "end": "2"}], {"format": "mp3"})
        e, s = c.load_queue(q); self.assertEqual((e[0]["start"], s["format"]), ("1", "mp3"))
        bad = os.path.join(self.tmp, "bad.json"); _touch(bad, '{"x":1}')
        with self.assertRaises(ValueError): c.load_queue(bad)

    def test_awkward_filenames_convert_and_merge(self):
        w = os.path.join(self.tmp, "Ünï cødé 日本語 it's [1].wav"); self.gen(w, 2)
        dst = os.path.join(self.tmp, "out ünï.mp3"); c.convert_one(w, dst, c.Options(format="mp3"), 2.0)
        self.assertAlmostEqual(self.dur(dst), 2, delta=0.3)
        dst = os.path.join(self.tmp, "mw.mp3"); c.merge_files([w, self.a], [2.0, 6.0], dst, c.Options(format="mp3"), self.tmp)
        self.assertAlmostEqual(self.dur(dst), 8, delta=0.4)

    def test_fade_out_lands_at_end(self):
        dst = os.path.join(self.tmp, "f.wav"); c.convert_one(self.a, dst, c.Options(format="wav", fade_out="2"), 6.0)
        def mv(s, l):
            err = subprocess.run([FF, "-hide_banner", "-ss", str(s), "-t", str(l), "-i", dst, "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
            return float(re.findall(r"mean_volume: (-?[0-9.]+)", err)[-1])
        self.assertLess(mv(5.5, 0.5), mv(0.5, 0.5) - 10)

    def test_commands_never_depend_on_stdin(self):
        cmd = c.build_command("ffmpeg", "a.wav", "o.mp3", c.Options(), 6.0)
        self.assertIn("-nostdin", cmd)



class SimpleChoices(unittest.TestCase):
    """Plain-language list on the simple main screen."""
    def test_labels_unique_and_presets_exist(self):
        labels = [x[0] for x in c.SIMPLE_CHOICES]
        self.assertEqual(len(labels), len(set(labels)))
        for _l, preset, helptext in c.SIMPLE_CHOICES:
            self.assertIn(preset, c.PRESETS); self.assertTrue(helptext)

    def test_each_choice_matches_its_own_preset(self):
        for label, preset, _h in c.SIMPLE_CHOICES:
            v = c.PRESETS[preset]
            self.assertEqual(c.match_simple_choice(v["format"], v["bitrate"], v["sample_rate"], v["channels"], v["normalize"]), label)
            self.assertEqual(c.choice_preset(label), preset)

    def test_lossless_ignores_bitrate_but_lossy_does_not(self):
        self.assertEqual(c.match_simple_choice("flac", "64k", "Original", "Original", False), c.SIMPLE_CHOICES[5][0])
        self.assertIsNone(c.match_simple_choice("mp3", "128k", "Original", "Original", False))
        self.assertIsNone(c.match_simple_choice("mp3", "192k", "48000", "Original", False))
        self.assertIsNone(c.match_simple_choice("mp3", "192k", "Original", "Mono", False))

    def test_unknown_label_helpers(self):
        self.assertIsNone(c.choice_preset(c.CUSTOM_CHOICE)); self.assertEqual(c.choice_help(None), c.CUSTOM_HELP)



class EtaText(unittest.TestCase):
    def test_too_early_or_finished_gives_nothing(self):
        self.assertEqual(c.format_eta(1, 0.5), ""); self.assertEqual(c.format_eta(30, 0.01), ""); self.assertEqual(c.format_eta(30, 1.0), "")
        self.assertEqual(c.format_eta("x", None), "")

    def test_wording(self):
        self.assertEqual(c.format_eta(10, 0.5), "about 10 sec left")
        self.assertEqual(c.format_eta(10, 0.9), "almost done")
        self.assertEqual(c.format_eta(60, 0.25), "about 3 min left")
        self.assertEqual(c.format_eta(3600, 0.25), "about 3.0 h left")



class FriendlyErrors(unittest.TestCase):
    def test_known_problems_get_plain_words(self):
        for raw, word in (("No space left on device", "disk is full"), ("[Errno 13] Permission denied: 'x'", "save there"),
                          ("x.mp3: No such file or directory", "moved or deleted"), ("moov atom not found", "damaged"),
                          ("Output file does not contain any stream", "No sound"), ("Unknown encoder 'libopus'", "cannot make that file type"),
                          ("[WinError 6] The handle is invalid", "start the converter")):
            self.assertIn(word, c.friendly_error(raw), raw)

    def test_unknown_error_still_gives_a_helpful_line(self):
        for raw in ("weird", "", None):
            self.assertIn("Activity log", c.friendly_error(raw))



class InstallerUpgradeRules(unittest.TestCase):
    """The installer must keep upgrading earlier builds in place (static checks on the Inno script)."""
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(os.path.dirname(__file__), "..", "CircuitBridgeMediaConverter.iss"), encoding="utf-8") as f:
            cls.iss = f.read()

    def test_app_id_is_the_one_every_build_since_7_1_used(self):
        guid = "B7E1C2A4-5D3F-4C8E-9A61-2F0D8E4B7C13"
        self.assertIn("AppId={{" + guid + "}", self.iss)                          # {{ is Inno's escape for a literal {
        self.assertIn("Uninstall\\{" + guid + "}_is1", self.iss)                   # the code looks the installed copy up by the same id

    def test_running_app_is_closed_and_old_libraries_are_cleared(self):
        for needle in ("CloseApplications=yes", "UsePreviousAppDir=yes", 'Name: "{app}\\_internal"', "[InstallDelete]"):
            self.assertIn(needle, self.iss)

    def test_pre_7_1_builds_are_found_by_their_name_based_id_and_removed(self):
        self.assertIn('#define MyAppName "CircuitBridge Media Converter"', self.iss)
        self.assertIn("Uninstall\\CircuitBridge Media Converter_is1", self.iss)   # Inno's default id is AppName when no AppId is set
        self.assertIn("RemoveLegacyInstall", self.iss); self.assertIn("/VERYSILENT", self.iss)

    def test_downgrade_is_confirmed_and_version_comes_from_one_place(self):
        self.assertIn("ComparePackedVersion", self.iss); self.assertIn("IDNO", self.iss)
        self.assertEqual(self.iss.count("#define MyAppVersion"), 1)
        self.assertIn('#define MyAppVersion "' + c.VERSION + '"', self.iss)       # script default matches the program version


class LinkDownloadFakeScript(unittest.TestCase):
    """download_url with a fake yt-dlp (a small Python script), so no internet is needed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (list(c._extra_dirs), dict(c._tool_cache))
        c._extra_dirs.clear(); c._tool_cache.clear()
        fake = os.path.join(self.tmp.name, "yt-dlp.py")
        _touch(fake, "import sys,os\nargs=sys.argv\nif 'FAIL' in args[-1]:\n    sys.stderr.write('ERROR: Video unavailable'); sys.exit(1)\n"
                     "d=args[args.index('-P')+1]; p=os.path.join(d,'clip.mp4'); open(p,'w').write('x')\n"
                     "print('CBPROG  50.0%'); print('CBPROG 100.0%'); print('CBFILE '+p)\n")
        self.fake = fake
        self._orig = c.build_ytdlp_command
        c.find_tool_orig = c.find_tool
        c.find_tool = lambda n: (None if n == "ffmpeg" else (sys.executable if n == "yt-dlp" else c.find_tool_orig(n)))
        c.build_ytdlp_command = lambda yt, url, folder, ffmpeg=None, audio_only=False: [yt, self.fake] + self._orig("x", url, folder, ffmpeg, audio_only)[1:]

    def tearDown(self):
        c.find_tool = c.find_tool_orig; c.build_ytdlp_command = self._orig
        c._extra_dirs[:] = self.saved[0]; c._tool_cache.clear(); c._tool_cache.update(self.saved[1]); self.tmp.cleanup()

    def test_split_urls_and_is_url(self):
        self.assertEqual(c.split_urls("a https://x.com/1\nhttps://y.com/2 https://x.com/1 junk"), ["https://x.com/1", "https://y.com/2"])
        self.assertTrue(c.is_url(" https://youtu.be/abc ")); self.assertFalse(c.is_url("C:\\file.mp3"))

    def test_command_has_no_playlist_and_audio_flag(self):
        cmd = c.build_ytdlp_command("yt", "https://x.com/v", "out", "C:/ff/ffmpeg.exe", True)
        self.assertIn("--no-playlist", cmd); self.assertIn("bestaudio/best", cmd); self.assertEqual(cmd[-1], "https://x.com/v")

    def test_download_returns_path_and_reports_progress(self):
        seen = []
        path = c.download_url("https://x.com/ok", os.path.join(self.tmp.name, "dl"), seen.append)
        self.assertTrue(os.path.isfile(path)); self.assertEqual(seen, [0.5, 1.0])

    def test_failure_raises_with_message(self):
        with self.assertRaises(RuntimeError) as cm:
            c.download_url("https://x.com/FAIL", os.path.join(self.tmp.name, "dl"))
        self.assertIn("unavailable", str(cm.exception)); self.assertIn("unavailable", c.friendly_error(str(cm.exception)).lower())

    def test_cancel(self):
        ev = threading.Event(); ev.set()
        with self.assertRaises(c.Cancelled):
            c.download_url("https://x.com/ok", os.path.join(self.tmp.name, "dl"), None, ev)


class LinkDownload(unittest.TestCase):
    """Add link: yt-dlp is replaced by a tiny fake program so no network is needed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.saved = dict(c._tool_cache)
        self.fake = os.path.join(self.tmp.name, "yt-dlp")
        with open(self.fake, "w") as f:
            f.write("#!" + sys.executable + "\n" + (
                "import sys, os\n"
                "a = sys.argv[1:]\n"
                "if a[-1].endswith('/bad'):\n"
                "    sys.stderr.write('ERROR: Video unavailable'); sys.exit(1)\n"
                "folder = a[a.index('-P') + 1]\n"
                "p = os.path.join(folder, 'Song [abc].mp4'); open(p, 'w').write('x')\n"
                "print('CBPROG  50.0%'); print('CBPROG 100.0%'); print('CBFILE ' + p)\n"))
        os.chmod(self.fake, 0o755)
        c._tool_cache["yt-dlp"] = self.fake

    def tearDown(self):
        c._tool_cache.clear(); c._tool_cache.update(self.saved); self.tmp.cleanup()

    def test_links_are_found_in_pasted_text(self):
        urls = c.split_urls("https://youtu.be/abc\nhttps://vimeo.com/1 https://youtu.be/abc\nnot a link")
        self.assertEqual(urls, ["https://youtu.be/abc", "https://vimeo.com/1"])
        self.assertTrue(c.is_url(" https://x.com/v ")); self.assertFalse(c.is_url("C:\\a.mp3"))

    @unittest.skipIf(os.name == "nt", "fake script needs a POSIX shebang")
    def test_download_returns_file_and_reports_progress(self):
        seen = []
        path = c.download_url("https://youtu.be/abc", os.path.join(self.tmp.name, "dl"), seen.append)
        self.assertTrue(os.path.isfile(path)); self.assertEqual(seen, [0.5, 1.0])

    @unittest.skipIf(os.name == "nt", "fake script needs a POSIX shebang")
    def test_failure_gives_error_and_friendly_text(self):
        with self.assertRaises(RuntimeError) as cm:
            c.download_url("https://x.com/bad", self.tmp.name)
        self.assertIn("unavailable", c.friendly_error(str(cm.exception)).lower())

    def test_missing_tool_is_reported(self):
        c._tool_cache.clear(); real = c.find_tool; c.find_tool = lambda n: None
        try:
            with self.assertRaises(RuntimeError): c.download_url("https://x.com/v", self.tmp.name)
        finally: c.find_tool = real

    def test_command_has_no_playlist_and_audio_option(self):
        cmd = c.build_ytdlp_command("yt-dlp", "https://x.com/v", "out", None, True)
        self.assertIn("--no-playlist", cmd); self.assertIn("bestaudio/best", cmd); self.assertEqual(cmd[-1], "https://x.com/v")


def _read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


class YoutubeSupport(unittest.TestCase):
    """YouTube needs yt-dlp + a JavaScript runtime (Deno); these tests need no internet."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (list(c._extra_dirs), dict(c._tool_cache))
        c._extra_dirs.clear(); c._tool_cache.clear()

    def tearDown(self):
        c._extra_dirs[:] = self.saved[0]; c._tool_cache.clear(); c._tool_cache.update(self.saved[1]); self.tmp.cleanup()

    def test_needs_deno_only_for_real_youtube_hosts(self):
        for u in ("https://www.youtube.com/watch?v=x", "https://youtu.be/abc", "https://music.youtube.com/watch?v=1",
                  "http://m.youtube.com/x", "https://www.youtube-nocookie.com/embed/x", "HTTPS://YOUTUBE.COM/x"):
            self.assertTrue(c.needs_deno([u]), u)
        for u in ("https://vimeo.com/1", "https://notyoutube.com/x", "https://youtube.com.evil.example/x",
                  "https://example.com/?u=youtube.com", "", None):
            self.assertFalse(c.needs_deno([u]), u)
        self.assertFalse(c.needs_deno([])); self.assertTrue(c.needs_deno(["https://vimeo.com/1", "https://youtu.be/a"]))

    def test_command_passes_deno_only_when_known(self):
        with_deno = c.build_ytdlp_command("yt", "https://youtu.be/a", "out", None, True, deno="C:/d/deno.exe")
        i = with_deno.index("--js-runtimes"); self.assertEqual(with_deno[i + 1], "deno:C:/d/deno.exe")
        self.assertEqual(with_deno[-1], "https://youtu.be/a")                      # URL stays last
        self.assertNotIn("--js-runtimes", c.build_ytdlp_command("yt", "https://youtu.be/a", "out", None, True))

    @unittest.skipIf(os.name == "nt", "fake script needs a POSIX shebang")
    def test_download_uses_the_deno_it_found_and_works_without(self):
        log = os.path.join(self.tmp.name, "args.txt")
        fake = os.path.join(self.tmp.name, "yt-dlp")
        _touch(fake, "#!" + sys.executable + "\nimport sys, os\na = sys.argv[1:]\n"
                     f"open({log!r}, 'w').write(' '.join(a))\n"
                     "d = a[a.index('-P') + 1]; p = os.path.join(d, 'Song [abc].mp4'); open(p, 'w').write('x')\n"
                     "print('CBFILE ' + p)\n")
        os.chmod(fake, 0o755)
        deno = os.path.join(self.tmp.name, "deno"); _touch(deno); os.chmod(deno, 0o755)
        c._tool_cache["yt-dlp"] = fake
        c._tool_cache["deno"] = deno
        c.download_url("https://youtu.be/abc", os.path.join(self.tmp.name, "dl"))
        self.assertIn("--js-runtimes deno:" + deno, _read(log))
        c._tool_cache.pop("deno")
        with mock.patch.object(c.shutil, "which", return_value=None), mock.patch.object(c, "_known_dirs", lambda: []), \
             mock.patch.object(c, "_registry_path_dirs", lambda: []), mock.patch.object(c, "_app_dirs", lambda: []):
            c.download_url("https://youtu.be/abc", os.path.join(self.tmp.name, "dl2"))
        self.assertNotIn("--js-runtimes", _read(log))

    def test_deno_is_found_after_install_via_registry_path(self):
        d = os.path.join(self.tmp.name, "deno_bin"); os.makedirs(d); _touch(os.path.join(d, c._exe("deno")))
        os.chmod(os.path.join(d, c._exe("deno")), 0o755)
        with mock.patch.object(c.shutil, "which", return_value=None), mock.patch.object(c, "_app_dirs", lambda: []), \
             mock.patch.object(c, "_known_dirs", lambda: []), mock.patch.object(c, "_registry_path_dirs", lambda: [d]):
            self.assertEqual(c.find_tool("deno"), os.path.join(d, c._exe("deno")))

    def test_youtube_failures_get_an_actionable_message(self):
        for raw in ("ERROR: [youtube] abc: Sign in to confirm you\u2019re not a bot", "WARNING: n challenge solving failed: Some formats may be missing",
                    "ERROR: [youtube] abc: This video is not available", "HTTP Error 403: Forbidden",
                    "Ensure you have a supported JavaScript runtime", "Requested format is not available"):
            msg = c.friendly_error(raw)
            self.assertIn("Deno", msg, raw); self.assertIn("yt-dlp", msg, raw)
        # real, different problems keep their own wording (and the duplicate rules are gone)
        self.assertIn("private", c.friendly_error("ERROR: Private video. Sign in if you've been granted access"))
        self.assertIn("unavailable", c.friendly_error("ERROR: Video unavailable"))
        self.assertIn("not supported", c.friendly_error("ERROR: Unsupported URL: https://x.example/"))
        self.assertIn("internet", c.friendly_error("ERROR: Unable to download webpage: getaddrinfo failed"))
        needles = [n for needles, _ in c._FRIENDLY for n in needles]
        self.assertEqual(len(needles), len(set(needles)), "a rule is listed twice, so the later copy can never match")

    def test_winget_installers_report_success_by_finding_the_tool(self):
        class FakeProc:
            stdout = iter(["Found Deno", "Successfully installed"]); 
            def wait(self): return 0
        seen = []
        with mock.patch.object(c.subprocess, "Popen", return_value=FakeProc()) as popen, \
             mock.patch.object(c, "find_tool", return_value="C:/deno.exe"):
            ok, msg = c.install_deno_winget(seen.append)
        self.assertTrue(ok); self.assertIn("DenoLand.Deno", popen.call_args[0][0]); self.assertEqual(seen, ["Found Deno", "Successfully installed"])
        FakeProc.stdout = iter([])
        with mock.patch.object(c.subprocess, "Popen", return_value=FakeProc()), mock.patch.object(c, "find_tool", return_value=None):
            ok, msg = c.install_deno_winget(); self.assertFalse(ok); self.assertIn("docs.deno.com", msg)
            FakeProc.stdout = iter([]); ok, msg = c.install_ytdlp_winget(); self.assertFalse(ok); self.assertIn("yt-dlp", msg)
        with mock.patch.object(c.subprocess, "Popen", side_effect=OSError("no winget")):
            ok, msg = c.install_deno_winget(); self.assertFalse(ok); self.assertIn("winget", msg)


class VersionStamps(unittest.TestCase):
    """Every place that shows a version must agree (version_info.txt used to say 7.4.0.0)."""

    def read(self, name):
        with open(os.path.join(os.path.dirname(__file__), "..", name), encoding="utf-8") as f:
            return f.read()

    def test_all_stamps_match_version(self):
        v = c.VERSION; four = tuple(int(x) for x in v.split(".")) + (0,) * (4 - len(v.split(".")))
        info = self.read("version_info.txt")
        for key in ("filevers", "prodvers"):
            self.assertIn(f"{key}=({', '.join(str(x) for x in four)})", info, key)
        for key in ("FileVersion", "ProductVersion"):
            self.assertIn(f"'{key}', '{'.'.join(str(x) for x in four)}'", info, key)
        self.assertTrue(self.read("README.txt").startswith("CircuitBridge Media Converter v" + v))
        self.assertIn(f"Converter v{v}", self.read("media_converter.py").splitlines()[0])


class DonateLink(unittest.TestCase):
    def test_paypal_link_or_email(self):
        self.assertEqual(c.donate_url(""), "")
        self.assertEqual(c.donate_url("https://paypal.me/circuitbridge"), "https://paypal.me/circuitbridge")
        self.assertIn("business=me%40example.com", c.donate_url("me@example.com"))
        self.assertEqual(c.donate_url("not a link"), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
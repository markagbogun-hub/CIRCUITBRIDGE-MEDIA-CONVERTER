"""CircuitBridge Media Converter - core logic (no GUI imports, unit-testable)."""
import os, sys, json, glob, shutil, subprocess, threading, tempfile, re
from dataclasses import dataclass, field, replace
from typing import Optional

VERSION = "7.8.2"

# ---- PayPal donations: put your PayPal.me link (https://paypal.me/yourname) or your PayPal email address here.
DONATE_PAYPAL = "markagbogun@gmail.com"


def donate_url(value=None):
    """Web address for the Donate button, or "" when no PayPal link/email has been set."""
    v = (DONATE_PAYPAL if value is None else value).strip()
    if re.match(r"^https?://", v, re.I):
        return v
    if re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
        from urllib.parse import quote
        return "https://www.paypal.com/donate?business=" + quote(v) + "&no_recurring=0&currency_code=USD"
    return ""
FORMATS = ["mp3", "wav", "aac", "flac", "m4a", "ogg", "opus"]
LOSSY = {"mp3", "aac", "m4a", "ogg", "opus"}
COVER_FORMATS = {"mp3", "m4a", "flac"}
BITRATES = ["64k", "96k", "128k", "160k", "192k", "256k", "320k", "VBR V2", "VBR V0"]
SAMPLE_RATES = ["Original", "48000", "44100", "32000", "22050", "16000"]
CHANNELS = ["Original", "Stereo", "Mono"]
VIDEO_EXT = {".mp4", ".mkv", ".mov", ".avi", ".wmv", ".webm", ".flv", ".mpeg", ".mpg", ".3gp", ".m4v", ".ts", ".mts"}
AUDIO_EXT = {".mp3", ".wav", ".aac", ".flac", ".m4a", ".ogg", ".wma", ".opus", ".aiff", ".aif", ".amr"}
MEDIA_EXT = VIDEO_EXT | AUDIO_EXT
NO_WINDOW = 0x08000000 if os.name == "nt" else 0   # stops console flashes in the windowed EXE

PRESETS = {
    "Custom": {},
    "Music - High quality (MP3 320k)": dict(format="mp3", bitrate="320k", channels="Original", sample_rate="Original", normalize=False),
    "Music - Standard (MP3 192k)": dict(format="mp3", bitrate="192k", channels="Original", sample_rate="Original", normalize=False),
    "Music - Smart VBR (MP3 V2)": dict(format="mp3", bitrate="VBR V2", channels="Original", sample_rate="Original", normalize=False),
    "Podcast / Voice (MP3 96k mono, normalised)": dict(format="mp3", bitrate="96k", channels="Mono", sample_rate="44100", normalize=True),
    "Audiobook (M4A 64k mono)": dict(format="m4a", bitrate="64k", channels="Mono", sample_rate="44100", normalize=False),
    "Small & efficient (Opus 96k)": dict(format="opus", bitrate="96k", channels="Original", sample_rate="Original", normalize=False),
    "Lossless archive (FLAC)": dict(format="flac", bitrate="192k", channels="Original", sample_rate="Original", normalize=False),
    "Uncompressed (WAV 16-bit)": dict(format="wav", bitrate="192k", channels="Original", sample_rate="Original", normalize=False),
}

# Plain-language choices shown on the simple main screen: (label, preset name, one-line help)
SIMPLE_CHOICES = [
    ("MP3 \u2013 plays everywhere (recommended)", "Music - Standard (MP3 192k)",
     "Good sound, small files. Works on every phone, car stereo and computer."),
    ("MP3 \u2013 best quality", "Music - High quality (MP3 320k)",
     "The highest-quality MP3. Files are a little bigger."),
    ("Voice or podcast \u2013 small files", "Podcast / Voice (MP3 96k mono, normalised)",
     "Clear speech in very small files, with an even volume."),
    ("Audiobook", "Audiobook (M4A 64k mono)",
     "Tiny files made for long spoken recordings."),
    ("Smallest file (Opus)", "Small & efficient (Opus 96k)",
     "Very small files with good sound. Newer players only."),
    ("Perfect quality (FLAC) \u2013 big files", "Lossless archive (FLAC)",
     "No loss of quality at all. Best for keeping a master copy."),
    ("Uncompressed (WAV) \u2013 biggest files", "Uncompressed (WAV 16-bit)",
     "Raw audio for editing software. Very large files."),
]
CUSTOM_CHOICE = "Custom \u2013 set in Settings"
CUSTOM_HELP = "You are using your own options from Settings \u2192 Quality."


def match_simple_choice(format, bitrate, sample_rate, channels, normalize):
    """Return the SIMPLE_CHOICES label whose preset equals the current settings, else None."""
    cur = dict(format=format, bitrate=bitrate, sample_rate=sample_rate, channels=channels, normalize=bool(normalize))
    for label, preset, _help in SIMPLE_CHOICES:
        want = PRESETS[preset]
        keys = ["format", "sample_rate", "channels", "normalize"] + (["bitrate"] if want["format"] in LOSSY else [])
        if all(cur[k] == want[k] for k in keys):
            return label
    return None


def choice_preset(label):
    for lab, preset, _help in SIMPLE_CHOICES:
        if lab == label:
            return preset
    return None


def choice_help(label):
    for lab, _preset, h in SIMPLE_CHOICES:
        if lab == label:
            return h
    return CUSTOM_HELP


def _exe(name):
    return name + (".exe" if os.name == "nt" else "")


# ---------------------------------------------------------------- finding FFmpeg
_extra_dirs = []      # folders the user picked ("Locate FFmpeg...") - searched first
_tool_cache = {}
TOOL_NAMES = ("ffmpeg", "ffprobe", "ffplay")


def add_tool_dir(path):
    """Remember a folder that holds the FFmpeg programs (the folder itself or its 'bin' subfolder).
    Returns True if at least ffmpeg was found there."""
    for cand in (path, os.path.join(path or "", "bin")):
        if cand and os.path.isfile(os.path.join(cand, _exe("ffmpeg"))):
            if cand in _extra_dirs:
                _extra_dirs.remove(cand)
            _extra_dirs.insert(0, cand)
            _tool_cache.clear()
            return cand
    return None


def _app_dirs():
    """Folders beside the EXE/script (or inside the PyInstaller bundle) where an 'ffmpeg' folder may sit."""
    bases = []
    if getattr(sys, "frozen", False):
        bases.append(os.path.dirname(sys.executable))
        if getattr(sys, "_MEIPASS", None):
            bases.append(sys._MEIPASS)
    bases.append(os.path.dirname(os.path.abspath(sys.argv[0] or __file__)))
    bases.append(os.path.dirname(os.path.abspath(__file__)))
    dirs = []
    for b in bases:
        dirs += [os.path.join(b, "ffmpeg"), os.path.join(b, "ffmpeg", "bin"), b]
    return dirs


def _registry_path_dirs():
    """PATH as stored in the Windows registry. A program started before FFmpeg was installed still has
    the OLD PATH; reading the registry finds a fresh install without restarting anything."""
    if os.name != "nt":
        return []
    try:
        import winreg
    except ImportError:
        return []
    dirs = []
    for hive, sub in ((winreg.HKEY_CURRENT_USER, "Environment"),
                      (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
        try:
            with winreg.OpenKey(hive, sub) as k:
                val, _ = winreg.QueryValueEx(k, "Path")
            dirs += [os.path.expandvars(x.strip().strip('"')) for x in str(val).split(os.pathsep) if x.strip()]
        except OSError:
            pass
    return dirs


def _known_dirs():
    """Usual FFmpeg install locations (winget, Chocolatey, Scoop, manual unzip)."""
    env = os.environ.get
    local, prog, prog86, pdata, home = (env("LOCALAPPDATA", ""), env("ProgramFiles", ""),
                                        env("ProgramFiles(x86)", ""), env("ProgramData", ""), os.path.expanduser("~"))
    dirs = []
    if os.name == "nt":
        for pkgs in (os.path.join(local, "Microsoft", "WinGet", "Packages"), os.path.join(prog, "WinGet", "Packages")):
            dirs += sorted(glob.glob(os.path.join(pkgs, "*FFmpeg*", "*", "bin")), reverse=True)
            dirs += glob.glob(os.path.join(pkgs, "*FFmpeg*", "bin"))
            dirs += glob.glob(os.path.join(pkgs, "yt-dlp*")) + glob.glob(os.path.join(pkgs, "*Deno*"))
        dirs += [os.path.join(home, ".deno", "bin")]
        dirs += [os.path.join(local, "Microsoft", "WinGet", "Links"), r"C:\ffmpeg\bin", r"C:\ffmpeg",
                 os.path.join(prog, "ffmpeg", "bin"), os.path.join(prog, "FFmpeg", "bin"),
                 os.path.join(prog86, "ffmpeg", "bin"), os.path.join(pdata, "chocolatey", "bin"),
                 os.path.join(home, "scoop", "shims"), os.path.join(home, "scoop", "apps", "ffmpeg", "current", "bin")]
    else:
        dirs += ["/opt/homebrew/bin", "/usr/local/bin", "/usr/bin"]
    return [d for d in dirs if d]


def find_tool(name):
    """Look for ffmpeg / ffprobe / ffplay: user-chosen folder, an 'ffmpeg' folder beside the app, PATH,
    the registry PATH (fresh installs), then the usual install folders. A miss is never cached, so a
    program installed while the app is open is picked up on the next call."""
    cached = _tool_cache.get(name)
    if cached and os.path.isfile(cached):
        return cached
    exe = _exe(name)
    found = None
    for d in _extra_dirs + _app_dirs():
        c = os.path.join(d, exe)
        if os.path.isfile(c):
            found = c
            break
    if not found:
        found = shutil.which(name)
    if not found:
        for d in _registry_path_dirs() + _known_dirs():
            c = os.path.join(d, exe)
            if os.path.isfile(c):
                found = c
                break
    if found:
        _tool_cache[name] = found
    return found


def find_resource(name):
    """A bundled data file such as app.ico (beside the script/EXE or inside the PyInstaller bundle)."""
    for d in _app_dirs():
        c = os.path.join(d, name)
        if os.path.isfile(c):
            return c
    return None


def missing_tools(names=TOOL_NAMES):
    return [n for n in names if not find_tool(n)]


def winget_available():
    return os.name == "nt" and shutil.which("winget") is not None


def install_ffmpeg_winget(on_line=None):
    """Install the full FFmpeg build (ffmpeg + ffprobe + ffplay) with winget. Returns (ok, message).
    Success means the tools can now be found, whatever winget's exit code said (it also exits
    non-zero when FFmpeg is already installed)."""
    cmd = ["winget", "install", "-e", "--id", "Gyan.FFmpeg",
           "--accept-package-agreements", "--accept-source-agreements"]
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        for line in p.stdout:
            line = line.strip()
            if line and on_line:
                on_line(line)
        p.wait()
    except OSError as e:
        return False, f"Could not start winget: {e}"
    _tool_cache.clear()
    missing = missing_tools()
    if not missing:
        return True, "FFmpeg is installed and ready."
    return False, ("winget finished but these are still missing: " + ", ".join(missing) +
                   ". Use 'Locate FFmpeg folder' or install FFmpeg manually from ffmpeg.org/download.html.")


# ---------------------------------------------------------------- downloading from links (yt-dlp)
def is_url(text):
    return bool(re.match(r"^https?://\S+$", (text or "").strip(), re.I))


def split_urls(text):
    """Every http(s) link in pasted text (one per line, or separated by spaces), without duplicates."""
    seen, out = set(), []
    for u in re.findall(r"https?://[^\s<>\"']+", text or "", re.I):
        if u not in seen:
            seen.add(u); out.append(u)
    return out


def _winget_install(winget_id, tool, ready_msg, fail_msg, on_line=None):
    """Run 'winget install' for one package. Success = the tool can be found afterwards, whatever
    winget's exit code said (it also exits non-zero when the package is already installed)."""
    cmd = ["winget", "install", "-e", "--id", winget_id,
           "--accept-package-agreements", "--accept-source-agreements"]
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        for line in p.stdout:
            line = line.strip()
            if line and on_line:
                on_line(line)
        p.wait()
    except OSError as e:
        return False, f"Could not start winget: {e}"
    _tool_cache.clear()
    return (True, ready_msg) if find_tool(tool) else (False, fail_msg)


def install_ytdlp_winget(on_line=None):
    """Install yt-dlp with winget. Returns (ok, message); success means the tool can now be found."""
    return _winget_install("yt-dlp.yt-dlp", "yt-dlp", "yt-dlp is installed and ready.",
                           "winget finished but yt-dlp was still not found. Download yt-dlp.exe from "
                           "github.com/yt-dlp/yt-dlp/releases and put it next to this program.", on_line)


def install_deno_winget(on_line=None):
    """Install Deno (the JavaScript runtime YouTube downloads need) with winget."""
    return _winget_install("DenoLand.Deno", "deno", "Deno is installed and ready.",
                           "winget finished but Deno was still not found. Install it from "
                           "docs.deno.com/runtime/getting_started/installation/ and try again.", on_line)


def needs_deno(urls):
    """True when any link is a YouTube link. Since late 2025 YouTube downloads need a JavaScript runtime
    (Deno) next to yt-dlp; without it YouTube can answer 'video not available' for perfectly fine videos."""
    for u in urls or []:
        m = re.match(r"https?://([^/:?#]+)", (u or "").strip(), re.I)
        host = (m.group(1) if m else "").lower()
        if any(host == d or host.endswith("." + d) for d in ("youtube.com", "youtu.be", "youtube-nocookie.com")):
            return True
    return False


def build_ytdlp_command(ytdlp, url, folder, ffmpeg=None, audio_only=False, deno=None):
    cmd = [ytdlp, "--no-playlist", "--newline", "--no-colors", "--restrict-filenames", "--windows-filenames",
           "--progress-template", "download:CBPROG %(progress._percent_str)s",
           "--print", "after_move:CBFILE %(filepath)s",
           "-P", folder, "-o", "%(title).150B [%(id)s].%(ext)s"]
    if ffmpeg:
        cmd += ["--ffmpeg-location", os.path.dirname(ffmpeg)]
    if deno:    # explicit path: a Deno installed while the app was open is not on this process's PATH yet
        cmd += ["--js-runtimes", "deno:" + deno]
    if audio_only:
        cmd += ["-f", "bestaudio/best"]
    cmd.append(url)
    return cmd


def download_url(url, folder, on_progress=None, cancel_event=None, audio_only=False):
    """Download one link with yt-dlp into folder. Returns the saved file path.
    Raises Cancelled, or RuntimeError with the tail of yt-dlp's message."""
    yt = find_tool("yt-dlp")
    if not yt:
        raise RuntimeError("yt-dlp was not found. Install it from the Add link window.")
    os.makedirs(folder, exist_ok=True)
    deno = find_tool("deno")
    cmd = build_ytdlp_command(yt, url, folder, find_tool("ffmpeg"), audio_only, **({"deno": deno} if deno else {}))
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    err_lines, path = [], None
    t = threading.Thread(target=lambda: [err_lines.append(l) for l in p.stderr], daemon=True)
    t.start()
    try:
        for line in p.stdout:
            if cancel_event is not None and cancel_event.is_set():
                p.kill()
                raise Cancelled()
            line = line.strip()
            if line.startswith("CBPROG"):
                m = re.search(r"([\d.]+)%", line)
                if m and on_progress:
                    on_progress(max(0.0, min(float(m.group(1)) / 100.0, 1.0)))
            elif line.startswith("CBFILE "):
                path = line[7:].strip()
        p.wait()
    except Cancelled:
        p.wait()
        raise
    finally:
        t.join(timeout=2)
        for stream in (p.stdout, p.stderr):
            try: stream.close()
            except OSError: pass
    if p.returncode or not path or not os.path.isfile(path):
        tail = "".join(err_lines)[-700:].strip()
        raise RuntimeError(tail or f"yt-dlp exited with code {p.returncode}")
    return path


# ---------------------------------------------------------------- time helpers
def parse_time(s):
    s = (s or "").strip()
    if not s:
        return None
    parts = s.split(":")
    try:
        if len(parts) == 1: v = float(parts[0])
        elif len(parts) == 2: v = int(parts[0]) * 60 + float(parts[1])
        elif len(parts) == 3: v = int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
        else: raise ValueError
    except ValueError:
        raise ValueError(f"'{s}' is not a valid time. Use HH:MM:SS, MM:SS or seconds.")
    if v < 0:
        raise ValueError("Times cannot be negative.")
    return v


def fmt_time(sec):
    if sec is None:
        return "—"
    sec = max(0, float(sec))
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def fmt_time_ms(sec):
    """HH:MM:SS.s for the trim fields (parse_time reads it back)."""
    sec = max(0.0, float(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:04.1f}"


def x_to_time(x, width, duration):
    return max(0.0, min(x / float(width), 1.0)) * duration


def time_to_x(t, width, duration):
    return 0 if not duration else max(0.0, min(t / float(duration), 1.0)) * width


def drag_selection(mode, x, anchor_x, start, end, width, duration, min_len=0.05):
    """Waveform interaction. Returns (start, end) in seconds; end == duration means 'to the end'.
    mode: 'start' | 'end' (dragging a handle) or 'new' (dragging out a fresh region from anchor_x)."""
    t = x_to_time(x, width, duration)
    if mode == "start":
        return min(t, end - min_len), end
    if mode == "end":
        return start, max(t, start + min_len)
    a, b = sorted((x_to_time(anchor_x, width, duration), t))
    if b - a < min_len:                      # a plain click: move the start marker only
        return min(t, end - min_len), end
    return a, b


def format_eta(elapsed, fraction):
    """'about 2 min left' from seconds elapsed and fraction done (0-1); '' while it is too early to tell."""
    try:
        if fraction >= 1 or fraction < 0.03 or elapsed < 3:
            return ""
        left = elapsed * (1 - fraction) / fraction
    except Exception:
        return ""
    if left < 8: return "almost done"
    if left < 55: return f"about {int(round(left / 5.0) * 5)} sec left"
    mins = int(round(left / 60.0))
    if mins < 60: return f"about {max(mins, 1)} min left"
    return f"about {left / 3600.0:.1f} h left"


_FRIENDLY = [
    (("not a bot", "challenge solving failed", "javascript runtime", "js runtime", "signature solving failed",
      "this video is not available", "requested format is not available", "http error 403"),
     "YouTube is not letting this PC download that right now. Update yt-dlp (winget upgrade yt-dlp.yt-dlp), make sure "
     "Deno is installed (winget install DenoLand.Deno), then try again. If the video plays in your browser, this is the usual fix."),
    (("unsupported url", "unable to extract", "is not a valid url"), "That link is not supported, or the site changed. Try updating yt-dlp (winget upgrade yt-dlp.yt-dlp)."),
    (("private video", "sign in to confirm", "login required", "members-only", "age-restricted"), "That video is private, age-restricted or needs a login, so it cannot be downloaded."),
    (("video unavailable", "http error 404", "has been removed", "not available in your country", "geo restricted"), "That video is unavailable (removed, or blocked in your country)."),
    (("unable to download webpage", "unable to download", "getaddrinfo", "urlopen error", "name or service not known", "timed out"),
     "Could not reach the website \u2013 check your internet connection and try again."),
    (("no space left", "disk full", "not enough space"), "The disk is full \u2013 free up some space or choose another folder."),
    (("permission denied", "access is denied", "read-only file system"), "Windows would not let the app save there \u2013 choose another folder."),
    (("no such file", "cannot find the file", "could not find file", "does not exist"), "The file was moved or deleted."),
    (("moov atom not found", "invalid data found", "end of file", "error while decoding", "truncated"), "The file looks damaged or incomplete."),
    (("does not contain any stream", "no audio", "stream map", "matches no streams"), "No sound was found in this file."),
    (("unknown encoder", "encoder not found", "unrecognized option", "unable to find a suitable output format"),
     "This copy of FFmpeg cannot make that file type \u2013 pick another format or update FFmpeg."),
    (("drm", "protected", "encrypted"), "The file is copy-protected and cannot be converted."),
    (("handle is invalid", "winerror 6"), "Windows could not start the converter \u2013 try again or restart the app."),
]


def friendly_error(text):
    """Short plain-English reason for an FFmpeg/Python error text (never empty)."""
    low = str(text or "").lower()
    for needles, msg in _FRIENDLY:
        if any(n in low for n in needles):
            return msg
    return "Something went wrong \u2013 details are in Settings \u2192 Activity log."


def human_size(n):
    n = float(n)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024


# ---------------------------------------------------------------- options
@dataclass
class Options:
    format: str = "mp3"
    bitrate: str = "192k"
    sample_rate: str = "Original"
    channels: str = "Original"
    start: str = ""
    end: str = ""
    speed: str = "1.0"
    volume_db: str = "0"
    normalize: bool = False
    fade_in: str = "0"
    fade_out: str = "0"
    cover: str = ""
    keep_metadata: bool = True
    auto_title: bool = False
    meta: dict = field(default_factory=dict)   # title, artist, album, date, genre, track, comment


def _num(label, s, lo, hi):
    try:
        v = float((s or "0").strip() or 0)
    except ValueError:
        raise ValueError(f"{label} must be a number.")
    if not lo <= v <= hi:
        raise ValueError(f"{label} must be between {lo} and {hi}.")
    return v


def validate(o: Options):
    """Return None if OK, else a human-readable error string."""
    try:
        if o.format not in FORMATS: return "Unknown output format."
        st, en = parse_time(o.start), parse_time(o.end)
        if st is not None and en is not None and en <= st:
            return "End time must be later than start time."
        _num("Playback speed", o.speed, 0.25, 4.0)
        _num("Volume (dB)", o.volume_db, -40, 40)
        _num("Fade in", o.fade_in, 0, 600)
        _num("Fade out", o.fade_out, 0, 600)
        if o.cover and not os.path.isfile(o.cover): return "The chosen cover image no longer exists."
    except ValueError as e:
        return str(e)
    return None


def atempo_chain(speed):
    parts = []
    while speed > 2.0: parts.append("atempo=2.0"); speed /= 2.0
    while speed < 0.5: parts.append("atempo=0.5"); speed *= 2.0
    parts.append(f"atempo={speed:.6f}")
    return parts


def trimmed_duration(src_dur, start, end):
    """Length of the kept part of a source (None if unknown)."""
    if not src_dur:
        return None
    st = parse_time(start) or 0
    en = parse_time(end)
    en = min(en, src_dur) if en else src_dur
    return max(en - st, 0)


def effective_duration(src_dur, o: Options):
    """Output length in seconds after trim + speed (None if unknown)."""
    t = trimmed_duration(src_dur, o.start, o.end)
    return None if t is None else t / float(o.speed or 1)


def options_for(o: Options, trim=None):
    """Options for one file: a per-file (start, end) trim overrides the global Start/End."""
    return replace(o, start=trim[0], end=trim[1]) if trim else o


# ---------------------------------------------------------------- saved queues
def save_queue(path, entries, settings):
    """entries: [{'path':..., 'start':..., 'end':...}]; settings: plain dict of option values."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"app": "CircuitBridgeMediaConverter", "version": VERSION, "files": entries, "settings": settings}, f, indent=2)


def load_queue(path):
    with open(path, "r", encoding="utf-8") as f:
        j = json.load(f)
    if not isinstance(j, dict) or j.get("app") != "CircuitBridgeMediaConverter" or not isinstance(j.get("files"), list):
        raise ValueError("This is not a CircuitBridge queue file.")
    entries = []
    for e in j["files"]:
        if isinstance(e, dict) and isinstance(e.get("path"), str):
            entries.append({"path": e["path"], "start": str(e.get("start") or ""), "end": str(e.get("end") or "")})
    st = j.get("settings") if isinstance(j.get("settings"), dict) else {}
    return entries, st


def estimate_bytes(dur, o: Options):
    if not dur:
        return 0
    f = o.format
    ch = 1 if o.channels == "Mono" else 2
    sr = int(o.sample_rate) if o.sample_rate.isdigit() else 44100
    if f == "wav": return dur * sr * ch * 2
    if f == "flac": return dur * sr * ch * 2 * 0.6
    if o.bitrate.startswith("VBR"):
        kbps = 245 if o.bitrate.endswith("V0") else 190
    else:
        kbps = int(o.bitrate.rstrip("k") or 192)
    if f == "opus": kbps = min(kbps, 256)
    return dur * kbps * 1000 / 8


# ---------------------------------------------------------------- command building
def build_filters(o: Options, out_dur=None):
    f = []
    sp = float(o.speed or 1)
    if abs(sp - 1.0) > 1e-9: f += atempo_chain(sp)
    vol = float(o.volume_db or 0)
    if abs(vol) > 1e-9: f.append(f"volume={vol}dB")
    if o.normalize: f.append("loudnorm=I=-16:TP=-1.5:LRA=11")
    fi, fo = float(o.fade_in or 0), float(o.fade_out or 0)
    if fi > 0: f.append(f"afade=t=in:st=0:d={fi}")
    if fo > 0 and out_dur:
        f.append(f"afade=t=out:st={max(out_dur - fo, 0):.3f}:d={min(fo, out_dur):.3f}")
    return f


def build_command(ffmpeg, src, dst, o: Options, src_dur=None, pre_input=None, progress=True,
                  src_cover_idx=None, src_rate=None):
    err = validate(o)
    if err: raise ValueError(err)
    cmd = [ffmpeg, "-y", "-hide_banner", "-nostdin"]
    if progress: cmd += ["-progress", "pipe:1", "-nostats"]
    st, en = parse_time(o.start) or 0, parse_time(o.end)
    # trim is applied to the SOURCE timeline (input options), so it stays correct when speed != 1
    if st > 0: cmd += ["-ss", f"{st:.3f}"]
    if en is not None: cmd += ["-t", f"{en - st:.3f}"]
    cmd += (pre_input or []) + ["-i", src]
    fmt = o.format
    use_cover = bool(o.cover) and fmt in COVER_FORMATS
    # keep the source's own embedded cover when none was chosen. It is read from a second, un-seeked input:
    # with -ss the picture (stored at t=0) would otherwise be skipped and silently lost.
    keep_src_cover = (not use_cover) and src_cover_idx is not None and fmt in COVER_FORMATS and not pre_input
    if use_cover: cmd += ["-i", o.cover]
    elif keep_src_cover: cmd += ["-i", src]
    cmd += ["-map", "0:a:0"]
    if keep_src_cover:
        cmd += ["-map", f"1:{src_cover_idx}", "-c:v", "mjpeg", "-vf", "scale='min(1000,iw)':-2",
                "-disposition:v", "attached_pic"]
    elif use_cover:
        cmd += ["-map", "1:v:0", "-c:v", "mjpeg", "-vf", "scale='min(1000,iw)':-2",
                "-disposition:v", "attached_pic",
                "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)"]
    else:
        cmd += ["-vn"]
    out_dur = effective_duration(src_dur, o)
    flt = build_filters(o, out_dur)
    if flt: cmd += ["-filter:a", ",".join(flt)]
    sr = o.sample_rate
    if o.normalize and not sr.isdigit(): sr = str(src_rate or 44100)   # loudnorm upsamples to 192 kHz otherwise
    if fmt == "opus" and sr not in ("48000", "24000", "16000", "12000", "8000"): sr = "Original"
    if sr.isdigit(): cmd += ["-ar", sr]
    if o.channels == "Mono": cmd += ["-ac", "1"]
    elif o.channels == "Stereo": cmd += ["-ac", "2"]
    br = o.bitrate if not o.bitrate.startswith("VBR") else "192k"
    if fmt == "mp3":
        cmd += ["-c:a", "libmp3lame"]
        if o.bitrate.startswith("VBR"): cmd += ["-q:a", o.bitrate[-1]]
        else: cmd += ["-b:a", br]
        cmd += ["-id3v2_version", "3", "-write_id3v1", "1"]
    elif fmt == "aac": cmd += ["-c:a", "aac", "-b:a", br]
    elif fmt == "m4a": cmd += ["-c:a", "aac", "-b:a", br, "-movflags", "+faststart"]
    elif fmt == "ogg": cmd += ["-c:a", "libvorbis", "-b:a", br]
    elif fmt == "opus": cmd += ["-c:a", "libopus", "-b:a", br, "-vbr", "on"]
    elif fmt == "flac": cmd += ["-c:a", "flac"]
    elif fmt == "wav": cmd += ["-c:a", "pcm_s16le"]
    if not o.keep_metadata: cmd += ["-map_metadata", "-1"]
    meta = dict(o.meta)
    if o.auto_title and not (meta.get("title") or "").strip():
        meta["title"] = os.path.splitext(os.path.basename(src))[0]
    for k in ("title", "artist", "album", "date", "genre", "track", "comment"):
        v = (meta.get(k) or "").strip()
        if v: cmd += ["-metadata", f"{k}={v}"]
    cmd.append(dst)
    return cmd


def unique_path(folder, stem, ext, reserved=None):
    """Next free file name. `reserved` (a set) also blocks names claimed by jobs that have not started yet."""
    def taken(p):
        return os.path.exists(p) or (reserved is not None and p.lower() in reserved)
    dst = os.path.join(folder, f"{stem}.{ext}")
    n = 1
    while taken(dst):
        dst = os.path.join(folder, f"{stem}_{n}.{ext}")
        n += 1
    if reserved is not None:
        reserved.add(dst.lower())
    return dst


# ---------------------------------------------------------------- probing
@dataclass
class Probe:
    duration: Optional[float] = None
    has_audio: bool = True
    has_video: bool = False          # a REAL video stream (embedded cover art does not count)
    size: int = 0
    sample_rate: Optional[int] = None
    cover_index: Optional[int] = None   # stream index of embedded cover art, if any


def probe(path):
    tool = find_tool("ffprobe")
    size = os.path.getsize(path) if os.path.isfile(path) else 0
    if not tool:
        return Probe(size=size)
    try:
        out = subprocess.check_output(
            [tool, "-v", "error", "-show_entries",
             "format=duration:stream=index,codec_type,sample_rate:stream_disposition=attached_pic",
             "-of", "json", path],
            stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace",
            timeout=30, creationflags=NO_WINDOW)
        j = json.loads(out)
        streams = j.get("streams", [])
        pic = lambda st: (st.get("disposition") or {}).get("attached_pic") == 1   # noqa: E731
        audio = [st for st in streams if st.get("codec_type") == "audio"]
        vids = [st for st in streams if st.get("codec_type") == "video"]
        try:
            dur = float(j.get("format", {}).get("duration"))
        except (TypeError, ValueError):
            dur = None
        rate = str(audio[0].get("sample_rate", "")) if audio else ""
        return Probe(dur, bool(audio), any(not pic(v) for v in vids), size,
                     int(rate) if rate.isdigit() else None,
                     next((v.get("index") for v in vids if pic(v)), None))
    except Exception:
        return Probe(size=size)


# ---------------------------------------------------------------- running ffmpeg
class Cancelled(Exception):
    pass


def run_ffmpeg(cmd, total_sec, on_progress=None, cancel_event: threading.Event = None):
    """Run ffmpeg, reporting 0..1 progress. Kills the process on cancel. Raises RuntimeError with the stderr tail."""
    # stdin=DEVNULL matters: a windowed EXE has no valid stdin and Popen fails with WinError 6 without it
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
    err_lines = []
    t = threading.Thread(target=lambda: [err_lines.append(l) for l in p.stderr], daemon=True)
    t.start()
    try:
        for line in p.stdout:
            if cancel_event is not None and cancel_event.is_set():
                p.kill()
                raise Cancelled()
            line = line.strip()
            if line.startswith(("out_time_us=", "out_time_ms=")) and total_sec and on_progress:
                try:
                    us = int(line.split("=", 1)[1])
                    on_progress(max(0.0, min(us / 1e6 / total_sec, 1.0)))
                except ValueError:
                    pass
        p.wait()
    except Cancelled:
        p.wait()
        raise
    finally:
        t.join(timeout=2)
        for stream in (p.stdout, p.stderr):      # v7 left these open: handles piled up over long batches
            try: stream.close()
            except OSError: pass
    if cancel_event is not None and cancel_event.is_set():
        raise Cancelled()
    if p.returncode:
        tail = "".join(err_lines)[-700:].strip()
        raise RuntimeError(tail or f"ffmpeg exited with code {p.returncode}")


def safe_remove(path):
    try:
        if path and os.path.exists(path): os.remove(path)
    except OSError:
        pass


def convert_one(src, dst, o: Options, src_dur, on_progress=None, cancel_event=None, pr=None):
    ff = find_tool("ffmpeg")
    if not ff:
        raise RuntimeError("FFmpeg was not found. Install it or use 'Locate FFmpeg folder'.")
    cmd = build_command(ff, src, dst, o, src_dur, src_cover_idx=getattr(pr, "cover_index", None),
                        src_rate=getattr(pr, "sample_rate", None))
    try:
        run_ffmpeg(cmd, effective_duration(src_dur, o), on_progress, cancel_event)
    except BaseException:
        safe_remove(dst)
        raise


def merge_files(files, durations, dst, o: Options, tmp_parent, on_progress=None, cancel_event=None,
                crossfade=0.0, trims=None):
    """Normalise every input to WAV (applying per-file trims), join them (optionally with a crossfade),
    then encode once. Global trim/speed/effects/cover/tags apply to the merged result."""
    ff = find_tool("ffmpeg")
    if not ff:
        raise RuntimeError("FFmpeg was not found. Install it or use 'Locate FFmpeg folder'.")
    crossfade = float(crossfade or 0)
    if not 0 <= crossfade <= 30:
        raise ValueError("Crossfade must be between 0 and 30 seconds.")
    n = len(files)
    trims = trims or [None] * n
    part_durs = [trimmed_duration(durations[i], *(trims[i] or ("", ""))) or durations[i] or 0 for i in range(n)]
    if crossfade > 0 and min(part_durs) and min(part_durs) < 2 * crossfade:
        raise ValueError("Crossfade is longer than half of the shortest clip. Use a smaller value.")
    prog = on_progress or (lambda f: None)
    w_parts, w_join = 0.4, (0.15 if crossfade > 0 else 0.1)
    tmp = tempfile.mkdtemp(prefix="_cb_merge_", dir=tmp_parent)
    try:
        parts = []
        for i, src in enumerate(files):
            if cancel_event is not None and cancel_event.is_set(): raise Cancelled()
            p = os.path.join(tmp, f"part_{i:04d}.wav")
            cmd = [ff, "-y", "-hide_banner", "-nostdin", "-progress", "pipe:1", "-nostats"]
            st, en = parse_time((trims[i] or ("", ""))[0]) or 0, parse_time((trims[i] or ("", ""))[1])
            if st > 0: cmd += ["-ss", f"{st:.3f}"]
            if en is not None: cmd += ["-t", f"{en - st:.3f}"]
            cmd += ["-i", src, "-map", "0:a:0", "-vn", "-ac", "2", "-ar", "44100", "-c:a", "pcm_s16le", p]
            run_ffmpeg(cmd, part_durs[i] or None, (lambda f, i=i: prog((i + f) / n * w_parts)), cancel_event)
            parts.append(p)
        base = w_parts
        if crossfade > 0:
            joined = os.path.join(tmp, "joined.wav")
            cmd = [ff, "-y", "-hide_banner", "-nostdin", "-progress", "pipe:1", "-nostats"]
            for p in parts: cmd += ["-i", p]
            filt, prev = [], "[0:a]"
            for k in range(1, n):
                out = "[out]" if k == n - 1 else f"[x{k}]"
                filt.append(f"{prev}[{k}:a]acrossfade=d={crossfade}:c1=tri:c2=tri{out}")
                prev = out
            cmd += ["-filter_complex", ";".join(filt), "-map", "[out]", "-c:a", "pcm_s16le", joined]
            total = sum(part_durs) - (n - 1) * crossfade
            run_ffmpeg(cmd, total or None, (lambda f: prog(base + f * w_join)), cancel_event)
            src_for_encode, pre = joined, None
        else:
            lst = os.path.join(tmp, "concat.txt")
            with open(lst, "w", encoding="utf-8") as fh:
                for p in parts:
                    fh.write("file '" + p.replace("\\", "/").replace("'", "'\\''") + "'\n")
            total = sum(part_durs) or None
            src_for_encode, pre = lst, ["-f", "concat", "-safe", "0"]
        base += w_join if crossfade > 0 else 0.0
        cmd = build_command(ff, src_for_encode, dst, o, total or None, pre_input=pre, src_rate=44100)
        try:
            run_ffmpeg(cmd, effective_duration(total or None, o), (lambda f: prog(base + f * (1 - base))), cancel_event)
        except BaseException:
            safe_remove(dst)
            raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def make_waveform(src, out_png, color="1686d9", size="1000x140"):
    ff = find_tool("ffmpeg")
    if not ff:
        raise RuntimeError("FFmpeg was not found. Install it or use 'Locate FFmpeg folder'.")
    cmd = [ff, "-y", "-hide_banner", "-nostdin", "-i", src, "-filter_complex",
           f"[0:a:0]aformat=channel_layouts=mono,showwavespic=s={size}:colors=0x{color}[w]",
           "-map", "[w]", "-frames:v", "1", out_png]
    r = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                       encoding="utf-8", errors="replace", timeout=300, creationflags=NO_WINDOW)
    if r.returncode:
        raise RuntimeError((r.stderr or "")[-500:].strip() or "Waveform generation failed.")

"""Stream Deck sunucusu. Windows, macOS, Linux (X11 ve Wayland)."""
import json, os, secrets, shlex, shutil, socket, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

KOK = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
AYAR = Path.home() / ".pnrdeck.json"
TEST = os.environ.get("DECK_TEST") == "1"
LINUX, MAC, WIN = sys.platform.startswith("linux"), sys.platform == "darwin", os.name == "nt"
kilit = threading.RLock()
basili = {}

# ---------- klavye ----------
if TEST:
    def tus(ad, asagi): print("tus", ad, asagi)
    def yazi(m): print("yaz", m)
elif LINUX:
    from evdev import UInput, ecodes as e
    OZEL = {"ctrl":"LEFTCTRL","shift":"LEFTSHIFT","alt":"LEFTALT","altgr":"RIGHTALT","win":"LEFTMETA","cmd":"LEFTMETA",
            "mod":"LEFTCTRL","enter":"ENTER","esc":"ESC","space":"SPACE","tab":"TAB","backspace":"BACKSPACE","delete":"DELETE",
            "up":"UP","down":"DOWN","left":"LEFT","right":"RIGHT","home":"HOME","end":"END","pageup":"PAGEUP","pagedown":"PAGEDOWN",
            "-":"MINUS","=":"EQUAL",",":"COMMA",".":"DOT","/":"SLASH","printscreen":"SYSRQ",
            "oynat":"PLAYPAUSE","sonraki":"NEXTSONG","onceki":"PREVIOUSSONG","sesac":"VOLUMEUP","seskis":"VOLUMEDOWN","sessiz":"MUTE"}
    def kod(ad):
        k = getattr(e, "KEY_" + OZEL.get(ad, ad.upper()), None)
        if k is None: raise ValueError("Bilinmeyen tuş: " + ad)
        return k
    try:
        ui = UInput({e.EV_KEY: list(range(1, 249))}, name="pnr-deck")
    except Exception as h:
        sys.exit(f"/dev/uinput açılamadı ({h}). OKUBENI.txt içindeki Linux adımını uygula.")
    def tus(ad, asagi):
        ui.write(e.EV_KEY, kod(ad), int(asagi)); ui.syn()
    def yazi(m):
        # Klavye düzeninden bağımsız olsun diye pano + Ctrl+V
        arac = ["wl-copy"] if os.environ.get("WAYLAND_DISPLAY") else ["xclip","-selection","clipboard"]
        if not shutil.which(arac[0]): raise ValueError(f"'{arac[0]}' kurulu değil")
        subprocess.run(arac, input=m.encode(), check=True, timeout=3); time.sleep(.08); kombi("ctrl+v")
else:
    from pynput.keyboard import Controller, Key, KeyCode
    klavye = Controller()
    OZEL = {"win":Key.cmd,"cmd":Key.cmd,"mod":Key.cmd if MAC else Key.ctrl,"altgr":Key.alt_gr,
            "pageup":Key.page_up,"pagedown":Key.page_down,"printscreen":getattr(Key,"print_screen",None),
            "oynat":Key.media_play_pause,"sonraki":Key.media_next,"onceki":Key.media_previous,
            "sesac":Key.media_volume_up,"seskis":Key.media_volume_down,"sessiz":Key.media_volume_mute}
    def kod(ad):
        k = OZEL.get(ad) or getattr(Key, ad, None) or (KeyCode.from_char(ad) if len(ad)==1 else None)
        if k is None: raise ValueError("Bilinmeyen tuş: " + ad)
        return k
    def tus(ad, asagi): (klavye.press if asagi else klavye.release)(kod(ad))
    def yazi(m): klavye.type(m)

oyun_tusu = tus
if WIN and not TEST:
    import ctypes
    u32 = ctypes.windll.user32
    def oyun_tusu(ad, asagi):  # oyunlar tarama kodu bekler
        k = kod(ad)
        vk = k.value.vk if isinstance(k, Key) else u32.VkKeyScanW(ord(ad)) & 255
        ek = 1 if vk in (33,34,35,36,37,38,39,40,45,46,91,165) else 0
        u32.keybd_event(vk, u32.MapVirtualKeyW(vk, 0), 8 | ek | (0 if asagi else 2), 0)

def parcala(k): return [p for p in k.lower().replace(" ", "").split("+") if p]
def kombi(k):
    basilan = []
    try:
        for p in parcala(k): tus(p, True); basilan.append(p)
        time.sleep(.05)
    finally:
        for p in reversed(basilan): tus(p, False)

def birak(kimlik):
    with kilit:
        for p in reversed(basili.pop(kimlik, ([], 0))[0]): oyun_tusu(p, False)

def bekci():  # bağlantı koparsa tuş basılı kalmasın
    while True:
        time.sleep(.3)
        for k, (_, t) in list(basili.items()):
            if time.time() - t > 1.5: birak(k)

# ---------- eylemler ----------
def ac(h):
    if TEST: print("ac", h); return
    if "://" in h: webbrowser.open(h)
    elif WIN: os.startfile(h.strip('"'))
    elif MAC: subprocess.Popen(["open", "-a", h])
    else: subprocess.Popen(shlex.split(h), start_new_session=True)

def obs_bilgi():
    ev = Path.home()
    for kok in (Path(os.environ.get("APPDATA", ev)), ev/"Library/Application Support", ev/".config", ev/".var/app/com.obsproject.Studio/config"):
        f = kok/"obs-studio/plugin_config/obs-websocket/config.json"
        if f.exists():
            c = json.loads(f.read_text("utf-8-sig"))
            return c.get("server_port", 4455), c.get("server_password", "") if c.get("auth_required", True) else ""
    return 4455, ""

def obs(h, a):
    import obsws_python as o
    komut, _, deger = h.partition(" ")
    port, sifre = obs_bilgi()
    try: c = o.ReqClient(host="localhost", port=port, password=sifre, timeout=3)
    except Exception: raise ValueError("OBS açık değil ya da WebSocket sunucusu kapalı")
    try:
        if komut == "sahne": c.set_current_program_scene(deger)
        elif komut == "mikrofon": c.toggle_input_mute(deger)
        elif komut == "yayin": c.toggle_stream()
        elif komut == "kayit": c.toggle_record()
        elif komut == "kamera": c.toggle_virtual_cam()
        elif komut == "tekrar": c.save_replay_buffer()
        else: raise ValueError("Bilinmeyen OBS komutu: " + komut)
    finally: c.disconnect()

def calistir(metin, a):
    satirlar = [s.strip() for s in metin.splitlines() if s.strip()]
    for s in satirlar[:50]:
        tur, _, h = s.partition(" ")
        if tur == "tus": kombi(h)
        elif tur == "medya": kombi(h)
        elif tur == "yaz": yazi(h)
        elif tur == "ac": ac(h)
        elif tur == "obs": obs(h, a)
        elif tur == "ses": ses(h)
        elif tur == "bekle": time.sleep(min(int(h), 5000) / 1000)
        else: raise ValueError("Bilinmeyen satır: " + s)

# ---------- ayar ----------
def B(ad, eylem, renk="#3d5a73", ikon=""): return {"ad":ad,"eylem":eylem,"renk":renk,"ikon":ikon}
def varsayilan():
    return {"kod": f"{secrets.randbelow(10**6):06d}", "duzen":{"sutun":3,"satir":5,"sayfalar":[
      {"ad":"Yayın","tuslar":[B("Yayın","obs yayin","#8c3b3b","kayit"),B("Kayıt","obs kayit","#8c3b3b","kayit"),B("Tekrarı sakla","obs tekrar"),
        B("Oyun sahnesi","obs sahne Oyun","#4f6b4a","ekran"),B("Sohbet sahnesi","obs sahne Sohbet","#4f6b4a","ekran"),B("Sanal kamera","obs kamera"),
        B("Mikrofon","obs mikrofon Mic/Aux","#8a6a32","mik")]},
      {"ad":"Kısayol","tuslar":[B("Kopyala","tus mod+c"),B("Yapıştır","tus mod+v"),B("Geri al","tus mod+z"),B("Kaydet","tus mod+s"),
        B("YouTube","ac https://youtube.com","#8c3b3b","web"),B("Selam yaz","yaz Herkese selam!")]},
      {"ad":"Medya","tuslar":[B("Önceki","medya onceki"),B("Oynat","medya oynat","#4f6b4a","oynat"),B("Sonraki","medya sonraki"),
        B("Ses -","medya seskis","#3d5a73","ses"),B("Sessiz","medya sessiz","#8a6a32","ses"),B("Ses +","medya sesac","#3d5a73","ses")]},
      {"ad":"Oyun","tuslar":[B("R","tut r"),B("W","tut w"),B("E","tut e"),B("A","tut a"),B("S","tut s"),B("D","tut d"),
        B("Shift","tut shift"),B("Boşluk","tut space"),B("Ctrl","tut ctrl")]}]}}

def kaydet(a):
    g = AYAR.with_suffix(".tmp"); g.write_text(json.dumps(a, ensure_ascii=False, indent=1), "utf-8"); g.replace(AYAR)
ayar = json.loads(AYAR.read_text("utf-8")) if AYAR.exists() else varsayilan()
kaydet(ayar)
hata = {}

YEDEK = Path.home() / "PnrDeck-yedekler"
calan = []
def ses(h):
    if h == "dur":
        if WIN: import winsound; winsound.PlaySound(None, 0)
        while calan: calan.pop().kill()
        return
    h = h.strip().strip('"')
    if not Path(h).is_file(): raise ValueError("Ses dosyası bulunamadı: " + h)
    if WIN:
        import winsound; winsound.PlaySound(h, winsound.SND_FILENAME | winsound.SND_ASYNC)
    else: calan.append(subprocess.Popen(["afplay" if MAC else "paplay", h]))

def cikti(*k):
    try: return subprocess.run(k, capture_output=True, text=True, timeout=1.5, creationflags=0x08000000 if WIN else 0).stdout.strip()
    except (OSError, subprocess.SubprocessError): return ""

def ondeki():
    import psutil
    try:
        if WIN:
            import ctypes
            u = ctypes.windll.user32; pid = ctypes.c_ulong()
            u.GetWindowThreadProcessId(u.GetForegroundWindow(), ctypes.byref(pid)); pid = pid.value
        elif MAC: return cikti("osascript", "-e", 'tell application "System Events" to name of first process whose frontmost is true')
        else: pid = int(cikti("xdotool", "getactivewindow", "getwindowpid") or 0)
        return psutil.Process(pid).name() if pid else ""
    except Exception: return ""

def durum():
    import psutil
    g = cikti("nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits").split("\n")[0]
    if not g and LINUX:
        for f in Path("/sys/class/drm").glob("card*/device/gpu_busy_percent"): g = f.read_text().strip(); break
    return {"cpu": round(psutil.cpu_percent()), "ram": round(psutil.virtual_memory().percent),
            "gpu": int(g) if g.isdigit() else None, "uygulama": ondeki()}

def yedekle():
    YEDEK.mkdir(exist_ok=True)
    ad = time.strftime("%Y-%m-%d_%H-%M-%S") + ".json"
    (YEDEK/ad).write_text(json.dumps(ayar["duzen"], ensure_ascii=False), "utf-8")

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def yanit(self, kodu, veri, tur="application/json"):
        g = veri if isinstance(veri, bytes) else json.dumps(veri, ensure_ascii=False).encode()
        self.send_response(kodu); self.send_header("Content-Type", tur+"; charset=utf-8")
        self.send_header("Content-Length", str(len(g))); self.send_header("Cache-Control","no-store"); self.end_headers(); self.wfile.write(g)
    def izin(self):
        ip = self.client_address[0]; n, t = hata.get(ip, (0, 0))
        if n >= 5 and time.time()-t < 60: self.yanit(429, {"hata":"Çok fazla deneme, 1 dakika bekle"}); return False
        if secrets.compare_digest(self.headers.get("X-Kod","").encode(), ayar["kod"].encode()): hata.pop(ip, None); return True
        hata[ip] = (n+1, time.time()); self.yanit(401, {"hata":"Kod yanlış"}); return False
    def do_GET(self):
        if self.path == "/": self.yanit(200, (KOK/"panel.html").read_bytes(), "text/html")
        elif self.path == "/duzen":
            if self.izin(): self.yanit(200, ayar["duzen"])
        elif self.path == "/durum":
            if self.izin(): self.yanit(200, durum())
        elif self.path == "/yedek":
            if self.izin(): self.yanit(200, sorted((f.name for f in YEDEK.glob("*.json")), reverse=True)[:12])
        else: self.yanit(404, {})
    def do_POST(self):
        if not self.izin(): return
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 4_000_000: raise ValueError("İstek çok büyük")
            v = json.loads(self.rfile.read(n))
            if self.path == "/duzen":
                assert v["sayfalar"] and 1 <= v["sutun"] <= 6 and 1 <= v["satir"] <= 8, "Geçersiz düzen"
                with kilit: ayar["duzen"] = v; kaydet(ayar)
            elif self.path == "/bas":
                t = ayar["duzen"]["sayfalar"][v["s"]]["tuslar"][v["i"]]; m = (t.get("uzun", "") if v.get("uzun") else t["eylem"]).strip()
                if m.startswith("tut "):
                    with kilit:
                        birak(v["k"]); ps = parcala(m[4:])
                        basili[v["k"]] = (ps, time.time())
                        try:
                            for p in ps: oyun_tusu(p, True)
                        except Exception: birak(v["k"]); raise
                else:
                    with kilit: calistir(m, ayar)
            elif self.path == "/yedek": yedekle()
            elif self.path == "/yukle":
                f = YEDEK / Path(v["ad"]).name
                yeni = json.loads(f.read_text("utf-8"))
                with kilit: yedekle(); ayar["duzen"] = yeni; kaydet(ayar)
            elif self.path == "/canli":
                if v["k"] in basili: basili[v["k"]] = (basili[v["k"]][0], time.time())
            elif self.path == "/birak": birak(v["k"])
            self.yanit(200, {"tamam":True})
        except Exception as h:
            self.yanit(400, {"hata": str(h) or type(h).__name__})

def baslat():
    sunum = ThreadingHTTPServer(("0.0.0.0", 8765), H)
    threading.Thread(target=bekci, daemon=True).start()
    threading.Thread(target=sunum.serve_forever, daemon=True).start()
    y = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try: y.connect(("10.255.255.255", 1)); ip = y.getsockname()[0]
    except OSError: ip = "127.0.0.1"
    return f"http://{ip}:8765", ayar["kod"]

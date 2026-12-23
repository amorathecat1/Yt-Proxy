#!/usr/bin/env python3
import os, re, json, html, time, shutil, subprocess, socket, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote

os.environ["PATH"] = os.path.expanduser("~/yt") + os.pathsep + os.environ.get("PATH", "")
PORT = 8000
HLS_DIR = "/tmp/ytproxy_hls"
DEFAULT_Q = "720p60"
QUALITIES = {
    "720p60": "bv[height<=720][vcodec^=avc1]+ba[acodec^=mp4a]/b[height<=720][vcodec^=avc1][acodec^=mp4a]",
    "720p30": "bv[height<=720][fps<=30][vcodec^=avc1]+ba[acodec^=mp4a]/b[height<=720][vcodec^=avc1][acodec^=mp4a]",
    "480p": "bv[height<=480][fps<=30][vcodec^=avc1]+ba[acodec^=mp4a]/b[height<=480][vcodec^=avc1][acodec^=mp4a]",
}
ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
URL_RE = re.compile(r"(?:v=|youtu\.be/|shorts/)([A-Za-z0-9_-]{11})")
state = {"proc": None}
lock = threading.Lock()

CSS = ("body{background:#111;color:#eee;font-family:Helvetica,sans-serif;margin:0;padding:10px}"
       "a{color:#6cf;text-decoration:none}"
       "input[type=text]{width:70%;font-size:18px;padding:8px}button{font-size:18px;padding:8px 12px}"
       ".r{overflow:hidden;margin:10px 0;border-bottom:1px solid #333;padding-bottom:10px}"
       ".r img{float:left;width:160px;margin-right:10px}.m{color:#999;font-size:13px}"
       "video{width:100%;background:#000}")

STAY_JS = ("<script>document.addEventListener('click',function(e){"
           "var a=e.target;while(a&&a.nodeName!=='A'){a=a.parentNode;}"
           "if(a&&a.href&&a.host===location.host&&a.getAttribute('href').indexOf('javascript:')!==0){"
           "e.preventDefault();location.href=a.href;}},false);</script>")

def page(body):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1,user-scalable=no'>"
            "<meta name='apple-mobile-web-app-capable' content='yes'>"
            "<meta name='apple-mobile-web-app-status-bar-style' content='black'>"
            "<meta name='apple-mobile-web-app-title' content='YT Proxy'>"
            "<link rel='apple-touch-icon' href='/icon.png'>"
            "<title>YT Proxy</title><style>" + CSS + "</style></head><body>" + body + STAY_JS + "</body></html>")

def form(q=""):
    return ("<p style='margin:0 0 8px'><a href='javascript:history.back()'>&#9664; Back</a> &nbsp; <a href='/'>Home</a></p>"
            "<form action='/search'><input type='text' name='q' placeholder='Search YouTube or paste a link' value='"
            + html.escape(q, quote=True) + "'> <button>Go</button></form>")

def stop_stream():
    p = state["proc"]
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
    state["proc"] = None
    shutil.rmtree(HLS_DIR, ignore_errors=True)

def start_stream(vid, quality):
    stop_stream()
    os.makedirs(HLS_DIR, exist_ok=True)
    fmt = QUALITIES.get(quality, QUALITIES[DEFAULT_Q])
    r = subprocess.run(["yt-dlp", "-g", "--no-warnings", "-f", fmt, "https://www.youtube.com/watch?v=" + vid],
                       capture_output=True, text=True, timeout=60)
    urls = [u for u in r.stdout.split("\n") if u.strip()]
    if not urls:
        return "yt-dlp error: " + (r.stderr.strip()[-300:] or "no stream found")
    cmd = ["ffmpeg", "-loglevel", "warning", "-readrate", "1.1", "-readrate_initial_burst", "15"]
    for u in urls[:2]:
        cmd += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5", "-i", u]
    cmd += ["-c", "copy", "-f", "hls", "-hls_time", "4", "-hls_list_size", "90",
            "-hls_flags", "delete_segments",
            "-hls_segment_filename", os.path.join(HLS_DIR, "seg%d.ts"),
            os.path.join(HLS_DIR, "stream.m3u8")]
    log = open("/tmp/ytproxy_ffmpeg.log", "w")
    state["proc"] = subprocess.Popen(cmd, stdout=log, stderr=log)
    for _ in range(90):
        time.sleep(0.5)
        if state["proc"].poll() is not None:
            return "ffmpeg stopped early. See /tmp/ytproxy_ffmpeg.log"
        try:
            with open(os.path.join(HLS_DIR, "stream.m3u8")) as f:
                if f.read().count(".ts") >= 2:
                    return None
        except OSError:
            pass
    return "Timed out starting the stream"

def fmt_dur(s):
    if not s:
        return ""
    s = int(s)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return ("%d:%02d:%02d" % (h, m, sec)) if h else ("%d:%02d" % (m, sec))

def search(q):
    r = subprocess.run(["yt-dlp", "--flat-playlist", "-j", "--no-warnings", "ytsearch12:" + q],
                       capture_output=True, text=True, timeout=60)
    out = []
    for line in r.stdout.splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            pass
    return out

class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send(self, code, body, ctype="text/html; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            return self.send(200, page(form()))
        if u.path == "/search":
            term = q.get("q", [""])[0].strip()
            m = URL_RE.search(term)
            if m:
                self.send_response(302)
                self.send_header("Location", "/watch?v=" + m.group(1))
                self.end_headers()
                return
            if not term:
                return self.send(200, page(form()))
            print("Search:", term)
            rows = ""
            for v in search(term):
                vid = v.get("id", "")
                if not ID_RE.match(vid):
                    continue
                title = html.escape(v.get("title") or "")
                who = html.escape(v.get("channel") or v.get("uploader") or "")
                rows += ("<div class='r'><a href='/watch?v=" + vid + "'><img src='/thumb?v=" + vid + "'></a>"
                         "<a href='/watch?v=" + vid + "'>" + title + "</a>"
                         "<div class='m'>" + who + " &middot; " + fmt_dur(v.get("duration")) + "</div></div>")
            return self.send(200, page(form(term) + (rows or "<p>No results.</p>")))
        if u.path == "/watch":
            vid = q.get("v", [""])[0]
            ql = q.get("q", [DEFAULT_Q])[0]
            if not ID_RE.match(vid):
                return self.send(400, "bad id")
            print("Watching:", vid, ql)
            with lock:
                err = start_stream(vid, ql)
            if err:
                return self.send(500, page(form() + "<p>" + html.escape(err) + "</p>"))
            links = " | ".join("<a href='/watch?v=" + vid + "&q=" + k + "'>" + k + "</a>" for k in QUALITIES)
            body = (form() + "<video controls playsinline webkit-playsinline src='/hls/stream.m3u8'></video>"
                    "<p class='m'>Quality: " + links + "</p>")
            return self.send(200, page(body))
        if u.path in ("/icon.png", "/apple-touch-icon.png", "/apple-touch-icon-precomposed.png"):
            return self.send(200, ICON, "image/png")
        if u.path == "/thumb":
            vid = q.get("v", [""])[0]
            if not ID_RE.match(vid):
                return self.send(400, "bad id")
            r = subprocess.run(["curl", "-s", "-m", "10", "https://i.ytimg.com/vi/" + vid + "/mqdefault.jpg"],
                               capture_output=True)
            return self.send(200, r.stdout, "image/jpeg")
        if u.path.startswith("/hls/"):
            name = os.path.basename(u.path)
            full = os.path.join(HLS_DIR, name)
            if not os.path.isfile(full):
                return self.send(404, "not found")
            with open(full, "rb") as f:
                data = f.read()
            ctype = "application/vnd.apple.mpegurl" if name.endswith(".m3u8") else "video/mp2t"
            return self.send(200, data, ctype)
        self.send(404, "not found")

def make_icon(size=180):
    import zlib, struct
    rows = []
    cx, cy = size / 2.0, size / 2.0
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            dx = (x - cx) / size
            dy = (y - cy) / size
            # white play triangle on red background
            inside = (-0.16 < dx < 0.2) and abs(dy) < (0.2 - dx) * 0.9 and abs(dy) < (dx + 0.16) * 1.4
            row += bytearray((255, 255, 255) if inside else (204, 24, 30))
        rows.append(bytes(row))
    raw = b"".join(rows)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))

ICON = make_icon()

def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "YOUR-MAC-IP"

if __name__ == "__main__":
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), H)
    print("Open this on the Mini:  http://%s:%d" % (local_ip(), PORT))
    print("(If running in Docker, use your PC's IP address instead.)")
    print("Press Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_stream()

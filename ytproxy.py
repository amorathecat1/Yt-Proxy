#!/usr/bin/env python3
import os, re, json, html, time, shutil, subprocess, socket, threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote

os.environ["PATH"] = os.path.expanduser("~/yt") + os.pathsep + os.environ.get("PATH", "")
PORT = 8001
HLS_DIR = "/tmp/ytproxy_test_hls"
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
       "video{display:block;width:100%;height:auto;max-height:76vh;"
       "max-height:calc(100vh - 160px);object-fit:contain;background:#000}"
       "video:-webkit-full-screen{max-height:none;height:100%}"
       "video:fullscreen{max-height:none;height:100%}")

STAY_JS = ("<script>document.addEventListener('click',function(e){"
           "var a=e.target;while(a&&a.nodeName!=='A'){a=a.parentNode;}"
           "if(a&&a.href&&a.host===location.host&&a.getAttribute('href').indexOf('javascript:')!==0){"
           "e.preventDefault();location.href=a.href;}},false);</script>")

def page(body):
    return ("<!DOCTYPE html><html><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1,user-scalable=no'>"
            "<meta name='apple-mobile-web-app-capable' content='yes'>"
            "<meta name='apple-mobile-web-app-status-bar-style' content='black'>"
            "<meta name='apple-mobile-web-app-title' content='YT Test'>"
            "<link rel='apple-touch-icon' href='/icon.png'>"
            "<title>YT Test</title><style>" + CSS + "</style></head><body>" + body + STAY_JS + "</body></html>")

def form(q=""):
    return ("<p style='margin:0 0 8px'><a href='javascript:history.back()'>&#9664; Back</a> &nbsp; <a href='/'>Home</a> &nbsp; <a href='/'>YT Test &middot; 8001 r6</a></p>"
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
            p.wait()
    reader = state.pop("reader",None)
    if reader: reader.join(2)
    state["proc"] = None
    shutil.rmtree(HLS_DIR, ignore_errors=True)

LOG = "/tmp/ytproxy_test_ffmpeg.log"

def record(line):
    with open(LOG, "a") as out:
        print(line, file=out)

def read_errors(pipe, report):
    # Store categories only. Raw diagnostics can include signed links and IPs.
    with pipe:
        for line in pipe:
            low = line.lower()
            match = re.search(r'(?:http error |server returned )([45][0-9]{2})', low)
            if match:
                message = "HTTP " + match.group(1)
            else:
                message = next((m for m in ("invalid data found","no space left","unrecognized option",
                    "connection timed out","connection reset","network is unreachable","error opening input",
                    "failed to resolve","end of file","connection refused","input/output error") if m in low),None)
            if message and message not in report:
                report.append(message)
                record(message)

def start_stream(vid, quality, marks=None, verify_first=True):
    if marks is None:
        marks = []
    began = time.monotonic()
    stop_stream()
    marks.append(('Cleanup', time.monotonic()-began))
    if quality not in QUALITIES:
        quality = DEFAULT_Q
    with open(LOG,'w') as out:
        print('YT Test 8001 r6 | requested=' + quality, file=out)
    for retry in (False,True):
        verify = verify_first or retry
        record('Checking formats' if verify else 'Standard lookup')
        args = ["yt-dlp", "--no-playlist", "-J", "-f", QUALITIES[quality]]
        if verify:
            args.append("--check-formats")
        began = time.monotonic()
        label = 'Retry lookup' if retry else ('Checked lookup' if verify else 'Link lookup')
        try:
            result = subprocess.run(args+["https://www.youtube.com/watch?v="+vid],
                capture_output=True,text=True,timeout=60)
        except subprocess.TimeoutExpired:
            record('yt-dlp timeout')
            return 'Link lookup timed out.' if not retry else 'HTTP 403. Fresh link check timed out.'
        finally:
            marks.append((label, time.monotonic()-began))
        for term in ('403','signature extraction failed','challenge solving failed','sign in','requested format is not available'):
            if term in result.stderr.lower():
                record('yt-dlp reported: '+term)
        try:
            data = json.loads(result.stdout)
            inputs = data.get('requested_formats') or [data]
            if result.returncode or not all(i.get('url','').startswith(('http://','https://')) for i in inputs):
                raise ValueError()
        except (ValueError,TypeError,AttributeError):
            if not retry and '403' in result.stderr:
                continue
            error = 'No usable stream found.' if not retry else 'HTTP 403. No verified replacement stream found.'
            record(error)
            return error
        began = time.monotonic()
        try:
            error = launch(inputs[:2])
        finally:
            marks.append(('FFmpeg retry' if retry else 'FFmpeg', time.monotonic()-began))
        if not error or 'HTTP 403' not in error or retry:
            return error

def launch(inputs):
    os.makedirs(HLS_DIR, exist_ok=True)
    cmd = ["ffmpeg", "-nostdin", "-loglevel", "warning", "-readrate", "1.1", "-readrate_initial_burst", "15"]
    for item in inputs:
        fmt_id = str(item.get('format_id',''))
        record('Input format: '+(fmt_id if re.fullmatch('[A-Za-z0-9_-]{1,32}',fmt_id) else 'unknown'))
        headers = ''
        for key,value in (item.get("http_headers") or {}).items():
            if key.lower() in {'user-agent','accept','accept-language','referer','origin'} and isinstance(value,str) and re.fullmatch(r'[ -~]+',value):
                headers += key + ': ' + value + '\r\n'
        if headers:
            cmd += ['-headers', headers]
        cmd += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5", "-i", item['url']]
    cmd += ["-c", "copy", "-f", "hls", "-hls_time", "4", "-hls_list_size", "90",
            "-hls_flags", "delete_segments",
            "-hls_segment_filename", os.path.join(HLS_DIR, "seg%d.ts"),
            os.path.join(HLS_DIR, "stream.m3u8")]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,errors="replace")
    report = []
    reader = threading.Thread(target=read_errors,args=(proc.stderr,report),daemon=True)
    reader.start()
    state['reader'] = reader
    state["proc"] = proc
    deadline = time.monotonic() + 45
    while True:
        status = proc.poll()
        count = 0
        done = False
        try:
            with open(os.path.join(HLS_DIR, "stream.m3u8")) as f:
                lines = f.read().splitlines()
            segments = [line for line in lines if re.fullmatch(r"seg[0-9]+[.]ts", line)]
            count = sum(os.path.getsize(os.path.join(HLS_DIR, name)) > 0 for name in segments)
            done = "#EXT-X-ENDLIST" in lines
        except OSError:
            pass
        # Short clips may finish during FFmpeg's initial burst, with only one segment.
        if status is not None:
            if status == 0 and done and count:
                error = None
            else:
                error = "FFmpeg exited with code %d. %d nonempty segments. End marker: %s." % (status,count,done)
            break
        if count >= 2 or (done and count):
            error = None
            break
        if time.monotonic() >= deadline:
            error = "FFmpeg timed out after 45 seconds. %d nonempty segments." % count
            break
        time.sleep(0.25)

    summary = "Startup: %s | exit=%s segments=%d complete=%s" % (
        "failed" if error else "ready", status if status is not None else "running", count, done)
    print(summary, flush=True)
    record(summary)
    if error:
        stop_stream()
        return error + " " + (", ".join(report) if report else "See the test log for the startup summary.")
    return None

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

# Keep slow feed requests off the playback path.
feed_slots = threading.BoundedSemaphore(2)

def feed_html(key):
    if not feed_slots.acquire(False):
        return 'Two checks are running. Try again shortly.'
    try:
        r = subprocess.run(['node', os.path.join(os.path.dirname(__file__), 'feed.mjs'), key],
                           capture_output=True, text=True, timeout=25)
        if r.returncode:
            print('Feed check failed', key, r.stderr[-400:],flush=True)
            return 'Request failed. See Docker logs for ytproxy-test. Playback is independent.'
        items = json.loads(r.stdout.strip().splitlines()[-1])['items']
        if not items:
            return '0 videos returned. YouTube may leave a signed-out feed empty.'
        rows = ['<p class="m">%d unique videos returned by YouTube (signed out)</p>' % len(items)]
        for item in items:
            vid = item['id']
            if not ID_RE.fullmatch(vid):
                continue
            rows.append('<div class="r"><a href="/watch?v=%s"><img src="/thumb?v=%s">%s</a>'
                        '<div class="m">%s &nbsp; %s</div></div>' %
                        (vid, vid, html.escape(item['title']),html.escape(item['by']),html.escape(item['duration'])))
        return ''.join(rows)
    except subprocess.TimeoutExpired:
        return 'Request timed out after 25 seconds. Reload to retry.'
    except (OSError, ValueError, TypeError, IndexError, KeyError):
        return 'Cannot read the response from the YouTube.js helper.'
    finally:
        feed_slots.release()

def uploads():
    try:
        with open('/sample/uploads.json') as src:
            items=json.load(src)
    except (OSError, ValueError):
        return ''
    out=['<h3>From your subscriptions</h3><p class="m">Sample from your last import. Tap Related to check suggestions without playing.</p>']
    if not items: out.append('<p>No public uploads in the sample.</p>')
    for item in items:
        vid=item['id']
        if ID_RE.fullmatch(vid):
            out.append('<div class="r"><a href="/watch?v=%s"><img src="/thumb?v=%s">%s</a>'
                       '<div class="m">%s</div><p><a href="/check?v=%s">Related</a></p></div>' %
                       (vid,vid,html.escape(item['title']),html.escape(item['by']),vid))
    return ''.join(out)

def panel(key):
    return """<h3>%s</h3><div id="feed">Checking YouTube...</div>
<script>
(function(){
 var area=document.getElementById('feed'), req=new XMLHttpRequest();
 req.open('GET','/feed?v=%s',true);
 req.onreadystatechange=function(){
  if(req.readyState===4)area.innerHTML=req.status===200?req.responseText:'Network error. Try again.';
 };
 req.send();
})();
</script>""" % ('Signed-out Home' if key=='home' else 'Up next', key)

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
            return self.send(200, page(form() + uploads() + """<h3>Recommendation tests</h3>
<p>Try a feed without starting video playback.</p>
<p><a href="/check?v=aqz-KE-bpKQ">Up next for Big Buck Bunny</a></p>
<p><a href="/check?v=jNQXAC9IVRw">Up next for Me at the zoo</a></p>
<p><a href="/check?v=home">Check signed-out Home</a></p>
<p class="m">Or search above and tap a video. Up next loads below the player.</p>"""))
        if u.path in ("/feed","/check"):
            key = q.get("v",[""])[0]
            if key != 'home' and not ID_RE.fullmatch(key):
                return self.send(400, "Invalid video ID")
            return self.send(200, feed_html(key) if u.path == "/feed" else page(form()+panel(key)))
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
            if not ID_RE.fullmatch(vid):
                return self.send(400, "bad id")
            if ql not in QUALITIES:
                ql = DEFAULT_Q
            verify_first = q.get('mode',['checked'])[0] != 'standard'
            print("Watching:", vid, ql)
            arrival = time.monotonic()
            with lock:
                marks = [('Queue',time.monotonic()-arrival)]
                try:
                    err = start_stream(vid, ql, marks, verify_first)
                except (subprocess.TimeoutExpired, OSError):
                    err = 'Stream startup failed or timed out.' 
                marks.append(('Server total',time.monotonic()-arrival))
                timing = ' | '.join('%s %.2fs' % item for item in marks)
                print(timing, flush=True)
                record(timing)
            stats = '<p class="m">' + timing + '</p>'
            alt, name = ('standard','R5 lookup') if verify_first else ('checked','R6 checked lookup')
            stats += '<p class="m"><a href="/watch?v=%s&amp;q=%s&amp;mode=%s">Restart with %s</a></p>' % (vid,ql,alt,name)
            links = " | ".join("<a href='/watch?v=" + vid + "&q=" + k + "'>" + k + "</a>" for k in QUALITIES)
            if err:
                return self.send(500, page(form() + "<p>" + html.escape(err) + "</p><p>Try another quality: "+links+"</p>"+stats+panel(vid)))
            body = (form() + "<video controls playsinline webkit-playsinline src='/hls/stream.m3u8'></video>"
                    "<p class='m'>Quality: " + links + "</p>")
            return self.send(200, page(body + stats + panel(vid)))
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
            if not re.fullmatch(r"stream[.]m3u8|seg[0-9]+[.]ts", name) or not os.path.isfile(full):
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

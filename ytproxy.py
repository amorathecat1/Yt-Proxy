#!/usr/bin/env python3
"""LAN player, HLS relay and stream-copy fallback."""

import html
import json
import os
import random
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urljoin, urlparse, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from visual import (
    CLOSE,
    CSS,
    END,
    INFO,
    UI,
    card,
    form,
    grid,
    refresh_status,
    saved_uploads,
    shelf,
    watch,
)

os.environ["PATH"] = (
    os.path.expanduser("~/yt") + os.pathsep + os.environ.get("PATH", "")
)
PORT = 8001
HLS_DIR = "/tmp/ytproxy_hls"
DEFAULT_Q = "1080p60"
CAPS = {
    "1080p60": (1080, 60),
    "720p60": (720, 60),
    "480p": (480, 30),
    "360p": (360, 30),
}


def selector(h, fps):
    limits = "[width<=%d][height<=%d][fps<=%d][vcodec^=avc1]" % (
        1920 if h == 1080 else 1280,
        h,
        fps,
    )
    return "bv" + limits + "+ba[acodec^=mp4a]/b" + limits + "[acodec^=mp4a]"


QUALITIES = {k: selector(*cap) for k, cap in CAPS.items()}
ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
URL_RE = re.compile(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([A-Za-z0-9_-]{11})")
state = {"proc": None}
lock = threading.Lock()


STAY_JS = (
    "<script>document.addEventListener('click',function(e){"
    "var a=e.target;while(a&&a.nodeName!=='A'){a=a.parentNode;}"
    "if(a&&a.href&&a.host===location.host&&a.getAttribute('href').indexOf('javascript:')!==0){"
    "e.preventDefault();location.href=a.href;}},false);</script>"
)


def page(body):
    return (
        "<!DOCTYPE html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1,user-scalable=no'>"
        "<meta name='apple-mobile-web-app-capable' content='yes'>"
        "<meta name='apple-mobile-web-app-status-bar-style' content='black'>"
        "<meta name='apple-mobile-web-app-title' content='YT Proxy'>"
        "<link rel='apple-touch-icon' href='/icon.png'>"
        "<title>YT Proxy</title><style>"
        + CSS
        + "</style></head><body>"
        + body
        + UI
        + STAY_JS
        + "</body></html>"
    )


def stop_stream():
    p = state["proc"]
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(timeout=5)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
    reader = state.pop("reader", None)
    if reader:
        reader.join(2)
    state["proc"] = None
    shutil.rmtree(HLS_DIR, ignore_errors=True)


LOG = "/tmp/ytproxy_ffmpeg.log"


def record(line):
    with open(LOG, "a") as out:
        print(line, file=out)


def read_errors(pipe, report):
    # Store categories only. Raw diagnostics can include signed links and IPs.
    with pipe:
        for line in pipe:
            low = line.lower()
            match = re.search(r"(?:http error |server returned )([45][0-9]{2})", low)
            if match:
                message = "HTTP " + match.group(1)
            else:
                message = next(
                    (
                        m
                        for m in (
                            "invalid data found",
                            "no space left",
                            "unrecognized option",
                            "connection timed out",
                            "connection reset",
                            "network is unreachable",
                            "error opening input",
                            "failed to resolve",
                            "end of file",
                            "connection refused",
                            "input/output error",
                        )
                        if m in low
                    ),
                    None,
                )
            if message and message not in report:
                report.append(message)
                record(message)


def start_stream(
    vid, quality, marks=None, verify_first=True, prepared=None, source=None
):
    """Start the shared FFmpeg session. The caller holds the playback lock."""
    if marks is None:
        marks = []
    began = time.monotonic()
    stop_stream()
    marks.append(("Cleanup", time.monotonic() - began))
    if quality not in QUALITIES:
        quality = DEFAULT_Q
    with open(LOG, "w") as out:
        print("YT Proxy | requested=" + quality, file=out)
    if prepared:
        began = time.monotonic()
        error = launch(prepared)
        marks.append(("FFmpeg (reused lookup)", time.monotonic() - began))
        if not error:
            if source is not None:
                source.update(prepared[0])
            return None
        record("Retrying with verified formats")
        verify_first = True
    for retry in (False, True):
        verify = verify_first or retry
        record("Checking formats" if verify else "Standard lookup")
        args = ["yt-dlp", "--no-playlist", "-J", "-f", QUALITIES[quality]]
        if verify:
            args.append("--check-formats")
        began = time.monotonic()
        label = (
            "Retry lookup" if retry else ("Checked lookup" if verify else "Link lookup")
        )
        try:
            result = subprocess.run(
                args + ["https://www.youtube.com/watch?v=" + vid],
                capture_output=True,
                text=True,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            record("yt-dlp timeout")
            return (
                "Link lookup timed out."
                if not retry
                else "HTTP 403. Fresh link check timed out."
            )
        finally:
            marks.append((label, time.monotonic() - began))
        for term in (
            "403",
            "signature extraction failed",
            "challenge solving failed",
            "sign in",
            "requested format is not available",
        ):
            if term in result.stderr.lower():
                record("yt-dlp reported: " + term)
        try:
            data = json.loads(result.stdout)
            inputs = data.get("requested_formats") or [data]
            if result.returncode or not all(
                i.get("url", "").startswith(("http://", "https://")) for i in inputs
            ):
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            if not retry and "403" in result.stderr:
                continue
            error = (
                "No usable stream found."
                if not retry
                else "HTTP 403. No verified replacement stream found."
            )
            record(error)
            return error
        began = time.monotonic()
        try:
            error = launch(inputs[:2])
            if not error and source is not None:
                source.update(inputs[0])
        finally:
            marks.append(
                ("FFmpeg retry" if retry else "FFmpeg", time.monotonic() - began)
            )
        if not error or "HTTP 403" not in error or retry:
            return error


def launch(inputs):
    os.makedirs(HLS_DIR, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "warning",
        "-readrate",
        "1.1",
        "-readrate_initial_burst",
        "15",
    ]
    for item in inputs:
        fmt_id = str(item.get("format_id", ""))
        record(
            "Input format: "
            + (fmt_id if re.fullmatch("[A-Za-z0-9_-]{1,32}", fmt_id) else "unknown")
        )
        headers = ""
        for key, value in (item.get("http_headers") or {}).items():
            if (
                key.lower()
                in {"user-agent", "accept", "accept-language", "referer", "origin"}
                and isinstance(value, str)
                and re.fullmatch(r"[ -~]+", value)
            ):
                headers += key + ": " + value + "\r\n"
        if headers:
            cmd += ["-headers", headers]
        cmd += [
            "-reconnect",
            "1",
            "-reconnect_streamed",
            "1",
            "-reconnect_delay_max",
            "5",
            "-i",
            item["url"],
        ]
    cmd += [
        "-c",
        "copy",
        "-f",
        "hls",
        "-hls_time",
        "4",
        "-hls_list_size",
        "90",
        "-hls_flags",
        "delete_segments",
        "-hls_segment_filename",
        os.path.join(HLS_DIR, "seg%d.ts"),
        os.path.join(HLS_DIR, "stream.m3u8"),
    ]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
        errors="replace",
    )
    report = []
    reader = threading.Thread(
        target=read_errors, args=(proc.stderr, report), daemon=True
    )
    reader.start()
    state["reader"] = reader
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
            count = sum(
                os.path.getsize(os.path.join(HLS_DIR, name)) > 0 for name in segments
            )
            done = "#EXT-X-ENDLIST" in lines
        except OSError:
            pass
        # Short clips may finish during FFmpeg's initial burst, with only one segment.
        if status is not None:
            if status == 0 and done and count:
                error = None
            else:
                error = (
                    "FFmpeg exited with code %d. %d nonempty segments. End marker: %s."
                    % (status, count, done)
                )
            break
        if count >= 2 or (done and count):
            error = None
            break
        if time.monotonic() >= deadline:
            error = "FFmpeg timed out after 45 seconds. %d nonempty segments." % count
            break
        time.sleep(0.25)

    summary = "Startup: %s | exit=%s segments=%d complete=%s" % (
        "failed" if error else "ready",
        status if status is not None else "running",
        count,
        done,
    )
    print(summary, flush=True)
    record(summary)
    if error:
        stop_stream()
        return (
            error
            + " "
            + (
                ", ".join(report)
                if report
                else "See the playback log for the startup summary."
            )
        )
    return None


def fmt_dur(s):
    if not s:
        return ""
    s = int(s)
    h, m, sec = s // 3600, (s % 3600) // 60, s % 60
    return ("%d:%02d:%02d" % (h, m, sec)) if h else ("%d:%02d" % (m, sec))


def search(q):
    r = subprocess.run(
        ["yt-dlp", "--flat-playlist", "-j", "--no-warnings", "ytsearch12:" + q],
        capture_output=True,
        text=True,
        timeout=60,
    )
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
        return "Two checks are running. Try again shortly."
    try:
        r = subprocess.run(
            ["node", os.path.join(os.path.dirname(__file__), "feed.mjs"), key],
            capture_output=True,
            text=True,
            timeout=25,
        )
        if r.returncode:
            print("Feed check failed", key, r.stderr[-400:], flush=True)
            return "Request failed. See Docker logs for ytproxy-player. Playback is independent."
        items = json.loads(r.stdout.strip().splitlines()[-1])["items"]
        if not items:
            return "0 videos returned. YouTube may leave a signed-out feed empty."
        return grid(items[:21])
    except subprocess.TimeoutExpired:
        return "Request timed out after 25 seconds. Reload to retry."
    except (OSError, ValueError, TypeError, IndexError, KeyError):
        return "Cannot read the response from the YouTube.js helper."
    finally:
        feed_slots.release()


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
</script>""" % ("Signed-out Home" if key == "home" else "Up next", key)


sessions = OrderedDict()
session_lock = threading.Lock()
slots = threading.BoundedSemaphore(6)
MIME = "application/vnd.apple.mpegurl"


def validate_media(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not (u.hostname or "").endswith(".googlevideo.com")
        or u.port not in (443, None)
        or u.username is not None
    ):
        raise ValueError()
    return url


class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(
            req, fp, code, msg, headers, validate_media(newurl)
        )


def fetch_media(url, headers, limit):
    req = Request(
        validate_media(url),
        headers={
            k: v
            for k, v in headers.items()
            if k.lower()
            in ("user-agent", "accept", "accept-language", "origin", "referer")
        },
    )
    with build_opener(Redirect).open(req, timeout=14) as r:
        data = r.read(limit + 1)
        if (
            not data
            or len(data) > limit
            or (
                r.headers.get("Content-Length")
                and len(data) != int(r.headers["Content-Length"])
            )
        ):
            raise ValueError()
        return data, r.geturl()


def track(item, kind):
    """Validate a media playlist before rewriting segment paths for the local relay."""
    headers = item.get("http_headers") or {}
    raw, base = fetch_media(item["url"], headers, 3 * 1024 * 1024)
    lines = raw.decode("utf-8-sig").splitlines()
    if not lines or lines[0].strip() != "#EXTM3U" or "#EXT-X-ENDLIST" not in lines:
        raise ValueError()
    out = ["#EXTM3U", "#EXT-X-VERSION:3"]
    urls = []
    pending = False
    for line in lines[1:]:
        line = line.strip()
        if not line:
            continue
        if line.startswith("#EXTINF:"):
            if pending:
                raise ValueError()
            seconds = line[8:].split(",")[0]
            if not re.fullmatch(r"[0-9]+(?:[.][0-9]+)?", seconds):
                raise ValueError()
            out.append("#EXTINF:" + seconds + ",")
            pending = True
        elif (
            re.fullmatch("#EXT-X-(TARGETDURATION|MEDIA-SEQUENCE):[0-9]+", line)
            or line == "#EXT-X-DISCONTINUITY"
        ):
            out.append(line)
        elif line.startswith(
            (
                "#EXT-X-KEY",
                "#EXT-X-MAP",
                "#EXT-X-BYTERANGE",
                "#EXT-X-STREAM-INF",
                "#EXT-X-GAP",
            )
        ):
            raise ValueError()
        elif not line.startswith("#"):
            if not pending:
                raise ValueError()
            out.append(kind + str(len(urls)) + (".ts" if kind == "v" else ".aac"))
            urls.append(validate_media(urljoin(base, line)))
            pending = False
    if (
        pending
        or not urls
        or not any(l.startswith("#EXT-X-TARGETDURATION:") for l in out)
    ):
        raise ValueError()
    return "\n".join(out + ["#EXT-X-ENDLIST", ""]), urls, headers


def describe(e):
    return "HTTP " + str(e.code) if isinstance(e, HTTPError) else type(e).__name__


# Short lived, memory-only cache. Store format descriptors, never media.
cache_lock = threading.Lock()
cache = OrderedDict()

KNOWN = {
    "311": (1280, 720, 60, "avc1.640020"),
    "232": (1280, 720, 30, "avc1.4d401f"),
    "231": (854, 480, 30, "avc1.4d401f"),
    "230": (640, 360, 30, "avc1.4d401e"),
}


def forget(vid):
    with cache_lock:
        cache.pop(vid, None)


def lookup_formats(vid, fresh):
    with cache_lock:
        now = time.monotonic()
        for key in list(cache):
            if cache[key][0] <= now:
                del cache[key]
        if not fresh and vid in cache:
            return cache[vid][1], True
        cache.pop(vid, None)
    r = subprocess.run(
        [
            "yt-dlp",
            "--no-playlist",
            "--skip-download",
            "-J",
            "https://www.youtube.com/watch?v=" + vid,
        ],
        capture_output=True,
        timeout=60,
    )
    data = json.loads(r.stdout)
    if r.returncode or data.get("is_live") or data.get("live_status") == "is_live":
        raise ValueError("Use Classic")
    fields = (
        "url",
        "format_id",
        "protocol",
        "vcodec",
        "acodec",
        "width",
        "height",
        "fps",
        "tbr",
        "vbr",
        "abr",
        "language_preference",
        "http_headers",
        "has_drm",
        "audio_channels",
        "format_note",
    )
    formats = [
        {k: f[k] for k in fields if k in f}
        for f in data["formats"]
        if f.get("url") and not f.get("has_drm")
    ]
    if formats:
        formats[0]["display"] = (
            data.get("title", ""),
            data.get("channel") or data.get("uploader", ""),
        )
    return formats, False


def remember(vid, formats):
    with cache_lock:
        cache[vid] = (time.monotonic() + 300, formats)
        while len(cache) > 12:
            cache.popitem(last=False)


def itag(f):
    match = re.search(r"/itag/([0-9]+)/", f["url"])
    return match[1] if match else str(f.get("format_id", "")).split("-")[0]


def candidates(formats, quality, hls=True):
    """Rank compatible video and audio tracks separately within the selected limit."""
    videos, audios = [], []
    height, rate = CAPS[quality]
    for f in formats:
        proto = f.get("protocol") or ""
        if not (proto.startswith("m3u8") if hls else proto == "https"):
            continue
        try:
            validate_media(f["url"])
            tag = itag(f)
            v = (f.get("vcodec") or "").lower()
            a = (f.get("acodec") or "").lower()
            if v in ("none", "") and (
                a == "mp4a.40.2"
                or (hls and tag in ("233", "234") and a in ("", "unknown", "none"))
            ):
                if int(f.get("audio_channels") or 2) > 2:
                    continue
                rank = (
                    (
                        float(f["language_preference"])
                        if f.get("language_preference") is not None
                        else -1
                    ),
                    "descriptive" not in str(f.get("format_note", "")).lower(),
                    tag == "234",
                    float(f.get("abr") or f.get("tbr") or 0),
                )
                audios.append((rank, f))
                continue
            defaults = KNOWN.get(tag, (0, 0, 0, "")) if hls else (0, 0, 0, "")
            w = int(f.get("width") or defaults[0])
            h = int(f.get("height") or defaults[1])
            fps = float(f.get("fps") or defaults[2])
            v = v or defaults[3]
            if not re.fullmatch(r"avc1[.](?:42|4d|64)[0-9a-f]{4}", v) or a not in (
                "",
                "none",
            ):
                continue
            if not (
                0 < w <= (1920 if height == 1080 else 1280)
                and 0 < h <= height
                and 360 <= min(w, h)
                and 0 < fps <= rate
            ):
                continue
            videos.append(
                (
                    (min(w, h), fps, w * h, float(f.get("tbr") or 0), tag == "311"),
                    dict(f, width=w, height=h, fps=fps, vcodec=v),
                )
            )
        except (TypeError, ValueError, OverflowError):
            continue
    return tuple(
        [f for _, f in sorted(group, key=lambda pair: pair[0], reverse=True)]
        for group in (videos, audios)
    )


def get_track(group, kind):
    for f in group[:4]:
        try:
            return f, track(f, kind)
        except (OSError, ValueError, EOFError) as exc:
            print("Playlist", kind, describe(exc), flush=True)
    raise ValueError("No compatible playlist")


def quality_links(vid, selected=DEFAULT_Q):
    return "".join(
        '<a class="btn %s" href="/watch?v=%s&amp;q=%s&amp;choose=1">%s</a>'
        % ("selected" if k == selected else "", vid, k, k)
        for k in QUALITIES
    )


def controls(vid, quality, source):
    def number(field):
        try:
            value = float(source.get(field) or 0)
            return value if 0 < value < 1000000 else 0
        except (TypeError, ValueError, OverflowError):
            return 0

    h, w, fps = number("height"), number("width"), number("fps")
    detail = ["Source %d × %d" % (w, h) if w and h else "Source size unknown"]
    if fps:
        detail.append("%g fps" % round(fps, 2))
    detail.append("H.264")
    rate = number("vbr") or number("tbr")
    if rate:
        detail.append("~%.2f Mbps listed" % (rate / 1000))
    return (
        '<div class="quality"><strong id="actual">Waiting for video…</strong>'
        '<span class="m">' + " · ".join(detail) + "</span>"
        '<span class="m">Preferred quality · tap to reload and remember</span>'
        + quality_links(vid, quality)
        + '</div><div class="m" id="status"></div>'
        + MONITOR.replace("MAX_HEIGHT", str(CAPS[quality][0]))
    )


MONITOR = """<script>
(function() {
  var v = document.querySelector('video'),
    line = document.getElementById('actual'),
    s = document.getElementById('status');
  var start = 0,
    first = '';

  function show() {
    var w = v.videoWidth,
      h = v.videoHeight;
    var state = v.ended ? 'Ended' : v.paused ? 'Ready' : v.readyState < 3 ? 'Buffering' : 'Playing';
    if (v.paused && v.currentTime > 0 && !v.ended) state = 'Paused';
    line.textContent = v.error ? 'Playback error' : w && h ? state + ' · ' + h + 'p (' + w + ' × ' + h + ')' + (h < MAX_HEIGHT ? ' · below limit' : '') : 'Waiting for video…';
    s.textContent = (first ? first + ' | ' : '') + 'Duration ' + (isFinite(v.duration) ? Math.round(v.duration) + 's' : v.duration === Infinity ? 'Live' : 'unknown');
  }
  v.addEventListener('play', function() {
    if (!start) start = Date.now();
  });
  v.addEventListener('playing', function() {
    if (!first && start) first = 'Play to playing ' + ((Date.now() - start) / 1000).toFixed(2) + 's';
    show();
  });
  ['loadedmetadata', 'durationchange', 'resize', 'waiting', 'pause', 'ended', 'error', 'canplay'].forEach(function(k) {
    v.addEventListener(k, show);
  });
  show();
})();
</script>"""


def direct_page(vid, quality, fresh, marks):
    """Create a temporary local master playlist, or return a reason for fallback."""
    start = time.monotonic()
    formats = []
    stage = "Lookup failed"
    try:
        formats, hit = lookup_formats(vid, fresh)
        lookup = time.monotonic()
        marks.append(("Cached lookup" if hit else "Lookup", lookup - start))
        stage = "No matching H.264 + AAC HLS pair"
        videos, audios = candidates(formats, quality)
        if not videos or not audios:
            return None, stage, formats
        if quality == "1080p60" and videos[0]["height"] < 1080:
            progressive, sound = candidates(formats, quality, hls=False)
            if progressive and sound and progressive[0]["height"] == 1080:
                return None, "1080p available via stream copy", formats
        stage = "HLS playlists unavailable"
        with ThreadPoolExecutor(max_workers=2) as pool:
            vf = pool.submit(get_track, videos, "v")
            af = pool.submit(get_track, audios, "a")
            v, video = vf.result()
            a, audio = af.result()
        marks.append(("Playlists", time.monotonic() - lookup))
        with lock:
            stop_stream()
        token = secrets.token_hex(12)
        bandwidth = max(
            5500000, int(1500 * (float(v.get("tbr") or 0) + float(a.get("tbr") or 150)))
        )
        master = (
            "#EXTM3U\n#EXT-X-VERSION:3\n"
            '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",NAME="Default",DEFAULT=YES,AUTOSELECT=YES,URI="a.m3u8"\n'
            '#EXT-X-STREAM-INF:BANDWIDTH=%d,RESOLUTION=%dx%d,CODECS="%s,mp4a.40.2",AUDIO="aud"\nv.m3u8\n'
            % (bandwidth, v["width"], v["height"], v["vcodec"])
        )
        with session_lock:
            sessions[token] = {"master": master, "v": video, "a": audio, "id": vid}
            while len(sessions) > 3:
                sessions.popitem(last=False)
        if not hit:
            remember(vid, formats)
        marks.append(("Server total", time.monotonic() - start))
        summary = "Direct %s + %s | %dx%d %g fps | " % (
            html.escape(itag(v)),
            html.escape(itag(a)),
            v["width"],
            v["height"],
            v["fps"],
        )
        summary += " | ".join("%s %.2fs" % m for m in marks)
        print(summary, flush=True)
        classic = "/classic?v=" + vid + "&q=" + quality
        recovery = (
            "/watch?v=" + vid + "&q=720p60"
            if v["height"] > 720
            else classic + "&failed=1"
        )
        body = (
            watch(vid, *formats[0].get("display", ("", "")))
            + (
                '<video id="direct" preload="metadata" controls playsinline webkit-playsinline src="/relay/'
                + token
                + '/master.m3u8"></video>'
                + INFO
                + controls(vid, quality, v)
                + '<div class="m">Native HLS · '
                + summary
                + "</div>"
                '<p><a href="'
                + html.escape(classic)
                + '">Use compatibility player</a></p>'
            )
            + """
<script>
(function(){
 var v=document.getElementById('direct'), s=document.getElementById('status'), switching=false;
 function failed(){
  if(switching || (v.error && v.error.code===1))return;
  switching=true;
  s.textContent='Retrying playback…';
  window.location.replace('%s');
 }
 v.addEventListener('error',failed);if(v.error)failed();
})();
</script>""" % recovery
            + END
            + panel(vid)
            + CLOSE
        )
        return body, None, []
    except Exception as e:
        print("Direct:", stage, describe(e), flush=True)
        forget(vid)
        marks.append(
            ("Direct attempt", time.monotonic() - start - sum(t for _, t in marks))
        )
        return None, stage, formats


def relay(h, path):
    m = re.fullmatch(
        r"/relay/([0-9a-f]{24})/(master[.]m3u8|[av][.]m3u8|v[0-9]{1,6}[.]ts|a[0-9]{1,6}[.]aac)",
        path,
    )
    if not m:
        return h.send(404, "Unknown path")
    token, name = m.groups()
    with session_lock:
        session = sessions.get(token)
    if not session:
        return h.send(410, "Session expired")
    if name == "master.m3u8":
        return h.send(200, session["master"], MIME)
    listing, urls, headers = session[name[0]]
    if name.endswith(".m3u8"):
        return h.send(200, listing, MIME)
    n = int(name[1:].split(".")[0])
    if n >= len(urls):
        return h.send(404, "Unknown segment")
    try:
        with slots:
            data, _ = fetch_media(urls[n], headers, 16 * 1024 * 1024)
        if n == 0:
            print(
                "First",
                name,
                "bytes",
                len(data),
                "ID3 time marker",
                b"com.apple.streaming.transportStreamTimestamp" in data[:65536],
                flush=True,
            )
    except Exception as e:
        forget(session["id"])
        print("Relay", name, describe(e), flush=True)
        return h.send(502, "Media request failed")
    mime = "video/mp2t" if name[0] == "v" else "audio/aac"
    size = len(data)
    rng = re.fullmatch(r"bytes=([0-9]{1,15})-([0-9]{0,15})", h.headers.get("Range", ""))
    if rng:
        lo = int(rng[1])
        hi = min(size - 1, int(rng[2]) if rng[2] else size - 1)
        if lo > hi:
            return h.send(416, "Range unavailable")
        return h.send(206, data[lo : hi + 1], mime, "bytes %d-%d/%d" % (lo, hi, size))
    return h.send(200, data, mime)


mix_lock = threading.Lock()
mix_cache = {}


def suggestions(key):
    with mix_lock:
        stamp, items = mix_cache.get(key, (0, []))
        if items and time.monotonic() - stamp < 900:
            return items
    if not feed_slots.acquire(False):
        return []
    try:
        r = subprocess.run(
            ["node", os.path.join(os.path.dirname(__file__), "feed.mjs"), key],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if r.returncode:
            return []
        items = json.loads(r.stdout.strip().splitlines()[-1])["items"]
        rows = [
            x
            for x in items
            if isinstance(x, dict)
            and ID_RE.fullmatch(str(x.get("id", "")))
            and x.get("title")
        ]
        if rows:
            with mix_lock:
                if len(mix_cache) >= 16:
                    mix_cache.pop(next(iter(mix_cache)))
                mix_cache[key] = (time.monotonic(), rows)
        return rows
    except (
        OSError,
        ValueError,
        TypeError,
        IndexError,
        KeyError,
        subprocess.TimeoutExpired,
    ):
        return []
    finally:
        feed_slots.release()


def make_mix():
    seeds = saved_uploads()
    if not seeds:
        return "<p>No subscription sample found. Import subscriptions first.</p>"
    seeds = seeds[:24]
    seen = {s["id"] for s in seeds}
    random.shuffle(seeds)
    seeds = seeds[:3]
    with ThreadPoolExecutor(max_workers=2) as pool:
        groups = list(pool.map(suggestions, [s["id"] for s in seeds]))
    rows = []
    counts = {}

    def esc(x):
        return html.escape(str(x or ""))

    for idx in range(max(map(len, groups))):
        for seed, group in zip(seeds, groups):
            if idx >= len(group):
                continue
            x = group[idx]
            vid = x["id"]
            channel = str(x.get("by") or "").strip().casefold()
            if vid in seen or (channel and counts.get(channel, 0) >= 2):
                continue
            seen.add(vid)
            counts[channel] = counts.get(channel, 0) + 1
            rows.append(card(x, True, seed.get("title"), True))
            if len(rows) >= 15:
                return "".join(rows)
    return (
        "".join(rows)
        or "<p>No suggestions came back. Try another mix or open Home.</p>"
    )


MIX_PAGE = """<h2><a class="side" href="/mix">Shuffle &#8635;</a>For You</h2>
<p class="m">Suggestions based on your imported subscriptions</p>
<div class="grid" id="mix"><p class="m">Finding related videos...</p></div>
<script>
(function() {
  var req = new XMLHttpRequest(),
    box = document.getElementById('mix');
  req.open('GET', '/mix-items?t=' + Date.now(), true);
  req.onreadystatechange = function() {
    if (req.readyState === 4) box.innerHTML = req.status === 200 ? req.responseText : '<p>Try Shuffle again.</p>';
  };
  req.send();
})();
</script>"""

AUDIO_SLOTS = threading.BoundedSemaphore(2)


def audio_stream(h, vid):
    """Stream one video's audio as MP3 (for bots and players). Nothing is written to disk."""
    if not ID_RE.fullmatch(vid):
        return h.send(400, "Invalid video ID")
    try:
        formats, _ = lookup_formats(vid, False)
        remember(vid, formats)
    except Exception as exc:
        return h.send(502, "Lookup failed: " + describe(exc))
    audios = candidates(formats, DEFAULT_Q, hls=False)[1]
    if not audios:
        for f in formats:
            try:
                if (f.get("vcodec") or "").lower() in ("none", "") and (
                    f.get("protocol") or ""
                ) == "https":
                    validate_media(f["url"])
                    audios.append(f)
            except (TypeError, ValueError):
                continue
    if not audios:
        return h.send(404, "No audio format found")
    f = audios[0]
    if not AUDIO_SLOTS.acquire(blocking=False):
        return h.send(503, "Busy")
    proc = None
    try:
        cmd = ["ffmpeg", "-nostdin", "-loglevel", "error"]
        headers = ""
        for key, value in (f.get("http_headers") or {}).items():
            if (
                key.lower()
                in {"user-agent", "accept", "accept-language", "referer", "origin"}
                and isinstance(value, str)
                and re.fullmatch(r"[ -~]+", value)
            ):
                headers += key + ": " + value + "\r\n"
        if headers:
            cmd += ["-headers", headers]
        cmd += [
            "-reconnect",
            "1",
            "-reconnect_streamed",
            "1",
            "-reconnect_delay_max",
            "5",
            "-i",
            f["url"],
            "-vn",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "128k",
            "-f",
            "mp3",
            "pipe:1",
        ]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        first = proc.stdout.read(16384)
        if not first:
            return h.send(502, "Could not read audio")
        h.send_response(200)
        h.send_header("Content-Type", "audio/mpeg")
        h.send_header("Cache-Control", "no-store")
        h.send_header("Connection", "close")
        h.end_headers()
        h.wfile.write(first)
        while True:
            chunk = proc.stdout.read(16384)
            if not chunk:
                break
            h.wfile.write(chunk)
    except (BrokenPipeError, ConnectionResetError):
        pass
    finally:
        if proc and proc.poll() is None:
            proc.kill()
        if proc:
            proc.wait()
        AUDIO_SLOTS.release()


class ProxyHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send(self, code, body, ctype="text/html; charset=utf-8", content_range=None):
        if isinstance(body, str):
            body = body.encode("utf-8")
        try:
            self.send_response(code)
            if getattr(self, "preference", None) in CAPS:
                self.send_header(
                    "Set-Cookie",
                    "yt_quality="
                    + self.preference
                    + "; Path=/; Max-Age=31536000; SameSite=Lax",
                )
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            if content_range:
                self.send_header("Content-Range", content_range)
            if ctype in ("video/mp2t", "audio/aac"):
                self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_HEAD(self):
        path = urlparse(self.path).path
        if path.startswith("/relay/"):
            return relay(self, path)
        self.send(405, "GET only")

    def refresh(self, request):
        flag = Path("/jobs/refresh")
        status = refresh_status()
        if status.get("linked") and not status.get("busy"):
            if request:
                flag.touch()
            if flag.exists():
                status.update(text="Refresh queued…", busy=True)
        return self.send(200, json.dumps(status), "application/json")

    def do_POST(self):
        if self.path != "/refresh" or self.headers.get("X-YT-Refresh") != "1":
            return self.send(403, "Forbidden")
        return self.refresh(True)

    def do_GET(self):
        if self.path == "/refresh":
            return self.refresh(False)
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path.startswith("/relay/"):
            return relay(self, u.path)
        if u.path == "/mix":
            return self.send(200, page(form(active="/mix") + MIX_PAGE))
        if u.path == "/mix-items":
            return self.send(200, make_mix())
        if u.path in (
            "/",
            "/subs",
            "/library",
            "/likes",
            "/history",
            "/later",
            "/playlists",
            "/playlist",
            "/channels",
        ):
            return self.send(200, page(shelf(u.path, q)))
        if u.path in ("/feed", "/check"):
            key = q.get("v", [""])[0]
            if not ID_RE.fullmatch(key):
                return self.send(400, "Invalid video ID")
            return self.send(
                200, feed_html(key) if u.path == "/feed" else page(form() + panel(key))
            )
        if u.path == "/audio":
            return audio_stream(self, q.get("v", [""])[0])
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
                rows += card(
                    dict(
                        id=vid,
                        title=v.get("title"),
                        by=v.get("channel") or v.get("uploader"),
                        duration=fmt_dur(v.get("duration")),
                    )
                )
            return self.send(
                200,
                page(
                    form(term)
                    + "<h2>Search results</h2>"
                    + (
                        '<div class="grid">' + rows + "</div>"
                        if rows
                        else "<p>No results.</p>"
                    )
                ),
            )
        if u.path in ("/watch", "/direct", "/classic"):
            vid = q.get("v", [""])[0]
            saved = re.search(
                r"(?:^|; *)yt_quality=([0-9p]+)(?:;|$)", self.headers.get("Cookie", "")
            )
            ql = q.get("q", [saved[1] if saved else DEFAULT_Q])[0]
            if not ID_RE.fullmatch(vid):
                return self.send(400, "bad id")
            if ql not in QUALITIES:
                ql = DEFAULT_Q
            if "choose" in q and ql in CAPS:
                self.preference = ql
            verify_first = q.get("mode", ["checked"])[0] != "standard"
            print("Watching:", vid, ql)
            arrival = time.monotonic()
            marks = []
            reason = "Player error" if "failed" in q else ""
            prepared = None
            formats = []
            if u.path != "/classic":
                body, reason, formats = direct_page(vid, ql, "fresh" in q, marks)
                if body:
                    return self.send(200, page(body))
                videos, audios = candidates(formats, ql, hls=False)
                if videos and audios:
                    prepared = [videos[0], audios[0]]
            elif reason:
                forget(vid)
            queued = time.monotonic()
            with lock:
                marks.append(("Queue", time.monotonic() - queued))
                try:
                    source = {}
                    err = start_stream(vid, ql, marks, verify_first, prepared, source)
                except (subprocess.TimeoutExpired, OSError):
                    err = "Stream startup failed or timed out."
                marks.append(("Server total", time.monotonic() - arrival))
                timing = " | ".join("%s %.2fs" % item for item in marks)
                print(timing, flush=True)
                record(timing)
            label = "Compatibility (FFmpeg stream copy)" + (
                " &mdash; " + reason if reason else ""
            )
            stats = '<p class="m">' + label + " | " + timing + "</p>"
            stats += (
                '<p><a href="/watch?v='
                + vid
                + "&amp;q="
                + ql
                + '&amp;fresh=1">Retry Direct HLS</a></p>'
            )
            alt = "standard" if verify_first else "checked"
            stats += (
                '<p><a href="/classic?v=%s&amp;q=%s&amp;mode=%s">Retry with alternate lookup</a></p>'
                % (vid, ql, alt)
            )
            links = quality_links(vid, ql)
            if err:
                return self.send(
                    500,
                    page(
                        form()
                        + "<p>"
                        + html.escape(err)
                        + "</p><p>Try another quality: "
                        + links
                        + "</p>"
                        + stats
                        + panel(vid)
                    ),
                )
            rescue = ""
            if ql == "1080p60" and (source.get("height") or 0) > 720:
                rescue = (
                    "<script>document.querySelector('video').addEventListener('error',function(){if(this.error && this.error.code!==1)location.replace('/watch?v="
                    + vid
                    + "&q=720p60');});</script>"
                )
            body = (
                watch(
                    vid, *(formats[0].get("display", ("", "")) if formats else ("", ""))
                )
                + "<video controls playsinline webkit-playsinline src='/hls/stream.m3u8'></video>"
                + INFO
                + controls(vid, ql, source)
                + rescue
            )
            return self.send(200, page(body + stats + END + panel(vid) + CLOSE))
        if u.path in (
            "/icon.png",
            "/apple-touch-icon.png",
            "/apple-touch-icon-precomposed.png",
        ):
            return self.send(200, ICON, "image/png")
        if u.path == "/thumb":
            vid = q.get("v", [""])[0]
            if not ID_RE.match(vid):
                return self.send(400, "bad id")
            r = subprocess.run(
                [
                    "curl",
                    "-s",
                    "-m",
                    "10",
                    "https://i.ytimg.com/vi/" + vid + "/mqdefault.jpg",
                ],
                capture_output=True,
            )
            return self.send(200, r.stdout, "image/jpeg")
        if u.path.startswith("/hls/"):
            name = os.path.basename(u.path)
            full = os.path.join(HLS_DIR, name)
            if not re.fullmatch(
                r"stream[.]m3u8|seg[0-9]+[.]ts", name
            ) or not os.path.isfile(full):
                return self.send(404, "not found")
            with open(full, "rb") as f:
                data = f.read()
            ctype = (
                "application/vnd.apple.mpegurl"
                if name.endswith(".m3u8")
                else "video/mp2t"
            )
            return self.send(200, data, ctype)
        self.send(404, "not found")


def make_icon(size=180):
    import struct
    import zlib

    rows = []
    cx, cy = size / 2.0, size / 2.0
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            dx = (x - cx) / size
            dy = (y - cy) / size
            # white play triangle on red background
            inside = (
                (-0.16 < dx < 0.2)
                and abs(dy) < (0.2 - dx) * 0.9
                and abs(dy) < (dx + 0.16) * 1.4
            )
            row += bytearray((255, 255, 255) if inside else (204, 24, 30))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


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
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), ProxyHandler)
    print("Open this on the Mini:  http://%s:%d" % (local_ip(), PORT))
    print("(If running in Docker, use your PC's IP address instead.)")
    print("Press Ctrl+C to stop.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_stream()

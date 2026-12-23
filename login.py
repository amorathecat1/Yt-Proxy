"""One-shot, PC-only OAuth login. The player container never sees Google credentials."""

import json
import os
import re
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import requests
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.readonly"]
HOST = "127.0.0.1:8765"
AUTH = Path("/auth/account.json")


def google_flow(path):
    c = json.loads(Path(path).read_text(encoding="utf-8-sig"))["installed"]
    # Fixed Google endpoints, regardless of contents of the client file.
    config = dict(
        client_id=c["client_id"],
        client_secret=c["client_secret"],
        auth_uri="https://accounts.google.com/o/oauth2/v2/auth",
        token_uri="https://oauth2.googleapis.com/token",
    )
    return InstalledAppFlow.from_client_config(
        {"installed": config},
        SCOPES,
        redirect_uri="http://" + HOST + "/",
        autogenerate_code_verifier=True,
    )


def snapshot(api, extended, uploads=()):
    def pages(method, limit, **params):
        token = None
        for n in range(limit):
            result = api(
                method,
                maxResults=50,
                **params,
                **({"pageToken": token} if token else {})
            )
            yield from result.get("items", [])
            token = result.get("nextPageToken")
            if not token:
                break

    lists = []
    likes = []
    videos = {}

    def collect(pid, maxpages, limit):
        out = []
        try:
            for i in pages(
                "playlistItems", maxpages, part="contentDetails,status", playlistId=pid
            ):
                v = i.get("contentDetails", {}).get("videoId", "")
                if re.fullmatch("[a-zA-Z0-9_-]{11}", v) and v not in out:
                    out.append(v)
                    if len(out) >= limit:
                        break
        except requests.HTTPError as e:
            if e.response.status_code == 403:
                reason = (
                    e.response.json()
                    .get("error", {})
                    .get("errors", [{}])[0]
                    .get("reason")
                )
                if reason != "playlistItemsNotAccessible":
                    raise
            elif e.response.status_code != 404:
                raise
        return out

    def add(v):
        if v.get("status", {}).get("privacyStatus") != "public":
            return
        sn = v["snippet"]
        key = v["id"]
        if not re.fullmatch("[a-zA-Z0-9_-]{11}", key):
            return
        d = re.fullmatch(
            r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",
            v.get("contentDetails", {}).get("duration", ""),
        )
        h, m, s = [int(x or 0) for x in d.groups()] if d else (0, 0, 0)
        duration = (
            ("%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s))
            if h + m + s
            else ""
        )
        videos[key] = dict(
            id=key,
            title=sn["title"],
            by=sn.get("channelTitle", ""),
            date=sn.get("publishedAt", ""),
            duration=duration,
            views=v.get("statistics", {}).get("viewCount", ""),
        )

    parts = "snippet,contentDetails,statistics,status"
    if extended:
        for v in pages("videos", 2, part=parts, myRating="like"):
            add(v)
            if v["id"] in videos:
                likes.append(v["id"])
        for pl in pages("playlists", 1, part="snippet,status", mine="true"):
            if pl.get("status", {}).get("privacyStatus") == "public":
                lists.append(
                    dict(title=pl["snippet"]["title"], ids=collect(pl["id"], 2, 100))
                )
                if len(lists) >= 20:
                    break
    needed = list(dict.fromkeys(list(uploads) + [k for p in lists for k in p["ids"]]))
    for n in range(0, len(needed), 50):
        for v in api("videos", part=parts, id=",".join(needed[n : n + 50])).get(
            "items", []
        ):
            add(v)
    recent = sorted(
        (k for k in dict.fromkeys(uploads) if k in videos),
        key=lambda k: videos[k]["date"],
        reverse=True,
    )
    for p in lists:
        p["ids"] = [i for i in p["ids"] if i in videos]
    return dict(
        videos=videos,
        recent=recent,
        likes=likes,
        lists=lists,
        channels=[],
        extended=extended,
        updated=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
    )


def run():
    flow = google_flow("/client.json")
    url, state = flow.authorization_url(
        access_type="offline", prompt="select_account consent"
    )
    done = False
    success = False

    class Local(BaseHTTPRequestHandler):
        timeout = 5

        def log_message(self, *args):
            pass

        def reply(self, msg, code=200):
            self.send_response(code)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(msg.encode())

        def do_GET(self):
            nonlocal done, success
            if self.headers.get("Host") != HOST:
                return self.reply("Local PC only", 403)
            p = urlsplit(self.path)
            if p.path == "/start":
                self.send_response(302)
                self.send_header("Cache-Control", "no-store")
                self.send_header("Location", url)
                self.end_headers()
                return
            q = parse_qs(p.query)
            if p.path != "/" or not secrets.compare_digest(
                q.get("state", [""])[0].encode(), state.encode()
            ):
                return self.reply("Invalid or expired request", 400)
            done = True
            if not q.get("code"):
                return self.reply("Cancelled. No changes.")
            stage = "Google authorization"
            try:
                flow.fetch_token(code=q["code"][0], timeout=25)
                c = flow.credentials
                if not c.refresh_token:
                    raise ValueError("Missing offline authorization")
                stage = "Saving Google connection"
                os.umask(0o077)
                dest = AUTH
                temp = dest.with_suffix(".new")
                temp.write_text(
                    json.dumps(
                        dict(
                            import_once=True,
                            refresh_token=c.refresh_token,
                            client_id=c.client_id,
                            client_secret=c.client_secret,
                            key=secrets.token_hex(16),
                            extended=os.environ.get("LIBRARY_MODE") == "full",
                        )
                    )
                )
                os.replace(temp, dest)
                success = True
                msg = "Connected. The sync container will update your feed. Open Library on the iPad for progress."
                print(msg)
                self.reply(msg)
            except Exception as e:
                msg = (
                    stage
                    + " failed ("
                    + type(e).__name__
                    + "). Check the README and run login.bat again."
                )
                print(msg)
                self.reply(msg, 502)

    with HTTPServer(("0.0.0.0", 8765), Local) as server:
        server.timeout = 1
        print("On this PC open http://" + HOST + "/start within 5 minutes.")
        deadline = time.monotonic() + 300
        while not done and time.monotonic() < deadline:
            server.handle_request()
    return success


if __name__ == "__main__":
    try:
        ok = run()
    except Exception as e:
        print(
            "Sign-in helper failed:",
            type(e).__name__,
            "Check client.json is a Desktop app credential.",
        )
        ok = False
    raise SystemExit(0 if ok else 1)

#!/usr/bin/env python3
"""Server-rendered pages and legacy Safari controls."""

import html
import json
import re
from pathlib import Path
from urllib.parse import quote


def e(x):
    return html.escape(str(x or ""), quote=True)


CSS = """
* {
  box-sizing:border-box
}
body {
  margin:0;
  background:#101013;
  color:#f6f6f8;
  font:16px Helvetica,Arial,sans-serif;
  -webkit-text-size-adjust:100%
}

a,button {
  color:inherit;
  text-decoration:none;
  cursor:pointer
}
a:active,button:active {
  opacity:.64
}

header {
  border-bottom:1px solid #303035;
  background:#141417
}

.wrap,main {
  max-width:1280px;
  margin:auto;
  padding:0 24px
}
main {
  padding-bottom:36px
}

.top {
  height:66px;
  position:relative;
  padding-top:15px
}

.brand {
  display:inline-block;
  font-size:27px;
  font-weight:bold;
  letter-spacing:-1px;
  vertical-align:middle
}

.logo {
  display:inline-block;
  vertical-align:middle;
  margin:-4px 9px 0 0;
  background:#f21d32;
  border-radius:9px;
  width:43px;
  height:30px;
  padding:8px 17px
}

.logo:after {
  content:'';
  display:block;
  border-left:12px solid white;
  border-top:7px solid transparent;
  border-bottom:7px solid transparent
}

button,.btn {
  background:#26262d;
  border:1px solid #3a3a43;
  font:15px Helvetica,Arial,sans-serif;
  padding:10px 15px;
  display:inline-block;
  border-radius:8px;
  -webkit-appearance:none
}

#hamb {
  padding:9px 13px 9px 0;
  background:none;
  border:0;
  vertical-align:middle
}

#hamb i {
  display:block;
  height:16px;
  width:24px;
  border:solid white;
  border-width:2px 0
}

#hamb i:after {
  content:'';
  display:block;
  border-top:2px solid white;
  margin-top:5px
}

form {
  position:absolute;
  right:0;
  top:13px;
  width:53%
}
input {
  width:100%;
  border-radius:10px;
  background:#242429;
  border:1px solid #48484f;
  color:#fff;
  font-size:17px;
  height:41px;
  padding:7px 12px 7px 45px;
  -webkit-appearance:none
}

input::-webkit-input-placeholder {
  color:#bcbcc5
}
form button {
  position:absolute;
  left:0;
  top:0;
  background:none;
  border:0;
  width:44px;
  height:41px
}

form i {
  position:absolute;
  left:15px;
  top:11px;
  width:15px;
  height:15px;
  border:2px solid #ddd;
  border-radius:100%
}

form i:after {
  content:'';
  position:absolute;
  background:#ddd;
  width:8px;
  height:2px;
  top:12px;
  left:9px;
  -webkit-transform:rotate(45deg);
  transform:rotate(45deg)
}

nav {
  white-space:nowrap;
  overflow-x:auto
}
nav a {
  display:inline-block;
  padding:8px 4px 13px;
  margin-right:24px;
  color:#ceced6;
  border-bottom:3px solid transparent
}

nav .active {
  color:white;
  font-weight:bold;
  border-color:#ff283e
}

#tools {
  padding:6px 0 15px
}
#tools a {
  margin:3px 5px 3px 0
}

h2,h3 {
  font-size:23px;
  letter-spacing:-.5px;
  margin:19px 0 12px
}
h3 {
  font-size:20px
}

.m,small {
  color:#b2b2be;
  font-size:14px;
  line-height:1.45
}
small {
  display:block
}

.grid>p {
  font-size:16px
}
.grid {
  font-size:0;
  margin:0 -7px
}
.card {
  font-size:16px;
  display:inline-block;
  vertical-align:top;
  width:33.333%;
  padding:0 7px 19px
}

.shot {
  display:block;
  background:#27272e;
  position:relative;
  padding-top:56.25%;
  border-radius:10px;
  overflow:hidden
}

.shot img {
  width:100%;
  height:100%;
  position:absolute;
  left:0;
  top:0;
  object-fit:cover
}

.shot em {
  position:absolute;
  bottom:5px;
  right:5px;
  font: bold 13px Helvetica;
  background:rgba(0,0,0,.86);
  padding:3px 5px;
  border-radius:4px
}

.card strong,.clip {
  display:-webkit-box;
  -webkit-box-orient:vertical;
  -webkit-line-clamp:2;
  overflow:hidden;
  line-height:1.27;
  max-height:2.54em;
  margin:8px 1px 3px;
  word-wrap:break-word
}

.card small {
  white-space:nowrap;
  overflow:hidden;
  text-overflow:ellipsis
}

.card .more {
  display:inline-block;
  padding:9px 13px 6px 0;
  font-size:14px;
  color:#c4c4d5
}

.side {
  float:right;
  font-size:15px;
  color:#efeff4;
  padding:6px 0;
  font-weight:normal;
  letter-spacing:0
}

.red,.resume b {
  color:#ff4959
}
.row,.resume {
  display:block;
  background:#1e1e24;
  border:1px solid #33333d;
  border-radius:11px;
  padding:15px;
  margin:9px 0
}

.row small {
  margin-top:5px
}
.resume {
  overflow:hidden;
  padding:0;
  position:relative
}
.resume img {
  width:42%;
  height:156px;
  object-fit:cover;
  float:left;
  margin-right:22px
}

.resume strong {
  font-size:21px;
  margin-top:20px;
  padding-right:14px
}
.resume b {
  display:block;
  margin-top:12px
}

.resume i {
  position:absolute;
  left:0;
  bottom:0;
  height:4px;
  background:#fd2438
}

.player {
  margin-top:14px;
  float:left;
  width:67%;
  padding-right:16px
}
aside {
  margin-top:14px;
  float:right;
  width:33%;
  padding:0 14px;
  background:#1b1b20;
  border:1px solid #303037;
  border-radius:12px
}

aside .card {
  width:100%
}
aside h3 {
  margin:13px 0
}
aside .m {
  font-size:13px
}

video {
  display:block;
  width:100%;
  height:auto;
  max-height:74vh;
  max-height:calc(100vh - 166px);
  object-fit:contain;
  background:black;
  border-radius:10px
}

video:-webkit-full-screen {
  max-height:none;
  height:100%
}
video:fullscreen {
  max-height:none;
  height:100%
}

.quality {
  margin:14px 0
}
.quality a {
  margin:3px;
  padding:9px 12px
}
.quality .selected {
  background:#f6f6f8;
  color:#101013;
  border-color:#fff
}

.quality {
  background:#1b1b20;
  border:1px solid #33333c;
  border-radius:12px;
  padding:12px
}

.quality a.btn {
  min-height:44px;
  line-height:24px;
  margin:3px 4px 3px 0
}

.quality strong {
  display:block;
  font-size:18px;
  margin-bottom:5px
}

.quality .m {
  display:block;
  margin:5px 0
}

#actual {
  color:#89e6c2
}


.player h2 {
  margin:13px 0 6px
}
.save {
  float:right;
  margin:0 0 8px 10px
}
.player .m {
  word-wrap:break-word
}

.player p a,.hint a {
  color:#ff7481
}
.hint {
  line-height:1.5;
  color:#ceced6
}
.clear {
  clear:both
}

#toast {
  position:fixed;
  bottom:20px;
  left:5%;
  padding:12px;
  background:#33333c;
  border-radius:10px
}

[hidden] {
  display:none!important
}

@media(max-width:900px) {
  .card {
  width:50%
}
.player,aside {
  float:none;
  width:100%;
  padding:0
}
aside {
  background:none;
  border:none
}
aside .card {
  width:50%
}
nav a {
  margin-right:15px
}

}

@media(max-width:620px) {
  .wrap,main {
  padding-left:13px;
  padding-right:13px
}
.top {
  height:103px
}
form {
  top:57px;
  width:100%
}
.brand {
  font-size:23px
}
nav a {
  font-size:14px;
  margin-right:12px;
  padding-top:13px
}
.card,aside .card {
  width:100%
}
.resume img {
  height:128px;
  margin-right:10px
}
.resume strong {
  font-size:16px;
  margin-top:10px
}
.resume b {
  font-size:14px
}
.quality a {
  padding:8px
}
.save {
  float:none;
  margin:10px 0 0
}

}

"""


def form(q="", active=""):
    tabs = [
        ("/", "Home"),
        ("/mix", "For You"),
        ("/subs", "Subscriptions"),
        ("/history", "History"),
        ("/later", "Watch Later"),
        ("/library", "Library"),
    ]
    nav = "".join(
        '<a href="%s" class="%s">%s</a>'
        % (url, "active" if url == active else "", name)
        for url, name in tabs
    )
    if active == "watch":
        nav = '<a href="javascript:history.back()">&#8249; Back</a><a href="/">Home</a><a class="active" href="#player">Watch</a>'
    return """<header><div class="wrap"><div class="top"><button id="hamb" aria-label="Menu" aria-expanded="false"><i></i></button>
<a href="/" class="brand"><span class="logo"></span>YT Proxy</a>
<form action="/search"><input type="text" name="q" placeholder="Search or paste a link" aria-label="Search or paste a link" value="%s"><button aria-label="Search"><i></i></button></form></div>
<div id="tools" hidden><a class="btn" href="/library">Library</a><a class="btn" href="/likes">Liked videos</a><a class="btn" href="/playlists">Playlists</a> <span class="m">8001 r13 Manual</span></div>
<nav>%s</nav></div></header><main>""" % (
        e(q),
        nav,
    )


def data():
    try:
        with open("/sample/uploads.json") as f:
            obj = json.load(f)
        if isinstance(obj, list):
            return dict(recent=[v["id"] for v in obj], videos={v["id"]: v for v in obj})
        return obj
    except (ValueError, OSError, KeyError, TypeError):
        return {}


def videos(d, keys):
    return [d["videos"][i] for i in keys if i in d.get("videos", {})]


def saved_uploads():
    d = data()
    return videos(d, d.get("recent", []))


def card(x, related=False, seed="", direct=False):
    k = x.get("id", "")
    if not re.fullmatch("[a-zA-Z0-9_-]{11}", k):
        return ""
    by = e(x.get("by"))
    duration = "<em>" + e(x["duration"]) + "</em>" if x.get("duration") else ""
    info = by
    if str(x.get("views", "")).isdigit():
        info += " &middot; " + format(int(x["views"]), ",") + " views"
    extra = "<small>Related to " + e(seed) + "</small>" if seed else ""
    if related:
        extra += '<a class="more" href="/check?v=' + k + '">Related</a>'

    return (
        '<div class="card"><a data-vid="%s" data-by="%s" href="/%s?v=%s"><span class="shot"><img alt="" src="/thumb?v=%s">%s</span><strong>%s</strong><small>%s</small></a>%s</div>'
        % (
            k,
            by,
            "direct" if direct else "watch",
            k,
            k,
            duration,
            e(x.get("title")),
            info,
            extra,
        )
    )


def grid(rows, related=False):
    return '<div class="grid">' + "".join(card(i, related) for i in rows) + "</div>"


def refresh_status():
    try:
        return json.loads(Path("/sample/status.json").read_text())
    except (ValueError, OSError):
        return dict(
            text="Run start.bat and login.bat on the PC to enable updates.",
            linked=False,
        )


def refresh_bar(d):
    """Poll job status on load. Only a button press requests a new library import."""
    state = refresh_status()
    return """<div class="row"><button id="refresh" style="float:right">Refresh</button>
<small>Last update &middot; %s</small><span class="m" id="syncmsg">%s</span><div class="clear"></div></div>
<script>
(function(){
 var b=document.getElementById('refresh'),s=document.getElementById('syncmsg'),stamp=%s,tries=0;
 function run(post){
  var x=new XMLHttpRequest();
  b.disabled=true;
  x.open(post?'POST':'GET','/refresh',true);
  if(post){x.setRequestHeader('X-YT-Refresh','1');s.textContent='Requesting update…';}
  x.timeout=9000;
  function fail(){s.textContent='Cannot reach the refresh service.';b.disabled=false;}
  x.onerror=x.ontimeout=fail;
  x.onload=function(){
   if(x.status!==200)return fail();
   var r=JSON.parse(x.responseText);
   s.textContent=r.text;
   if(r.busy && ++tries<300){setTimeout(function(){run(false);},3000);return;}
   if(!r.busy && r.at && r.at!==stamp && r.text.indexOf('Updated ')===0){location.reload();return;}
   b.disabled=!r.linked;
   if(r.busy)s.textContent='Still updating. Reopen this page to check.';
  };
  x.send(null);
 }
 b.onclick=function(){tries=0;run(true);};
 run(false);
})();
</script>""" % (
        e(d.get("updated") or "No dated import"),
        e(state.get("text")),
        json.dumps(state.get("at", 0)),
    )


def shelf(path, q):
    d = data()
    items = videos(d, d.get("recent", []))
    head = form(
        active=path if path in ("/", "/subs", "/history", "/later") else "/library"
    )
    if path in ("/history", "/later"):
        return head + '<div id="local" data-list="' + path[1:] + '"></div>'
    if path == "/":
        body = head + refresh_bar(d) + '<div id="continue"></div>'
        if items:
            body += (
                '<h2><a class="side" href="/subs">See all &#8250;</a>Latest from subscriptions</h2>'
                + grid(items[:6])
            )
        else:
            body += '<h2>Find a video</h2><p class="hint">Search above or paste a YouTube link. To see subscriptions here, run login.bat on your PC. <a href="/library">Library setup</a></p>'
        if d.get("likes"):
            body += (
                '<h2><a class="side" href="/likes">See all &#8250;</a>Liked videos</h2>'
                + grid(videos(d, d["likes"][:3]))
            )
        return (
            body
            + '<a class="row" href="/mix">For You &#8250;<small>Mix related videos from your subscriptions</small></a>'
        )
    if path == "/library":

        return (
            head
            + "<h2>YouTube library</h2>"
            + refresh_bar(d)
            + "".join(
                '<a class="row" href="/%s">%s &#8250;<small>%s</small></a>'
                % (url, title, count)
                for url, title, count in [
                    ("subs", "Subscriptions", str(len(items)) + " uploads"),
                    (
                        "channels",
                        "Channels",
                        str(len(d.get("channels", []))) + " subscriptions",
                    ),
                    ("likes", "Liked videos", len(d.get("likes", []))),
                    ("playlists", "Public playlists", len(d.get("lists", []))),
                ]
            )
            + """<p class="hint">Manual updates only. Refresh checks all channels. Use login.bat on the PC to reconnect or change import options. Anyone who can reach this proxy can see imported data.</p><p class="m">History and Watch Later stay in this browser.</p>"""
        )
    if path == "/channels":
        return (
            head
            + "<h2>Subscribed channels</h2>"
            + (
                "".join(
                    '<a class="row" href="/search?q='
                    + quote(name, safe="")
                    + '">'
                    + e(name)
                    + "<small>Search YouTube</small></a>"
                    for name in d.get("channels", [])
                )
                or "<p>Refresh the import on your PC.</p>"
            )
        )
    if path == "/playlists":
        return (
            head
            + "<h2>Public playlists</h2>"
            + (
                "".join(
                    '<a class="row" href="/playlist?i=%d">%s<small>%d public videos</small></a>'
                    % (i, e(p["title"]), len(p["ids"]))
                    for i, p in enumerate(d.get("lists", []))
                )
                or "<p>No public playlists imported.</p>"
            )
        )
    if path == "/playlist":
        try:
            p = d["lists"][max(0, int(q["i"][0]))]
        except (IndexError, KeyError, ValueError):
            return head + "<p>Playlist unavailable.</p>"
        items = videos(d, p["ids"])
        title = e(p["title"])
    elif path == "/likes":
        title = "Liked videos"
        items = videos(d, d.get("likes", []))
    else:
        title = "Subscriptions"
    try:
        n = max(0, min(100, int(q.get("p", ["0"])[0])))
    except ValueError:
        n = 0
    prefix = (
        path
        + "?"
        + ("i=" + str(int(q["i"][0])) + "&amp;" if path == "/playlist" else "")
        + "p="
    )
    bar = "".join(
        '<a class="btn" href="%s%d">%s</a> ' % (prefix, j, t)
        for j, t in ((n - 1, "Previous"), (n + 1, "Next"))
        if 0 <= j * 12 < len(items)
    )
    return (
        head
        + "<h2>"
        + title
        + "</h2>"
        + (refresh_bar(d) if path == "/subs" else "")
        + (
            grid(items[n * 12 : n * 12 + 12], True) + bar
            if items
            else '<p class="hint">No public videos imported. <a href="/library">Library setup</a></p>'
        )
    )


def watch(vid, title="", by=""):
    return form(
        active="watch"
    ) + '<div class="player" id="player" data-id="%s" data-title="%s" data-by="%s">' % (
        vid,
        e(title),
        e(by),
    )


INFO = '<button class="save" id="save">+ Watch Later</button><h2 id="title"></h2><div class="m" id="by"></div><div class="clear"></div>'
END = "</div><aside>"
CLOSE = '</aside><div class="clear"></div>'
UI = r"""</main><div id="toast" hidden></div><script>
(function() {
  function el(id) {
    return document.getElementById(id);
  }

  function msg(t) {
    el('toast').textContent = t;
    el('toast').hidden = false;
    setTimeout(function() {
      el('toast').hidden = true;
    }, 3000);
  }
  el('hamb').onclick = function() {
    var a = el('tools');
    a.hidden = !a.hidden;
    this.setAttribute('aria-expanded', String(!a.hidden));
  };

  function read(k) {
    try {
      return JSON.parse(localStorage.getItem('yt10.' + k)) || [];
    } catch (err) {
      return [];
    }
  }

  function write(k, x) {
    try {
      localStorage.setItem('yt10.' + k, JSON.stringify(x));
      return true;
    } catch (err) {
      msg('Local storage unavailable.');
      return false;
    }
  }

  function valid(k) {
    return /^[a-zA-Z0-9_-]{11}$/.test(k);
  }

  function find(k, id) {
    var a = read(k);
    for (var i = 0; i < a.length; i++)
      if (a[i].id === id) return a[i];
    return null;
  }

  function put(k, item, del) {
    var a = read(k).filter(function(x) {
      return x.id !== item.id;
    });
    if (!del) a.unshift(item);
    return write(k, a.slice(0, 100));
  }

  function esc(t) {
    var d = document.createElement('div');
    d.textContent = t || '';
    return d.innerHTML;
  }

  function clock(n) {
    n = Math.floor(n);
    return Math.floor(n / 60) + ':' + ('0' + n % 60).slice(-2);
  }

  function can(x) {
    return x.pos >= 5 && x.length > x.pos + 8;
  }

  function local() {
    var box = el('local'),
      cont = el('continue'),
      a = read('history'),
      i, x;
    if (cont) {
      cont.innerHTML = '';
      for (i = 0; i < a.length; i++) {
        x = a[i];
        if (!valid(x.id) || !can(x)) continue;
        cont.innerHTML = '<h2>Continue watching</h2><a class="resume" href="/watch?v=' + x.id + '"><img alt="" src="/thumb?v=' + x.id + '"><strong class="clip">' + esc(x.title) + '</strong><small>' + esc(x.by) + '</small><b>&#9654;&#65038; Resume at ' + clock(x.pos) + '</b><i style="width:' + Math.floor(42 * x.pos / x.length) + '%"></i></a>';
        break;
      }
    }
    if (!box) return;
    var k = box.getAttribute('data-list'),
      history = k === 'history',
      out = '';
    a = read(k);
    for (i = 0; i < a.length; i++) {
      x = a[i];
      if (!valid(x.id)) continue;
      out += '<div class="card"><a href="/watch?v=' + x.id + '"><span class="shot"><img alt="" src="/thumb?v=' + x.id + '">' + (can(x) ? '<em>' + clock(x.pos) + '</em>' : '') + '</span><strong>' + esc(x.title) + '</strong><small>' + esc(x.by) + '</small></a><button data-remove="' + x.id + '">Remove</button></div>';
    }
    box.innerHTML = '<h2>' + (history ? 'History' : 'Watch Later') + '</h2><p class="m">Saved in this browser only.</p>' + (out ? '<div class="grid">' + out + '</div><button id="clear">Clear list</button>' : '<p>' + (history ? 'Play a video to start your history.' : 'Tap + Watch Later under a video to save it here.') + '</p>');
    box.onclick = function(ev) {
      var id = ev.target.getAttribute('data-remove');
      if (id) {
        put(k, {
          id: id
        }, true);
        local();
      } else if (ev.target.id === 'clear' && confirm('Clear this list on this device?')) {
        write(k, []);
        local();
      }
    };
  }
  local();
  window.addEventListener('pageshow', local);
  document.addEventListener('click', function(ev) {
    var a = ev.target;
    while (a && a.nodeName !== 'A') a = a.parentNode;
    if (!a || !a.getAttribute('data-vid')) return;
    try {
      sessionStorage.setItem('yt10.pick', JSON.stringify({
        id: a.getAttribute('data-vid'),
        title: a.querySelector('strong').textContent,
        by: a.getAttribute('data-by')
      }));
    } catch (err) {}
  }, true);
  var box = el('player'),
    v = document.querySelector('video');
  if (!box || !v) return;
  var id = box.getAttribute('data-id'),
    old = find('history', id),
    info = old || find('later', id) || {};
  try {
    var pick = JSON.parse(sessionStorage.getItem('yt10.pick'));
    if (pick && pick.id === id) info = pick;
  } catch (err) {}
  var title = box.getAttribute('data-title') || info.title || 'Video ' + id,
    by = box.getAttribute('data-by') || info.by || '';
  el('title').textContent = title;
  el('by').textContent = by;
  document.title = title + ' | YT Proxy';

  function mark() {
    el('save').textContent = find('later', id) ? '✓ Saved' : '+ Watch Later';
  }
  mark();
  el('save').onclick = function() {
    put('later', {
      id: id,
      title: title,
      by: by
    }, !!find('later', id));
    mark();
  };
  var direct = v.id === 'direct',
    resumed = false,
    started = false,
    last = 0;

  function restore() {
    if (resumed || !direct || !old || !can(old) || !isFinite(v.duration) || v.duration < old.pos + 3) return;
    try {
      v.currentTime = old.pos;
      resumed = Math.abs(v.currentTime - old.pos) < 2;
    } catch (err) {}
  }

  function save(done) {
    if (!started || (!done && v.currentTime < 1)) return;
    var pos = direct && !done ? Math.floor(v.currentTime) : 0;
    put('history', {
      id: id,
      title: title,
      by: by,
      pos: pos,
      length: direct && isFinite(v.duration) ? Math.floor(v.duration) : 0
    });
    last = Date.now();
  }
  v.addEventListener('loadedmetadata', restore);
  v.addEventListener('durationchange', restore);
  restore();
  v.addEventListener('playing', function() {
    restore();
    started = true;
  });
  v.addEventListener('timeupdate', function() {
    if (Date.now() - last > 5000) save(false);
  });
  v.addEventListener('pause', function() {
    save(false);
  });
  window.addEventListener('pagehide', function() {
    save(false);
  });
  v.addEventListener('ended', function() {
    save(true);
    started = false;
  });
})();
</script>"""
